// Кухонный ассистент: интерфейс в виде чата.
// Нечёткий вывод считает сервер. Страница показывает его рекомендацию внизу:
// рекомендованный способ большой кнопкой справа, два других маленькими иконками слева.

const params = new URLSearchParams(location.search);
const HOUR = params.get("hour");               // ?hour=23 подменяет время для демонстрации

// ---------- иконки (контурные, в стиле Tabler) ----------
const svg = (d) => `<svg viewBox="0 0 24 24" aria-hidden="true">${d}</svg>`;
const ICON = {
  keyboard: svg('<rect x="2" y="6" width="20" height="12" rx="2"/><path d="M6 10h0M10 10h0M14 10h0M18 10h0M6 14h0M18 14h0M10 14h4"/>'),
  mic: svg('<rect x="9" y="2" width="6" height="11" rx="3"/><path d="M5 10a7 7 0 0 0 14 0M12 17v4M8 21h8"/>'),
  camera: svg('<path d="M5 7h2l2-3h6l2 3h2a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2Z"/><circle cx="12" cy="13" r="3.5"/>'),
  text: svg('<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8Z"/><path d="M14 3v5h5M9 13h6M9 17h6"/>'),
  speech: svg('<path d="M4 9v6h4l5 4V5L8 9Z"/><path d="M16 9a4 4 0 0 1 0 6M18.5 6.5a8 8 0 0 1 0 11"/>'),
  image: svg('<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="2"/><path d="m21 16-5-5-9 9"/>'),
  send: svg('<path d="M4 12 20 4l-6 16-3-7Z"/><path d="m11 13 9-9"/>'),
  trash: svg('<path d="M4 7h16M10 11v6M14 11v6M5 7l1 12a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2l1-12M9 7V4h6v3"/>'),
};

const INPUT_INFO = {
  text:  { icon: ICON.keyboard, label: "Текст",  title: "Текстом" },
  voice: { icon: ICON.mic,      label: "Голос",  title: "Голосом", big: "Нажмите и говорите" },
  photo: { icon: ICON.camera,   label: "Фото",   title: "Фото",    big: "Загрузите фотографию продуктов", hint: "или вставьте Ctrl+V, или перетащите сюда" },
};
const OUTPUT_INFO = {
  text:   { icon: ICON.text,   label: "Текстом",     big: "Показать текстом" },
  speech: { icon: ICON.speech, label: "Озвучить",    big: "Озвучить ответ" },
  image:  { icon: ICON.image,  label: "С картинкой", big: "Показать с картинкой" },
};
const WELCOME = "Привет! Расскажите, что хотите приготовить, или покажите фотографию с продуктами, которые у вас есть!";
const NEW_CHAT_TITLE = "Новый чат";
const FONT_SCALE = { "обычный": 1, "крупный": 1.2, "очень крупный": 1.4 };

const PROFILE_FIELDS = [
  { name: "experience", legend: "Опыт в готовке",
    options: [["новичок", "Новичок"], ["любитель", "Любитель"], ["опытный", "Опытный"]] },
  { name: "preferred_input", legend: "Как удобнее задавать вопросы",
    options: [["voice", "Голосом"], ["text", "Текстом"], ["photo", "Фото продуктов"]] },
  { name: "preferred_output", legend: "Как удобнее получать ответы",
    options: [["text", "Текстом"], ["speech", "Озвучкой"], ["image", "С картинкой"]] },
  { name: "font_size", legend: "Размер шрифта",
    options: [["обычный", "Обычный"], ["крупный", "Крупный"], ["очень крупный", "Очень крупный"]] },
];

// состояние текущего запроса
const S = {
  profile: null,
  chatId: null,        // открытый чат
  chats: [],
  phase: "input",      // input | dish | output | busy
  inputRec: null,      // результат системы 1 (способ ввода)
  chosenInput: null,   // что выбрал пользователь (по умолчанию рекомендованный)
  query: "",
  confidence: null,
  outputRec: null,     // результат системы 2 (способ вывода)
  outputMethod: null,
  dish: null,          // выбранный вариант блюда (если предлагались варианты)
  pendingPhoto: null,  // прикреплённое фото, к которому можно дописать пожелание
  answer: null,
  finished: false,
  userBubble: null,
  cancelBtn: null,     // кнопка «отменить запрос» под распознанным голосом или фото
  answerCtx: null,     // данные ответа с картинкой, чтобы перерисовать её другим типом
};

const $ = (id) => document.getElementById(id);

// ---------- помощники ----------

function hourParam(prefix = "?") {
  return HOUR !== null ? `${prefix}hour=${encodeURIComponent(HOUR)}` : "";
}

