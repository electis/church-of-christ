import json

from app.export import make_snapshot_js
from tests.support import AppTestCase


def read_local(site_dir) -> str:
    return (site_dir / "snapshot" / "site.js").read_text(encoding="utf-8")


def parse_snapshot(text: str) -> dict:
    prefix = "window.SITE_SNAPSHOT = "
    body_start = text.index(prefix) + len(prefix)
    return json.loads(text[body_start:text.rindex(";")])


class ExportTests(AppTestCase):
    def setUp(self):
        super().setUp()
        self.login_ok()

    def test_export_requires_login(self):
        self.client.post("/api/admin/logout")
        self.assertEqual(self.client.post("/api/admin/export").status_code, 401)

    def test_export_writes_local_snapshot(self):
        before = read_local(self.site_dir)
        self.client.put("/api/admin/settings", json={"site_name": "Меняю", "site_url": "https://x.ru"})
        response = self.client.post("/api/admin/export")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertTrue(body["ok"])
        self.assertEqual(body["path"], "snapshot/site.js")
        self.assertNotEqual(read_local(self.site_dir), before, "файл должен обновиться")

    def test_response_has_no_github_fields(self):
        body = self.client.post("/api/admin/export").json()
        self.assertEqual(set(body), {"ok", "path", "exportedAt"})

    def test_snapshot_contains_current_data_and_timestamp(self):
        self.client.put("/api/admin/settings", json={"site_name": "Меняю", "site_url": "https://x.ru"})
        self.client.post("/api/admin/export")
        data = parse_snapshot(read_local(self.site_dir))
        self.assertEqual(data["siteName"], "Меняю")
        self.assertIn("exportedAt", data)
        self.assertEqual(set(data), {"siteName", "siteUrl", "sections", "news", "cities", "exportedAt"})

    def test_snapshot_is_a_script_not_json(self):
        self.client.post("/api/admin/export")
        text = read_local(self.site_dir)
        self.assertTrue(text.startswith("//"))
        self.assertIn("window.SITE_SNAPSHOT = {", text)

    def test_write_is_atomic_no_tmp_left_behind(self):
        self.client.post("/api/admin/export")
        self.assertEqual(list((self.site_dir / "snapshot").glob("*.tmp")), [])

    def test_export_round_trip_matches_public_api(self):
        self.client.post("/api/admin/export")
        public = self.client.get("/api/site").json()
        snapshot = parse_snapshot(read_local(self.site_dir))
        snapshot.pop("exportedAt")
        self.assertEqual(snapshot, public)

    def test_export_does_not_create_database_backup(self):
        self.client.post("/api/admin/export")
        self.assertFalse(self.settings.backup_dir.exists() and any(self.settings.backup_dir.iterdir()))

    def test_snapshot_round_trips_unicode(self):
        payload = {"siteName": "Церковь «Христа»", "exportedAt": "2025-01-01T00:00:00+00:00"}
        self.assertEqual(parse_snapshot(make_snapshot_js(payload)), payload)


if __name__ == "__main__":
    import unittest
    unittest.main()
