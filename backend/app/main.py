"""Точка входа: API, вход в админку и раздача статики сайта и админки.

Запуск из папки backend/:  uvicorn app.main:app --reload --port 8000
"""
from typing import Optional

from fastapi import FastAPI
from pathlib import Path

from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from .api_admin import admin_router, auth_router, export_router
from .api_public import router as public_router
from .config import SITE_DIR, Settings, load_settings
from .db import make_session_factory
from .seed import seed_if_empty

SESSION_MAX_AGE_SECONDS = 8 * 60 * 60  # сессия админа живёт 8 часов


def create_app(settings: Optional[Settings] = None, site_dir: Path = SITE_DIR) -> FastAPI:
    settings = settings or load_settings()
    session_factory = make_session_factory(settings.database_url)
    seed_if_empty(session_factory)

    app = FastAPI(title="Церковь Христа", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings = settings
    app.state.session_factory = session_factory
    app.state.site_dir = site_dir

    # CORS нужен только для локальной разработки: index.html как файл или фронт на localhost.
    # Разрешено только чтение публичных данных. Cookie в кросс-доменных запросах не передаются,
    # поэтому админка работает только со своего origin, то есть с /admin/.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_methods=["GET"],
        allow_headers=["Content-Type"],
        allow_credentials=False,
    )

    app.add_middleware(
        SessionMiddleware,
        secret_key=settings.secret_key,
        session_cookie="church_admin",
        max_age=SESSION_MAX_AGE_SECONDS,
        same_site="lax",
        https_only=settings.cookie_secure,
    )

    app.include_router(public_router)
    app.include_router(auth_router)
    app.include_router(export_router)
    app.include_router(admin_router)

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(site_dir / "index.html")

    @app.get("/admin", include_in_schema=False)
    def admin_redirect():
        return RedirectResponse("/admin/")

    # Раздаём только папки сайта. Папка backend/ остаётся недоступной по сети.
    app.mount("/css", StaticFiles(directory=site_dir / "css"), name="css")
    app.mount("/js", StaticFiles(directory=site_dir / "js"), name="js")
    app.mount("/snapshot", StaticFiles(directory=site_dir / "snapshot"), name="snapshot")
    app.mount("/admin", StaticFiles(directory=site_dir / "admin", html=True), name="admin")

    return app


_app: Optional[FastAPI] = None


def __getattr__(name: str):
    """Приложение создаётся при первом обращении к `app`, а не при импорте модуля.

    Так тесты могут импортировать create_app без переменных окружения.
    uvicorn app.main:app получает тот же объект.
    """
    global _app
    if name == "app":
        if _app is None:
            _app = create_app()
        return _app
    raise AttributeError(name)
