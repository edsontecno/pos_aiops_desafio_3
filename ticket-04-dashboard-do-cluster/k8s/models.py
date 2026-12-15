"""Modelos de dados e normalização defensiva de objetos da API do Kubernetes."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Iterable, Optional


@dataclass(frozen=True)
class PodSummary:
    name: str
    namespace: str
    phase: str
    ready: bool
    ready_containers: int
    total_containers: int
    restarts: int
    reason: str
    has_readiness_probe: bool

    @property
    def readiness_display(self) -> str:
        if self.ready:
            if not self.has_readiness_probe:
                return "Pronto (K8s) — sem readinessProbe"
            return "Pronto (K8s)"
        return "Não pronto"


@dataclass(frozen=True)
class DeploymentSummary:
    name: str
    namespace: str
    ready_replicas: int
    desired_replicas: int
    available: str
    condition_message: str


@dataclass(frozen=True)
class ServiceSummary:
    name: str
    namespace: str
    service_type: str
    cluster_ip: str
    ports: str
    ready_endpoints: Optional[int]
    has_endpoints: Optional[bool]
    endpoint_status: str


@dataclass(frozen=True)
class EventSummary:
    timestamp: Optional[datetime]
    event_type: str
    reason: str
    involved_object: str
    message: str
    count: int


def _safe_str(value: Any, default: str = "") -> str:
    if value is None:
        return default
    return str(value)


def _to_utc_datetime(value: Any) -> Optional[datetime]:
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                return parsed.replace(tzinfo=timezone.utc)
            return parsed.astimezone(timezone.utc)
        except ValueError:
            return None
    return None


def normalize_pod(pod: Any) -> PodSummary:
    metadata = getattr(pod, "metadata", None)
    spec = getattr(pod, "spec", None)
    status = getattr(pod, "status", None)

    name = _safe_str(getattr(metadata, "name", None), "<sem-nome>")
    namespace = _safe_str(getattr(metadata, "namespace", None), "")
    phase = _safe_str(getattr(status, "phase", None), "Unknown")

    spec_containers = getattr(spec, "containers", None) or []
    has_readiness_probe = any(
        getattr(container, "readiness_probe", None) is not None
        for container in spec_containers
    )

    container_statuses = getattr(status, "container_statuses", None) or []
    total_containers = len(spec_containers) or len(container_statuses)
    ready_containers = sum(
        1 for cs in container_statuses if bool(getattr(cs, "ready", False))
    )
    restarts = sum(
        int(getattr(cs, "restart_count", 0) or 0) for cs in container_statuses
    )

    # Condição Ready do Pod (fallback para todos os containers prontos)
    conditions = getattr(status, "conditions", None) or []
    ready_condition = next(
        (c for c in conditions if getattr(c, "type", None) == "Ready"),
        None,
    )
    if ready_condition is not None:
        ready = str(getattr(ready_condition, "status", "")).lower() == "true"
    else:
        ready = total_containers > 0 and ready_containers == total_containers

    reasons: list[str] = []
    for cs in container_statuses:
        state = getattr(cs, "state", None)
        waiting = getattr(state, "waiting", None) if state else None
        terminated = getattr(state, "terminated", None) if state else None

        if waiting and getattr(waiting, "reason", None):
            reasons.append(str(waiting.reason))
        elif terminated and getattr(terminated, "reason", None):
            reasons.append(str(terminated.reason))

        last_state = getattr(cs, "last_state", None)
        last_terminated = (
            getattr(last_state, "terminated", None) if last_state else None
        )
        if last_terminated and getattr(last_terminated, "reason", None):
            last_reason = str(last_terminated.reason)
            if last_reason not in reasons:
                reasons.append(f"último: {last_reason}")

    if not reasons:
        pod_reason = getattr(status, "reason", None)
        if pod_reason:
            reasons.append(str(pod_reason))

    return PodSummary(
        name=name,
        namespace=namespace,
        phase=phase,
        ready=ready,
        ready_containers=ready_containers,
        total_containers=total_containers,
        restarts=restarts,
        reason=", ".join(reasons) if reasons else "—",
        has_readiness_probe=has_readiness_probe,
    )


def normalize_pods(pods: Iterable[Any]) -> list[PodSummary]:
    return [normalize_pod(pod) for pod in (pods or [])]


def normalize_deployment(deployment: Any) -> DeploymentSummary:
    metadata = getattr(deployment, "metadata", None)
    spec = getattr(deployment, "spec", None)
    status = getattr(deployment, "status", None)

    name = _safe_str(getattr(metadata, "name", None), "<sem-nome>")
    namespace = _safe_str(getattr(metadata, "namespace", None), "")

    desired_raw = getattr(spec, "replicas", None)
    desired_replicas = int(desired_raw) if desired_raw is not None else 0

    ready_raw = getattr(status, "ready_replicas", None)
    ready_replicas = int(ready_raw) if ready_raw is not None else 0

    conditions = getattr(status, "conditions", None) or []
    available_cond = next(
        (c for c in conditions if getattr(c, "type", None) == "Available"),
        None,
    )
    if available_cond is not None:
        available = _safe_str(getattr(available_cond, "status", None), "Unknown")
        condition_message = _safe_str(getattr(available_cond, "message", None), "")
    else:
        available = "Unknown"
        condition_message = ""

    return DeploymentSummary(
        name=name,
        namespace=namespace,
        ready_replicas=ready_replicas,
        desired_replicas=desired_replicas,
        available=available,
        condition_message=condition_message,
    )


def normalize_deployments(deployments: Iterable[Any]) -> list[DeploymentSummary]:
    return [normalize_deployment(dep) for dep in (deployments or [])]


def count_ready_endpoints_by_service(endpoint_slices: Iterable[Any]) -> dict[str, int]:
    """Agrupa endereços prontos por Service via label kubernetes.io/service-name."""
    counts: dict[str, int] = {}
    for eps in endpoint_slices or []:
        metadata = getattr(eps, "metadata", None)
        labels = getattr(metadata, "labels", None) or {}
        service_name = labels.get("kubernetes.io/service-name")
        if not service_name:
            continue

        endpoints = getattr(eps, "endpoints", None) or []
        ready_count = 0
        for endpoint in endpoints:
            conditions = getattr(endpoint, "conditions", None)
            is_ready = getattr(conditions, "ready", None) if conditions else None
            # Na API EndpointSlice, conditions.ready ausente (None) significa pronto; False significa não pronto.
            if is_ready is False:
                continue
            addresses = getattr(endpoint, "addresses", None) or []
            ready_count += len(addresses)

        counts[service_name] = counts.get(service_name, 0) + ready_count
    return counts


def normalize_service(
    service: Any,
    ready_endpoints: Optional[int],
) -> ServiceSummary:
    metadata = getattr(service, "metadata", None)
    spec = getattr(service, "spec", None)

    name = _safe_str(getattr(metadata, "name", None), "<sem-nome>")
    namespace = _safe_str(getattr(metadata, "namespace", None), "")
    service_type = _safe_str(getattr(spec, "type", None), "ClusterIP")
    cluster_ip = _safe_str(getattr(spec, "cluster_ip", None), "None")

    raw_ports = getattr(spec, "ports", None) or []
    port_parts: list[str] = []
    for p in raw_ports:
        port = getattr(p, "port", None)
        protocol = getattr(p, "protocol", "TCP") or "TCP"
        if port is not None:
            port_parts.append(f"{port}/{protocol}")
    ports = ", ".join(port_parts) if port_parts else "—"

    if ready_endpoints is None:
        has_endpoints: Optional[bool] = None
        endpoint_status = "Indisponível (EndpointSlice sem permissão)"
    elif ready_endpoints > 0:
        has_endpoints = True
        endpoint_status = f"Com endpoints ({ready_endpoints})"
    else:
        has_endpoints = False
        endpoint_status = "Sem endpoints (0)"

    return ServiceSummary(
        name=name,
        namespace=namespace,
        service_type=service_type,
        cluster_ip=cluster_ip,
        ports=ports,
        ready_endpoints=ready_endpoints,
        has_endpoints=has_endpoints,
        endpoint_status=endpoint_status,
    )


def normalize_services(
    services: Iterable[Any],
    endpoint_slices: Optional[Iterable[Any]] = None,
    endpoints_available: bool = True,
) -> list[ServiceSummary]:
    counts = (
        count_ready_endpoints_by_service(endpoint_slices or [])
        if endpoints_available
        else {}
    )
    result: list[ServiceSummary] = []
    for svc in services or []:
        metadata = getattr(svc, "metadata", None)
        name = _safe_str(getattr(metadata, "name", None), "<sem-nome>")
        ready_count: Optional[int] = counts.get(name, 0) if endpoints_available else None
        result.append(normalize_service(svc, ready_count))
    return result


def normalize_event(event: Any) -> EventSummary:
    metadata = getattr(event, "metadata", None)
    involved = getattr(event, "involved_object", None)

    timestamp = (
        _to_utc_datetime(getattr(event, "last_timestamp", None))
        or _to_utc_datetime(getattr(event, "event_time", None))
        or _to_utc_datetime(getattr(metadata, "creation_timestamp", None))
    )

    event_type = _safe_str(getattr(event, "type", None), "Normal")
    reason = _safe_str(getattr(event, "reason", None), "—")
    kind = _safe_str(getattr(involved, "kind", None), "")
    obj_name = _safe_str(getattr(involved, "name", None), "")
    involved_object = f"{kind}/{obj_name}".strip("/") or "—"
    message = _safe_str(getattr(event, "message", None), "")
    count = int(getattr(event, "count", None) or 1)

    return EventSummary(
        timestamp=timestamp,
        event_type=event_type,
        reason=reason,
        involved_object=involved_object,
        message=message,
        count=count,
    )


def normalize_events(events: Iterable[Any]) -> list[EventSummary]:
    normalized = [normalize_event(ev) for ev in (events or [])]
    epoch = datetime.min.replace(tzinfo=timezone.utc)
    normalized.sort(key=lambda item: item.timestamp or epoch, reverse=True)
    return normalized
