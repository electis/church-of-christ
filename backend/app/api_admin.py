"""Админское API: вход, экспорт и CRUD для настроек, разделов, городов и новостей.

Все маршруты, кроме входа, требуют сессию администратора.
Перед первой записью в базе за день делается бэкап (см. backup.py).
"""
import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .api_public import build_site_payload
from .auth import SESSION_FLAG, credentials_match, require_admin
from .backup import ensure_daily_backup
from .db import get_db
from .export import LOCAL_SNAPSHOT_PATH, make_snapshot_js, write_local_snapshot
from .models import City, NewsItem, Section, SiteSettings
from .schemas import CityCreate, CityData, LoginIn, NewsData, SectionCreate, SectionData, SettingsIn

WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

auth_router = APIRouter(prefix="/api/admin")
export_router = APIRouter(prefix="/api/admin", dependencies=[Depends(require_admin)])


def backup_before_write(request: Request) -> None:
    """Зависимость для записи в базу: первый запрос на изменение за день сначала сохраняет бэкап."""
    if request.method not in WRITE_METHODS:
        return
    settings = request.app.state.settings
    ensure_daily_backup(settings.database_url, settings.backup_dir)


admin_router = APIRouter(
    prefix="/api/admin",
    dependencies=[Depends(require_admin), Depends(backup_before_write)],
)


# ---------- вход и выход ----------

@auth_router.post("/login")
def login(body: LoginIn, request: Request):
    if not credentials_match(request, body.username, body.password):
        raise HTTPException(status_code=401, detail="Неверный логин или пароль")
    request.session.clear()
    request.session[SESSION_FLAG] = True
    return {"ok": True}


@auth_router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return {"ok": True}


@auth_router.get("/session")
def session_status(request: Request):
    return {"authenticated": bool(request.session.get(SESSION_FLAG))}


# ---------- экспорт ----------