async function api(path, options = {}) {
  const res = await fetch(path, options);
  if (!res.ok) throw new Error(`${res.status} ${await res.text()}`);
  return res.json();
}

function postJSON(path, data) {
  return api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });
}

function applyProfile(profile) {
  document.documentElement.style.setProperty("--scale", FONT_SCALE[profile.font_size] || 1);
}

function tickClock() {
  let h;
  if (HOUR !== null) {
    h = Number(HOUR);
  } else {
    const d = new Date();
    h = d.getHours() + d.getMinutes() / 60;
  }
  const hh = Math.floor(h) % 24, mm = Math.round((h - Math.floor(h)) * 60);
  $("clock").textContent = `${String(hh).padStart(2, "0")}:${String(mm).padStart(2, "0")}` + (HOUR !== null ? " (подменено)" : "");
}

// ---------- лента сообщений ----------

function scrollDown() {
  const chat = $("chat");
  chat.scrollTop = chat.scrollHeight;
}

function addMsg(kind, build) {
  const el = document.createElement("div");
  el.className = `msg ${kind}`;
  build(el);
  $("feed").appendChild(el);
  scrollDown();
  return el;
}

function meta(el, icon, text) {
  const m = document.createElement("div");
  m.className = "msg-meta";
  m.innerHTML = icon;
  m.append(text);
  el.appendChild(m);
}

function addText(el, text, cls) {
  const d = document.createElement("div");
  if (cls) d.className = cls;
  d.textContent = text;
  el.appendChild(d);
  return d;
}

const addBot = (text) => addMsg("bot", (el) => addText(el, text));
const addNote = (text) => addMsg("note", (el) => addText(el, text));

function addTyping(text) {
  return addMsg("bot", (el) => addText(el, text, "typing"));
}

// пузырь ответа: заголовок рецепта, текст, картинка
function fillAnswer(el, method, text, imageUrl, images = null, illustration = null, illRec = null) {
  el.innerHTML = "";
  el.classList.toggle("speech", method === "speech");
  let label = method === "speech" ? "Озвучено" : OUTPUT_INFO[method].label;
  if (illustration === "steps") label += ": шаги готовки";
  else if (illustration === "dish") label += ": готовое блюдо";
  meta(el, OUTPUT_INFO[method].icon, label);
  if (images && images.length) {
    const grid = document.createElement("div");
    grid.className = "steps-grid";
    images.forEach((im, i) => {
      const fig = document.createElement("figure");
      const img = document.createElement("img");
      img.src = im.url;
      img.alt = `Шаг ${i + 1}`;
      const cap = document.createElement("figcaption");
      cap.textContent = `${i + 1}. ${im.caption}`;
      fig.append(img, cap);
      grid.appendChild(fig);
    });
    el.appendChild(grid);
  } else if (imageUrl) {
    const img = document.createElement("img");
    img.className = "answer-image";
    img.src = imageUrl;
    img.alt = "Иллюстрация блюда";
    el.appendChild(img);
  }
  const [title, ...rest] = (text || "").split("\n");
  addText(el, title, "answer-title");
  addText(el, rest.join("\n").trim(), "answer-text");
  if (illRec) {
    // почему нарисованы шаги или блюдо (система 3)
    const det = document.createElement("details");
    det.className = "why inline-why";
    const sum = document.createElement("summary");
    sum.textContent = "почему такая картинка?";
    det.appendChild(sum);
    buildWhy(det, illRec);
    el.appendChild(det);
  }
}

// ответ с картинкой: под ней кнопка, чтобы попросить другой тип (блюдо или шаги)
function renderImageAnswer(el, ctx) {
  fillAnswer(el, "image", ctx.text, ctx.image_url, ctx.images, ctx.illustration, ctx.illustration_rec);
  const toSteps = ctx.illustration !== "steps";
  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "small-btn switch-btn";
  btn.textContent = toSteps ? "Показать по шагам" : "Показать готовое блюдо";
  btn.disabled = !ctx.ready;                // пока запрос не записан в историю
  btn.addEventListener("click", () => switchIllustration(el, ctx, btn));
  ctx.btn = btn;
  el.querySelector(".steps-grid, .answer-image").after(btn);
}

async function switchIllustration(el, ctx, btn) {
  btn.disabled = true;
  btn.textContent = "Рисую…";
  try {
    const res = await postJSON("/api/illustration", {
      record_id: ctx.recordId, text: ctx.text, en_title: ctx.en_title, steps: ctx.steps,
      illustration: ctx.illustration === "steps" ? "dish" : "steps",
    });
    Object.assign(ctx, res);
  } catch (err) {
    addNote("Не получилось нарисовать другую картинку.");
  }
  renderImageAnswer(el, ctx);
}

