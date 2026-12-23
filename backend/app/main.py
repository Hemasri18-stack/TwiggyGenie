from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError

from app.api.routes import router
from app.core.config import get_settings
from app.database.base import Base
from app.database.session import engine
from app import models  # noqa: F401 - register model metadata
from app.services.commerce import CommerceError

settings = get_settings()
app = FastAPI(title="Twiggy Genie Commerce API", version="1.0.0")
if settings.cors_origin_list:
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list,
                       allow_credentials=True, allow_methods=["GET", "POST", "PATCH", "DELETE"],
                       allow_headers=["Content-Type", "X-User-ID"])


@app.on_event("startup")
def initialize_database() -> None:
    # For local development. Use Alembic for persistent deployments.
    Base.metadata.create_all(bind=engine)


@app.exception_handler(CommerceError)
async def commerce_error_handler(_: Request, exc: CommerceError):
    return JSONResponse(status_code=exc.status_code, content={"error": {"detail": exc.detail, "code": "commerce_error"}})


@app.exception_handler(HTTPException)
async def http_error_handler(_: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"error": {"detail": exc.detail, "code": "http_error"}})


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"error": {"detail": jsonable_encoder(exc.errors()),
                                                             "code": "validation_error"}})


@app.get("/health")
def health():
    return {"status": "ok"}


app.include_router(router)
