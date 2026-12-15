"""Laudos JSON e Markdown no formato dos templates."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from auditoria_vm.baseline import Baseline
from auditoria_vm.fatos import Fatos
from auditoria_vm.julgar import Veredito
from auditoria_vm.regras import REGRAS

_ORDEM = {regra: indice for indice, regra in enumerate(REGRAS)}
_SEVERIDADE_MD = {"critico": "crítico", "alto": "alto", "medio": "médio"}
_ORDEM_SEVERIDADE = {"critico": 0, "alto": 1, "medio": 2}


def emitir(fatos: Fatos, vereditos: list[Veredito], baseline: Baseline, destino: str | Path) -> tuple[Path, Path]:
    pasta = Path(destino)
    pasta.mkdir(parents=True, exist_ok=True)
    base = nome_laudo(fatos)
    json_path = pasta / f"{base}.json"
    md_path = pasta / f"{base}.md"
    json_path.write_text(render_json(fatos, vereditos), encoding="utf-8")
    md_path.write_text(render_md(fatos, vereditos, baseline), encoding="utf-8")
    return json_path, md_path


def nome_laudo(fatos: Fatos) -> str:
    base = (fatos.hostname or "").strip() or (fatos.endereco or "").strip() or "vm"
    return base.replace("/", "_").replace("\\", "_").replace("\x00", "")


def render_json(fatos: Fatos, vereditos: list[Veredito]) -> str:
    documento = {
        "host": {
            "endereco": fatos.endereco,
            "hostname": fatos.hostname,
            "coletado_em": _instante_json(fatos.coletado_em),
        },
        "inventario": fatos.inventario(),
        "conformidade": [_item(item) for item in _nao_conformes(vereditos)],
        "resumo": _resumo(vereditos),
    }
    return json.dumps(documento, ensure_ascii=False, indent=2) + "\n"


def render_md(fatos: Fatos, vereditos: list[Veredito], baseline: Baseline) -> str:
    titulo = (fatos.hostname or "").strip() or fatos.endereco
    linhas = [
        f"# Inventário de {titulo} ({fatos.endereco})",
        f"Coletado em {_instante_md(fatos.coletado_em)} UTC · baseline v{baseline.versao}",
        "",
        "## Desvios",
        "",
        "| Severidade | Regra | Esperado | Encontrado |",
        "|---|---|---|---|",
    ]
    for item in _desvios_ordenados(vereditos):
        linhas.append(
            "| {sev} | {regra} | {esperado} | {encontrado} |".format(
                sev=_SEVERIDADE_MD.get(item.severidade or "", item.severidade or ""),
                regra=item.regra,
                esperado=_celula(item.esperado_md),
                encontrado=_celula(item.encontrado_md),
            )
        )
    linhas.extend(
        [
            "",
            "## Não verificado",
            "",
            "| Regra | Motivo |",
            "|---|---|",
        ]
    )
    for item in _nao_conformes(vereditos):
        if item.veredito != "nao_verificado":
            continue
        linhas.append(f"| {item.regra} | {_celula(item.motivo or '')} |")
    conformes = [item.regra for item in vereditos if item.veredito == "conforme"]
    linhas.extend(["", "## Conforme", " · ".join(conformes)])
    return "\n".join(linhas) + "\n"


def _item(veredito: Veredito) -> dict:
    item: dict = {
        "regra": veredito.regra,
        "esperado": veredito.esperado,
        "encontrado": veredito.encontrado,
        "veredito": veredito.veredito,
    }
    if veredito.veredito == "desvio":
        item["severidade"] = veredito.severidade
    elif veredito.veredito == "nao_verificado":
        item["motivo"] = veredito.motivo
    return item


def _resumo(vereditos: list[Veredito]) -> dict:
    conforme = sum(1 for item in vereditos if item.veredito == "conforme")
    desvio = sum(1 for item in vereditos if item.veredito == "desvio")
    nao_verificado = sum(1 for item in vereditos if item.veredito == "nao_verificado")
    por_severidade = {"critico": 0, "alto": 0, "medio": 0}
    for item in vereditos:
        if item.veredito == "desvio" and item.severidade in por_severidade:
            por_severidade[item.severidade] += 1
    return {
        "conforme": conforme,
        "desvio": desvio,
        "nao_verificado": nao_verificado,
        "por_severidade": por_severidade,
    }


def _nao_conformes(vereditos: list[Veredito]) -> list[Veredito]:
    itens = [item for item in vereditos if item.veredito != "conforme"]
    itens.sort(key=lambda item: _ORDEM.get(item.regra, 99))
    return itens


def _desvios_ordenados(vereditos: list[Veredito]) -> list[Veredito]:
    itens = [item for item in vereditos if item.veredito == "desvio"]
    itens.sort(key=lambda item: (_ORDEM_SEVERIDADE.get(item.severidade or "", 9), _ORDEM.get(item.regra, 99)))
    return itens


def _celula(valor: str) -> str:
    return valor.replace("|", "\\|").replace("\n", " ")


def _instante_json(instante: datetime) -> str:
    return _utc(instante).strftime("%Y-%m-%dT%H:%M:%SZ")


def _instante_md(instante: datetime) -> str:
    return _utc(instante).strftime("%Y-%m-%d %H:%M")


def _utc(instante: datetime) -> datetime:
    if instante.tzinfo is None:
        return instante.replace(tzinfo=timezone.utc)
    return instante.astimezone(timezone.utc)
