const $ = (s, el = document) => el.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const view = $("#view");
let timer = null;
const COLS = [["title","Name"],["category","Category"],["address","Address"],["phone","Phone"],["website","Website"],["rating","Rating"],["review_count","Reviews"],["email","Email"]];
const icons = () => window.lucide && lucide.createIcons();
const ico = (n, cls = "") => `<i data-lucide="${n}" class="${cls}"></i>`;
const BADGE = {done: ["check-circle-2", "b-done"], failed: ["x-circle", "b-failed"], running: ["loader-2", "b-running"], queued: ["clock", "b-queued"]};
const badge = s => { const [i, c] = BADGE[s] || ["circle", "b-queued"]; return `<span class="badge ${c}">${ico(i, s === "running" ? "spin" : "")}${esc(s)}</span>`; };

function toast(msg) {
  const t = document.createElement("div"); t.className = "toast"; t.textContent = msg;
  $("#toasts").appendChild(t); setTimeout(() => t.remove(), 6000);
}
function confirmDialog(title, text, yes = "Delete") {
  return new Promise(res => {
    const d = $("#dlg"); $("#dlgTitle").textContent = title; $("#dlgText").textContent = text; $("#dlgYes").textContent = yes;
    const done = v => { d.close(); res(v); };
    $("#dlgYes").onclick = () => done(true); $("#dlgNo").onclick = () => done(false); d.oncancel = () => res(false);
    d.showModal();
  });
}
async function api(url, opts) {
  const r = await fetch(url, opts);
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.detail || r.statusText);
  return data;
}

async function dockerBadge() {
  try {
    const c = await api("/api/config");
    $("#dockerStatus").innerHTML = c.docker_ok
      ? `<span class="badge b-done">${ico("container")}Docker OK</span> <span class="text-muted">${esc(c.image)}</span>`
      : `<span class="badge b-failed" title="${esc(c.docker_msg)}">${ico("container")}Docker not available</span>`;
    icons();
  } catch (e) {}
}

async function runsPage() {
  view.innerHTML = `
  <form id="f" class="card p-5 mb-6 grid gap-4 md:grid-cols-6 items-end">
    <div class="md:col-span-6 card-title">New run</div>
    <label class="md:col-span-2"><span class="label">Search query</span><input class="input" name="query" required maxlength="200" value="gyms in Jaipur"></label>
    <label><span class="label">Depth</span><select class="select" name="depth"><option>1</option><option>2</option></select></label>
    <label><span class="label">Exit on inactivity</span><input class="input" name="inact" value="3m"></label>
    <label class="check pb-2"><input type="checkbox" name="email"> Extract emails</label>
    <button class="btn btn-primary" id="go">${ico("play")}Start run</button>
    <div id="ferr" class="alert alert-bad md:col-span-6" hidden></div>
  </form>
  <h2 class="card-title mb-2">Runs</h2><div id="runs"></div>`;
  icons();
  $("#f").onsubmit = async e => {
    e.preventDefault();
    const f = e.target; $("#go").disabled = true; $("#ferr").hidden = true;
    try {
      const r = await api("/api/runs", {method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({query: f.query.value, depth: +f.depth.value, email: f.email.checked, exit_on_inactivity: f.inact.value})});
      location.hash = "#/run/" + r.id;
    } catch (err) { $("#ferr").innerHTML = ico("circle-alert") + esc(err.message); $("#ferr").hidden = false; $("#go").disabled = false; icons(); }
  };
  const load = async () => {
    const runs = await api("/api/runs");
    $("#runs").innerHTML = runs.length ? `<div class="card overflow-hidden"><table class="tbl"><thead><tr>
      <th>Query</th><th>Status</th><th>Rows</th><th>Started</th><th>Verdict</th></tr></thead><tbody>` +
      runs.map(r => `<tr><td><a class="link font-medium" href="#/run/${r.id}">${esc(r.query)}</a>
        <div class="text-xs text-muted">depth ${r.settings.depth}${r.settings.email ? ", emails" : ""}</div></td><td>${badge(r.status)}</td>
        <td>${r.row_count}</td><td class="text-xs text-muted">${esc(r.started_at || "")}</td><td>${esc(r.verdict || "")}</td></tr>`).join("") + "</tbody></table></div>"
      : '<div class="card p-6 text-center text-sm text-muted">No runs yet. Start one above.</div>';
    icons();
  };
  await load();
  timer = setInterval(load, 4000);
}

