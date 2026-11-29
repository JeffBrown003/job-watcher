// Shared code for all pages: navigation, data loading, CSV parsing, date helpers, service worker.
"use strict";

const JW = (() => {
  const NAV = [
    ["index.html", "Today"],
    ["browse.html", "Browse"],
    ["market.html", "Market"],
  ];

  function renderNav() {
    const here = location.pathname.split("/").pop() || "index.html";
    const links = NAV.map(([href, label]) =>
      `<a href="${href}"${href === here ? ' aria-current="page"' : ""}>${label}</a>`).join("");
    document.getElementById("nav").innerHTML =
      `<div class="nav-inner"><a class="brand" href="index.html">Job <span>Watcher</span></a>` +
      `<nav class="nav-links">${links}</nav></div>`;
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
  registerSW();
  window.addEventListener("offline", offlineNotice);

  return { loadData, parseCSV, daysBetween, dateRange, fmtDate, esc, safeUrl, showError, offlineNotice, toMs };
})();