function renderHistory(records) {
  for (const r of records) {
    addMsg("user", (el) => {
      meta(el, INPUT_INFO[r.input_method].icon, INPUT_INFO[r.input_method].title);
      addText(el, r.query);
    });
    if (r.answer) addMsg("bot", (el) => fillAnswer(el, r.output_method, r.answer, r.image_url, r.images, r.illustration));
  }
}

// ---------- блок «почему» ----------

function renderWhy(rec) {
  const panel = $("why-panel");
  panel.innerHTML = "";
  buildWhy(panel, rec);
}

function buildWhy(panel, rec) {
  const bars = document.createElement("div");
  bars.className = "bars";
  for (const opt of rec.ranking) {
    const row = document.createElement("div");
    row.className = "bar";
    row.innerHTML = `<span></span><span class="track"><span class="fill"></span></span><span></span>`;
    row.children[0].textContent = rec.labels[opt];
    row.querySelector(".fill").style.width = `${Math.round(rec.degrees[opt] * 100)}%`;
    row.children[2].textContent = rec.degrees[opt].toFixed(2);
    bars.appendChild(row);
  }
  panel.appendChild(bars);
  addText(panel, "Сработавшие правила (сила = степень условия × вес):");
  const ul = document.createElement("ul");
  const rules = rec.fired.length ? rec.fired.slice(0, 5) : null;
  if (rules) {
    for (const r of rules) {
      const li = document.createElement("li");
      li.textContent = `${r.text} → ${r.strength.toFixed(2)}`;
      ul.appendChild(li);
    }
  } else {
    const li = document.createElement("li");
    li.textContent = "ни одно правило не сработало, выбрано по истории";
    ul.appendChild(li);
  }
  panel.appendChild(ul);
}

$("why-btn").addEventListener("click", () => {
  const panel = $("why-panel");
  panel.hidden = !panel.hidden;
  $("why-btn").setAttribute("aria-expanded", String(!panel.hidden));
});

// ---------- нижняя панель ----------

function sideButton(info, onClick) {
  const b = document.createElement("button");
  b.type = "button";
  b.innerHTML = info.icon;
  b.title = info.label;
  b.setAttribute("aria-label", info.label);
  b.addEventListener("click", onClick);
  return b;
}

function renderComposer() {
  const side = $("side-icons"), main = $("main-area");
  side.innerHTML = "";
  main.innerHTML = "";
  const busy = S.phase === "busy";

  $("photo-preview").hidden = !S.pendingPhoto;
  // пока выбирают блюдо в ленте, подсказка и «почему?» не нужны
  document.querySelector(".composer-hint").hidden = S.phase === "dish";
  if (S.phase === "dish") $("why-panel").hidden = true;

  if (S.phase === "dish") {
    // ждём выбор блюда в ленте
    const big = document.createElement("button");
    big.type = "button";
    big.className = "big-btn";
    big.disabled = true;
    big.textContent = "Выберите один из вариантов";
    main.appendChild(big);
  } else if (S.phase === "output" || (busy && S.outputRec)) {
    // выбор способа вывода
    const rec = S.outputRec;
    const best = rec.recommended;
    $("hint-text").textContent = `Как показать ответ? Рекомендуем: ${OUTPUT_INFO[best].label.toLowerCase()}`;
    for (const opt of rec.ranking.filter((o) => o !== best)) {
      side.appendChild(sideButton(OUTPUT_INFO[opt], () => pickOutput(opt)));
    }
    const big = document.createElement("button");
    big.type = "button";
    big.className = "big-btn";
    big.innerHTML = OUTPUT_INFO[best].icon;
    big.append(OUTPUT_INFO[best].big);
    big.addEventListener("click", () => pickOutput(best));
    main.appendChild(big);
    renderWhy(rec);
  } else {
    // выбор способа ввода
    const rec = S.inputRec;
    const best = rec.recommended;
    const current = S.chosenInput || best;
    $("hint-text").textContent = current === best
      ? `Рекомендуем: ${INPUT_INFO[best].title.toLowerCase()}`
      : `Вы выбрали: ${INPUT_INFO[current].title.toLowerCase()} (рекомендовали: ${INPUT_INFO[best].title.toLowerCase()})`;
    for (const opt of rec.ranking.filter((o) => o !== current)) {
      side.appendChild(sideButton(INPUT_INFO[opt], () => {
        cancelRecording();
        S.chosenInput = opt;
        S.pendingPhoto = null;
        renderComposer();
      }));
    }
    if (S.pendingPhoto) {
      // фото прикреплено: можно дописать пожелание и отправить
      const ta = document.createElement("textarea");
      ta.id = "query-text";
      ta.placeholder = "Добавьте пожелание, например «на ужин, без духовки» (необязательно)";
      ta.setAttribute("aria-label", "Пожелание к фото");
      ta.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendPendingPhoto(); }
      });
      const send = document.createElement("button");
      send.type = "button";
      send.className = "send-btn";
      send.innerHTML = ICON.send;
      send.setAttribute("aria-label", "Отправить фото");
      send.addEventListener("click", sendPendingPhoto);
      main.append(ta, send);
      if (!busy) setTimeout(() => ta.focus(), 0);
    } else if (current === "text") {
      const ta = document.createElement("textarea");
      ta.id = "query-text";
      ta.placeholder = "Напишите, что хотите приготовить";
      ta.setAttribute("aria-label", "Ваш запрос");
      ta.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendText(); }
      });
      const send = document.createElement("button");
      send.type = "button";
      send.className = "send-btn";
      send.innerHTML = ICON.send;
      send.setAttribute("aria-label", "Отправить");
      send.addEventListener("click", sendText);
      main.append(ta, send);
      if (!busy) setTimeout(() => ta.focus(), 0);
    } else {
      const big = document.createElement("button");
      big.type = "button";
      big.className = "big-btn";
      big.id = current === "voice" ? "rec-btn" : "photo-btn";
      big.innerHTML = INPUT_INFO[current].icon;
      const label = document.createElement("span");
      label.textContent = INPUT_INFO[current].big;
      if (INPUT_INFO[current].hint) {
        const small = document.createElement("small");
        small.textContent = INPUT_INFO[current].hint;
        label.appendChild(small);
      }
      big.appendChild(label);
      big.addEventListener("click", current === "voice" ? toggleRecording : () => $("photo-input").click());
      main.appendChild(big);
    }
    renderWhy(rec);
  }

  for (const b of document.querySelectorAll("#composer button, #composer textarea")) {
    if (b.id !== "why-btn" && S.phase !== "dish") b.disabled = busy;
  }
}

