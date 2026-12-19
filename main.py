"""Justice Campus FastAPI application entrypoint."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.config import FRONTEND_DIR
from backend.database import init_db
from backend.routers import admin, auth, complaints, notifications, public


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Justice Campus API",
    description="Safe & Transparent Student Grievance Portal — Built by Team Justice Minds",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url=None,
)


@app.middleware("http")
async def security_and_csrf_middleware(request: Request, call_next):
    # CSRF defense-in-depth for state-changing API calls authenticated by cookies
    if (
        request.url.path.startswith("/api/")
        and request.method in {"POST", "PUT", "PATCH", "DELETE"}
        and not request.url.path.startswith("/api/public/")
    ):
        xrw = request.headers.get("X-Requested-With", "")
        has_bearer = request.headers.get("Authorization", "").startswith("Bearer ")
        if request.cookies.get("jc_session") and not has_bearer and xrw != "JusticeCampus":
            return JSONResponse(
                status_code=403,
                content={"detail": "CSRF protection check failed. Missing X-Requested-With header."},
            )

    response: Response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if not request.url.path.startswith("/api/docs"):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; "
            "connect-src 'self' ws: wss:; "
            "font-src 'self' data:; "
            "frame-ancestors 'none';"
        )
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


app.include_router(public.router)
app.include_router(auth.router)
app.include_router(complaints.router)
app.include_router(admin.router)
app.include_router(notifications.router)

# Serve frontend static assets cleanly (data/uploads is NEVER mounted)
app.mount("/css", StaticFiles(directory=str(FRONTEND_DIR / "css")), name="css")
app.mount("/js", StaticFiles(directory=str(FRONTEND_DIR / "js")), name="js")


@app.get("/", include_in_schema=False)
def serve_root():
    return FileResponse(str(FRONTEND_DIR / "index.html"))


@app.get("/{full_path:path}", include_in_schema=False)
def spa_fallback(full_path: str):
    """SPA fallback for client-side routes; never shadows /api or /ws."""
    if full_path.startswith(("api/", "ws/")):
        return JSONResponse(status_code=404, content={"detail": "Endpoint not found."})
    return FileResponse(str(FRONTEND_DIR / "index.html"))
