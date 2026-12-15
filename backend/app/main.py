import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
from sqlalchemy import text
from starlette.exceptions import HTTPException as StarletteHTTPException

from .config import get_settings
from .database import SessionLocal
from .limiter import limiter
from .routers import auth, chat, me, scans, stats

logging.basicConfig(level=logging.INFO)
settings = get_settings()

app = FastAPI(
    title="FoodDE API",
    version="2.0.0",
    description="AI food-label analyser: Gemini reads the label, a transparent engine scores it.",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)
app.state.limiter = limiter

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["X-Error-Code"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    if not request.url.path.startswith("/api/docs"):
        response.headers.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
    return response


def _error(status: int, message: str, code: str = "ERROR", details=None) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message, "details": details}}, status_code=status)


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    code = (exc.headers or {}).get("X-Error-Code", "HTTP_" + str(exc.status_code))
    return _error(exc.status_code, str(exc.detail), code)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    details = [{"field": ".".join(str(p) for p in e["loc"][1:]), "message": e["msg"].removeprefix("Value error, ")} for e in exc.errors()]
    return _error(422, details[0]["message"] if details else "Invalid input", "VALIDATION", details)


@app.exception_handler(RateLimitExceeded)
async def rate_limited(request: Request, exc: RateLimitExceeded):
    return _error(429, "Too many requests. Please slow down.", "RATE_LIMITED")


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    logging.getLogger("foodde").exception("Unhandled error")
    return _error(500, "Something went wrong" if settings.env == "production" else str(exc), "INTERNAL")


@app.get("/api/health")
def health() -> dict:
    db_ok = True
    try:
        with SessionLocal() as s:
            s.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return {"status": "ok" if db_ok else "degraded", "database": db_ok, "ai_provider": settings.ai_provider, "model": settings.gemini_model}


for r in (auth.router, me.router, scans.router, chat.router, stats.router):
    app.include_router(r)
