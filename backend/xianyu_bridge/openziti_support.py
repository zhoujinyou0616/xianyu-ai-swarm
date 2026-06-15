from __future__ import annotations

import base64
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from loguru import logger

from .config import Settings, get_settings

_MONKEYPATCH_INSTALLED = False
_RUNTIME_LOCK = threading.Lock()
_RUNTIME_STATE: dict[str, Any] = {
    "attempted": False,
    "installed": False,
    "reason": "not-initialized",
}
_PROXY_THREAD: threading.Thread | None = None
_PROXY_STOP = threading.Event()
_BOOTSTRAP_LOCK = threading.Lock()
_SESSION_BOOTSTRAPS: dict[str, dict[str, Any]] = {}
_USED_MARKER_SUFFIX = ".used"


def _clean_path(raw_path: str) -> Path | None:
    value = (raw_path or "").strip()
    if not value:
        return None
    return Path(value).expanduser()


def _read_text_file(raw_path: str) -> str:
    path = _clean_path(raw_path)
    if not path:
        return ""
    try:
        return path.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        logger.warning("OpenZiti bootstrap file not found: {}", path)
    except OSError as exc:
        logger.warning("Failed to read OpenZiti bootstrap file {}: {}", path, exc)
    return ""


def _format_url(*, scheme: str, host: str, port: int) -> str:
    default_port = 443 if scheme == "https" else 80
    if port == default_port:
        return f"{scheme}://{host}"
    return f"{scheme}://{host}:{port}"


def _marker_path(source: Path) -> Path:
    return source.with_name(f"{source.name}{_USED_MARKER_SUFFIX}")


def _runtime_snapshot() -> dict[str, Any]:
    with _RUNTIME_LOCK:
        return dict(_RUNTIME_STATE)


def _set_runtime_state(*, attempted: bool, installed: bool, reason: str) -> None:
    global _MONKEYPATCH_INSTALLED

    with _RUNTIME_LOCK:
        _RUNTIME_STATE.update(
            {
                "attempted": attempted,
                "installed": installed,
                "reason": reason,
            }
        )
    _MONKEYPATCH_INSTALLED = installed


def reset_openziti_runtime_state() -> None:
    _set_runtime_state(attempted=False, installed=False, reason="not-initialized")
    with _BOOTSTRAP_LOCK:
        _SESSION_BOOTSTRAPS.clear()


def set_openziti_runtime_state(installed: bool, reason: str = "manual") -> None:
    _set_runtime_state(attempted=True, installed=installed, reason=reason)


def _resolve_runtime_config(settings: Settings) -> dict[str, Any]:
    enabled = bool(settings.openziti_enabled)
    service_name = (settings.openziti_service_name or "").strip()
    bind_host = (settings.openziti_bind_host or "127.0.0.1").strip() or "127.0.0.1"
    bind_port = int(settings.openziti_bind_port or 13090)
    intercept_scheme = (settings.openziti_intercept_scheme or "http").strip().lower() or "http"
    intercept_host = (settings.openziti_intercept_host or "").strip()
    intercept_port = int(settings.openziti_intercept_port or settings.bridge_port)
    identity_path = _clean_path(settings.openziti_identity_path)
    identity_exists = bool(identity_path and identity_path.is_file())
    intercept_url = (
        _format_url(scheme=intercept_scheme, host=intercept_host, port=intercept_port)
        if intercept_host
        else ""
    )

    issues: list[str] = []
    if enabled and not service_name:
        issues.append("missing service name")
    if enabled and not identity_exists:
        issues.append("missing server identity")
    if enabled and not intercept_host:
        issues.append("missing intercept host")

    return {
        "enabled": enabled,
        "configured": enabled and not issues,
        "service_name": service_name,
        "bind_host": bind_host,
        "bind_port": bind_port,
        "intercept_scheme": intercept_scheme,
        "intercept_host": intercept_host,
        "intercept_port": intercept_port,
        "intercept_url": intercept_url,
        "identity_path": str(identity_path) if identity_path else "",
        "issues": issues,
    }


def get_openziti_runtime_status(settings: Settings | None = None) -> dict[str, Any]:
    settings = settings or get_settings()
    runtime = _resolve_runtime_config(settings)
    state = _runtime_snapshot()
    ready = runtime["configured"] and state["installed"]

    return {
        **runtime,
        "ready": ready,
        "attempted": state["attempted"],
        "installed": state["installed"],
        "reason": state["reason"],
    }


def _identity_bootstrap(runtime: dict[str, Any], settings: Settings) -> dict[str, Any] | None:
    identity_json = _read_text_file(settings.openziti_mobile_identity_path)
    if not identity_json:
        return None
    return {
        "service_name": runtime["service_name"],
        "intercept_url": runtime["intercept_url"],
        "intercept_host": runtime["intercept_host"],
        "intercept_port": runtime["intercept_port"],
        "intercept_scheme": runtime["intercept_scheme"],
        "bootstrap_method": "identity_json",
        "identity_json_b64": base64.b64encode(identity_json.encode("utf-8")).decode("ascii"),
    }


def _iter_enrollment_jwt_sources(raw_path: str) -> list[Path]:
    path = _clean_path(raw_path)
    if not path:
        return []
    if path.is_dir():
        candidates = [
            child
            for child in sorted(path.iterdir(), key=lambda item: item.name.lower())
            if child.is_file() and not child.name.endswith(_USED_MARKER_SUFFIX)
        ]
        return [child for child in candidates if not _marker_path(child).exists()]
    if path.is_file() and not _marker_path(path).exists():
        return [path]
    return []


