// Настройки фронтенда. Подключается раньше остальных скриптов.
//
// apiBase: адрес API без завершающего слэша.
//   При открытии index.html как файла или с localhost берётся локальный бэкенд.
//   На сервере (church.electis.ru) PRODUCTION_API_BASE пустой: API на том же домене.
//   Если фронт когда-нибудь будет на другом домене, укажите здесь адрес API с https.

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
