"""Ежедневный бэкап базы SQLite.

Копия делается перед первым изменением базы в каждом дне. Имя файла: site-ГГГГ-ММ-ДД.db.
Копия снимается средствами SQLite (Connection.backup), поэтому она согласована даже при параллельной записи.
Хранятся последние BACKUP_RETENTION копий, более старые удаляются при создании новой.
"""
import os
import re
import sqlite3
import uuid
from datetime import date
from pathlib import Path
from typing import List, Optional

SQLITE_PREFIX = "sqlite:///"
BACKUP_RETENTION = 30
BACKUP_NAME_RE = re.compile(r"^site-\d{4}-\d{2}-\d{2}\.db$")


def sqlite_path(database_url: str) -> Optional[Path]:
    if not database_url.startswith(SQLITE_PREFIX):
        return None
    return Path(database_url[len(SQLITE_PREFIX):])


def list_backups(backup_dir: Path) -> List[Path]:
    """Файлы бэкапов от старых к новым. Имена с ISO-датой сортируются по дате."""
    if not backup_dir.is_dir():
        return []
    return sorted(p for p in backup_dir.iterdir() if p.is_file() and BACKUP_NAME_RE.match(p.name))


def prune_backups(backup_dir: Path, keep: int = BACKUP_RETENTION) -> List[Path]:
    """Удаляет самые старые копии, оставляя `keep` последних. Возвращает удалённые файлы."""
    backups = list_backups(backup_dir)
    removed = backups[:-keep] if keep > 0 else backups
    for path in removed:
        path.unlink()
    return removed


def ensure_daily_backup(database_url: str, backup_dir: Path, today: Optional[date] = None) -> Optional[Path]:
    """Создаёт бэкап, если за указанный день его ещё нет. Возвращает путь к новому файлу или None."""
    db_path = sqlite_path(database_url)
    if db_path is None or not db_path.is_file():
        return None

    today = today or date.today()
    target = backup_dir / f"site-{today.isoformat()}.db"
    if target.exists():
        return None

    backup_dir.mkdir(parents=True, exist_ok=True)
    # Уникальное временное имя: два запроса в один день не пишут в один файл.
    tmp = backup_dir / f".{target.name}.{uuid.uuid4().hex}.tmp"
    source = sqlite3.connect(db_path)
    destination = sqlite3.connect(tmp)
    try:
        source.backup(destination)
    finally:
        destination.close()
        source.close()
    os.replace(tmp, target)
    prune_backups(backup_dir)
    return target
