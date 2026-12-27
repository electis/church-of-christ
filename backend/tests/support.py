"""Общие помощники для тестов: изолированный сайт и база во временной папке."""
import shutil
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import SITE_DIR, Settings
from app.main import create_app

PASSWORD = "test-password-123"
SECRET = "test-secret-key-0123456789"
GITHUB_TOKEN = "test-github-token-xyz"


def make_settings(db_path: Path, **overrides) -> Settings:
    values = dict(
        database_url=f"sqlite:///{db_path}",
        admin_username="admin",
        admin_password=PASSWORD,
        secret_key=SECRET,
        cookie_secure=False,
        cors_origins=("https://electis.github.io", "null"),
        github_token="",
        github_repo="",
        github_branch="main",
        github_snapshot_path="snapshot/site.js",
        github_api_url="https://api.github.com",
    )
    values.update(overrides)
    return Settings(**values)


def copy_site(target: Path) -> Path:
    """Копирует только то, что раздаёт приложение. Запись экспорта идёт в копию, а не в настоящий snapshot/."""
    target.mkdir(parents=True, exist_ok=True)
    shutil.copy(SITE_DIR / "index.html", target / "index.html")
    for folder in ("css", "js", "admin", "snapshot"):
        shutil.copytree(SITE_DIR / folder, target / folder)
    return target


class AppTestCase(unittest.TestCase):
    """Каждый тест получает свою базу, свою копию сайта и свой TestClient."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="church-test-"))
        self.site_dir = copy_site(self.tmp / "site")
        self.build()

    def tearDown(self):
        self.client.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def build(self, **overrides):
        """Создаёт приложение с нужными настройками. Можно вызывать повторно внутри теста."""
        self.settings = make_settings(self.tmp / "site.db", **overrides)
        self.app = create_app(self.settings, site_dir=self.site_dir)
        self.client = TestClient(self.app)
        return self.client

    def login(self, password: str = PASSWORD):
        return self.client.post("/api/admin/login", json={"username": "admin", "password": password})

    def login_ok(self):
        response = self.login()
        assert response.status_code == 200, response.text
        return response
