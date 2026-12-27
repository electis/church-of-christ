# Церковь Христа — сайт

Сайт на Vue 3 без сборки. Данные лежат в SQLite и отдаются через API на FastAPI. Редактирование идёт в админке по адресу `/admin/`.

- Продакшен: https://church.electis.ru (сервер 62.113.115.21, nginx → uvicorn под supervisor).
- Локально: `backend/` и `index.html` работают без сервера, если бэкенд запущен на `localhost:8000`.

## Запуск локально

Нужен Python 3.9 или новее.

1. Зависимости:
   ```
   cd backend
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```
2. Файл `backend/.env`. Шаблон: `backend/.env.example`. Обязательны `ADMIN_PASSWORD` и `SECRET_KEY`.
3. Сервер:
   ```
   .venv/bin/uvicorn app.main:app --reload --port 8000
   ```

Затем откройте http://localhost:8000 (сайт) или http://localhost:8000/admin/ (админка). Можно и просто дважды кликнуть по `index.html`: `js/config.js` направит запросы на `localhost:8000`.

## Тесты

Тесты на `unittest` из стандартной библиотеки, без pytest.

```
cd backend
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m unittest discover -s tests -t . -v
```

- `test_config.py`: разбор `.env`, приоритет среды, ошибки запуска.
- `test_public_api.py`: начальное наполнение, форма `/api/site`, порядок выдачи.
- `test_admin_api.py`: вход и выход, доступ только с сессией, валидация, CRUD, каскадное удаление новостей города.
- `test_backup.py`: ежедневный бэкап перед первой записью за день.
- `test_export.py`: экспорт локальной копии.
- `test_static_and_cors.py`: что раздаётся, что закрыто, CORS.
- `test_frontend.py`: выбор адреса API, запасная копия, компиляция Vue-шаблонов (через mini-racer, без браузера).

Тесты работают во временных папках и не трогают настоящую базу, `snapshot/` и `.env`.

## Структура

```
index.html          публичный сайт (разметка)
css/style.css       оформление сайта
js/config.js        адрес API: локальный бэкенд или тот же домен
js/site-loader.js   загрузка данных: API, при сбое — локальная копия
js/app.js           приложение сайта на Vue 3, маршруты по хэшу (#/news, #/city/<id>)
js/vendor/          Vue 3 (локальная копия)
snapshot/site.js    локальная копия данных (создаётся экспортом, не в git)
admin/              админка: index.html, admin.js, admin.css
backend/
  app/              FastAPI: API, вход, экспорт, бэкапы, работа с базой
  seed/site.json    начальные данные для первой загрузки базы
  data/site.db      база SQLite (не в git)
  backups/          ежедневные бэкапы базы (не в git)
  .env              секреты (не в git)
deploy/
  update.sh                       обновление на сервере
  supervisor/church-of-christ.conf  программа supervisor
  nginx/church.electis.ru.conf      сайт nginx
```

## Экспорт

Кнопка «Экспорт» в админке обновляет `snapshot/site.js` на том сервере, где запущен бэкенд. Сайт показывает эту копию, если API недоступен. Публикации в GitHub нет: сайт работает с сервера.

## Бэкапы базы

Перед первым изменением базы в каждом дне бэкенд сохраняет копию в `backend/backups/site-ГГГГ-ММ-ДД.db`. Копия снимается средствами SQLite, поэтому она согласована. Экспорт и чтение бэкап не создают.

Хранятся 30 последних копий. При создании новой удаляются самые старые файлы с таким именем. Прочие файлы в папке не трогаются. Число задано константой `BACKUP_RETENTION` в `backend/app/backup.py`.

День считается по часовому поясу процесса. На сервере задан `TZ=Europe/Moscow` в supervisor.

## Деплой на VPS

Сервер: Ubuntu 26.04, nginx, supervisor, uv. Сайт и бэкенд лежат в `/www/church-of-christ`, программа работает от пользователя `church`.

Первичная настройка уже сделана. Для справки:
- клон репозитория в `/www/church-of-christ`, зависимости в `backend/.venv` через `uv`;
- `backend/.env` с правами `600` владельца `church`;
- `deploy/supervisor/church-of-christ.conf` → `/etc/supervisor/conf.d/`, затем `supervisorctl reread && supervisorctl update`;
- `deploy/nginx/church.electis.ru.conf` → `/etc/nginx/sites-available/`, ссылка в `sites-enabled`, сертификат Let's Encrypt, затем `nginx -t && systemctl reload nginx`.

Обновление:

```
sudo bash /www/church-of-christ/deploy/update.sh
```

Скрипт подтягивает код из git, обновляет зависимости, перезапускает программу и проверяет `/api/site`.

## Переменные окружения

| Переменная | Обязательна | По умолчанию | Назначение |
|---|---|---|---|
| `ADMIN_PASSWORD` | да | — | пароль администратора |
| `SECRET_KEY` | да | — | подпись сессий, не короче 16 символов |
| `ADMIN_USERNAME` | нет | `admin` | логин администратора |
| `DATABASE_URL` | нет | `sqlite:///backend/data/site.db` | база SQLite |
| `BACKUP_DIR` | нет | `backend/backups` | папка ежедневных бэкапов |
| `COOKIE_SECURE` | нет | `0` | `1`: cookie только по HTTPS (на сервере включён) |
| `CORS_ORIGINS` | нет | localhost и `null` | источники для чтения публичного API в разработке |

На сервере `COOKIE_SECURE=1`, потому что сайт работает по HTTPS.
