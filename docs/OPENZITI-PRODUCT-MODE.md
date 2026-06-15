# OpenZiti Product Mode

This project now supports an embedded OpenZiti path for cross-network access between the Windows backend and the Android companion app.

## Goals

- Keep the existing LAN HTTP path working for local testing.
- Add a built-in cross-network mode that does not require end users to install extra tunneling software.
- Let the admin panel generate pairing QR codes that include the bootstrap material needed by the mobile app.

## Backend Environment

Minimal `.env` example:

```env
XIANYU_OPENZITI_ENABLED=true
XIANYU_OPENZITI_SERVICE_NAME=xianyu-bridge-service
XIANYU_OPENZITI_IDENTITY_PATH=./config/openziti/server.identity.json
XIANYU_OPENZITI_BIND_HOST=127.0.0.1
XIANYU_OPENZITI_BIND_PORT=13090
XIANYU_OPENZITI_INTERCEPT_SCHEME=http
XIANYU_OPENZITI_INTERCEPT_HOST=xianyu-bridge.ziti
XIANYU_OPENZITI_INTERCEPT_PORT=13000
XIANYU_OPENZITI_MOBILE_ENROLLMENT_JWT_PATH=./config/openziti/mobile.enrollment.jwt
```

## Bootstrap Options

- Preferred: `XIANYU_OPENZITI_MOBILE_ENROLLMENT_JWT_PATH`
  Smaller payload, better suited for QR delivery. This path can point to a single JWT file or to a directory that contains a pool of JWT files.
- Fallback: `XIANYU_OPENZITI_MOBILE_IDENTITY_PATH`
  Works when you want to ship a pre-enrolled mobile identity.

## Enrollment JWT Consumption

- Enrollment JWT bootstrap is now consumed per pairing session instead of being replayed into every QR code.
- If `XIANYU_OPENZITI_MOBILE_ENROLLMENT_JWT_PATH` points to a directory, the backend will take the next unused file for each new pairing session.
- If it points to a single file, that file is treated as one-time bootstrap material and will not be advertised again after it has been reserved once.

## Runtime Behavior

- The backend keeps the normal `bridge_host:bridge_port` listener.
- When OpenZiti is enabled and the Python SDK is available, the backend starts a second hosted listener through OpenZiti.
- `/api/mobile/pairing/meta` now reports OpenZiti readiness and recommends OpenZiti before public URL, Tailnet, or LAN when bootstrap material is available.
- Pairing QR payloads can include `transport_mode=openziti` plus the OpenZiti bootstrap block.

## Android Behavior

- The app can enroll or load an OpenZiti identity from the QR bootstrap payload.
- When `transport_mode` is `openziti`, the app builds its Retrofit/OkHttp stack with the official OpenZiti JVM SDK.
- When the intercept URL uses `https://`, the Android client now also installs the Ziti SSL socket factory and trust manager path, so TLS handshakes run through the OpenZiti transport instead of falling back to the normal network stack.
- Stored pairing state now keeps the transport mode and resolved OpenZiti identity so later reconnects do not depend on LAN reachability.
