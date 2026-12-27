// Приложение на Vue 3 без сборки. Маршрутизация через хэш (#/news, #/city/moscow),
// поэтому не нужна настройка веб-сервера.

const { createApp, ref, computed, onMounted, onBeforeUnmount } = Vue;

// Список новостей. Используется на главной, в общих новостях и на страницах городов.
const NewsList = {
  props: {
    items: { type: Array, default: () => [] },
    empty: { type: String, default: "Новостей пока нет." }
  },
  computed: {
    sorted() {
      return [...this.items].sort((a, b) => (a.date < b.date ? 1 : -1));
    }
  },
  template: `
    <div class="news-list">
      <p v-if="!sorted.length" class="muted">{{ empty }}</p>
      <article v-for="n in sorted" :key="n.id" class="news-item">
        <time>{{ formatDate(n.date) }}</time>
        <h3>{{ n.title }}</h3>
        <p>{{ n.text }}</p>
      </article>
    </div>`,
  methods: {
    formatDate(iso) {
      const d = new Date(iso);
      return isNaN(d) ? iso : d.toLocaleDateString("ru-RU", { day: "numeric", month: "long", year: "numeric" });
    }
  }
};

// Дата экспорта из локальной копии. Если её нет, возвращаем пустую строку.
function formatSnapshotDate(iso) {
  const d = new Date(iso);
  return iso && !isNaN(d) ? d.toLocaleString("ru-RU", { day: "numeric", month: "long", year: "numeric", hour: "2-digit", minute: "2-digit" }) : "";
}

createApp({
  components: { NewsList },
  setup() {
    // Пока данные не пришли, шаблон видит пустую структуру.
    const site = ref({ siteName: "", siteUrl: "", sections: [], news: [], cities: [] });
    // Сообщение над содержимым: о локальной копии или об ошибке загрузки.
    const notice = ref("");
    const hash = ref(window.location.hash);

    const onHashChange = () => {
      hash.value = window.location.hash;
      window.scrollTo(0, 0);
    };
    onMounted(async () => {
      window.addEventListener("hashchange", onHashChange);
      try {
        const { data, source } = await window.loadSiteData();
        site.value = data;
        if (source === "snapshot") {
          const when = formatSnapshotDate(data.exportedAt);
          notice.value = `Сайт работает по локальной копии${when ? " от " + when : ""}. Данные могут быть не актуальны.`;
        }
      } catch (err) {
        notice.value = "Не удалось загрузить данные сайта. Попробуйте обновить страницу позже.";
      }
    });
    onBeforeUnmount(() => window.removeEventListener("hashchange", onHashChange));

    // Разбор маршрута: "", "#/", "#/news", "#/cities", "#/city/<id>"
    const route = computed(() => {
      const path = hash.value.replace(/^#\/?/, "");
      const [first, second] = path.split("/");
      return { first: first || "home", second: second || null };
    });

    const page = computed(() => {
      const r = route.value;
      if (r.first === "news") return "news";
      if (r.first === "cities") return "cities";
      if (r.first === "city") return "city";
      return "home";
    });

    const city = computed(() => {
      if (page.value !== "city") return null;
      return site.value.cities.find(c => c.id === route.value.second) || null;
    });

    return { site, page, city, notice };
  }
}).mount("#app");
