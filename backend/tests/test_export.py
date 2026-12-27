import base64
import json
import socket

from app.export import make_snapshot_js
from tests.fake_github import FakeGitHub
from tests.support import GITHUB_TOKEN, AppTestCase

REPO = "electis/church-of-christ"


def read_local(site_dir) -> str:
    return (site_dir / "snapshot" / "site.js").read_text(encoding="utf-8")


def parse_snapshot(text: str) -> dict:
    prefix = "window.SITE_SNAPSHOT = "
    body_start = text.index(prefix) + len(prefix)
    return json.loads(text[body_start:text.rindex(";")])


class ExportLocalOnlyTests(AppTestCase):
    """GitHub не настроен: экспорт пишет только локальную копию."""

    def setUp(self):
        super().setUp()
        self.login_ok()

    def test_export_writes_local_snapshot(self):
        before = read_local(self.site_dir)
        response = self.client.post("/api/admin/export")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertTrue(body["local"]["ok"])
        self.assertEqual(body["local"]["path"], "snapshot/site.js")
        self.assertNotEqual(read_local(self.site_dir), before, "файл должен обновиться")

    def test_snapshot_contains_current_data_and_timestamp(self):
        self.client.put("/api/admin/settings", json={"site_name": "Меняю", "site_url": "https://x.ru"})
        self.client.post("/api/admin/export")
        data = parse_snapshot(read_local(self.site_dir))
        self.assertEqual(data["siteName"], "Меняю")
        self.assertIn("exportedAt", data)
        self.assertEqual(set(data), {"siteName", "siteUrl", "sections", "news", "cities", "exportedAt"})

    def test_github_skipped_with_reason(self):
        github = self.client.post("/api/admin/export").json()["github"]
        self.assertFalse(github["ok"])
        self.assertTrue(github["skipped"])
        self.assertIn("GITHUB_TOKEN", github["error"])

    def test_snapshot_is_a_script_not_json(self):
        self.client.post("/api/admin/export")
        text = read_local(self.site_dir)
        self.assertTrue(text.startswith("//"))
        self.assertIn("window.SITE_SNAPSHOT = {", text)

    def test_write_is_atomic_no_tmp_left_behind(self):
        self.client.post("/api/admin/export")
        leftovers = list((self.site_dir / "snapshot").glob("*.tmp"))
        self.assertEqual(leftovers, [])

    def test_export_round_trip_matches_public_api(self):
        self.client.post("/api/admin/export")
        public = self.client.get("/api/site").json()
        snapshot = parse_snapshot(read_local(self.site_dir))
        snapshot.pop("exportedAt")
        self.assertEqual(snapshot, public)


class ExportToGitHubTests(AppTestCase):
    """GitHub настроен и отвечает как настоящий Contents API."""

    def setUp(self):
        super().setUp()
        self.github = FakeGitHub(GITHUB_TOKEN).start()
        self.addCleanup(self.github.stop)
        self.build(github_token=GITHUB_TOKEN, github_repo=REPO, github_api_url=self.github.url)
        self.login_ok()

    def repo_file(self) -> bytes:
        return self.github.files["snapshot/site.js"]["content"]

    def test_first_export_creates_file_on_github(self):
        body = self.client.post("/api/admin/export").json()
        self.assertTrue(body["github"]["ok"], body)
        self.assertTrue(body["github"]["url"].startswith("https://github.com/"))
        self.assertEqual(self.repo_file().decode("utf-8"), read_local(self.site_dir))

    def test_create_request_has_no_sha_and_uses_branch(self):
        self.client.post("/api/admin/export")
        put = [r for r in self.github.requests if r["method"] == "PUT"][-1]
        self.assertNotIn("sha", put["body"])
        self.assertEqual(put["body"]["branch"], "main")
        self.assertTrue(put["body"]["message"].startswith("Экспорт данных из админки"))

    def test_second_export_updates_with_current_sha(self):
        self.client.post("/api/admin/export")
        self.client.post("/api/admin/export")
        puts = [r for r in self.github.requests if r["method"] == "PUT"]
        self.assertEqual(len(puts), 2)
        stored_sha = self.github.files["snapshot/site.js"]["sha"]
        self.assertEqual(puts[1]["body"]["sha"], stored_sha)

    def test_request_is_authenticated_and_identifies_client(self):
        self.client.post("/api/admin/export")
        for request in self.github.requests:
            self.assertEqual(request["headers"]["Authorization"], f"Bearer {GITHUB_TOKEN}")
            self.assertEqual(request["headers"]["Accept"], "application/vnd.github+json")
            self.assertTrue(request["headers"]["User-Agent"])

    def test_content_sent_is_base64_of_local_file(self):
        self.client.post("/api/admin/export")
        put = [r for r in self.github.requests if r["method"] == "PUT"][-1]
        sent = base64.b64decode(put["body"]["content"]).decode("utf-8")
        self.assertEqual(sent, read_local(self.site_dir))

    def test_bad_token_reports_error_but_keeps_local_copy(self):
        self.build(github_token="wrong", github_repo=REPO, github_api_url=self.github.url)
        self.login_ok()
        body = self.client.post("/api/admin/export").json()
        self.assertTrue(body["local"]["ok"])
        self.assertFalse(body["github"]["ok"])
        self.assertIn("401", body["github"]["error"])
        self.assertEqual(self.github.files, {})

    def test_unreachable_github_reports_error(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            dead_port = s.getsockname()[1]
        self.build(github_token=GITHUB_TOKEN, github_repo=REPO, github_api_url=f"http://127.0.0.1:{dead_port}")
        self.login_ok()
        body = self.client.post("/api/admin/export").json()
        self.assertTrue(body["local"]["ok"])
        self.assertFalse(body["github"]["ok"])
        self.assertIn("Не удалось связаться", body["github"]["error"])

    def test_token_never_leaks_into_responses_or_files(self):
        body = self.client.post("/api/admin/export").json()
        self.assertNotIn(GITHUB_TOKEN, json.dumps(body))
        self.assertNotIn(GITHUB_TOKEN, read_local(self.site_dir))
        self.assertNotIn(GITHUB_TOKEN, self.client.get("/api/site").text)


class SnapshotFormatTests(AppTestCase):
    def test_make_snapshot_js_round_trips_unicode(self):
        payload = {"siteName": "Церковь «Христа»", "exportedAt": "2025-01-01T00:00:00+00:00"}
        text = make_snapshot_js(payload)
        self.assertEqual(parse_snapshot(text), payload)


if __name__ == "__main__":
    import unittest
    unittest.main()
