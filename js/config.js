// Настройки фронтенда. Подключается раньше остальных скриптов.
//
// apiBase: адрес API без завершающего слэша.
//   При открытии index.html как файла или с localhost берётся локальный бэкенд.
//   На GitHub Pages берётся PRODUCTION_API_BASE. Пока VPS не настроен, он пустой:
//   API недоступен, и сайт показывает локальную копию snapshot/site.js.
//   Когда появится адрес VPS, впишите его сюда, например "https://api.example.org".

(function () {
  const LOCAL_API_BASE = "http://localhost:8000";
  const PRODUCTION_API_BASE = "";

  const isLocal =
    window.location.protocol === "file:" ||
    window.location.hostname === "localhost" ||
    window.location.hostname === "127.0.0.1";

  window.SITE_CONFIG = {
    apiBase: isLocal ? LOCAL_API_BASE : PRODUCTION_API_BASE,
  };
})();
