from tests.support import PASSWORD, AppTestCase

ADMIN_GET_PATHS = ["/api/admin/settings", "/api/admin/sections", "/api/admin/cities", "/api/admin/news"]


def detail_text(response) -> str:
    body = response.json()
    detail = body.get("detail", "")
    if isinstance(detail, list):
        return "; ".join(item["msg"] for item in detail)
    return str(detail)


class AuthTests(AppTestCase):
    def test_admin_endpoints_require_login(self):
        for path in ADMIN_GET_PATHS:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 401)
        self.assertEqual(self.client.post("/api/admin/export").status_code, 401)
        self.assertEqual(self.client.post("/api/admin/sections", json={"id": "x-y", "title": "t"}).status_code, 401)

    def test_wrong_password_is_rejected(self):
        self.assertEqual(self.login("wrong").status_code, 401)
        self.assertEqual(self.client.get("/api/admin/settings").status_code, 401)

    def test_wrong_username_is_rejected(self):
        response = self.client.post("/api/admin/login", json={"username": "root", "password": PASSWORD})
        self.assertEqual(response.status_code, 401)

    def test_login_opens_admin_and_session_reports_it(self):
        self.assertFalse(self.client.get("/api/admin/session").json()["authenticated"])
        self.login_ok()
        self.assertTrue(self.client.get("/api/admin/session").json()["authenticated"])
        self.assertEqual(self.client.get("/api/admin/settings").status_code, 200)

    def test_logout_closes_admin(self):
        self.login_ok()
        self.client.post("/api/admin/logout")
        self.assertEqual(self.client.get("/api/admin/settings").status_code, 401)

    def test_login_body_is_validated(self):
        response = self.client.post("/api/admin/login", json={"username": "a" * 101, "password": "x"})
        self.assertEqual(response.status_code, 422)


class SettingsTests(AppTestCase):
    def setUp(self):
        super().setUp()
        self.login_ok()

    def test_update_settings(self):
        response = self.client.put("/api/admin/settings",
                                   json={"site_name": "Церковь", "site_url": "https://example.ru"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/api/admin/settings").json(),
                         {"site_name": "Церковь", "site_url": "https://example.ru"})

    def test_url_must_be_http_or_https(self):
        response = self.client.put("/api/admin/settings", json={"site_name": "x", "site_url": "ftp://bad"})
        self.assertEqual(response.status_code, 422)
        self.assertIn("http://", detail_text(response))

    def test_empty_name_is_rejected(self):
        response = self.client.put("/api/admin/settings", json={"site_name": "   ", "site_url": "https://a.ru"})
        self.assertEqual(response.status_code, 422)


class SectionTests(AppTestCase):
    def setUp(self):
        super().setUp()
        self.login_ok()
        self.payload = {"id": "new-section", "title": "Новый раздел", "subtitle": "п", "text": "т", "position": 5}

    def test_create_then_read_then_delete(self):
        created = self.client.post("/api/admin/sections", json=self.payload)
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()["id"], "new-section")
        ids = [s["id"] for s in self.client.get("/api/admin/sections").json()]
        self.assertIn("new-section", ids)

        self.assertEqual(self.client.delete("/api/admin/sections/new-section").status_code, 200)
        self.assertEqual(self.client.delete("/api/admin/sections/new-section").status_code, 404)

    def test_duplicate_id_conflicts(self):
        self.client.post("/api/admin/sections", json=self.payload)
        self.assertEqual(self.client.post("/api/admin/sections", json=self.payload).status_code, 409)

    def test_id_must_be_latin_slug(self):
        for bad in ("Bad Id", "кириллица", "a", "1start", "x_y", "a" * 41):
            with self.subTest(id=bad):
                response = self.client.post("/api/admin/sections", json=dict(self.payload, id=bad))
                self.assertEqual(response.status_code, 422)

    def test_update_keeps_id_and_changes_fields(self):
        self.client.post("/api/admin/sections", json=self.payload)
        response = self.client.put("/api/admin/sections/new-section",
                                   json={"title": "Другое", "subtitle": "", "text": "т2", "position": 1})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["id"], "new-section")
        self.assertEqual(response.json()["title"], "Другое")

    def test_update_missing_section_is_404(self):
        response = self.client.put("/api/admin/sections/absent", json={"title": "x"})
        self.assertEqual(response.status_code, 404)

    def test_position_range_is_enforced(self):
        response = self.client.post("/api/admin/sections", json=dict(self.payload, position=10001))
        self.assertEqual(response.status_code, 422)
        response = self.client.post("/api/admin/sections", json=dict(self.payload, position=-1))
        self.assertEqual(response.status_code, 422)

    def test_text_length_limit(self):
        response = self.client.post("/api/admin/sections", json=dict(self.payload, text="я" * 5001))
        self.assertEqual(response.status_code, 422)


