import datetime
from typing import Optional

from sqlalchemy import Date, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


class SiteSettings(Base):
    """Одна строка (id = 1): название и адрес сайта."""

    __tablename__ = "site_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    site_name: Mapped[str] = mapped_column(String(200))
    site_url: Mapped[str] = mapped_column(String(200))


class Section(Base):
    """Раздел вероучения. id попадает в данные, поэтому после создания не меняется."""

    __tablename__ = "sections"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    subtitle: Mapped[str] = mapped_column(String(300), default="")
    text: Mapped[str] = mapped_column(Text, default="")
    position: Mapped[int] = mapped_column(Integer, default=0)


class City(Base):
    """Городская община. id — латинский slug, он входит в адрес страницы #/city/<id>."""

    __tablename__ = "cities"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    address: Mapped[str] = mapped_column(String(300), default="")
    phone: Mapped[str] = mapped_column(String(100), default="")
    email: Mapped[str] = mapped_column(String(200), default="")
    pastor: Mapped[str] = mapped_column(String(200), default="")
    services: Mapped[str] = mapped_column(String(300), default="")
    position: Mapped[int] = mapped_column(Integer, default=0)


class NewsItem(Base):
    """Новость. city_id пустой у общих новостей и заполнен у новостей города."""

    __tablename__ = "news"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    city_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("cities.id", ondelete="CASCADE"), index=True, nullable=True
    )
    date: Mapped[datetime.date] = mapped_column(Date)
    title: Mapped[str] = mapped_column(String(300))
    text: Mapped[str] = mapped_column(Text, default="")