def _build_enrollment_bootstrap(runtime: dict[str, Any], source: Path) -> dict[str, Any] | None:
    enrollment_jwt = _read_text_file(str(source))
    if not enrollment_jwt:
        return None
    return {
        "service_name": runtime["service_name"],
        "intercept_url": runtime["intercept_url"],
        "intercept_host": runtime["intercept_host"],
        "intercept_port": runtime["intercept_port"],
        "intercept_scheme": runtime["intercept_scheme"],
        "bootstrap_method": "enrollment_jwt",
        "enrollment_jwt": enrollment_jwt,
    }


def _peek_openziti_pairing_bootstrap(settings: Settings) -> dict[str, Any] | None:
    runtime = get_openziti_runtime_status(settings)
    if not runtime["ready"]:
        return None

    if (settings.openziti_controller_url or "").strip():
        return {"_peek": True}

    jwt_sources = _iter_enrollment_jwt_sources(settings.openziti_mobile_enrollment_jwt_path)
    if jwt_sources:
        return _build_enrollment_bootstrap(runtime, jwt_sources[0])

    return _identity_bootstrap(runtime, settings)


def reserve_openziti_pairing_bootstrap(
    session_id: str,
    settings: Settings | None = None,
) -> dict[str, Any] | None:
    settings = settings or get_settings()
    runtime = get_openziti_runtime_status(settings)
    if not runtime["ready"]:
        return None

    with _BOOTSTRAP_LOCK:
        reserved = _SESSION_BOOTSTRAPS.get(session_id)
        if reserved is not None:
            return dict(reserved)

        # Tier 1: Try Ziti Controller API for on-demand identity creation
        controller_url = (settings.openziti_controller_url or "").strip()
        if controller_url:
            try:
                from .ziti_controller_client import create_mobile_identity

                api_bootstrap = create_mobile_identity(settings, session_id, runtime)
                if api_bootstrap is not None:
                    _SESSION_BOOTSTRAPS[session_id] = api_bootstrap
                    return dict(api_bootstrap)
            except Exception as exc:
                logger.warning(
                    "Ziti Controller API failed for session {}, falling back to file pool: {}",
                    session_id,
                    exc,
                )

        # Tier 2: Fall back to JWT file pool
        jwt_sources = _iter_enrollment_jwt_sources(settings.openziti_mobile_enrollment_jwt_path)
        if jwt_sources:
            source = jwt_sources[0]
            bootstrap = _build_enrollment_bootstrap(runtime, source)
            if bootstrap:
                marker = _marker_path(source)
                marker.write_text(
                    f"session_id={session_id}\nreserved_at={datetime.now(timezone.utc).isoformat()}",
                    encoding="utf-8",
                )
                _SESSION_BOOTSTRAPS[session_id] = bootstrap
                return dict(bootstrap)

        bootstrap = _identity_bootstrap(runtime, settings)
        if bootstrap:
            _SESSION_BOOTSTRAPS[session_id] = bootstrap
            return dict(bootstrap)

    return None


def get_openziti_pairing_bootstrap(
    settings: Settings | None = None,
    *,
    session_id: str | None = None,
) -> dict[str, Any] | None:
    settings = settings or get_settings()
    if session_id:
        with _BOOTSTRAP_LOCK:
            reserved = _SESSION_BOOTSTRAPS.get(session_id)
        if reserved is not None:
            return dict(reserved)
    return _peek_openziti_pairing_bootstrap(settings)


def discard_openziti_pairing_bootstrap(session_id: str) -> None:
    with _BOOTSTRAP_LOCK:
        _SESSION_BOOTSTRAPS.pop(session_id, None)


def get_openziti_pairing_meta(settings: Settings | None = None) -> dict[str, Any]:
    settings = settings or get_settings()
    runtime = get_openziti_runtime_status(settings)
    bootstrap = _peek_openziti_pairing_bootstrap(settings)
    has_api = bool((settings.openziti_controller_url or "").strip())
    ready = bootstrap is not None
    method = None
    if ready and isinstance(bootstrap, dict):
        if bootstrap.get("_peek"):
            method = "enrollment_jwt"
        else:
            method = bootstrap.get("bootstrap_method")
    return {
        **runtime,
        "pairing_bootstrap_ready": ready,
        "bootstrap_method": method,
    }


def install_openziti_monkeypatch(settings: Settings | None = None) -> dict[str, Any]:
    settings = settings or get_settings()
    runtime = _resolve_runtime_config(settings)
    if not runtime["enabled"]:
        _set_runtime_state(attempted=False, installed=False, reason="disabled")
        return {**get_openziti_runtime_status(settings)}
    if not runtime["configured"]:
        logger.warning("OpenZiti is enabled but not ready: {}", ", ".join(runtime["issues"]))
        _set_runtime_state(
            attempted=True,
            installed=False,
            reason=",".join(runtime["issues"]) or "invalid-config",
        )
        return {**get_openziti_runtime_status(settings)}
    if _MONKEYPATCH_INSTALLED:
        _set_runtime_state(attempted=True, installed=True, reason="already-installed")
        return {**get_openziti_runtime_status(settings)}

    # Windows Python SDK cannot host services (ztx.bind() fails with OSError).
    # Service hosting is done on the Linux server via SSH tunnel + ziti host.
    # We only verify the identity file exists so the pairing API returns bootstrap info.
    identity_path = Path(runtime["identity_path"])
    if identity_path.is_file():
        logger.info(
            "OpenZiti configured for server-side hosting: service={}, identity={}",
            runtime["service_name"],
            identity_path,
        )
        _set_runtime_state(attempted=True, installed=True, reason="server-host")
    else:
        logger.warning("OpenZiti identity file not found: {}", identity_path)
        _set_runtime_state(attempted=True, installed=False, reason="identity-not-found")
    return {**get_openziti_runtime_status(settings)}


