/**
 * Kale sidebar panel — a self-contained custom element (no build step).
 * Talks to the integration over the WebSocket API and themes itself with
 * Home Assistant's own CSS variables, so it follows the active HA theme.
 *
 * The calendar (month / week / day, mini-calendar, per-calendar toggles,
 * click-to-create, event edit/delete) is a faithful port of design/ux-mockups.html
 * with the mockup's palette remapped onto HA theme vars and real data/CRUD wired in.
 */

const MONTHS = ["January","February","March","April","May","June","July","August","September","October","November","December"];
const DOWF = ["Sunday","Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"];
const DOWS = ["SUN","MON","TUE","WED","THU","FRI","SAT"];
const HH = 48; // px per hour in the time grid

// A warm, cozy, "family" palette — muted earth tones plus softened cool accents
// (sage, spruce) instead of icy blues. Ordered so calendars picked in sequence
// land in distinct hue families. Each renders as a soft tint with auto-contrast
// text, so it stays legible on both light and dark themes.
const WARM = ["#C56A4E","#4E9E90","#E0A94E","#9C6E93","#92A96F","#CE8295","#D98A45","#B07A5B","#C9A63E"];
const RECOLOR = true; // map calendars onto WARM; set false to use Google's own colors
function assignColors(cals) {
  const m = {};
  [...cals].sort((a, b) => (a.key < b.key ? -1 : 1)).forEach((c, i) => {
    m[c.key] = RECOLOR ? WARM[i % WARM.length] : (c.color || "var(--kale)");
  });
  return m;
}

const SVG = {
  prev: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M15 6l-6 6 6 6" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  next: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 6l6 6-6 6" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  x: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 6l12 12M18 6L6 18" stroke-linecap="round"/></svg>',
  clock: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  pin: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M12 21s7-5.7 7-11a7 7 0 1 0-14 0c0 5.3 7 11 7 11Z"/><circle cx="12" cy="10" r="2.5"/></svg>',
  cal: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 9h18M8 3v4M16 3v4" stroke-linecap="round"/></svg>',
  text: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M4 7h16M4 12h16M4 17h10" stroke-linecap="round"/></svg>',
  check: '<svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.5"><path d="M5 12l5 5L20 6" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  menu: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 7h16M4 12h16M4 17h16" stroke-linecap="round"/></svg>',
  filter: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 6h16M7 12h10M10 18h4" stroke-linecap="round"/></svg>',
  plus: '<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"><path d="M12 5v14M5 12h14" stroke-linecap="round"/></svg>',
  edit: '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M4 20h4L18.5 9.5a2.1 2.1 0 0 0-3-3L5 17v3z" stroke-linecap="round" stroke-linejoin="round"/><path d="M13.5 6.5l3 3" stroke-linecap="round"/></svg>',
  trash: '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M4 7h16M9 7V5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2M6 7l1 13a1 1 0 0 0 1 1h8a1 1 0 0 0 1-1l1-13" stroke-linecap="round" stroke-linejoin="round"/></svg>',
};

