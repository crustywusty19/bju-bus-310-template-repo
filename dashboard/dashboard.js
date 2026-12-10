// Dashboard component. app.py builds the text (so every number is formatted in one place)
// and passes the chart numbers; this file only draws and animates.
// Motion rules: one ease-out curve, nothing bounces, everything respects reduced motion.

const NS = "http://www.w3.org/2000/svg";
const EASE = (t) => 1 - Math.pow(1 - t, 4);

function svgEl(tag, attrs, parent) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (parent) parent.appendChild(e);
  return e;
}

function fmt(v, dec, pre, suf) {
  return pre + v.toLocaleString("en-US", { minimumFractionDigits: dec, maximumFractionDigits: dec }) + suf;
}

function money(v, signed) {
  const s = "$" + Math.abs(v).toFixed(2);
  if (signed) return (v >= 0 ? "+" : "−") + s;
  return (v < 0 ? "−" : "") + s;
}

export default function (component) {
  const { data, parentElement } = component;
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const cleanups = [];

  let host = parentElement.querySelector(".dash");
  if (!host) {
    host = document.createElement("div");
    host.className = "dash";
    parentElement.appendChild(host);
  }
  host.innerHTML = data.html;
  const $ = (sel) => host.querySelector(sel);

  // Count a number up (or between two values) in step with its bar.
  function tween(node, from, to, ms) {
    const dec = +node.dataset.dec, pre = node.dataset.pre || "", suf = node.dataset.suf || "";
    if (reduce) { node.textContent = fmt(to, dec, pre, suf); return; }
    const t0 = performance.now();
    const step = (now) => {
      const t = Math.min(1, (now - t0) / ms);
      node.textContent = fmt(from + (to - from) * EASE(t), dec, pre, suf);
      if (t < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }

  // ---------------------------------------------------------------- tooltip
  function tooltip(box) {
    const tip = document.createElement("div");
    tip.className = "tip";
    tip.setAttribute("role", "status");
    box.appendChild(tip);
    return {
      show(html, x, y) {
        tip.innerHTML = html;
        const w = tip.offsetWidth, bw = box.clientWidth;
        tip.style.left = Math.max(0, Math.min(bw - w, x - w / 2)) + "px";
        tip.style.top = (y - tip.offsetHeight - 14) + "px";
        tip.classList.add("on");
      },
      hide() { tip.classList.remove("on"); },
    };
  }

  // ------------------------------------------------- same-distance line chart
  function distanceChart(box) {
    const d = data.distance;
    const tip = tooltip(box);
    let played = false, svg = null;

    function draw() {
      if (svg) svg.remove();
      const W = box.clientWidth, H = W < 520 ? 290 : 330;
      const m = { l: 44, r: W < 520 ? 70 : 96, t: 28, b: 40 };
      const X = (v) => m.l + (v / 45) * (W - m.l - m.r);
      const Y = (v) => H - m.b - (v / d.ymax) * (H - m.t - m.b);
      svg = svgEl("svg", { width: W, height: H, role: "img", "aria-label": d.aria });
      box.insertBefore(svg, box.firstChild);

      const clip = "c" + Math.random().toString(36).slice(2);
      svgEl("rect", { x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b },
        svgEl("clipPath", { id: clip }, svgEl("defs", {}, svg)));

      svgEl("rect", { class: "band", x: X(15), y: m.t, width: X(25) - X(15), height: H - m.t - m.b }, svg);
      const bl = svgEl("text", { class: "bandlabel", x: X(20), y: m.t - 9, "text-anchor": "middle" }, svg);
      bl.textContent = "Both kinds of trips";

      const ax = svgEl("g", { class: "axis" }, svg);
      for (let v = 0; v <= d.ymax; v += d.ystep) {
        svgEl("line", { class: "gridline", x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v) }, ax);
        const t = svgEl("text", { x: m.l - 8, y: Y(v) + 4, "text-anchor": "end" }, ax);
        t.textContent = "$" + v;
      }
      for (let v = 0; v <= 45; v += W < 520 ? 15 : 5) {
        const t = svgEl("text", { x: X(v), y: H - m.b + 18, "text-anchor": "middle" }, ax);
        t.textContent = v;
      }
      const xt = svgEl("text", { x: X(45), y: H - 4, "text-anchor": "end" }, ax);
      xt.textContent = "Trip distance (km)";

      const trips = svgEl("g", { class: "trips", "clip-path": `url(#${clip})` }, svg);
      for (const [km, eph, air] of d.trips) {
        svgEl("circle", { class: "trip " + (air ? "air" : "city"), cx: X(km), cy: Y(eph), r: 1.8 }, trips);
      }

      const lines = [], pts = [];
      for (const s of d.series) {
        const path = "M" + s.points.map((p) => X(p.x) + "," + Y(p.y)).join("L");
        const line = svgEl("path", { class: "line " + s.cls, d: path }, svg);
        lines.push(line);
      }
      for (const s of d.series) {
        const last = s.points[s.points.length - 1];
        const lab = svgEl("text", { class: "endlabel fade" + (played || reduce ? "" : " fading"),
          x: X(last.x) + s.dx, y: Y(last.y) + 4 + s.dy, "text-anchor": s.anchor }, svg);
        lab.textContent = s.name;
        lab.style.fill = s.cls === "air" ? "var(--air)" : "var(--city)";
        pts.push(lab);
        for (const p of s.points) {
          const c = svgEl("circle", { class: "pt " + s.cls, cx: X(p.x), cy: Y(p.y), r: 6 }, svg);
          const hit = svgEl("circle", { class: "hit", cx: X(p.x), cy: Y(p.y), r: 11, tabindex: 0,
            "aria-label": `${s.name}, ${p.label}: ${money(p.y)} per hour, ${p.n} trips` }, svg);
          const on = () => {
            c.classList.add("hot");
            tip.show(`<b>${s.name}, ${p.label}</b><br>${money(p.y)} per hour on average<br>${p.n.toLocaleString("en-US")} trips`,
              X(p.x), Y(p.y));
          };
          const off = () => { c.classList.remove("hot"); tip.hide(); };
          hit.addEventListener("pointerenter", on);
          hit.addEventListener("pointerleave", off);
          hit.addEventListener("focus", on);
          hit.addEventListener("blur", off);
        }
      }

      if (!played && !reduce) {
        for (const l of lines) {
          const len = l.getTotalLength();
          l.style.strokeDasharray = len;
          l.style.strokeDashoffset = len;
        }
      } else {
        box.classList.add("drawn");
      }
      svg._lines = lines; svg._labels = pts;
    }

    function play() {
      if (played) return;
      played = true;
      if (reduce) { box.classList.add("drawn"); return; }
      requestAnimationFrame(() => {
        svg._lines.forEach((l) => { l.style.strokeDashoffset = 0; });
        box.classList.add("drawn");
        setTimeout(() => svg._labels.forEach((t) => t.classList.remove("fading")), 900);
        setTimeout(() => svg._lines.forEach((l) => { l.style.strokeDasharray = "none"; }), 1700);
      });
    }

    draw();
    let lastW = box.clientWidth;
    const ro = new ResizeObserver(() => {
      if (Math.abs(box.clientWidth - lastW) < 2) return;
      lastW = box.clientWidth;
      draw();
    });
    ro.observe(box);
    cleanups.push(() => ro.disconnect());

    const chip = $(".chip");
    chip.addEventListener("click", () => {
      const on = chip.getAttribute("aria-pressed") !== "true";
      chip.setAttribute("aria-pressed", on);
      box.classList.toggle("show-trips", on);
    });
    return play;
  }

  // ------------------------------------------------------------- flip chart
  function flipChart(box) {
    const rows = data.flip.rows;
    const tip = tooltip(box);
    let played = false, svg = null;

    function draw() {
      if (svg) svg.remove();
      const W = box.clientWidth, rowH = 64, m = { l: 8, r: 16, t: 30, b: 34 };
      const H = m.t + rows.length * rowH + m.b;
      const X = (v) => m.l + ((v - data.flip.min) / (data.flip.max - data.flip.min)) * (W - m.l - m.r);
      svg = svgEl("svg", { width: W, height: H, role: "img", "aria-label": data.flip.aria });
      box.insertBefore(svg, box.firstChild);

      const ax = svgEl("g", { class: "axis" }, svg);
      for (const v of data.flip.ticks) {
        svgEl("line", { class: "gridline", x1: X(v), x2: X(v), y1: m.t - 6, y2: H - m.b }, ax);
        const t = svgEl("text", { x: X(v), y: H - m.b + 18, "text-anchor": "middle" }, ax);
        t.textContent = v === 0 ? "$0" : money(v, true).replace(".00", "");
      }
      svgEl("line", { class: "zero", x1: X(0), x2: X(0), y1: m.t - 14, y2: H - m.b }, svg);
      const zl = svgEl("text", { class: "bandlabel", x: X(0) + 6, y: m.t - 12 }, svg);
      zl.textContent = "No difference";

      const g0 = X(rows[0].v);
      rows.forEach((r, i) => {
        const y = m.t + i * rowH + 36;
        const color = r.cls === "air" ? "var(--air)" : "var(--ink)";
        const lab = svgEl("text", { class: "rowlabel", x: m.l, y: y - 17 }, svg);
        lab.textContent = r.label + "  ";
        const val = svgEl("tspan", { class: "vlabel" + (i ? " b" : "") }, lab);
        val.textContent = money(r.v, true) + "/hr";
        val.style.fill = color;
        const g = svgEl("g", { class: "row" }, svg);
        svgEl("line", { class: "whisk" + (i ? " b" : ""), x1: X(r.lo), x2: X(r.hi), y1: y, y2: y, stroke: color }, g);
        const dot = svgEl("g", { class: "flipdot" }, g);
        svgEl("circle", { cx: X(r.v), cy: y, r: 8, fill: color, stroke: "#fff", "stroke-width": 2 }, dot);
        if (i > 0 && !played && !reduce) {
          dot.style.transform = `translateX(${g0 - X(r.v)}px)`;
          dot.style.opacity = 0;
        }
        if (i > 0) dot.style.transitionDelay = (400 + (i - 1) * 450) + "ms";
        const hit = svgEl("rect", { class: "hit", x: m.l, y: y - 26, width: W - m.l, height: 44, tabindex: 0,
          "aria-label": `${r.label}: ${money(r.v, true)} per hour, 95% CI ${money(r.lo)} to ${money(r.hi)}` }, svg);
        const on = () => tip.show(`<b>${r.label}</b><br>${money(r.v, true)} per hour<br>95% CI ${money(r.lo)} to ${money(r.hi)}`,
          X(r.v), y);
        hit.addEventListener("pointerenter", on);
        hit.addEventListener("pointerleave", () => tip.hide());
        hit.addEventListener("focus", on);
        hit.addEventListener("blur", () => tip.hide());
        g._dot = dot;
      });
      if (played || reduce) box.classList.add("drawn");
    }

    function play() {
      if (played) return;
      played = true;
      box.classList.add("drawn");
      if (reduce) return;
      requestAnimationFrame(() => requestAnimationFrame(() => {
        svg.querySelectorAll(".flipdot").forEach((dot) => {
          dot.style.transform = "translateX(0)";
          dot.style.opacity = 1;
        });
      }));
    }

    draw();
    let lastW = box.clientWidth;
    const ro = new ResizeObserver(() => {
      if (Math.abs(box.clientWidth - lastW) < 2) return;
      lastW = box.clientWidth;
      draw();
    });
    ro.observe(box);
    cleanups.push(() => ro.disconnect());
    return play;
  }

  // -------------------------------------------------- bars with a metric switch
  function metricBars(panel) {
    const metrics = data.metrics;
    const buttons = [...panel.querySelectorAll(".seg button")];
    const title = panel.querySelector(".mtitle");
    const bars = [...panel.querySelectorAll(".bar")];
    const vals = [...panel.querySelectorAll(".val")];
    let cur = 0, shown = false;

    function set(i, first) {
      const mt = metrics[i], prev = metrics[cur];
      const top = Math.max(mt.air, mt.city);
      [mt.air, mt.city].forEach((v, k) => {
        const w = (v / top) * 70;
        bars[k].style.width = w + "%";
        vals[k].style.left = w + "%";
        vals[k].dataset.dec = mt.dec; vals[k].dataset.pre = mt.pre; vals[k].dataset.suf = mt.suf;
        const from = first ? 0 : (mt.unit === prev.unit ? [prev.air, prev.city][k] : 0);
        tween(vals[k], from, v, 900);
      });
      if (!first) {
        title.classList.add("out");
        setTimeout(() => { title.textContent = mt.title; title.classList.remove("out"); }, 220);
      }
      buttons.forEach((b, k) => b.setAttribute("aria-selected", k === i));
      cur = i;
    }
    buttons.forEach((b, i) => b.addEventListener("click", () => { if (shown && i !== cur) set(i, false); }));
    // Arrow keys move between the options, like a native radio group.
    panel.querySelector(".seg").addEventListener("keydown", (e) => {
      if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
      const n = (cur + (e.key === "ArrowRight" ? 1 : -1) + buttons.length) % buttons.length;
      buttons[n].focus(); buttons[n].click();
    });
    return () => { if (!shown) { shown = true; set(0, true); } };
  }

  // Plain bars (cancellations): width from data-w, number counts up beside it.
  function plainBars(panel) {
    return () => panel.querySelectorAll(".bar[data-w]").forEach((b) => {
      b.style.width = b.dataset.w + "%";
      const v = b.parentElement.querySelector(".val");
      v.style.left = b.dataset.w + "%";
      tween(v, 0, +v.dataset.count, 900);
    });
  }

  function countUps(panel) {
    return () => panel.querySelectorAll(".stat [data-count], .stop [data-count]")
      .forEach((n) => tween(n, 0, +n.dataset.count, 1200));
  }

  // ----------------------------------------------------- wire up and observe
  const plays = new Map();
  const add = (node, fn) => { if (!plays.has(node)) plays.set(node, []); plays.get(node).push(fn); };

  const route = $(".route");
  add(route, countUps(route));
  add($("#p-dist"), distanceChart($("#dist")));
  add($("#p-flip"), flipChart($("#flip")));
  add($("#p-metric"), metricBars($("#p-metric")));
  add($("#p-tests"), countUps($("#p-tests")));
  add($("#p-cancel"), plainBars($("#p-cancel")));

  const io = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      e.target.classList.add("in");
      (plays.get(e.target) || []).forEach((fn) => fn());
      io.unobserve(e.target);
    }
  }, { threshold: 0.2 });
  host.querySelectorAll(".reveal, .route").forEach((n) => io.observe(n));
  cleanups.push(() => io.disconnect());

  return () => cleanups.forEach((f) => f());
}
