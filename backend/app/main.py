from fastapi import Depends, FastAPI, Request
from sqlalchemy import text
from starlette.middleware.cors import CORSMiddleware

from app import errors
from app.config import get_settings
from app.deps import DB
from app.errors import AppError
from app.routers import auth, changes, graph, history, projects, requirements, risks, simulator


def require_app_header(request: Request) -> None:
    """CSRF guard: a cross-site form cannot send a custom header, and CORS blocks scripts."""
    if request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get("x-briefready") != "1":
        raise AppError(403, "missing_header", "Requests that change data need the header X-BriefReady: 1.")


app = FastAPI(
    title="BriefReady API", version="1.0.0", docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json",
    description="Turn vague ideas into clear project requirements. Requests that change data need the header `X-BriefReady: 1`.",
)
errors.install(app)
app.add_middleware(
    CORSMiddleware, allow_origins=[o.strip() for o in get_settings().allowed_origins.split(",") if o.strip()],
    allow_credentials=True, allow_methods=["*"], allow_headers=["Content-Type", "X-BriefReady"])


@app.middleware("http")
async def harden(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers.setdefault("Cache-Control", "no-store")
    return response


for module in (auth, projects, requirements, simulator, graph, changes, risks, history):
    app.include_router(module.router, prefix="/api", dependencies=[Depends(require_app_header)])


@app.get("/api/health", tags=["Health"])
def health(db: DB) -> dict:
    db.execute(text("select 1"))
    return {"status": "ok"}
