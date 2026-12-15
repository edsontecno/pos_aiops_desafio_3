"""Testes unitários do K8sReadOnlyClient cobrindo os 3 cenários de falha."""

from types import SimpleNamespace
from unittest.mock import MagicMock

from kubernetes.client.exceptions import ApiException
from urllib3.exceptions import MaxRetryError

from k8s.client import ContextInfo, ErrorKind, K8sReadOnlyClient


def _make_client():
    core_v1 = MagicMock()
    apps_v1 = MagicMock()
    discovery_v1 = MagicMock()
    ctx = ContextInfo(
        context_name="kind-local",
        default_namespace="default",
        cluster_name="kind-local",
    )
    return (
        K8sReadOnlyClient(
            context_info=ctx,
            core_v1=core_v1,
            apps_v1=apps_v1,
            discovery_v1=discovery_v1,
            request_timeout=(2, 3),
        ),
        core_v1,
        apps_v1,
        discovery_v1,
    )


def test_cluster_unreachable_returns_unreachable():
    k8s, core_v1, _, _ = _make_client()
    core_v1.list_namespaced_pod.side_effect = MaxRetryError(
        pool=None, url="https://127.0.0.1:6443/api/v1/namespaces/default/pods"
    )

    result = k8s.list_pods("default")

    assert result.ok is False
    assert result.error_kind == ErrorKind.UNREACHABLE
    assert "inacessível" in (result.error_message or "").lower()


def test_expired_credentials_returns_auth_expired():
    k8s, _, apps_v1, _ = _make_client()
    apps_v1.list_namespaced_deployment.side_effect = ApiException(
        status=401, reason="Unauthorized"
    )

    result = k8s.list_deployments("default")

    assert result.ok is False
    assert result.error_kind == ErrorKind.AUTH_EXPIRED
    assert "401" in (result.error_message or "")


def test_partial_forbidden_isolates_only_denied_resource():
    k8s, core_v1, _, discovery_v1 = _make_client()

    core_v1.list_namespaced_pod.return_value = SimpleNamespace(
        items=[
            SimpleNamespace(
                metadata=SimpleNamespace(name="web-1", namespace="kube-news-dev"),
                spec=SimpleNamespace(containers=[]),
                status=SimpleNamespace(phase="Running", conditions=[], container_statuses=[]),
            )
        ]
    )
    core_v1.list_namespaced_event.side_effect = ApiException(
        status=403, reason="Forbidden"
    )
    core_v1.list_namespaced_service.return_value = SimpleNamespace(
        items=[
            SimpleNamespace(
                metadata=SimpleNamespace(name="kube-news", namespace="kube-news-dev"),
                spec=SimpleNamespace(type="ClusterIP", cluster_ip="10.96.0.1", ports=[]),
            )
        ]
    )
    discovery_v1.list_namespaced_endpoint_slice.side_effect = ApiException(
        status=403, reason="Forbidden"
    )

    pods_res = k8s.list_pods("kube-news-dev")
    events_res = k8s.list_events("kube-news-dev")
    services_res = k8s.list_services("kube-news-dev")

    assert pods_res.ok is True
    assert len(pods_res.data or []) == 1

    assert events_res.ok is False
    assert events_res.error_kind == ErrorKind.FORBIDDEN

    # Services continua acessível mesmo com EndpointSlice retornando 403
    assert services_res.ok is True
    assert len(services_res.data or []) == 1
    assert services_res.warning is not None
    assert "403" in services_res.warning
    assert services_res.data[0].ready_endpoints is None


def test_list_namespaces_forbidden():
    k8s, core_v1, _, _ = _make_client()
    core_v1.list_namespace.side_effect = ApiException(status=403, reason="Forbidden")

    result = k8s.list_namespaces()

    assert result.ok is False
    assert result.error_kind == ErrorKind.FORBIDDEN
