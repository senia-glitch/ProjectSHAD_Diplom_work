/* Клиент совместной доски: перенесён из ProjectSHAD_Diplom_work_doska (common.js + board.js).
   Разметку даёт Vue-страница ui/pages/board; startBoard(opts) подключает холст, чат и WebSocket
   и возвращает destroy() для ухода со страницы. Вход — по токену платформы и коду доски. */

const host = { token: async () => "", importBoard: null, uploadImage: null, loadImage: null, navigate: () => {} };
let portalNode = null;
function portal() {
  if (!portalNode || !portalNode.isConnected) {
    portalNode = document.createElement("div");
    portalNode.className = "pp pp-portal board-portal";
    document.body.append(portalNode);
  }
  return portalNode;
}

/* Общие помощники интерфейса (паттерны my-design-system): el, icon, ibtn, toast, тема, хранилище. */

function el(tag, props, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith("aria-")) node.setAttribute(k, String(v));
    else if (k === "class") node.className = v;
    else if (k === "text") node.textContent = v;
    else if (k === "html") node.innerHTML = v; // только константы-значки
    else if (k === "value") node.value = v;
    else if (k.startsWith("on") && typeof v === "function") node.addEventListener(k.slice(2), v);
    else if (v === true) node.setAttribute(k, "");
    else node.setAttribute(k, v);
  }
  for (const c of children.flat()) {
    if (c === null || c === undefined || c === false) continue;
    node.append(c.nodeType ? c : document.createTextNode(String(c)));
  }
  return node;
}