@export_router.post("/export")
def export_site(request: Request, db: Session = Depends(get_db)):
    """Пишет локальную копию данных в snapshot/site.js. База при этом не меняется, бэкап не нужен."""
    payload = build_site_payload(db)
    payload["exportedAt"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    write_local_snapshot(request.app.state.site_dir, make_snapshot_js(payload))
    return {"ok": True, "path": LOCAL_SNAPSHOT_PATH.as_posix(), "exportedAt": payload["exportedAt"]}


# ---------- сериализация ----------

def _settings_out(s: SiteSettings) -> dict:
    return {"site_name": s.site_name, "site_url": s.site_url}


def _section_out(s: Section) -> dict:
    return {"id": s.id, "title": s.title, "subtitle": s.subtitle, "text": s.text, "position": s.position}


def _city_out(c: City) -> dict:
    return {
        "id": c.id,
        "name": c.name,
        "address": c.address,
        "phone": c.phone,
        "email": c.email,
        "pastor": c.pastor,
        "services": c.services,
        "position": c.position,
    }


def _news_out(n: NewsItem) -> dict:
    return {"id": n.id, "city_id": n.city_id, "date": n.date.isoformat(), "title": n.title, "text": n.text}


def _get_or_404(db: Session, model, key, label: str):
    obj = db.get(model, key)
    if obj is None:
        raise HTTPException(status_code=404, detail=f"{label} не найден")
    return obj


def _ensure_new_id(db: Session, model, key: str, label: str) -> None:
    if db.get(model, key) is not None:
        raise HTTPException(status_code=409, detail=f"{label} с таким id уже есть")


# ---------- настройки сайта ----------

@admin_router.get("/settings")
def get_settings(db: Session = Depends(get_db)):
    return _settings_out(_get_or_404(db, SiteSettings, 1, "Настройки"))


@admin_router.put("/settings")
def update_settings(body: SettingsIn, db: Session = Depends(get_db)):
    s = _get_or_404(db, SiteSettings, 1, "Настройки")
    s.site_name = body.site_name
    s.site_url = body.site_url
    db.commit()
    return _settings_out(s)


# ---------- разделы вероучения ----------

@admin_router.get("/sections")
def list_sections(db: Session = Depends(get_db)):
    rows = db.scalars(select(Section).order_by(Section.position, Section.id)).all()
    return [_section_out(s) for s in rows]


@admin_router.post("/sections", status_code=201)
def create_section(body: SectionCreate, db: Session = Depends(get_db)):
    _ensure_new_id(db, Section, body.id, "Раздел")
    s = Section(id=body.id, title=body.title, subtitle=body.subtitle, text=body.text, position=body.position)
    db.add(s)
    db.commit()
    return _section_out(s)


@admin_router.put("/sections/{section_id}")
def update_section(section_id: str, body: SectionData, db: Session = Depends(get_db)):
    s = _get_or_404(db, Section, section_id, "Раздел")
    s.title = body.title
    s.subtitle = body.subtitle
    s.text = body.text
    s.position = body.position
    db.commit()
    return _section_out(s)


@admin_router.delete("/sections/{section_id}")
def delete_section(section_id: str, db: Session = Depends(get_db)):
    s = _get_or_404(db, Section, section_id, "Раздел")
    db.delete(s)
    db.commit()
    return {"ok": True}


# ---------- города ----------

@admin_router.get("/cities")
def list_cities(db: Session = Depends(get_db)):
    rows = db.scalars(select(City).order_by(City.position, City.id)).all()
    return [_city_out(c) for c in rows]


@admin_router.post("/cities", status_code=201)
def create_city(body: CityCreate, db: Session = Depends(get_db)):
    _ensure_new_id(db, City, body.id, "Город")
    c = City(
        id=body.id,
        name=body.name,
        address=body.address,
        phone=body.phone,
        email=body.email,
        pastor=body.pastor,
        services=body.services,
        position=body.position,
    )
    db.add(c)
    db.commit()
    return _city_out(c)


@admin_router.put("/cities/{city_id}")
def update_city(city_id: str, body: CityData, db: Session = Depends(get_db)):
    # id города не меняется: он входит в ссылки #/city/<id>.
    c = _get_or_404(db, City, city_id, "Город")
    c.name = body.name
    c.address = body.address
    c.phone = body.phone
    c.email = body.email
    c.pastor = body.pastor
    c.services = body.services
    c.position = body.position
    db.commit()
    return _city_out(c)


@admin_router.delete("/cities/{city_id}")
def delete_city(city_id: str, db: Session = Depends(get_db)):
    c = _get_or_404(db, City, city_id, "Город")
    # Новости города удаляются каскадно (внешний ключ с ON DELETE CASCADE).
    db.delete(c)
    db.commit()
    return {"ok": True}


# ---------- новости (общие и городские) ----------

@admin_router.get("/news")
def list_news(db: Session = Depends(get_db)):
    rows = db.scalars(select(NewsItem).order_by(NewsItem.date.desc(), NewsItem.id)).all()
    return [_news_out(n) for n in rows]


def _check_city_exists(db: Session, city_id):
    if city_id is not None and db.get(City, city_id) is None:
        raise HTTPException(status_code=404, detail="Город для новости не найден")


@admin_router.post("/news", status_code=201)
def create_news(body: NewsData, db: Session = Depends(get_db)):
    _check_city_exists(db, body.city_id)
    n = NewsItem(
        id="n" + secrets.token_hex(5),
        city_id=body.city_id,
        date=body.date,
        title=body.title,
        text=body.text,
    )
    db.add(n)
    db.commit()
    return _news_out(n)


@admin_router.put("/news/{news_id}")
def update_news(news_id: str, body: NewsData, db: Session = Depends(get_db)):
    n = _get_or_404(db, NewsItem, news_id, "Новость")
    _check_city_exists(db, body.city_id)
    n.city_id = body.city_id
    n.date = body.date
    n.title = body.title
    n.text = body.text
    db.commit()
    return _news_out(n)


@admin_router.delete("/news/{news_id}")
def delete_news(news_id: str, db: Session = Depends(get_db)):
    n = _get_or_404(db, NewsItem, news_id, "Новость")
    db.delete(n)
    db.commit()
    return {"ok": True}
