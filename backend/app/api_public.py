"""Публичное API. Отдаёт данные в той же форме, что раньше была window.SITE_DATA."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import get_db
from .models import City, NewsItem, Section, SiteSettings

router = APIRouter(prefix="/api")


def _news_out(item: NewsItem) -> dict:
    return {"id": item.id, "date": item.date.isoformat(), "title": item.title, "text": item.text}


def build_site_payload(db: Session) -> dict:
    """Все данные сайта в публичной форме. Используется и API, и экспортом."""
    settings = db.get(SiteSettings, 1)
    if settings is None:
        raise HTTPException(status_code=500, detail="База не инициализирована")

    sections = db.scalars(select(Section).order_by(Section.position, Section.id)).all()
    cities = db.scalars(select(City).order_by(City.position, City.id)).all()
    news = db.scalars(select(NewsItem).order_by(NewsItem.date.desc(), NewsItem.id)).all()

    general_news = []
    city_news = {}
    for item in news:
        if item.city_id is None:
            general_news.append(_news_out(item))
        else:
            city_news.setdefault(item.city_id, []).append(_news_out(item))

    return {
        "siteName": settings.site_name,
        "siteUrl": settings.site_url,
        "sections": [
            {"id": s.id, "title": s.title, "subtitle": s.subtitle, "text": s.text} for s in sections
        ],
        "news": general_news,
        "cities": [
            {
                "id": c.id,
                "name": c.name,
                "contacts": {
                    "address": c.address,
                    "phone": c.phone,
                    "email": c.email,
                    "pastor": c.pastor,
                    "services": c.services,
                },
                "news": city_news.get(c.id, []),
            }
            for c in cities
        ],
    }


@router.get("/site")
def get_site(db: Session = Depends(get_db)):
    return build_site_payload(db)
