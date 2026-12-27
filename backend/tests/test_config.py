import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app.config import load_env_file, load_settings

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
            'GITHUB_TOKEN="quoted-token"\n'
            "GITHUB_REPO='owner/name'\n"
            "  SPACED  =  value  \n"
            "NO_EQUALS_LINE\n"
        )
        with mock.patch.dict(os.environ, {}, clear=True):
            load_env_file(path)
            self.assertEqual(os.environ["GITHUB_TOKEN"], "quoted-token")
            self.assertEqual(os.environ["GITHUB_REPO"], "owner/name")
            self.assertEqual(os.environ["SPACED"], "value")
            self.assertNotIn("NO_EQUALS_LINE", os.environ)

    def test_blank_values_do_not_set_anything(self):
        path = self.write("GITHUB_TOKEN=\n")
        with mock.patch.dict(os.environ, {}, clear=True):
            load_env_file(path)
            self.assertNotIn("GITHUB_TOKEN", os.environ)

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
            "GITHUB_TOKEN=tok\n"
            "GITHUB_REPO=electis/church-of-christ\n"
        ))
        self.assertEqual(settings.admin_password, "pw-from-file")
        self.assertTrue(settings.github_enabled)
        self.assertEqual(settings.github_repo, "electis/church-of-christ")
        self.assertEqual(settings.github_branch, "main")
        self.assertEqual(settings.github_snapshot_path, "snapshot/site.js")

    def test_github_disabled_without_token(self):
        env = dict(VALID, GITHUB_REPO="electis/church-of-christ")
        with self.assertLogs("church", level="WARNING") as logs:
            settings = self.load(env)
        self.assertFalse(settings.github_enabled)
        self.assertTrue(any("GITHUB_TOKEN" in line for line in logs.output))

    def test_github_disabled_without_repo(self):
        env = dict(VALID, GITHUB_TOKEN="tok")
        with self.assertLogs("church", level="WARNING"):
            settings = self.load(env)
        self.assertFalse(settings.github_enabled)
        self.assertEqual(settings.github_token, "")

    def test_invalid_repo_is_rejected(self):
        for bad in ("electis", "a/b/c", "owner/name; rm -rf"):
            with self.subTest(repo=bad):
                with self.assertRaisesRegex(RuntimeError, "owner/name"):
                    self.load(dict(VALID, GITHUB_TOKEN="tok", GITHUB_REPO=bad))

    def test_cors_origins_default_and_override(self):
        default = self.load(dict(VALID))
        self.assertIn("https://electis.github.io", default.cors_origins)
        self.assertIn("null", default.cors_origins)
        custom = self.load(dict(VALID, CORS_ORIGINS=" https://a.example , https://b.example "))
        self.assertEqual(custom.cors_origins, ("https://a.example", "https://b.example"))

    def test_cookie_secure_flag(self):
        self.assertFalse(self.load(dict(VALID)).cookie_secure)
        self.assertTrue(self.load(dict(VALID, COOKIE_SECURE="1")).cookie_secure)


if __name__ == "__main__":
    unittest.main()
