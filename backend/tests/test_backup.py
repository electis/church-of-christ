import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path

from app.backup import BACKUP_RETENTION, ensure_daily_backup, prune_backups
from tests.support import AppTestCase


def backup_files(folder: Path) -> list:
    return sorted(p.name for p in folder.glob("site-*.db")) if folder.exists() else []


def sections_in(db_file: Path) -> list:
    with sqlite3.connect(db_file) as conn:
        return [row[0] for row in conn.execute("SELECT id FROM sections ORDER BY id")]


class EnsureDailyBackupTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="church-backup-"))
        self.db = self.dir / "site.db"
        with sqlite3.connect(self.db) as conn:
            conn.execute("CREATE TABLE items (value TEXT)")
            conn.execute("INSERT INTO items VALUES ('original')")
        self.url = f"sqlite:///{self.db}"
        self.backups = self.dir / "backups"

    def test_first_call_of_the_day_creates_backup(self):
        created = ensure_daily_backup(self.url, self.backups, today=date(2026, 1, 10))
        self.assertEqual(created.name, "site-2026-01-10.db")
        self.assertTrue(created.is_file())

    def test_second_call_same_day_creates_nothing(self):
        ensure_daily_backup(self.url, self.backups, today=date(2026, 1, 10))
        self.assertIsNone(ensure_daily_backup(self.url, self.backups, today=date(2026, 1, 10)))
        self.assertEqual(backup_files(self.backups), ["site-2026-01-10.db"])

    def test_new_day_creates_a_new_backup(self):
        ensure_daily_backup(self.url, self.backups, today=date(2026, 1, 10))
        ensure_daily_backup(self.url, self.backups, today=date(2026, 1, 11))
        self.assertEqual(backup_files(self.backups), ["site-2026-01-10.db", "site-2026-01-11.db"])

    def test_backup_is_a_consistent_copy_of_the_database(self):
        created = ensure_daily_backup(self.url, self.backups, today=date(2026, 1, 10))
        with sqlite3.connect(created) as conn:
            self.assertEqual(conn.execute("SELECT value FROM items").fetchall(), [("original",)])

    def test_no_tmp_files_left_behind(self):
        ensure_daily_backup(self.url, self.backups, today=date(2026, 1, 10))
        self.assertEqual(list(self.backups.glob("*.tmp")), [])

    def test_non_sqlite_url_is_skipped(self):
        self.assertIsNone(ensure_daily_backup("postgresql://u:p@h/db", self.backups, today=date(2026, 1, 10)))
        self.assertFalse(self.backups.exists())

    def test_missing_database_file_is_skipped(self):
        url = f"sqlite:///{self.dir / 'absent.db'}"
        self.assertIsNone(ensure_daily_backup(url, self.backups, today=date(2026, 1, 10)))


class RetentionTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="church-retention-"))
        self.db = self.dir / "site.db"
        with sqlite3.connect(self.db) as conn:
            conn.execute("CREATE TABLE items (value TEXT)")
        self.url = f"sqlite:///{self.db}"
        self.backups = self.dir / "backups"

    def make_days(self, count: int):
        start = date(2026, 1, 1)
        for offset in range(count):
            day = date.fromordinal(start.toordinal() + offset)
            ensure_daily_backup(self.url, self.backups, today=day)

    def test_keeps_exactly_thirty_newest_copies(self):
        self.make_days(32)
        names = backup_files(self.backups)
        self.assertEqual(len(names), BACKUP_RETENTION)
        self.assertEqual(names[0], "site-2026-01-03.db")
        self.assertEqual(names[-1], "site-2026-02-01.db")

    def test_under_limit_nothing_is_removed(self):
        self.make_days(BACKUP_RETENTION)
        self.assertEqual(len(backup_files(self.backups)), BACKUP_RETENTION)

    def test_unrelated_files_are_never_touched(self):
        self.backups.mkdir(parents=True)
        (self.backups / "notes.txt").write_text("keep me", encoding="utf-8")
        (self.backups / "site-manual-copy.db").write_bytes(b"x")
        self.make_days(BACKUP_RETENTION + 2)
        self.assertTrue((self.backups / "notes.txt").exists())
        self.assertTrue((self.backups / "site-manual-copy.db").exists())

    def test_prune_removes_oldest_first(self):
        self.make_days(5)
        removed = prune_backups(self.backups, keep=3)
        self.assertEqual([p.name for p in removed], ["site-2026-01-01.db", "site-2026-01-02.db"])
        self.assertEqual(backup_files(self.backups), ["site-2026-01-03.db", "site-2026-01-04.db", "site-2026-01-05.db"])


class BackupOnWriteTests(AppTestCase):
    def setUp(self):
        super().setUp()
        self.login_ok()
        self.backup_dir = self.settings.backup_dir

    def test_no_backup_before_any_write(self):
        self.client.get("/api/site")
        self.client.get("/api/admin/sections")
        self.assertEqual(backup_files(self.backup_dir), [])

    def test_first_write_of_the_day_backs_up_state_before_the_change(self):
        response = self.client.post("/api/admin/sections",
                                    json={"id": "bk-first", "title": "Первый", "position": 1})
        self.assertEqual(response.status_code, 201)
        files = backup_files(self.backup_dir)
        self.assertEqual(len(files), 1)
        backup = self.backup_dir / files[0]
        self.assertNotIn("bk-first", sections_in(backup), "бэкап снят до изменения")
        live_ids = [s["id"] for s in self.client.get("/api/admin/sections").json()]
        self.assertIn("bk-first", live_ids)

    def test_later_writes_same_day_do_not_add_backups(self):
        self.client.post("/api/admin/sections", json={"id": "bk-one", "title": "Один"})
        self.client.put("/api/admin/settings", json={"site_name": "Имя", "site_url": "https://x.ru"})
        self.client.delete("/api/admin/sections/bk-one")
        self.assertEqual(len(backup_files(self.backup_dir)), 1)

    def test_export_does_not_back_up_database(self):
        self.client.post("/api/admin/export")
        self.assertEqual(backup_files(self.backup_dir), [])

    def test_failed_write_on_missing_entity_still_counts_as_attempt(self):
        # Бэкап снимается до выполнения запроса, поэтому даже 404 при записи оставляет копию за день.
        self.client.delete("/api/admin/sections/absent")
        self.assertEqual(len(backup_files(self.backup_dir)), 1)


if __name__ == "__main__":
    unittest.main()
