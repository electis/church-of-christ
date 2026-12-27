"""Проверки фронтенда без браузера: движок V8 из mini-racer выполняет настоящие файлы сайта.

Что проверяется:
- js/config.js выбирает адрес API по протоколу и хосту;
- js/site-loader.js берёт API, а при сбое — локальную копию (window.SITE_SNAPSHOT);
- все Vue-шаблоны компилируются, а скрипты разбираются без синтаксических ошибок.

Что не проверяется: поведение в DOM (клики, рендер). Для этого нужен браузер.
"""
import json
import re
import unittest
from pathlib import Path

try:
    from py_mini_racer import MiniRacer
except ImportError:  # пакет не установлен: тесты фронтенда пропускаются
    MiniRacer = None

SITE = Path(__file__).resolve().parent.parent.parent
GOOD_SITE = json.dumps({"siteName": "X", "sections": [], "news": [], "cities": []})


def read(rel: str) -> str:
    return (SITE / rel).read_text(encoding="utf-8")


@unittest.skipIf(MiniRacer is None, "установите backend/requirements-dev.txt, чтобы запускать тесты фронтенда")
class LoaderTests(unittest.TestCase):
    def run_loader(self, location: dict, routes: dict, snapshot: bool = True):
        """Запускает config.js и site-loader.js с подставным fetch. Возвращает результат и список запрошенных URL."""
        ctx = MiniRacer()
        ctx.eval(f"""
          var window = this;
          window.location = {json.dumps(location)};
          var __requested = [];
          var __routes = {json.dumps(routes)};
          function fetch(url) {{
            __requested.push(url);
            var r = __routes[url];
            if (!r) return Promise.reject(new TypeError("Failed to fetch"));
            return Promise.resolve({{ ok: r[0] === 200, status: r[0], json: function () {{
              try {{ return Promise.resolve(JSON.parse(r[1])); }} catch (e) {{ return Promise.reject(e); }}
            }} }});
          }}
        """)
        ctx.eval(read("js/config.js"))
        if snapshot:
            ctx.eval(read("snapshot/site.js"))
        ctx.eval(read("js/site-loader.js"))
        ctx.eval("""
          var __out = null;
          window.loadSiteData().then(function (r) {
            __out = { source: r.source, cities: r.data.cities.length };
          }, function (e) { __out = { error: String(e) }; });
        """)
        ctx.eval("1")  # даём промису выполниться
        result = json.loads(ctx.eval("JSON.stringify(__out)"))
        requested = json.loads(ctx.eval("JSON.stringify(__requested)"))
        return result, requested, ctx.eval("window.SITE_CONFIG.apiBase")

    def test_file_open_uses_local_backend(self):
        result, requested, base = self.run_loader({"protocol": "file:", "hostname": ""},
                                                  {"http://localhost:8000/api/site": [200, GOOD_SITE]})
        self.assertEqual(base, "http://localhost:8000")
        self.assertEqual(result["source"], "api")
        self.assertEqual(requested, ["http://localhost:8000/api/site"])

    def test_localhost_uses_local_backend(self):
        _, _, base = self.run_loader({"protocol": "http:", "hostname": "localhost"}, {})
        self.assertEqual(base, "http://localhost:8000")

    def test_github_pages_uses_production_base(self):
        _, requested, base = self.run_loader({"protocol": "https:", "hostname": "electis.github.io"}, {})
        self.assertEqual(base, "")
        self.assertEqual(requested, ["/api/site"])

    def test_falls_back_to_snapshot_when_api_is_down(self):
        result, requested, _ = self.run_loader({"protocol": "file:", "hostname": ""}, {})
        self.assertEqual(result, {"source": "snapshot", "cities": 3})
        self.assertEqual(requested, ["http://localhost:8000/api/site"])

    def test_falls_back_when_api_returns_error_status(self):
        result, _, _ = self.run_loader({"protocol": "https:", "hostname": "electis.github.io"},
                                       {"/api/site": [503, ""]})
        self.assertEqual(result["source"], "snapshot")

    def test_falls_back_when_api_returns_html(self):
        result, _, _ = self.run_loader({"protocol": "https:", "hostname": "electis.github.io"},
                                       {"/api/site": [200, "<html>not json</html>"]})
        self.assertEqual(result["source"], "snapshot")

    def test_falls_back_when_api_has_wrong_shape(self):
        result, _, _ = self.run_loader({"protocol": "https:", "hostname": "electis.github.io"},
                                       {"/api/site": [200, '{"unexpected": true}']})
        self.assertEqual(result["source"], "snapshot")

    def test_error_when_api_and_snapshot_are_both_missing(self):
        result, _, _ = self.run_loader({"protocol": "https:", "hostname": "electis.github.io"}, {}, snapshot=False)
        self.assertIn("error", result)

    def test_api_wins_over_snapshot(self):
        result, _, _ = self.run_loader({"protocol": "https:", "hostname": "electis.github.io"},
                                       {"/api/site": [200, GOOD_SITE]})
        self.assertEqual(result["source"], "api")


