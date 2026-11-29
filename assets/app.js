// Shared code for all pages: navigation, data loading, CSV parsing, date helpers, service worker.
"use strict";

const JW = (() => {
  const NAV = [
    ["index.html", "Today"],
    ["browse.html", "Browse"],
    ["market.html", "Market"],
    ["tracker.html", "My Tracker"],
  ];

  // ---------- shortlist + application tracker (stored in this browser) ----------
  const SL_KEY = "jobwatcher.shortlist", TR_KEY = "jobwatcher.tracker";
  const readJSON = (k, d) => { try { const v = JSON.parse(localStorage.getItem(k)); return v ?? d; } catch { return d; } };
  const writeJSON = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} };
  const shortlist = () => new Set(readJSON(SL_KEY, []));
  const tracker = () => readJSON(TR_KEY, {});
  const snap = r => r ? { posting_id: r.posting_id, title: r.title, employer: r.employer, location: r.location, url: r.url, in_role: r.in_role } : undefined;
  function track(id, row) {
    const sl = shortlist(); sl.add(id); writeJSON(SL_KEY, [...sl]);
    const tr = tracker();
    tr[id] = { status: "saved", interest: 0, deadline: "", notes: "", saved: new Date().toISOString().slice(0, 10), ...tr[id], snapshot: snap(row) || (tr[id] || {}).snapshot };
    writeJSON(TR_KEY, tr);
  }
  function untrack(id) {
    const sl = shortlist(); sl.delete(id); writeJSON(SL_KEY, [...sl]);
    const tr = tracker(); delete tr[id]; writeJSON(TR_KEY, tr);
  }
  function updateTracked(id, patch, row) {
    if (!shortlist().has(id)) track(id, row);
    const tr = tracker();
    tr[id] = { ...tr[id], ...patch };
    writeJSON(TR_KEY, tr);
  }

  function renderNav() {
    const here = location.pathname.split("/").pop() || "index.html";
    const links = NAV.map(([href, label]) =>
      `<a href="${href}"${href === here ? ' aria-current="page"' : ""}>${label}</a>`).join("");
    document.getElementById("nav").innerHTML =
      `<div class="nav-inner"><a class="brand" href="index.html"><span class="logo">🔭</span>Job&nbsp;<span>Watcher</span></a>` +
      `<span class="live-dot" id="live-dot">Live · updates daily</span>` +
      `<nav class="nav-links">${links}</nav></div>`;
  }

  // ---------- eye candy ----------
  const reduced = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Animated aurora background + drifting constellation particles.
  function renderBackground() {
    const fx = document.createElement("div");
    fx.className = "fx";
    fx.setAttribute("aria-hidden", "true");
    fx.innerHTML = '<div class="grid"></div><div class="blob b1"></div><div class="blob b2"></div>' +
      '<div class="blob b3"></div><div class="blob b4"></div><canvas></canvas><div class="noise"></div>';
    document.body.prepend(fx);
    if (reduced) return;
    const cv = fx.querySelector("canvas"), ctx = cv.getContext("2d");
    const COLORS = ["#36f1cd", "#8b5cf6", "#ff6b9d", "#ffd166", "#7aa7ff"];
    let W, H, pts = [], mouse = { x: -1e4, y: -1e4 };
    function size() {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      W = cv.width = innerWidth * dpr; H = cv.height = innerHeight * dpr;
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      const n = Math.round(Math.min(90, (innerWidth * innerHeight) / 16000));
      pts = Array.from({ length: n }, () => ({
        x: Math.random() * W, y: Math.random() * H,
        vx: (Math.random() - .5) * .35 * dpr, vy: (Math.random() - .5) * .35 * dpr,
        r: (Math.random() * 1.6 + .6) * dpr, c: COLORS[Math.floor(Math.random() * COLORS.length)],
      }));
      size.dpr = dpr;
    }
    addEventListener("resize", size);
    addEventListener("pointermove", e => { mouse.x = e.clientX * size.dpr; mouse.y = e.clientY * size.dpr; });
    size();
    (function tick() {
      ctx.clearRect(0, 0, W, H);
      const link = 130 * size.dpr;
      for (const p of pts) {
        p.x += p.vx; p.y += p.vy;
        if (p.x < 0 || p.x > W) p.vx *= -1;
        if (p.y < 0 || p.y > H) p.vy *= -1;
        const mdx = p.x - mouse.x, mdy = p.y - mouse.y, md = Math.hypot(mdx, mdy);
        if (md < 120 * size.dpr) { p.x += mdx / md * 1.2; p.y += mdy / md * 1.2; }
      }
      for (let i = 0; i < pts.length; i++) {
        for (let j = i + 1; j < pts.length; j++) {
          const a = pts[i], b = pts[j], d = Math.hypot(a.x - b.x, a.y - b.y);
          if (d < link) {
            ctx.strokeStyle = `rgba(150,170,255,${(1 - d / link) * .22})`;
            ctx.lineWidth = size.dpr * .7;
            ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
          }
        }
      }
      for (const p of pts) {
        ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
        ctx.fillStyle = p.c; ctx.shadowColor = p.c; ctx.shadowBlur = 12 * size.dpr; ctx.fill();
      }
      ctx.shadowBlur = 0;
      requestAnimationFrame(tick);
    })();
  }

  // Count a number up from 0 with an ease-out.
  function countUp(el, target, ms = 1400) {
    const nf = new Intl.NumberFormat();
    target = Number(target) || 0;
    if (reduced || target === 0) { el.textContent = nf.format(target); return; }
    const t0 = performance.now();
    (function step(now) {
      const k = Math.min(1, (now - t0) / ms), e = 1 - Math.pow(1 - k, 4);
      el.textContent = nf.format(Math.round(target * e));
      if (k < 1) requestAnimationFrame(step);
    })(t0);
  }

  // Emoji/sparkle burst at an element (used when starring a posting).
  function burst(el, glyphs = ["★", "✦", "✨", "⭐", "💫"]) {
    if (reduced || !el) return;
    const r = el.getBoundingClientRect(), cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    for (let i = 0; i < 16; i++) {
      const s = document.createElement("span");
      s.className = "spark";
      s.textContent = glyphs[i % glyphs.length];
      const ang = (Math.PI * 2 * i) / 16 + Math.random() * .4, dist = 40 + Math.random() * 60;
      s.style.left = cx + "px"; s.style.top = cy + "px";
      s.style.color = ["#ffd166", "#36f1cd", "#ff6b9d", "#8b5cf6"][i % 4];
      s.style.setProperty("--dx", Math.cos(ang) * dist + "px");
      s.style.setProperty("--dy", Math.sin(ang) * dist + "px");
      s.style.setProperty("--rot", (Math.random() * 360 - 180) + "deg");
      document.body.appendChild(s);
      setTimeout(() => s.remove(), 950);
    }
  }

  let toastTimer;
  function toast(msg) {
    let t = document.querySelector(".toast");
    if (!t) { t = document.createElement("div"); t.className = "toast"; t.setAttribute("role", "status"); document.body.appendChild(t); }
    t.textContent = msg;
    requestAnimationFrame(() => t.classList.add("show"));
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => t.classList.remove("show"), 1800);
  }

  // Fade sections in as they scroll into view.
  function reveal() {
    const els = document.querySelectorAll(".card, .stat, .hero");
    if (reduced || !("IntersectionObserver" in window)) return;
    const io = new IntersectionObserver(entries => entries.forEach(e => {
      if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); }
    }), { threshold: .08 });
    els.forEach((el, i) => { el.classList.add("reveal"); el.style.transitionDelay = Math.min(i * 60, 360) + "ms"; io.observe(el); });
  }

  // RFC 4180 CSV parser (quoted fields, embedded commas/quotes/newlines).
  function parseCSV(text) {
    const rows = [];
    let row = [], field = "", i = 0, q = false;
    while (i < text.length) {
      const c = text[i];
      if (q) {
        if (c === '"') {
          if (text[i + 1] === '"') { field += '"'; i += 2; continue; }
          q = false; i++; continue;
        }
        field += c; i++; continue;
      }
      if (c === '"') { q = true; i++; continue; }
      if (c === ",") { row.push(field); field = ""; i++; continue; }
      if (c === "\r") { i++; continue; }
      if (c === "\n") { row.push(field); rows.push(row); row = []; field = ""; i++; continue; }
      field += c; i++;
    }
    if (field !== "" || row.length) { row.push(field); rows.push(row); }
    const head = rows.shift() || [];
    return rows.filter(r => r.length === head.length).map(r => {
      const o = {};
      head.forEach((h, k) => { o[h] = r[k]; });
      o.in_role = o.in_role === "true";
      o.first_run = o.first_run === "true";
      return o;
    });
  }

  async function getText(url) {
    // Network first (the service worker falls back to the cached copy when offline).
    const res = await fetch(url, { cache: "no-store" });
    if (!res.ok) throw new Error(`${url}: HTTP ${res.status}`);
    return res.text();
  }

  async function loadData() {
    const [statusText, csvText] = await Promise.all([getText("data/status.json"), getText("data/history.csv")]);
    const status = JSON.parse(statusText);
    const history = parseCSV(csvText);
    return { status, history, lastRun: lastRunDate(history, status) };
  }

  // The last run date as seen in the history file (latest last_seen or removed_date).
  function lastRunDate(history, status) {
    let max = "";
    for (const r of history) {
      if (r.last_seen > max) max = r.last_seen;
      if (r.removed_date > max) max = r.removed_date;
    }
    return max || (status && status.run_time ? status.run_time.slice(0, 10) : "");
  }

  const DAY = 86400000;
  const toMs = d => Date.parse(d + "T00:00:00Z");
  const daysBetween = (a, b) => Math.round((toMs(b) - toMs(a)) / DAY);
  function dateRange(start, end) {
    const out = [];
    for (let t = toMs(start); t <= toMs(end); t += DAY) out.push(new Date(t).toISOString().slice(0, 10));
    return out;
  }
  const fmtDate = d => d ? new Date(toMs(d)).toLocaleDateString(undefined, { month: "short", day: "numeric", timeZone: "UTC" }) : "";
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const safeUrl = u => /^https?:\/\//i.test(u || "") ? u : "#";

  function showError(err) {
    const b = document.getElementById("banner");
    if (!b) return;
    b.textContent = navigator.onLine
      ? `Could not load data: ${err.message}`
      : "You are offline and no saved copy of the data is available yet.";
    b.classList.add("show");
  }

  function offlineNotice() {
    const b = document.getElementById("banner");
    if (b && !navigator.onLine) {
      b.textContent = "You are offline — showing the last data this device loaded.";
      b.classList.add("show");
    }
  }

  function registerSW() {
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("sw.js").catch(() => {});
    }
  }

  renderNav();
  renderBackground();
  reveal();
  registerSW();
  window.addEventListener("offline", offlineNotice);

  return { loadData, parseCSV, daysBetween, dateRange, fmtDate, esc, safeUrl, showError, offlineNotice, toMs,
           countUp, burst, toast, reduced, shortlist, tracker, track, untrack, updateTracked };
})();