// ---------- ввод запроса ----------

async function openInput(rec = null, keepChoice = false) {
  S.inputRec = rec || await api("/api/recommend/input" + hourParam());
  if (!keepChoice) S.chosenInput = null;
  Object.assign(S, { phase: "input", query: "", confidence: null, outputRec: null,
                     outputMethod: null, answer: null, finished: false, userBubble: null,
                     cancelBtn: null, answerCtx: null, dish: null, pendingPhoto: null });
  renderComposer();
}

function currentInput() {
  return S.chosenInput || S.inputRec.recommended;
}

function sendText() {
  const ta = $("query-text");
  const text = ta.value.trim();
  if (!text) { ta.focus(); return; }
  S.userBubble = addMsg("user", (el) => { meta(el, ICON.keyboard, "Текстом"); addText(el, text); });
  sendQuery({ text });
}

// голос: микрофон включается только по кнопке
let recorder = null, chunks = [], recStart = 0, discardRecording = false;

// остановить запись без отправки (сменили способ ввода или чат)
function cancelRecording() {
  if (recorder && recorder.state === "recording") {
    discardRecording = true;
    recorder.stop();
  }
}

async function toggleRecording() {
  const btn = $("rec-btn");
  if (recorder && recorder.state === "recording") { recorder.stop(); return; }
  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  } catch (err) {
    addBot("Нет доступа к микрофону. Разрешите его в браузере или выберите другой способ слева.");
    return;
  }
  chunks = [];
  discardRecording = false;
  recorder = new MediaRecorder(stream);
  recorder.ondataavailable = (e) => chunks.push(e.data);
  recorder.onstop = () => {
    stream.getTracks().forEach((t) => t.stop());          // микрофон выключается сразу
    if (discardRecording) return;
    const duration = (performance.now() - recStart) / 1000;
    const blob = new Blob(chunks, { type: recorder.mimeType || "audio/webm" });
    S.userBubble = addMsg("user", (el) => { meta(el, ICON.mic, "Голосовое сообщение"); addText(el, `${duration.toFixed(1)} с`); });
    sendQuery({ file: blob, filename: "voice.webm", duration });
  };
  recStart = performance.now();
  recorder.start();
  btn.classList.add("recording");
  btn.querySelector("span").textContent = "Говорите… нажмите, чтобы закончить";
}

// фото: кнопка загрузки, вставка Ctrl+V или перетаскивание в окно
$("photo-input").addEventListener("change", () => {
  const file = $("photo-input").files[0];
  $("photo-input").value = "";
  if (file) sendPhoto(file);
});

