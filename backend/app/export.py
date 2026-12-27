"""Экспорт данных сайта в локальную копию snapshot/site.js.

Файл подключается тегом script в index.html и показывается, когда API недоступен.
Публикация на GitHub отключена: сайт работает на сервере, а копия обновляется только на нём.
"""
import json
import os
from pathlib import Path

LOCAL_SNAPSHOT_PATH = Path("snapshot") / "site.js"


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
