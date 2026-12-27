import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

# Латинский slug: попадает в адрес страницы города и в ключи данных.
SLUG_PATTERN = r"^[a-z][a-z0-9-]{1,39}$"


class LoginIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    username: str = Field(max_length=100)
    password: str = Field(max_length=200)


class SettingsIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    site_name: str = Field(min_length=1, max_length=200)
    site_url: str = Field(min_length=1, max_length=200)

    @field_validator("site_url")
    @classmethod
    def _check_url(cls, value: str) -> str:
        if not value.startswith(("http://", "https://")):
            raise ValueError("Адрес должен начинаться с http:// или https://")
        return value


class SectionData(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=200)
    subtitle: str = Field(default="", max_length=300)
    text: str = Field(default="", max_length=5000)
    position: int = Field(default=0, ge=0, le=10000)


class SectionCreate(SectionData):
    id: str = Field(pattern=SLUG_PATTERN)


class CityData(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=200)
    address: str = Field(default="", max_length=300)
    phone: str = Field(default="", max_length=100)
    email: str = Field(default="", max_length=200)
    pastor: str = Field(default="", max_length=200)
    services: str = Field(default="", max_length=300)
    position: int = Field(default=0, ge=0, le=10000)


class CityCreate(CityData):
    id: str = Field(pattern=SLUG_PATTERN)


class NewsData(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    date: datetime.date
    title: str = Field(min_length=1, max_length=300)
    text: str = Field(default="", max_length=10000)
    city_id: Optional[str] = Field(default=None, pattern=SLUG_PATTERN)
