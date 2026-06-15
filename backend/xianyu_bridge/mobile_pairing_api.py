from __future__ import annotations

import io
import ipaddress
import json
import re
import secrets
import socket
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlparse

from fastapi import Depends, HTTPException, Request
from loguru import logger
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .config import get_settings
from .mobile_models import MobileDevice, MobilePairingSession
from .cloudflare_tunnel import get_tunnel_url as _get_cf_tunnel_url
from .openziti_support import (
    discard_openziti_pairing_bootstrap,
    get_openziti_pairing_bootstrap,
    get_openziti_pairing_meta,
    reserve_openziti_pairing_bootstrap,
)

settings = get_settings()
LOCAL_REQUEST_HOSTS = {"127.0.0.1", "localhost", "0.0.0.0", "::1"}
TAILNET_IPV4_RANGE = ipaddress.ip_network("100.64.0.0/10")


class CreateMobilePairingRequest(BaseModel):
    bridge_url: str | None = None
    label: str | None = None


class ClaimMobilePairingRequest(BaseModel):
    session_id: str
    pairing_token: str
    device_name: str
    device_model: str | None = None
    device_brand: str | None = None
    app_version: str | None = None
    platform: str = "android"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _clean_base_url(url: str) -> str:
    value = (url or "").strip().rstrip("/")
    if not value:
        return ""

    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise HTTPException(status_code=400, detail="bridge_url must be a valid http(s) URL")
    return value


def _append_candidate(candidates: list[str], seen: set[str], url: str) -> None:
    clean = _clean_base_url(url)
    if not clean or clean in seen:
        return
    candidates.append(clean)
    seen.add(clean)


def _format_base_url(scheme: str, host: str, port: int | None) -> str:
    default_port = 443 if scheme == "https" else 80 if scheme == "http" else None
    if not port or port == default_port:
        return f"{scheme}://{host}"
    return f"{scheme}://{host}:{port}"


def _configured_public_base_url() -> str | None:
    public_url = _clean_base_url(settings.bridge_public_base_url or "")
    return public_url or None


def _is_tailnet_ipv4(ip: str) -> bool:
    try:
        return ipaddress.ip_address(ip) in TAILNET_IPV4_RANGE
    except ValueError:
        return False


