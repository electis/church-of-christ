import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app.config import BACKEND_DIR, load_env_file, load_settings

VALID = {"ADMIN_PASSWORD": "pw-123456", "SECRET_KEY": "0123456789abcdef0123"}


class EnvFileTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="church-env-"))

    def write(self, text: str) -> Path:
        path = self.dir / ".env"
        path.write_text(text, encoding="utf-8")
        return path

    def test_missing_file_is_ignored(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            load_env_file(self.dir / "absent.env")
            self.assertEqual(dict(os.environ), {})

    def test_parses_quotes_comments_and_spaces(self):
        path = self.write(
            "# комментарий\n"
            'ADMIN_USERNAME="quoted-user"\n'
            "BACKUP_DIR='/var/backups/church'\n"
            "  SPACED  =  value  \n"
            "NO_EQUALS_LINE\n"
        )
        with mock.patch.dict(os.environ, {}, clear=True):
            load_env_file(path)
            self.assertEqual(os.environ["ADMIN_USERNAME"], "quoted-user")
            self.assertEqual(os.environ["BACKUP_DIR"], "/var/backups/church")
            self.assertEqual(os.environ["SPACED"], "value")
            self.assertNotIn("NO_EQUALS_LINE", os.environ)

    def test_blank_values_do_not_set_anything(self):
        path = self.write("BACKUP_DIR=\n")
        with mock.patch.dict(os.environ, {}, clear=True):
            load_env_file(path)
            self.assertNotIn("BACKUP_DIR", os.environ)

    def test_real_environment_beats_file(self):
        path = self.write("ADMIN_PASSWORD=from-file\n")
        with mock.patch.dict(os.environ, {"ADMIN_PASSWORD": "from-env"}, clear=True):
            load_env_file(path)
            self.assertEqual(os.environ["ADMIN_PASSWORD"], "from-env")


class LoadSettingsTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="church-settings-"))

    def load(self, env: dict, file_text: str = ""):
        path = self.dir / ".env"
        path.write_text(file_text, encoding="utf-8")
        with mock.patch.dict(os.environ, env, clear=True):
            return load_settings(env_file=path)

    def test_password_is_required(self):
        with self.assertRaisesRegex(RuntimeError, "ADMIN_PASSWORD"):
            self.load({"SECRET_KEY": VALID["SECRET_KEY"]})

    def test_blank_password_in_file_is_still_missing(self):
        with self.assertRaisesRegex(RuntimeError, "ADMIN_PASSWORD"):
            self.load({}, file_text="ADMIN_PASSWORD=\nSECRET_KEY=0123456789abcdef0123\n")

    def test_secret_must_be_long_enough(self):
        with self.assertRaisesRegex(RuntimeError, "SECRET_KEY"):
            self.load({"ADMIN_PASSWORD": "x", "SECRET_KEY": "short"})

    def test_reads_everything_from_env_file(self):
        settings = self.load({}, file_text=(
            "ADMIN_PASSWORD=pw-from-file\n"
            "SECRET_KEY=0123456789abcdef0123\n"
        ))
        self.assertEqual(settings.admin_password, "pw-from-file")
        self.assertEqual(settings.admin_username, "admin")
        self.assertFalse(settings.cookie_secure)

    def test_backup_dir_defaults_inside_backend(self):
        self.assertEqual(self.load(dict(VALID)).backup_dir, BACKEND_DIR / "backups")

    def test_backup_dir_can_be_overridden(self):
        settings = self.load(dict(VALID, BACKUP_DIR="/srv/church-backups"))
        self.assertEqual(settings.backup_dir, Path("/srv/church-backups"))

    def test_github_settings_are_gone(self):
        settings = self.load(dict(VALID, GITHUB_TOKEN="tok", GITHUB_REPO="owner/name"))
        self.assertFalse(hasattr(settings, "github_token"))
        self.assertFalse(hasattr(settings, "github_repo"))

    def test_cors_origins_default_and_override(self):
        default = self.load(dict(VALID))
        self.assertEqual(default.cors_origins, ("http://localhost:8000", "http://127.0.0.1:8000", "null"))
        custom = self.load(dict(VALID, CORS_ORIGINS=" https://a.example , https://b.example "))
        self.assertEqual(custom.cors_origins, ("https://a.example", "https://b.example"))

    def test_cookie_secure_flag(self):
        self.assertFalse(self.load(dict(VALID)).cookie_secure)
        self.assertTrue(self.load(dict(VALID, COOKIE_SECURE="1")).cookie_secure)


if __name__ == "__main__":
    unittest.main()
