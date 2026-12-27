import secrets

from fastapi import HTTPException, Request

SESSION_FLAG = "is_admin"


def require_admin(request: Request) -> None:
    """Зависимость для админских маршрутов: без входа возвращает 401."""
    if not request.session.get(SESSION_FLAG):
        raise HTTPException(status_code=401, detail="Требуется вход в админку")


def credentials_match(request: Request, username: str, password: str) -> bool:
    """Сравнение в постоянное время, чтобы не утекала длина или префикс совпадения."""
    settings = request.app.state.settings
    user_ok = secrets.compare_digest(username.encode("utf-8"), settings.admin_username.encode("utf-8"))
    pass_ok = secrets.compare_digest(password.encode("utf-8"), settings.admin_password.encode("utf-8"))
    return user_ok and pass_ok
