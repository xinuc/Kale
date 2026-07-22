/**
 * Kale sidebar panel — a self-contained custom element (no build step).
 * Talks to the integration over the WebSocket API and themes itself with
 * Home Assistant's own CSS variables, so it follows the active HA theme.
 */

const MONTHS = ["January","February","March","April","May","June","July","August","September","October","November","December"];
const DOW = ["SUN","MON","TUE","WED","THU","FRI","SAT"];

const STYLE = `
  :host { display:block; height:100%; background: var(--primary-background-color); color: var(--primary-text-color);
    font-family: var(--paper-font-body1_-_font-family, Roboto, sans-serif); }
  .bar { display:flex; align-items:center; gap:8px; height:56px; padding:0 16px;
    background: var(--app-header-background-color, var(--primary-color)); color: var(--app-header-text-color, #fff); }
  .bar img.logo { width:28px; height:28px; border-radius:7px; background:#fff; object-fit:contain; padding:2px; box-sizing:border-box; flex:none; }
  .bar b { font-weight:600; font-size:18px; margin-right:8px; }
  .tabs { display:flex; gap:4px; }
  .tab { border:0; background:transparent; color:inherit; opacity:.8; font:inherit; font-weight:600;
    padding:8px 14px; border-radius:8px; cursor:pointer; }
  .tab:hover { opacity:1; background: rgba(255,255,255,.12); }
  .tab[aria-selected="true"] { opacity:1; background: rgba(255,255,255,.2); }
  .wrap { max-width: 1080px; margin: 0 auto; padding: 20px 16px 60px; }
  h2 { font-size:20px; font-weight:600; margin:0 0 4px; }
  p.sub { color: var(--secondary-text-color); margin:0 0 18px; font-size:14px; }
  .card { background: var(--card-background-color); border:1px solid var(--divider-color);
    border-radius:12px; box-shadow: var(--ha-card-box-shadow, 0 2px 4px rgba(0,0,0,.06)); margin-bottom:16px; }
  .row { display:flex; align-items:center; gap:12px; padding:12px 16px; border-top:1px solid var(--divider-color); }
  .row:first-child { border-top:0; }
  .dot { width:14px; height:14px; border-radius:4px; flex:none; }
  .grow { flex:1; min-width:0; }
  .muted { color: var(--secondary-text-color); font-size:13px; }
  .badge { font-size:11px; font-weight:700; text-transform:uppercase; letter-spacing:.4px; padding:2px 7px;
    border-radius:6px; background: var(--secondary-background-color); color: var(--secondary-text-color); }
  button.btn { border:1px solid var(--primary-color); background: var(--primary-color); color: var(--text-primary-color,#fff);
    border-radius:8px; padding:8px 14px; font:inherit; font-weight:600; cursor:pointer; }
  button.btn.ghost { background:transparent; color: var(--primary-color); }
  button.icon { border:0; background:transparent; color: var(--secondary-text-color); cursor:pointer; padding:6px; border-radius:6px; font-size:16px; }
  button.icon:hover { color: var(--error-color, #db4437); }
  input, select { font:inherit; color: var(--primary-text-color); background: var(--card-background-color);
    border:1px solid var(--divider-color); border-radius:8px; padding:8px 10px; width:100%; box-sizing:border-box; }
  label.f { display:block; margin-bottom:12px; }
  label.f span { display:block; font-size:12px; font-weight:600; color: var(--secondary-text-color); margin-bottom:4px; }
  .chips { display:flex; flex-wrap:wrap; gap:6px; }
  .chip { border:1px solid var(--divider-color); background:transparent; color: var(--secondary-text-color);
    border-radius:999px; padding:5px 11px; font:inherit; font-size:13px; font-weight:600; cursor:pointer; display:flex; align-items:center; gap:6px; }
  .chip[aria-pressed="true"] { border-color: var(--primary-color); color: var(--primary-color); background: color-mix(in srgb, var(--primary-color) 12%, transparent); }
  .grid2 { display:grid; grid-template-columns:1fr 1fr; gap:12px; }
  .cal-tools { display:flex; align-items:center; gap:10px; margin-bottom:14px; }
  .cal-tools h2 { margin:0; }
  .month { display:grid; grid-template-columns:repeat(7,1fr); border:1px solid var(--divider-color); border-radius:12px; overflow:hidden; background: var(--card-background-color); }
  .dow { padding:8px; text-align:center; font-size:11px; font-weight:700; color: var(--secondary-text-color); background: var(--secondary-background-color); }
  .day { min-height:96px; border-top:1px solid var(--divider-color); border-left:1px solid var(--divider-color); padding:4px 5px; overflow:hidden; }
  .day:nth-child(7n+1) { border-left:0; }
  .daynum { font-size:12px; color: var(--secondary-text-color); }
  .day.today .daynum { background: var(--primary-color); color:#fff; border-radius:50%; padding:1px 6px; }
  .day.other { background: var(--secondary-background-color); opacity:.6; }
  .ev { display:flex; align-items:center; gap:5px; font-size:11.5px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; margin-top:2px; }
  .ev .dot { width:8px; height:8px; border-radius:50%; }
  .empty { color: var(--secondary-text-color); text-align:center; padding:28px; font-style:italic; }
  @media (max-width:640px){ .grid2{grid-template-columns:1fr} .day{min-height:76px} }
`;

