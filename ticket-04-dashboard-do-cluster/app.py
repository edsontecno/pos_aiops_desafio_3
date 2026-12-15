"""Dashboard local somente leitura para triagem de clusters Kubernetes."""

from __future__ import annotations

from datetime import datetime
from typing import Iterable, TypeVar

import streamlit as st

from k8s.client import ErrorKind, K8sReadOnlyClient, ResourceResult

T = TypeVar("T")

st.set_page_config(
    page_title="Dashboard do Cluster Kubernetes (Somente Leitura)",
    page_icon="☸️",
    layout="wide",
)


@st.cache_resource(show_spinner=False)
def get_k8s_client() -> ResourceResult[K8sReadOnlyClient]:
    return K8sReadOnlyClient.from_kubeconfig()


def _matches_search(text: str, query: str) -> bool:
    if not query:
        return True
    return query.lower() in (text or "").lower()


def _render_error_banner(result: ResourceResult[object], context_name: str) -> None:
    if result.error_kind == ErrorKind.UNREACHABLE:
        st.error(
            f"**Cluster inacessível (`{context_name}`)** — {result.error_message}"
        )
    elif result.error_kind == ErrorKind.AUTH_EXPIRED:
        st.error(
            f"**Credencial expirada (`{context_name}`)** — {result.error_message}"
        )
    elif result.error_kind == ErrorKind.FORBIDDEN:
        st.warning(f"**Permissão negada (403)** — {result.error_message}")
    else:
        st.error(f"**Erro ao consultar recurso** — {result.error_message}")


def _render_deployments(
    k8s: K8sReadOnlyClient, namespace: str, search_query: str
) -> None:
    st.subheader("Deployments")
    res = k8s.list_deployments(namespace)
    if not res.ok:
        _render_error_banner(res, k8s.context_info.context_name)
        return

    items = [
        d for d in (res.data or []) if _matches_search(d.name, search_query)
    ]
    if not items:
        st.info("Nenhum Deployment encontrado com o filtro atual.")
        return

    rows = [
        {
            "Nome": d.name,
            "Prontas / Desejadas": f"{d.ready_replicas}/{d.desired_replicas}",
            "Available": d.available,
            "Mensagem": d.condition_message or "—",
        }
        for d in items
    ]
    st.dataframe(rows, use_container_width=True, hide_index=True)


def _render_pods(
    k8s: K8sReadOnlyClient, namespace: str, search_query: str
) -> None:
    st.subheader("Pods")
    st.caption(
        "Nota: **Pronto (K8s)** indica apenas o estado `Ready` reportado pelo kubelet — "
        "não garante que a aplicação esteja funcionalmente saudável, especialmente quando "
        "não há `readinessProbe` configurada."
    )
    res = k8s.list_pods(namespace)
    if not res.ok:
        _render_error_banner(res, k8s.context_info.context_name)
        return

    items = [
        p for p in (res.data or []) if _matches_search(p.name, search_query)
    ]
    if not items:
        st.info("Nenhum Pod encontrado com o filtro atual.")
        return

    rows = [
        {
            "Nome": p.name,
            "Fase": p.phase,
            "Prontidão (K8s)": p.readiness_display,
            "Containers": f"{p.ready_containers}/{p.total_containers}",
            "Reinícios": p.restarts,
            "Motivo / Falha": p.reason,
        }
        for p in items
    ]
    st.dataframe(rows, use_container_width=True, hide_index=True)


def _render_services(
    k8s: K8sReadOnlyClient, namespace: str, search_query: str
) -> None:
    st.subheader("Services & EndpointSlices")
    res = k8s.list_services(namespace)
    if not res.ok:
        _render_error_banner(res, k8s.context_info.context_name)
        return

    if res.warning:
        st.warning(f"**Aviso parcial (EndpointSlice)** — {res.warning}")

    items = [
        s for s in (res.data or []) if _matches_search(s.name, search_query)
    ]
    if not items:
        st.info("Nenhum Service encontrado com o filtro atual.")
        return

    rows = [
        {
            "Nome": s.name,
            "Tipo": s.service_type,
            "ClusterIP": s.cluster_ip,
            "Portas": s.ports,
            "Endpoints (EndpointSlice)": s.endpoint_status,
        }
        for s in items
    ]
    st.dataframe(rows, use_container_width=True, hide_index=True)


