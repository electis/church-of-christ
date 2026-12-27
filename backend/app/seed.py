"""Начальное наполнение базы из backend/seed/site.json.

Выполняется при старте, только если в базе ещё нет строки настроек сайта.
Чтобы начать с чистого листа, удалите файл базы (по умолчанию backend/data/site.db).
"""
import json
from datetime import date
from pathlib import Path

from .models import City, NewsItem, Section, SiteSettings

SEED_PATH = Path(__file__).resolve().parent.parent / "seed" / "site.json"


def seed_if_empty(session_factory, seed_path: Path = SEED_PATH) -> bool:
    with session_factory() as db:
        if db.get(SiteSettings, 1) is not None:
            return False

        data = json.loads(seed_path.read_text(encoding="utf-8"))
        db.add(SiteSettings(id=1, site_name=data["siteName"], site_url=data["siteUrl"]))

        for position, s in enumerate(data["sections"]):
            db.add(
                Section(
                    id=s["id"],
                    title=s["title"],
                    subtitle=s.get("subtitle", ""),
                    text=s.get("text", ""),
                    position=position,
                )
            )

        for item in data["news"]:
            db.add(_news(item, city_id=None))

        for position, c in enumerate(data["cities"]):
            contacts = c.get("contacts", {})
            db.add(
                City(
                    id=c["id"],
                    name=c["name"],
                    address=contacts.get("address", ""),
                    phone=contacts.get("phone", ""),
                    email=contacts.get("email", ""),
                    pastor=contacts.get("pastor", ""),
                    services=contacts.get("services", ""),
                    position=position,
                )
            )
            for item in c.get("news", []):
                db.add(_news(item, city_id=c["id"]))

        db.commit()
    return True


def _news(item: dict, city_id) -> NewsItem:
    return NewsItem(
        id=item["id"],
        city_id=city_id,
        date=date.fromisoformat(item["date"]),
        title=item["title"],
        text=item.get("text", ""),
    )
