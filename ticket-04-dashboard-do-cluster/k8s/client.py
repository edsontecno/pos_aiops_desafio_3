"""Fachada estritamente somente leitura para a API do Kubernetes."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Generic, Optional, TypeVar

from kubernetes import client, config
from kubernetes.client.exceptions import ApiException
from kubernetes.config.config_exception import ConfigException
from urllib3.exceptions import (
    ConnectTimeoutError,
    MaxRetryError,
    NewConnectionError,
    ReadTimeoutError,
    TimeoutError as Urllib3TimeoutError,
)

from k8s.models import (
    DeploymentSummary,
    EventSummary,
    PodSummary,
    ServiceSummary,
    normalize_deployments,
    normalize_events,
    normalize_pods,
    normalize_services,
)

T = TypeVar("T")


class ErrorKind(str, Enum):
    UNREACHABLE = "UNREACHABLE"
    AUTH_EXPIRED = "AUTH_EXPIRED"
    FORBIDDEN = "FORBIDDEN"
    CONFIG_ERROR = "CONFIG_ERROR"
    ERROR = "ERROR"


@dataclass(frozen=True)
class ContextInfo:
    context_name: str
    default_namespace: str
    cluster_name: str


@dataclass(frozen=True)
class ResourceResult(Generic[T]):
    data: Optional[T] = None
    error_kind: Optional[ErrorKind] = None
    error_message: Optional[str] = None
    warning: Optional[str] = None

    @property
    def ok(self) -> bool:
        return self.error_kind is None


def classify_k8s_error(
    exc: Exception,
    resource_label: str,
) -> tuple[ErrorKind, str]:
    """Classifica exceções da API/rede/kubeconfig em categorias explícitas."""
    if isinstance(exc, ConfigException):
        return (
            ErrorKind.CONFIG_ERROR,
            f"Não foi possível carregar o kubeconfig ou o current-context: {exc}",
        )

    if isinstance(exc, ApiException):
        status = getattr(exc, "status", None)
        if status == 401:
            return (
                ErrorKind.AUTH_EXPIRED,
                (
                    f"Credencial expirada ou inválida (401 Unauthorized) ao consultar {resource_label}. "
                    "Renove o token/login do cluster no terminal e atualize a página."
                ),
            )
        if status == 403:
            return (
                ErrorKind.FORBIDDEN,
                (
                    f"Permissão negada (403 Forbidden) para listar {resource_label} "
                    "com as credenciais atuais."
                ),
            )
        if status in (0, 502, 503, 504):
            return (
                ErrorKind.UNREACHABLE,
                (
                    f"Cluster inacessível ao consultar {resource_label}. "
                    "Verifique conectividade, VPN ou se o cluster local está em execução."
                ),
            )
        reason = getattr(exc, "reason", "") or str(exc)
        return (
            ErrorKind.ERROR,
            f"Erro da API Kubernetes ao listar {resource_label} (HTTP {status}): {reason}",
        )

    if isinstance(
        exc,
        (
            MaxRetryError,
            NewConnectionError,
            ConnectTimeoutError,
            ReadTimeoutError,
            Urllib3TimeoutError,
            TimeoutError,
            ConnectionError,
            OSError,
        ),
    ):
        return (
            ErrorKind.UNREACHABLE,
            (
                f"Cluster inacessível ou tempo limite excedido ao consultar {resource_label}. "
                "Verifique se o API server do current-context está acessível."
            ),
        )

    return (
        ErrorKind.ERROR,
        f"Erro inesperado ao consultar {resource_label}: {type(exc).__name__}",
    )


class K8sReadOnlyClient:
    """Cliente somente leitura vinculado exclusivamente ao current-context do kubeconfig."""

    def __init__(
        self,
        context_info: ContextInfo,
        core_v1: Any,
        apps_v1: Any,
        discovery_v1: Any,
        request_timeout: tuple[int, int] = (3, 5),
    ) -> None:
        self.context_info = context_info
        self._core_v1 = core_v1
        self._apps_v1 = apps_v1
        self._discovery_v1 = discovery_v1
        self._request_timeout = request_timeout

    @classmethod
    def from_kubeconfig(
        cls,
        config_file: Optional[str] = None,
        request_timeout: tuple[int, int] = (3, 5),
    ) -> ResourceResult["K8sReadOnlyClient"]:
        try:
            _, active_context = config.list_kube_config_contexts(
                config_file=config_file
            )
            if not active_context or not active_context.get("name"):
                return ResourceResult(
                    error_kind=ErrorKind.CONFIG_ERROR,
                    error_message=(
                        "Nenhum current-context definido no kubeconfig. "
                        "Configure um contexto ativo com `kubectl config use-context <contexto>`."
                    ),
                )

            context_name = str(active_context["name"])
            context_body = active_context.get("context") or {}
            default_namespace = str(context_body.get("namespace") or "default")
            cluster_name = str(context_body.get("cluster") or context_name)

            api_client = config.new_client_from_config(
                config_file=config_file,
                context=context_name,
            )
            context_info = ContextInfo(
                context_name=context_name,
                default_namespace=default_namespace,
                cluster_name=cluster_name,
            )
            return ResourceResult(
                data=cls(
                    context_info=context_info,
                    core_v1=client.CoreV1Api(api_client),
                    apps_v1=client.AppsV1Api(api_client),
                    discovery_v1=client.DiscoveryV1Api(api_client),
                    request_timeout=request_timeout,
                )
            )
        except Exception as exc:
            kind, message = classify_k8s_error(exc, "kubeconfig")
            return ResourceResult(error_kind=kind, error_message=message)

    def list_namespaces(self) -> ResourceResult[list[str]]:
        try:
            response = self._core_v1.list_namespace(
                _request_timeout=self._request_timeout
            )
            names = sorted(
                str(ns.metadata.name)
                for ns in (response.items or [])
                if getattr(ns, "metadata", None) and getattr(ns.metadata, "name", None)
            )
            return ResourceResult(data=names)
        except Exception as exc:
            kind, message = classify_k8s_error(exc, "namespaces")
            return ResourceResult(error_kind=kind, error_message=message)

    def list_pods(self, namespace: str) -> ResourceResult[list[PodSummary]]:
        try:
            response = self._core_v1.list_namespaced_pod(
                namespace=namespace,
                _request_timeout=self._request_timeout,
            )
            return ResourceResult(data=normalize_pods(response.items or []))
        except Exception as exc:
            kind, message = classify_k8s_error(exc, f"pods em '{namespace}'")
            return ResourceResult(error_kind=kind, error_message=message)

    def list_deployments(
        self, namespace: str
    ) -> ResourceResult[list[DeploymentSummary]]:
        try:
            response = self._apps_v1.list_namespaced_deployment(
                namespace=namespace,
                _request_timeout=self._request_timeout,
            )
            return ResourceResult(data=normalize_deployments(response.items or []))
        except Exception as exc:
            kind, message = classify_k8s_error(exc, f"deployments em '{namespace}'")
            return ResourceResult(error_kind=kind, error_message=message)

    def list_services(self, namespace: str) -> ResourceResult[list[ServiceSummary]]:
        try:
            svc_response = self._core_v1.list_namespaced_service(
                namespace=namespace,
                _request_timeout=self._request_timeout,
            )
        except Exception as exc:
            kind, message = classify_k8s_error(exc, f"services em '{namespace}'")
            return ResourceResult(error_kind=kind, error_message=message)

        endpoint_slices: list[Any] = []
        endpoints_available = True
        warning: Optional[str] = None
        try:
            eps_response = self._discovery_v1.list_namespaced_endpoint_slice(
                namespace=namespace,
                _request_timeout=self._request_timeout,
            )
            endpoint_slices = eps_response.items or []
        except Exception as exc:
            kind, message = classify_k8s_error(
                exc, f"endpointslices em '{namespace}'"
            )
            if kind == ErrorKind.FORBIDDEN:
                endpoints_available = False
                warning = message
            else:
                return ResourceResult(error_kind=kind, error_message=message)

        services = normalize_services(
            svc_response.items or [],
            endpoint_slices=endpoint_slices,
            endpoints_available=endpoints_available,
        )
        return ResourceResult(data=services, warning=warning)

    def list_events(self, namespace: str) -> ResourceResult[list[EventSummary]]:
        try:
            response = self._core_v1.list_namespaced_event(
                namespace=namespace,
                _request_timeout=self._request_timeout,
            )
            return ResourceResult(data=normalize_events(response.items or []))
        except Exception as exc:
            kind, message = classify_k8s_error(exc, f"events em '{namespace}'")
            return ResourceResult(error_kind=kind, error_message=message)