def _render_events(
    k8s: K8sReadOnlyClient, namespace: str, search_query: str
) -> None:
    st.subheader("Eventos Recentes")
    res = k8s.list_events(namespace)
    if not res.ok:
        _render_error_banner(res, k8s.context_info.context_name)
        return

    items = [
        e
        for e in (res.data or [])
        if _matches_search(
            f"{e.involved_object} {e.reason} {e.message}", search_query
        )
    ]
    if not items:
        st.info("Nenhum Evento encontrado com o filtro atual.")
        return

    rows = [
        {
            "Horário (UTC)": (
                e.timestamp.strftime("%Y-%m-%d %H:%M:%S")
                if e.timestamp
                else "—"
            ),
            "Tipo": e.event_type,
            "Motivo": e.reason,
            "Objeto": e.involved_object,
            "Contagem": e.count,
            "Mensagem": e.message,
        }
        for e in items[:50]
    ]
    st.dataframe(rows, use_container_width=True, hide_index=True)


@st.fragment(run_every="30s")
def render_namespace_panel(
    k8s: K8sReadOnlyClient, namespace: str, search_query: str
) -> None:
    col_info, col_btn = st.columns([4, 1])
    with col_info:
        now = datetime.now().strftime("%H:%M:%S")
        st.caption(
            f"Namespace ativo: `{namespace}` · Atualização automática a cada 30s · "
            f"Última coleta: **{now}**"
        )
    with col_btn:
        st.button("🔄 Atualizar agora", use_container_width=True)

    _render_deployments(k8s, namespace, search_query)
    _render_pods(k8s, namespace, search_query)
    _render_services(k8s, namespace, search_query)
    _render_events(k8s, namespace, search_query)


def main() -> None:
    st.title("☸️ Dashboard do Cluster Kubernetes")
    st.caption("Modo estritamente somente leitura · Conectado ao `current-context` do kubeconfig")

    client_res = get_k8s_client()
    if not client_res.ok or client_res.data is None:
        st.error(
            f"**Falha ao inicializar cliente Kubernetes** — {client_res.error_message}"
        )
        return

    k8s = client_res.data
    ctx = k8s.context_info

    st.info(
        f"**Contexto ativo:** `{ctx.context_name}` · "
        f"**Cluster:** `{ctx.cluster_name}` · "
        f"**Namespace padrão:** `{ctx.default_namespace}`"
    )

    ns_res = k8s.list_namespaces()
    col_ns, col_search = st.columns([2, 2])

    with col_ns:
        if ns_res.ok and ns_res.data:
            namespaces = ns_res.data
            default_idx = (
                namespaces.index(ctx.default_namespace)
                if ctx.default_namespace in namespaces
                else 0
            )
            selected_namespace = st.selectbox(
                "Namespace",
                options=namespaces,
                index=default_idx,
            )
        else:
            if ns_res.error_kind == ErrorKind.FORBIDDEN:
                st.warning(
                    "Sem permissão (403) para listar namespaces. "
                    f"Usando `{ctx.default_namespace}` como fallback — informe outro namespace abaixo se necessário."
                )
            elif ns_res.error_kind in (ErrorKind.UNREACHABLE, ErrorKind.AUTH_EXPIRED):
                _render_error_banner(ns_res, ctx.context_name)
            else:
                st.warning(ns_res.error_message or "Não foi possível listar namespaces.")

            selected_namespace = (
                st.text_input(
                    "Namespace (entrada manual)",
                    value=ctx.default_namespace,
                ).strip()
                or ctx.default_namespace
            )

    with col_search:
        search_query = st.text_input(
            "Buscar por nome",
            placeholder="Filtrar Pods, Deployments, Services e Events...",
        ).strip()

    st.divider()
    render_namespace_panel(k8s, selected_namespace, search_query)


if __name__ == "__main__":
    main()