const _svg = (inner) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${inner}</svg>`;
const ICONS = {
  pen: _svg('<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>'),
  eraser: _svg('<path d="M7 21h13"/><path d="M5.6 15.6 14.8 6.4a2 2 0 0 1 2.8 0l2.4 2.4a2 2 0 0 1 0 2.8L11 20.6H7.4L4.2 17.4a1.3 1.3 0 0 1 0-1.8z"/><path d="M9 12.2l5.2 5.2"/>'),
  line: _svg('<path d="M5 19L19 5"/>'),
  rect: _svg('<rect x="4" y="6" width="16" height="12" rx="1.5"/>'),
  ellipse: _svg('<ellipse cx="12" cy="12" rx="9" ry="6.5"/>'),
  hand: _svg('<path d="M18 11V6a2 2 0 0 0-4 0v5"/><path d="M14 10V4a2 2 0 0 0-4 0v6"/><path d="M10 10.5V6a2 2 0 0 0-4 0v8"/><path d="M18 8a2 2 0 1 1 4 0v6a8 8 0 0 1-8 8h-2c-2.8 0-4.5-.9-6-2.4l-3.6-3.6a2 2 0 0 1 2.8-2.8L7 15"/>'),
  undo: _svg('<path d="M9 14L4 9l5-5"/><path d="M4 9h11a5 5 0 0 1 0 10h-3"/>'),
  redo: _svg('<path d="M15 14l5-5-5-5"/><path d="M20 9H9a5 5 0 0 0 0 10h3"/>'),
  trash: _svg('<path d="M3 6h18"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>'),
  download: _svg('<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="M7 10l5 5 5-5M12 15V3"/>'),
  fit: _svg('<path d="M3 8V5a2 2 0 0 1 2-2h3M16 3h3a2 2 0 0 1 2 2v3M21 16v3a2 2 0 0 1-2 2h-3M8 21H5a2 2 0 0 1-2-2v-3"/>'),
  zoomin: _svg('<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3M11 8v6M8 11h6"/>'),
  zoomout: _svg('<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3M8 11h6"/>'),
  link: _svg('<path d="M10 13a5 5 0 0 0 7.07 0l3-3a5 5 0 0 0-7.07-7.07l-1.5 1.5"/><path d="M14 11a5 5 0 0 0-7.07 0l-3 3a5 5 0 0 0 7.07 7.07l1.5-1.5"/>'),
  user: _svg('<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>'),
  users: _svg('<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>'),
  open: _svg('<path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><path d="M15 3h6v6M10 14L21 3"/>'),
  x: _svg('<path d="M18 6L6 18M6 6l12 12"/>'),
  add: _svg('<path d="M12 5v14M5 12h14"/>'),
  home: _svg('<path d="M3 10.5L12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>'),
  sun: _svg('<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>'),
  moon: _svg('<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>'),
  chat: _svg('<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20.5l1.4-4.9A8 8 0 1 1 21 12z"/>'),
  send: _svg('<path d="M22 2L11 13"/><path d="M22 2l-7 20-4-9-9-4z"/>'),
  upload: _svg('<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="M17 8l-5-5-5 5M12 3v12"/>'),
  file: _svg('<path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"/><path d="M14 3v6h6"/>'),
  image: _svg('<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="M21 15l-5-5L5 21"/>'),
  select: _svg('<path d="M5 3l14 7.5-6.2 1.7L10 18.5z"/><path d="M3 21h4M10 21h4M17 21h4" stroke-dasharray="0"/>'),
  text: _svg('<path d="M5 7V5h14v2"/><path d="M12 5v14"/><path d="M9 19h6"/>'),
  opacity: _svg('<circle cx="12" cy="12" r="8.5"/><path d="M12 3.5a8.5 8.5 0 0 1 0 17z" fill="currentColor" stroke="none" opacity=".45"/>'),
  front: _svg('<rect x="9" y="9" width="11" height="11" rx="2" fill="currentColor" fill-opacity=".3"/><path d="M15 5V4.5A1.5 1.5 0 0 0 13.5 3h-9A1.5 1.5 0 0 0 3 4.5v9A1.5 1.5 0 0 0 4.5 15H5"/>'),
  back: _svg('<rect x="3" y="3" width="11" height="11" rx="2" fill="currentColor" fill-opacity=".3"/><path d="M18 9h1.5a1.5 1.5 0 0 1 1.5 1.5v9a1.5 1.5 0 0 1-1.5 1.5h-9A1.5 1.5 0 0 1 9 19.5V18"/>'),
  widths: _svg('<path d="M4 6h16" stroke-width="1.5"/><path d="M4 12h16" stroke-width="3"/><path d="M4 18.5h16" stroke-width="4.5"/>'),
  shield: _svg('<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="M9 12l2 2 4-4"/>'),
  copy: _svg('<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4.5A1.5 1.5 0 0 1 3 13.5v-9A1.5 1.5 0 0 1 4.5 3h9A1.5 1.5 0 0 1 15 4.5V5"/>'),
};

const icon = (name) => el("span", { class: "icon", "data-icon": name, html: ICONS[name] });

function ibtn({ icon: name, tip, onclick, danger = false, on = false, bordered = false, id, tipPos }) {
  return el("button", {
    type: "button", id, class: `ibtn${danger ? " danger" : ""}${on ? " on" : ""}${bordered ? " bordered" : ""}`,
    "data-tip": tip, "data-tip-pos": tipPos, "aria-label": tip, onclick,
  }, icon(name));
}

function toast(message, kind = "") {
  let box = document.getElementById("toasts");
  if (!box) {
    box = el("div", { id: "toasts", class: "toasts", role: "status", "aria-live": "polite" });
    portal().append(box);
  }
  const t = el("div", { class: `toast ${kind}`, text: message });
  box.append(t);
  setTimeout(() => t.remove(), kind === "error" ? 6000 : 3500);
}

const store = {
  get(key, fallback = null) {
    try { const v = localStorage.getItem("doska." + key); return v === null ? fallback : JSON.parse(v); }
    catch { return fallback; }
  },
  set(key, value) { try { localStorage.setItem("doska." + key, JSON.stringify(value)); } catch { /* квота */ } },
};

/* crypto.randomUUID есть только в защищённом контексте (https/localhost); в LAN по http его нет. */
function randomKey(len = 20) {
  const abc = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-";
  const bytes = crypto.getRandomValues(new Uint8Array(len));
  return Array.from(bytes, (b) => abc[b & 63]).join("");
}


/* Коды досок хранятся только в этом браузере: повторный вход без ввода кода. */
function knownCode(boardId) { return (store.get("codes", {}) || {})[boardId] || ""; }
function rememberCode(boardId, code) {
  if (!code) return;
  const codes = store.get("codes", {}) || {};
  codes[boardId] = code;
  store.set("codes", codes);
}
function forgetCode(boardId) {
  const codes = store.get("codes", {}) || {};
  delete codes[boardId];
  store.set("codes", codes);
}

function rememberBoard(board) {
  const list = (store.get("recent", []) || []).filter((b) => b && b.id !== board.id);
  list.unshift({ id: board.id, title: board.title || "", ts: Date.now() });
  store.set("recent", list.slice(0, 20));
}

function themeButton() {
  const btn = ibtn({ icon: "sun", tip: "Тема", tipPos: "left" });
  btn.classList.add("theme-btn");
  const sync = () => {
    const light = document.documentElement.dataset.theme === "light";
    btn.replaceChildren(icon(light ? "moon" : "sun"));
    const label = light ? "Тёмная тема" : "Светлая тема";
    btn.setAttribute("aria-label", label); btn.dataset.tip = label;
  };
  btn.addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "light" ? "dark" : "light";
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem("shad-theme", next); } catch { /* ignore */ }
    sync();
  });
  sync();
  return btn;
}

/* Копирование ссылки: Clipboard API работает только в защищённом контексте, иначе — execCommand. */
async function copyText(text) {
  if (navigator.clipboard && window.isSecureContext) {
    try { await navigator.clipboard.writeText(text); return true; } catch { /* ниже запасной путь */ }
  }
  const area = el("textarea", { class: "offscreen", readonly: true, "aria-hidden": "true" });
  area.value = text;
  portal().append(area);
  area.select();
  let ok = false;
  try { ok = document.execCommand("copy"); } catch { ok = false; }
  area.remove();
  return ok;
}

/* ---------- Файл доски (.doska.json): выгрузка и загрузка ---------- */

const BOARD_FILE_MAX_BYTES = 16 * 1024 * 1024;

/* Ошибки fastbase: {success: false, error: {message, details}}; для 422 — первая ошибка поля. */
async function apiError(response, fallback) {
  const data = await response.json().catch(() => ({}));
  const error = data.error || {};
  if (response.status === 413) return "Файл слишком большой";
  if (response.status === 422 && Array.isArray(error.details) && error.details[0] && error.details[0].msg) {
    return String(error.details[0].msg).replace(/^Value error, /, "");
  }
  if (response.status === 429) return error.message || "Слишком много запросов, попробуйте через минуту";
  return error.message || data.message || fallback;
}

/* Читает и проверяет файл доски; бросает Error с понятным сообщением. */
async function readBoardFile(file) {
  if (!file) throw new Error("Файл не выбран");
  if (file.size > BOARD_FILE_MAX_BYTES) throw new Error("Файл больше 16 МБ");
  let data;
  try { data = JSON.parse(await file.text()); } catch { throw new Error("Это не файл доски: ожидается .json"); }
  if (!data || data.format !== "doska" || !Array.isArray(data.strokes)) throw new Error("Это не файл доски");
  if (data.version !== 1) throw new Error("Файл сохранён в неподдерживаемой версии");
  return data;
}

async function importBoard(boardId, data, mode, code) {
  try {
    return await host.importBoard(boardId, { mode, code, name: "", board: data });
  } catch (error) {
    if (error.status === 413) throw new Error("Файл слишком большой");
    const details = error.payload?.error?.details;
    if (error.status === 422 && Array.isArray(details) && details[0]?.msg) {
      throw new Error(String(details[0].msg).replace(/^Value error, /, ""));
    }
    throw new Error(error.message || "Не удалось загрузить файл");
  }
}

/* Читаемый файл: поля с отступами, каждый штрих — одной строкой. */
function boardFileText(data) {
  const strokes = data.strokes.map((s) => "    " + JSON.stringify(s)).join(",\n");
  const head = JSON.stringify({ ...data, strokes: undefined }, null, 2).replace(/\n}$/, "");
  return `${head},\n  "strokes": [${strokes ? "\n" + strokes + "\n  " : ""}]\n}\n`;
}

function strokesWord(n) {
  const m10 = n % 10, m100 = n % 100;
  if (m10 === 1 && m100 !== 11) return "штрих";
  if (m10 >= 2 && m10 <= 4 && (m100 < 12 || m100 > 14)) return "штриха";
  return "штрихов";
}

function saveBlob(blob, name) {
  const url = URL.createObjectURL(blob);
  const a = el("a", { href: url, download: name });
  portal().append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

function blobDataUrl(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(new Error("Не удалось прочитать картинку доски"));
    reader.readAsDataURL(blob);
  });
}

function safeFileName(title) {
  return (title || "").replace(/[\\/:*?"<>|\u0000-\u001f]+/g, " ").trim() || "doska";
}

function formatDate(ts) {
  try { return new Date(ts).toLocaleString("ru-RU", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }); }
  catch { return ""; }
}

ICONS.back = _svg('<path d="M15 18l-6-6 6-6"/>');

/* Код доски, полученный при создании, запоминается на устройстве: создатель сразу видит приглашение. */
export function rememberCreatedBoard(boardId, code) {
  rememberCode(boardId, code);
  try { sessionStorage.setItem("doska.created", boardId); } catch { /* приватный режим */ }
}

export { readBoardFile, strokesWord };

export function startBoard(opts) {
  Object.assign(host, opts.host || {});
  const cleanups = [];
  const listen = (target, ...args) => { target.addEventListener(...args); cleanups.push(() => target.removeEventListener(...args)); };
  const every = (...args) => { const id = setInterval(...args); cleanups.push(() => clearInterval(id)); return id; };
  let resizeObserver = null;
  const backLink = () => {
    const link = el("a", { class: "ibtn bordered", href: "/boards", "data-tip": "Все доски", "data-tip-pos": "left", "aria-label": "Все доски" }, icon("back"));
    link.addEventListener("click", (e) => { if (e.button === 0 && !e.ctrlKey && !e.metaKey) { e.preventDefault(); host.navigate("/boards"); } });
    return link;
  };

  /* Совместная доска: холст, инструменты, панорама/масштаб и синхронизация через WebSocket.
   Координаты штрихов — мировые; экран = мир * scale + offset. */

  const BOARD_ID = opts.boardId;
  const PAPER = "#fbfcfe";
  // 7 готовых цветов + свой цвет = 8 кружков.
  const COLORS = ["#1f2430", "#e5484d", "#f76b15", "#30a46c", "#0090ff", "#7177f8", "#d6409f"];
  // Единый размер для всех инструментов; ползунок логарифмический: точная подстройка тонких линий.
  const SIZE_MIN = 1, SIZE_MAX = 500, SLIDER_STEPS = 1000;
  const clampSize = (w) => Math.min(SIZE_MAX, Math.max(SIZE_MIN, Math.round(Number(w)) || SIZE_MIN));
  const sizeToSlider = (w) => Math.round(Math.log(w / SIZE_MIN) / Math.log(SIZE_MAX / SIZE_MIN) * SLIDER_STEPS);
  const sliderToSize = (v) => clampSize(SIZE_MIN * (SIZE_MAX / SIZE_MIN) ** (v / SLIDER_STEPS));
  const TOOLS = [
  { id: "select", icon: "select", tip: "Выделение (V): рамкой или щелчком; перемещение и размер", key: "v" },
  { id: "pen", icon: "pen", tip: "Карандаш (P)", key: "p" },
  { id: "line", icon: "line", tip: "Линия (L)", key: "l" },
  { id: "rect", icon: "rect", tip: "Прямоугольник (R)", key: "r" },
  { id: "ellipse", icon: "ellipse", tip: "Эллипс (O)", key: "o" },
  { id: "text", icon: "text", tip: "Текст (T): щелчок по доске; двойной щелчок — правка надписи", key: "t" },
  { id: "eraser", icon: "eraser", tip: "Ластик (E)", key: "e" },
  { id: "hand", icon: "hand", tip: "Перемещение (H, пробел)", key: "h" },
  ];
  const OPACITY_MIN = 10;             // ползунок «Непрозрачность», % (сервер допускает от 5)
  const clampOpacity = (v) => Math.min(100, Math.max(OPACITY_MIN, Math.round(Number(v) / 5) * 5 || 100));
  const TEXT_LINE = 1.25;            // межстрочный интервал надписи
  const TEXT_FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif';
  const textFont = (size) => `500 ${size}px ${TEXT_FONT}`;
  const textSize = () => Math.min(400, Math.max(10, state.width * 4));   // размер надписи от ползунка размера
  const OPS_CHUNK = 2000;            // объектов в одном сообщении правки (как OPS_MAX_IDS на сервере)
  const MAX_PEN_VALUES = 3998;       // сервер принимает до 8000 чисел; длинный штрих делится на части
  const CURSOR_MS = 100;             // курсор не чаще 10 раз в секунду; сервер рассылает пачками

  const $ = (id) => document.getElementById(id);
  const stage = $("stage");
  const canvas = $("canvas");
  const ctx = canvas.getContext("2d");
  const committed = document.createElement("canvas");
  const cctx = committed.getContext("2d");

  const state = {
  tool: store.get("tool", "pen"),
  color: store.get("color", COLORS[0]),
  width: clampSize(store.get("width", 4)),
  opacity: clampOpacity(store.get("opacity", 100)),
  scaleWidths: Boolean(store.get("scaleWidths", false)),   // толщина линий меняется вместе с размером выделения
  selection: new Set(),        // выделенные объекты (инструмент «Выделение»)
  preview: null,               // правка выделения до подтверждения сервера: {ids, sx, sy, tx, ty, waiting}
  band: null,                  // рамка выделения в мировых координатах
  editing: null,               // надпись, которая сейчас правится (на холсте не рисуется)
  view: { x: 0, y: 0, scale: 1 },
  dpr: 1,
  strokes: [],                 // подтверждённые и собственные отправленные, в порядке сервера
  index: new Map(),            // id -> штрих
  pending: new Map(),          // свои отправленные без подтверждения: id -> штрих
  mine: null,                  // свой текущий штрих
  history: [],                 // свои id для отмены
  redo: [],
  peers: new Map(),            // id -> {name, color, cursor, node}
  me: null,
  limits: {},
  savedAt: null,
  unsaved: false,
  code: "",
  chatIds: new Set(),
  unread: 0,
  importing: false,
  readonly: false,          // создатель доски оставил только просмотр (лично или режимом доски)
  lock: false,              // «Редактирую только я»: правит только создатель доски
  newReadonly: false,       // новые участники входят в режиме просмотра
  members: null,            // список участников у создателя (окно «Участники и права»)
  toolBeforeView: null,     // инструмент до режима просмотра: вернётся, когда запрет снимут
  ready: false,
  dirty: true,
  committedDirty: true,
  };
  if (!TOOLS.some((t) => t.id === state.tool)) state.tool = "pen";

  /* ------------------------------------------------------------ интерфейс */

  const toolbar = $("toolbar");
  const toolButtons = new Map();
  const colorButtons = new Map();
  let sizeRange, sizeInput, sizeDot, opacityRange, opacityValue, customColor;

  function buildToolbar() {
  const tools = el("div", { class: "tb-group" });
  for (const t of TOOLS) {
    const b = ibtn({ icon: t.icon, tip: t.tip, tipPos: "right", onclick: () => setTool(t.id) });
    b.setAttribute("aria-pressed", "false");
    toolButtons.set(t.id, b);
    tools.append(b);
  }
  const colors = el("div", { class: "tb-group tb-colors", role: "group", "aria-label": "Цвет" });
  for (const c of COLORS) {
    const b = el("button", { type: "button", class: "swatch", "aria-label": "Цвет " + c, "data-tip": c, "data-tip-pos": "right",
      onclick: () => setColor(c) });
    b.style.setProperty("--swatch", c);
    colorButtons.set(c, b);
    colors.append(b);
  }
  const custom = customColor = el("input", { type: "color", class: "swatch-custom", "aria-label": "Свой цвет", value: state.color });
  custom.addEventListener("input", () => setColor(custom.value));
  colors.append(el("label", { class: "swatch swatch-picker", "data-tip": "Свой цвет", "data-tip-pos": "right" }, custom));

  sizeDot = el("span", { class: "size-dot" });
  sizeRange = el("input", { type: "range", class: "size-range", min: 0, max: SLIDER_STEPS, step: 1,
    "aria-label": "Размер инструмента" });
  sizeRange.addEventListener("input", () => setWidth(sliderToSize(sizeRange.value)));
  sizeRange.addEventListener("change", () => styleSelection({ width: state.width }));
  sizeInput = el("input", { type: "number", class: "size-input", min: SIZE_MIN, max: SIZE_MAX, step: 1,
    inputmode: "numeric", "aria-label": `Размер инструмента, от ${SIZE_MIN} до ${SIZE_MAX}` });
  const applyInput = () => {
    if (sizeInput.value.trim() === "") { syncToolbar(); return; }
    setWidth(clampSize(sizeInput.value));
    styleSelection({ width: state.width });
  };
  sizeInput.addEventListener("change", applyInput);
  sizeInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); applyInput(); sizeInput.blur(); }
    else if (e.key === "Escape") { syncToolbar(); sizeInput.blur(); }
  });
  const widths = el("div", { class: "tb-group tb-size", role: "group", "aria-label": "Размер" },
    el("span", { class: "size-preview", "data-tip": "Размер: [ и ] на клавиатуре", "data-tip-pos": "right" }, sizeDot),
    sizeRange, sizeInput);
  opacityRange = el("input", { type: "range", class: "opacity-range", min: OPACITY_MIN, max: 100, step: 5,
    "aria-label": "Непрозрачность, %" });
  opacityRange.addEventListener("input", () => setOpacity(opacityRange.value));
  opacityRange.addEventListener("change", () => styleSelection({ opacity: state.opacity }));
  opacityValue = el("span", { class: "opacity-value" });
  const opacity = el("div", { class: "tb-group tb-opacity", role: "group", "aria-label": "Прозрачность" },
    el("span", { class: "opacity-icon", "data-tip": "Непрозрачность новых и выделенных объектов", "data-tip-pos": "right" },
      icon("opacity")), opacityValue, opacityRange);
  const actions = el("div", { class: "tb-group" },
    ibtn({ icon: "undo", tip: "Отменить (Ctrl+Z)", tipPos: "right", id: "undo-btn", onclick: undo }),
    ibtn({ icon: "redo", tip: "Повторить (Ctrl+Shift+Z)", tipPos: "right", id: "redo-btn", onclick: redo }),
    ibtn({ icon: "image", tip: "Картинка: Ctrl+V — из буфера обмена, или выбрать файл", tipPos: "right", id: "image-btn",
      onclick: () => imagePicker.click() }),
    ibtn({ icon: "fit", tip: "Показать всё (F)", tipPos: "right", onclick: fitToContent }),
    ibtn({ icon: "trash", tip: "Очистить доску", tipPos: "right", danger: true, id: "clear-btn", onclick: askClear }));
  toolbar.append(tools, colors, widths, opacity, actions);
  syncToolbar();
  }

  function syncToolbar() {
  for (const [id, b] of toolButtons) { b.classList.toggle("on", id === state.tool); b.setAttribute("aria-pressed", String(id === state.tool)); }
  for (const [c, b] of colorButtons) b.setAttribute("aria-pressed", String(c === state.color));
  sizeRange.value = sizeToSlider(state.width);
  sizeRange.setAttribute("aria-valuetext", state.width + " пикс.");
  if (document.activeElement !== sizeInput) sizeInput.value = state.width;
  // Превью: до 28 пикселей в реальном размере, крупнее — кружок 28 и число в поле.
  sizeDot.style.setProperty("--d", Math.max(2, Math.min(28, state.width)) + "px");
  sizeDot.classList.toggle("eraser", state.tool === "eraser");
  toolbar.style.setProperty("--current", state.color);
  stage.dataset.tool = state.tool;
  opacityRange.value = state.opacity;
  opacityRange.setAttribute("aria-valuetext", state.opacity + "%");
  opacityValue.textContent = state.opacity + "%";
  toolbar.style.setProperty("--opacity", state.opacity / 100);
  // Режим просмотра: доступны только «Рука», масштаб и «Показать всё».
  const ro = state.readonly;
  toolbar.classList.toggle("view-only", ro);
  for (const [id, b] of toolButtons) b.disabled = ro && id !== "hand";
  for (const b of colorButtons.values()) b.disabled = ro;
  for (const c of [customColor, sizeRange, sizeInput, opacityRange, $("image-btn"), $("clear-btn"), $("menu-import")]) c.disabled = ro;
  $("undo-btn").disabled = ro || state.history.length === 0;
  $("redo-btn").disabled = ro || state.redo.length === 0;
  }

  const VIEW_ONLY = "Создатель доски оставил вам только просмотр";
  let viewOnlyToldAt = 0;
  function viewOnly() {
  if (!state.readonly) return false;
  // Одно напоминание на серию попыток, а не стопка одинаковых.
  if (Date.now() - viewOnlyToldAt > 3000) { viewOnlyToldAt = Date.now(); toast(VIEW_ONLY, "error"); }
  return true;
  }

  // Только просмотр для участника: личный запрет или «Редактирую только я»; создатель правит всегда.
  function viewOnlyPeer(p) { return Boolean(p && !p.creator && (p.readonly || state.lock)); }

  /* Включение и снятие режима просмотра (решение создателя доски приходит с сервера).
     quiet — о смене уже сказано своим уведомлением (режим доски). */
  function applyReadonly(on, quiet = false) {
  const was = state.readonly;
  state.readonly = Boolean(on);
  if (state.readonly) {
    closeTextEditor(false);
    cancelMine();
    clearSelection();
    state.preview = null;
    if (state.tool !== "hand") { state.toolBeforeView = state.tool; state.tool = "hand"; }
  } else if (was && state.toolBeforeView) {
    state.tool = state.toolBeforeView;
    state.toolBeforeView = null;
  }
  $("readonly-pill").hidden = !state.readonly;
  syncToolbar();
  state.committedDirty = true;
  invalidate();
  if (was !== state.readonly && !quiet) toast(state.readonly ? VIEW_ONLY + ": доску можно смотреть и масштабировать"
    : "Создатель доски снова разрешил вам рисовать", state.readonly ? "" : "ok");
  }

  function setTool(t) {
  if (t !== "hand" && viewOnly()) return;
  if (t !== state.tool) closeTextEditor(true);
  state.tool = t;
  store.set("tool", t);
  if (t !== "select") clearSelection();
  syncToolbar();
  invalidate();
  }
  function setColor(c) {
  if (viewOnly()) return;
  state.color = c.toLowerCase();
  store.set("color", state.color);
  if (state.tool === "select" && state.selection.size) styleSelection({ color: state.color });
  else if (state.tool === "eraser" || state.tool === "hand" || state.tool === "select") state.tool = "pen";
  syncToolbar();
  }
  function setOpacity(v) { state.opacity = clampOpacity(v); store.set("opacity", state.opacity); syncToolbar(); }
  function setWidth(w) { state.width = clampSize(w); store.set("width", state.width); syncToolbar(); }

  /* Участники в шапке */
  function initials(name) { return (name || "?").trim().slice(0, 1).toUpperCase() || "?"; }

  function renderPeers() {
  // Панель сообщений доски обновляет список собеседников при входе и выходе участников.
  window.dispatchEvent(new CustomEvent("board-peers"));
  if (state.limits.maxPeers) setTimeout(renderMeters);
  const box = $("peers");
  const list = [];
  if (state.me) list.push({ ...state.me, self: true });
  for (const [id, p] of state.peers) list.push({ id, ...p });
  const shown = list.slice(0, 6);
  box.replaceChildren(...shown.map((p) => {
    const kickable = !p.self && !p.creator && isCreator();
    const ro = viewOnlyPeer(p);
    const label = (p.self ? `${p.name} (вы) — изменить имя` : kickable ? `${p.name} — права и исключение` : p.name) +
      (p.creator ? " · создатель доски" : "") + (ro ? " · только просмотр" : "");
    const clickable = p.self || kickable;
    const node = el(clickable ? "button" : "span", { class: "avatar" + (p.self ? " self" : "") + (p.creator ? " creator" : "") +
      (kickable ? " kickable" : "") + (ro ? " view-only" : ""), "data-tip": label, "aria-label": label,
      type: clickable ? "button" : null,
      onclick: p.self ? askName : kickable ? () => askPeer(p.id) : null, text: initials(p.name) });
    node.style.setProperty("--peer", p.color);
    return node;
  }), ...(list.length > shown.length ? [el("span", { class: "avatar more", text: "+" + (list.length - shown.length),
    "data-tip": list.slice(6).map((p) => p.name).join(", ") })] : []));
  }

  function isCreator() { return Boolean(state.me && state.me.creator); }

  /* Окно участника у создателя доски: только просмотр (вкл./выкл.) или исключение.
     Участник — тот, кто в сети (аватар), или любой из списка «Участники и права». */
  function askPeer(id) {
  const p = state.peers.get(id);
  if (p) askMember({ tag: p.tag, name: p.name, readonly: p.readonly });
  }
  function askMember(m) {
  const dlg = $("kick-dialog");
  $("kick-name").textContent = m.name;
  $("readonly-hint").textContent = (m.readonly
    ? "Только смотрит: видит доску, двигает и масштабирует вид, но ничего не рисует и не меняет."
    : "Может рисовать, вставлять картинки и менять любые объекты.") +
    (state.lock ? " Сейчас включено «Редактирую только я» — пока оно включено, смотрят все." : "");
  $("readonly-toggle").textContent = m.readonly ? "Разрешить редактирование" : "Только просмотр";
  dlg.returnValue = "";
  dlg.showModal();
  dlg.addEventListener("close", () => {
    if (dlg.returnValue === "kick") send({ t: "kick", tag: m.tag });
    else if (dlg.returnValue === "readonly") send({ t: "readonly", tag: m.tag, on: !m.readonly });
  }, { once: true });
  }

  /* «Участники и права»: режимы доски и все, кто на неё входил, — и те, кого сейчас нет. */
  function openMembers() {
  if (!isCreator()) return;
  state.members = null;
  renderMembers();
  send({ t: "members" });
  $("members-dialog").showModal();
  }
  function seenText(iso) {
  if (!iso) return "не в сети";
  const d = new Date(iso);
  return "был(а) " + d.toLocaleDateString("ru-RU", { day: "numeric", month: "short" }) + " в " +
    d.toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" });
  }
  function renderMembers() {
  $("mode-lock").checked = state.lock;
  $("mode-new-readonly").checked = state.newReadonly;
  const list = state.members;
  $("members-empty").hidden = !list || list.length > 0;
  $("members-list").replaceChildren(...(list || [{ loading: true }]).map((m) => {
    if (m.loading) return el("li", { class: "muted", text: "Загружаем участников…" });
    const state_ = el("span", { class: "member-state" + (m.online ? " online" : ""),
      text: (m.online ? "в сети" : seenText(m.seen)) + (m.readonly ? " · только просмотр" : state.lock ? " · рисует, когда выключите режим" : " · может рисовать") });
    return el("li", { class: "member" },
      el("span", { class: "member-name", title: m.name }, document.createTextNode(m.name), state_),
      el("button", { class: "btn", type: "button", text: m.readonly ? "Разрешить" : "Только просмотр",
        "aria-label": (m.readonly ? "Разрешить рисовать: " : "Только просмотр: ") + m.name,
        onclick: () => send({ t: "readonly", tag: m.tag, on: !m.readonly }) }),
      el("button", { class: "btn danger", type: "button", text: "Исключить", "aria-label": "Исключить: " + m.name,
        onclick: () => { $("members-dialog").close(); askMember(m); } }));
  }));
  }
  // Открытое окно участников следит за входами и выходами.
  function refreshMembers() { if (isCreator() && $("members-dialog").open) send({ t: "members" }); }
  function setMode(patch) { send({ t: "mode", ...patch }); }

  /* Индикаторы: участники N/15, заполненность доски, сохранение */
  function fmt(n) { return n.toLocaleString("ru-RU"); }

  function meterLevel(ratio) { return ratio >= 0.9 ? "red" : ratio >= 0.7 ? "amber" : "ok"; }

  function boardUsage() {
  let values = 0;
  for (const s of state.strokes) values += s.pts.length;
  return { strokes: state.strokes.length, values };
  }

  function renderMeters() {
  const lim = state.limits;
  if (!lim.maxStrokes) return;
  const u = boardUsage();
  const ratio = Math.max(u.strokes / lim.maxStrokes, u.values / lim.maxValues);
  const pct = Math.min(100, Math.round(ratio * 100));
  const meter = $("board-meter");
  meter.hidden = false;
  meter.dataset.level = meterLevel(ratio);
  meter.style.setProperty("--fill", Math.max(2, pct) + "%");
  $("board-meter-value").textContent = pct + "%";
  const tip = `Заполнено ${pct}%: штрихов ${fmt(u.strokes)} из ${fmt(lim.maxStrokes)}, ` +
    `объём ${Math.round(u.values / lim.maxValues * 100)}%`;
  meter.dataset.tip = tip;
  meter.setAttribute("aria-label", tip);
  const peers = state.peers.size + (state.me ? 1 : 0);
  const count = $("peer-count");
  count.hidden = false;
  count.textContent = `${peers}/${lim.maxPeers}`;
  count.dataset.level = meterLevel(peers / lim.maxPeers);
  count.dataset.tip = `Участников ${peers} из ${lim.maxPeers}`;
  renderChatMeter();
  }

  function markChanged() {
  state.unsaved = true;
  renderSaved();
  }

  function renderSaved() {
  const box = $("saved-state");
  if (!state.limits.autosaveMinutes) return;
  box.hidden = false;
  const at = state.savedAt ? new Date(state.savedAt) : null;
  const time = at ? at.toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" }) : "";
  box.textContent = state.unsaved ? "Есть несохранённые изменения" : at ? `Сохранено в ${time}` : "Пока не сохранялась";
  box.dataset.tip = `Сервер сохраняет доску каждые ${state.limits.autosaveMinutes} мин и когда все выходят`;
  box.classList.toggle("pending", state.unsaved);
  }

  /* Курсоры других участников */
  function peerCursorNode(peer) {
  if (!peer.node) {
    peer.node = el("div", { class: "cursor" }, el("span", { class: "cursor-dot" }), el("span", { class: "cursor-name" }));
    $("cursors").append(peer.node);
  }
  peer.node.style.setProperty("--peer", peer.color);
  peer.node.lastChild.textContent = peer.name;
  return peer.node;
  }

  function placeCursors() {
  for (const peer of state.peers.values()) {
    if (!peer.cursor) { if (peer.node) peer.node.hidden = true; continue; }
    const node = peerCursorNode(peer);
    node.hidden = false;
    const sx = peer.cursor.x * state.view.scale + state.view.x;
    const sy = peer.cursor.y * state.view.scale + state.view.y;
    node.style.transform = `translate(${sx}px, ${sy}px)`;
  }
  }

  /* ------------------------------------------------------------ отрисовка */

  function resize() {
  stage.style.setProperty("--toolbar-h", toolbar.offsetHeight + "px");
  const rect = stage.getBoundingClientRect();
  state.dpr = Math.min(window.devicePixelRatio || 1, 2.5);
  for (const c of [canvas, committed]) {
    c.width = Math.max(1, Math.round(rect.width * state.dpr));
    c.height = Math.max(1, Math.round(rect.height * state.dpr));
  }
  canvas.style.width = rect.width + "px";
  canvas.style.height = rect.height + "px";
  state.committedDirty = true;
  invalidate();
  }

  function applyView(c) {
  const { x, y, scale } = state.view;
  c.setTransform(state.dpr * scale, 0, 0, state.dpr * scale, state.dpr * x, state.dpr * y);
  }

  /* Точки объекта с учётом правки, которая ждёт подтверждения (перетаскивание, масштаб). */
  function ptsOf(s) {
  const v = state.preview;
  if (!v || !v.ids.has(s.id)) return s.pts;
  return s.pts.map((x, i) => (i % 2 ? x * v.sy + v.ty : x * v.sx + v.tx));
  }

  /* Толщина с учётом масштаба, который ждёт подтверждения (если толщина меняется вместе с размером). */
  function widthOf(s) {
  const v = state.preview;
  return v && v.widthK && v.ids.has(s.id) ? scaledWidth(s.width, v.widthK) : s.width;
  }

  function drawStroke(c, s) {
  if (!s.pts || s.pts.length < 2 || s.id === state.editing) return;
  const p = ptsOf(s);
  if (s.tool === "image") { drawPicture(c, s, p); return; }
  if (s.tool === "text") { drawText(c, s, p); return; }
  c.save();
  if (s.tool !== "eraser") c.globalAlpha = (s.opacity || 100) / 100;
  c.globalCompositeOperation = s.tool === "eraser" ? "destination-out" : "source-over";
  c.strokeStyle = c.fillStyle = s.tool === "eraser" ? "#000" : s.color;
  const width = widthOf(s);
  c.lineWidth = width;
  c.lineCap = "round";
  c.lineJoin = "round";
  c.beginPath();
  if (s.tool === "pen" || s.tool === "eraser") {
    if (p.length === 2) {
      c.arc(p[0], p[1], width / 2, 0, Math.PI * 2);
      c.fill();
      c.restore();
      return;
    }
    c.moveTo(p[0], p[1]);
    // Сглаживание: кривые через середины соседних точек.
    for (let i = 2; i < p.length - 2; i += 2) {
      const mx = (p[i] + p[i + 2]) / 2, my = (p[i + 1] + p[i + 3]) / 2;
      c.quadraticCurveTo(p[i], p[i + 1], mx, my);
    }
    c.lineTo(p[p.length - 2], p[p.length - 1]);
  } else if (p.length >= 4) {
    const [x0, y0, x1, y1] = p;
    if (s.tool === "line") { c.moveTo(x0, y0); c.lineTo(x1, y1); }
    else if (s.tool === "rect") c.rect(Math.min(x0, x1), Math.min(y0, y1), Math.abs(x1 - x0), Math.abs(y1 - y0));
    else if (s.tool === "ellipse") c.ellipse((x0 + x1) / 2, (y0 + y1) / 2, Math.abs(x1 - x0) / 2, Math.abs(y1 - y0) / 2, 0, 0, Math.PI * 2);
  }
  c.stroke();
  c.restore();
  }

  function rebuildCommitted() {
  cctx.setTransform(1, 0, 0, 1, 0, 0);
  cctx.clearRect(0, 0, committed.width, committed.height);
  applyView(cctx);
  for (const s of state.strokes) drawStroke(cctx, s);
  state.committedDirty = false;
  }

  function appendCommitted(s) {
  if (state.committedDirty) return;
  applyView(cctx);
  drawStroke(cctx, s);
  }

  function invalidate() {
  if (state.dirty === "scheduled") return;
  state.dirty = "scheduled";
  requestAnimationFrame(frame);
  }

  function frame() {
  state.dirty = false;
  if (state.committedDirty) rebuildCommitted();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.drawImage(committed, 0, 0);
  applyView(ctx);
  if (state.mine) drawStroke(ctx, state.mine);
  drawOverlay();
  placeEditor();
  updateGrid();
  placeCursors();
  }

  function updateGrid() {
  const step = 24 * state.view.scale;
  const size = step < 8 ? step * 4 : step;
  stage.style.backgroundSize = `${size}px ${size}px`;
  stage.style.backgroundPosition = `${state.view.x}px ${state.view.y}px`;
  $("zoom-value").textContent = Math.round(state.view.scale * 100) + "%";
  }

  /* ------------------------------------------------------------ картинки */

  // Картинка на доске — элемент tool=image: pts — углы [x0, y0, x1, y1], image — ключ файла на сервере.
  // Файл скачивается один раз и рисуется на холсте; пока не загружен — рамка-заглушка.
  const IMAGE_MAX_SIDE = 4096;           // крупнее — уменьшается перед отправкой
  const IMAGE_TYPES = ["image/png", "image/jpeg", "image/gif", "image/webp"];
  const pictures = new Map();            // ключ -> {status: loading|ready|error, img, ready: Promise}

  function picture(key) {
  let rec = pictures.get(key);
  if (!rec) {
    rec = { status: "loading", img: null };
    rec.ready = (async () => {
      try {
        if (!host.loadImage) throw new Error("no loader");
        rec.img = await decodeImage(await host.loadImage(BOARD_ID, key));
        rec.status = "ready";
      } catch {
        rec.status = "error";
      }
      state.committedDirty = true;
      invalidate();
    })();
    pictures.set(key, rec);
  }
  return rec;
  }

  function drawPicture(c, s, pts = s.pts) {
  const [x0, y0, x1, y1] = pts;
  const w = x1 - x0, h = y1 - y0;
  const rec = picture(s.image);
  c.save();
  c.globalCompositeOperation = "source-over";
  c.globalAlpha = (s.opacity || 100) / 100;
  if (rec.status === "ready") {
    c.imageSmoothingEnabled = true;
    c.imageSmoothingQuality = "high";
    c.drawImage(rec.img, x0, y0, w, h);
  } else {
    // Заглушка: картинка ещё грузится (или недоступна) — место на доске видно сразу.
    const line = 1.5 / (c.getTransform().a || 1) * state.dpr;
    c.fillStyle = rec.status === "error" ? "rgba(229, 72, 77, 0.06)" : "rgba(113, 119, 248, 0.07)";
    c.fillRect(x0, y0, w, h);
    c.strokeStyle = rec.status === "error" ? "rgba(229, 72, 77, 0.55)" : "rgba(113, 119, 248, 0.5)";
    c.lineWidth = line;
    c.setLineDash([6 * line, 4 * line]);
    c.strokeRect(x0, y0, w, h);
  }
  c.restore();
  }

  /* Надпись вписывается в свою рамку: высота задаёт размер шрифта, ширина — растяжение по горизонтали.
     Поэтому надпись выглядит одинаково у всех участников, даже если шрифты на устройствах разные. */
  const measureCtx = document.createElement("canvas").getContext("2d");
  function textWidth(lines, size) {
  measureCtx.font = textFont(size);
  return Math.max(1, ...lines.map((l) => measureCtx.measureText(l).width));
  }

  function drawText(c, s, pts = s.pts) {
  const [x0, y0, x1, y1] = pts;
  const lines = String(s.text || "").split("\n");
  const size = (y1 - y0) / (lines.length * TEXT_LINE);
  if (!(size > 0)) return;
  const kx = (x1 - x0) / textWidth(lines, size);
  c.save();
  c.globalCompositeOperation = "source-over";
  c.globalAlpha = (s.opacity || 100) / 100;
  c.translate(x0, y0);
  c.scale(kx, 1);
  c.font = textFont(size);
  c.textBaseline = "middle";
  c.fillStyle = s.color;
  lines.forEach((line, i) => c.fillText(line, 0, (i + 0.5) * size * TEXT_LINE));
  c.restore();
  }

  /* Рамка надписи под шрифт size: kx — растяжение, которое уже было у надписи. */
  function textBox(text, size, x, y, kx = 1) {
  const lines = text.split("\n");
  const w = Math.max(size * 0.3, textWidth(lines, size) * kx), h = lines.length * size * TEXT_LINE;
  return [round1(x), round1(y), round1(x + w) + (w < 0.1 ? 0.1 : 0), round1(y + h)];
  }

  // Та же чистка надписи, что на сервере (clean_board_text).
  function cleanText(value) {
  return String(value || "").replace(/\r\n?/g, "\n").replace(/\t/g, "    ")
    .split("\n").map((l) => l.replace(/[\u0000-\u001f\u007f-\u009f\u200b-\u200f\u2028-\u202e\u2060-\u2064\ufeff]/g, "").replace(/\s+$/, ""))
    .join("\n").replace(/^\n+|\n+$/g, "");
  }

  async function decodeImage(blob) {
  if (window.createImageBitmap) return await createImageBitmap(blob);
  const url = URL.createObjectURL(blob);
  try {
    const img = new Image();
    img.src = url;
    await img.decode();
    return img;
  } finally {
    URL.revokeObjectURL(url);
  }
  }

  function canvasBlob(c, type, quality) {
  return new Promise((resolve) => c.toBlob(resolve, type, quality));
  }

  /* Картинка перед отправкой перекодируется: метаданные (место съёмки, устройство) не уходят
     на сервер, большие снимки уменьшаются до IMAGE_MAX_SIDE и укладываются в лимит размера. */
  async function prepareImage(file, maxBytes) {
  if (!IMAGE_TYPES.includes(file.type)) throw new Error("Поддерживаются картинки PNG, JPEG, GIF и WebP");
  let source;
  try { source = await decodeImage(file); } catch { throw new Error("Не удалось прочитать картинку"); }
  const sw = source.width, sh = source.height;
  if (!sw || !sh) throw new Error("Не удалось прочитать картинку");
  let k = Math.min(1, IMAGE_MAX_SIDE / Math.max(sw, sh));
  const photo = file.type === "image/jpeg";
  for (let attempt = 0; attempt < 6; attempt++) {
    const c = document.createElement("canvas");
    c.width = Math.max(1, Math.round(sw * k));
    c.height = Math.max(1, Math.round(sh * k));
    const g = c.getContext("2d");
    g.imageSmoothingQuality = "high";
    // Скриншоты — PNG без потерь; фото и слишком тяжёлые PNG — JPEG на белом фоне доски.
    const lossy = photo || attempt > 0;
    if (lossy) { g.fillStyle = PAPER; g.fillRect(0, 0, c.width, c.height); }
    g.drawImage(source, 0, 0, c.width, c.height);
    const blob = await canvasBlob(c, lossy ? "image/jpeg" : "image/png", lossy ? 0.9 : undefined);
    if (blob && blob.size <= maxBytes) {
      source.close?.();
      return { blob, img: c, width: c.width, height: c.height, scale: k };
    }
    if (attempt > 0 || photo) k *= 0.75;
  }
  source.close?.();
  throw new Error(`Картинка слишком большая: больше ${Math.round(maxBytes / 1048576)} МБ даже после сжатия`);
  }

  let lastPointer = null;               // где указатель над холстом (экранные координаты)
  let imageBusy = 0;

  /* Вставка: картинки ставятся по центру в точке at (экран) или в центре видимой части доски. */
  async function placeImages(files, at) {
  if (viewOnly()) return;
  if (!state.ready) { toast("Нет связи: дождитесь подключения", "error"); return; }
  if (!host.uploadImage) return;
  const list = files.filter(Boolean).slice(0, 10);
  if (!list.length) return;
  const r = canvas.getBoundingClientRect();
  const anchor = at || { x: r.left + r.width / 2, y: r.top + r.height / 2 };
  const maxBytes = state.limits.maxImageBytes || 5 * 1048576;
  const dpr = window.devicePixelRatio || 1;
  imageBusy += 1;
  setStatus("Загрузка картинки…", "gray");
  let placed = 0;
  try {
    for (const [i, file] of list.entries()) {
      let ready;
      try {
        ready = await prepareImage(file, maxBytes);
      } catch (err) {
        toast(err.message, "error");
        continue;
      }
      let stored;
      try {
        stored = await host.uploadImage(BOARD_ID, ready.blob);
      } catch (err) {
        toast(err.status === 413 ? `Картинка больше ${Math.round(maxBytes / 1048576)} МБ`
          : err.message || "Не удалось загрузить картинку", "error");
        if (err.status === 409 || err.status === 429) break;
        continue;
      }
      pictures.set(stored.key, { status: "ready", img: ready.img, ready: Promise.resolve() });
      // Скриншот с экрана высокой плотности — в его «настоящем» размере, но не больше 60% видимой доски.
      const natW = ready.width / ready.scale / dpr, natH = ready.height / ready.scale / dpr;
      const fit = Math.min(1, (r.width * 0.6) / state.view.scale / natW, (r.height * 0.6) / state.view.scale / natH);
      const w = natW * fit, h = natH * fit;
      const c = toWorld(anchor.x + i * 24, anchor.y + i * 24);
      const x0 = round1(c.x - w / 2), y0 = round1(c.y - h / 2);
      state.redo = [];
      commitMine({ id: randomKey(), tool: "image", color: "#000000", width: 1, opacity: state.opacity,
        pts: [x0, y0, round1(x0 + Math.max(1, w)), round1(y0 + Math.max(1, h))], image: stored.key });
      placed += 1;
    }
  } finally {
    imageBusy -= 1;
    if (state.ready && !imageBusy) setStatus("В сети", "green");
    syncToolbar();
  }
  if (placed) toast(placed === 1 ? "Картинка добавлена" : `Добавлено картинок: ${placed}`, "ok");
  }

  function imageFiles(list) {
  return [...(list || [])].filter((f) => f && f.type && f.type.startsWith("image/"));
  }

  const imagePicker = el("input", { type: "file", accept: IMAGE_TYPES.join(","), multiple: true, hidden: true });
  imagePicker.addEventListener("change", () => {
  const files = imageFiles(imagePicker.files);
  imagePicker.value = "";
  placeImages(files);
  });
  opts.root.append(imagePicker);

  // Ctrl+V: картинка из буфера обмена (скриншот, скопированное изображение). В полях ввода — обычная вставка.
  listen(document, "paste", (e) => {
  if (!onScreen()) return;
  const t = e.target;
  if (t instanceof Element && t.closest("input, textarea, select, [contenteditable=''], [contenteditable='true'], dialog[open], .chat")) return;
  if (state.readonly) { e.preventDefault(); viewOnly(); return; }
  const items = [...(e.clipboardData?.items || [])];
  const files = items.filter((it) => it.kind === "file" && it.type.startsWith("image/")).map((it) => it.getAsFile());
  e.preventDefault();
  if (!files.length) {
    toast("В буфере обмена нет картинки: скопируйте скриншот или изображение и вставьте снова");
    return;
  }
  placeImages(files, lastPointer);
  });

  // Перетаскивание файлов картинок на доску.
  stage.addEventListener("dragover", (e) => {
  if (![...(e.dataTransfer?.types || [])].includes("Files")) return;
  e.preventDefault();
  e.dataTransfer.dropEffect = state.readonly ? "none" : "copy";
  if (!state.readonly) stage.classList.add("dropping");
  });
  stage.addEventListener("dragleave", (e) => { if (e.target === stage || !stage.contains(e.relatedTarget)) stage.classList.remove("dropping"); });
  stage.addEventListener("drop", (e) => {
  stage.classList.remove("dropping");
  const files = imageFiles(e.dataTransfer?.files);
  if (!files.length) return;
  e.preventDefault();
  if (viewOnly()) return;
  placeImages(files, { x: e.clientX, y: e.clientY });
  });

  cleanups.push(() => { for (const rec of pictures.values()) rec.img?.close?.(); pictures.clear(); });

  /* ------------------------------------------------------------ модель штрихов */

  function addStroke(s) {
  if (state.index.has(s.id)) return false;
  state.strokes.push(s);
  state.index.set(s.id, s);
  appendCommitted(s);
  invalidate();
  scheduleMeters();
  return true;
  }

  let metersTimer = null;
  function scheduleMeters() {      // пересчёт индикаторов не чаще 4 раз в секунду
  markChanged();
  if (!metersTimer) metersTimer = setTimeout(() => { metersTimer = null; renderMeters(); }, 250);
  }

  function removeStroke(id) {
  const s = state.index.get(id);
  if (!s) return null;
  state.index.delete(id);
  state.strokes.splice(state.strokes.indexOf(s), 1);
  state.committedDirty = true;
  invalidate();
  scheduleMeters();
  return s;
  }

  function clearStrokes() {
  state.strokes = [];
  state.index.clear();
  state.pending.clear();
  state.history = [];
  state.redo = [];
  clearSelection();
  state.committedDirty = true;
  invalidate();
  syncToolbar();
  scheduleMeters();
  }

  function commitMine(s, record = true) {
  addStroke(s);
  state.pending.set(s.id, s);
  send({ t: "stroke", stroke: s });
  if (record) pushHistory({ k: "add", ids: [s.id] });
  }

  /* ------------------------------------------------------------ правки объектов и история

     Перемещение, масштаб, вид и порядок применяются по подтверждению сервера — у всех участников
     в одном порядке. Пока подтверждения нет, перетаскиваемое показывается через state.preview.
     История — свои действия: add (нарисовал/вставил), transform, style, delete. */

  const roundCoord = (v) => Math.floor(v * 10 + 0.5) / 10;   // как round_coord на сервере
  const chunks = (list) => { const out = []; for (let i = 0; i < list.length; i += OPS_CHUNK) out.push(list.slice(i, i + OPS_CHUNK)); return out; };
  const existing = (ids) => ids.filter((id) => state.index.has(id));
  const copyStroke = (s) => ({ ...strokePayload(s), pts: [...s.pts] });

  function pushHistory(entry) {
  state.history.push(entry);
  if (state.history.length > 500) state.history.shift();
  state.redo = [];
  syncToolbar();
  }

  function online() {
  if (viewOnly()) return false;
  if (state.ready) return true;
  toast("Нет связи: дождитесь подключения", "error");
  return false;
  }

  let previewTimer = null;
  function sendTransform(ids, m, preview = false) {
  ids = existing(ids);
  if (!ids.length || !online()) { state.preview = null; return false; }
  const op = randomKey(10);
  const parts = chunks(ids);
  if (preview) {
    state.preview = { ids: new Set(ids), ...m, waiting: new Set(parts.map((_, i) => op + i)) };
    clearTimeout(previewTimer);
    previewTimer = setTimeout(() => { state.preview = null; state.committedDirty = true; invalidate(); }, 5000);
  }
  parts.forEach((part, i) => send({ t: "transform", ids: part, sx: m.sx, sy: m.sy, tx: m.tx, ty: m.ty, op: op + i }));
  return true;
  }

  function applyTransform(msg) {
  for (const id of msg.ids) {
    const s = state.index.get(id);
    if (s) s.pts = s.pts.map((v, i) => roundCoord(i % 2 ? v * msg.sy + msg.ty : v * msg.sx + msg.tx));
  }
  const v = state.preview;
  if (v && state.me && msg.from === state.me.id && v.waiting.delete(msg.op) && !v.waiting.size) state.preview = null;
  state.committedDirty = true;
  invalidate();
  markChanged();
  }

  const inverse = (m) => ({ sx: 1 / m.sx, sy: 1 / m.sy, tx: -m.tx / m.sx, ty: -m.ty / m.sy });

  // Линии (не картинки и не надписи) — толщина меняется пропорционально площади рамки.
  const WIDTH_TOOLS = new Set(["pen", "eraser", "line", "rect", "ellipse"]);
  const widthFactor = (m) => Math.sqrt(Math.abs(m.sx * m.sy));
  const scaledWidth = (w, k) => clampSize(w * k);
  function widthChanges(ids, k) {
  const before = [], after = [];
  for (const id of ids) {
    const s = state.index.get(id);
    if (!s || !WIDTH_TOOLS.has(s.tool)) continue;
    const w = scaledWidth(s.width, k);
    if (w !== s.width) { before.push({ id, width: s.width }); after.push({ id, width: w }); }
  }
  return after.length ? { before, after } : null;
  }

  /* widths — толщина линий вместе с масштабом: одна запись в истории, отменяется вместе с размером. */
  function transformObjects(ids, m, preview = false, widths = null) {
  if (!sendTransform(ids, m, preview)) return;
  if (widths) { applyStyle(widths.after); sendStyle(widths.after); }
  pushHistory({ k: "transform", ids: [...ids], m, widths });
  }

  const STYLE_FIELDS = ["opacity", "color", "width", "text", "pts"];
  function sendStyle(items) {
  items = items.filter((it) => state.index.has(it.id));
  if (!items.length || !online()) return false;
  for (const part of chunks(items)) send({ t: "style", items: part });
  return true;
  }

  function applyStyle(items) {
  for (const it of items) {
    const s = state.index.get(it.id);
    if (!s) continue;
    for (const f of STYLE_FIELDS) if (it[f] !== undefined) s[f] = Array.isArray(it[f]) ? [...it[f]] : it[f];
  }
  state.committedDirty = true;
  invalidate();
  markChanged();
  }

  /* Новый вид объектов (after — список {id, поля}); в историю — прежние значения тех же полей. */
  function restyle(after) {
  const before = after.map((it) => {
    const s = state.index.get(it.id), old = { id: it.id };
    for (const f of Object.keys(it)) if (f !== "id" && s) old[f] = Array.isArray(s[f]) ? [...s[f]] : s[f] ?? (f === "opacity" ? 100 : s[f]);
    return old;
  });
  if (sendStyle(after)) pushHistory({ k: "style", before, after });
  }

  /* Ползунки и цвета при выделении меняют выделенные объекты. */
  function styleSelection(change) {
  if (state.tool !== "select" || !state.selection.size) return;
  const items = [];
  for (const id of state.selection) {
    const s = state.index.get(id);
    if (!s || s.tool === "eraser") continue;
    const it = { id };
    if (change.opacity !== undefined && (s.opacity || 100) !== change.opacity) it.opacity = change.opacity;
    if (change.color !== undefined && s.tool !== "image" && s.color !== change.color) it.color = change.color;
    if (change.width !== undefined && s.tool !== "image" && s.tool !== "text" && s.width !== change.width) it.width = change.width;
    if (Object.keys(it).length > 1) items.push(it);
  }
  if (items.length) restyle(items);
  }

  function removeMany(ids) {
  const gone = new Set(ids.filter((id) => state.index.has(id)));
  if (!gone.size) return;
  state.strokes = state.strokes.filter((s) => !gone.has(s.id));
  for (const id of gone) { state.index.delete(id); state.pending.delete(id); state.selection.delete(id); }
  state.committedDirty = true;
  invalidate();
  scheduleMeters();
  }

  function deleteObjects(ids, record = true) {
  const strokes = existing(ids).map((id) => copyStroke(state.index.get(id)));
  if (!strokes.length || !online()) return;
  removeMany(strokes.map((s) => s.id));
  for (const part of chunks(strokes.map((s) => s.id))) send({ t: "delete", ids: part });
  if (record) pushHistory({ k: "delete", strokes });
  syncToolbar();
  }

  function readd(strokes) {
  for (const s of strokes) if (!state.index.has(s.id)) commitMine({ ...s, pts: [...s.pts] }, false);
  }

  function applyOrder(ids, front) {
  const chosen = new Set(ids);
  const moved = state.strokes.filter((s) => chosen.has(s.id));
  const rest = state.strokes.filter((s) => !chosen.has(s.id));
  state.strokes = front ? rest.concat(moved) : moved.concat(rest);
  state.committedDirty = true;
  invalidate();
  markChanged();
  }

  /* Отмена переноса: каждый объект встаёт сразу за прежним соседом снизу (как на сервере). */
  function restoreOrder(ids, after) {
  const present = new Map();
  ids.forEach((id, i) => { if (state.index.has(id) && !present.has(id)) present.set(id, after[i]); });
  if (!present.size) return;
  const follow = new Map();
  for (const [id, a] of present) {
    const key = a && a !== id && state.index.has(a) ? a : null;
    if (!follow.has(key)) follow.set(key, []);
    follow.get(key).push(id);
  }
  const out = [], placed = new Set();
  const emit = (start) => {
    const stack = [...start].reverse();
    while (stack.length) {
      const id = stack.pop();
      if (placed.has(id)) continue;
      placed.add(id);
      out.push(state.index.get(id));
      stack.push(...[...(follow.get(id) || [])].reverse());
    }
  };
  emit(follow.get(null) || []);
  for (const s of state.strokes) if (!present.has(s.id)) emit([s.id]);
  for (const id of present.keys()) if (!placed.has(id)) out.push(state.index.get(id));
  state.strokes = out;
  state.committedDirty = true;
  invalidate();
  markChanged();
  }

  // Порядок снизу вверх и сосед снизу у каждого — чтобы перенос можно было отменить.
  function orderSnapshot(ids) {
  const chosen = new Set(ids), out = { ids: [], after: [] };
  let prev = null;
  for (const s of state.strokes) {
    if (chosen.has(s.id)) { out.ids.push(s.id); out.after.push(prev); }
    prev = s.id;
  }
  return out;
  }
  function sendOrder(ids, to) {
  for (const part of chunks(ids)) send({ t: "order", ids: part, to });
  }
  function sendRestore(snap) {
  const ids = existing(snap.ids);
  if (!ids.length || !online()) return false;
  for (let i = 0; i < snap.ids.length; i += OPS_CHUNK) {
    send({ t: "order", to: "restore", ids: snap.ids.slice(i, i + OPS_CHUNK), after: snap.after.slice(i, i + OPS_CHUNK) });
  }
  return true;
  }

  function orderSelection(to) {
  const snap = orderSnapshot(existing([...state.selection]));
  if (!snap.ids.length || !online()) return;
  sendOrder(snap.ids, to);
  pushHistory({ k: "order", to, snap });
  }

  function duplicateSelection() {
  const src = state.strokes.filter((s) => state.selection.has(s.id));
  if (!src.length || !online()) return;
  const off = round1(24 / state.view.scale);
  const ids = [];
  for (const s of src) {
    const copy = { ...copyStroke(s), id: randomKey(), pts: s.pts.map((v) => round1(v + off)) };
    commitMine(copy, false);
    ids.push(copy.id);
  }
  pushHistory({ k: "add", ids });
  state.selection = new Set(ids);
  invalidate();
  }

  /* Отмена: обратное действие; записи, чьих объектов уже нет (удалили другие), пропускаются. */
  function undo() {
  if (viewOnly()) return;
  while (state.history.length) {
    const e = state.history.pop();
    if (e.k === "add") {
      const ids = existing(e.ids);
      if (!ids.length) continue;
      e.strokes = ids.map((id) => copyStroke(state.index.get(id)));
      removeMany(ids);
      for (const id of ids) send({ t: "remove", id });
    } else if (e.k === "transform") {
      if (!sendTransform(e.ids, inverse(e.m))) continue;
      if (e.widths) sendStyle(e.widths.before);
    } else if (e.k === "style") {
      if (!sendStyle(e.before)) continue;
    } else if (e.k === "delete") {
      const back = e.strokes.filter((s) => !state.index.has(s.id));
      if (!back.length) continue;
      readd(back);
    } else if (e.k === "order") {
      if (!sendRestore(e.snap)) continue;
    }
    state.redo.push(e);
    break;
  }
  syncToolbar();
  }

  function redo() {
  if (viewOnly()) return;
  while (state.redo.length) {
    const e = state.redo.pop();
    if (e.k === "add") {
      if (!e.strokes || !e.strokes.length) continue;
      readd(e.strokes);
    } else if (e.k === "transform") {
      if (!sendTransform(e.ids, e.m)) continue;
      if (e.widths) sendStyle(e.widths.after);
    } else if (e.k === "style") {
      if (!sendStyle(e.after)) continue;
    } else if (e.k === "delete") {
      const ids = existing(e.strokes.map((s) => s.id));
      if (!ids.length) continue;
      deleteObjects(ids, false);
    } else if (e.k === "order") {
      const ids = existing(e.snap.ids);
      if (!ids.length || !online()) continue;
      e.snap = orderSnapshot(ids);   // порядок мог измениться после отмены
      sendOrder(e.snap.ids, e.to);
    }
    state.history.push(e);
    break;
  }
  syncToolbar();
  }

  /* ------------------------------------------------------------ выделение */

  const PAD_TOOLS = new Set(["pen", "eraser", "line", "rect", "ellipse"]);
  function strokeBox(s, pts = ptsOf(s)) {
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  for (let i = 0; i < pts.length; i += 2) {
    minX = Math.min(minX, pts[i]); maxX = Math.max(maxX, pts[i]);
    minY = Math.min(minY, pts[i + 1]); maxY = Math.max(maxY, pts[i + 1]);
  }
  const pad = PAD_TOOLS.has(s.tool) ? s.width / 2 : 0;
  return { minX: minX - pad, minY: minY - pad, maxX: maxX + pad, maxY: maxY + pad };
  }

  function selectionBox() {
  let b = null;
  for (const id of state.selection) {
    const s = state.index.get(id);
    if (!s) continue;
    const r = strokeBox(s);
    b = b ? { minX: Math.min(b.minX, r.minX), minY: Math.min(b.minY, r.minY), maxX: Math.max(b.maxX, r.maxX), maxY: Math.max(b.maxY, r.maxY) } : r;
  }
  return b;
  }

  function segDist(px, py, ax, ay, bx, by) {
  const dx = bx - ax, dy = by - ay, len = dx * dx + dy * dy;
  const t = len ? Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / len)) : 0;
  return Math.hypot(px - (ax + t * dx), py - (ay + t * dy));
  }

  /* Попадание щелчка: у линий и контуров — по самой линии, у картинки и надписи — по рамке целиком. */
  function hits(s, p, tol) {
  const q = s.pts, near = s.width / 2 + tol;
  if (s.tool === "image" || s.tool === "text") return p.x >= q[0] - tol && p.x <= q[2] + tol && p.y >= q[1] - tol && p.y <= q[3] + tol;
  if (s.tool === "rect") {
    const [x0, y0, x1, y1] = [Math.min(q[0], q[2]), Math.min(q[1], q[3]), Math.max(q[0], q[2]), Math.max(q[1], q[3])];
    return Math.min(segDist(p.x, p.y, x0, y0, x1, y0), segDist(p.x, p.y, x1, y0, x1, y1),
      segDist(p.x, p.y, x1, y1, x0, y1), segDist(p.x, p.y, x0, y1, x0, y0)) <= near;
  }
  if (s.tool === "ellipse") {
    const cx = (q[0] + q[2]) / 2, cy = (q[1] + q[3]) / 2, rx = Math.abs(q[2] - q[0]) / 2, ry = Math.abs(q[3] - q[1]) / 2;
    if (rx < 1 || ry < 1) return segDist(p.x, p.y, q[0], q[1], q[2], q[3]) <= near;
    const d = Math.hypot((p.x - cx) / rx, (p.y - cy) / ry);
    return Math.abs(d - 1) * Math.min(rx, ry) <= near;
  }
  if (q.length === 2) return Math.hypot(p.x - q[0], p.y - q[1]) <= near;
  for (let i = 0; i + 3 < q.length; i += 2) if (segDist(p.x, p.y, q[i], q[i + 1], q[i + 2], q[i + 3]) <= near) return true;
  return false;
  }

  function objectAt(p) {
  const tol = 6 / state.view.scale;
  for (let i = state.strokes.length - 1; i >= 0; i--) {
    const s = state.strokes[i];
    if (s.tool !== "eraser" && hits(s, p, tol)) return s;
  }
  return null;
  }

  function segCrossesRect(ax, ay, bx, by, r) {
  const inside = (x, y) => x >= r.minX && x <= r.maxX && y >= r.minY && y <= r.maxY;
  if (inside(ax, ay) || inside(bx, by)) return true;
  // Отсечение Лианга — Барски: пересекает ли отрезок прямоугольник.
  let t0 = 0, t1 = 1;
  const dx = bx - ax, dy = by - ay;
  for (const [pp, qq] of [[-dx, ax - r.minX], [dx, r.maxX - ax], [-dy, ay - r.minY], [dy, r.maxY - ay]]) {
    if (pp === 0) { if (qq < 0) return false; continue; }
    const t = qq / pp;
    if (pp < 0) { if (t > t1) return false; if (t > t0) t0 = t; } else { if (t < t0) return false; if (t < t1) t1 = t; }
  }
  return true;
  }

  /* Рамка выделяет всё, чего касается: линии — по самой линии, фигуры, картинки и надписи — по рамке. */
  function inBand(s, r) {
  const b = strokeBox(s, s.pts);
  if (b.maxX < r.minX || b.minX > r.maxX || b.maxY < r.minY || b.minY > r.maxY) return false;
  if (s.tool !== "pen" && s.tool !== "eraser" && s.tool !== "line") return true;
  const q = s.pts;
  if (q.length === 2) return segCrossesRect(q[0], q[1], q[0], q[1], r);
  for (let i = 0; i + 3 < q.length; i += 2) if (segCrossesRect(q[i], q[i + 1], q[i + 2], q[i + 3], r)) return true;
  return false;
  }

  function clearSelection() {
  if (!state.selection.size && !state.band) return;
  state.selection = new Set();
  state.band = null;
  invalidate();
  }

  function pruneSelection() {
  for (const id of state.selection) if (!state.index.has(id)) state.selection.delete(id);
  }

  const HANDLES = ["nw", "n", "ne", "e", "se", "s", "sw", "w"];
  function handlePoints(b) {
  const v = state.view;
  const x0 = b.minX * v.scale + v.x, y0 = b.minY * v.scale + v.y, x1 = b.maxX * v.scale + v.x, y1 = b.maxY * v.scale + v.y;
  const mx = (x0 + x1) / 2, my = (y0 + y1) / 2;
  const all = { nw: [x0, y0], n: [mx, y0], ne: [x1, y0], e: [x1, my], se: [x1, y1], s: [mx, y1], sw: [x0, y1], w: [x0, my] };
  // У маленькой рамки — только углы, чтобы маркеры не слипались.
  return HANDLES.filter((h) => h.length === 2 || (x1 - x0 > 40 && y1 - y0 > 40) || (h.length === 1 && ((h === "n" || h === "s") ? x1 - x0 > 40 : y1 - y0 > 40)))
    .map((h) => ({ h, x: all[h][0], y: all[h][1] }));
  }

  function handleAt(sx, sy) {
  if (state.tool !== "select" || !state.selection.size) return null;
  const b = selectionBox();
  if (!b) return null;
  const hit = handlePoints(b).find((p) => Math.abs(p.x - sx) <= 8 && Math.abs(p.y - sy) <= 8);
  return hit ? hit.h : null;
  }

  function drawOverlay() {
  const v = state.view;
  ctx.setTransform(state.dpr, 0, 0, state.dpr, 0, 0);
  const accent = getComputedStyle(stage).getPropertyValue("--accent").trim() || "#7177f8";
  if (state.band) {
    const r = state.band;
    const x = Math.min(r.x0, r.x1) * v.scale + v.x, y = Math.min(r.y0, r.y1) * v.scale + v.y;
    const w = Math.abs(r.x1 - r.x0) * v.scale, h = Math.abs(r.y1 - r.y0) * v.scale;
    ctx.fillStyle = "rgba(113, 119, 248, 0.08)";
    ctx.fillRect(x, y, w, h);
    ctx.strokeStyle = accent;
    ctx.lineWidth = 1;
    ctx.setLineDash([4, 3]);
    ctx.strokeRect(x + 0.5, y + 0.5, w, h);
    ctx.setLineDash([]);
  }
  if (state.tool !== "select" || !state.selection.size) { placeSelbar(null); return; }
  ctx.strokeStyle = accent;
  ctx.lineWidth = 1;
  if (state.selection.size <= 60) {        // контуры отдельных объектов
    ctx.globalAlpha = 0.45;
    for (const id of state.selection) {
      const s = state.index.get(id);
      if (!s || s.tool === "eraser") continue;
      const r = strokeBox(s);
      ctx.strokeRect(r.minX * v.scale + v.x + 0.5, r.minY * v.scale + v.y + 0.5, (r.maxX - r.minX) * v.scale, (r.maxY - r.minY) * v.scale);
    }
    ctx.globalAlpha = 1;
  }
  const b = selectionBox();
  if (!b) { placeSelbar(null); return; }
  const x0 = b.minX * v.scale + v.x, y0 = b.minY * v.scale + v.y;
  ctx.setLineDash([5, 4]);
  ctx.strokeRect(x0 - 3.5, y0 - 3.5, (b.maxX - b.minX) * v.scale + 7, (b.maxY - b.minY) * v.scale + 7);
  ctx.setLineDash([]);
  if (!gesture || gesture.type === "select-wait") {
    for (const p of handlePoints(b)) {
      ctx.fillStyle = "#fff";
      ctx.fillRect(p.x - 4.5, p.y - 4.5, 9, 9);
      ctx.strokeRect(p.x - 4.5, p.y - 4.5, 9, 9);
    }
  }
  placeSelbar(gesture && gesture.type !== "select-wait" ? null : b);
  }

  /* Переключатель: толщина линий меняется вместе с размером выделения (запоминается на устройстве). */
  const widthsBtn = ibtn({ icon: "widths", tip: "", onclick: () => {
    state.scaleWidths = !state.scaleWidths;
    store.set("scaleWidths", state.scaleWidths);
    syncWidthsBtn();
    toast(state.scaleWidths ? "Толщина линий будет меняться вместе с размером" : "Толщина линий при изменении размера сохраняется");
  } });
  function syncWidthsBtn() {
  const tip = state.scaleWidths ? "Толщина линий меняется вместе с размером — выключить"
    : "Толщина линий не меняется при изменении размера — включить";
  widthsBtn.classList.toggle("on", state.scaleWidths);
  widthsBtn.setAttribute("aria-pressed", String(state.scaleWidths));
  widthsBtn.setAttribute("aria-label", tip);
  widthsBtn.dataset.tip = tip;
  }
  syncWidthsBtn();

  /* Панель действий над выделением: над рамкой (или под ней у верхнего края). */
  const selbar = el("div", { class: "selbar", role: "toolbar", "aria-label": "Выделенные объекты", hidden: true },
    ibtn({ icon: "front", tip: "На передний план", onclick: () => orderSelection("front") }),
    ibtn({ icon: "back", tip: "На задний план", onclick: () => orderSelection("back") }),
    ibtn({ icon: "copy", tip: "Дублировать (Ctrl+D)", onclick: duplicateSelection }),
    widthsBtn,
    ibtn({ icon: "trash", tip: "Удалить (Delete)", danger: true, onclick: () => deleteObjects([...state.selection]) }));
  stage.append(selbar);

  function placeSelbar(b) {
  if (!b) { selbar.hidden = true; return; }
  const v = state.view, r = stage.getBoundingClientRect();
  selbar.hidden = false;
  const w = selbar.offsetWidth, h = selbar.offsetHeight;
  let x = ((b.minX + b.maxX) / 2) * v.scale + v.x - w / 2;
  let y = b.minY * v.scale + v.y - h - 14;
  if (y < 8) y = b.maxY * v.scale + v.y + 14;
  x = Math.max(8, Math.min(r.width - w - 8, x));
  y = Math.max(8, Math.min(r.height - h - 8, y));
  selbar.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px)`;
  }

  /* ------------------------------------------------------------ ввод */

  const pointers = new Map();
  let gesture = null;            // {type:'draw'|'pan'|'pinch', ...}
  let spaceDown = false;
  let lastCursorSent = 0;
  let cursorTimer = null;
  let cursorPending = null;

  function toWorld(clientX, clientY) {
  const r = canvas.getBoundingClientRect();
  return { x: (clientX - r.left - state.view.x) / state.view.scale, y: (clientY - r.top - state.view.y) / state.view.scale };
  }
  const round1 = (v) => Math.round(v * 10) / 10;

  canvas.addEventListener("pointerdown", (e) => {
  if (!state.ready) return;
  try { canvas.setPointerCapture(e.pointerId); } catch { /* указатель уже недоступен */ }
  pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
  if (pointers.size === 2) {           // второй палец: отменяем рисование, начинаем жест
    cancelMine();
    if (state.band || (gesture && gesture.type && gesture.type.startsWith("select"))) {   // жест выделения отменяется
      state.band = null;
      if (state.preview && !state.preview.waiting.size) state.preview = null;
      state.committedDirty = true;
    }
    const [a, b] = [...pointers.values()];
    gesture = { type: "pinch", dist: Math.hypot(a.x - b.x, a.y - b.y), mid: { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 } };
    return;
  }
  if (pointers.size > 2) return;
  const panning = state.tool === "hand" || spaceDown || e.button === 1 || e.button === 2;
  if (panning) {
    gesture = { type: "pan", x: e.clientX, y: e.clientY };
    stage.classList.add("panning");
    return;
  }
  if (e.button !== 0) return;
  if (state.tool === "select") { selectDown(e); return; }
  if (state.tool === "text") { textDown(e); return; }
  const p = toWorld(e.clientX, e.clientY);
  const tool = state.tool;
  state.mine = { id: randomKey(), tool, color: tool === "eraser" ? "#000000" : state.color,
    width: state.width, opacity: tool === "eraser" ? 100 : state.opacity,
    pts: tool === "pen" || tool === "eraser" ? [round1(p.x), round1(p.y)] : [round1(p.x), round1(p.y), round1(p.x), round1(p.y)] };
  gesture = { type: "draw", shift: e.shiftKey };
  invalidate();
  });

  canvas.addEventListener("pointermove", (e) => {
  lastPointer = { x: e.clientX, y: e.clientY };
  if (!gesture && state.tool === "select") hoverCursor(e);
  if (pointers.has(e.pointerId)) pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
  sendCursor(e);
  if (!gesture) return;
  if (gesture.type === "pinch" && pointers.size >= 2) {
    const [a, b] = [...pointers.values()];
    const dist = Math.hypot(a.x - b.x, a.y - b.y);
    const mid = { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
    state.view.x += mid.x - gesture.mid.x;
    state.view.y += mid.y - gesture.mid.y;
    zoomAt(mid.x, mid.y, dist / (gesture.dist || dist));
    gesture.dist = dist; gesture.mid = mid;
    return;
  }
  if (gesture.type === "pan") {
    state.view.x += e.clientX - gesture.x;
    state.view.y += e.clientY - gesture.y;
    gesture.x = e.clientX; gesture.y = e.clientY;
    state.committedDirty = true;
    invalidate();
    return;
  }
  if (gesture.type.startsWith("select")) { selectMove(e); return; }
  if (gesture.type === "draw" && state.mine) {
    const s = state.mine;
    const events = e.getCoalescedEvents ? e.getCoalescedEvents() : [e];
    for (const ev of events.length ? events : [e]) {
      const p = toWorld(ev.clientX, ev.clientY);
      if (s.tool === "pen" || s.tool === "eraser") {
        const lx = s.pts[s.pts.length - 2], ly = s.pts[s.pts.length - 1];
        if (Math.hypot(p.x - lx, p.y - ly) * state.view.scale < 1.5) continue;
        s.pts.push(round1(p.x), round1(p.y));
        if (s.pts.length >= MAX_PEN_VALUES) splitMine();
      } else {
        let x = p.x, y = p.y;
        if (e.shiftKey) {             // Shift: квадрат/круг или линия под углом 45°
          const dx = x - s.pts[0], dy = y - s.pts[1];
          if (s.tool === "line") {
            const angle = Math.round(Math.atan2(dy, dx) / (Math.PI / 4)) * (Math.PI / 4);
            const len = Math.hypot(dx, dy);
            x = s.pts[0] + Math.cos(angle) * len; y = s.pts[1] + Math.sin(angle) * len;
          } else {
            const m = Math.max(Math.abs(dx), Math.abs(dy));
            x = s.pts[0] + Math.sign(dx || 1) * m; y = s.pts[1] + Math.sign(dy || 1) * m;
          }
        }
        s.pts[2] = round1(x); s.pts[3] = round1(y);
      }
    }
    invalidate();
  }
  });

  function endPointer(e) {
  pointers.delete(e.pointerId);
  if (!gesture) return;
  if (gesture.type === "pinch") {
    if (pointers.size === 0) { gesture = null; state.committedDirty = true; invalidate(); }
    return;
  }
  if (gesture.type === "pan") { gesture = null; stage.classList.remove("panning"); return; }
  if (gesture.type.startsWith("select")) { selectUp(e, e.type === "pointercancel"); return; }
  if (gesture.type === "draw") {
    gesture = null;
    finishMine(e.type === "pointercancel");
  }
  }
  canvas.addEventListener("pointerup", endPointer);
  canvas.addEventListener("pointercancel", endPointer);
  canvas.addEventListener("pointerleave", () => { lastPointer = null; cursorPending = { t: "cursor", x: null, y: null }; flushCursor(); });
  canvas.addEventListener("contextmenu", (e) => e.preventDefault());

  /* ------------------------------------------------------------ выделение: мышь и касания */

  const CURSORS = { nw: "nwse-resize", se: "nwse-resize", ne: "nesw-resize", sw: "nesw-resize", n: "ns-resize", s: "ns-resize", e: "ew-resize", w: "ew-resize" };
  function screenPoint(e) { const r = canvas.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; }
  function inBox(b, p) { return b && p.x >= b.minX && p.x <= b.maxX && p.y >= b.minY && p.y <= b.maxY; }

  function hoverCursor(e) {
  const sp = screenPoint(e);
  const h = handleAt(sp.x, sp.y);
  const p = toWorld(e.clientX, e.clientY);
  canvas.style.cursor = h ? CURSORS[h] : (inBox(selectionBox(), p) || objectAt(p)) ? "move" : "";
  }

  function selectDown(e) {
  const p = toWorld(e.clientX, e.clientY);
  const sp = screenPoint(e);
  const h = handleAt(sp.x, sp.y);
  if (h) {
    gesture = { type: "select-resize", handle: h, box: selectionBox(), start: p, ids: [...state.selection] };
    return;
  }
  const hit = objectAt(p);
  if (e.shiftKey && hit) {                 // Shift — добавить или убрать объект
    if (state.selection.has(hit.id)) state.selection.delete(hit.id); else state.selection.add(hit.id);
    gesture = { type: "select-wait" };
    invalidate();
    return;
  }
  if (hit && !state.selection.has(hit.id)) state.selection = new Set([hit.id]);
  if (hit || inBox(selectionBox(), p)) {
    gesture = { type: "select-move", start: p, ids: [...state.selection], moved: false, clicked: hit && hit.id };
    invalidate();
    return;
  }
  if (!e.shiftKey) state.selection = new Set();
  state.band = { x0: p.x, y0: p.y, x1: p.x, y1: p.y, add: e.shiftKey };
  gesture = { type: "select-band" };
  invalidate();
  }

  const MIN_BOX = 4;                       // наименьший размер рамки при масштабе, экранные пиксели
  function resizeMatrix(g, p, free) {
  const b = g.box, W = b.maxX - b.minX, H = b.maxY - b.minY, min = MIN_BOX / state.view.scale;
  let x0 = b.minX, y0 = b.minY, x1 = b.maxX, y1 = b.maxY;
  const h = g.handle;
  if (h.includes("w")) x0 = Math.min(p.x, x1 - min);
  if (h.includes("e")) x1 = Math.max(p.x, x0 + min);
  if (h.includes("n")) y0 = Math.min(p.y, y1 - min);
  if (h.includes("s")) y1 = Math.max(p.y, y0 + min);
  if (h.length === 2 && !free && W > 0 && H > 0) {   // угол — с сохранением пропорций (Shift — свободно)
    const k = Math.max((x1 - x0) / W, (y1 - y0) / H);
    if (h.includes("w")) x0 = x1 - W * k; else x1 = x0 + W * k;
    if (h.includes("n")) y0 = y1 - H * k; else y1 = y0 + H * k;
  }
  const sx = W > 0 ? Math.max(0.002, (x1 - x0) / W) : 1, sy = H > 0 ? Math.max(0.002, (y1 - y0) / H) : 1;
  return { sx, sy, tx: x0 - b.minX * sx, ty: y0 - b.minY * sy };
  }

  function selectMove(e) {
  const g = gesture;
  const p = toWorld(e.clientX, e.clientY);
  if (g.type === "select-band") {
    state.band.x1 = p.x; state.band.y1 = p.y;
    invalidate();
    return;
  }
  if (g.type === "select-move") {
    let dx = p.x - g.start.x, dy = p.y - g.start.y;
    if (!g.moved && Math.hypot(dx, dy) * state.view.scale < 3) return;
    g.moved = true;
    if (e.shiftKey) { if (Math.abs(dx) > Math.abs(dy)) dy = 0; else dx = 0; }   // Shift — строго по оси
    g.m = { sx: 1, sy: 1, tx: dx, ty: dy };
  } else if (g.type === "select-resize") {
    g.moved = true;
    g.m = resizeMatrix(g, p, e.shiftKey);
  } else {
    return;
  }
  state.preview = { ids: new Set(g.ids), ...g.m, waiting: new Set(),
    widthK: g.type === "select-resize" && state.scaleWidths ? widthFactor(g.m) : 0 };
  state.committedDirty = true;
  invalidate();
  }

  function selectUp(e, cancelled) {
  const g = gesture;
  gesture = null;
  if (g.type === "select-band") {
    const r = state.band;
    state.band = null;
    const box = { minX: Math.min(r.x0, r.x1), minY: Math.min(r.y0, r.y1), maxX: Math.max(r.x0, r.x1), maxY: Math.max(r.y0, r.y1) };
    if (!cancelled && (box.maxX - box.minX) * state.view.scale > 2) {
      for (const s of state.strokes) if (inBand(s, box)) state.selection.add(s.id);
    }
    invalidate();
    return;
  }
  if (g.type === "select-move" || g.type === "select-resize") {
    if (cancelled || !g.moved || !g.m) {
      state.preview = null;
      // Щелчок без сдвига по объекту из группы — выделить только его.
      if (!cancelled && g.type === "select-move" && g.clicked && !g.moved) state.selection = new Set([g.clicked]);
    } else if (g.m.sx === 1 && g.m.sy === 1 && g.m.tx === 0 && g.m.ty === 0) {
      state.preview = null;
    } else {
      const k = g.type === "select-resize" && state.scaleWidths ? widthFactor(g.m) : 1;
      transformObjects(g.ids, g.m, true, k !== 1 ? widthChanges(g.ids, k) : null);
    }
    state.committedDirty = true;
    invalidate();
  }
  }

  /* ------------------------------------------------------------ надписи */

  let editor = null;   // {ta, id, x, y, size, kx, color, opacity}

  function textDown(e) {
  const p = toWorld(e.clientX, e.clientY);
  const hit = objectAt(p);
  if (hit && hit.tool === "text") { editText(hit); return; }
  if (editor) { closeTextEditor(true); return; }   // щелчок мимо — закончить надпись
  openTextEditor({ x: p.x, y: p.y - textSize() * TEXT_LINE / 2, size: textSize(), color: state.color, opacity: state.opacity });
  }

  function editText(s) {
  const lines = s.text.split("\n");
  const size = (s.pts[3] - s.pts[1]) / (lines.length * TEXT_LINE);
  const kx = (s.pts[2] - s.pts[0]) / textWidth(lines, size);
  openTextEditor({ id: s.id, x: s.pts[0], y: s.pts[1], size, kx, text: s.text, color: s.color, opacity: s.opacity || 100 });
  }

  function openTextEditor(o) {
  closeTextEditor(true);
  const ta = el("textarea", { class: "board-text-editor", rows: 1, spellcheck: "false", "aria-label": "Надпись на доске",
    placeholder: "Текст" });
  ta.value = o.text || "";
  ta.maxLength = 2000;
  editor = { ...o, kx: o.kx || 1, ta };
  state.editing = o.id || null;
  ta.style.color = o.color;
  ta.style.opacity = String((o.opacity || 100) / 100);
  ta.addEventListener("input", placeEditor);
  ta.addEventListener("keydown", (e) => {
    e.stopPropagation();
    if (e.key === "Escape" || (e.key === "Enter" && (e.ctrlKey || e.metaKey))) { e.preventDefault(); closeTextEditor(true); }
  });
  ta.addEventListener("blur", () => { if (editor && editor.ta === ta) closeTextEditor(true); });
  stage.append(ta);
  state.committedDirty = true;
  invalidate();
  placeEditor();
  requestAnimationFrame(() => { ta.focus(); ta.setSelectionRange(ta.value.length, ta.value.length); });
  }

  function placeEditor() {
  if (!editor) return;
  const v = state.view, ta = editor.ta;
  const size = editor.size * v.scale;
  ta.style.font = textFont(size);
  ta.style.lineHeight = String(TEXT_LINE);
  ta.style.transform = `translate(${editor.x * v.scale + v.x}px, ${editor.y * v.scale + v.y}px) scaleX(${editor.kx})`;
  const lines = (ta.value || ta.placeholder).split("\n");
  ta.style.width = Math.ceil(textWidth(lines, size) + size * 0.6) + "px";
  ta.style.height = Math.ceil(lines.length * size * TEXT_LINE + 2) + "px";
  }

  function closeTextEditor(commit) {
  if (!editor) return;
  const ed = editor;
  editor = null;
  state.editing = null;
  ed.ta.remove();
  state.committedDirty = true;
  invalidate();
  if (!commit) return;
  const text = cleanText(ed.ta.value);
  if (ed.id) {
    const s = state.index.get(ed.id);
    if (!s || text === s.text) return;
    if (!text) { deleteObjects([ed.id]); return; }
    restyle([{ id: ed.id, text, pts: textBox(text, ed.size, s.pts[0], s.pts[1], ed.kx) }]);
    return;
  }
  if (!text || !online()) return;
  state.redo = [];
  commitMine({ id: randomKey(), tool: "text", color: ed.color, width: 1, opacity: ed.opacity,
    pts: textBox(text, ed.size, ed.x, ed.y), text });
  syncToolbar();
  }

  canvas.addEventListener("dblclick", (e) => {
  if (state.tool !== "select") return;
  const hit = objectAt(toWorld(e.clientX, e.clientY));
  if (hit && hit.tool === "text") { state.selection = new Set(); editText(hit); }
  });

  function strokePayload(s) {
  const p = { id: s.id, tool: s.tool, color: s.color, width: s.width, pts: s.pts };
  if (s.image) p.image = s.image;
  if (s.text != null) p.text = s.text;
  if (s.opacity && s.opacity !== 100) p.opacity = s.opacity;
  return p;
  }

  /* Штрих рисуется локально и уходит на сервер одним сообщением после отпускания. */
  function finishMine(cancelled) {
  const s = state.mine;
  state.mine = null;
  if (!s) return;
  const degenerate = s.pts.length >= 4 && s.tool !== "pen" && s.tool !== "eraser"
    && Math.hypot(s.pts[2] - s.pts[0], s.pts[3] - s.pts[1]) < 1;
  if (cancelled || degenerate) {
    invalidate();
    return;
  }
  state.redo = [];
  commitMine(strokePayload(s));
  syncToolbar();
  }

  function splitMine() {
  // Длинная линия делится на последовательные штрихи без разрыва.
  const s = state.mine;
  const lastX = s.pts[s.pts.length - 2], lastY = s.pts[s.pts.length - 1];
  state.redo = [];
  commitMine(strokePayload(s));
  state.mine = { ...s, id: randomKey(), pts: [lastX, lastY] };
  }

  function cancelMine() {
  if (!state.mine) return;
  state.mine = null;
  gesture = null;
  invalidate();
  }

  function sendCursor(e) {
  const p = toWorld(e.clientX, e.clientY);
  cursorPending = { t: "cursor", x: round1(p.x), y: round1(p.y) };
  const wait = CURSOR_MS - (performance.now() - lastCursorSent);
  if (wait <= 0) flushCursor();
  else if (!cursorTimer) cursorTimer = setTimeout(flushCursor, wait); // последняя позиция не теряется
  }

  function flushCursor() {
  clearTimeout(cursorTimer);
  cursorTimer = null;
  if (!cursorPending) return;
  lastCursorSent = performance.now();
  send(cursorPending);
  cursorPending = null;
  }

  /* Масштаб и панорама */
  function zoomAt(sx, sy, factor) {
  const r = canvas.getBoundingClientRect();
  const x = sx - r.left, y = sy - r.top;
  const scale = Math.min(8, Math.max(0.1, state.view.scale * factor));
  const k = scale / state.view.scale;
  state.view.x = x - (x - state.view.x) * k;
  state.view.y = y - (y - state.view.y) * k;
  state.view.scale = scale;
  state.committedDirty = true;
  invalidate();
  }

  stage.addEventListener("wheel", (e) => {
  e.preventDefault();
  if (e.ctrlKey || e.metaKey) {
    zoomAt(e.clientX, e.clientY, Math.exp(-e.deltaY * (e.deltaMode === 1 ? 0.05 : 0.0025)));
  } else {
    const k = e.deltaMode === 1 ? 16 : 1;
    state.view.x -= (e.shiftKey ? e.deltaY : e.deltaX) * k;
    state.view.y -= (e.shiftKey ? 0 : e.deltaY) * k;
    state.committedDirty = true;
    invalidate();
  }
  }, { passive: false });

  function zoomCenter(factor) {
  const r = canvas.getBoundingClientRect();
  zoomAt(r.left + r.width / 2, r.top + r.height / 2, factor);
  }

  function resetView() {
  const r = canvas.getBoundingClientRect();
  state.view = { x: r.width / 2, y: r.height / 2, scale: 1 };
  state.committedDirty = true;
  invalidate();
  }

  function bounds(list) {
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  for (const s of list) {
    if (s.tool === "eraser") continue;
    const pad = s.width / 2;
    for (let i = 0; i < s.pts.length; i += 2) {
      minX = Math.min(minX, s.pts[i] - pad); maxX = Math.max(maxX, s.pts[i] + pad);
      minY = Math.min(minY, s.pts[i + 1] - pad); maxY = Math.max(maxY, s.pts[i + 1] + pad);
    }
  }
  return minX === Infinity ? null : { minX, minY, maxX, maxY };
  }

  function fitToContent() {
  const b = bounds(state.strokes);
  if (!b) { resetView(); return; }
  const r = canvas.getBoundingClientRect();
  const margin = 48;
  // Вертикальная панель инструментов слева (на телефоне — снизу) не должна закрывать рисунок.
  const t = toolbar.getBoundingClientRect();
  const left = t.height > t.width ? Math.max(margin, t.right - r.left + 16) : margin;
  const bottom = t.width >= t.height ? Math.max(margin, r.bottom - t.top + 16) : margin;
  const w = r.width - left - margin, h = r.height - margin - bottom;
  const scale = Math.min(2, Math.max(0.1, Math.min(w / Math.max(1, b.maxX - b.minX), h / Math.max(1, b.maxY - b.minY))));
  state.view = { scale, x: left + w / 2 - ((b.minX + b.maxX) / 2) * scale,
    y: margin + h / 2 - ((b.minY + b.maxY) / 2) * scale };
  state.committedDirty = true;
  invalidate();
  }

  $("zoom-value").addEventListener("click", resetView);
  $("zoombar").prepend(ibtn({ icon: "zoomout", tip: "Уменьшить (−)", onclick: () => zoomCenter(1 / 1.25) }));
  $("zoombar").append(ibtn({ icon: "zoomin", tip: "Увеличить (+)", onclick: () => zoomCenter(1.25) }));

  /* Клавиатура */
  // Страница доски живёт в keep-alive: пока доска не на экране (DOM отсоединён),
  // её горячие клавиши и щелчки не должны действовать на других страницах.
  const onScreen = () => opts.root.isConnected;
  listen(document, "keydown", (e) => {
  if (!onScreen()) return;
  // Ползунок текст не принимает: горячие клавиши доски работают и после него (стрелки остаются ползунку).
  const slider = e.target instanceof HTMLInputElement && e.target.type === "range";
  const typing = !slider && e.target instanceof Element && e.target.closest("input, textarea, dialog[open]");
  if (typing || (slider && e.key.startsWith("Arrow"))) return;
  const mod = e.ctrlKey || e.metaKey;
  const k = e.key.toLowerCase();
  if (mod && (k === "z" || k === "я")) { e.preventDefault(); (e.shiftKey ? redo : undo)(); return; }
  if (mod && (k === "y" || k === "н")) { e.preventDefault(); redo(); return; }
  if (mod && (k === "a" || k === "ф" || e.code === "KeyA")) {
    e.preventDefault();
    if (viewOnly()) return;
    setTool("select");
    state.selection = new Set(state.strokes.map((s) => s.id));
    invalidate();
    return;
  }
  if (mod && (k === "d" || k === "в" || e.code === "KeyD")) {
    if (state.tool === "select" && state.selection.size) { e.preventDefault(); duplicateSelection(); }
    return;
  }
  if (mod) return;
  if (state.tool === "select" && state.selection.size) {
    if (e.key === "Delete" || e.key === "Backspace") { e.preventDefault(); deleteObjects([...state.selection]); return; }
    if (e.key === "Escape") { clearSelection(); return; }
    const step = (e.shiftKey ? 10 : 1);
    const arrow = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[e.key];
    if (arrow) {
      e.preventDefault();
      transformObjects([...state.selection], { sx: 1, sy: 1, tx: arrow[0], ty: arrow[1] });
      return;
    }
  }
  if (e.code === "Space") { if (!spaceDown) { spaceDown = true; stage.classList.add("space"); } e.preventDefault(); return; }
  const tool = TOOLS.find((t) => t.key === e.key.toLowerCase() || ("Key" + t.key.toUpperCase()) === e.code);
  if (tool) { setTool(tool.id); return; }
  if (e.key === "+" || e.key === "=") zoomCenter(1.25);
  else if (e.key === "-" || e.key === "_") zoomCenter(1 / 1.25);
  else if (e.key === "0") resetView();
  else if (e.key === "[" || e.code === "BracketLeft") setWidth(Math.min(state.width - 1, state.width / 1.25));
  else if (e.key === "]" || e.code === "BracketRight") setWidth(Math.max(state.width + 1, state.width * 1.25));
  else if (e.code === "KeyF") fitToContent();
  });
  listen(document, "keyup", (e) => {
  if (!onScreen()) return;
  if (e.code === "Space") { spaceDown = false; stage.classList.remove("space"); }
  });

  /* ------------------------------------------------------------ экспорт и диалоги */

  async function exportPng() {
  const b = bounds(state.strokes);
  if (!b) { toast("Доска пуста"); return; }
  await Promise.all(state.strokes.filter((s) => s.image).map((s) => picture(s.image).ready));
  const pad = 32;
  const w = b.maxX - b.minX + pad * 2, h = b.maxY - b.minY + pad * 2;
  const k = Math.min(2, 8192 / w, 8192 / h);
  const ink = document.createElement("canvas");
  ink.width = Math.ceil(w * k); ink.height = Math.ceil(h * k);
  const ictx = ink.getContext("2d");
  ictx.setTransform(k, 0, 0, k, (pad - b.minX) * k, (pad - b.minY) * k);
  for (const s of state.strokes) drawStroke(ictx, s);
  const out = document.createElement("canvas");
  out.width = ink.width; out.height = ink.height;
  const octx = out.getContext("2d");
  octx.fillStyle = PAPER;
  octx.fillRect(0, 0, out.width, out.height);
  octx.drawImage(ink, 0, 0);
  out.toBlob((blob) => {
    if (!blob) { toast("Не удалось сохранить изображение", "error"); return; }
    saveBlob(blob, safeFileName($("board-title").textContent) + ".png");
  }, "image/png");
  }

  /* Меню «Файл»: выгрузка и загрузка доски */
  const fileBtn = $("file-btn");
  const fileMenu = $("file-menu");

  function setMenu(open) {
  fileMenu.hidden = !open;
  fileBtn.setAttribute("aria-expanded", String(open));
  fileBtn.classList.toggle("on", open);
  if (open) fileMenu.querySelector("button").focus();
  }
  fileBtn.addEventListener("click", () => setMenu(fileMenu.hidden));
  listen(document, "pointerdown", (e) => {
  if (!onScreen()) return;
  if (!fileMenu.hidden && !(e.target instanceof Element && e.target.closest(".menu-wrap"))) setMenu(false);
  });
  fileMenu.addEventListener("keydown", (e) => {
  const items = [...fileMenu.querySelectorAll("button")];
  const i = items.indexOf(document.activeElement);
  if (e.key === "Escape") { setMenu(false); fileBtn.focus(); }
  else if (e.key === "ArrowDown") { e.preventDefault(); items[(i + 1) % items.length].focus(); }
  else if (e.key === "ArrowUp") { e.preventDefault(); items[(i - 1 + items.length) % items.length].focus(); }
  });

  $("menu-png").addEventListener("click", () => { setMenu(false); exportPng(); });

  $("menu-export").addEventListener("click", async () => {
  setMenu(false);
  try {
    if (!state.ready) throw new Error("Нет связи: дождитесь подключения");
    const title = $("board-title").textContent;
    const strokes = state.strokes.map((s) => {
      const { id, ...out } = strokePayload(s);
      return out;
    });
    // Картинки — внутри файла (data:URL): файл переносится на другую доску целиком.
    const images = {};
    for (const key of new Set(strokes.filter((s) => s.image).map((s) => s.image))) {
      images[key] = await blobDataUrl(await host.loadImage(BOARD_ID, key));
    }
    const data = { format: "doska", version: 1, title, exported_at: new Date().toISOString(), strokes,
      ...(Object.keys(images).length ? { images } : {}) };
    saveBlob(new Blob([boardFileText(data)], { type: "application/json" }), safeFileName(data.title) + ".doska.json");
    toast(`Выгружено: ${data.strokes.length} ${strokesWord(data.strokes.length)}`, "ok");
  } catch (err) {
    toast(err.message === "Failed to fetch" ? "Сервер недоступен" : err.message, "error");
  }
  });

  $("menu-import").addEventListener("click", () => { setMenu(false); if (!viewOnly()) $("import-file").click(); });

  $("import-file").addEventListener("change", async (e) => {
  const file = e.target.files[0];
  e.target.value = "";
  let data;
  try { data = await readBoardFile(file); } catch (err) { toast(err.message, "error"); return; }
  const n = data.strokes.length;
  $("import-summary").textContent = `${data.title ? "«" + data.title + "»" : file.name}: ${n} ${strokesWord(n)}. ` +
    "Добавить к текущему рисунку или заменить его?";
  const dlg = $("import-dialog");
  dlg.returnValue = "";
  dlg.showModal();
  dlg.addEventListener("close", async () => {
    const mode = dlg.returnValue;
    if (mode !== "append" && mode !== "replace") return;
    state.importing = true;
    try {
      const result = await importBoard(BOARD_ID, data, mode, state.code);
      toast(`Загружено: ${result.imported} ${strokesWord(result.imported)}`, "ok");
      if (state.ready) fitToContent();
      else toast("Нет связи: рисунок появится после переподключения");
    } catch (err) {
      toast(err.message === "Failed to fetch" ? "Сервер недоступен" : err.message, "error");
    } finally {
      state.importing = false;
    }
  }, { once: true });
  });

  function applyImport(msg) {
  if (msg.replace) {
    state.strokes = [];
    state.index.clear();
    state.pending.clear();
    state.history = [];
    state.redo = [];
    state.selection = new Set();
    state.committedDirty = true;
  }
  for (const s of msg.strokes) addStroke(s);
  invalidate();
  syncToolbar();
  scheduleMeters();
  if (!state.importing) toast(`${msg.by} ${msg.replace ? "заменил доску" : "добавил рисунок"} из файла`);
  }

  /* ------------------------------------------------------------ чат */

  const chat = $("chat");
  const chatList = $("chat-list");
  const chatInput = $("chat-input");
  const chatBtn = $("chat-btn");
  let lastChat = null;

  function timeOf(iso) {
  try { return new Date(iso).toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" }); } catch { return ""; }
  }

  function isMine(m) { return Boolean(state.me && m.tag === state.me.tag); }

  function chatNode(m, prev) {
  const mine = isMine(m);
  // Подряд идущие сообщения одного автора в пределах 3 минут — без повторной подписи.
  const grouped = prev && prev.tag === m.tag && prev.name === m.name && Date.parse(m.at) - Date.parse(prev.at) < 180000;
  const node = el("div", { class: "msg" + (mine ? " mine" : "") + (grouped ? " grouped" : "") },
    grouped ? null : el("div", { class: "msg-head" },
      el("span", { class: "msg-name", text: mine ? "Вы" : m.name }),
      el("time", { class: "msg-time", datetime: m.at, text: timeOf(m.at) })),
    el("div", { class: "msg-text", text: m.text }));
  node.style.setProperty("--peer", m.color);
  return node;
  }

  function nearBottom() { return chatList.scrollHeight - chatList.scrollTop - chatList.clientHeight < 48; }

  function appendChat(m, count = true) {
  if (state.chatIds.has(m.id)) return;
  state.chatIds.add(m.id);
  const stick = nearBottom() || isMine(m);
  chatList.append(chatNode(m, lastChat));
  lastChat = m;
  $("chat-empty").hidden = true;
  if (count) renderChatMeter();
  if (stick) chatList.scrollTop = chatList.scrollHeight;
  if (count && !isMine(m) && chat.hidden) {
    state.unread += 1;
    syncChatBadge();
    toast(`${m.name}: ${m.text.length > 80 ? m.text.slice(0, 80) + "…" : m.text}`);
  }
  }

  function renderChatMeter() {
  const keep = state.limits.chatKeep;
  if (!keep) return;
  const n = state.chatIds.size;
  const meter = $("chat-meter");
  meter.hidden = false;
  meter.textContent = `${Math.min(n, keep)}/${keep}`;
  meter.dataset.level = n >= keep ? "amber" : "ok";
  meter.dataset.tip = n >= keep ? `История заполнена: хранятся последние ${keep} сообщений, старые удаляются`
    : `В истории хранятся последние ${keep} сообщений`;
  }

  function renderInputCounter() {
  const max = state.limits.chatMaxChars || 1000;
  const n = chatInput.value.length;
  const counter = $("chat-count");
  counter.hidden = n < max * 0.8;
  counter.textContent = `${n}/${max}`;
  counter.dataset.level = n >= max ? "red" : "amber";
  }

  function renderChat(list) {
  state.chatIds.clear();
  lastChat = null;
  chatList.replaceChildren();
  for (const m of list) appendChat(m, false);
  $("chat-empty").hidden = list.length > 0;
  renderChatMeter();
  chatList.scrollTop = chatList.scrollHeight;
  }

  function syncChatBadge() {
  const badge = $("chat-badge");
  badge.hidden = state.unread === 0;
  badge.textContent = state.unread > 99 ? "99+" : String(state.unread);
  chatBtn.setAttribute("aria-label", state.unread ? `Чат, непрочитанных: ${state.unread}` : "Чат");
  }

  function setChat(open) {
  chat.hidden = !open;
  opts.root.classList.toggle("chat-open", open);
  chatBtn.classList.toggle("on", open);
  chatBtn.setAttribute("aria-expanded", String(open));
  store.set("chatOpen", open);
  if (open) {
    state.unread = 0;
    syncChatBadge();
    chatList.scrollTop = chatList.scrollHeight;
    if (window.matchMedia("(hover: hover)").matches) chatInput.focus();
  }
  }

  function growInput() {
  chatInput.style.height = "auto";
  chatInput.style.height = Math.min(chatInput.scrollHeight, 132) + "px";
  }

  function sendChat() {
  const text = chatInput.value.trim();
  if (!text) return;
  if (!state.ready) { toast("Нет связи: сообщение не отправлено", "error"); return; }
  send({ t: "chat", text });
  chatInput.value = "";
  growInput();
  renderInputCounter();
  }

  chatBtn.prepend(icon("chat"));
  chatBtn.addEventListener("click", () => setChat(chat.hidden));
  $("chat-close-slot").replaceWith(ibtn({ icon: "x", tip: "Закрыть чат", tipPos: "left",
  onclick: () => { setChat(false); chatBtn.focus(); } }));
  const sendBtn = ibtn({ icon: "send", tip: "Отправить", tipPos: "left" });
  sendBtn.type = "submit";
  sendBtn.classList.add("chat-send");
  $("chat-send-slot").replaceWith(sendBtn);
  $("chat-form").addEventListener("submit", (e) => { e.preventDefault(); sendChat(); chatInput.focus(); });
  chatInput.addEventListener("input", () => { growInput(); renderInputCounter(); });
  chatInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); sendChat(); }
  else if (e.key === "Escape") { setChat(false); chatBtn.focus(); }
  });

  function askClear() {
  if (viewOnly()) return;
  if (!state.strokes.length) { toast("Доска уже пуста"); return; }
  const dlg = $("clear-dialog");
  dlg.returnValue = "";
  dlg.showModal();
  dlg.addEventListener("close", () => { if (dlg.returnValue === "clear") send({ t: "clear" }); }, { once: true });
  }

  /* Диалог входа: имя и код. При переименовании поле кода скрыто. */
  function askJoin(error = "", wait = 0, needCode = false) {
  const dlg = $("name-dialog");
  const joining = !state.me;
  askJoin.needCode = joining && needCode;
  $("name-dialog-title").textContent = joining ? "Вход на доску" : "Как вас подписать?";
  $("code-field").hidden = !joining || !needCode;
  $("name-input").value = store.get("name", "") || "";
  $("code-input").value = joining ? (state.code || "") : "";
  $("code-input").required = joining && needCode;
  const err = $("join-error");
  err.textContent = error;
  err.hidden = !error;
  const submit = $("join-submit");
  submit.textContent = joining ? "Войти" : "Сохранить";
  clearInterval(askJoin.timer);
  submit.disabled = false;
  if (wait > 0) {                 // блокировка после неверных кодов: обратный отсчёт
    let left = wait;
    submit.disabled = true;
    const tick = () => {
      err.textContent = `Слишком много неверных кодов. Повторите через ${left} с`;
      if (left-- <= 0) { clearInterval(askJoin.timer); submit.disabled = false; err.textContent = "Можно повторить вход"; }
    };
    tick();
    askJoin.timer = every(tick, 1000);
  }
  if (!dlg.open) dlg.showModal();
  (joining && needCode && store.get("name") ? $("code-input") : $("name-input")).focus();
  }
  const askName = () => askJoin();

  $("name-form").addEventListener("submit", (e) => {
  const name = $("name-input").value.trim().slice(0, 32) || "Гость";
  store.set("name", name);
  if (state.me) return;
  const code = $("code-input").value.trim();
  if (askJoin.needCode && !code) { e.preventDefault(); $("code-input").focus(); return; }
  if (askJoin.needCode) state.code = code;
  attempt = 0;
  connect();
  });
  $("name-dialog").addEventListener("cancel", (e) => { if (!state.me) e.preventDefault(); });

  function renderInvite() {
  $("invite-site").value = location.origin + "/boards";
  $("invite-code").value = state.code || "";
  $("invite-unknown").hidden = Boolean(state.code);
  $("invite-copy").disabled = !state.code;
  }
  $("invite-btn").addEventListener("click", () => {
  if (!isCreator()) return;
  renderInvite();
  $("new-code-input").value = "";
  $("invite-dialog").showModal();
  });
  $("invite-copy").addEventListener("click", async () => {
  const title = $("board-title").textContent;
  const ok = await copyText(`Доска «${title}»: откройте ${location.origin}/boards и введите код ${state.code}`);
  toast(ok ? "Приглашение скопировано" : "Скопируйте код вручную", ok ? "ok" : "error");
  if (ok) $("invite-dialog").close();
  });
  $("change-code").addEventListener("click", () => {
  const code = $("new-code-input").value.trim();
  send({ t: "setcode", code: code || null });
  });
  $("new-code-input").addEventListener("keydown", (e) => {
  if (e.key === "Enter") { e.preventDefault(); $("change-code").click(); }
  });

  /* ------------------------------------------------------------ сеть */

  let ws = null;
  let attempt = 0;
  let pingTimer = null;
  let reconnectTimer = null;
  let fatal = false;
  let tokenRefreshed = false;

  function setStatus(text, kind) {
  const s = $("status");
  s.textContent = text;
  s.className = "pill pill-" + kind;
  }

  function send(message) {
  if (ws && ws.readyState === WebSocket.OPEN && state.ready) ws.send(JSON.stringify(message));
  }

  function connect() {
  if (fatal || (ws && ws.readyState <= WebSocket.OPEN)) return;
  clearTimeout(reconnectTimer);
  setStatus(attempt ? "Переподключение…" : "Подключение…", "amber");
  const proto = location.protocol === "https:" ? "wss:" : "ws:";
  const socket = new WebSocket(`${proto}//${location.host}/api/v1/boards/${encodeURIComponent(BOARD_ID)}/ws`);
  ws = socket;
  socket.addEventListener("open", async () => {
    // Токен платформы — первым сообщением, не в адресе: сервер берёт имя и права из учётной записи.
    const token = await host.token({ forceRefresh: tokenRefreshed });
    if (socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify({ t: "hello", token: token || "", code: state.code }));
  });
  socket.addEventListener("message", (e) => {
    let msg;
    try { msg = JSON.parse(e.data); } catch { return; }
    handle(msg);
  });
  socket.addEventListener("close", (e) => {
    if (ws !== socket) return;
    state.ready = false;
    clearInterval(pingTimer);
    cancelMine();
    for (const peer of state.peers.values()) peer.node && peer.node.remove();
    state.peers.clear();
    renderPeers();
    invalidate();
    if (e.code === 4404) return showMessage("Доска не найдена", "Ссылка неверна, или на доску давно не заходили и она удалена.");
    if (e.code === 4410) {
      forgetCode(BOARD_ID);
      return showMessage("Вы исключены из доски", "Создатель доски исключил вас. Войти снова нельзя.");
    }
    if (e.code === 4401 || e.code === 4408) {
      setStatus("Нужен код", "amber");
      const tried = Boolean(state.code);
      if (e.code === 4401) { forgetCode(BOARD_ID); state.code = ""; }
      const wait = e.code === 4408 ? Number((e.reason || "").split(":")[1]) || 60 : 0;
      state.me = null;
      return askJoin(e.code === 4401 ? (tried ? "Неверный код: возможно, создатель его сменил" : "Введите код доски") : "",
        wait, true);
    }
    if (e.code === 4403 && e.reason === "login required" && !tokenRefreshed) {
      tokenRefreshed = true;           // сессия могла истечь: один повтор с обновлённым токеном
      return connect();
    }
    if (e.code === 4403 && e.reason === "lesson only") {
      return showMessage("Доска урока", "В эту доску входят только репетитор урока и записанные на урок ученики.");
    }
    if (e.code === 4403) return showMessage("Доступ запрещён", "Войдите в учётную запись заново и откройте доску ещё раз.");
    const delay = e.code === 4429 ? 10000 : Math.min(10000, 500 * 2 ** attempt) + Math.random() * 400;
    if (e.code === 4429) toast("На доске слишком много участников, повторим позже", "error");
    if (e.code === 1008 && e.reason === "rate limit") toast("Слишком частые сообщения, соединение сброшено", "error");
    attempt += 1;
    setStatus("Нет связи", "red");
    reconnectTimer = setTimeout(connect, delay);
  });
  }

  function showMessage(title, text) {
  fatal = true;
  setStatus("Отключено", "gray");
  $("board-message-title").textContent = title;
  $("board-message-text").textContent = text;
  $("board-message").hidden = false;
  toolbar.hidden = true;
  }

  function handle(msg) {
  if (msg.t === "init") return onInit(msg);
  if (!state.ready) return;   // до снимка доски события уже учтены в нём
  switch (msg.t) {
    case "join":
      state.peers.set(msg.peer.id, { name: msg.peer.name, tag: msg.peer.tag, color: msg.peer.color, creator: msg.peer.creator,
        readonly: Boolean(msg.peer.readonly), cursor: null });
      renderPeers();
      refreshMembers();
      toast(`${msg.peer.name} подключился`);
      break;
    case "leave": {
      const peer = state.peers.get(msg.id);
      if (peer && peer.node) peer.node.remove();
      state.peers.delete(msg.id);
      renderPeers();
      refreshMembers();
      invalidate();
      break;
    }
    case "peer": {
      const peer = state.peers.get(msg.peer.id);
      if (peer) { peer.name = msg.peer.name; if (peer.node) peerCursorNode(peer); renderPeers(); }
      break;
    }
    case "cursors":
      for (const [id, x, y] of msg.c) {
        const peer = state.peers.get(id);
        if (peer) peer.cursor = x === null ? null : { x, y };
      }
      invalidate();
      break;
    case "stroke": {
      state.pending.delete(msg.stroke.id);
      const known = state.index.get(msg.stroke.id);
      if (known) { Object.assign(known, msg.stroke); state.committedDirty = true; }  // версия сервера — главная
      else addStroke(msg.stroke);
      invalidate();
      break;
    }
    case "remove":
      removeStroke(msg.id);
      pruneSelection();
      syncToolbar();
      break;
    case "transform":
      applyTransform(msg);
      break;
    case "style":
      applyStyle(msg.items);
      break;
    case "delete":
      removeMany(msg.ids);
      syncToolbar();
      break;
    case "order":
      if (msg.to === "restore") restoreOrder(msg.ids, msg.after || []);
      else applyOrder(msg.ids, msg.to === "front");
      break;
    case "readonly": {
      for (const id of msg.ids) {
        if (state.me && id === state.me.id) { state.me.readonly = msg.on; applyReadonly(viewOnlyPeer(state.me)); }
        const p = state.peers.get(id);
        if (p) p.readonly = msg.on;
      }
      const name = msg.name || "";
      if (isCreator() && name) toast(msg.on ? `«${name}» теперь только смотрит` : `«${name}» снова может рисовать`, "ok");
      if (state.members) {
        const m = state.members.find((x) => x.tag === msg.tag);
        if (m) { m.readonly = msg.on; renderMembers(); }
      }
      renderPeers();
      break;
    }
    case "mode": {
      state.lock = Boolean(msg.lock);
      state.newReadonly = Boolean(msg.newReadonly);
      const wasReadonly = state.readonly;
      if (state.me) applyReadonly(viewOnlyPeer(state.me), msg.lockChanged);
      if (msg.lockChanged && isCreator()) {
        toast(state.lock ? "Теперь доску редактируете только вы" : "Участники снова рисуют по своим правам", "ok");
      } else if (msg.lockChanged && wasReadonly !== state.readonly) {
        toast(state.readonly ? "Сейчас доску редактирует только её создатель: можно смотреть и масштабировать"
          : "Создатель доски снова разрешил рисовать", state.readonly ? "" : "ok");
      } else if (msg.lockChanged && state.lock) {
        toast("Сейчас доску редактирует только её создатель");
      }
      if ($("members-dialog").open) renderMembers();
      renderPeers();
      break;
    }
    case "members":
      state.members = msg.items || [];
      if ($("members-dialog").open) renderMembers();
      break;
    case "reject":
      state.pending.delete(msg.id);
      removeStroke(msg.id);
      pruneSelection();
      toast(msg.message || "Штрих не сохранён", "error");
      syncToolbar();
      break;
    case "clear":
      clearStrokes();
      if (msg.from !== (state.me && state.me.id)) toast(`${msg.by} очистил доску`);
      break;
    case "chat":
      appendChat(msg.message);
      markChanged();
      break;
    case "code":
      if (!msg.code) {  // доска урока: кода нет, исключённый просто больше не войдёт
        if (msg.kicked) toast(`Участник «${msg.kicked}» исключён`, "ok");
        break;
      }
      state.code = msg.code;
      rememberCode(BOARD_ID, msg.code);
      $("new-code-input").value = "";
      renderInvite();
      toast(msg.kicked ? `Участник «${msg.kicked}» исключён. Новый код: ${msg.code}` : `Код доски изменён: ${msg.code}`, "ok");
      break;
    case "kicked":
      if (!isCreator()) toast(`Участник «${msg.name}» исключён создателем доски`);  // создателю — своё уведомление
      break;
    case "saved":
      state.savedAt = msg.at;
      state.unsaved = false;
      renderSaved();
      break;
    case "import":
      applyImport(msg);
      break;
    case "error":
      if (msg.op && state.preview) { state.preview = null; state.committedDirty = true; invalidate(); }
      toast(msg.message || "Ошибка", "error");
      break;
  }
  }

  function onInit(msg) {
  const firstLoad = !state.me;
  state.me = msg.you;
  state.ready = true;
  attempt = 0;
  tokenRefreshed = false;
  document.title = (msg.board.title || "Без названия") + " · Доска · SHAD";
  $("board-title").textContent = msg.board.title || "Без названия";
  rememberBoard(msg.board);

  // Картинки, которые не удалось скачать (обрыв связи), загрузятся заново.
  for (const [key, rec] of pictures) if (rec.status === "error") pictures.delete(key);
  // Снимок сервера — источник истины; неподтверждённые свои штрихи отправляем повторно.
  const unsent = [...state.pending.values()];
  state.strokes = [];
  state.index.clear();
  state.pending.clear();
  for (const s of msg.strokes) { state.strokes.push(s); state.index.set(s.id, s); }
  for (const s of unsent) if (!state.index.has(s.id)) { addStroke(s); state.pending.set(s.id, s); send({ t: "stroke", stroke: s }); }
  if (firstLoad) state.history = msg.strokes.filter((s) => s.by === state.me.tag).map((s) => ({ k: "add", ids: [s.id] }));
  state.preview = null;          // неподтверждённые правки после обрыва связи не применены
  pruneSelection();
  state.limits = msg.limits || {};
  state.savedAt = msg.savedAt;
  state.unsaved = false;
  rememberCode(BOARD_ID, state.code);
  if ($("name-dialog").open) $("name-dialog").close();
  state.lessonBoard = Boolean(msg.board.lesson);
  // Приглашает только создатель; у доски урока кода нет — участники входят из урока.
  $("invite-btn").hidden = !state.me.creator || state.lessonBoard;
  $("members-btn").hidden = !state.me.creator;
  state.lock = Boolean(msg.mode && msg.mode.lock);
  state.newReadonly = Boolean(msg.mode && msg.mode.newReadonly);
  if ($("members-dialog").open) { if (state.me.creator) send({ t: "members" }); else $("members-dialog").close(); }

  renderChat(msg.chat || []);

  state.peers.clear();
  $("cursors").replaceChildren();
  for (const p of msg.peers) state.peers.set(p.id, { name: p.name, tag: p.tag, color: p.color, creator: p.creator,
    readonly: Boolean(p.readonly), cursor: null });
  state.committedDirty = true;
  renderPeers();
  applyReadonly(viewOnlyPeer(state.me));   // запрет мог измениться, пока связи не было
  setStatus("В сети", "green");
  renderMeters();
  renderSaved();
  if (firstLoad) fitToContent(); else invalidate();
  if (firstLoad && !state.lessonBoard && sessionStorage.getItem("doska.created") === BOARD_ID) {
    sessionStorage.removeItem("doska.created");   // создатель сразу видит ссылку и код для приглашения
    $("invite-btn").click();
  }
  clearInterval(pingTimer);
  pingTimer = every(() => send({ t: "ping" }), 25000); // держит соединение через прокси
  }

  /* ------------------------------------------------------------ старт */

  (function start() {
  $("bar-actions").append(themeButton());
  $("bar-actions").prepend(backLink());
  fileBtn.append(icon("file"));
  $("invite-btn").prepend(icon("users"));
  $("invite-btn").hidden = true;
  $("members-btn").append(icon("shield"));
  $("members-btn").addEventListener("click", openMembers);
  $("mode-lock").addEventListener("change", (e) => { setMode({ lock: e.target.checked }); e.target.checked = state.lock; });
  $("mode-new-readonly").addEventListener("change", (e) => { setMode({ newReadonly: e.target.checked }); e.target.checked = state.newReadonly; });
  every(renderSaved, 30000);
  if (store.get("chatOpen", false)) setChat(true);
  buildToolbar();
  resizeObserver = new ResizeObserver(resize);
  resizeObserver.observe(stage);
  resizeObserver.observe(toolbar);   // высота панели задаёт отступ блока масштаба на телефоне
  resize();
  resetView();
  if (!/^[A-Za-z0-9_-]{16,40}$/.test(BOARD_ID)) { showMessage("Неверная ссылка", "Проверьте ссылку или создайте новую доску."); return; }
  listen(window, "online", () => { if (!state.ready) { attempt = 0; connect(); } });
  listen(document, "visibilitychange", () => { if (!document.hidden && !state.ready && !fatal) { attempt = 0; connect(); } });
  state.code = knownCode(BOARD_ID);
  // Создатель и участник, уже входивший с этого устройства, входят без кода.
  connect();
  })();


  return function destroy() {
    fatal = true;
    clearTimeout(reconnectTimer);
    clearInterval(pingTimer);
    clearInterval(askJoin.timer);
    resizeObserver?.disconnect();
    for (const stop of cleanups.splice(0)) stop();
    if (ws) { const socket = ws; ws = null; try { socket.close(1000, "leave"); } catch { /* закрыт */ } }
    portalNode?.remove();
  };
}

/* Код, по которому участник нашёл доску: отправляется при первом подключении. */
export function rememberBoardCode(boardId, code) {
  rememberCode(boardId, code);
}

/* Видимость всплывающих сообщений доски: прячутся, пока доска не на экране (keep-alive). */
export function setBoardPortalVisible(visible) {
  if (portalNode) portalNode.hidden = !visible;
}
