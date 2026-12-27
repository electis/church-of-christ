import json

from fastapi.testclient import TestClient

from app.config import BACKEND_DIR
from app.main import create_app
from tests.support import AppTestCase

SEED = json.loads((BACKEND_DIR / "seed" / "site.json").read_text(encoding="utf-8"))


class SeedTests(AppTestCase):
    def test_first_start_loads_seed_data(self):
        site = self.client.get("/api/site").json()
        self.assertEqual(len(site["sections"]), len(SEED["sections"]))
        self.assertEqual(len(site["news"]), len(SEED["news"]))
        self.assertEqual([c["id"] for c in site["cities"]], [c["id"] for c in SEED["cities"]])
        city_news = sum(len(c["news"]) for c in site["cities"])
        self.assertEqual(city_news, sum(len(c["news"]) for c in SEED["cities"]))

    def test_seed_runs_only_once(self):
        self.login_ok()
        self.assertEqual(self.client.delete("/api/admin/cities/moscow").status_code, 200)

        # Новый запуск на той же базе не должен вернуть удалённый город.
        restarted = TestClient(create_app(self.settings, site_dir=self.site_dir))
        ids = [c["id"] for c in restarted.get("/api/site").json()["cities"]]
        self.assertNotIn("moscow", ids)


class PublicShapeTests(AppTestCase):
    def test_top_level_keys_match_frontend_contract(self):
        site = self.client.get("/api/site").json()
        self.assertEqual(set(site), {"siteName", "siteUrl", "sections", "news", "cities"})

    def test_section_fields_exclude_internal_position(self):
        section = self.client.get("/api/site").json()["sections"][0]
        self.assertEqual(set(section), {"id", "title", "subtitle", "text"})

    def test_city_contacts_are_nested_and_complete(self):
        city = self.client.get("/api/site").json()["cities"][0]
        self.assertEqual(set(city), {"id", "name", "contacts", "news"})
        self.assertEqual(set(city["contacts"]), {"address", "phone", "email", "pastor", "services"})

    def test_news_dates_are_iso_strings(self):
        for item in self.client.get("/api/site").json()["news"]:
            self.assertRegex(item["date"], r"^\d{4}-\d{2}-\d{2}$")

    def test_general_news_excludes_city_news(self):
        site = self.client.get("/api/site").json()
        city_ids = {n["id"] for c in site["cities"] for n in c["news"]}
        general_ids = {n["id"] for n in site["news"]}
        self.assertTrue(city_ids)
        self.assertFalse(city_ids & general_ids)

    def test_general_news_sorted_newest_first(self):
        dates = [n["date"] for n in self.client.get("/api/site").json()["news"]]
        self.assertEqual(dates, sorted(dates, reverse=True))

    def test_cities_follow_position_order(self):
        self.login_ok()
        # Исходно: moscow 0, spb 1, novosibirsk 2. Опускаем moscow в конец.
        self.client.put("/api/admin/cities/moscow", json={"name": "Москва", "position": 5})
        ids = [c["id"] for c in self.client.get("/api/site").json()["cities"]]
        self.assertEqual(ids, ["spb", "novosibirsk", "moscow"])

    def test_site_settings_are_reflected(self):
        self.login_ok()
        self.client.put("/api/admin/settings", json={"site_name": "Новое имя", "site_url": "https://new.example"})
        site = self.client.get("/api/site").json()
        self.assertEqual(site["siteName"], "Новое имя")
        self.assertEqual(site["siteUrl"], "https://new.example")


if __name__ == "__main__":
    import unittest
    unittest.main()
