"""Inbound HTTP adapter. Construction and workers belong to bootstrap."""
from pathlib import Path
import secrets
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.openapi.utils import get_openapi
from fastapi.responses import FileResponse, StreamingResponse, JSONResponse, Response
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import FiniteFloat
from ..application.service import GatewayService
from .schemas import RelayBody, ModeBody, SafetyBody

STATIC = Path(__file__).resolve().parents[1] / "static"


def build_http_app(config, gateway: GatewayService, lifespan=None, worker_error=lambda: None):
    basic = HTTPBasic(auto_error=False)

    def authorized(credentials: HTTPBasicCredentials | None = Depends(basic)):
        if config.web.password:
            if not credentials or not (secrets.compare_digest(credentials.username.encode(), config.web.username.encode()) and
                                       secrets.compare_digest(credentials.password.encode(), config.web.password.encode())):
                raise HTTPException(401, "Authentication required", headers={"WWW-Authenticate": "Basic"})

    app = FastAPI(title="Zenlab Gateway", version="1.0.0", lifespan=lifespan,
                  dependencies=[Depends(authorized)], docs_url=None, redoc_url=None, openapi_url=None)
    app.state.gateway = gateway

    @app.middleware("http")
    async def local_security(request: Request, call_next):
        origin = request.headers.get("origin")
        expected = f"{request.url.scheme}://{request.headers.get('host', '')}"
        if origin and origin != expected:
            return JSONResponse({"detail": "Cross-origin requests disabled"}, status_code=403)
        if not config.web.password and request.url.hostname not in ("localhost", "127.0.0.1", "::1", "testserver"):
            return JSONResponse({"detail": "Loopback host required"}, status_code=403)
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            if request.headers.get("content-type", "").split(";")[0] != "application/json":
                return JSONResponse({"detail": "Use application/json"}, status_code=415)
            body = bytearray()
            async for chunk in request.stream():
                body.extend(chunk)
                if len(body) > 8192:
                    return JSONResponse({"detail": "Request too large"}, status_code=413)
            request._body = bytes(body)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self'; style-src 'self'; script-src 'self'; frame-ancestors 'none'"
        return response

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/assets/{name}")
    def asset(name: str):
        if name not in ("app.js", "style.css"):
            raise HTTPException(404)
        return FileResponse(STATIC / name)

    @app.get("/api/openapi.json")
    def schema():
        return get_openapi(title=app.title, version=app.version, routes=app.routes)

    @app.get("/api/health")
    def health():
        state = gateway.state()
        return {"running": True, "worker_error": worker_error(),
                "coreiot_enabled": config.coreiot.enabled, "simulation": config.vision.simulation,
                "camera_enabled": config.vision.enabled, **state["connections"],
                "sensor_fresh": state["sensor"]["fresh"], "relay_fresh": state["relay"]["fresh"],
                "camera_fresh": state["vision"]["fresh"]}

    @app.get("/api/state")
    def state():
        return gateway.state()

    def accepted(result):
        if not result.get("accepted"):
            raise HTTPException(503 if result.get("reason") in ("relay_not_ready", "busy") else 409, result)
        return JSONResponse(result, status_code=202)

    @app.post("/api/relays/{channel}")
    def relay(channel: int, body: RelayBody):
        if not 1 <= channel <= 4:
            raise HTTPException(422, "Channel must be 1..4")
        return accepted(gateway.submit("setRelay", {"channel": channel, "state": body.state}))

    @app.post("/api/safety-config")
    def safety(body: SafetyBody):
        return accepted(gateway.submit("setSafetyConfig", body.model_dump()))

    @app.get("/api/commands/{command_id}")
    def command(command_id: str):
        value = gateway.command_status(command_id)
        if value is None:
            raise HTTPException(404, "Unknown or expired command")
        return value

    @app.post("/api/mode")
    def mode(body: ModeBody):
        gateway.set_armed(body.armed)
        return gateway.state()["security"]

    @app.post("/api/alarms/ack")
    def acknowledge():
        gateway.clear_intrusion()
        return gateway.state()["security"]

    @app.get("/api/events")
    def events(response: Response, kind: str | None = Query(default=None, max_length=80),
               after: FiniteFloat | None = None, before: FiniteFloat | None = None,
               limit: int = Query(default=50, ge=1, le=200), offset: int = Query(default=0, ge=0)):
        response.headers["X-Total-Count"] = str(gateway.count_events(kind, after, before))
        return gateway.list_events(kind, after, before, limit, offset)

    @app.get("/api/snapshots/{name}")
    def snapshot(name: str):
        path = gateway.snapshot_path(name)
        if path is None:
            raise HTTPException(404)
        return FileResponse(path, media_type="image/jpeg")

    @app.get("/api/camera/frame.jpg")
    def frame():
        _, jpeg = gateway.latest_frame()
        if jpeg is None:
            raise HTTPException(503, "No fresh annotated frame")
        return Response(jpeg, media_type="image/jpeg")

    @app.get("/api/camera/stream")
    async def stream(request: Request):
        import asyncio
        async def frames():
            last = None
            while not await request.is_disconnected():
                stamp, jpeg = gateway.latest_frame()
                if jpeg and stamp != last:
                    last = stamp
                    yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpeg + b"\r\n"
                await asyncio.sleep(.1)
        return StreamingResponse(frames(), media_type="multipart/x-mixed-replace; boundary=frame")

    return app
