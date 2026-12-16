"""Single-page web UI served by the API itself (no build step, no extra infrastructure)."""

CSP = (
    "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
    "connect-src 'self'; img-src data:; base-uri 'none'; form-action 'none'"
)

INDEX_HTML = r"""<!doctype html>
<html lang="hu">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>recon-tool</title>
<style>
  :root { --bg:#f6f7f9; --card:#fff; --ink:#1b2430; --mute:#5d6b7c; --line:#dde2e8;
          --accent:#1f5fbf; --ok:#1e7a45; --warn:#b45309; --bad:#b3261e; }
  * { box-sizing: border-box; }
  body { margin:0; background:var(--bg); color:var(--ink);
         font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif; }
  main { max-width:980px; margin:0 auto; padding:24px 16px 64px; }
  header { display:flex; justify-content:space-between; align-items:flex-start; gap:12px; }
  h1 { font-size:22px; margin:0 0 4px; }
  .sub { color:var(--mute); margin:0 0 20px; }
  .card { background:var(--card); border:1px solid var(--line); border-radius:10px;
          padding:18px; margin-bottom:16px; }
  .grid { display:grid; grid-template-columns:1fr 1fr; gap:16px; }
  @media (max-width:640px) { .grid { grid-template-columns:1fr; } }
  label { display:block; font-weight:600; margin-bottom:4px; }
  .hint { color:var(--mute); font-size:13px; margin-top:4px; }
  input[type=file], input[type=password], input[type=search], select {
    width:100%; padding:8px; border:1px solid var(--line); border-radius:6px; background:#fff;
    font:inherit; }
  button { font:inherit; border-radius:6px; border:1px solid var(--accent); padding:9px 16px;
           cursor:pointer; background:var(--accent); color:#fff; }
  button.secondary { background:#fff; color:var(--accent); }
  button:disabled { opacity:.5; cursor:default; }
  .row { display:flex; gap:10px; flex-wrap:wrap; align-items:center; margin-top:14px; }
  .lang button { padding:4px 10px; background:#fff; color:var(--mute); border-color:var(--line); }
  .lang button.on { color:#fff; background:var(--mute); }
  .stats { display:grid; grid-template-columns:repeat(3,1fr); gap:12px; }
  .stat { border:1px solid var(--line); border-radius:8px; padding:12px; }
  .stat b { display:block; font-size:24px; }
  .stat span { color:var(--mute); font-size:13px; }
  .chips { display:flex; flex-wrap:wrap; gap:8px; margin-top:14px; }
  .chip { border:1px solid var(--line); border-radius:999px; padding:3px 12px; font-size:13px;
          background:#fff; color:var(--ink); cursor:pointer; }
  .chip.on { background:var(--ink); color:#fff; border-color:var(--ink); }
  .ai { border-left:4px solid var(--accent); background:#eef4fd; padding:10px 14px;
        border-radius:4px; margin-top:14px; }
  .ai small { color:var(--mute); display:block; margin-bottom:2px; }
  .err { border-left:4px solid var(--bad); background:#fdeeee; padding:10px 14px; margin-top:14px;
         border-radius:4px; }
  .note { color:var(--warn); margin-top:10px; font-size:13px; }
  table { width:100%; border-collapse:collapse; margin-top:12px; font-size:14px; }
  th, td { text-align:left; padding:7px 8px; border-bottom:1px solid var(--line);
           vertical-align:top; }
  th { color:var(--mute); font-weight:600; white-space:nowrap; }
  td.num { text-align:right; font-variant-numeric:tabular-nums; white-space:nowrap; }
  .tag { display:inline-block; padding:1px 8px; border-radius:4px; font-size:12px; color:#fff; }
  .r0 { background:#1f5fbf; } .r1 { background:#7a3fb5; } .r2 { background:#b45309; }
  .r3 { background:#1e7a45; }
  .scroll { overflow-x:auto; }
  .hidden { display:none; }
</style>
</head>
<body>
<main>
  <header>
    <div>
      <h1 data-i="title"></h1>
      <p class="sub" data-i="sub"></p>
    </div>
    <div class="lang"><button id="l-hu">HU</button> <button id="l-en">EN</button></div>
  </header>

  <section class="card">
    <div class="grid">
      <div>
        <label for="bank" data-i="bank"></label>
        <input id="bank" type="file" accept=".csv,text/csv">
      </div>
      <div>
        <label for="ledger" data-i="ledger"></label>
        <input id="ledger" type="file" accept=".csv,text/csv">
      </div>
    </div>
    <p class="hint" data-i="format"></p>
    <div class="grid" style="margin-top:12px">
      <div>
        <label for="key" data-i="key"></label>
        <input id="key" type="password" autocomplete="off">
      </div>
      <div>
        <label>&nbsp;</label>
        <label style="font-weight:400"><input id="ai" type="checkbox"> <span data-i="ai"></span></label>
        <div class="hint" data-i="aihint"></div>
      </div>
    </div>
    <div class="row">
      <button id="run" data-i="run"></button>
      <button id="sample" class="secondary" data-i="sample"></button>
      <span id="busy" class="hint"></span>
    </div>
    <div id="error" class="err hidden"></div>
  </section>

  <section id="result" class="card hidden">
    <div class="stats">
      <div class="stat"><b id="s-rows"></b><span data-i="rows"></span></div>
      <div class="stat"><b id="s-disc"></b><span data-i="disc"></span></div>
      <div class="stat"><b id="s-rate"></b><span data-i="rate"></span></div>
    </div>
    <div id="aibox" class="ai hidden"><small data-i="aititle"></small><span id="aitext"></span></div>
    <div id="chips" class="chips"></div>
    <div class="row">
      <input id="q" type="search" style="max-width:280px">
      <button id="csv" class="secondary" data-i="csv"></button>
    </div>
    <div id="trunc" class="note hidden"></div>
    <div class="scroll">
      <table>
        <thead><tr>
          <th data-i="c_id"></th><th data-i="c_reason"></th>
          <th data-i="c_diff" style="text-align:right"></th><th data-i="c_expl"></th>
        </tr></thead>
        <tbody id="rows"></tbody>
      </table>
    </div>
    <p id="empty" class="hint hidden"></p>
  </section>
</main>

<script>
"use strict";
const T = {
  hu: {
    title: "Bank – főkönyv egyeztetés",
    sub: "Töltsd fel a két CSV fájlt, és az eltérések azonnal megjelennek. Csak kitalált (szintetikus) adatot használj.",
    bank: "Bankkivonat (CSV)", ledger: "Főkönyv (CSV)",
    format: "Kötelező oszlopok mindkét fájlban: tx_id, date, amount. Legfeljebb 4 MB fájlonként.",
    key: "API kulcs", ai: "AI összegzés kérése",
    aihint: "Az ingyenes szint napi korlátos. Csak összesített számok (darabszám, összeg) mennek az AI-nak.",
    run: "Összevetés", sample: "Minta adatok betöltése",
    busy: "Feldolgozás…", rows: "Banki tétel", disc: "Eltérés", rate: "Egyezés",
    aititle: "AI összegzés", csv: "Letöltés CSV-ben",
    search: "Keresés tranzakció azonosítóra…", all: "Összes",
    c_id: "Azonosító", c_reason: "Ok", c_diff: "Különbség", c_expl: "Magyarázat",
    trunc: (a, b) => `Az első ${a} eltérés látszik a ${b} közül.`,
    empty: "Nincs a szűrésnek megfelelő tétel.",
    needFiles: "Válaszd ki mindkét fájlt.", needKey: "Add meg az API kulcsot.",
    r: { "Missing in ledger": "Hiányzik a főkönyvből", "Missing in bank": "Hiányzik a bankból",
         "Amount mismatch": "Összeg eltérés", "Duplicate in ledger": "Duplikált a főkönyvben" },
    e: { "Missing in ledger": "A bank könyvelte, a főkönyvben nincs bejegyzés. Késői könyvelés vagy hiányzó tétel lehet.",
         "Missing in bank": "A főkönyvben szerepel, a bank nem könyvelte. Függőben lévő, sikertelen vagy téves rögzítésű fizetés lehet.",
         "Amount mismatch": "Mindkét oldalon megvan a tétel, de az összeg eltér. Díj, árfolyamkülönbség vagy elírás lehet.",
         "Duplicate in ledger": "A főkönyv többször tartalmazza a tételt. Dupla könyvelés lehet, a felesleges bejegyzést vissza kell vonni." },
    f: "Hiba", e401: "Hibás vagy hiányzó API kulcs.", e413: "A fájl túl nagy (legfeljebb 4 MB).",
    net: "Nem sikerült elérni a szolgáltatást.",
  },
  en: {
    title: "Bank vs ledger reconciliation",
    sub: "Upload the two CSV files and the discrepancies appear right away. Use fictional (synthetic) data only.",
    bank: "Bank statement (CSV)", ledger: "Ledger (CSV)",
    format: "Required columns in both files: tx_id, date, amount. Up to 4 MB per file.",
    key: "API key", ai: "Request an AI summary",
    aihint: "The free tier has a daily limit. Only aggregate figures (counts and totals) are sent to the AI.",
    run: "Reconcile", sample: "Load sample data",
    busy: "Processing…", rows: "Bank rows", disc: "Discrepancies", rate: "Match rate",
    aititle: "AI summary", csv: "Download CSV",
    search: "Search transaction id…", all: "All",
    c_id: "ID", c_reason: "Reason", c_diff: "Difference", c_expl: "Explanation",
    trunc: (a, b) => `Showing the first ${a} of ${b} discrepancies.`,
    empty: "No rows match the filter.",
    needFiles: "Choose both files.", needKey: "Enter the API key.",
    r: {}, e: {},
    f: "Error", e401: "Invalid or missing API key.", e413: "File too large (max 4 MB).",
    net: "Could not reach the service.",
  },
};
const $ = (id) => document.getElementById(id);
let lang = (navigator.language || "hu").toLowerCase().startsWith("hu") ? "hu" : "en";
let data = null, filter = "";

const tr = (k) => T[lang][k];
const reasonText = (r) => T[lang].r[r] || r;

function applyLang() {
  document.documentElement.lang = lang;
  document.querySelectorAll("[data-i]").forEach((el) => { el.textContent = tr(el.dataset.i); });
  $("q").placeholder = tr("search");
  $("l-hu").className = lang === "hu" ? "on" : "";
  $("l-en").className = lang === "en" ? "on" : "";
  if (data) render();
}

function showError(msg) { const e = $("error"); e.textContent = msg; e.classList.toggle("hidden", !msg); }

async function loadSample() {
  showError("");
  try {
    const dt = { bank: new DataTransfer(), ledger: new DataTransfer() };
    for (const name of ["bank", "ledger"]) {
      const r = await fetch(`/sample/${name}.csv`);
      if (!r.ok) throw new Error(r.status);
      dt[name].items.add(new File([await r.blob()], `${name}.csv`, { type: "text/csv" }));
      $(name).files = dt[name].files;
    }
  } catch (e) { showError(tr("net")); }
}

async function run() {
  showError("");
  const bank = $("bank").files[0], ledger = $("ledger").files[0], key = $("key").value.trim();
  if (!bank || !ledger) return showError(tr("needFiles"));
  if (!key) return showError(tr("needKey"));
  try { sessionStorage.setItem("recon-key", key); } catch (e) { /* storage may be blocked */ }
  const fd = new FormData();
  fd.append("bank", bank); fd.append("ledger", ledger);
  $("run").disabled = true; $("busy").textContent = tr("busy");
  try {
    const r = await fetch(`/reconcile?explain=true&ai=${$("ai").checked}&lang=${lang}`,
                          { method: "POST", headers: { "X-API-Key": key }, body: fd });
    if (!r.ok) {
      let msg = `${tr("f")} ${r.status}`;
      if (r.status === 401) msg = tr("e401");
      else if (r.status === 413) msg = tr("e413");
      else { try { const j = await r.json(); if (typeof j.detail === "string") msg = j.detail; } catch (e) { /* keep default */ } }
      throw new Error(msg);
    }
    data = await r.json(); filter = ""; $("q").value = "";
    $("result").classList.remove("hidden"); render();
    $("result").scrollIntoView({ behavior: "smooth" });
  } catch (e) {
    showError(e instanceof TypeError ? tr("net") : e.message);
  } finally { $("run").disabled = false; $("busy").textContent = ""; }
}

const fmt = (n) => Number(n).toLocaleString(lang === "hu" ? "hu-HU" : "en-GB", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

function visible() {
  const q = $("q").value.trim().toLowerCase();
  return data.discrepancies.filter((d) => (!filter || d.reason === filter) && (!q || d.tx_id.toLowerCase().includes(q)));
}

function render() {
  const s = data.summary;
  $("s-rows").textContent = s.bank_rows.toLocaleString();
  $("s-disc").textContent = s.discrepancies.toLocaleString();
  $("s-rate").textContent = s.match_rate_pct.toFixed(1) + " %";
  const ai = s.ai_summary;
  $("aibox").classList.toggle("hidden", !ai);
  $("aitext").textContent = ai || "";

  const chips = $("chips"); chips.textContent = "";
  const reasons = Object.keys(s.by_reason);
  [["", `${tr("all")} (${s.discrepancies})`], ...reasons.map((r) => [r, `${reasonText(r)} (${s.by_reason[r]})`])].forEach(([val, text]) => {
    const b = document.createElement("button");
    b.className = "chip" + (filter === val ? " on" : ""); b.textContent = text;
    b.onclick = () => { filter = val; render(); };
    chips.appendChild(b);
  });

  const shown = data.discrepancies.length;
  $("trunc").classList.toggle("hidden", shown >= s.discrepancies);
  $("trunc").textContent = tr("trunc")(shown, s.discrepancies);

  const body = $("rows"); body.textContent = "";
  const rows = visible();
  rows.forEach((d) => {
    const tr_ = document.createElement("tr");
    const cells = [d.tx_id, null, fmt(d.difference), T[lang].e[d.reason] || d.explanation || ""];
    cells.forEach((c, i) => {
      const td = document.createElement("td");
      if (i === 1) {
        const t = document.createElement("span");
        t.className = "tag r" + Math.max(0, reasons.indexOf(d.reason)) % 4;
        t.textContent = reasonText(d.reason); td.appendChild(t);
      } else { td.textContent = c; if (i === 2) td.className = "num"; }
      tr_.appendChild(td);
    });
    body.appendChild(tr_);
  });
  $("empty").classList.toggle("hidden", rows.length > 0);
  $("empty").textContent = tr("empty");
}

function downloadCsv() {
  const q = (v) => `"${String(v).replace(/"/g, '""')}"`;
  const dec = (n) => (lang === "hu" ? String(n).replace(".", ",") : String(n));
  const head = [tr("c_id"), tr("c_reason"), tr("c_diff"), tr("c_expl")].map(q).join(";");
  const lines = visible().map((d) => [d.tx_id, reasonText(d.reason), dec(d.difference), T[lang].e[d.reason] || d.explanation || ""].map(q).join(";"));
  const blob = new Blob(["﻿" + [head, ...lines].join("\r\n")], { type: "text/csv;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob); a.download = "eltérések.csv"; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

$("run").onclick = run; $("sample").onclick = loadSample; $("csv").onclick = downloadCsv;
$("q").oninput = () => data && render();
$("l-hu").onclick = () => { lang = "hu"; applyLang(); };
$("l-en").onclick = () => { lang = "en"; applyLang(); };
try { $("key").value = sessionStorage.getItem("recon-key") || ""; } catch (e) { /* ignore */ }
applyLang();
</script>
</body>
</html>
"""
