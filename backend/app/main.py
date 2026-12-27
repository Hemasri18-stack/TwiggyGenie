from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import models  # noqa: F401
from app.api.agent_routes import router as agent_router
from app.api.routes import eval_router, router
from app.core.config import get_settings
from app.database.base import Base
from app.database.session import engine
from app.mcp_server import create_mcp_server, register_tools
from app.services.commerce import CommerceError
from app.services.agent import GenieAgent

settings = get_settings()


def create_app() -> FastAPI:
    # Every application gets a fresh FastMCP manager; SDK 1.30 managers are single-use.
    mcp = register_tools(create_mcp_server())

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        Base.metadata.create_all(bind=engine)
        async with mcp.session_manager.run():
            yield

    application = FastAPI(title="Twiggy Genie Commerce API", version="1.0.0", lifespan=lifespan)
    if settings.cors_origin_list:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origin_list,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Content-Type", "Authorization"],
        )

    @application.exception_handler(CommerceError)
    async def commerce_error_handler(_: Request, exc: CommerceError):
        return JSONResponse(status_code=exc.status_code,
                            content={"error": {"detail": exc.detail, "code": "commerce_error"}})

    @application.exception_handler(HTTPException)
    async def http_error_handler(_: Request, exc: HTTPException):
        return JSONResponse(status_code=exc.status_code,
                            content={"error": {"detail": exc.detail, "code": "http_error"}})

    @application.exception_handler(RequestValidationError)
    async def validation_error_handler(_: Request, exc: RequestValidationError):
        return JSONResponse(status_code=422, content={"error": {"detail": jsonable_encoder(exc.errors()),
                                                                 "code": "validation_error"}})

    @application.get("/health")
    def health():
        return {"status": "ok"}

    application.include_router(router)
    application.include_router(agent_router)
    application.include_router(eval_router)
    application.mount("/mcp", mcp.streamable_http_app())
    application.state.mcp = mcp
    application.state.genie_agent = GenieAgent(settings)
    return application


app = create_app()