const STYLE = `
  :host {
    display:block; height:100%; overflow:auto;
    /* mockup palette remapped onto HA theme vars (so it follows the active theme) */
    --card: var(--card-background-color, #fff);
    --card-2: var(--secondary-background-color, #f5f6f5);
    --ink: var(--primary-text-color, #16201a);
    --muted: var(--secondary-text-color, #5d675f);
    --faint: var(--disabled-text-color, #8a938c);
    --line: var(--divider-color, #e0e5e1);
    --line-strong: var(--divider-color, #cfd6d0);
    --kale: #3f9d5a; --kale-600:#348a4d; --kale-050: color-mix(in srgb, #3f9d5a 15%, transparent);
    --danger: var(--error-color, #c0392b);
    --shadow: var(--ha-card-box-shadow, 0 1px 2px rgba(0,0,0,.08), 0 4px 14px rgba(0,0,0,.05));
    background: var(--primary-background-color); color: var(--ink);
    font-family: var(--paper-font-body1_-_font-family, Roboto, sans-serif);
  }
  * { box-sizing: border-box; }
  .bar { display:flex; align-items:center; gap:8px; height:56px; padding:0 16px;
    background: var(--app-header-background-color, var(--primary-color)); color: var(--app-header-text-color, #fff); position:sticky; top:0; z-index:20; }
  .bar img.logo { width:28px; height:28px; border-radius:7px; background:#fff; object-fit:contain; padding:2px; flex:none; }
  .bar .menu { display:none; border:0; background:transparent; color:inherit; cursor:pointer; padding:6px; margin:0 -2px 0 -6px; border-radius:8px; line-height:0; flex:none; }
  .bar .menu:hover { background: rgba(255,255,255,.16); }
  .bar.is-narrow .menu { display:grid; place-items:center; }
  .bar b { font-weight:600; font-size:18px; margin-right:8px; }
  .tabs { display:flex; gap:4px; }
  .tab { border:0; background:transparent; color:inherit; opacity:.8; font:inherit; font-weight:600; padding:8px 14px; border-radius:8px; cursor:pointer; }
  .tab:hover { opacity:1; background: rgba(255,255,255,.12); }
  .tab[aria-selected="true"] { opacity:1; background: rgba(255,255,255,.2); }
  .wrap { max-width: 1180px; margin: 0 auto; padding: 18px 16px 60px; }
  h2 { font-size:20px; font-weight:600; margin:0 0 4px; }
  p.sub { color: var(--muted); margin:0 0 18px; font-size:14px; }
  .card { background: var(--card); border:1px solid var(--line); border-radius:12px; box-shadow: var(--shadow); margin-bottom:16px; }
  .row { display:flex; align-items:center; gap:12px; padding:12px 16px; border-top:1px solid var(--line); }
  .row:first-child { border-top:0; }
  .dot { width:14px; height:14px; border-radius:4px; flex:none; }
  .grow { flex:1; min-width:0; }
  .muted { color: var(--muted); font-size:13px; }
  .badge { font-size:11px; font-weight:700; text-transform:uppercase; letter-spacing:.4px; padding:2px 7px; border-radius:6px; background: var(--card-2); color: var(--muted); }
  .btn { border:1px solid var(--kale); background: var(--kale); color:#fff; border-radius:8px; padding:8px 14px; font:inherit; font-weight:600; cursor:pointer; text-decoration:none; display:inline-flex; align-items:center; gap:6px; }
  .btn.ghost { background:transparent; color: var(--kale); }
  .btn.sm { padding:6px 11px; font-size:13px; }
  .btn:disabled { opacity:.5; cursor:not-allowed; }
  button.icon { border:0; background:transparent; color: var(--muted); cursor:pointer; padding:6px; border-radius:6px; font-size:16px; line-height:0; }
  button.icon:hover { color: var(--ink); background: var(--card-2); }
  input, select, textarea { font:inherit; color: var(--ink); background: var(--card); border:1px solid var(--line-strong); border-radius:8px; padding:8px 10px; }
  input:focus, select:focus, textarea:focus { outline:2px solid var(--kale-050); border-color: var(--kale); }
  label.f { display:block; margin-bottom:12px; }
  label.f > span { display:block; font-size:12px; font-weight:600; color: var(--muted); margin-bottom:4px; }
  .chips { display:flex; flex-wrap:wrap; gap:6px; }
  .chip { border:1px solid var(--line-strong); background:transparent; color: var(--muted); border-radius:999px; padding:5px 11px; font:inherit; font-size:13px; font-weight:600; cursor:pointer; display:flex; align-items:center; gap:6px; }
  .chip[aria-pressed="true"] { border-color: var(--kale); color: var(--kale); background: var(--kale-050); }
  .grid2 { display:grid; grid-template-columns:1fr 1fr; gap:12px; }
  .empty { color: var(--muted); text-align:center; padding:28px; font-style:italic; }

  /* ---------- calendar toolbar ---------- */
  .cal-toolbar { display:flex; align-items:center; gap:12px; margin-bottom:16px; flex-wrap:wrap; }
  .cal-title { font-size:20px; font-weight:700; letter-spacing:-.2px; min-width:150px; }
  .cal-nav { display:flex; gap:4px; }
  .cal-nav button { width:34px; height:34px; border-radius:9px; border:1px solid var(--line-strong); background:var(--card); color:var(--muted); display:grid; place-items:center; cursor:pointer; }
  .cal-nav button:hover { color:var(--ink); border-color:var(--kale); }
  .seg { display:flex; background:var(--card-2); border:1px solid var(--line); border-radius:10px; padding:3px; gap:2px; margin-left:auto; }
  .seg__b { border:0; background:transparent; color:var(--muted); font:inherit; font-weight:600; font-size:13px; padding:6px 13px; border-radius:7px; cursor:pointer; }
  .seg__b.is-on { background:var(--card); color:var(--ink); box-shadow:var(--shadow); }

  /* ---------- layout: rail + main ---------- */
  .cal-layout { display:grid; grid-template-columns:214px 1fr; gap:18px; align-items:start; }
  .cal-rail { display:flex; flex-direction:column; gap:20px; }
  .mini__h { font-weight:700; font-size:13px; margin-bottom:8px; }
  .mini__grid { display:grid; grid-template-columns:repeat(7,1fr); gap:1px; text-align:center; }
  .mini__dow { font-size:10px; color:var(--faint); font-weight:700; padding:3px 0; }
  .mini__d { font-size:11px; color:var(--muted); padding:4px 0; border-radius:6px; cursor:pointer; font-variant-numeric:tabular-nums; }
  .mini__d:hover { background:var(--card-2); }
  .mini__d.is-out { color:var(--faint); opacity:.5; }
  .mini__d.is-today { background:var(--kale); color:#fff; font-weight:700; }
  .mycals__h { font-size:11px; font-weight:700; letter-spacing:.5px; text-transform:uppercase; color:var(--faint); margin-bottom:8px; }
  .mycals__acct { font-size:11.5px; color:var(--muted); font-weight:600; margin:13px 0 4px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  .mycals__acct:first-child { margin-top:0; }
  .mycal { display:flex; align-items:center; gap:9px; padding:5px 4px; width:100%; border:0; background:transparent; border-radius:7px; text-align:left; cursor:pointer; color:var(--ink); }
  .mycal:hover { background:var(--card-2); }
  .mccheck { width:16px; height:16px; border:2px solid var(--muted); border-radius:5px; display:grid; place-items:center; color:#fff; flex:none; }
  .mycal__n { font-size:13px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }

  /* ---------- month grid ---------- */
  .cal-main { border:1px solid var(--line); border-radius:14px; overflow:hidden; background:var(--card); box-shadow:var(--shadow); }
  .cal-dow { display:grid; grid-template-columns:repeat(7,1fr); border-bottom:1px solid var(--line); background:var(--card-2); }
  .cal-dow span { padding:9px 8px; text-align:center; font-size:11px; font-weight:700; letter-spacing:.5px; color:var(--faint); }
  .cal-grid { display:grid; grid-template-columns:repeat(7,1fr); }
  .daycell { min-height:114px; border-right:1px solid var(--line); border-bottom:1px solid var(--line); padding:6px 5px 8px; display:flex; flex-direction:column; gap:2px; overflow:hidden; cursor:pointer; }
  .daycell:nth-child(7n) { border-right:0; }
  .daynum { font-size:12.5px; font-weight:600; color:var(--muted); width:24px; height:24px; display:grid; place-items:center; border-radius:50%; margin-left:2px; }
  .daycell.is-today .daynum { background:var(--kale); color:#fff; }
  .daycell.is-other { background: color-mix(in srgb, var(--card-2) 55%, transparent); }
  .daycell.is-other .daynum { opacity:.5; }
  .ev { display:flex; align-items:center; gap:5px; font-size:11.5px; line-height:1.35; padding:1.5px 4px; border-radius:5px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; cursor:pointer; color:var(--ink); }
  .ev:hover { background:var(--card-2); }
  .ev-dot { width:7px; height:7px; border-radius:50%; flex:none; background: var(--evc); }
  .ev-time { color:var(--muted); font-variant-numeric:tabular-nums; }
  .ev--allday { font-weight:600; padding:2.5px 8px 2.5px 9px; border-radius:6px;
    background: color-mix(in srgb, var(--evc) 22%, var(--card));
    color: color-mix(in srgb, var(--evc) 60%, var(--ink));
    box-shadow: inset 3px 0 var(--evc); }
  .ev--allday .ev-dot { display:none; }
  .ev-more { font-size:11px; color:var(--faint); font-weight:600; padding:1px 4px; cursor:pointer; }
  .ev-more:hover { color:var(--kale); }

  /* ---------- time grid (week / day) ---------- */
  .tg { display:flex; flex-direction:column; max-height:660px; }
  .tg-head { display:grid; border-bottom:1px solid var(--line); background:var(--card-2); }
  .tgh { padding:7px 4px 9px; text-align:center; border-left:1px solid var(--line); }
  .tgh small { display:block; font-size:10.5px; font-weight:700; letter-spacing:.4px; color:var(--faint); }
  .tgh b { font-size:19px; font-weight:600; color:var(--ink); display:inline-grid; place-items:center; min-width:34px; height:34px; border-radius:50%; margin-top:3px; }
  .tgh.is-today b { background:var(--kale); color:#fff; }
  .tg-allday { display:grid; border-bottom:1px solid var(--line); min-height:30px; max-height:82px; overflow-y:auto; }
  .tg-allday .gut { display:flex; align-items:center; justify-content:flex-end; padding:4px 6px; font-size:9.5px; color:var(--faint); letter-spacing:.3px; font-weight:700; }
  .tg-adcol { border-left:1px solid var(--line); padding:3px; display:flex; flex-direction:column; gap:2px; }
  .tg-scroll { overflow-y:auto; flex:1; }
  .tg-body { display:grid; position:relative; }
  .tg-gut .hr { height:48px; text-align:right; padding-right:8px; font-size:10.5px; color:var(--faint); font-variant-numeric:tabular-nums; }
  .tg-gut .hr span { position:relative; top:-7px; }
  .tg-col { position:relative; border-left:1px solid var(--line); background-image:linear-gradient(var(--line) 1px, transparent 1px); background-size:100% 48px; cursor:pointer; }
  .tg-col:hover { background-color: color-mix(in srgb, var(--kale-050) 45%, transparent); }
  .tgev { position:absolute; border-radius:7px; padding:3px 7px 3px 9px; font-size:11.5px; overflow:hidden; cursor:pointer; line-height:1.25;
    background: color-mix(in srgb, var(--evc) 22%, var(--card));
    color: color-mix(in srgb, var(--evc) 56%, var(--ink));
    box-shadow: inset 3px 0 var(--evc); }
  .tgev b { font-weight:650; display:block; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; color: color-mix(in srgb, var(--evc) 74%, var(--ink)); }
  .tgev .t { opacity:.85; font-size:10px; }
  .nowline { position:absolute; left:0; right:0; border-top:2px solid #e5484d; z-index:6; pointer-events:none; }
  .nowline i { position:absolute; width:9px; height:9px; border-radius:50%; background:#e5484d; left:-3px; top:-5.5px; }

  /* ---------- event dialog ---------- */
  .pop { position:fixed; inset:0; z-index:60; display:none; place-items:center; padding:20px; background: color-mix(in srgb, #0a0f0b 45%, transparent); }
  .pop.is-open { display:grid; }
  .pop__card { background:var(--card); border:1px solid var(--line); border-radius:16px; width:100%; max-width:520px; box-shadow:0 24px 60px rgba(0,0,0,.42); max-height:92vh; overflow:auto; }
  .pop__top { display:flex; align-items:center; padding:10px 14px; gap:8px; }
  .pop__title { width:100%; border:0; border-bottom:2px solid var(--kale); background:transparent; font-size:20px; font-weight:600; padding:8px 2px 10px; color:var(--ink); border-radius:0; }
  .pop__title:focus { outline:0; }
  .prow { display:flex; align-items:flex-start; gap:14px; padding:10px 20px; color:var(--muted); font-size:14px; }
  .prow > svg { flex:none; color:var(--faint); margin-top:2px; }
  .prow .inline { flex:1; display:flex; flex-wrap:wrap; gap:8px; align-items:center; }
  .prow input[type=text], .prow textarea { width:100%; }
  .pop__foot { display:flex; justify-content:flex-end; gap:12px; align-items:center; padding:12px 20px 18px; border-top:1px solid var(--line); margin-top:6px; }
  .pop__err { color:var(--danger); font-size:13px; padding:0 20px; }
  .ro-note { color:var(--muted); font-size:13px; padding:6px 20px 12px; font-style:italic; }
  button.icon.danger:hover { color: var(--danger); }
  .detail { padding: 4px 22px 22px; }
  .detail__title { display:flex; align-items:flex-start; gap:12px; font-size:21px; font-weight:600; color:var(--ink); line-height:1.3; margin-bottom:10px; }
  .detail__bar { width:14px; height:14px; border-radius:4px; flex:none; margin-top:6px; }
  .detail__row { display:flex; align-items:flex-start; gap:14px; padding:9px 0; color:var(--muted); font-size:14px; }
  .detail__row > svg { flex:none; color:var(--faint); margin-top:1px; }
  .detail__desc { white-space:pre-wrap; word-break:break-word; }
  /* ---------- mobile layout (HA narrow view, or a narrow window) ---------- */
  .calbtn { display:none; border:1px solid var(--line-strong); background:var(--card); color:var(--muted);
    border-radius:9px; padding:8px 13px; font:inherit; font-weight:600; font-size:13px; cursor:pointer;
    align-items:center; gap:7px; margin:0 0 14px; }
  .calbtn:hover { border-color:var(--kale); color:var(--ink); }
  .fab { position:fixed; right:18px; bottom:22px; width:56px; height:56px; border-radius:18px; border:0;
    background:var(--kale); color:#fff; display:none; place-items:center; cursor:pointer; z-index:45;
    box-shadow:0 8px 22px color-mix(in srgb, var(--kale) 50%, transparent); }
  .fab:hover { background:var(--kale-600); }
  .sheet { position:fixed; inset:0; z-index:55; display:none; align-items:flex-end; background: color-mix(in srgb, #0a0f0b 45%, transparent); }
  .sheet.is-open { display:flex; }
  .sheet__card { background:var(--card); border-top-left-radius:20px; border-top-right-radius:20px; width:100%;
    max-height:72vh; overflow:auto; padding:6px 18px 28px; box-shadow:0 -10px 40px rgba(0,0,0,.42); }
  .sheet__grip { width:40px; height:4px; border-radius:2px; background:var(--line-strong); margin:8px auto 14px; }
  .sheet__h { font-size:11px; font-weight:700; letter-spacing:.5px; text-transform:uppercase; color:var(--faint); margin-bottom:8px; }

  :host(.narrow) .cal-layout { grid-template-columns:1fr; }
  :host(.narrow) .cal-rail { display:none; }
  :host(.narrow) .seg { margin-left:0; }
  :host(.narrow) .calbtn { display:inline-flex; }
  :host(.narrow) .fab { display:grid; }
  :host(.narrow) .daycell { min-height:118px; padding:5px 4px; gap:3px; }
  :host(.narrow) .daynum { margin-left:0; }
  :host(.narrow) .ev { border-radius:999px; padding:2px 8px; font-weight:600; font-size:11px; gap:0; box-shadow:none;
    background: color-mix(in srgb, var(--evc) 20%, var(--card)); color: color-mix(in srgb, var(--evc) 62%, var(--ink)); }
  :host(.narrow) .ev .ev-dot, :host(.narrow) .ev .ev-time { display:none; }
`;

