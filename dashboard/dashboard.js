// Master dashboard component. app.py writes the text and the tested numbers; this file draws,
// animates and recomputes the explorer live from the trip-level CSV rows app.py passes in.
// Live figures use the same definitions as analysis/regression.py: 5 km bands with at least
// 30 trips, and a Welch comparison over [low, high) km.
// Motion: one ease-out curve, nothing bounces, reduced motion turns it all off.

const NS = "http://www.w3.org/2000/svg";
const EASE = (t) => 1 - Math.pow(1 - t, 4);
const MIN_N = 30;

function svgEl(tag, attrs, parent) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (parent) parent.appendChild(e);
  return e;
}
const fmt = (v, dec, pre = "", suf = "") =>
  pre + v.toLocaleString("en-US", { minimumFractionDigits: dec, maximumFractionDigits: dec }) + suf;
function money(v, signed) {
  const s = "$" + Math.abs(v).toFixed(2);
  if (signed) return (v >= 0 ? "+" : "−") + s;
  return (v < 0 ? "−" : "") + s;
}
const intf = (n) => n.toLocaleString("en-US");

// Two-sided 95% t quantile (Cornish-Fisher expansion; exact to 3 decimals for df > 10).
function t975(df) {
  const z = 1.959963985;
  return z + (z ** 3 + z) / (4 * df) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * df ** 2)
    + (3 * z ** 7 + 19 * z ** 5 + 17 * z ** 3 - 15 * z) / (384 * df ** 3);
}
function summary(xs) {
  const n = xs.length;
  if (!n) return { n: 0, mean: NaN, v: NaN };
  const mean = xs.reduce((a, b) => a + b, 0) / n;
  const v = n > 1 ? xs.reduce((a, b) => a + (b - mean) ** 2, 0) / (n - 1) : NaN;
  return { n, mean, v };
}
function welch(a, c) {
  const diff = a.mean - c.mean;
  const qa = a.v / a.n, qc = c.v / c.n, se = Math.sqrt(qa + qc);
  const df = (qa + qc) ** 2 / (qa ** 2 / (a.n - 1) + qc ** 2 / (c.n - 1));
  const t = t975(df);
  return { diff, lo: diff - t * se, hi: diff + t * se };
}

