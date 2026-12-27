"""Настройки из backend/.env и переменных окружения. Переменная в среде важнее строки в файле.

Шаблон со всеми ключами: backend/.env.example.

Обязательные:
  ADMIN_PASSWORD        пароль администратора
  SECRET_KEY            ключ подписи сессионной cookie (не короче 16 символов)

Необязательные:
  ADMIN_USERNAME        логин администратора, по умолчанию admin
  DATABASE_URL          адрес SQLite, по умолчанию backend/data/site.db
  COOKIE_SECURE         1, чтобы cookie передавалась только по HTTPS (ставить на VPS)
  CORS_ORIGINS          разрешённые источники для чтения API через запятую
                        по умолчанию: GitHub Pages, localhost и открытие index.html как файла (null)

Публикация на GitHub при экспорте (нужны GITHUB_TOKEN и GITHUB_REPO вместе):
  GITHUB_TOKEN          токен с правом записи в содержимое репозитория
  GITHUB_REPO           репозиторий в виде owner/name, например electis/church-of-christ
  GITHUB_BRANCH         ветка, в которую коммитим, по умолчанию main
  GITHUB_SNAPSHOT_PATH  путь к файлу в репозитории, по умолчанию snapshot/site.js
  GITHUB_API_URL        адрес API GitHub, по умолчанию https://api.github.com (меняется в тестах)
"""
import logging
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Tuple

BACKEND_DIR = Path(__file__).resolve().parent.parent  # папка backend/
SITE_DIR = BACKEND_DIR.parent                         # корень сайта (index.html, css/, js/, admin/)
ENV_FILE = BACKEND_DIR / ".env"
DEFAULT_DB_PATH = BACKEND_DIR / "data" / "site.db"
log = logging.getLogger("church")
DEFAULT_CORS_ORIGINS = "https://electis.github.io,http://localhost:8000,http://127.0.0.1:8000,null"
_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


@dataclass(frozen=True)
class Settings:
    database_url: str
    admin_username: str
    admin_password: str
    secret_key: str
    cookie_secure: bool
    cors_origins: Tuple[str, ...]
    github_token: str
    github_repo: str
    github_branch: str
    github_snapshot_path: str
    github_api_url: str

    @property
    def github_enabled(self) -> bool:
        return bool(self.github_token and self.github_repo)


def load_env_file(path: Path = ENV_FILE) -> None:
    """Читает простой файл KEY=VALUE в os.environ.

    Переменные, уже заданные в среде, не перезаписываются. Пустые значения пропускаются,
    поэтому строка `GITHUB_TOKEN=` ничего не задаёт.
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

    token = os.environ.get("GITHUB_TOKEN", "")
    repo = os.environ.get("GITHUB_REPO", "")
    if bool(token) != bool(repo):
        # Публикация отключается, сайт и локальный экспорт работают как обычно.
        log.warning("GITHUB_TOKEN и GITHUB_REPO нужно задать вместе. Публикация на GitHub отключена.")
        token, repo = "", ""
    if repo and not _REPO_RE.match(repo):
        raise RuntimeError("GITHUB_REPO должен быть в виде owner/name, например electis/church-of-christ.")

    origins = os.environ.get("CORS_ORIGINS", DEFAULT_CORS_ORIGINS)
    default_url = f"sqlite:///{DEFAULT_DB_PATH}"
    return Settings(
        database_url=os.environ.get("DATABASE_URL", default_url),
        admin_username=os.environ.get("ADMIN_USERNAME", "admin"),
        admin_password=password,
        secret_key=secret,
        cookie_secure=os.environ.get("COOKIE_SECURE", "0") == "1",
        cors_origins=tuple(o.strip() for o in origins.split(",") if o.strip()),
        github_token=token,
        github_repo=repo,
        github_branch=os.environ.get("GITHUB_BRANCH", "main"),
        github_snapshot_path=os.environ.get("GITHUB_SNAPSHOT_PATH", "snapshot/site.js"),
        github_api_url=os.environ.get("GITHUB_API_URL", "https://api.github.com"),
    )
