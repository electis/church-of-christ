// Админка сайта: Vue 3 без сборки. Работает с API /api/admin/*.
// Вход по логину и паролю, сессия хранится в cookie на стороне сервера.

const { createApp, reactive, ref, watch, onMounted } = Vue;

const state = reactive({
  auth: "loading", // loading | out | in
  tab: "settings", // settings | sections | news | cities
  error: "",
  notice: "",
});

let noticeTimer = null;
function flash(text, ms = 2500) {
  state.notice = text;
  clearTimeout(noticeTimer);
  noticeTimer = setTimeout(() => (state.notice = ""), ms);
}

// ---------- API ----------

class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

const FIELD_LABELS = {
  site_name: "Название сайта",
  site_url: "Адрес сайта",
  id: "Идентификатор",
  title: "Заголовок",
  subtitle: "Подзаголовок",
  text: "Текст",
  position: "Порядок",
  name: "Название",
  address: "Адрес",
  phone: "Телефон",
  email: "Email",
  pastor: "Пресвитер",
  services: "Богослужение",
  date: "Дата",
  city_id: "Город",
  username: "Логин",
  password: "Пароль",
};

// Перевод ошибок валидации FastAPI/Pydantic на русский.
function humanize(err) {
  const field = err.loc && err.loc.length ? err.loc[err.loc.length - 1] : "";
  const label = FIELD_LABELS[field] || field;
  const prefix = label ? `${label}: ` : "";
  switch (err.type) {
    case "missing":
      return `${prefix}обязательное поле`;
    case "string_too_short":
      return `${prefix}поле не может быть пустым`;
    case "string_too_long":
      return `${prefix}слишком длинное значение`;
    case "string_pattern_mismatch":
      return `${prefix}только латинские строчные буквы, цифры и дефис, начинается с буквы, длина 2–40`;
    case "greater_than_equal":
    case "less_than_equal":
      return `${prefix}число вне допустимого диапазона`;
    case "int_parsing":
      return `${prefix}нужно целое число`;
    case "date_parsing":
    case "date_from_datetime_parsing":
    case "date_type":
      return `${prefix}неверная дата`;
    default:
      return prefix + String(err.msg || "неверное значение").replace(/^Value error, /, "");
  }
}

function errorText(payload, status) {
  const detail = payload && payload.detail;
  if (Array.isArray(detail)) return detail.map(humanize).join("; ");
  if (typeof detail === "string") return detail;
  return `Ошибка ${status}`;
}

async function api(method, path, body) {
  const options = { method, credentials: "same-origin", headers: {} };
  if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  const response = await fetch("/api/admin" + path, options);
  let payload = null;
  try {
    payload = await response.json();
  } catch (_) {
    // Ответ без тела, например при удалении.
  }
  if (!response.ok) throw new ApiError(errorText(payload, response.status), response.status);
  return payload;
}

// Показывает ошибку. При 401 возвращает к форме входа.
function report(err) {
  if (err.status === 401) {
    state.auth = "out";
    state.error = "Сессия истекла. Войдите снова.";
    return;
  }
  state.error = err.message || "Неизвестная ошибка";
}