function sendPhoto(file) {
  // фото не уходит сразу: прикрепляется, и к нему можно дописать пожелание
  if (!file.type.startsWith("image/")) {
    addBot("Это не фотография. Загрузите изображение продуктов.");
    return;
  }
  S.chosenInput = "photo";              // вставка и перетаскивание тоже считаются вводом фото
  S.pendingPhoto = file;
  if ($("photo-thumb").src.startsWith("blob:")) URL.revokeObjectURL($("photo-thumb").src);
  $("photo-thumb").src = URL.createObjectURL(file);
  renderComposer();
}

$("photo-remove").addEventListener("click", () => {
  S.pendingPhoto = null;
  renderComposer();
});

function sendPendingPhoto() {
  const file = S.pendingPhoto;
  if (!file) return;
  const wish = $("query-text").value.trim();
  S.pendingPhoto = null;
  S.userBubble = addMsg("user", (el) => {
    meta(el, ICON.camera, "Фото");
    const img = document.createElement("img");
    img.className = "msg-photo";
    img.src = $("photo-thumb").src;
    img.alt = "Ваше фото";
    el.appendChild(img);
    if (wish) addText(el, wish);
  });
  sendQuery({ text: wish || null, file, filename: file.name || "photo.png" });
}

const canTakePhoto = () => S.phase === "input" && !$("composer").hidden;

document.addEventListener("paste", (e) => {
  if (!canTakePhoto()) return;
  const item = [...(e.clipboardData?.items || [])].find((i) => i.type.startsWith("image/"));
  if (!item) return;                    // обычный текст вставляется как обычно
  e.preventDefault();
  sendPhoto(item.getAsFile());
});

let dragDepth = 0;
const hasFiles = (e) => [...(e.dataTransfer?.types || [])].includes("Files");
document.addEventListener("dragenter", (e) => {
  if (!hasFiles(e) || !canTakePhoto()) return;
  dragDepth += 1;
  document.querySelector(".app").classList.add("dragging");
});
document.addEventListener("dragleave", (e) => {
  if (!hasFiles(e)) return;
  dragDepth = Math.max(0, dragDepth - 1);
  if (!dragDepth) document.querySelector(".app").classList.remove("dragging");
});
document.addEventListener("dragover", (e) => { if (hasFiles(e)) e.preventDefault(); });
document.addEventListener("drop", (e) => {
  if (!hasFiles(e)) return;
  e.preventDefault();                   // иначе браузер откроет файл вместо приложения
  dragDepth = 0;
  document.querySelector(".app").classList.remove("dragging");
  const file = e.dataTransfer.files[0];
  if (file && canTakePhoto()) sendPhoto(file);
});

async function sendQuery({ text = null, file = null, filename = "", duration = null }) {
  const method = currentInput();
  S.phase = "busy";
  renderComposer();
  const typing = method === "text" ? null : addTyping(method === "voice" ? "Распознаю речь…" : "Смотрю, что на фото…");

  const fd = new FormData();
  fd.append("method", method);
  if (text !== null) fd.append("text", text);
  if (duration !== null) fd.append("duration", String(duration));
  if (HOUR !== null) fd.append("hour", HOUR);
  if (file) fd.append("file", file, filename);

  let res;
  try {
    res = await api("/api/query", { method: "POST", body: fd });
  } catch (err) {
    if (typing) typing.remove();
    addBot("Не получилось связаться с сервером. Попробуйте ещё раз.");
    S.phase = "input";
    renderComposer();
    return;
  }
  if (typing) typing.remove();

  if (res.clarify) {
    // низкая уверенность: сообщение по шаблону и снова ожидание запроса
    addBot(res.message);
    S.phase = "input";
    renderComposer();
    return;
  }

  S.query = res.query;
  S.confidence = res.confidence;
  S.outputRec = res.output;
  if (method !== "text" && S.userBubble) {
    const shown = method === "voice" ? "Распознано: " + res.query
      : res.photo_dish ? "На фото готовое блюдо: " + res.photo_dish
      : "На фото: " + res.products;
    addText(S.userBubble, shown, "muted");
    // распознали не то: запрос можно отменить и сделать новый
    const cancel = document.createElement("button");
    cancel.type = "button";
    cancel.className = "small-btn cancel-btn";
    cancel.textContent = "Распознано не так? Отменить запрос";
    cancel.addEventListener("click", cancelQuery);
    S.userBubble.appendChild(cancel);
    S.cancelBtn = cancel;
  }
  if (res.dishes && res.dishes.length) offerDishes(res.dishes);
  else askOutput();
}

function removeCancel() {
  if (S.cancelBtn) S.cancelBtn.remove();
  S.cancelBtn = null;
}