/* ---------- pure helpers ---------- */
function esc(s){ return String(s==null?"":s).replace(/[&<>"]/g,(c)=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c])); }
function pad2(n){ return (n<10?"0":"")+n; }
function iso(d){ return d.getFullYear()+"-"+pad2(d.getMonth()+1)+"-"+pad2(d.getDate()); }
function hm(d){ return pad2(d.getHours())+":"+pad2(d.getMinutes()); }
function parseDate(s){ const p=String(s).slice(0,10).split("-"); return new Date(+p[0],(+p[1])-1,+p[2]); }
function sameDay(a,b){ return a.getFullYear()===b.getFullYear()&&a.getMonth()===b.getMonth()&&a.getDate()===b.getDate(); }
function ft(d){ const h=d.getHours(),m=d.getMinutes(),ap=h<12?"am":"pm",hh=h%12||12; return m?hh+":"+pad2(m)+ap:hh+ap; }
function rangeLabel(a,b){ const m1=MONTHS[a.getMonth()].slice(0,3),m2=MONTHS[b.getMonth()].slice(0,3);
  return a.getMonth()===b.getMonth()?m1+" "+a.getDate()+" – "+b.getDate()+", "+b.getFullYear():m1+" "+a.getDate()+" – "+m2+" "+b.getDate()+", "+b.getFullYear(); }
function packLanes(evs){ const lanes=[],res={}; evs.forEach((x)=>{ const s=x._start.getTime(),en=s+x._dur*60000; let placed=false;
  for(let i=0;i<lanes.length;i++){ if(lanes[i]<=s){ lanes[i]=en; res[x.id]={idx:i}; placed=true; break; } }
  if(!placed){ res[x.id]={idx:lanes.length}; lanes.push(en); } });
  const n=lanes.length||1; Object.keys(res).forEach((k)=>{ res[k].count=n; }); return res; }

class KalePanel extends HTMLElement {
  set hass(hass) { const first = !this._hass; this._hass = hass; if (first && this.isConnected) this._boot(); }
  get narrow() { return this._narrow; }
  set narrow(v) { this._narrow = v; this._applyNarrow(); }
  // Mobile layout kicks in when HA reports a narrow (mobile) view OR the window is narrow,
  // so folding happens in mobile view regardless of the exact pixel width.
  _applyNarrow() {
    const narrow = !!this._narrow || (this._mq && this._mq.matches);
    this.classList.toggle("narrow", !!narrow);
    const bar = this.shadowRoot && this.shadowRoot.querySelector(".bar");
    if (bar) bar.classList.toggle("is-narrow", !!narrow);
  }
  connectedCallback() { if (this._hass && !this._booted) this._boot(); }

  _boot() {
    this._booted = true;
    this._tab = "cal";
    this._mode = "month";
    this._view = new Date();
    this._visible = null;          // Set of visible calendar keys (null until loaded)
    this._events = [];             // normalized events for the current range
    this._draft = { name:"", calendars:["all"], match:{ title_contains:"", event_type:"any", busy_only:false } };
    this.attachShadow({ mode:"open" });
    this.shadowRoot.innerHTML = `<style>${STYLE}</style>
      <div class="bar"><button class="menu" id="menu" aria-label="Open Home Assistant sidebar" title="Menu">${SVG.menu}</button><img class="logo" src="/kale_static/kale-icon.png" alt=""><b>Kale</b>
        <div class="tabs" id="tabs">
          <button class="tab" data-tab="cal">Calendar</button>
          <button class="tab" data-tab="accounts">Accounts</button>
          <button class="tab" data-tab="filters">Filtered calendars</button>
        </div>
      </div>
      <div class="wrap" id="content"></div>`;
    this._mq = window.matchMedia("(max-width: 820px)");
    this._mq.addEventListener("change", () => this._applyNarrow());
    this._applyNarrow();
    this.shadowRoot.getElementById("menu").addEventListener("click", () => {
      // Open/close HA's sidebar — mirrors ha-menu-button: "hass-toggle-menu" with an empty detail.
      this.dispatchEvent(new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true, detail: {} }));
    });
    this.shadowRoot.getElementById("tabs").addEventListener("click", (e) => {
      const b = e.target.closest(".tab"); if (b) this._go(b.dataset.tab);
    });
    this._go("cal");
  }

  _ws(msg) { return this._hass.callWS(msg); }
  _q(sel) { return this.shadowRoot.querySelector(sel); }
  _qa(sel) { return Array.from(this.shadowRoot.querySelectorAll(sel)); }
  get _c() { return this.shadowRoot.getElementById("content"); }
  _col(key) { return (this._colorOf && this._colorOf[key]) || "var(--kale)"; }

  _go(tab) {
    this._tab = tab;
    this._qa(".tab").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.tab === tab)));
    if (tab === "cal") this._renderCalendar();
    else if (tab === "accounts") this._renderAccounts();
    else this._renderFilters();
  }

  // =====================================================================
  //  Calendar
  // =====================================================================
  async _renderCalendar() {
    // Load account + calendar metadata (colors, read-only, emails).
    let accounts = [], calendars = [];
    try { [accounts, calendars] = await Promise.all([this._ws({ type:"kale/accounts" }), this._ws({ type:"kale/calendars" })]); }
    catch (err) { this._c.innerHTML = `<div class="empty">Could not load calendars.</div>`; return; }
    if (this._tab !== "cal") return;
    this._emailOf = {}; accounts.forEach((a) => { this._emailOf[a.account_id] = a.email; });
    this._calIndex = {}; this._cals = calendars;
    this._colorOf = assignColors(calendars);
    calendars.forEach((c) => { this._calIndex[c.key] = c; });
    if (this._visible === null) this._visible = new Set(calendars.map((c) => c.key));

    this._c.innerHTML = `
      <div class="cal-toolbar">
        <button class="btn ghost" id="calToday">Today</button>
        <div class="cal-nav"><button id="calPrev">${SVG.prev}</button><button id="calNext">${SVG.next}</button></div>
        <div class="cal-title" id="calTitle"></div>
        <div class="seg" id="calSeg">
          <button class="seg__b" data-view="month">Month</button>
          <button class="seg__b" data-view="week">Week</button>
          <button class="seg__b" data-view="day">Day</button>
        </div>
      </div>
      <button class="calbtn" id="calFilter">${SVG.filter} Calendars</button>
      <div class="cal-layout">
        <div class="cal-rail">
          <div class="mini" id="mini"></div>
          <div><div class="mycals__h">My calendars</div><div id="calToggles"></div></div>
        </div>
        <div class="cal-main">
          <div id="calMonth"><div class="cal-dow">${DOWS.map((x)=>`<span>${x}</span>`).join("")}</div><div class="cal-grid" id="calGrid"></div></div>
          <div id="calTime"></div>
        </div>
      </div>
      <button class="fab" id="calFab" aria-label="New event">${SVG.plus}</button>
      <div class="sheet" id="calSheet"><div class="sheet__card"><div class="sheet__grip"></div><div class="sheet__h">My calendars</div><div id="calSheetBody"></div></div></div>
      <div class="pop" id="pop"></div>`;

    this._q("#calPrev").onclick = () => this._nav(-1);
    this._q("#calNext").onclick = () => this._nav(1);
    this._q("#calToday").onclick = () => { this._view = new Date(); this._loadAndPaint(); };
    this._qa(".seg__b").forEach((b) => b.onclick = () => { this._mode = b.dataset.view; this._loadAndPaint(); });
    this._q("#pop").addEventListener("click", (e) => { if (e.target === this._q("#pop")) this._closeDialog(); });
    this._q("#calGrid").addEventListener("click", (e) => this._onMonthClick(e));
    this._q("#calTime").addEventListener("click", (e) => this._onTimeClick(e));
    this._q("#calFilter").onclick = () => this._q("#calSheet").classList.add("is-open");
    this._q("#calSheet").addEventListener("click", (e) => { if (e.target === this._q("#calSheet")) this._q("#calSheet").classList.remove("is-open"); });
    this._q("#calFab").onclick = () => this._openCreate(new Date(), 9, false);
    this._setupSwipe(this._q(".cal-main"));
    await this._loadAndPaint();
  }

  _range() {
    const v = this._view;
    if (this._mode === "month") {
      const y = v.getFullYear(), m = v.getMonth();
      const start = new Date(y, m, 1 - new Date(y, m, 1).getDay());
      const weeks = Math.ceil((new Date(y, m, 1).getDay() + new Date(y, m + 1, 0).getDate()) / 7);
      return [start, new Date(start.getFullYear(), start.getMonth(), start.getDate() + weeks * 7)];
    }
    if (this._mode === "week") {
      const days = this._weekDays();
      return [days[0], new Date(days[6].getFullYear(), days[6].getMonth(), days[6].getDate() + 1)];
    }
    return [new Date(v.getFullYear(), v.getMonth(), v.getDate()), new Date(v.getFullYear(), v.getMonth(), v.getDate() + 1)];
  }

  _weekDays() {
    const v = this._view, s = new Date(v.getFullYear(), v.getMonth(), v.getDate() - v.getDay()), r = [];
    for (let i = 0; i < 7; i++) r.push(new Date(s.getFullYear(), s.getMonth(), s.getDate() + i));
    return r;
  }

  async _loadAndPaint() {
    const [start, end] = this._range();
    try {
      const raw = await this._ws({ type:"kale/calendar/events", start:start.toISOString(), end:end.toISOString() });
      this._events = raw.map((ev) => {
        ev._start = ev.all_day ? parseDate(ev.start) : new Date(ev.start);
        ev._end = ev.all_day ? parseDate(ev.end) : new Date(ev.end);
        ev._dur = Math.max(15, (ev._end - ev._start) / 60000);
        return ev;
      });
    } catch (err) { this._events = []; }
    this._paint();
  }

  _visibleEvents() { return this._events.filter((e) => this._visible.has(e.calendar_key)); }

  _paint() {
    if (!this._q("#calMonth")) return;
    const month = this._mode === "month";
    this._qa(".seg__b").forEach((b) => b.classList.toggle("is-on", b.dataset.view === this._mode));
    this._q("#calMonth").style.display = month ? "" : "none";
    this._q("#calTime").style.display = month ? "none" : "";
    if (month) { this._q("#calTitle").textContent = MONTHS[this._view.getMonth()] + " " + this._view.getFullYear(); this._renderGrid(); }
    else if (this._mode === "week") { const wd = this._weekDays(); this._q("#calTitle").textContent = rangeLabel(wd[0], wd[6]); this._renderTimeGrid(wd); }
    else { const v = this._view; this._q("#calTitle").textContent = DOWF[v.getDay()] + ", " + MONTHS[v.getMonth()].slice(0,3) + " " + v.getDate(); this._renderTimeGrid([new Date(v)]); }
    this._renderMini();
    this._renderToggles();
  }

  _evRow(e) {
    const c = this._col(e.calendar_key);
    if (e.all_day) return `<div class="ev ev--allday" data-ev="${e.id}" style="--evc:${c}">${esc(e.summary)}</div>`;
    return `<div class="ev" data-ev="${e.id}" style="--evc:${c}"><span class="ev-dot"></span><span class="ev-time">${ft(e._start)}</span> ${esc(e.summary)}</div>`;
  }

  _renderGrid() {
    const v = this._view, y = v.getFullYear(), m = v.getMonth();
    const sd = new Date(y, m, 1).getDay(), start = new Date(y, m, 1 - sd);
    const today = new Date(); today.setHours(0,0,0,0);
    const dim = new Date(y, m + 1, 0).getDate(), weeks = Math.ceil((sd + dim) / 7);
    const evs = this._visibleEvents();
    let html = "";
    for (let i = 0; i < weeks * 7; i++) {
      const d = new Date(start.getFullYear(), start.getMonth(), start.getDate() + i);
      const dayEvs = evs.filter((x) => sameDay(x._start, d)).sort((a, b) => (b.all_day - a.all_day) || (a._start - b._start));
      const shown = dayEvs.slice(0, 3), more = dayEvs.length - shown.length;
      let rows = shown.map((e) => this._evRow(e)).join("");
      if (more > 0) rows += `<div class="ev-more">+${more} more</div>`;
      html += `<div class="daycell${d.getMonth() !== m ? " is-other" : ""}${d.getTime() === today.getTime() ? " is-today" : ""}" data-date="${iso(d)}"><span class="daynum">${d.getDate()}</span>${rows}</div>`;
    }
    this._q("#calGrid").innerHTML = html;
  }

  _renderTimeGrid(days) {
    const gtc = "58px repeat(" + days.length + ",minmax(0,1fr))";
    const today = new Date(); today.setHours(0,0,0,0);
    const evs = this._visibleEvents();
    const head = `<div class="tg-head" style="grid-template-columns:${gtc}"><div></div>` + days.map((d) =>
      `<div class="tgh${d.getTime() === today.getTime() ? " is-today" : ""}"><small>${DOWS[d.getDay()]}</small><b>${d.getDate()}</b></div>`).join("") + `</div>`;
    const allday = `<div class="tg-allday" style="grid-template-columns:${gtc}"><div class="gut">all-day</div>` + days.map((d) => {
      const de = evs.filter((x) => x.all_day && sameDay(x._start, d));
      return `<div class="tg-adcol">` + de.map((x) => `<div class="ev ev--allday" data-ev="${x.id}" style="--evc:${this._col(x.calendar_key)}">${esc(x.summary)}</div>`).join("") + `</div>`;
    }).join("") + `</div>`;
    let gut = `<div class="tg-gut">`; for (let h = 0; h < 24; h++) gut += `<div class="hr"><span>${h === 0 ? "" : (h % 12 || 12) + " " + (h < 12 ? "AM" : "PM")}</span></div>`; gut += `</div>`;
    const cols = days.map((d) => {
      const de = evs.filter((x) => !x.all_day && sameDay(x._start, d)).sort((a, b) => a._start - b._start);
      const lanes = packLanes(de);
      const inner = de.map((x) => {
        const top = (x._start.getHours() + x._start.getMinutes() / 60) * HH, hgt = Math.max(x._dur / 60 * HH - 2, 17);
        const L = lanes[x.id], w = 100 / L.count, left = L.idx * w;
        return `<div class="tgev" data-ev="${x.id}" style="top:${top}px;height:${hgt}px;left:calc(${left}% + 2px);width:calc(${w}% - 4px);--evc:${this._col(x.calendar_key)}"><b>${esc(x.summary)}</b><span class="t">${ft(x._start)}</span></div>`;
      }).join("");
      let nl = ""; if (d.getTime() === today.getTime()) { const now = new Date(); nl = `<div class="nowline" style="top:${(now.getHours() + now.getMinutes() / 60) * HH}px"><i></i></div>`; }
      return `<div class="tg-col" data-date="${iso(d)}" style="height:${24 * HH}px">${inner}${nl}</div>`;
    }).join("");
    this._q("#calTime").innerHTML = `<div class="tg"><style>.tg-col{background-size:100% ${HH}px}</style>${head}${allday}<div class="tg-scroll"><div class="tg-body" style="grid-template-columns:${gtc};height:${24 * HH}px">${gut}${cols}</div></div></div>`;
    const sc = this._q("#calTime .tg-scroll"); if (sc) sc.scrollTop = 7 * HH - 16;
  }

  _renderMini() {
    const v = this._view, y = v.getFullYear(), m = v.getMonth();
    const start = new Date(y, m, 1 - new Date(y, m, 1).getDay());
    const today = new Date(); today.setHours(0,0,0,0);
    let h = `<div class="mini__h">${MONTHS[m]} ${y}</div><div class="mini__grid">`;
    ["S","M","T","W","T","F","S"].forEach((x) => { h += `<span class="mini__dow">${x}</span>`; });
    for (let i = 0; i < 42; i++) {
      const d = new Date(start.getFullYear(), start.getMonth(), start.getDate() + i);
      h += `<span class="mini__d${d.getMonth() !== m ? " is-out" : ""}${d.getTime() === today.getTime() ? " is-today" : ""}" data-date="${iso(d)}">${d.getDate()}</span>`;
    }
    const mini = this._q("#mini"); if (!mini) return;
    mini.innerHTML = h + `</div>`;
    mini.querySelectorAll(".mini__d").forEach((el) => el.onclick = () => { this._view = parseDate(el.dataset.date); this._loadAndPaint(); });
  }

  _renderToggles() {
    const byAcct = {};
    this._cals.forEach((c) => { (byAcct[c.account_id] = byAcct[c.account_id] || []).push(c); });
    let html = "";
    Object.keys(byAcct).forEach((aid) => {
      html += `<div class="mycals__acct">${esc(this._emailOf[aid] || aid)}</div>`;
      html += byAcct[aid].map((c) => {
        const on = this._visible.has(c.key), col = this._col(c.key);
        return `<button class="mycal" data-vis="${c.key}"><span class="mccheck${on ? " is-on" : ""}" style="border-color:${col};background:${on ? col : "transparent"}">${on ? SVG.check : ""}</span><span class="mycal__n">${esc(c.name)}</span></button>`;
      }).join("");
    });
    // Same list feeds the desktop rail and the mobile bottom sheet.
    ["#calToggles", "#calSheetBody"].forEach((sel) => {
      const wrap = this._q(sel); if (!wrap) return;
      wrap.innerHTML = html;
      wrap.querySelectorAll(".mycal").forEach((b) => b.onclick = () => {
        const k = b.dataset.vis;
        if (this._visible.has(k)) this._visible.delete(k); else this._visible.add(k);
        this._paint();
      });
    });
  }

  _nav(dir) {
    const v = this._view;
    if (this._mode === "month") this._view = new Date(v.getFullYear(), v.getMonth() + dir, Math.min(v.getDate(), 15));
    else if (this._mode === "week") this._view = new Date(v.getFullYear(), v.getMonth(), v.getDate() + 7 * dir);
    else this._view = new Date(v.getFullYear(), v.getMonth(), v.getDate() + dir);
    this._loadAndPaint();
  }

  _findEvent(id) { return this._events.find((e) => e.id === id); }

  // Horizontal swipe navigates periods. Per request: swipe right → next, swipe left → previous.
  // (Most calendars do the reverse; flip the sign below to switch.)
  _setupSwipe(el) {
    if (!el) return;
    let sx = 0, sy = 0, st = 0;
    el.addEventListener("touchstart", (ev) => { const t = ev.changedTouches[0]; sx = t.clientX; sy = t.clientY; st = Date.now(); }, { passive: true });
    el.addEventListener("touchend", (ev) => {
      const t = ev.changedTouches[0], dx = t.clientX - sx, dy = t.clientY - sy;
      if (Date.now() - st < 600 && Math.abs(dx) > 60 && Math.abs(dx) > Math.abs(dy) * 1.6) {
        this._swiped = true;
        setTimeout(() => { this._swiped = false; }, 400);
        this._nav(dx > 0 ? 1 : -1);
      }
    }, { passive: true });
  }

  _onMonthClick(e) {
    if (this._swiped) return;
    const evEl = e.target.closest("[data-ev]");
    if (evEl) { const ev = this._findEvent(evEl.dataset.ev); if (ev) this._openEvent(ev, false); return; }
    const cell = e.target.closest(".daycell"); if (!cell) return;
    if (e.target.closest(".ev-more") || e.target.closest(".daynum")) { this._view = parseDate(cell.dataset.date); this._mode = "day"; this._loadAndPaint(); return; }
    this._openCreate(parseDate(cell.dataset.date), null, true);
  }

  _onTimeClick(e) {
    if (this._swiped) return;
    const evEl = e.target.closest("[data-ev]");
    if (evEl) { const ev = this._findEvent(evEl.dataset.ev); if (ev) this._openEvent(ev, false); return; }
    const col = e.target.closest(".tg-col");
    if (col) { const r = col.getBoundingClientRect(); const hr = Math.max(0, Math.min(23, Math.floor((e.clientY - r.top) / HH))); this._openCreate(parseDate(col.dataset.date), hr, false); }
  }

  // ---------- event create / edit dialog ----------
  _writableCals() { return this._cals.filter((c) => !c.read_only); }

  _openCreate(day, hour, allDay) {
    const w = this._writableCals();
    const start = new Date(day); if (!allDay) start.setHours(hour == null ? 9 : hour, 0, 0, 0);
    const end = new Date(start); if (allDay) end.setDate(end.getDate()); else end.setHours(end.getHours() + 1);
    this._openEvent({
      isNew: true, id: null, uid: null, calendar_key: w.length ? w[0].key : null,
      summary: "", all_day: allDay, location: "", description: "",
      _start: start, _end: end, read_only: false,
    }, true);
  }

  _openEvent(ev, isNew) {
    const ro = ev.read_only || (this._calIndex[ev.calendar_key] && this._calIndex[ev.calendar_key].read_only);
    const s = {
      isNew: !!isNew, id: ev.id, uid: ev.uid, origKey: ev.calendar_key, calendar_key: ev.calendar_key,
      title: ev.summary || "", all_day: !!ev.all_day, location: ev.location || "", description: ev.description || "",
      readOnly: !!ro && !isNew,
      startDT: ev._start, endDT: ev._end,
      startDate: iso(ev._start), startTime: hm(ev._start),
      endDate: iso(ev.all_day ? new Date(ev._end.getTime() - 86400000) : ev._end), endTime: hm(ev._end),
    };
    if (s.endDate < s.startDate) s.endDate = s.startDate;
    this._draftEvent = s;
    this._q("#pop").classList.add("is-open");
    // Existing events open as a read-only detail card (Edit switches to the form); new events go straight to the form.
    if (s.isNew) this._renderEventDialog();
    else this._renderEventDetail();
  }

  _fmtWhen(s) {
    const start = s.startDT, end = s.endDT;
    const full = (d) => DOWF[d.getDay()] + ", " + MONTHS[d.getMonth()] + " " + d.getDate();
    const short = (d) => MONTHS[d.getMonth()].slice(0, 3) + " " + d.getDate();
    if (s.all_day) {
      const last = new Date(end.getTime() - 86400000); // exclusive end -> inclusive last day
      return sameDay(start, last) ? "All day · " + full(start) : "All day · " + short(start) + " – " + short(last);
    }
    if (sameDay(start, end)) return full(start) + " · " + ft(start) + " – " + ft(end);
    return short(start) + " " + ft(start) + " – " + short(end) + " " + ft(end);
  }

  _renderEventDetail() {
    const s = this._draftEvent, col = this._col(s.calendar_key), ck = this._calIndex[s.calendar_key];
    const calName = ck ? ck.name : "", email = ck ? (this._emailOf[ck.account_id] || "") : "";
    const edit = !s.readOnly;
    this._q("#pop").innerHTML = `
      <div class="pop__card" role="dialog" aria-label="Event details">
        <div class="pop__top">
          <span class="grow"></span>
          ${edit ? `<button class="icon" id="evEdit" title="Edit" aria-label="Edit">${SVG.edit}</button>` : ""}
          ${edit ? `<button class="icon danger" id="evDelete" title="Delete" aria-label="Delete">${SVG.trash}</button>` : ""}
          <button class="icon" id="evClose" title="Close" aria-label="Close">${SVG.x}</button>
        </div>
        <div class="detail">
          <div class="detail__title"><span class="detail__bar" style="background:${col}"></span><span>${esc(s.title) || "(no title)"}</span></div>
          <div class="detail__row">${SVG.clock}<span>${esc(this._fmtWhen(s))}</span></div>
          <div class="detail__row">${SVG.cal}<span>${esc(calName)}${email ? ` · ${esc(email)}` : ""}${s.readOnly ? " (read-only)" : ""}</span></div>
          ${s.location ? `<div class="detail__row">${SVG.pin}<span>${esc(s.location)}</span></div>` : ""}
          ${s.description ? `<div class="detail__row">${SVG.text}<span class="detail__desc">${esc(s.description)}</span></div>` : ""}
        </div>
      </div>`;
    this._q("#evClose").onclick = () => this._closeDialog();
    if (edit) {
      this._q("#evEdit").onclick = () => this._renderEventDialog();
      this._q("#evDelete").onclick = () => this._deleteEvent();
    }
  }

  _renderEventDialog() {
    const s = this._draftEvent, w = this._writableCals();
    const ck = this._calIndex[s.calendar_key];
    const color = this._col(s.calendar_key);
    const dis = s.readOnly ? " disabled" : "";
    const calOptions = w.map((o) => `<option value="${o.key}"${o.key === s.calendar_key ? " selected" : ""}>${esc(o.name)} — ${esc(this._emailOf[o.account_id] || "")}</option>`).join("");
    const timeFields = s.all_day ? "" :
      `<input type="time" id="evStartTime" value="${s.startTime}"${dis}> <span style="color:var(--faint)">to</span> <input type="time" id="evEndTime" value="${s.endTime}"${dis}>`;
    this._q("#pop").innerHTML = `
      <div class="pop__card" role="dialog" aria-label="${s.isNew ? "New event" : "Event"}">
        <div class="pop__top"><span class="grow"></span><button class="icon" id="evClose" aria-label="Close">${SVG.x}</button></div>
        <div style="padding:0 20px 4px"><input class="pop__title" id="evTitle" placeholder="Add title" value="${esc(s.title)}"${dis}></div>
        ${s.readOnly ? `<div class="ro-note">This event is on a read-only calendar and can't be edited here.</div>` : ""}
        <div class="prow">${SVG.clock}<div class="inline">
          <input type="date" id="evStartDate" value="${s.startDate}"${dis}>
          ${timeFields}
          <label style="display:flex;gap:6px;align-items:center;color:var(--muted);font-size:13px;margin-left:auto"><input type="checkbox" id="evAllday"${s.all_day ? " checked" : ""}${dis}> All day</label>
        </div></div>
        ${s.all_day ? `<div class="prow">${SVG.clock}<div class="inline"><span style="color:var(--faint)">ends</span> <input type="date" id="evEndDate" value="${s.endDate}"${dis}></div></div>` : ""}
        <div class="prow">${SVG.cal}<div class="inline"><select id="evCal"${dis}>${calOptions || `<option>No writable calendar</option>`}</select><span class="dot" style="background:${color}"></span></div></div>
        <div class="prow">${SVG.pin}<div class="inline"><input type="text" id="evLoc" placeholder="Add location" value="${esc(s.location)}"${dis}></div></div>
        <div class="prow">${SVG.text}<div class="inline"><textarea id="evDesc" rows="2" placeholder="Add description"${dis}>${esc(s.description)}</textarea></div></div>
        <div class="pop__err" id="evErr"></div>
        <div class="pop__foot">
          ${!s.isNew && !s.readOnly ? `<button class="btn ghost sm" id="evDelete" style="margin-right:auto;color:var(--danger);border-color:transparent">Delete</button>` : ""}
          <button class="btn ghost sm" id="evCancel">${s.readOnly ? "Close" : "Cancel"}</button>
          ${s.readOnly ? "" : `<button class="btn sm" id="evSave">Save</button>`}
        </div>
      </div>`;
    const on = (id, ev, fn) => { const el = this._q("#" + id); if (el) el.addEventListener(ev, fn); };
    setTimeout(() => { const t = this._q("#evTitle"); if (t && !s.readOnly) t.focus(); }, 30);
    on("evClose", "click", () => this._closeDialog());
    on("evCancel", "click", () => this._closeDialog());
    on("evTitle", "input", (e) => { s.title = e.target.value; });
    on("evStartDate", "change", (e) => { s.startDate = e.target.value; });
    on("evEndDate", "change", (e) => { s.endDate = e.target.value; });
    on("evStartTime", "change", (e) => { s.startTime = e.target.value; });
    on("evEndTime", "change", (e) => { s.endTime = e.target.value; });
    on("evAllday", "change", (e) => { s.all_day = e.target.checked; this._renderEventDialog(); });
    on("evCal", "change", (e) => { s.calendar_key = e.target.value; this._renderEventDialog(); });
    on("evSave", "click", () => this._saveEvent());
    on("evDelete", "click", () => this._deleteEvent());
  }

  _closeDialog() { const p = this._q("#pop"); if (p) p.classList.remove("is-open"); }

  _composeDates(s) {
    if (s.all_day) {
      const end = parseDate(s.endDate); end.setDate(end.getDate() + 1); // API end is exclusive
      return { all_day: true, start: s.startDate, end: iso(end) };
    }
    const st = new Date(s.startDate + "T" + (s.startTime || "09:00"));
    let en = new Date((s.endDate || s.startDate) + "T" + (s.endTime || s.startTime || "10:00"));
    if (en <= st) en = new Date(st.getTime() + 3600000);
    return { all_day: false, start: st.toISOString(), end: en.toISOString() };
  }

  _showErr(msg) { const e = this._q("#evErr"); if (e) e.textContent = msg; }

  async _saveEvent() {
    const s = this._draftEvent;
    if (!s.calendar_key) { this._showErr("No writable calendar to save to."); return; }
    if (!s.title.trim()) { const t = this._q("#evTitle"); if (t) t.focus(); return; }
    const dates = this._composeDates(s);
    const base = { summary: s.title.trim(), location: s.location || null, description: s.description || null, ...dates };
    try {
      if (s.isNew) {
        await this._ws({ type: "kale/event/create", calendar_key: s.calendar_key, ...base });
      } else if (s.calendar_key !== s.origKey) {
        // Moved to another calendar: delete from the old one, recreate on the new.
        await this._ws({ type: "kale/event/create", calendar_key: s.calendar_key, ...base });
        await this._ws({ type: "kale/event/delete", calendar_key: s.origKey, uid: s.uid });
      } else {
        await this._ws({ type: "kale/event/update", calendar_key: s.calendar_key, event_id: s.id, ...base });
      }
    } catch (err) { this._showErr((err && err.message) || "Could not save event."); return; }
    this._closeDialog();
    this._loadAndPaint();
  }

  async _deleteEvent() {
    const s = this._draftEvent;
    try { await this._ws({ type: "kale/event/delete", calendar_key: s.origKey, uid: s.uid }); }
    catch (err) { this._showErr((err && err.message) || "Could not delete event."); return; }
    this._closeDialog();
    this._loadAndPaint();
  }

  // =====================================================================
  //  Accounts
  // =====================================================================
  async _renderAccounts() {
    let accounts = [], calendars = [];
    try { [accounts, calendars] = await Promise.all([this._ws({ type:"kale/accounts" }), this._ws({ type:"kale/calendars" })]); }
    catch (err) { this._c.innerHTML = `<div class="empty">Could not load accounts.</div>`; return; }
    this._colorOf = assignColors(calendars);
    const cards = accounts.map((a) => {
      const cals = calendars.filter((c) => c.account_id === a.account_id).map((c) =>
        `<div class="row"><span class="dot" style="background:${this._col(c.key)}"></span>
          <span class="grow">${esc(c.name)}</span>
          <span class="badge">${c.read_only ? "read-only" : "read / write"}</span></div>`).join("");
      return `<div class="card"><div class="row"><span class="grow"><b>${esc(a.email)}</b>
        <div class="muted">Google · ${a.calendar_count} calendars${a.needs_reauth ? " · ⚠ sign-in needed" : ""}</div></span></div>${cals}</div>`;
    }).join("");
    this._c.innerHTML = `
      <div style="display:flex;align-items:flex-start;justify-content:space-between;gap:12px">
        <div><h2>Accounts</h2><p class="sub">Connected Google accounts and their calendars.</p></div>
        <a class="btn" href="/config/integrations/integration/kale" title="Connect another Google account">+ Add account</a>
      </div>
      ${cards || `<div class="empty">No accounts connected yet — use "Add account" to connect Google.</div>`}`;
  }

  // =====================================================================
  //  Filtered calendars
  // =====================================================================
  async _renderFilters() {
    let filters = [], calendars = [];
    try { [filters, calendars] = await Promise.all([this._ws({ type:"kale/filters/list" }), this._ws({ type:"kale/calendars" })]); }
    catch (err) { this._c.innerHTML = `<div class="empty">Could not load filters.</div>`; return; }
    this._calendars = calendars;
    this._colorOf = assignColors(calendars);
    const list = filters.map((f) =>
      `<div class="row"><span class="grow"><b>${esc(f.name)}</b>
        <div class="muted">${esc(f.entity_id)}</div></span>
        <button class="icon" data-del="${f.id}" title="Delete">✕</button></div>`).join("");
    this._c.innerHTML = `<h2>Filtered calendars</h2>
      <p class="sub">Saved searches that become calendar entities. Point a native <b>Calendar</b> automation trigger at one — HA gives you the "minutes before/after" there.</p>
      <div class="card">${list || `<div class="empty">No filtered calendars yet.</div>`}</div>
      <div class="card" id="builder"></div>`;
    this._qa("[data-del]").forEach((b) => b.onclick = async () => {
      await this._ws({ type:"kale/filters/remove", filter_id: b.dataset.del }); this._renderFilters();
    });
    this._renderBuilder();
  }

  _renderBuilder() {
    const d = this._draft, cals = this._calendars || [];
    const chips = cals.map((c) => {
      const on = d.calendars.includes("all") || d.calendars.includes(c.key);
      return `<button class="chip" data-cal="${c.key}" aria-pressed="${on}"><span class="dot" style="background:${this._col(c.key)}"></span>${esc(c.name)}</button>`;
    }).join("");
    const b = this._q("#builder");
    b.innerHTML = `<div style="padding:16px">
      <h2 style="font-size:16px">New filtered calendar</h2>
      <label class="f"><span>Name</span><input id="name" value="${esc(d.name)}" placeholder="e.g. Work meetings" style="width:100%"></label>
      <label class="f"><span>Source calendars <span class="muted">(none = all)</span></span></label>
      <div class="chips" id="cals">${chips}</div>
      <div class="grid2" style="margin-top:14px">
        <label class="f"><span>Title contains</span><input id="title" value="${esc(d.match.title_contains)}" placeholder="any title" style="width:100%"></label>
        <label class="f"><span>Event type</span><select id="etype" style="width:100%">
          <option value="any"${d.match.event_type==="any"?" selected":""}>Timed or all-day</option>
          <option value="timed"${d.match.event_type==="timed"?" selected":""}>Timed only</option>
          <option value="all_day"${d.match.event_type==="all_day"?" selected":""}>All-day only</option>
        </select></label>
      </div>
      <label class="f" style="display:flex;align-items:center;gap:8px"><input type="checkbox" id="busy"${d.match.busy_only?" checked":""}><span style="margin:0">Busy events only</span></label>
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
      await this._ws({ type:"kale/filters/add", name: d.name, calendars: d.calendars, match: d.match });
      this._draft = { name:"", calendars:["all"], match:{ title_contains:"", event_type:"any", busy_only:false } };
      this._renderFilters();
    };
    this._preview();
  }

  async _preview() {
    const el = this._q("#preview"); if (!el) return;
    try {
      const evs = await this._ws({ type:"kale/filters/preview", calendars: this._draft.calendars, match: this._draft.match, count: 5 });
      el.textContent = evs.length ? "Next matches: " + evs.map((e) => e.summary).join(", ") : "No upcoming events match these filters.";
    } catch (err) { el.textContent = ""; }
  }
}

customElements.define("kale-panel", KalePanel);