function todayIso() {
  const d = new Date();
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

// Из объекта формы убираем поля, которых нет в теле запроса (например, id при обновлении).
function without(obj, ...keys) {
  const copy = { ...obj };
  keys.forEach((k) => delete copy[k]);
  return copy;
}

// ---------- настройки сайта ----------

const SettingsPanel = {
  template: `
    <section class="panel">
      <h2>Настройки сайта</h2>
      <p class="muted">Название и адрес выводятся в шапке и подвале сайта.</p>
      <form class="form" @submit.prevent="save">
        <label>Название сайта
          <input v-model="form.site_name" required maxlength="200">
        </label>
        <label>Адрес сайта
          <input v-model="form.site_url" required maxlength="200" placeholder="https://example.ru">
        </label>
        <div class="actions"><button class="btn" type="submit">Сохранить</button></div>
      </form>
    </section>`,
  setup() {
    const form = reactive({ site_name: "", site_url: "" });

    async function load() {
      try {
        Object.assign(form, await api("GET", "/settings"));
      } catch (e) {
        report(e);
      }
    }

    async function save() {
      try {
        Object.assign(form, await api("PUT", "/settings", { ...form }));
        flash("Настройки сохранены");
      } catch (e) {
        report(e);
      }
    }

    onMounted(load);
    return { form, save };
  },
};

// ---------- разделы вероучения ----------

const SectionsPanel = {
  template: `
    <section>
      <div class="toolbar">
        <h2>Разделы вероучения</h2>
        <button v-if="!editor" class="btn" @click="startNew">Добавить раздел</button>
      </div>

      <form v-if="editor" class="panel form" @submit.prevent="save">
        <label>Идентификатор (латиница, для новых разделов)
          <input v-model="form.id" :disabled="!isNew" required
                 pattern="[a-z][a-z0-9-]{1,39}" maxlength="40">
          <span class="hint">Нельзя менять после создания.</span>
        </label>
        <label>Заголовок
          <input v-model="form.title" required maxlength="200">
        </label>
        <label>Подзаголовок
          <input v-model="form.subtitle" maxlength="300">
        </label>
        <label>Текст
          <textarea v-model="form.text" maxlength="5000"></textarea>
        </label>
        <label>Порядок (меньше — выше)
          <input v-model.number="form.position" type="number" min="0" max="10000" required>
        </label>
        <div class="actions">
          <button class="btn" type="submit">Сохранить</button>
          <button class="btn secondary" type="button" @click="cancel">Отмена</button>
        </div>
      </form>

      <div class="list">
        <div v-for="s in items" :key="s.id" class="item" :class="{ active: editor && form.id === s.id }">
          <div class="main">
            <strong>{{ s.title }}</strong>
            <span>{{ s.id }} · порядок {{ s.position }}</span>
          </div>
          <div class="actions">
            <button class="small secondary" @click="startEdit(s)">Изменить</button>
            <button class="small danger" @click="remove(s)">Удалить</button>
          </div>
        </div>
      </div>
    </section>`,
  setup() {
    const items = ref([]);
    const editor = ref(false);
    const isNew = ref(false);
    const form = reactive({ id: "", title: "", subtitle: "", text: "", position: 0 });

    async function load() {
      try {
        items.value = await api("GET", "/sections");
      } catch (e) {
        report(e);
      }
    }

    function startNew() {
      Object.assign(form, { id: "", title: "", subtitle: "", text: "", position: items.value.length * 10 });
      isNew.value = true;
      editor.value = true;
    }

    function startEdit(s) {
      Object.assign(form, { id: s.id, title: s.title, subtitle: s.subtitle, text: s.text, position: s.position });
      isNew.value = false;
      editor.value = true;
    }

    function cancel() {
      editor.value = false;
    }

    async function save() {
      try {
        if (isNew.value) {
          await api("POST", "/sections", { ...form });
        } else {
          await api("PUT", `/sections/${encodeURIComponent(form.id)}`, without(form, "id"));
        }
        editor.value = false;
        flash("Раздел сохранён");
        await load();
      } catch (e) {
        report(e);
      }
    }

    async function remove(s) {
      if (!confirm(`Удалить раздел «${s.title}»?`)) return;
      try {
        await api("DELETE", `/sections/${encodeURIComponent(s.id)}`);
        if (editor.value && form.id === s.id) editor.value = false;
        flash("Раздел удалён");
        await load();
      } catch (e) {
        report(e);
      }
    }

    onMounted(load);
    return { items, editor, isNew, form, startNew, startEdit, cancel, save, remove };
  },
};

// ---------- новости: общие (cityId = null) и городские ----------

const NewsPanel = {
  props: {
    title: { type: String, default: "Новости" },
    cityId: { type: String, default: null },
  },
  template: `
    <section>
      <div class="toolbar">
        <h2>{{ title }}</h2>
        <button v-if="!editor" class="btn" @click="startNew">Добавить новость</button>
      </div>

      <form v-if="editor" class="panel form" @submit.prevent="save">
        <label>Дата
          <input v-model="form.date" type="date" required>
        </label>
        <label>Заголовок
          <input v-model="form.title" required maxlength="300">
        </label>
        <label>Текст
          <textarea v-model="form.text" maxlength="10000"></textarea>
        </label>
        <div class="actions">
          <button class="btn" type="submit">Сохранить</button>
          <button class="btn secondary" type="button" @click="cancel">Отмена</button>
        </div>
      </form>

      <p v-if="!items.length" class="muted">Новостей пока нет.</p>
      <div class="list">
        <div v-for="n in items" :key="n.id" class="item">
          <div class="main">
            <strong>{{ n.title }}</strong>
            <span>{{ n.date }}</span>
            <div class="text">{{ n.text }}</div>
          </div>
          <div class="actions">
            <button class="small secondary" @click="startEdit(n)">Изменить</button>
            <button class="small danger" @click="remove(n)">Удалить</button>
          </div>
        </div>
      </div>
    </section>`,
  setup(props) {
    const items = ref([]);
    const editor = ref(false);
    const currentId = ref(null);
    const form = reactive({ date: "", title: "", text: "" });

    async function load() {
      try {
        const all = await api("GET", "/news");
        const wanted = props.cityId || null;
        items.value = all.filter((n) => (n.city_id || null) === wanted);
      } catch (e) {
        report(e);
      }
    }

    function startNew() {
      Object.assign(form, { date: todayIso(), title: "", text: "" });
      currentId.value = null;
      editor.value = true;
    }

    function startEdit(n) {
      Object.assign(form, { date: n.date, title: n.title, text: n.text });
      currentId.value = n.id;
      editor.value = true;
    }

    function cancel() {
      editor.value = false;
    }

    async function save() {
      const body = { date: form.date, title: form.title, text: form.text, city_id: props.cityId || null };
      try {
        if (currentId.value) {
          await api("PUT", `/news/${encodeURIComponent(currentId.value)}`, body);
        } else {
          await api("POST", "/news", body);
        }
        editor.value = false;
        flash("Новость сохранена");
        await load();
      } catch (e) {
        report(e);
      }
    }

    async function remove(n) {
      if (!confirm(`Удалить новость «${n.title}»?`)) return;
      try {
        await api("DELETE", `/news/${encodeURIComponent(n.id)}`);
        flash("Новость удалена");
        await load();
      } catch (e) {
        report(e);
      }
    }

    // При смене города закрываем редактор и грузим новости другого города.
    watch(() => props.cityId, () => {
      editor.value = false;
      load();
    });

    onMounted(load);
    return { items, editor, form, startNew, startEdit, cancel, save, remove };
  },
};

// ---------- города ----------

const CitiesPanel = {
  components: { NewsPanel },
  template: `
    <section>
      <div class="toolbar">
        <h2>Города</h2>
        <button v-if="!editor" class="btn" @click="startNew">Добавить город</button>
      </div>

      <form v-if="editor" class="panel form" @submit.prevent="save">
        <label>Идентификатор (латиница, попадает в адрес страницы)
          <input v-model="form.id" :disabled="!isNew" required
                 pattern="[a-z][a-z0-9-]{1,39}" maxlength="40">
          <span class="hint">Нельзя менять после создания.</span>
        </label>
        <label>Название города
          <input v-model="form.name" required maxlength="200">
        </label>
        <div class="row2">
          <label>Адрес
            <input v-model="form.address" maxlength="300">
          </label>
          <label>Телефон
            <input v-model="form.phone" maxlength="100">
          </label>
          <label>Email
            <input v-model="form.email" type="email" maxlength="200">
          </label>
          <label>Пресвитер
            <input v-model="form.pastor" maxlength="200">
          </label>
        </div>
        <label>Богослужение
          <input v-model="form.services" maxlength="300">
        </label>
        <label>Порядок (меньше — выше)
          <input v-model.number="form.position" type="number" min="0" max="10000" required>
        </label>
        <div class="actions">
          <button class="btn" type="submit">Сохранить</button>
          <button class="btn secondary" type="button" @click="cancel">Отмена</button>
        </div>
      </form>

      <div class="list">
        <div v-for="c in items" :key="c.id" class="item" :class="{ active: selected && selected.id === c.id }">
          <div class="main">
            <strong>{{ c.name }}</strong>
            <span>/city/{{ c.id }}</span>
          </div>
          <div class="actions">
            <button class="small secondary" @click="select(c)">Новости</button>
            <button class="small secondary" @click="startEdit(c)">Изменить</button>
            <button class="small danger" @click="remove(c)">Удалить</button>
          </div>
        </div>
      </div>

      <div v-if="selected">
        <NewsPanel :key="selected.id" :city-id="selected.id" :title="'Новости: ' + selected.name" />
      </div>
    </section>`,
  setup() {
    const items = ref([]);
    const editor = ref(false);
    const isNew = ref(false);
    const selected = ref(null);
    const form = reactive({
      id: "", name: "", address: "", phone: "", email: "", pastor: "", services: "", position: 0,
    });

    async function load() {
      try {
        items.value = await api("GET", "/cities");
        if (selected.value) {
          selected.value = items.value.find((c) => c.id === selected.value.id) || null;
        }
      } catch (e) {
        report(e);
      }
    }

    function resetForm(values) {
      Object.assign(form, { id: "", name: "", address: "", phone: "", email: "", pastor: "", services: "", position: 0 }, values);
    }

    function startNew() {
      resetForm({ position: items.value.length * 10 });
      isNew.value = true;
      editor.value = true;
    }

    function startEdit(c) {
      resetForm({ ...c });
      isNew.value = false;
      editor.value = true;
    }

    function cancel() {
      editor.value = false;
    }

    function select(c) {
      selected.value = c;
    }

    async function save() {
      try {
        if (isNew.value) {
          await api("POST", "/cities", { ...form });
        } else {
          await api("PUT", `/cities/${encodeURIComponent(form.id)}`, without(form, "id"));
        }
        editor.value = false;
        flash("Город сохранён");
        await load();
      } catch (e) {
        report(e);
      }
    }

    async function remove(c) {
      if (!confirm(`Удалить город «${c.name}» вместе с его новостями?`)) return;
      try {
        await api("DELETE", `/cities/${encodeURIComponent(c.id)}`);
        if (selected.value && selected.value.id === c.id) selected.value = null;
        flash("Город удалён");
        await load();
      } catch (e) {
        report(e);
      }
    }

    onMounted(load);
    return { items, editor, isNew, selected, form, startNew, startEdit, cancel, select, save, remove };
  },
};

// ---------- корневой компонент: вход и вкладки ----------

createApp({
  components: { SettingsPanel, SectionsPanel, NewsPanel, CitiesPanel },
  template: `
    <div>
      <header class="top">
        <div class="top-inner">
          <strong>Админка</strong>
          <a href="/" target="_blank" rel="noopener">Открыть сайт</a>
          <button v-if="state.auth === 'in'" class="small secondary" @click="exportData"
                  title="Обновить локальную копию и опубликовать данные на GitHub">Экспорт</button>
          <button v-if="state.auth === 'in'" class="link" @click="doLogout">Выйти</button>
        </div>
      </header>

      <main class="wrap">
        <p v-if="state.error" class="alert">
          <span>{{ state.error }}</span>
          <button class="link" @click="state.error = ''">Скрыть</button>
        </p>
        <p v-if="state.notice" class="notice">{{ state.notice }}</p>

        <p v-if="state.auth === 'loading'" class="muted">Загрузка…</p>

        <div v-if="state.auth === 'out'" class="login">
          <h2>Вход в админку</h2>
          <form class="form" @submit.prevent="doLogin">
            <label>Логин
              <input v-model="username" autocomplete="username" required>
            </label>
            <label>Пароль
              <input v-model="password" type="password" autocomplete="current-password" required>
            </label>
            <p v-if="loginError" class="alert">{{ loginError }}</p>
            <div class="actions"><button class="btn" type="submit">Войти</button></div>
          </form>
        </div>

        <template v-if="state.auth === 'in'">
          <nav class="tabs">
            <button v-for="t in tabs" :key="t.id" :class="{ active: state.tab === t.id }" @click="state.tab = t.id">
              {{ t.label }}
            </button>
          </nav>
          <SettingsPanel v-if="state.tab === 'settings'" />
          <SectionsPanel v-if="state.tab === 'sections'" />
          <NewsPanel v-if="state.tab === 'news'" title="Общие новости" />
          <CitiesPanel v-if="state.tab === 'cities'" />
        </template>
      </main>
    </div>`,
  setup() {
    const tabs = [
      { id: "settings", label: "Настройки" },
      { id: "sections", label: "Разделы" },
      { id: "news", label: "Общие новости" },
      { id: "cities", label: "Города" },
    ];
    const username = ref("");
    const password = ref("");
    const loginError = ref("");

    async function checkSession() {
      try {
        const result = await api("GET", "/session");
        state.auth = result.authenticated ? "in" : "out";
      } catch (e) {
        state.auth = "out";
      }
    }

    async function doLogin() {
      loginError.value = "";
      try {
        await api("POST", "/login", { username: username.value, password: password.value });
        password.value = "";
        state.auth = "in";
        state.error = "";
      } catch (e) {
        loginError.value = e.message;
      }
    }

    // Экспорт: локальная копия snapshot/site.js и публикация на GitHub (если настроено на сервере).
    async function exportData() {
      if (!confirm("Опубликовать текущие данные на сайте? Они попадут в GitHub и обновят локальную копию.")) return;
      try {
        const result = await api("POST", "/export");
        const gh = result.github || {};
        let message = `Локальная копия обновлена (${result.exportedAt}).`;
        if (gh.ok) {
          message += ` Опубликовано на GitHub, коммит ${String(gh.commit).slice(0, 7)}.`;
          flash(message, 10000);
        } else if (gh.skipped) {
          flash(message + " GitHub не настроен на сервере: " + gh.error + ".", 10000);
        } else {
          state.error = `Локальная копия обновлена, но публикация на GitHub не удалась: ${gh.error}`;
        }
      } catch (e) {
        report(e);
      }
    }

    async function doLogout() {
      try {
        await api("POST", "/logout");
      } catch (_) {
        // Даже при ошибке сети возвращаем форму входа.
      }
      state.auth = "out";
      state.error = "";
    }

    onMounted(checkSession);
    return { state, tabs, username, password, loginError, doLogin, doLogout, exportData };
  },
}).mount("#app");
