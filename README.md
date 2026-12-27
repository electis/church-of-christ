# Церковь Христа — сайт

Сайт на Vue 3 без сборки. Данные хранятся в SQLite и отдаются через API на FastAPI. Редактирование идёт в админке по адресу `/admin/`.

- Фронтенд: GitHub Pages — https://electis.github.io/church-of-christ/
- Бэкенд: сейчас локально, позже будет на VPS.

## Запуск локально

Нужен Python 3.9 или новее.

1. Установите зависимости бэкенда:
   ```
   cd backend
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```
2. Откройте `backend/.env` и заполните:
   - `ADMIN_PASSWORD` — пароль администратора;
   - `GITHUB_TOKEN` — токен для публикации (см. ниже). Можно оставить пустым, тогда публикация отключена.
   `SECRET_KEY` и `GITHUB_REPO` уже заполнены.
3. Запустите сервер:
   ```
   .venv/bin/uvicorn app.main:app --reload --port 8000
   ```

Затем откройте:
- сайт: http://localhost:8000, или просто `index.html` двойным кликом (тогда данные берутся с `localhost:8000`);
- админка: http://localhost:8000/admin/ (логин по умолчанию `admin`).

Файл `backend/.env` не попадает в git. Шаблон со всеми ключами лежит в `backend/.env.example`. Если переменная задана в среде запуска, она важнее значения из `.env`.

## Тесты

Тесты написаны на `unittest` из стандартной библиотеки, без pytest. Нужны зависимости из `requirements-dev.txt`: `httpx` для тестового клиента и `mini-racer` для проверки JS без браузера.

```
cd backend
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m unittest discover -s tests -t . -v
```

Что покрыто:
- `test_config.py`: разбор `backend/.env`, приоритет среды, ошибки запуска, отключение GitHub без токена или репозитория.
- `test_public_api.py`: начальное наполнение базы, форма данных `/api/site`, порядок выдачи.
- `test_admin_api.py`: вход и выход, доступ только с сессией, валидация, CRUD, каскадное удаление новостей города.
- `test_export.py`: локальная копия, публикация на GitHub (создание, обновление с `sha`, ошибки токена и сети), отсутствие токена в ответах и файлах. GitHub подменяется фейковым сервером из `tests/fake_github.py`, настоящий GitHub не вызывается.
- `test_static_and_cors.py`: что раздаётся, что закрыто (`backend/`, `.env`), CORS только для GET.
- `test_frontend.py`: выбор адреса API, загрузка с запасным вариантом, компиляция Vue-шаблонов и синтаксис скриптов. Поведение в браузере (клики, вёрстка) этими тестами не проверяется.

Тесты работают во временной папке: настоящая база, `snapshot/` и `.env` не меняются.

## Переменные окружения

| Переменная | Обязательна | По умолчанию | Назначение |
|---|---|---|---|
| `ADMIN_PASSWORD` | да | — | пароль администратора |
| `SECRET_KEY` | да | — | подпись сессий, не короче 16 символов |
| `ADMIN_USERNAME` | нет | `admin` | логин администратора |
| `DATABASE_URL` | нет | `sqlite:///backend/data/site.db` | база SQLite |
| `COOKIE_SECURE` | нет | `0` | `1`: cookie только по HTTPS (ставить на VPS) |
| `CORS_ORIGINS` | нет | GitHub Pages, localhost, `null` | откуда разрешено читать публичный API |
| `GITHUB_TOKEN` | для публикации | — | токен с правом Contents: Read and write на репозиторий |
| `GITHUB_REPO` | для публикации | `electis/church-of-christ` в `.env` | репозиторий `owner/name` |
| `GITHUB_BRANCH` | нет | `main` | ветка для коммита |
| `GITHUB_SNAPSHOT_PATH` | нет | `snapshot/site.js` | файл в репозитории |

Токен: создайте fine-grained personal access token только на репозиторий `electis/church-of-christ` с правом **Contents: Read and write**. Вставьте его в `backend/.env`. Не отправляйте токен в чат и не коммитьте.

## Структура

```
index.html          публичный сайт (разметка, подключает скрипты ниже)
css/style.css       оформление сайта
js/config.js        адрес API: локальный бэкенд или VPS (PRODUCTION_API_BASE)
js/site-loader.js   загрузка данных: API, при сбое — локальная копия
js/app.js           приложение сайта на Vue 3, маршруты по хэшу (#/news, #/city/<id>)
js/vendor/          Vue 3 (локальная копия)
snapshot/site.js    локальная копия данных, которую сайт показывает без API
admin/              админка: index.html, admin.js, admin.css
backend/
  app/              FastAPI: API, вход, экспорт, работа с базой
  seed/site.json    начальные данные для первой загрузки базы
  data/site.db      база SQLite, создаётся сама (не в git)
  .env              ваши секреты (не в git)
```

Публичные маршруты сайта строятся по хэшу, поэтому настройка веб-сервера для них не нужна. Бэкенд раздаёт `index.html`, `css/`, `js/`, `snapshot/` и `admin/`. Папка `backend/` через веб недоступна.

## Экспорт и локальная копия

Кнопка «Экспорт» в админке делает две вещи:
1. Пишет локальную копию `snapshot/site.js`. Файл подключается тегом `<script>`, поэтому сайт работает и при открытии `index.html` как файла.
2. Коммитит тот же файл в `GITHUB_REPO` через GitHub API, в ветку `GITHUB_BRANCH`. После коммита GitHub Pages пересобирает сайт за одну-две минуты.

Перед экспортом админка спрашивает подтверждение, потому что публикация сразу попадает на живой сайт. Если токен не задан или GitHub недоступен, локальная копия всё равно обновляется, а админка показывает причину.

Сайт сначала запрашивает API (адрес из `js/config.js`). Если API недоступен, он показывает `snapshot/site.js` и сообщение с датой копии.

Экспорт работает только при запущенном бэкенде, потому что он берёт данные из API и пишет на сервер.

## Публикация

Сейчас фронтенд на GitHub Pages, бэкенд локально. Чтобы сайт на GitHub видел API на VPS:
1. Поднимите бэкенд на VPS с HTTPS, задайте `COOKIE_SECURE=1` и длинные случайные `ADMIN_PASSWORD` и `SECRET_KEY`.
2. Впишите адрес API в `PRODUCTION_API_BASE` в `js/config.js`.

Пока `PRODUCTION_API_BASE` пустой, сайт на GitHub Pages показывает локальную копию.

Данные из `backend/seed/site.json` загружаются один раз, когда база пуста. Чтобы начать заново, остановите сервер и удалите `backend/data/site.db`. Файл `js/data.js` сайт больше не читает.
