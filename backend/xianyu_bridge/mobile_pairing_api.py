from __future__ import annotations

import io
import ipaddress
import json
import secrets
import socket
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import Depends, HTTPException, Request
from loguru import logger
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .config import get_settings
from .mobile_models import MobileDevice, MobilePairingSession

settings = get_settings()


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
    return url.rstrip("/")


def _guess_mobile_base_urls(request: Request) -> list[str]:
    scheme = request.url.scheme or "http"
    port = request.url.port or settings.bridge_port
    candidates: list[str] = []
    seen: set[str] = set()

    request_host = (request.url.hostname or "").strip()
    if request_host and request_host not in {"127.0.0.1", "localhost", "0.0.0.0"}:
        candidate = f"{scheme}://{request_host}:{port}"
        candidates.append(candidate)
        seen.add(candidate)

    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, family=socket.AF_INET):
            ip = info[4][0]
            if ip.startswith("127.") or ip.startswith("169.254."):
                continue
            try:
                if not ipaddress.ip_address(ip).is_private:
                    continue
            except ValueError:
                continue
            candidate = f"http://{ip}:{port}"
            if candidate not in seen:
                candidates.append(candidate)
                seen.add(candidate)
    except OSError:
        pass

    if not candidates:
        fallback = f"{scheme}://{request_host or '127.0.0.1'}:{port}"
        candidates.append(fallback)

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
        candidates = _guess_mobile_base_urls(request)
        return {
            "ttl_minutes": 10,
            "suggested_base_url": candidates[0],
            "base_url_candidates": candidates,
        }

    @app.post("/api/mobile/pairing-sessions")
    async def create_mobile_pairing_session(
        body: CreateMobilePairingRequest,
        request: Request,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        _expire_stale_pairings(db)

        bridge_url = _clean_base_url(body.bridge_url or _guess_mobile_base_urls(request)[0])
        expires_at = _now() + timedelta(minutes=10)
        session = MobilePairingSession(
            pairing_token=secrets.token_urlsafe(24),
            bridge_url=bridge_url,
            label=(body.label or "").strip() or None,
            status="pending",
            expires_at=expires_at,
        )
        db.add(session)
        db.commit()
        db.refresh(session)

        payload = json.dumps(
            {
                "type": "xianyu_bridge_mobile_pairing",
                "version": 1,
                "base_url": bridge_url,
                "session_id": session.id,
                "pairing_token": session.pairing_token,
                "expires_at": expires_at.isoformat(),
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )

        return {
            "session_id": session.id,
            "status": session.status,
            "bridge_url": bridge_url,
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

        return {
            "message": "paired",
            "device": {
                "id": device.id,
                "device_name": device.device_name,
                "device_model": device.device_model,
                "app_version": device.app_version,
                "platform": device.platform,
            },
            "config": {
                "bridge_url": session.bridge_url,
                "access_token": device.access_token,
            },
        }

    @app.get("/api/mobile/devices")
    async def list_mobile_devices(
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        devices = db.query(MobileDevice).order_by(MobileDevice.created_at.desc()).all()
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
