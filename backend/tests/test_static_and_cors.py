from tests.support import AppTestCase


class StaticTests(AppTestCase):
    def test_public_site_is_served(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn('id="app"', response.text)

    def test_site_assets_are_served(self):
        for path in ("/css/style.css", "/js/app.js", "/js/config.js", "/js/site-loader.js",
                     "/js/vendor/vue.global.prod.js", "/snapshot/site.js"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

    def test_admin_page_is_served(self):
        response = self.client.get("/admin/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("/admin/admin.js", response.text)

    def test_admin_without_slash_redirects(self):
        response = self.client.get("/admin", follow_redirects=False)
        self.assertEqual(response.status_code, 307)
        self.assertEqual(response.headers["location"], "/admin/")

    def test_backend_sources_and_secrets_are_not_served(self):
        for path in ("/backend/app/main.py", "/backend/.env", "/backend/data/site.db",
                     "/backend/seed/site.json", "/.env", "/README.md"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)

    def test_api_docs_are_disabled(self):
        self.assertEqual(self.client.get("/docs").status_code, 404)
        self.assertEqual(self.client.get("/openapi.json").status_code, 404)


class CorsTests(AppTestCase):
    def test_localhost_origin_can_read_public_api(self):
        response = self.client.get("/api/site", headers={"Origin": "http://localhost:8000"})
        self.assertEqual(response.headers.get("access-control-allow-origin"), "http://localhost:8000")

    def test_production_site_is_same_origin_so_no_cors_needed(self):
        response = self.client.get("/api/site", headers={"Origin": "https://church.electis.ru"})
        self.assertNotIn("access-control-allow-origin", response.headers)

    def test_file_origin_can_read_public_api(self):
        response = self.client.get("/api/site", headers={"Origin": "null"})
        self.assertEqual(response.headers.get("access-control-allow-origin"), "null")

    def test_foreign_origin_gets_no_cors_header(self):
        response = self.client.get("/api/site", headers={"Origin": "https://evil.example"})
        self.assertNotIn("access-control-allow-origin", response.headers)

    def test_credentials_are_never_allowed_cross_origin(self):
        response = self.client.get("/api/site", headers={"Origin": "http://localhost:8000"})
        self.assertNotIn("access-control-allow-credentials", response.headers)

    def test_only_get_is_allowed_cross_origin(self):
        response = self.client.options("/api/site", headers={
            "Origin": "http://localhost:8000", "Access-Control-Request-Method": "POST"})
        allowed = response.headers.get("access-control-allow-methods", "")
        self.assertNotIn("POST", allowed)


if __name__ == "__main__":
    import unittest
    unittest.main()
