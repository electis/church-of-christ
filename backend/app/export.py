"""Экспорт данных сайта: локальная копия и публикация на GitHub.

Локальная копия — файл snapshot/site.js в корне сайта. Его подключает index.html
и показывает, когда API недоступен. Тот же файл коммитится в репозиторий через
GitHub Contents API, поэтому GitHub Pages получает ту же копию.
"""
import base64
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from .config import Settings

LOCAL_SNAPSHOT_PATH = Path("snapshot") / "site.js"
REQUEST_TIMEOUT_SECONDS = 15


class GitHubError(Exception):
    """Ошибка публикации. Текст не содержит токен."""


def make_snapshot_js(payload: dict) -> str:
    """Превращает данные сайта в JS-файл, который подключается тегом script (работает и при открытии file://)."""
    body = json.dumps(payload, ensure_ascii=False, indent=2)
    header = "// Локальная копия данных сайта. Создана экспортом из админки, вручную не редактируйте.\n"
    return f"{header}window.SITE_SNAPSHOT = {body};\n"


def write_local_snapshot(site_dir: Path, content: str) -> Path:
    """Атомарная запись: сначала во временный файл, затем переименование."""
    target = site_dir / LOCAL_SNAPSHOT_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, target)
    return target


def _github_request(method: str, url: str, token: str, body=None) -> dict:
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "church-of-christ-admin",
    }
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            return json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as err:
        if err.code == 404 and method == "GET":
            raise
        message = ""
        try:
            message = json.loads(err.read() or b"{}").get("message", "")
        except ValueError:
            pass
        raise GitHubError(f"GitHub ответил HTTP {err.code}" + (f": {message}" if message else "")) from None
    except (urllib.error.URLError, TimeoutError, OSError) as err:
        raise GitHubError(f"Не удалось связаться с GitHub: {err.__class__.__name__}") from None


def publish_to_github(settings: Settings, content: str) -> dict:
    """Создаёт или обновляет файл снапшота коммитом в выбранной ветке."""
    path = urllib.parse.quote(settings.github_snapshot_path)
    base = f"{settings.github_api_url.rstrip('/')}/repos/{settings.github_repo}/contents/{path}"
    branch = urllib.parse.quote(settings.github_branch)

    # Для обновления файла GitHub требует его текущий blob sha.
    sha = None
    try:
        current = _github_request("GET", f"{base}?ref={branch}", settings.github_token)
        sha = current.get("sha")
    except urllib.error.HTTPError as err:
        if err.code != 404:
            raise GitHubError(f"GitHub ответил HTTP {err.code} при чтении файла") from None

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    body = {
        "message": f"Экспорт данных из админки ({stamp})",
        "content": base64.b64encode(content.encode("utf-8")).decode("ascii"),
        "branch": settings.github_branch,
    }
    if sha:
        body["sha"] = sha

    result = _github_request("PUT", base, settings.github_token, body)
    commit = result.get("commit", {})
    return {"commit": commit.get("sha", ""), "url": commit.get("html_url", "")}
