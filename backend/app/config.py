"""Настройки из backend/.env и переменных окружения. Переменная в среде важнее строки в файле.

Шаблон со всеми ключами: backend/.env.example.

Обязательные:
  ADMIN_PASSWORD        пароль администратора
  SECRET_KEY            ключ подписи сессионной cookie (не короче 16 символов)

Необязательные:
  ADMIN_USERNAME        логин администратора, по умолчанию admin
  DATABASE_URL          адрес SQLite, по умолчанию backend/data/site.db
  BACKUP_DIR            папка бэкапов базы, по умолчанию backend/backups
  COOKIE_SECURE         1, чтобы cookie передавалась только по HTTPS (на сервере с HTTPS)
  CORS_ORIGINS          источники, которым разрешено читать публичный API через запятую;
                        по умолчанию localhost и открытие index.html как файла (null)
"""
import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Tuple

BACKEND_DIR = Path(__file__).resolve().parent.parent  # папка backend/
SITE_DIR = BACKEND_DIR.parent                         # корень сайта (index.html, css/, js/, admin/)
ENV_FILE = BACKEND_DIR / ".env"
DEFAULT_DB_PATH = BACKEND_DIR / "data" / "site.db"
DEFAULT_BACKUP_DIR = BACKEND_DIR / "backups"
DEFAULT_CORS_ORIGINS = "http://localhost:8000,http://127.0.0.1:8000,null"
log = logging.getLogger("church")


@dataclass(frozen=True)
class Settings:
    database_url: str
    admin_username: str
    admin_password: str
    secret_key: str
    cookie_secure: bool
    cors_origins: Tuple[str, ...]
    backup_dir: Path


def load_env_file(path: Path = ENV_FILE) -> None:
    """Читает простой файл KEY=VALUE в os.environ.

    Переменные, уже заданные в среде, не перезаписываются. Пустые значения пропускаются,
    поэтому строка `SECRET_KEY=` ничего не задаёт.
    """
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key and value:
            os.environ.setdefault(key, value)


def load_settings(env_file: Path = ENV_FILE) -> Settings:
    load_env_file(env_file)

    password = os.environ.get("ADMIN_PASSWORD", "")
    secret = os.environ.get("SECRET_KEY", "")
    if not password:
        raise RuntimeError("Не задан ADMIN_PASSWORD. Задайте его в backend/.env или в переменной окружения.")
    if len(secret) < 16:
        raise RuntimeError("SECRET_KEY не задан или короче 16 символов.")

    origins = os.environ.get("CORS_ORIGINS", DEFAULT_CORS_ORIGINS)
    default_url = f"sqlite:///{DEFAULT_DB_PATH}"
    return Settings(
        database_url=os.environ.get("DATABASE_URL", default_url),
        admin_username=os.environ.get("ADMIN_USERNAME", "admin"),
        admin_password=password,
        secret_key=secret,
        cookie_secure=os.environ.get("COOKIE_SECURE", "0") == "1",
        cors_origins=tuple(o.strip() for o in origins.split(",") if o.strip()),
        backup_dir=Path(os.environ.get("BACKUP_DIR", str(DEFAULT_BACKUP_DIR))),
    )