// отмена запроса до выбора способа ответа: в историю ничего не пишется
function cancelQuery() {
  if (S.phase !== "dish" && S.phase !== "output") return;
  removeCancel();
  for (const b of document.querySelectorAll(".dish-btn:not(:disabled)")) b.disabled = true;
  addNote("Запрос отменён. Попробуйте ещё раз.");
  openInput(S.inputRec, true);     // тот же способ ввода, что был выбран
}

function askOutput() {
  addBot("Как показать ответ?");
  S.phase = "output";
  renderComposer();
}

// варианты блюд на общий запрос: кнопки прямо в сообщении
function offerDishes(dishes) {
  addMsg("bot", (el) => {
    addText(el, "Из этого можно приготовить:");
    const row = document.createElement("div");
    row.className = "dish-options";
    for (const d of dishes) {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "dish-btn";
      b.textContent = d;
      b.addEventListener("click", () => {
        if (S.phase !== "dish") return;
        for (const x of row.querySelectorAll("button")) {
          x.disabled = true;
          x.classList.toggle("chosen", x === b);
        }
        S.dish = d;
        addMsg("user", (u) => addText(u, d));
        askOutput();
      });
      row.appendChild(b);
    }
    el.appendChild(row);
  });
  S.phase = "dish";
  renderComposer();
}

// ---------- ответ ----------

async function pickOutput(method) {
  S.outputMethod = method;
  S.phase = "busy";
  renderComposer();
  addMsg("user", (el) => { meta(el, OUTPUT_INFO[method].icon, "Способ ответа"); addText(el, OUTPUT_INFO[method].label); });
  const bubble = addTyping(method === "image" ? "Готовлю рецепт и рисую картинки… это может занять до минуты" : "Готовлю ответ…");

  let ans;
  try {
    ans = await postJSON("/api/answer", { query: S.query, output_method: method, dish: S.dish });
  } catch (err) {
    bubble.remove();
    addBot("Не получилось подготовить ответ. Попробуйте ещё раз или выберите другой способ.");
    S.outputMethod = null;
    S.phase = "output";
    renderComposer();
    return;
  }
  removeCancel();
  S.answer = ans;
  if (method === "image") {
    S.answerCtx = { ...ans, ready: false, recordId: null };
    renderImageAnswer(bubble, S.answerCtx);
  } else {
    fillAnswer(bubble, method, ans.text, ans.image_url, ans.images, ans.illustration, ans.illustration_rec);
  }
  scrollDown();

  if (method === "speech") speak(bubble, ans.text);   // история запишется, когда озвучка закончится
  else await finishOutput();
}

// после записи в историю картинку можно перерисовать, выбор пользователя запишется в эту запись
function readyToSwitch(recordId) {
  const ctx = S.answerCtx;
  if (!ctx) return;
  ctx.recordId = recordId;
  ctx.ready = true;
  if (ctx.btn) ctx.btn.disabled = false;
}

// озвучка через SpeechSynthesis
function speak(bubble, text) {
  const row = document.createElement("div");
  row.className = "speech-row";
  row.innerHTML = `<span class="wave" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i></span>`;
  const status = document.createElement("span");
  status.textContent = "Озвучиваю рецепт…";
  const stop = document.createElement("button");
  stop.type = "button";
  stop.className = "small-btn";
  stop.textContent = "Остановить";
  row.append(status, stop);
  bubble.insertBefore(row, bubble.children[1]);
  bubble.querySelector(".msg-meta").lastChild.textContent = "Озвучка";

  let done = false;                   // своя отметка, чтобы озвучка завершилась ровно один раз
  const end = (msg, ok = true) => {
    if (done) return;
    done = true;
    row.classList.add("done");
    status.textContent = msg;
    stop.remove();
    bubble.querySelector(".msg-meta").lastChild.textContent = ok ? "Озвучено" : "Озвучка недоступна";
    finishOutput();
  };
  stop.addEventListener("click", () => { speechSynthesis.cancel(); end("Озвучка остановлена."); });

  if (!("speechSynthesis" in window)) { end("Браузер не умеет озвучивать текст.", false); return; }
  speechSynthesis.cancel();
  const ru = speechSynthesis.getVoices().find((v) => v.lang && v.lang.toLowerCase().startsWith("ru"));
  // длинный текст режем на предложения, иначе Chrome может оборвать озвучку
  const parts = text.split(/(?<=[.!?\n])\s+/).filter((s) => s.trim());
  parts.forEach((part, i) => {
    const u = new SpeechSynthesisUtterance(part);
    u.lang = "ru-RU";
    u.rate = 1.0;     // пока фиксировано
    u.volume = 1.0;
    if (ru) u.voice = ru;
    if (i === parts.length - 1) u.onend = () => end("Озвучка закончена.");
    u.onerror = () => end("Не удалось озвучить, рецепт показан текстом.", false);
    speechSynthesis.speak(u);
  });
  // если в системе нет голосов, браузер может молча ничего не делать
  setTimeout(() => {
    if (!done && !speechSynthesis.speaking && !speechSynthesis.pending) {
      end("В системе нет голоса для озвучки, рецепт показан текстом.", false);
    }
  }, 3000);
}

