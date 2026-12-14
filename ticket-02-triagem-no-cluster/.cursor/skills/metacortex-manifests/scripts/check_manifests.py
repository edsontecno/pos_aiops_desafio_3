#!/usr/bin/env python3
"""Validador determinístico do Padrão de Manifests da Metacortex.

Cobre exclusivamente as regras mecânicas que `trivy config` (v0.77.0) não cobre,
mais as restrições estritas da Metacortex (runAsUser == 10001, bloqueio de
.trivyignore para regras proibidas).

Uso:
    python3 check_manifests.py <diretorio_de_manifests> [--json]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import yaml

KEBAB_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
NS_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*-(dev|stg|prod)$")
ALLOWED_MANAGED_BY = {"platform", "argocd", "helm"}
REQUIRED_LABELS = (
    "app.kubernetes.io/name",
    "app.kubernetes.io/instance",
    "app.kubernetes.io/part-of",
    "app.kubernetes.io/managed-by",
)
PROHIBITED_TRIVY_IDS = {"KSV-0009", "KSV-0010", "KSV-0013", "KSV-0017"}
SECRET_KEY_RE = re.compile(
    r"(password|passwd|pwd|secret|token|api[_-]?key|private[_-]?key|database_url|db_url|conn_str|connection_string)",
    re.IGNORECASE,
)
CRED_URL_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9+.-]*://[^/\s:@]+:[^/\s@]+@")
WORKLOAD_KINDS = {"Deployment", "StatefulSet", "DaemonSet", "Job", "CronJob"}


def finding(
    rule: str,
    severity: str,
    file_path: str,
    obj: str,
    message: str,
) -> dict[str, str]:
    return {
        "rule": rule,
        "severity": severity,  # proibido | obrigatorio | recomendado
        "file": file_path,
        "object": obj,
        "message": message,
    }


def get_pod_spec_and_labels(doc: dict[str, Any]) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    kind = doc.get("kind")
    spec = doc.get("spec") or {}
    if kind in {"Deployment", "StatefulSet", "DaemonSet", "Job"}:
        tpl = spec.get("template") or {}
        return tpl.get("spec"), (tpl.get("metadata") or {}).get("labels") or {}
    if kind == "CronJob":
        jt = (spec.get("jobTemplate") or {}).get("spec") or {}
        tpl = jt.get("template") or {}
        return tpl.get("spec"), (tpl.get("metadata") or {}).get("labels") or {}
    if kind == "Pod":
        return spec, (doc.get("metadata") or {}).get("labels") or {}
    return None, {}


def env_from_namespace(ns: str | None) -> str | None:
    if not ns or not NS_RE.match(ns):
        return None
    return ns.rsplit("-", 1)[-1]


def labels_match(selector: dict[str, Any], target_labels: dict[str, Any]) -> bool:
    if not selector:
        return False
    return all(target_labels.get(k) == v for k, v in selector.items())


def check_trivyignore(target_dir: Path, findings: list[dict[str, str]]) -> None:
    for candidate in (target_dir / ".trivyignore", target_dir.parent / ".trivyignore"):
        if not candidate.is_file():
            continue
        for lineno, line in enumerate(candidate.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            stripped = line.split("#", 1)[0].strip()
            if stripped in PROHIBITED_TRIVY_IDS:
                findings.append(
                    finding(
                        "3.1/3.6",
                        "proibido",
                        str(candidate),
                        ".trivyignore",
                        f"Linha {lineno} tenta suprimir regra proibida ({stripped}); proibido não admite exceção.",
                    )
                )


def load_manifests(target_dir: Path, findings: list[dict[str, str]]) -> list[tuple[str, dict[str, Any]]]:
    docs: list[tuple[str, dict[str, Any]]] = []
    yaml_files = sorted(
        p for p in target_dir.rglob("*")
        if p.is_file() and p.suffix.lower() in {".yaml", ".yml"}
    )
    if not yaml_files:
        findings.append(
            finding(
                "0.0",
                "obrigatorio",
                str(target_dir),
                "diretorio",
                "Nenhum arquivo YAML encontrado no diretório informado.",
            )
        )
        return docs

    for path in yaml_files:
        rel = str(path.relative_to(target_dir))
        try:
            raw_docs = list(yaml.safe_load_all(path.read_text(encoding="utf-8")))
        except Exception as exc:
            findings.append(
                finding("0.0", "obrigatorio", rel, "yaml", f"YAML inválido: {exc}")
            )
            continue
        for doc in raw_docs:
            if isinstance(doc, dict) and doc.get("kind") and doc.get("apiVersion"):
                docs.append((rel, doc))
    return docs


def check_all(target_dir: Path) -> dict[str, Any]:
    findings: list[dict[str, str]] = []
    check_trivyignore(target_dir, findings)
    docs = load_manifests(target_dir, findings)

    # Índices para regras cross-object (1.4, 2.5, 3.5)
    pod_label_sets: list[tuple[str, str, dict[str, Any]]] = []  # (namespace, obj_id, pod_labels)
    service_accounts: set[tuple[str, str]] = set()  # (namespace, sa_name)
    pdbs: list[tuple[str, str, str, dict[str, Any]]] = []  # (file, obj_id, namespace, spec)
    services: list[tuple[str, str, str, dict[str, Any]]] = []  # (file, obj_id, namespace, selector)
    prod_multi_workloads: list[tuple[str, str, str, dict[str, Any]]] = []  # (file, obj_id, namespace, pod_labels)

    for rel, doc in docs:
        kind = str(doc.get("kind", ""))
        meta = doc.get("metadata") or {}
        name = str(meta.get("name", ""))
        ns = meta.get("namespace")
        labels = meta.get("labels") or {}
        annotations = meta.get("annotations") or {}
        obj_id = f"{kind}/{name or '<sem-nome>'}"

        # 1.1 Nome em kebab-case
        if not name or not KEBAB_RE.match(name):
            findings.append(
                finding("1.1", "obrigatorio", rel, obj_id, f"metadata.name '{name}' não está em kebab-case.")
            )

        # 1.2 Namespace <cliente>-<ambiente>
        env = env_from_namespace(ns)
        if not ns or env is None:
            findings.append(
                finding(
                    "1.2",
                    "obrigatorio",
                    rel,
                    obj_id,
                    f"metadata.namespace '{ns or ''}' ausente ou fora do formato <cliente>-<dev|stg|prod>.",
                )
            )

        # 1.3 Quatro rótulos obrigatórios
        for lbl in REQUIRED_LABELS:
            if not labels.get(lbl):
                findings.append(
                    finding("1.3", "obrigatorio", rel, obj_id, f"Rótulo obrigatório ausente: {lbl}.")
                )
        if ns and labels.get("app.kubernetes.io/instance") and labels.get("app.kubernetes.io/instance") != ns:
            findings.append(
                finding(
                    "1.3",
                    "obrigatorio",
                    rel,
                    obj_id,
                    f"app.kubernetes.io/instance ('{labels.get('app.kubernetes.io/instance')}') deve ser igual ao namespace ('{ns}').",
                )
            )
        managed_by = labels.get("app.kubernetes.io/managed-by")
        if managed_by and managed_by not in ALLOWED_MANAGED_BY:
            findings.append(
                finding(
                    "1.3",
                    "obrigatorio",
                    rel,
                    obj_id,
                    f"app.kubernetes.io/managed-by ('{managed_by}') deve ser um de: {sorted(ALLOWED_MANAGED_BY)}.",
                )
            )

        # 1.5 Anotações de dono (recomendado)
        if not annotations.get("metacortex.io/owner"):
            findings.append(
                finding("1.5", "recomendado", rel, obj_id, "Anotação recomendada ausente: metacortex.io/owner.")
            )

        # 3.3 Segredo em ConfigMap
        if kind == "ConfigMap":
            for k, v in (doc.get("data") or {}).items():
                val = str(v)
                if SECRET_KEY_RE.search(k) or CRED_URL_RE.search(val):
                    findings.append(
                        finding(
                            "3.3",
                            "proibido",
                            rel,
                            obj_id,
                            f"Possível segredo em texto puro no ConfigMap (chave '{k}'). Use Secret.",
                        )
                    )

        if kind == "ServiceAccount" and ns and name:
            service_accounts.add((ns, name))
        elif kind == "PodDisruptionBudget":
            pdbs.append((rel, obj_id, ns or "", doc.get("spec") or {}))
        elif kind == "Service":
            services.append((rel, obj_id, ns or "", (doc.get("spec") or {}).get("selector") or {}))

        # Regras de workload / pod
        pod_spec, pod_labels = get_pod_spec_and_labels(doc)
        if pod_spec is None:
            continue

        pod_label_sets.append((ns or "", obj_id, pod_labels))
        spec = doc.get("spec") or {}

        # 1.4 Seletor do Deployment casa com pod template
        if kind in {"Deployment", "StatefulSet", "DaemonSet"}:
            match_labels = ((spec.get("selector") or {}).get("matchLabels")) or {}
            if not labels_match(match_labels, pod_labels):
                findings.append(
                    finding(
                        "1.4",
                        "obrigatorio",
                        rel,
                        obj_id,
                        f"spec.selector.matchLabels ({match_labels}) não casa com spec.template.metadata.labels ({pod_labels}).",
                    )
                )

        # 2.3 Réplicas >= 2 em prod e 2.4 RollingUpdate em prod
        if kind == "Deployment" and env == "prod":
            replicas = spec.get("replicas", 1)
            if not isinstance(replicas, int) or replicas < 2:
                findings.append(
                    finding("2.3", "obrigatorio", rel, obj_id, f"Em prod, spec.replicas ({replicas}) deve ser >= 2.")
                )
            else:
                prod_multi_workloads.append((rel, obj_id, ns or "", pod_labels))

            strategy = spec.get("strategy") or {}
            ru = strategy.get("rollingUpdate") or {}
            if strategy.get("type") != "RollingUpdate" or ru.get("maxUnavailable") != 0 or ru.get("maxSurge") != 1:
                findings.append(
                    finding(
                        "2.4",
                        "obrigatorio",
                        rel,
                        obj_id,
                        "Em prod, strategy deve ser RollingUpdate com maxUnavailable: 0 e maxSurge: 1.",
                    )
                )

        # 3.4 automountServiceAccountToken: false
        if pod_spec.get("automountServiceAccountToken") is not False:
            findings.append(
                finding(
                    "3.4",
                    "obrigatorio",
                    rel,
                    obj_id,
                    "automountServiceAccountToken deve ser false (confirme no código se a aplicação fala com a API K8s).",
                )
            )

        # 3.5 ServiceAccount dedicada (parte 1: declarada e != default)
        sa_name = pod_spec.get("serviceAccountName")
        if not sa_name or sa_name == "default":
            findings.append(
                finding(
                    "3.5",
                    "recomendado",
                    rel,
                    obj_id,
                    "serviceAccountName ausente ou 'default'; declare uma ServiceAccount dedicada.",
                )
            )

        # Regras por container
        component_name = labels.get("app.kubernetes.io/name")
        for idx, container in enumerate(pod_spec.get("containers") or []):
            cname = str(container.get("name", f"container[{idx}]"))
            c_obj = f"{obj_id} container/{cname}"

            # 1.6 Nome do container igual a app.kubernetes.io/name (Decisão B)
            if component_name and cname != component_name:
                findings.append(
                    finding(
                        "1.6",
                        "recomendado",
                        rel,
                        c_obj,
                        f"Nome do container ('{cname}') difere de app.kubernetes.io/name ('{component_name}').",
                    )
                )

            # 2.2 Presença de readinessProbe e livenessProbe
            if not container.get("readinessProbe"):
                findings.append(
                    finding("2.2", "obrigatorio", rel, c_obj, "readinessProbe ausente.")
                )
            if not container.get("livenessProbe"):
                findings.append(
                    finding("2.2", "obrigatorio", rel, c_obj, "livenessProbe ausente.")
                )

            # 3.1 (sem tag/digest) e 3.7 (registry interno)
            image = str(container.get("image", ""))
            if not image.startswith("registry.metacortex.io/"):
                findings.append(
                    finding(
                        "3.7",
                        "obrigatorio",
                        rel,
                        c_obj,
                        f"Imagem '{image}' deve apontar para registry.metacortex.io/.",
                    )
                )
            if "@sha256:" not in image and ":" not in image.rsplit("/", 1)[-1]:
                findings.append(
                    finding(
                        "3.1",
                        "proibido",
                        rel,
                        c_obj,
                        f"Imagem '{image}' sem tag ou digest (equivale a :latest).",
                    )
                )

            # 3.2 runAsUser == 10001 (Decisão C — Trivy só checa <= 10000)
            sc = container.get("securityContext") or {}
            pod_sc = pod_spec.get("securityContext") or {}
            run_as_user = sc.get("runAsUser", pod_sc.get("runAsUser"))
            if run_as_user != 10001:
                findings.append(
                    finding(
                        "3.2",
                        "obrigatorio",
                        rel,
                        c_obj,
                        f"securityContext.runAsUser ({run_as_user}) deve ser exatamente 10001.",
                    )
                )

            # 3.3 Segredo em texto puro em env[].value
            for env_item in container.get("env") or []:
                ename = str(env_item.get("name", ""))
                if "value" in env_item and env_item["value"] is not None:
                    evalue = str(env_item["value"])
                    if SECRET_KEY_RE.search(ename) or CRED_URL_RE.search(evalue):
                        findings.append(
                            finding(
                                "3.3",
                                "proibido",
                                rel,
                                c_obj,
                                f"Variável '{ename}' com possível segredo em texto puro; use valueFrom.secretKeyRef.",
                            )
                        )

    # Cross-object 1.4: Service.spec.selector casa com algum pod no mesmo namespace
    for rel, obj_id, ns, selector in services:
        matched = any(
            p_ns == ns and labels_match(selector, p_labels)
            for p_ns, _, p_labels in pod_label_sets
        )
        if not matched:
            findings.append(
                finding(
                    "1.4",
                    "obrigatorio",
                    rel,
                    obj_id,
                    f"Service selector ({selector}) não casa com nenhum pod no namespace '{ns}'.",
                )
            )

    # Cross-object 2.5: PDB obrigatório em prod com replicas >= 2 (Decisão D)
    for rel, obj_id, ns, pod_labels in prod_multi_workloads:
        has_pdb = False
        for _, _, pdb_ns, pdb_spec in pdbs:
            pdb_sel = (pdb_spec.get("selector") or {}).get("matchLabels") or {}
            min_av = pdb_spec.get("minAvailable")
            max_un = pdb_spec.get("maxUnavailable")
            if pdb_ns == ns and labels_match(pdb_sel, pod_labels) and (min_av is not None or max_un is not None):
                has_pdb = True
                break
        if not has_pdb:
            findings.append(
                finding(
                    "2.5",
                    "obrigatorio",
                    rel,
                    obj_id,
                    "Workload em prod com replicas >= 2 exige PodDisruptionBudget correspondente no diretório.",
                )
            )

    # Cross-object 3.5: serviceAccountName declarada existe no diretório
    for rel, doc in docs:
        pod_spec, _ = get_pod_spec_and_labels(doc)
        if pod_spec is None:
            continue
        meta = doc.get("metadata") or {}
        ns = meta.get("namespace") or ""
        sa_name = pod_spec.get("serviceAccountName")
        if sa_name and sa_name != "default" and (ns, sa_name) not in service_accounts:
            obj_id = f"{doc.get('kind')}/{meta.get('name', '<sem-nome>')}"
            findings.append(
                finding(
                    "3.5",
                    "recomendado",
                    rel,
                    obj_id,
                    f"ServiceAccount '{sa_name}' referenciada não foi encontrada no diretório (namespace '{ns}').",
                )
            )

    blocking = [f for f in findings if f["severity"] in {"proibido", "obrigatorio"}]
    warnings = [f for f in findings if f["severity"] == "recomendado"]
    status = "reprovado" if blocking else ("aprovado_com_avisos" if warnings else "aprovado")

    return {
        "status": status,
        "summary": {
            "total": len(findings),
            "blocking": len(blocking),
            "warnings": len(warnings),
        },
        "findings": findings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Valida manifests contra o Padrão Metacortex.")
    parser.add_argument("directory", type=Path, help="Diretório contendo os manifests YAML")
    parser.add_argument("--json", action="store_true", help="Saída em JSON")
    args = parser.parse_args()

    if not args.directory.is_dir():
        print(f"Erro: diretório não encontrado: {args.directory}", file=sys.stderr)
        return 2

    result = check_all(args.directory)
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"Status: {result['status'].upper()} (bloqueios={result['summary']['blocking']}, avisos={result['summary']['warnings']})")
        for f in result["findings"]:
            print(f"  [{f['severity'].upper():11}] Regra {f['rule']} | {f['file']} | {f['object']} — {f['message']}")

    return 1 if result["status"] == "reprovado" else 0


if __name__ == "__main__":
    raise SystemExit(main())