function healthPanel(run) {
  const h = run.health;
  if (!h) return `<div class="card p-4 mb-4 flex items-center gap-2 text-sm">${ico("loader-2", "spin")}Run in progress… ${badge(run.status)}</div>`;
  const good = h.verdict.startsWith("Scraper working");
  const cls = good ? "alert-ok" : h.verdict.startsWith("Scraper partly") ? "alert-warn" : "alert-bad";
  const m = (l, v, bar) => `<div class="stat"><div class="k">${l}</div><div class="v">${v}</div>${bar != null ? `<div class="progress"><div style="width:${Math.min(100, bar)}%"></div></div>` : ""}</div>`;
  return `<div class="card p-4 mb-4">
    <div class="alert ${cls} mb-4">${ico(good ? "circle-check" : "triangle-alert")}<b>${esc(h.verdict)}</b></div>
    <div class="grid grid-cols-2 md:grid-cols-4 xl:grid-cols-6 gap-3">
      ${m("Total rows", h.total_rows)}${m("Duplicates", h.duplicates)}${m("Phone", h.pct_phone + "%", h.pct_phone)}${m("Website", h.pct_website + "%", h.pct_website)}${m("Email", h.pct_email + "%", h.pct_email)}
      ${m("Rating", h.pct_rating + "%", h.pct_rating)}${m("Review count present", h.pct_review_count + "%", h.pct_review_count)}${m("Reviews 0/empty", h.pct_zero_or_empty_reviews + "%", h.pct_zero_or_empty_reviews)}
      ${m("Opening hours", h.pct_open_hours + "%", h.pct_open_hours)}${m("Valid Indian phones", h.pct_valid_indian_phone + "%", h.pct_valid_indian_phone)}
      ${m("Duration", h.duration_s != null ? h.duration_s + "s" : "-")}${m("Error", `<span class="text-sm">${esc(h.error || "none")}</span>`)}
    </div>${h.missing_columns.length ? `<p class="text-xs mt-3" style="color:hsl(var(--warn))">Columns not found in CSV: ${esc(h.missing_columns.join(", "))}</p>` : ""}</div>`;
}

async function runPage(id) {
  const st = {sort: "title", order: "asc"};
  view.innerHTML = `<a href="#/" class="btn btn-outline btn-sm">${ico("arrow-left")}All runs</a><div id="hdr" class="my-4"></div><div id="health"></div>
   <div id="resultsBox"></div><details class="card mt-4"><summary class="cursor-pointer text-sm font-medium p-3 flex items-center gap-2">${ico("terminal")}Scraper log (last 200 lines)</summary>
   <pre id="log" class="text-xs p-3 overflow-auto max-h-96 whitespace-pre-wrap border-t" style="background:hsl(240 10% 6%);color:#e4e4e7;border-radius:0 0 .5rem .5rem"></pre></details>`;
  icons();
  let tableBuilt = false;
  const load = async () => {
    let run;
    try { run = await api("/api/runs/" + id); } catch (e) { view.innerHTML = `<div class="alert alert-bad">${esc(e.message)}</div>`; return; }
    $("#hdr").innerHTML = `<div class="flex items-center gap-3 flex-wrap"><h2 class="text-xl font-semibold tracking-tight">${esc(run.query)}</h2>${badge(run.status)}
      <span class="text-xs text-muted">depth ${run.settings.depth} · inactivity ${esc(run.settings.exit_on_inactivity)}${run.settings.email ? " · emails" : ""}</span>
      <button id="del" class="btn btn-destructive btn-sm ml-auto">${ico("trash-2")}Delete run and its data</button></div>`;
    $("#del").onclick = async () => {
      if (!await confirmDialog("Delete this run?", "This removes the run, its rows and the raw CSV file. This cannot be undone.")) return;
      try { await api("/api/runs/" + id, {method: "DELETE"}); location.hash = "#/"; } catch (e) { toast(e.message); }
    };
    $("#health").innerHTML = healthPanel(run);
    const lg = $("#log"); lg.textContent = run.log || ""; if (run.status === "running") lg.scrollTop = lg.scrollHeight;
    icons();
    if (run.status === "done" || run.status === "failed") {
      clearInterval(timer);
      if (!tableBuilt) { tableBuilt = true; buildTable(id, st); }
    }
  };
  await load();
  if (!tableBuilt) timer = setInterval(load, 3000);
}