// вывод завершён: история и обновление интерфейса
async function finishOutput() {
  if (S.finished) return;
  S.finished = true;
  const prev = S.inputRec.recommended;
  let res;
  try {
    res = await postJSON("/api/finish" + hourParam(), {
      input_method: currentInput(),
      query: S.dish ? `${S.query} → ${S.dish}` : S.query,
      confidence: S.confidence,
      recommended_input: prev,
      recommended_output: S.outputRec ? S.outputRec.recommended : null,
      output_method: S.outputMethod,
      chat_id: S.chatId,
      answer: S.answer ? S.answer.text : "",
      image_url: S.answer ? S.answer.image_url : null,
      images: S.answer ? S.answer.images : null,
      illustration: S.answer ? S.answer.illustration : null,
    });
  } catch (err) {
    readyToSwitch(null);
    addNote("Не удалось сохранить запрос в историю.");
    await openInput(S.inputRec);
    return;
  }
  readyToSwitch(res.record_id);
  const now = res.input.recommended;
  if (now !== prev) {
    addNote(`Интерфейс подстроился под вас: теперь предлагаем ${INPUT_INFO[now].title.toLowerCase()}`);
  }
  await openInput(res.input);
  await loadChats();          // у чата могло появиться название
}

// ---------- анкета и настройки ----------

function buildProfileForm(form, profile, { heading, submitLabel, withCancel }) {
  form.innerHTML = "";
  if (heading) {
    const h = document.createElement("h2");
    h.textContent = heading;
    form.appendChild(h);
  }
  const current = profile || { experience: "любитель", preferred_input: "text", preferred_output: "text", font_size: "обычный" };
  for (const f of PROFILE_FIELDS) {
    const fs = document.createElement("fieldset");
    const lg = document.createElement("legend");
    lg.textContent = f.legend;
    fs.appendChild(lg);
    const value = current[f.name];
    for (const [val, text] of f.options) {
      const label = document.createElement("label");
      label.className = "pill";
      const input = document.createElement("input");
      input.type = "radio";
      input.name = f.name;
      input.value = val;
      input.checked = val === value;
      label.append(input, " " + text);
      fs.appendChild(label);
    }
    form.appendChild(fs);
  }
  const actions = document.createElement("div");
  actions.className = "form-actions";
  if (withCancel) {
    const cancel = document.createElement("button");
    cancel.type = "button";
    cancel.className = "btn";
    cancel.textContent = "Отмена";
    cancel.addEventListener("click", () => $("settings-dialog").close());
    actions.appendChild(cancel);
  }
  const submit = document.createElement("button");
  submit.type = "submit";
  submit.className = "btn primary";
  submit.textContent = submitLabel;
  actions.appendChild(submit);
  form.appendChild(actions);
}

function readProfileForm(form) {
  const f = new FormData(form);
  return {
    experience: f.get("experience"),
    preferred_input: f.get("preferred_input"),
    preferred_output: f.get("preferred_output"),
    font_size: f.get("font_size"),
  };
}

$("survey-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  S.profile = await postJSON("/api/profile", readProfileForm(e.target));
  applyProfile(S.profile);
  $("survey-screen").hidden = true;
  await startChats();
});

$("settings-btn").addEventListener("click", () => {
  if (!S.profile) return;
  buildProfileForm($("settings-form"), S.profile, { heading: "Настройки профиля", submitLabel: "Сохранить", withCancel: true });
  $("settings-dialog").showModal();
});

$("settings-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  S.profile = await postJSON("/api/profile", readProfileForm(e.target));
  applyProfile(S.profile);
  $("settings-dialog").close();
  addNote("Настройки сохранены");
  if (S.phase === "input") {
    S.inputRec = await api("/api/recommend/input" + hourParam());   // по новому профилю
    renderComposer();
  }
});

$("reset-btn").addEventListener("click", async () => {
  if (!window.confirm("Удалить анкету и всю историю?")) return;
  await postJSON("/api/reset", {});
  location.reload();
});

// ---------- чаты ----------

