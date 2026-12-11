// Тестовая страница: ползунки для входов, справа степени вариантов и правила.

const DEFAULTS = {
  time: 19, experience: 50,
  share_voice: 33, share_text: 34, share_photo: 33,
  share_speech: 33, share_image: 33,
  voice_confidence: 0.7, confidence: 0.85, complexity: 6, share_steps: 30,
};

async function setup() {
  const systems = await (await fetch("/api/debug/systems")).json();
  for (const [key, sys] of Object.entries(systems)) build(key, sys);
}

function build(key, sys) {
  const root = document.getElementById(`sys-${key}`);
  const controls = root.querySelector(".controls");
  const state = {};
  const degreeEls = {};      // под каждым ползунком степени принадлежности классам

  for (const v of sys.variables) {
    const div = document.createElement("div");
    div.className = "ctl";
    if (v.kind === "fuzzy") {
      const [lo, hi] = v.universe;
      const step = hi <= 1 ? 0.01 : (hi === 24 ? 0.25 : (hi === 10 ? 0.5 : 1));
      state[v.name] = DEFAULTS[v.name] ?? lo;
      div.innerHTML = `<label><span></span><span><output></output> <label class="small"><input type="checkbox"> нет</label></span></label>
        <input type="range" min="${lo}" max="${hi}" step="${step}">`;
      div.querySelector("span").textContent = v.label;
      const range = div.querySelector("input[type=range]");
      const out = div.querySelector("output");
      const none = div.querySelector("input[type=checkbox]");
      range.value = state[v.name];
      out.textContent = range.value;
      range.addEventListener("input", () => { state[v.name] = Number(range.value); out.textContent = range.value; run(); });
      none.addEventListener("change", () => {
        range.disabled = none.checked;
        state[v.name] = none.checked ? null : Number(range.value);
        run();
      });
      const degs = document.createElement("div");
      degs.className = "small";
      div.appendChild(degs);
      degreeEls[v.name] = degs;
    } else {
      state[v.name] = null;
      div.innerHTML = `<label><span></span><select><option value="">нет</option></select></label>`;
      div.querySelector("span").textContent = v.label;
      const sel = div.querySelector("select");
      for (const [opt, label] of Object.entries(v.options)) {
        const o = document.createElement("option");
        o.value = opt; o.textContent = label;
        sel.appendChild(o);
      }
      sel.addEventListener("change", () => { state[v.name] = sel.value || null; run(); });
    }
    controls.appendChild(div);
  }

  async function run() {
    const res = await (await fetch("/api/debug/infer", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ system: key, values: state }),
    })).json();
    render(root.querySelector(".result"), res);
    // шаг 1, фаззификация: степень принадлежности входа каждому классу
    for (const [name, el] of Object.entries(degreeEls)) {
      const f = res.fuzzified[name];
      el.textContent = f
        ? Object.entries(f).map(([term, d]) => `${term} ${d.toFixed(2)}`).join(" · ")
        : "вход отсутствует";
    }
  }
  run();
}

function render(el, res) {
  el.innerHTML = "";
  const rec = document.createElement("div");
  rec.className = "big-rec";
  rec.textContent = "Рекомендация: " + res.labels[res.recommended];
  el.appendChild(rec);

  const bars = document.createElement("div");
  bars.className = "bars";
  for (const opt of res.ranking) {
    const row = document.createElement("div");
    row.className = "bar";
    row.innerHTML = `<span></span><span class="track"><span class="fill"></span></span><span></span>`;
    row.children[0].textContent = res.labels[opt];
    row.querySelector(".fill").style.width = `${Math.round(res.degrees[opt] * 100)}%`;
    row.children[2].textContent = res.degrees[opt].toFixed(2);
    bars.appendChild(row);
  }
  el.appendChild(bars);

  const h = document.createElement("div");
  h.className = "small";
  h.textContent = `Сработало правил: ${res.fired.length}, пропущено из-за отсутствующих входов: ${res.skipped.length}`;
  el.appendChild(h);
  const ul = document.createElement("ul");
  ul.className = "small";
  for (const r of res.fired) {
    const li = document.createElement("li");
    li.textContent = `№${r.number}: ${r.text} (вес ${r.weight}) → ${r.strength.toFixed(2)}`;
    ul.appendChild(li);
  }
  el.appendChild(ul);
}

setup();