function buildTable(id, st) {
  $("#resultsBox").innerHTML = `<div class="card p-4">
    <div class="flex flex-wrap gap-3 items-center mb-3" id="flt">
      <input class="input" style="width:14rem" name="q" placeholder="Search…">
      <input class="input" style="width:12rem" name="category" placeholder="Category contains">
      <label class="check"><input type="checkbox" name="has_phone"> Has phone</label>
      <label class="check"><input type="checkbox" name="has_website"> Has website</label>
      <label class="check"><input type="checkbox" name="no_website"> No website</label>
      <label class="check">Min reviews <input class="input" type="number" min="0" name="min_reviews" value="0" style="width:5.5rem"></label>
      <a id="dl" class="btn btn-outline ml-auto" href="#">${ico("download")}Download filtered CSV</a></div>
    <div class="text-xs text-muted mb-2" id="count"></div>
    <div class="overflow-auto max-h-[75vh] border rounded-md" style="border-color:hsl(var(--border))"><table class="tbl"><thead id="th"></thead><tbody id="tb"></tbody></table></div></div>`;
  icons();
  const el = n => $("#flt").querySelector(`[name="${n}"]`);
  const params = () => {
    const p = new URLSearchParams();
    for (const n of ["q", "category", "min_reviews"]) if (el(n).value && el(n).value !== "0") p.set(n, el(n).value);
    for (const n of ["has_phone", "has_website", "no_website"]) if (el(n).checked) p.set(n, "true");
    p.set("sort", st.sort); p.set("order", st.order);
    return p.toString();
  };
  const link = (u, t) => u ? `<a class="link break-all" target="_blank" rel="noopener" href="${esc(u)}">${esc(t || u)}</a>` : "";
  const render = async () => {
    $("#th").innerHTML = "<tr>" + COLS.map(([k, l]) =>
      `<th class="sortable" data-k="${k}">${l}${st.sort === k ? (st.order === "asc" ? " ▲" : " ▼") : ""}</th>`).join("") + "</tr>";
    $("#th").querySelectorAll("th").forEach(th => th.onclick = () => {
      st.order = st.sort === th.dataset.k && st.order === "asc" ? "desc" : "asc"; st.sort = th.dataset.k; render();
    });
    let rows;
    try { rows = await api(`/api/runs/${id}/places?` + params()); }
    catch (e) { $("#count").textContent = "Error loading rows: " + e.message; return; }
    $("#count").textContent = rows.length + " rows";
    $("#dl").href = `/api/runs/${id}/places.csv?` + params();
    $("#tb").innerHTML = rows.length ? rows.map(r => `<tr>
      <td style="min-width:11rem" class="font-medium">${r.link ? link(r.link, r.title) : esc(r.title)}</td>
      <td style="min-width:8rem">${esc(r.category)}</td>
      <td style="min-width:16rem">${esc(r.address)}</td>
      <td class="whitespace-nowrap">${esc(r.phone_norm || r.phone)}</td>
      <td style="min-width:12rem;max-width:18rem">${link(r.website)}</td>
      <td>${r.rating ?? ""}</td><td>${r.review_count ?? ""}</td>
      <td class="break-all" style="min-width:10rem">${esc(r.email)}</td></tr>`).join("")
      : `<tr><td colspan="8" class="text-center text-muted p-6">No rows match these filters.</td></tr>`;
  };
  $("#flt").addEventListener("input", render);
  render();
}

function route() {
  clearInterval(timer);
  const m = location.hash.match(/^#\/run\/(\w+)/);
  m ? runPage(m[1]) : runsPage();
}
function isDark() {
  const t = document.documentElement.dataset.theme;
  return t ? t === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
}
function paintThemeBtn() { $("#themeBtn").innerHTML = ico(isDark() ? "sun" : "moon"); icons(); }
$("#themeBtn").onclick = () => {
  const next = isDark() ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem("theme", next); } catch (e) {}
  paintThemeBtn();
};
paintThemeBtn();
window.addEventListener("hashchange", route);
dockerBadge(); route();