function formatDate(iso) {
  const d = new Date(iso);
  const today = new Date();
  const time = d.toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" });
  return d.toDateString() === today.toDateString() ? `сегодня, ${time}` : d.toLocaleDateString("ru-RU", { day: "numeric", month: "long" });
}

async function loadChats() {
  S.chats = await api("/api/chats");
  renderChatList();
}

function renderChatList() {
  const list = $("chat-list");
  list.innerHTML = "";
  for (const c of S.chats) {
    const item = document.createElement("div");
    item.className = "chat-item" + (c.id === S.chatId ? " active" : "");
    const open = document.createElement("button");
    open.type = "button";
    open.className = "chat-open";
    const t = document.createElement("span");
    t.className = "t";
    t.textContent = c.title;
    const d = document.createElement("span");
    d.className = "d";
    d.textContent = formatDate(c.updated);
    open.append(t, d);
    open.addEventListener("click", () => openChat(c.id));
    const del = document.createElement("button");
    del.type = "button";
    del.className = "chat-del";
    del.innerHTML = ICON.trash;
    del.title = "Удалить чат";
    del.setAttribute("aria-label", `Удалить чат «${c.title}»`);
    del.addEventListener("click", () => deleteChat(c.id));
    item.append(open, del);
    list.appendChild(item);
  }
}

async function openChat(id) {
  if (S.phase === "busy") return;              // не переключаемся посреди запроса
  cancelRecording();
  S.chatId = id;
  renderChatList();
  $("feed").innerHTML = "";
  const history = await api(`/api/history?chat_id=${encodeURIComponent(id)}`);
  renderHistory(history);
  if (!history.length) addBot(WELCOME);
  await openInput();
  scrollDown();
  if (isNarrow()) setSidebar(false);
}

async function newChat() {
  if (S.phase === "busy") return;
  const empty = S.chats.find((c) => c.title === NEW_CHAT_TITLE);   // пустой чат уже есть
  if (empty) {
    if (empty.id !== S.chatId) await openChat(empty.id);
    else if (isNarrow()) setSidebar(false);
    return;
  }
  const chat = await postJSON("/api/chats", {});
  await loadChats();
  await openChat(chat.id);
}

async function deleteChat(id) {
  if (S.phase === "busy") return;
  const chat = S.chats.find((c) => c.id === id);
  if (!window.confirm(`Удалить чат «${chat ? chat.title : ""}»?`)) return;
  await api(`/api/chats/${encodeURIComponent(id)}`, { method: "DELETE" });
  await loadChats();
  if (id !== S.chatId) return;
  if (S.chats.length) await openChat(S.chats[0].id);
  else await newChat();
}

async function startChats() {
  $("chat").hidden = false;
  $("composer").hidden = false;
  setSidebar(sidebarPreference());
  await loadChats();
  if (!S.chats.length) {
    await postJSON("/api/chats", {});
    await loadChats();
  }
  await openChat(S.chats[0].id);
}

$("new-chat-btn").addEventListener("click", newChat);

// панель чатов: на компьютере открыта, на телефоне по кнопке; выбор запоминается
const isNarrow = () => window.matchMedia("(max-width: 760px)").matches;

function sidebarPreference() {
  if (isNarrow()) return false;
  try {
    return localStorage.getItem("sidebar") !== "hidden";
  } catch (e) {
    return true;
  }
}

function setSidebar(open, remember = false) {
  $("sidebar").hidden = !open;
  $("sidebar-btn").setAttribute("aria-expanded", String(open));
  if (remember && !isNarrow()) {
    try { localStorage.setItem("sidebar", open ? "shown" : "hidden"); } catch (e) { /* без запоминания */ }
  }
}

$("sidebar-btn").addEventListener("click", () => setSidebar($("sidebar").hidden, true));
$("sidebar-close").addEventListener("click", () => setSidebar(false, true));
// на телефоне панель закрывается касанием по чату справа
document.querySelector(".app").addEventListener("click", (e) => {
  if (isNarrow() && !$("sidebar").hidden && !e.target.closest("#sidebar-btn")) setSidebar(false);
});

// ---------- запуск ----------

async function init() {
  tickClock();
  setInterval(tickClock, 30000);
  if ("speechSynthesis" in window) speechSynthesis.getVoices();   // заранее загрузить голоса
  const st = await api("/api/state");
  if (!st.profile) {
    buildProfileForm($("survey-form"), null, { submitLabel: "Начать" });
    $("survey-screen").hidden = false;
    return;
  }
  S.profile = st.profile;
  applyProfile(st.profile);
  await startChats();
}

init().catch((err) => {
  document.querySelector(".app").innerHTML = `<div class="msg note">Не удалось связаться с сервером. Запущен ли uvicorn? (${err.message})</div>`;
});
