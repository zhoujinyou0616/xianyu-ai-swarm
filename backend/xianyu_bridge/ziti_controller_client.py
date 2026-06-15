"""Ziti Controller REST API client for on-demand identity creation.

Calls the Ziti Edge Management API to create mobile device identities
and retrieve their enrollment JWTs. Replaces the static JWT file pool
with dynamic on-demand provisioning when a pairing session is created.
"""
from __future__ import annotations

import json
import ssl
import threading
import time
import uuid
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from loguru import logger

from .config import Settings

_SESSION_LOCK = threading.Lock()
_CACHED_TOKEN: dict[str, Any] = {
    "token": "",
    "expires_at": 0.0,
}
_TOKEN_TTL = 600.0
_TOKEN_REFRESH_MARGIN = 60.0


def _ssl_context() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


def _authenticate(base_url: str, username: str, password: str) -> str:
    url = f"{base_url}/authenticate?method=password"
    body = json.dumps({"username": username, "password": password}).encode()
    req = Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    with urlopen(req, context=_ssl_context(), timeout=15) as resp:
        data = json.loads(resp.read())
    token = data.get("data", {}).get("token")
    if not token:
        raise RuntimeError(f"No token in auth response: {list(data.get('data', {}).keys())}")
    return token


def _get_session_token(settings: Settings) -> str:
    with _SESSION_LOCK:
        if _CACHED_TOKEN["token"] and time.monotonic() < _CACHED_TOKEN["expires_at"]:
            return _CACHED_TOKEN["token"]
        token = _authenticate(
            settings.openziti_controller_url,
            settings.openziti_controller_username,
            settings.openziti_controller_password,
        )
        _CACHED_TOKEN["token"] = token
        _CACHED_TOKEN["expires_at"] = time.monotonic() + _TOKEN_TTL - _TOKEN_REFRESH_MARGIN
        logger.info("Ziti Controller API: authenticated successfully")
        return token


def _invalidate_token() -> None:
    with _SESSION_LOCK:
        _CACHED_TOKEN["token"] = ""
        _CACHED_TOKEN["expires_at"] = 0.0


def _api_request(
    base_url: str, token: str, method: str, path: str, body: dict | None = None,
) -> dict[str, Any]:
    url = f"{base_url}{path}"
    data = json.dumps(body).encode() if body else None
    headers = {"Content-Type": "application/json", "zt-session": token}
    req = Request(url, data=data, headers=headers, method=method)
    with urlopen(req, context=_ssl_context(), timeout=15) as resp:
        return json.loads(resp.read())


def _get_enrollment_jwt(base_url: str, token: str, identity_id: str) -> str | None:
    try:
        resp = _api_request(base_url, token, "GET", f"/identities/{identity_id}/enrollments")
    except Exception as exc:
        logger.warning("Ziti Controller API: failed to fetch enrollments for {}: {}", identity_id, exc)
        return None
    enrollments = resp.get("data", [])
    if not enrollments:
        logger.warning("Ziti Controller API: no enrollments for identity {}", identity_id)
        return None
    jwt_text = enrollments[0].get("jwt")
    if not jwt_text:
        logger.warning("Ziti Controller API: enrollment has no JWT for identity {}", identity_id)
        return None
    return jwt_text


def create_mobile_identity(
    settings: Settings,
    session_id: str,
    runtime: dict[str, Any],
) -> dict[str, Any] | None:
    """Create a mobile identity via the Ziti Controller API and return a bootstrap dict.

    Returns None on any failure so the caller can fall back to the JWT file pool.
    """
    base_url = (settings.openziti_controller_url or "").strip()
    if not base_url:
        return None

    try:
        token = _get_session_token(settings)
    except Exception as exc:
        logger.warning("Ziti Controller API: authentication failed: {}", exc)
        return None

    name = f"xianyu-mobile-{uuid.uuid4().hex[:8]}"
    body = {
        "name": name,
        "type": "Device",
        "isAdmin": False,
        "roleAttributes": ["xianyu-backend-dialers"],
        "enrollment": {"ott": True},
    }

    try:
        resp = _api_request(base_url, token, "POST", "/identities", body)
    except HTTPError as exc:
        if exc.code == 401:
            logger.warning("Ziti Controller API: session expired, retrying")
            _invalidate_token()
            try:
                token = _get_session_token(settings)
                resp = _api_request(base_url, token, "POST", "/identities", body)
            except Exception as retry_exc:
                logger.warning("Ziti Controller API: retry failed: {}", retry_exc)
                return None
        else:
            logger.warning("Ziti Controller API: create identity failed (HTTP {}): {}", exc.code, exc.read()[:200] if hasattr(exc, 'read') else exc)
            return None
    except Exception as exc:
        logger.warning("Ziti Controller API: create identity failed: {}", exc)
        return None

    identity_id = resp.get("data", {}).get("id")
    if not identity_id:
        logger.warning("Ziti Controller API: no identity ID in response: {}", resp)
        return None

    jwt_text = _get_enrollment_jwt(base_url, token, identity_id)
    if not jwt_text:
        logger.warning("Ziti Controller API: deleting orphaned identity {}", identity_id)
        try:
            _api_request(base_url, token, "DELETE", f"/identities/{identity_id}")
        except Exception:
            pass
        return None

    logger.info("Ziti Controller API: created identity {} ({})", name, identity_id)
    return {
        "service_name": runtime["service_name"],
        "intercept_url": runtime["intercept_url"],
        "intercept_host": runtime["intercept_host"],
        "intercept_port": runtime["intercept_port"],
        "intercept_scheme": runtime["intercept_scheme"],
        "bootstrap_method": "enrollment_jwt",
        "enrollment_jwt": jwt_text,
    }