export default function (component) {
  const { data, parentElement } = component;
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const cleanups = [];
  let host = parentElement.querySelector(".dash");
  if (!host) { host = document.createElement("div"); host.className = "dash"; parentElement.appendChild(host); }
  host.classList.remove("ready");
  host.innerHTML = data.html;
  const $ = (s) => host.querySelector(s);
  const $$ = (s) => [...host.querySelectorAll(s)];

  function animate(ms, step, done) {
    if (reduce) { step(1); if (done) done(); return; }
    const t0 = performance.now();
    const f = (now) => {
      const t = Math.min(1, (now - t0) / ms);
      step(EASE(t));
      if (t < 1) requestAnimationFrame(f); else if (done) done();
    };
    requestAnimationFrame(f);
  }
  function tweenText(node, from, to, ms, render) {
    animate(ms, (e) => { node.textContent = render(from + (to - from) * e); });
  }
  function tooltip(box) {
    const tip = document.createElement("div");
    tip.className = "tip"; tip.setAttribute("role", "status");
    box.appendChild(tip);
    return {
      show(html, x, y) {
        tip.innerHTML = html;
        const w = tip.offsetWidth;
        tip.style.left = Math.max(0, Math.min(box.clientWidth - w, x - w / 2)) + "px";
        tip.style.top = (y - tip.offsetHeight - 14) + "px";
        tip.classList.add("on");
      },
      hide() { tip.classList.remove("on"); },
    };
  }
  function onResize(box, fn) {
    let w = box.clientWidth;
    const ro = new ResizeObserver(() => { if (Math.abs(box.clientWidth - w) > 1) { w = box.clientWidth; fn(); } });
    ro.observe(box); cleanups.push(() => ro.disconnect());
  }
  function segGroup(seg, onPick) {
    const buttons = [...seg.querySelectorAll("button")];
    const pick = (i) => {
      buttons.forEach((b, k) => b.setAttribute("aria-selected", k === i));
      onPick(i);
    };
    buttons.forEach((b, i) => b.addEventListener("click", () => pick(i)));
    seg.addEventListener("keydown", (e) => {
      if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
      const cur = buttons.findIndex((b) => b.getAttribute("aria-selected") === "true");
      const n = (cur + (e.key === "ArrowRight" ? 1 : -1) + buttons.length) % buttons.length;
      buttons[n].focus(); pick(n);
    });
    return pick;
  }

  // ------------------------------------------------------------------ state
  const TRIPS = data.trips.map(([km, eph, air, hour, fit, res]) => ({ km, eph, air, hour, fit, res }));
  const DEFAULT = { lo: 15, hi: 25, group: 0, bonus: 0 };
  const state = { ...DEFAULT, sortKey: "bin", sortDir: 1 };
  const inGroup = (t) => data.hourGroups[state.group].hours.includes(t.hour);

  function bandStats(trips) {
    const out = [];
    for (let b = 0; b <= 40; b += 5) {
      const row = { bin: b, label: `${b}–${b + 5} km` };
      for (const [key, air] of [["air", 1], ["city", 0]]) {
        row[key] = summary(trips.filter((t) => t.air === air && t.km >= b && t.km < b + 5).map((t) => t.eph));
      }
      row.ok = row.air.n >= MIN_N && row.city.n >= MIN_N;
      row.gap = row.ok ? row.air.mean - row.city.mean : null;
      out.push(row);
    }
    return out;
  }

  // ------------------------------------------------------------ explorer chart
  const ebox = $("#explore-chart");
  const etip = tooltip(ebox);
  let E = null;            // geometry and layers
  let shown = null;        // values currently drawn: {air: [y|null x9], city: [...]}
  let firstDraw = true;

  function target(bands) {
    return {
      air: bands.map((r) => (r.air.n >= MIN_N ? r.air.mean : null)),
      city: bands.map((r) => (r.city.n >= MIN_N ? r.city.mean : null)),
      n: { air: bands.map((r) => r.air.n), city: bands.map((r) => r.city.n) },
    };
  }

  function buildExplorer() {
    ebox.querySelector("svg")?.remove();
    // Top: earnings lines. Bottom strip (same x-axis): how many trips happen at each distance.
    const W = ebox.clientWidth, narrow = W < 520;
    const m = { l: 40, r: narrow ? 74 : 92, t: 22 };
    const plotH = narrow ? 210 : 250, stripGap = 22, stripH = narrow ? 80 : 96;
    const plotBot = m.t + plotH, stripTop = plotBot + stripGap, stripBot = stripTop + stripH;
    const stripMid = stripTop + stripH / 2, H = stripBot + 34;
    const ymax = 140;
    const X = (v) => m.l + (v / 45) * (W - m.l - m.r);
    const Y = (v) => plotBot - (v / ymax) * plotH;
    const svg = svgEl("svg", { width: W, height: H, role: "img", "aria-label": data.explorerAria });
    ebox.insertBefore(svg, ebox.firstChild);
    const ax = svgEl("g", { class: "axis" }, svg);
    for (let v = 0; v <= ymax; v += 35) {
      svgEl("line", { class: "gridline", x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v) }, ax);
      svgEl("text", { x: m.l - 8, y: Y(v) + 4, "text-anchor": "end" }, ax).textContent = "$" + v;
    }
    for (let v = 0; v <= 45; v += narrow ? 15 : 5) {
      svgEl("text", { x: X(v), y: stripBot + 16, "text-anchor": "middle" }, ax).textContent = v;
    }
    svgEl("text", { x: W - m.r, y: H - 2, "text-anchor": "end" }, ax).textContent = "Trip distance (km)";
    svgEl("text", { class: "striplabel", x: m.l, y: stripTop - 7 }, svg).textContent = "Trips at each distance";
    svgEl("line", { class: "gridline", x1: m.l, x2: W - m.r, y1: stripMid, y2: stripMid }, svg);
    svgEl("text", { class: "stripkey air", x: W - m.r + 8, y: stripTop + 12 }, svg).textContent = "Airport";
    svgEl("text", { class: "stripkey city", x: W - m.r + 8, y: stripBot - 4 }, svg).textContent = "City";
    const band = svgEl("rect", { class: "band", y: m.t, height: stripBot - m.t, rx: 4 }, svg);
    const bandLab = svgEl("text", { class: "bandlabel", y: m.t - 8, "text-anchor": "middle" }, svg);
    const clipId = "clip" + Math.random().toString(36).slice(2);
    svgEl("rect", { x: m.l, y: m.t, width: W - m.l - m.r, height: plotH },
      svgEl("clipPath", { id: clipId }, svgEl("defs", {}, svg)));
    const trips = svgEl("g", { class: "trips", "clip-path": `url(#${clipId})` }, svg);
    const dist = svgEl("g", {}, svg);
    const dyn = svgEl("g", {}, svg);
    E = { W, H, m, X, Y, svg, band, bandLab, trips, dyn, dist, stripMid, half: stripH / 2 - 2, stripTop, stripBot };
    drawTrips();
    drawBand();
    drawDistribution(false);
  }

  // Trip counts per 1 km, airport bars up from the middle line and city bars down.
  // Scaled to the busiest kilometre (either group) so the two halves compare directly.
  let shownCounts = null;
  function countsNow() {
    const air = new Array(45).fill(0), city = new Array(45).fill(0);
    for (const t of TRIPS) {
      if (!inGroup(t)) continue;
      const k = Math.min(44, Math.floor(t.km));
      (t.air ? air : city)[k] += 1;
    }
    return { air, city };
  }
  function drawDistribution(animateIt) {
    const next = countsNow();
    const from = shownCounts && animateIt ? shownCounts : { air: next.air.map(() => 0), city: next.city.map(() => 0) };
    const { X, dist, stripMid, half } = E;
    const top = Math.max(...next.air, ...next.city, 1);
    dist.replaceChildren();
    const bw = Math.max(1, X(1) - X(0) - 1.5);
    const bars = [];
    for (let k = 0; k < 45; k++) {
      const a = svgEl("rect", { class: "dbar air", x: X(k) + 0.75, width: bw, y: stripMid, height: 0, rx: 1.5 }, dist);
      const c = svgEl("rect", { class: "dbar city", x: X(k) + 0.75, width: bw, y: stripMid, height: 0, rx: 1.5 }, dist);
      const hit = svgEl("rect", { class: "hit", x: X(k), width: X(1) - X(0), y: E.stripTop, height: E.stripBot - E.stripTop,
        "aria-label": `${k} to ${k + 1} km: ${next.air[k]} airport and ${next.city[k]} city trips` }, dist);
      hit.addEventListener("pointerenter", () => {
        a.classList.add("hot"); c.classList.add("hot");
        etip.show(`<b>${k}–${k + 1} km</b><br>${intf(next.air[k])} airport trips<br>${intf(next.city[k])} city trips`,
          X(k + 0.5), E.stripTop);
      });
      hit.addEventListener("pointerleave", () => { a.classList.remove("hot"); c.classList.remove("hot"); etip.hide(); });
      bars.push([a, c]);
    }
    const set = (e) => bars.forEach(([a, c], k) => {
      const ha = ((from.air[k] + (next.air[k] - from.air[k]) * e) / top) * half;
      const hc = ((from.city[k] + (next.city[k] - from.city[k]) * e) / top) * half;
      a.setAttribute("y", stripMid - ha); a.setAttribute("height", ha);
      c.setAttribute("y", stripMid); c.setAttribute("height", hc);
    });
    if (shownCounts === null && !animateIt) { set(0); E.pendingDist = () => animate(900, set); }
    else animate(650, set);
    shownCounts = next;
  }

  function drawTrips() {
    E.trips.replaceChildren();
    for (const t of TRIPS) {
      if (!inGroup(t) || t.eph > 140) continue;
      svgEl("circle", { class: "trip " + (t.air ? "air" : "city"), cx: E.X(t.km), cy: E.Y(t.eph), r: 1.7 }, E.trips);
    }
  }

  function drawBand() {
    const { X, band, bandLab } = E;
    band.setAttribute("x", X(state.lo));
    band.setAttribute("width", Math.max(0, X(state.hi) - X(state.lo)));
    bandLab.setAttribute("x", (X(state.lo) + X(state.hi)) / 2);
    bandLab.textContent = state.lo === 15 && state.hi === 25 ? "Both kinds of trips" : `${state.lo}–${state.hi} km`;
  }

  function drawLines(vals) {
    const { X, Y, dyn } = E;
    dyn.replaceChildren();
    const mid = (i) => i * 5 + 2.5;
    const path = (ys, add = 0) => {
      const pts = ys.map((y, i) => (y == null ? null : [X(mid(i)), Y(y + add)])).filter(Boolean);
      return pts.length ? "M" + pts.map((p) => p.join(",")).join("L") : "";
    };
    const out = {};
    if (state.bonus > 0) {
      svgEl("path", { class: "line bonusline", d: path(vals.air, state.bonus) }, dyn);
    }
    for (const key of ["city", "air"]) {
      out[key] = svgEl("path", { class: "line " + key, d: path(vals[key]) }, dyn);
    }
    const labels = [];
    for (const key of ["city", "air"]) {
      const ys = vals[key];
      const last = ys.reduce((li, y, i) => (y == null ? li : i), -1);
      if (last < 0) continue;
      const name = key === "air" ? "Airport trips" : "City trips";
      const lab = svgEl("text", {
        class: "endlabel", "text-anchor": key === "air" ? "start" : "middle",
        x: X(mid(last)) + (key === "air" ? 12 : 0), y: Y(ys[last]) + (key === "air" ? 4 : -14),
        fill: key === "air" ? "var(--air)" : "var(--city)" }, dyn);
      lab.textContent = name;
      labels.push(lab);
      ys.forEach((y, i) => {
        if (y == null) return;
        const c = svgEl("circle", { class: "pt " + key, cx: X(mid(i)), cy: Y(y), r: 5.5 }, dyn);
        const hit = svgEl("circle", { class: "hit", cx: X(mid(i)), cy: Y(y), r: 10, tabindex: 0,
          "aria-label": `${name}, ${i * 5} to ${i * 5 + 5} km: ${money(y)} per hour` }, dyn);
        const on = () => {
          c.classList.add("hot");
          const n = vals.n[key][i];
          etip.show(`<b>${name}, ${i * 5}–${i * 5 + 5} km</b><br>${money(y)} per hour on average<br>${intf(n)} trips`,
            X(mid(i)), Y(y));
        };
        const off = () => { c.classList.remove("hot"); etip.hide(); };
        hit.addEventListener("pointerenter", on); hit.addEventListener("pointerleave", off);
        hit.addEventListener("focus", on); hit.addEventListener("blur", off);
      });
    }
    return { lines: out, labels };
  }

  function updateExplorer(animateLines) {
    const bands = bandStats(TRIPS.filter(inGroup));
    const next = target(bands);
    if (!shown || !animateLines || reduce) {
      shown = next;
      const drawn = drawLines(shown);
      if (firstDraw && !reduce) {
        // Load: the lines draw themselves left to right, labels fade in after.
        for (const p of Object.values(drawn.lines)) {
          const len = p.getTotalLength();
          p.style.strokeDasharray = len; p.style.strokeDashoffset = len;
          p.style.transition = "stroke-dashoffset 1500ms cubic-bezier(0.22, 1, 0.36, 1)";
        }
        E.dyn.querySelectorAll(".pt, .endlabel").forEach((n) => { n.style.opacity = 0; });
        requestAnimationFrame(() => requestAnimationFrame(() => {
          for (const p of Object.values(drawn.lines)) p.style.strokeDashoffset = 0;
          E.dyn.querySelectorAll(".pt, .endlabel").forEach((n, i) => {
            n.style.transition = "opacity 500ms cubic-bezier(0.22, 1, 0.36, 1)";
            n.style.transitionDelay = 500 + i * 30 + "ms";
            n.style.opacity = 1;
          });
        }));
      }
      firstDraw = false;
    } else {
      // Filter change: glide each band's point from its old value to its new one.
      const from = shown;
      animate(650, (e) => {
        const mix = (a, b) => a.map((y, i) => (b[i] == null ? null : y == null ? b[i] : y + (b[i] - y) * e));
        drawLines({ air: mix(from.air, next.air), city: mix(from.city, next.city), n: next.n });
      }, () => { shown = next; drawLines(shown); });
    }
    updateReadout();
    renderBandsTable(bands);
  }

  // ---------------------------------------------------------------- readout
  const R = {
    air: $("#ro-air"), airN: $("#ro-air-n"), city: $("#ro-city"), cityN: $("#ro-city-n"),
    gap: $("#ro-gap"), ci: $("#ro-ci"), say: $("#ro-say"), range: $("#ro-range"), bonus: $("#ro-bonus"),
  };
  let lastGap = 0;
  function updateReadout() {
    const trips = TRIPS.filter((t) => inGroup(t) && t.km >= state.lo && t.km < state.hi);
    const a = summary(trips.filter((t) => t.air).map((t) => t.eph));
    const c = summary(trips.filter((t) => !t.air).map((t) => t.eph));
    R.range.textContent = `${state.lo}–${state.hi} km, ${data.hourGroups[state.group].label.toLowerCase()}`;
    R.air.textContent = a.n ? money(a.mean) : "–";
    R.city.textContent = c.n ? money(c.mean) : "–";
    R.airN.textContent = `${intf(a.n)} trips`;
    R.cityN.textContent = `${intf(c.n)} trips`;
    if (a.n < MIN_N || c.n < MIN_N) {
      R.gap.textContent = "–"; R.gap.className = "v num";
      R.ci.textContent = "";
      const few = a.n < MIN_N && c.n < MIN_N ? "airport or city" : a.n < MIN_N ? "airport" : "city";
      R.say.textContent = `Too few ${few} trips here to compare (needs ${MIN_N} of each). Widen the range.`;
      R.bonus.textContent = "";
      return;
    }
    const w = welch(a, c);
    R.gap.className = "v num " + (w.diff < 0 ? "neg" : "pos");
    const from = lastGap; lastGap = w.diff;
    tweenText(R.gap, from, w.diff, 450, (v) => money(v, true) + "/hr");
    R.ci.textContent = `95% CI ${money(w.lo, true)} to ${money(w.hi, true)}`;
    R.say.textContent = w.hi < 0 ? "Airport trips earn less per hour here, by more than chance would explain."
      : w.lo > 0 ? "Airport trips earn more per hour here, by more than chance would explain."
      : "No clear difference in this range: the interval includes zero.";
    if (state.bonus > 0) {
      const after = w.diff + state.bonus;
      R.bonus.textContent = after < 0
        ? `A $${state.bonus}/hr airport bonus still leaves airport trips ${money(-after)}/hr behind.`
        : `A $${state.bonus}/hr bonus would put airport trips ${money(after)}/hr ahead, paid for by the company.`;
    } else {
      R.bonus.textContent = w.diff < 0 ? `Break-even airport bonus here: about ${money(-w.diff)}/hr.` : "";
    }
  }

  // --------------------------------------------------------------- controls
  const lo = $("#rng-lo"), hi = $("#rng-hi"), fill = $("#rng-fill"), rlab = $("#rng-lab");
  const bonus = $("#bonus"), bfill = $("#bonus-fill"), blab = $("#bonus-lab");
  function syncRange() {
    let a = +lo.value, b = +hi.value;
    if (b - a < 5) { if (document.activeElement === lo || host.getRootNode().activeElement === lo) a = b - 5; else b = a + 5; }
    a = Math.max(0, a); b = Math.min(45, b);
    lo.value = a; hi.value = b; state.lo = a; state.hi = b;
    fill.style.left = (a / 45) * 100 + "%"; fill.style.right = (100 - (b / 45) * 100) + "%";
    rlab.textContent = `${a}–${b} km`;
  }
  function syncBonus() {
    state.bonus = +bonus.value;
    bfill.style.left = "0"; bfill.style.right = (100 - (state.bonus / 25) * 100) + "%";
    blab.textContent = state.bonus ? `+$${state.bonus}/hr` : "None";
  }
  for (const inp of [lo, hi]) inp.addEventListener("input", () => { syncRange(); drawBand(); updateReadout(); markBands(); });
  bonus.addEventListener("input", () => { syncBonus(); drawLines(shown); updateReadout(); });
  const pickGroup = segGroup($("#hours"), (i) => {
    if (i === state.group) return;
    state.group = i; drawTrips(); drawDistribution(true); updateExplorer(true);
  });
  const chip = $("#trips-chip");
  chip.addEventListener("click", () => {
    const on = chip.getAttribute("aria-pressed") !== "true";
    chip.setAttribute("aria-pressed", on); ebox.classList.toggle("show-trips", on);
  });
  $("#reset").addEventListener("click", () => {
    lo.value = DEFAULT.lo; hi.value = DEFAULT.hi; bonus.value = 0;
    syncRange(); syncBonus(); drawBand();
    if (state.group !== 0) { pickGroup(0); } else { drawLines(shown); updateReadout(); markBands(); }
  });

  // ------------------------------------------------------------ bands table
  const tbody = $("#bands-body");
  let lastBands = [];
  function renderBandsTable(bands) {
    lastBands = bands;
    const rows = [...bands].sort((p, q) => {
      const k = state.sortKey;
      const v = (r) => (k === "bin" ? r.bin : k === "gap" ? (r.gap ?? Infinity * state.sortDir)
        : k === "air" ? (r.air.n ? r.air.mean : -1) : (r.city.n ? r.city.mean : -1));
      return (v(p) - v(q)) * state.sortDir;
    });
    tbody.innerHTML = rows.map((r) => {
      const cell = (s) => (s.n ? `${money(s.mean)} <span style="color:var(--faint)">(${intf(s.n)})</span>` : "–");
      const g = r.ok ? `<b style="color:${r.gap < 0 ? "var(--air)" : "var(--city)"}">${money(r.gap, true)}</b>` : "too few trips to compare";
      return `<tr data-bin="${r.bin}" class="${r.ok ? "" : "dim"}"><td>${r.label}</td><td class="r">${cell(r.air)}</td>`
        + `<td class="r">${cell(r.city)}</td><td class="r">${g}</td></tr>`;
    }).join("");
    markBands();
  }
  function markBands() {
    tbody.querySelectorAll("tr").forEach((tr) => {
      const b = +tr.dataset.bin;
      tr.classList.toggle("inband", b >= state.lo && b + 5 <= state.hi);
    });
  }
  $$("#bands th.sort").forEach((th) => th.addEventListener("click", () => {
    const k = th.dataset.key;
    state.sortDir = state.sortKey === k ? -state.sortDir : 1;
    state.sortKey = k;
    $$("#bands th.sort").forEach((o) => o.removeAttribute("aria-sort"));
    th.setAttribute("aria-sort", state.sortDir > 0 ? "ascending" : "descending");
    renderBandsTable(lastBands);
  }));

  // ------------------------------------------------------------ model switcher
  const mbox = $("#model-chart");
  const mtip = tooltip(mbox);
  const models = data.models;
  let M = null, curModel = 0;
  function buildModel() {
    mbox.querySelector("svg")?.remove();
    const W = mbox.clientWidth, H = 96, m = { l: 10, r: 14, t: 18, b: 26 }, y = 48;
    const X = (v) => m.l + ((v - data.flip.min) / (data.flip.max - data.flip.min)) * (W - m.l - m.r);
    const svg = svgEl("svg", { width: W, height: H, role: "img", "aria-label": data.flip.aria });
    mbox.insertBefore(svg, mbox.firstChild);
    const ax = svgEl("g", { class: "axis" }, svg);
    for (const v of data.flip.ticks) {
      svgEl("line", { class: "gridline", x1: X(v), x2: X(v), y1: m.t, y2: H - m.b }, ax);
      svgEl("text", { x: X(v), y: H - 6, "text-anchor": "middle" }, ax).textContent = v === 0 ? "$0" : money(v, true).replace(".00", "");
    }
    svgEl("line", { class: "zero", x1: X(0), x2: X(0), y1: m.t - 8, y2: H - m.b }, svg);
    svgEl("text", { class: "bandlabel", x: X(0) + 5, y: m.t - 2 }, svg).textContent = "No difference";
    models.forEach((md, i) => {
      const g = svgEl("circle", { class: "ghostdot", cx: X(md.v), cy: y, r: 5, fill: md.v < 0 ? "var(--air)" : "var(--text)" }, svg);
      const hit = svgEl("circle", { class: "hit", cx: X(md.v), cy: y, r: 11 }, svg);
      hit.addEventListener("pointerenter", () => mtip.show(`<b>${md.label}</b><br>${money(md.v, true)} per hour`, X(md.v), y - 4));
      hit.addEventListener("pointerleave", () => mtip.hide());
      hit.addEventListener("click", () => pickModel(i));
    });
    const whisk = svgEl("line", { y1: y, y2: y, "stroke-width": 3, "stroke-linecap": "round" }, svg);
    const dot = svgEl("circle", { cy: y, r: 8, stroke: "var(--panel)", "stroke-width": 2 }, svg);
    M = { X, whisk, dot, at: { ...models[curModel] } };
    placeModel(M.at);
  }
  function placeModel(s) {
    const color = s.v < 0 ? "var(--air)" : "var(--text)";
    M.whisk.setAttribute("x1", M.X(s.lo)); M.whisk.setAttribute("x2", M.X(s.hi));
    M.whisk.setAttribute("stroke", color);
    M.dot.setAttribute("cx", M.X(s.v)); M.dot.setAttribute("fill", color);
    M.dot.style.filter = s.v < 0 ? "drop-shadow(0 0 6px var(--air-glow))" : "none";
  }
  const mval = $("#m-val"), mdet = $("#m-det"), mnote = $("#m-note");
  function showModelText(i, first) {
    const md = models[i];
    mval.style.color = md.v < 0 ? "var(--air)" : "var(--text)";
    if (first) mval.textContent = money(md.v, true) + "/hr";
    else tweenText(mval, models[curModel].v, md.v, 700, (v) => money(v, true) + "/hr");
    mdet.textContent = md.detail;
    mnote.classList.add("out");
    setTimeout(() => { mnote.textContent = md.note; mnote.classList.remove("out"); }, first ? 0 : 200);
  }
  const segModel = $("#models");
  const pickModelBtn = segGroup(segModel, (i) => {
    if (i === curModel) return;
    showModelText(i, false);
    const from = { ...M.at }, to = models[i];
    curModel = i;
    animate(900, (e) => {
      M.at = { v: from.v + (to.v - from.v) * e, lo: from.lo + (to.lo - from.lo) * e, hi: from.hi + (to.hi - from.hi) * e };
      placeModel(M.at);
    });
  });
  function pickModel(i) { pickModelBtn(i); }

  // --------------------------------------------------------------- compare
  const metrics = data.metrics;
  const cbars = $$("#compare .bar"), cvals = $$("#compare .val"), ctitle = $("#compare .mtitle");
  let curMetric = 0;
  function setMetric(i, first) {
    const mt = metrics[i], prev = metrics[curMetric];
    const top = Math.max(mt.air, mt.city);
    [mt.air, mt.city].forEach((v, k) => {
      const w = (v / top) * 68;
      cbars[k].style.width = w + "%"; cvals[k].style.left = w + "%";
      const from = first ? 0 : (mt.unit === prev.unit ? [prev.air, prev.city][k] : 0);
      tweenText(cvals[k], from, v, 800, (x) => fmt(x, mt.dec, mt.pre, mt.suf));
    });
    if (!first) {
      ctitle.classList.add("out");
      setTimeout(() => { ctitle.textContent = mt.title; ctitle.classList.remove("out"); }, 200);
    }
    curMetric = i;
  }
  segGroup($("#metrics"), (i) => { if (i !== curMetric) setMetric(i, false); });

  // ------------------------------------------------------------------ tabs
  const tabs = $$(".tabs button"), panes = $$(".pane");
  let residDrawn = false;
  segGroup($(".tabs"), (i) => {
    panes.forEach((p, k) => p.classList.toggle("on", k === i));
    if (panes[i].id === "pane-assume" && !residDrawn) { residDrawn = true; drawResiduals(); }
  });
  tabs[0].setAttribute("aria-selected", "true");
  panes[0].classList.add("on");

  function drawResiduals() {
    const sbox = $("#resid-scatter"), hbox = $("#resid-hist");
    const W = sbox.clientWidth, H = 230, m = { l: 40, r: 8, t: 8, b: 30 };
    const xs = TRIPS.map((t) => t.fit), ys = TRIPS.map((t) => t.res);
    const x0 = Math.floor(Math.min(...xs) / 10) * 10, x1 = Math.ceil(Math.max(...xs) / 10) * 10;
    const y0 = -60, y1 = 160;
    const X = (v) => m.l + ((v - x0) / (x1 - x0)) * (W - m.l - m.r);
    const Y = (v) => H - m.b - ((v - y0) / (y1 - y0)) * (H - m.t - m.b);
    const s = svgEl("svg", { width: W, height: H, role: "img", "aria-label": "Residuals against predicted earnings per hour, Model B" }, sbox);
    const ax = svgEl("g", { class: "axis" }, s);
    for (let v = -50; v <= 150; v += 50) {
      svgEl("line", { class: v === 0 ? "zero" : "gridline", x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v) }, ax);
      svgEl("text", { x: m.l - 6, y: Y(v) + 4, "text-anchor": "end" }, ax).textContent = "$" + v;
    }
    for (let v = x0; v <= x1; v += 20) svgEl("text", { x: X(v), y: H - 12, "text-anchor": "middle" }, ax).textContent = "$" + v;
    svgEl("text", { x: W - m.r, y: H, "text-anchor": "end" }, ax).textContent = "Predicted $/hr";
    for (const t of TRIPS) {
      if (t.res < y0 || t.res > y1) continue;
      svgEl("circle", { class: "res " + (t.air ? "air" : "city"), cx: X(t.fit), cy: Y(t.res), r: 1.6 }, s);
    }
    // Histogram, $10 bins.
    const counts = new Map();
    for (const r of ys) { const b = Math.floor(r / 10) * 10; counts.set(b, (counts.get(b) || 0) + 1); }
    const bins = [...counts.keys()].sort((a, b) => a - b);
    const hx0 = bins[0], hx1 = bins[bins.length - 1] + 10, cmax = Math.max(...counts.values());
    const HX = (v) => m.l + ((v - hx0) / (hx1 - hx0)) * (W - m.l - m.r);
    const HY = (v) => H - m.b - (v / cmax) * (H - m.t - m.b);
    const h = svgEl("svg", { width: W, height: H, role: "img", "aria-label": "Histogram of Model B residuals" }, hbox);
    const hax = svgEl("g", { class: "axis" }, h);
    for (let v = 0; v <= cmax; v += 400) {
      svgEl("line", { class: "gridline", x1: m.l, x2: W - m.r, y1: HY(v), y2: HY(v) }, hax);
      svgEl("text", { x: m.l - 6, y: HY(v) + 4, "text-anchor": "end" }, hax).textContent = intf(v);
    }
    for (let v = Math.ceil(hx0 / 50) * 50; v <= hx1; v += 50) svgEl("text", { x: HX(v), y: H - 12, "text-anchor": "middle" }, hax).textContent = "$" + v;
    svgEl("text", { x: W - m.r, y: H, "text-anchor": "end" }, hax).textContent = "Residual ($/hr)";
    bins.forEach((b, i) => {
      const r = svgEl("rect", { class: "hbar", x: HX(b) + 1, width: Math.max(1, HX(b + 10) - HX(b) - 2), y: HY(0), height: 0, rx: 2 }, h);
      const c = counts.get(b);
      animate(700, (e) => { r.setAttribute("y", HY(c * e)); r.setAttribute("height", HY(0) - HY(c * e)); });
    });
  }

  // ------------------------------------------------------------------ start
  syncRange(); syncBonus();
  buildExplorer();
  buildModel();
  showModelText(0, true);
  onResize(ebox, () => { const c = shownCounts; buildExplorer(); if (c) { shownCounts = c; drawDistribution(true); } drawLines(shown); });
  onResize(mbox, buildModel);

  requestAnimationFrame(() => {
    host.classList.add("ready");
    updateExplorer(false);
    if (E.pendingDist) { E.pendingDist(); E.pendingDist = null; }
    setMetric(0, true);
    $$("[data-count]").forEach((n) => {
      const v = +n.dataset.count, dec = +n.dataset.dec;
      tweenText(n, 0, v, 1100, (x) => fmt(x, dec, n.dataset.pre || "", n.dataset.suf || ""));
    });
  });

  return () => cleanups.forEach((f) => f());
}
