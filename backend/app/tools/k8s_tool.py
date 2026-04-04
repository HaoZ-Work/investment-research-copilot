"""Read-only Kubernetes tooling for Copilot self-check."""

from datetime import UTC, datetime
from typing import Any

import httpx

from app.core.config import settings

try:
    from kubernetes import client, config
    from kubernetes.client import ApiException
    from kubernetes.config.config_exception import ConfigException
except Exception:  # pragma: no cover - local fallback when dependency is absent
    client = None
    config = None
    ApiException = Exception
    ConfigException = Exception


def _load_kubernetes_client() -> tuple[Any | None, str | None]:
    if client is None or config is None:
        return None, "kubernetes python client is not installed"

    try:
        config.load_incluster_config()
    except ConfigException:
        try:
            config.load_kube_config()
        except Exception as exc:
            return None, f"k8s config unavailable: {exc}"
    except Exception as exc:
        return None, f"failed to load in-cluster k8s config: {exc}"

    try:
        return client.CoreV1Api(), None
    except Exception as exc:
        return None, f"failed to create Kubernetes CoreV1Api client: {exc}"


def _pod_app_name(pod: Any) -> str:
    labels = pod.metadata.labels or {}
    if labels.get("app"):
        return labels["app"]
    name = pod.metadata.name or ""
    for app_name in ("backend", "frontend", "postgres"):
        if name.startswith(app_name):
            return app_name
    return "unknown"


def _pod_ready(pod: Any) -> bool:
    statuses = (pod.status.container_statuses or []) if pod.status else []
    return bool(statuses) and all(bool(status.ready) for status in statuses)


def _pod_restart_count(pod: Any) -> int:
    statuses = (pod.status.container_statuses or []) if pod.status else []
    return sum(int(status.restart_count or 0) for status in statuses)


def _object_age_seconds(created_at: datetime | None) -> int | None:
    if created_at is None:
        return None
    now = datetime.now(tz=UTC)
    return max(0, int((now - created_at).total_seconds()))


async def _probe_backend_health() -> dict[str, Any]:
    url = settings.copilot_backend_health_url
    try:
        async with httpx.AsyncClient(timeout=5) as http_client:
            response = await http_client.get(url)
        return {
            "ok": response.status_code == 200,
            "url": url,
            "status_code": response.status_code,
        }
    except Exception as exc:
        return {
            "ok": False,
            "url": url,
            "status_code": None,
            "error": str(exc),
        }


def _overall_status(
    pods: list[dict[str, Any]],
    services: list[dict[str, Any]],
    pvcs: list[dict[str, Any]],
    warning_events: list[dict[str, Any]],
    backend_health: dict[str, Any],
) -> str:
    expected_apps = {"backend", "frontend", "postgres"}
    ready_apps = {pod["app"] for pod in pods if pod["ready"]}
    service_names = {service["name"] for service in services}

    if not pods or not expected_apps.issubset(ready_apps):
        return "unhealthy"
    if not {"backend", "frontend", "postgres"}.issubset(service_names):
        return "unhealthy"
    if any(pvc["status"] != "Bound" for pvc in pvcs):
        return "unhealthy"
    if not backend_health.get("ok"):
        return "unhealthy"

    if warning_events or any(pod["restart_count"] > 0 for pod in pods):
        return "degraded"
    return "healthy"


async def check_copilot_k8s_status(**_: Any) -> dict[str, Any]:
    """Inspect only the local Copilot namespace with namespace-scoped read-only access."""
    namespace = settings.copilot_k8s_namespace
    api, load_error = _load_kubernetes_client()
    if api is None:
        return {
            "namespace": namespace,
            "overall_status": "k8s_unavailable",
            "pods": [],
            "services": [],
            "pvcs": [],
            "warning_events": [],
            "backend_health": {
                "ok": False,
                "url": settings.copilot_backend_health_url,
                "status_code": None,
            },
            "error": load_error,
        }

    try:
        pod_items = api.list_namespaced_pod(namespace=namespace).items
        service_items = api.list_namespaced_service(namespace=namespace).items
        pvc_items = api.list_namespaced_persistent_volume_claim(namespace=namespace).items
        event_items = api.list_namespaced_event(namespace=namespace).items
    except ApiException as exc:
        return {
            "namespace": namespace,
            "overall_status": "k8s_unavailable",
            "pods": [],
            "services": [],
            "pvcs": [],
            "warning_events": [],
            "backend_health": {
                "ok": False,
                "url": settings.copilot_backend_health_url,
                "status_code": None,
            },
            "error": f"k8s API error: {exc}",
        }

    pods = [
        {
            "name": pod.metadata.name,
            "app": _pod_app_name(pod),
            "phase": pod.status.phase if pod.status else "Unknown",
            "ready": _pod_ready(pod),
            "restart_count": _pod_restart_count(pod),
            "node": pod.spec.node_name if pod.spec else None,
            "age_seconds": _object_age_seconds(pod.metadata.creation_timestamp),
        }
        for pod in pod_items
    ]

    services = [
        {
            "name": service.metadata.name,
            "type": service.spec.type if service.spec else None,
            "cluster_ip": service.spec.cluster_ip if service.spec else None,
            "ports": [
                {
                    "name": port.name,
                    "port": port.port,
                    "target_port": port.target_port,
                }
                for port in (service.spec.ports or [])
            ]
            if service.spec
            else [],
        }
        for service in service_items
    ]

    pvcs = [
        {
            "name": pvc.metadata.name,
            "status": pvc.status.phase if pvc.status else "Unknown",
            "storage_class": pvc.spec.storage_class_name if pvc.spec else None,
            "capacity": (pvc.status.capacity or {}).get("storage") if pvc.status else None,
        }
        for pvc in pvc_items
    ]

    warning_events = [
        {
            "type": event.type,
            "reason": event.reason,
            "message": event.message,
            "object": event.involved_object.name if event.involved_object else None,
            "count": event.count,
            "last_timestamp": (
                event.last_timestamp.isoformat()
                if event.last_timestamp
                else None
            ),
        }
        for event in event_items
        if event.type == "Warning"
    ][-20:]

    backend_health = await _probe_backend_health()

    return {
        "namespace": namespace,
        "overall_status": _overall_status(
            pods=pods,
            services=services,
            pvcs=pvcs,
            warning_events=warning_events,
            backend_health=backend_health,
        ),
        "pods": pods,
        "services": services,
        "pvcs": pvcs,
        "warning_events": warning_events,
        "backend_health": backend_health,
    }
