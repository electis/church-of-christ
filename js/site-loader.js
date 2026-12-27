// Загрузка данных сайта: сначала API, при недоступности — локальная копия.
// Локальная копия лежит в snapshot/site.js и подключается тегом <script>,
// поэтому работает и при открытии index.html как файла (fetch для file:// не работает).
// Требует window.SITE_CONFIG (js/config.js) и, по желанию, window.SITE_SNAPSHOT.
// window.loadSiteData() возвращает { data, source }, где source = "api" или "snapshot".

(function () {
  function isSiteData(value) {
    return Boolean(value) &&
      typeof value.siteName === "string" &&
      Array.isArray(value.sections) &&
      Array.isArray(value.news) &&
      Array.isArray(value.cities);
  }

  async function fetchApiSite(apiBase) {
    const url = `${apiBase}/api/site`;
    const response = await fetch(url);
    if (!response.ok) throw new Error(`${url}: HTTP ${response.status}`);
    const data = await response.json();
    if (!isSiteData(data)) throw new Error(`${url}: неверный формат данных`);
    return data;
  }

  window.loadSiteData = async function loadSiteData() {
    const apiBase = (window.SITE_CONFIG && window.SITE_CONFIG.apiBase) || "";
    try {
      return { data: await fetchApiSite(apiBase), source: "api" };
    } catch (apiError) {
      if (isSiteData(window.SITE_SNAPSHOT)) {
        return { data: window.SITE_SNAPSHOT, source: "snapshot" };
      }
      throw apiError;
    }
  };
})();
