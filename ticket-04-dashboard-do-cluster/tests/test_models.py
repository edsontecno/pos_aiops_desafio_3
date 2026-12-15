"""Testes unitários para normalização defensiva de recursos Kubernetes."""

from datetime import datetime, timezone
from types import SimpleNamespace

from k8s.models import (
    normalize_deployment,
    normalize_events,
    normalize_pod,
    normalize_services,
)


def test_normalize_deployment_missing_ready_replicas():
    dep = SimpleNamespace(
        metadata=SimpleNamespace(name="kube-news", namespace="kube-news-dev"),
        spec=SimpleNamespace(replicas=2),
        status=SimpleNamespace(ready_replicas=None, conditions=[]),
    )

    result = normalize_deployment(dep)

    assert result.name == "kube-news"
    assert result.namespace == "kube-news-dev"
    assert result.ready_replicas == 0
    assert result.desired_replicas == 2
    assert result.available == "Unknown"


def test_normalize_pod_crashloop_and_oomkilled():
    pod = SimpleNamespace(
        metadata=SimpleNamespace(name="api-1", namespace="fake-shop-dev"),
        spec=SimpleNamespace(
            containers=[SimpleNamespace(name="api", readiness_probe=object())]
        ),
        status=SimpleNamespace(
            phase="Running",
            conditions=[SimpleNamespace(type="Ready", status="False")],
            container_statuses=[
                SimpleNamespace(
                    ready=False,
                    restart_count=5,
                    state=SimpleNamespace(
                        waiting=SimpleNamespace(reason="CrashLoopBackOff"),
                        terminated=None,
                    ),
                    last_state=SimpleNamespace(
                        terminated=SimpleNamespace(reason="OOMKilled")
                    ),
                )
            ],
        ),
    )

    result = normalize_pod(pod)

    assert result.ready is False
    assert result.restarts == 5
    assert "CrashLoopBackOff" in result.reason
    assert "OOMKilled" in result.reason
    assert result.has_readiness_probe is True
    assert result.readiness_display == "Não pronto"


def test_normalize_pod_ready_without_readiness_probe():
    pod = SimpleNamespace(
        metadata=SimpleNamespace(name="web-1", namespace="kube-news-dev"),
        spec=SimpleNamespace(
            containers=[SimpleNamespace(name="web", readiness_probe=None)]
        ),
        status=SimpleNamespace(
            phase="Running",
            conditions=[SimpleNamespace(type="Ready", status="True")],
            container_statuses=[
                SimpleNamespace(
                    ready=True,
                    restart_count=0,
                    state=SimpleNamespace(waiting=None, terminated=None),
                    last_state=SimpleNamespace(terminated=None),
                )
            ],
        ),
    )

    result = normalize_pod(pod)

    assert result.ready is True
    assert result.has_readiness_probe is False
    assert "Pronto (K8s)" in result.readiness_display
    assert "sem readinessProbe" in result.readiness_display


def test_normalize_services_with_and_without_endpointslice():
    svc_with = SimpleNamespace(
        metadata=SimpleNamespace(name="kube-news", namespace="kube-news-dev"),
        spec=SimpleNamespace(
            type="ClusterIP",
            cluster_ip="10.96.0.10",
            ports=[SimpleNamespace(port=8080, protocol="TCP")],
        ),
    )
    svc_without = SimpleNamespace(
        metadata=SimpleNamespace(name="orphan-svc", namespace="kube-news-dev"),
        spec=SimpleNamespace(type="ClusterIP", cluster_ip="10.96.0.11", ports=[]),
    )

    eps_ready = SimpleNamespace(
        metadata=SimpleNamespace(
            labels={"kubernetes.io/service-name": "kube-news"}
        ),
        endpoints=[
            SimpleNamespace(
                addresses=["10.244.0.5", "10.244.0.6"],
                conditions=SimpleNamespace(ready=True),
            ),
            SimpleNamespace(
                addresses=["10.244.0.7"],
                conditions=SimpleNamespace(ready=False),
            ),
        ],
    )
    eps_empty = SimpleNamespace(
        metadata=SimpleNamespace(
            labels={"kubernetes.io/service-name": "orphan-svc"}
        ),
        endpoints=None,
    )

    results = normalize_services([svc_with, svc_without], [eps_ready, eps_empty])
    by_name = {s.name: s for s in results}

    assert by_name["kube-news"].ready_endpoints == 2
    assert by_name["kube-news"].has_endpoints is True
    assert by_name["orphan-svc"].ready_endpoints == 0
    assert by_name["orphan-svc"].has_endpoints is False
    assert "Sem endpoints" in by_name["orphan-svc"].endpoint_status


def test_normalize_events_sorted_most_recent_first():
    ev_old = SimpleNamespace(
        metadata=SimpleNamespace(
            creation_timestamp=datetime(2026, 1, 1, 10, 0, tzinfo=timezone.utc)
        ),
        last_timestamp=datetime(2026, 1, 1, 10, 5, tzinfo=timezone.utc),
        event_time=None,
        type="Normal",
        reason="Scheduled",
        involved_object=SimpleNamespace(kind="Pod", name="web-1"),
        message="Successfully assigned",
        count=1,
    )
    ev_new = SimpleNamespace(
        metadata=SimpleNamespace(
            creation_timestamp=datetime(2026, 1, 1, 11, 0, tzinfo=timezone.utc)
        ),
        last_timestamp=None,
        event_time=datetime(2026, 1, 1, 11, 10, tzinfo=timezone.utc),
        type="Warning",
        reason="BackOff",
        involved_object=SimpleNamespace(kind="Pod", name="api-1"),
        message="Back-off restarting failed container",
        count=3,
    )
    ev_no_ts = SimpleNamespace(
        metadata=SimpleNamespace(creation_timestamp=None),
        last_timestamp=None,
        event_time=None,
        type="Normal",
        reason="Created",
        involved_object=None,
        message="Created container",
        count=None,
    )

    results = normalize_events([ev_old, ev_no_ts, ev_new])

    assert [e.reason for e in results] == ["BackOff", "Scheduled", "Created"]
    assert results[0].involved_object == "Pod/api-1"
    assert results[2].count == 1