def _collect_local_ipv4_addresses() -> list[str]:
    candidates: list[str] = []
    seen: set[str] = set()

    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, family=socket.AF_INET):
            ip = info[4][0]
            if ip not in seen:
                candidates.append(ip)
                seen.add(ip)
    except OSError:
        pass

    if sys.platform.startswith("win"):
        try:
            result = subprocess.run(
                ["ipconfig"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="ignore",
                timeout=3,
                check=False,
            )
            for match in re.finditer(r"IPv4[^:：]*[:：]\s*([0-9]+\.[0-9]+\.[0-9]+\.[0-9]+)", result.stdout):
                ip = match.group(1)
                if ip not in seen:
                    candidates.append(ip)
                    seen.add(ip)
        except (OSError, subprocess.SubprocessError):
            pass

    return candidates


def _guess_mobile_base_urls(request: Request) -> list[str]:
    scheme = request.url.scheme or "http"
    port = request.url.port or settings.bridge_port
    candidates: list[str] = []
    seen: set[str] = set()
    openziti_meta = get_openziti_pairing_meta(settings)

    # Cloudflare Tunnel URL (highest priority when active)
    cf_url = _get_cf_tunnel_url()
    if cf_url:
        _append_candidate(candidates, seen, cf_url)

    if openziti_meta["pairing_bootstrap_ready"] and openziti_meta["intercept_url"]:
        _append_candidate(candidates, seen, openziti_meta["intercept_url"])

    public_base_url = _configured_public_base_url()
    if public_base_url:
        _append_candidate(candidates, seen, public_base_url)

    request_host = (request.url.hostname or "").strip()
    if request_host and request_host not in LOCAL_REQUEST_HOSTS:
        _append_candidate(candidates, seen, _format_base_url(scheme, request_host, request.url.port))

    try:
        tailnet_urls: list[str] = []
        lan_urls: list[str] = []
        for ip in _collect_local_ipv4_addresses():
            if ip.startswith("127.") or ip.startswith("169.254."):
                continue
            if _is_tailnet_ipv4(ip):
                tailnet_urls.append(f"http://{ip}:{port}")
                continue
            try:
                if ipaddress.ip_address(ip).is_private:
                    lan_urls.append(f"http://{ip}:{port}")
            except ValueError:
                continue
        for url in tailnet_urls:
            _append_candidate(candidates, seen, url)
        for url in lan_urls:
            _append_candidate(candidates, seen, url)
    except OSError:
        pass

    if not candidates:
        fallback = _format_base_url(scheme, request_host or "127.0.0.1", port)
        _append_candidate(candidates, seen, fallback)

    return candidates


def _expire_stale_pairings(db: Session) -> None:
    now = _now()
    stale = (
        db.query(MobilePairingSession)
        .filter(MobilePairingSession.status == "pending")
        .all()
    )
    if not stale:
        return

    for session in stale:
        expires_at = _as_utc(session.expires_at)
        if not expires_at or expires_at >= now:
            continue
        session.status = "expired"
        session.updated_at = now
        discard_openziti_pairing_bootstrap(session.id)
    db.commit()


def _generate_qr_svg(payload: str) -> str:
    try:
        import qrcode
        import qrcode.image.svg
    except ImportError as exc:
        raise HTTPException(status_code=500, detail="qrcode dependency is missing") from exc

    image = qrcode.make(payload, image_factory=qrcode.image.svg.SvgPathImage, box_size=8, border=2)
    buffer = io.BytesIO()
    image.save(buffer)
    return buffer.getvalue().decode("utf-8")


def register_mobile_routes(app, get_db, verify_token):
    @app.get("/api/mobile/pairing/meta")
    async def get_mobile_pairing_meta(
        request: Request,
        _: bool = Depends(verify_token),
    ):
        from .cloudflare_tunnel import get_tunnel_status as _get_cf_status
        candidates = _guess_mobile_base_urls(request)
        openziti_meta = get_openziti_pairing_meta(settings)
        public_base_url = _configured_public_base_url()
        cf_status = _get_cf_status()
        cf_url = cf_status.get("url", "")
        tailnet_candidates = [url for url in candidates if _is_tailnet_ipv4(urlparse(url).hostname or "")]
        tailnet_base_url = tailnet_candidates[0] if tailnet_candidates else None
        recommended_network_mode = (
            "cloudflare"
            if cf_url
            else "openziti"
            if openziti_meta["pairing_bootstrap_ready"]
            else "public"
            if public_base_url
            else "tailnet"
            if tailnet_base_url
            else "lan"
        )
        return {
            "ttl_minutes": 10,
            "suggested_base_url": candidates[0] if candidates else None,
            "base_url_candidates": candidates,
            "cloudflare_tunnel": cf_status,
            "openziti_enabled": openziti_meta["enabled"],
            "openziti_ready": openziti_meta["ready"],
            "openziti_bootstrap_ready": openziti_meta["pairing_bootstrap_ready"],
            "openziti_service_name": openziti_meta["service_name"] or None,
            "openziti_intercept_url": openziti_meta["intercept_url"] or None,
            "openziti_bootstrap_method": openziti_meta["bootstrap_method"],
            "public_base_url": public_base_url,
            "tailnet_base_url": tailnet_base_url,
            "tailnet_candidates": tailnet_candidates,
            "cross_network_ready": bool(
                cf_url or openziti_meta["pairing_bootstrap_ready"] or public_base_url or tailnet_base_url
            ),
            "recommended_network_mode": recommended_network_mode,
        }

    def _pick_pairing_bridge_url(request: Request, openziti_meta: dict) -> str:
        """Pick the best bridge URL for the QR code.

        When OpenZiti has a pre-enrolled identity (which is too large for QR),
        use a LAN IP so the phone can claim via direct connection and receive
        the identity in the claim response.
        """
        candidates = _guess_mobile_base_urls(request)
        if not openziti_meta.get("ready"):
            return candidates[0]
        bootstrap_method = openziti_meta.get("bootstrap_method")
        if bootstrap_method == "identity_json":
            lan_candidates = [
                url for url in candidates
                if not _is_openziti_intercept(url, openziti_meta)
            ]
            if lan_candidates:
                return lan_candidates[0]
        return candidates[0]

    def _is_openziti_intercept(url: str, openziti_meta: dict) -> bool:
        intercept_url = openziti_meta.get("intercept_url", "")
        return url == intercept_url

    @app.post("/api/mobile/pairing-sessions")
    async def create_mobile_pairing_session(
        body: CreateMobilePairingRequest,
        request: Request,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        _expire_stale_pairings(db)

        openziti_meta = get_openziti_pairing_meta(settings)
        bridge_url = _clean_base_url(body.bridge_url or _pick_pairing_bridge_url(request, openziti_meta))
        expires_at = _now() + timedelta(minutes=10)
        session = MobilePairingSession(
            pairing_token=secrets.token_urlsafe(24),
            bridge_url=bridge_url,
            label=(body.label or "").strip() or None,
            status="pending",
            expires_at=expires_at,
        )
        db.add(session)
        db.flush()

        is_intercept = bridge_url == openziti_meta.get("intercept_url")
        wants_openziti = bool(openziti_meta.get("ready") and is_intercept)
        if is_intercept and not openziti_meta.get("ready"):
            db.rollback()
            raise HTTPException(
                status_code=409,
                detail="OpenZiti listener is not active. Start the backend OpenZiti listener before generating this QR code.",
            )

        openziti_bootstrap = reserve_openziti_pairing_bootstrap(session.id, settings) if wants_openziti else None
        if wants_openziti and not openziti_bootstrap:
            db.rollback()
            raise HTTPException(
                status_code=409,
                detail="OpenZiti mobile bootstrap is unavailable. Add a fresh enrollment JWT or mobile identity before generating this QR code.",
            )

        has_identity_bootstrap = (
            openziti_meta.get("ready")
            and openziti_meta.get("bootstrap_method") == "identity_json"
            and not is_intercept
        )

        transport_mode = "openziti" if openziti_bootstrap else "direct"

        payload_body: dict[str, Any] = {
            "type": "xianyu_bridge_mobile_pairing",
            "version": 2,
            "base_url": bridge_url,
            "session_id": session.id,
            "pairing_token": session.pairing_token,
            "expires_at": expires_at.isoformat(),
            "transport_mode": transport_mode,
        }
        if openziti_bootstrap and openziti_bootstrap.get("bootstrap_method") != "identity_json":
            payload_body["openziti"] = openziti_bootstrap
            transport_mode = "openziti"
        elif openziti_bootstrap and openziti_bootstrap.get("bootstrap_method") == "identity_json":
            transport_mode = "openziti"
            payload_body["transport_mode"] = "direct"
            payload_body["openziti_available"] = True
        elif has_identity_bootstrap:
            payload_body["transport_mode"] = "direct"
            payload_body["openziti_available"] = True

        db.commit()
        db.refresh(session)

        payload = json.dumps(payload_body, ensure_ascii=False, separators=(",", ":"))

        return {
            "session_id": session.id,
            "status": session.status,
            "bridge_url": bridge_url,
            "transport_mode": transport_mode,
            "expires_at": expires_at.isoformat(),
            "pairing_payload": payload,
            "qr_svg": _generate_qr_svg(payload),
        }

    @app.get("/api/mobile/pairing-sessions/{session_id}")
    async def get_mobile_pairing_session(
        session_id: str,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        _expire_stale_pairings(db)
        session = db.query(MobilePairingSession).filter_by(id=session_id).first()
        if not session:
            raise HTTPException(status_code=404, detail="Pairing session not found")

        device = db.query(MobileDevice).filter_by(id=session.device_id).first() if session.device_id else None
        return {
            "session_id": session.id,
            "status": session.status,
            "bridge_url": session.bridge_url,
            "expires_at": _as_utc(session.expires_at).isoformat() if session.expires_at else None,
            "claimed_at": _as_utc(session.claimed_at).isoformat() if session.claimed_at else None,
            "device": None
            if not device
            else {
                "id": device.id,
                "device_name": device.device_name,
                "device_model": device.device_model,
                "app_version": device.app_version,
                "platform": device.platform,
                "status": device.status,
            },
        }

    @app.post("/api/mobile/pairing/claim")
    async def claim_mobile_pairing(
        body: ClaimMobilePairingRequest,
        db: Session = Depends(get_db),
    ):
        _expire_stale_pairings(db)
        openziti_meta = get_openziti_pairing_meta(settings)
        openziti_bootstrap = get_openziti_pairing_bootstrap(settings, session_id=body.session_id)
        session = db.query(MobilePairingSession).filter_by(id=body.session_id).first()
        if not session:
            raise HTTPException(status_code=404, detail="Pairing session not found")
        if session.status != "pending":
            raise HTTPException(status_code=409, detail=f"Pairing session is {session.status}")
        expires_at = _as_utc(session.expires_at)
        if expires_at and expires_at < _now():
            session.status = "expired"
            db.commit()
            raise HTTPException(status_code=410, detail="Pairing session expired")
        if body.pairing_token != session.pairing_token:
            raise HTTPException(status_code=401, detail="Invalid pairing token")

        device = MobileDevice(
            pairing_session_id=session.id,
            access_token=secrets.token_urlsafe(32),
            device_name=body.device_name.strip() or "Android Device",
            device_model=(body.device_model or "").strip() or None,
            device_brand=(body.device_brand or "").strip() or None,
            app_version=(body.app_version or "").strip() or None,
            platform=(body.platform or "android").strip() or "android",
            status="active",
            bridge_url=session.bridge_url,
            paired_at=_now(),
            last_seen_at=_now(),
        )
        db.add(device)
        db.flush()

        session.status = "claimed"
        session.device_id = device.id
        session.claimed_at = _now()
        session.updated_at = _now()

        db.commit()
        db.refresh(device)
        logger.info(f"Mobile device paired: {device.id} -> {session.bridge_url}")

        transport_mode = "direct"
        config_payload: dict[str, Any] = {
            "bridge_url": session.bridge_url,
            "access_token": device.access_token,
            "transport_mode": transport_mode,
        }
        if openziti_meta["ready"] and openziti_bootstrap:
            config_payload["transport_mode"] = "openziti"
            config_payload["bridge_url"] = openziti_meta.get("intercept_url") or session.bridge_url
            config_payload["openziti"] = openziti_bootstrap
            transport_mode = "openziti"
        elif openziti_meta["ready"] and not openziti_bootstrap:
            fresh_bootstrap = get_openziti_pairing_bootstrap(settings)
            if fresh_bootstrap:
                config_payload["transport_mode"] = "openziti"
                config_payload["bridge_url"] = openziti_meta.get("intercept_url") or session.bridge_url
                config_payload["openziti"] = fresh_bootstrap
                transport_mode = "openziti"
        discard_openziti_pairing_bootstrap(session.id)

        return {
            "message": "paired",
            "device": {
                "id": device.id,
                "device_name": device.device_name,
                "device_model": device.device_model,
                "app_version": device.app_version,
                "platform": device.platform,
            },
            "config": config_payload,
        }

    @app.get("/api/mobile/devices")
    async def list_mobile_devices(
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        devices = db.query(MobileDevice).order_by(MobileDevice.created_at.desc()).all()
        openziti_meta = get_openziti_pairing_meta(settings)
        return {
            "total": len(devices),
            "devices": [
                {
                    "id": device.id,
                    "device_name": device.device_name,
                    "device_model": device.device_model,
                    "device_brand": device.device_brand,
                    "app_version": device.app_version,
                    "platform": device.platform,
                    "status": device.status,
                    "bridge_url": device.bridge_url,
                    "transport_mode": (
                        "openziti"
                        if openziti_meta["ready"]
                        and device.bridge_url == openziti_meta["intercept_url"]
                        else "direct"
                    ),
                    "paired_at": device.paired_at.isoformat() if device.paired_at else None,
                    "last_seen_at": device.last_seen_at.isoformat() if device.last_seen_at else None,
                }
                for device in devices
            ],
        }

    @app.delete("/api/mobile/devices/{device_id}")
    async def revoke_mobile_device(
        device_id: str,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        device = db.query(MobileDevice).filter_by(id=device_id).first()
        if not device:
            raise HTTPException(status_code=404, detail="Mobile device not found")

        device.status = "revoked"
        device.updated_at = _now()
        db.commit()
        return {"message": "Mobile device revoked"}