class KalePanel extends HTMLElement {
  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first && this.isConnected) this._boot();
  }
  connectedCallback() { if (this._hass && !this._booted) this._boot(); }

  _boot() {
    this._booted = true;
    this._tab = "cal";
    this._view = new Date();
    this._draft = { name: "", calendars: ["all"], match: { title_contains: "", event_type: "any", busy_only: false } };
    this.attachShadow({ mode: "open" });
    this.shadowRoot.innerHTML = `<style>${STYLE}</style>
      <div class="bar"><img class="logo" src="/kale_static/kale-icon.png" alt=""><b>Kale</b>
        <div class="tabs" id="tabs">
          <button class="tab" data-tab="cal">Calendar</button>
          <button class="tab" data-tab="accounts">Accounts</button>
          <button class="tab" data-tab="filters">Filtered calendars</button>
        </div>
      </div>
      <div class="wrap" id="content"></div>`;
    this.shadowRoot.getElementById("tabs").addEventListener("click", (e) => {
      const b = e.target.closest(".tab"); if (b) this._go(b.dataset.tab);
    });
    this._go("cal");
  }

  _ws(msg) { return this._hass.callWS(msg); }
  get _c() { return this.shadowRoot.getElementById("content"); }

  _go(tab) {
    this._tab = tab;
    this.shadowRoot.querySelectorAll(".tab").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.tab === tab)));
    if (tab === "cal") this._renderCalendar();
    else if (tab === "accounts") this._renderAccounts();
    else this._renderFilters();
  }

  // ---------- Calendar ----------
  async _renderCalendar() {
    const y = this._view.getFullYear(), m = this._view.getMonth();
    const first = new Date(y, m, 1), start = new Date(y, m, 1 - first.getDay());
    const weeks = Math.ceil((first.getDay() + new Date(y, m + 1, 0).getDate()) / 7);
    const rangeEnd = new Date(start.getFullYear(), start.getMonth(), start.getDate() + weeks * 7);
    let events = [];
    try {
      events = await this._ws({ type: "kale/calendar/events", start: start.toISOString(), end: rangeEnd.toISOString() });
    } catch (err) { /* show empty */ }
    const byDay = {};
    for (const ev of events) {
      const k = new Date(ev.start).toDateString();
      (byDay[k] = byDay[k] || []).push(ev);
    }
    const today = new Date(); today.setHours(0, 0, 0, 0);
    let cells = "";
    for (let i = 0; i < weeks * 7; i++) {
      const d = new Date(start.getFullYear(), start.getMonth(), start.getDate() + i);
      const other = d.getMonth() !== m, isToday = d.getTime() === today.getTime();
      const evs = (byDay[d.toDateString()] || []).slice(0, 3).map((ev) => {
        const t = ev.all_day ? "" : new Date(ev.start).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) + " ";
        return `<div class="ev"><span class="dot" style="background:${ev.color || "var(--primary-color)"}"></span>${t}${esc(ev.summary)}</div>`;
      }).join("");
      cells += `<div class="day ${other ? "other" : ""} ${isToday ? "today" : ""}"><span class="daynum">${d.getDate()}</span>${evs}</div>`;
    }
    this._c.innerHTML = `
      <div class="cal-tools">
        <button class="btn ghost" id="today">Today</button>
        <button class="icon" id="prev">‹</button><button class="icon" id="next">›</button>
        <h2>${MONTHS[m]} ${y}</h2>
      </div>
      <div class="month">${DOW.map((x) => `<div class="dow">${x}</div>`).join("")}${cells}</div>`;
    this._c.querySelector("#prev").onclick = () => { this._view = new Date(y, m - 1, 1); this._renderCalendar(); };
    this._c.querySelector("#next").onclick = () => { this._view = new Date(y, m + 1, 1); this._renderCalendar(); };
    this._c.querySelector("#today").onclick = () => { this._view = new Date(); this._renderCalendar(); };
  }

  // ---------- Accounts ----------
  async _renderAccounts() {
    let accounts = [], calendars = [];
    try { [accounts, calendars] = await Promise.all([this._ws({ type: "kale/accounts" }), this._ws({ type: "kale/calendars" })]); }
    catch (err) { this._c.innerHTML = `<div class="empty">Could not load accounts.</div>`; return; }
    const cards = accounts.map((a) => {
      const cals = calendars.filter((c) => c.account_id === a.account_id).map((c) =>
        `<div class="row"><span class="dot" style="background:${c.color || "var(--primary-color)"}"></span>
          <span class="grow">${esc(c.name)}</span>
          <span class="badge">${c.read_only ? "read-only" : "read / write"}</span></div>`).join("");
      return `<div class="card"><div class="row"><span class="grow"><b>${esc(a.email)}</b>
        <div class="muted">Google · ${a.calendar_count} calendars${a.needs_reauth ? " · ⚠ sign-in needed" : ""}</div></span></div>${cals}</div>`;
    }).join("");
    this._c.innerHTML = `<h2>Accounts</h2><p class="sub">Connected Google accounts and their calendars.</p>
      ${cards || `<div class="empty">No accounts connected yet. Add one from Settings → Devices & services.</div>`}`;
  }

  // ---------- Filtered calendars ----------
  async _renderFilters() {
    let filters = [], calendars = [];
    try { [filters, calendars] = await Promise.all([this._ws({ type: "kale/filters/list" }), this._ws({ type: "kale/calendars" })]); }
    catch (err) { this._c.innerHTML = `<div class="empty">Could not load filters.</div>`; return; }
    this._calendars = calendars;
    const list = filters.map((f) =>
      `<div class="row"><span class="grow"><b>${esc(f.name)}</b>
        <div class="muted">${esc(f.entity_id)}</div></span>
        <button class="icon" data-del="${f.id}" title="Delete">✕</button></div>`).join("");
    this._c.innerHTML = `<h2>Filtered calendars</h2>
      <p class="sub">Saved searches that become calendar entities. Point a native <b>Calendar</b> automation trigger at one — HA gives you the “minutes before/after” there.</p>
      <div class="card">${list || `<div class="empty">No filtered calendars yet.</div>`}</div>
      <div class="card" id="builder"></div>`;
    this._c.querySelectorAll("[data-del]").forEach((b) => b.onclick = async () => {
      await this._ws({ type: "kale/filters/remove", filter_id: b.dataset.del }); this._renderFilters();
    });
    this._renderBuilder();
  }

  _renderBuilder() {
    const d = this._draft, cals = this._calendars || [];
    const chips = cals.map((c) => {
      const on = d.calendars.includes("all") || d.calendars.includes(c.key);
      return `<button class="chip" data-cal="${c.key}" aria-pressed="${on}"><span class="dot" style="background:${c.color || "var(--primary-color)"}"></span>${esc(c.name)}</button>`;
    }).join("");
    const b = this._c.querySelector("#builder");
    b.innerHTML = `<div style="padding:16px">
      <h2 style="font-size:16px">New filtered calendar</h2>
      <label class="f"><span>Name</span><input id="name" value="${esc(d.name)}" placeholder="e.g. Work meetings"></label>
      <label class="f"><span>Source calendars <span class="muted">(none = all)</span></span></label>
      <div class="chips" id="cals">${chips}</div>
      <div class="grid2" style="margin-top:14px">
        <label class="f"><span>Title contains</span><input id="title" value="${esc(d.match.title_contains)}" placeholder="any title"></label>
        <label class="f"><span>Event type</span><select id="etype">
          <option value="any"${d.match.event_type==="any"?" selected":""}>Timed or all-day</option>
          <option value="timed"${d.match.event_type==="timed"?" selected":""}>Timed only</option>
          <option value="all_day"${d.match.event_type==="all_day"?" selected":""}>All-day only</option>
        </select></label>
      </div>
      <label class="f" style="display:flex;align-items:center;gap:8px"><input type="checkbox" id="busy" style="width:auto"${d.match.busy_only?" checked":""}><span style="margin:0">Busy events only</span></label>
      <div class="muted" id="preview" style="margin:10px 0"></div>
      <button class="btn" id="create">Create</button>
    </div>`;
    b.querySelector("#name").oninput = (e) => { d.name = e.target.value; };
    b.querySelector("#title").oninput = (e) => { d.match.title_contains = e.target.value; this._preview(); };
    b.querySelector("#etype").onchange = (e) => { d.match.event_type = e.target.value; this._preview(); };
    b.querySelector("#busy").onchange = (e) => { d.match.busy_only = e.target.checked; this._preview(); };
    b.querySelectorAll("[data-cal]").forEach((chip) => chip.onclick = () => {
      const key = chip.dataset.cal;
      if (d.calendars.includes("all")) d.calendars = [];
      const i = d.calendars.indexOf(key);
      if (i > -1) d.calendars.splice(i, 1); else d.calendars.push(key);
      if (d.calendars.length === 0) d.calendars = ["all"];
      this._renderBuilder(); this._preview();
    });
    b.querySelector("#create").onclick = async () => {
      if (!d.name.trim()) { b.querySelector("#name").focus(); return; }
      await this._ws({ type: "kale/filters/add", name: d.name, calendars: d.calendars, match: d.match });
      this._draft = { name: "", calendars: ["all"], match: { title_contains: "", event_type: "any", busy_only: false } };
      this._renderFilters();
    };
    this._preview();
  }

  async _preview() {
    const el = this._c && this._c.querySelector("#preview"); if (!el) return;
    try {
      const evs = await this._ws({ type: "kale/filters/preview", calendars: this._draft.calendars, match: this._draft.match, count: 5 });
      el.textContent = evs.length
        ? "Next matches: " + evs.map((e) => e.summary).join(", ")
        : "No upcoming events match these filters.";
    } catch (err) { el.textContent = ""; }
  }
}

function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])); }

customElements.define("kale-panel", KalePanel);