@unittest.skipIf(MiniRacer is None, "установите backend/requirements-dev.txt, чтобы запускать тесты фронтенда")
class SyntaxAndTemplateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx = MiniRacer()
        cls.ctx.eval("var window = this; var document = undefined;")
        cls.ctx.eval(read("js/vendor/vue.global.prod.js"))

    def compile_errors(self, template: str) -> list:
        # Vue в браузере декодирует сущности через DOM, которого здесь нет. Оператор && в атрибутах
        # заменяем на || той же структуры: проверяется разбор шаблона, а не декодирование.
        template = template.replace("&&", "||")
        result = self.ctx.eval(f"""
          (function () {{
            var errors = [];
            try {{
              Vue.compile({json.dumps(template)}, {{ onError: function (e) {{ errors.push(e.message || String(e)); }} }});
            }} catch (e) {{ errors.push("THROW: " + e); }}
            return JSON.stringify(errors);
          }})()
        """)
        return json.loads(result)

    def js_syntax_error(self, source: str):
        result = self.ctx.eval(f"""
          (function () {{
            try {{ new Function({json.dumps(source)}); return null; }}
            catch (e) {{ return String(e); }}
          }})()
        """)
        return result

    def test_scripts_parse(self):
        for rel in ("js/app.js", "js/config.js", "js/site-loader.js", "admin/admin.js", "snapshot/site.js"):
            with self.subTest(file=rel):
                self.assertIsNone(self.js_syntax_error(read(rel)))

    def test_admin_templates_compile(self):
        templates = re.findall(r"template:\s*`(.*?)`", read("admin/admin.js"), flags=re.S)
        self.assertGreaterEqual(len(templates), 5)
        for index, template in enumerate(templates):
            with self.subTest(template=index):
                self.assertEqual(self.compile_errors(template), [])

    def test_public_page_template_compiles(self):
        html = read("index.html")
        template = re.search(r'<div id="app">(.*)</div>\s*<script', html, flags=re.S).group(1)
        self.assertEqual(self.compile_errors(template), [])

    def test_news_list_component_compiles(self):
        template = re.search(r"template: `(.*?)`", read("js/app.js"), flags=re.S).group(1)
        self.assertEqual(self.compile_errors(template), [])


class ConfigShapeTests(unittest.TestCase):
    """Проверки без движка: на случай, если mini-racer не установлен."""

    def test_config_exposes_api_base_only(self):
        source = read("js/config.js")
        self.assertIn("window.SITE_CONFIG", source)
        self.assertIn("apiBase", source)

    def test_index_loads_scripts_in_required_order(self):
        html = read("index.html")
        order = [html.index(name) for name in ("js/config.js", "snapshot/site.js", "js/site-loader.js", "js/app.js")]
        self.assertEqual(order, sorted(order))


if __name__ == "__main__":
    unittest.main()