class CityTests(AppTestCase):
    def setUp(self):
        super().setUp()
        self.login_ok()
        self.city = {"id": "tula", "name": "Тула", "address": "ул. Ленина", "phone": "", "email": "",
                     "pastor": "", "services": "", "position": 9}

    def test_create_update_and_id_is_immutable(self):
        self.assertEqual(self.client.post("/api/admin/cities", json=self.city).status_code, 201)
        response = self.client.put("/api/admin/cities/tula", json=dict(self.city, name="Тула (центр)", id="other"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["id"], "tula")
        self.assertEqual(response.json()["name"], "Тула (центр)")

    def test_duplicate_city_conflicts(self):
        self.client.post("/api/admin/cities", json=self.city)
        self.assertEqual(self.client.post("/api/admin/cities", json=self.city).status_code, 409)

    def test_delete_city_removes_its_news(self):
        self.client.post("/api/admin/cities", json=self.city)
        news = self.client.post("/api/admin/news", json={"date": "2025-01-01", "title": "Т", "city_id": "tula"}).json()
        self.assertEqual(self.client.delete("/api/admin/cities/tula").status_code, 200)
        remaining = [n["id"] for n in self.client.get("/api/admin/news").json()]
        self.assertNotIn(news["id"], remaining)

    def test_contacts_are_stored_and_returned(self):
        self.client.post("/api/admin/cities", json=self.city)
        listed = [c for c in self.client.get("/api/admin/cities").json() if c["id"] == "tula"][0]
        self.assertEqual(listed["address"], "ул. Ленина")
        self.assertEqual(listed["position"], 9)

    def test_email_length_limit(self):
        response = self.client.post("/api/admin/cities", json=dict(self.city, email="a" * 201))
        self.assertEqual(response.status_code, 422)


class NewsTests(AppTestCase):
    def setUp(self):
        super().setUp()
        self.login_ok()
        self.client.post("/api/admin/cities", json={"id": "tula", "name": "Тула", "position": 1})

    def test_general_news_has_no_city(self):
        response = self.client.post("/api/admin/news", json={"date": "2025-03-01", "title": "Общая", "text": "т"})
        self.assertEqual(response.status_code, 201)
        self.assertIsNone(response.json()["city_id"])
        self.assertTrue(response.json()["id"].startswith("n"))

    def test_city_news_is_linked(self):
        response = self.client.post("/api/admin/news", json={"date": "2025-03-01", "title": "Местная", "city_id": "tula"})
        self.assertEqual(response.json()["city_id"], "tula")

    def test_date_must_be_real(self):
        response = self.client.post("/api/admin/news", json={"date": "2025-13-45", "title": "x"})
        self.assertEqual(response.status_code, 422)
        response = self.client.post("/api/admin/news", json={"date": "вчера", "title": "x"})
        self.assertEqual(response.status_code, 422)

    def test_title_is_required(self):
        response = self.client.post("/api/admin/news", json={"date": "2025-03-01", "title": ""})
        self.assertEqual(response.status_code, 422)

    def test_unknown_city_is_404(self):
        response = self.client.post("/api/admin/news", json={"date": "2025-03-01", "title": "x", "city_id": "nowhere"})
        self.assertEqual(response.status_code, 404)

    def test_update_can_move_news_to_another_city(self):
        created = self.client.post("/api/admin/news", json={"date": "2025-03-01", "title": "x", "city_id": "tula"}).json()
        response = self.client.put(f"/api/admin/news/{created['id']}",
                                   json={"date": "2025-03-02", "title": "x2", "text": "", "city_id": None})
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json()["city_id"])
        self.assertEqual(response.json()["date"], "2025-03-02")

    def test_update_to_unknown_city_is_404_and_keeps_old_value(self):
        created = self.client.post("/api/admin/news", json={"date": "2025-03-01", "title": "x", "city_id": "tula"}).json()
        response = self.client.put(f"/api/admin/news/{created['id']}",
                                   json={"date": "2025-03-01", "title": "x", "city_id": "nowhere"})
        self.assertEqual(response.status_code, 404)
        kept = [n for n in self.client.get("/api/admin/news").json() if n["id"] == created["id"]][0]
        self.assertEqual(kept["city_id"], "tula")

    def test_delete_news(self):
        created = self.client.post("/api/admin/news", json={"date": "2025-03-01", "title": "x"}).json()
        self.assertEqual(self.client.delete(f"/api/admin/news/{created['id']}").status_code, 200)
        self.assertEqual(self.client.delete(f"/api/admin/news/{created['id']}").status_code, 404)

    def test_city_news_appears_on_public_page(self):
        self.client.post("/api/admin/news", json={"date": "2025-03-01", "title": "Видно", "city_id": "tula"})
        city = [c for c in self.client.get("/api/site").json()["cities"] if c["id"] == "tula"][0]
        self.assertEqual([n["title"] for n in city["news"]], ["Видно"])


if __name__ == "__main__":
    import unittest
    unittest.main()
