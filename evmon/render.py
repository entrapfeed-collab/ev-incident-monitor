"""Outputs: static HTML feed, JSON, CSV and an RSS feed of incidents."""
from __future__ import annotations

import csv
import html
import json
import os
from datetime import datetime, timezone
from email.utils import format_datetime

FIELDS = ["id", "first_seen", "last_seen", "category", "primary_type", "types", "make", "model",
          "country", "headline", "headline_orig", "lang", "n_reports", "suppression", "first_url"]


def write_all(incidents, outdir, stats=None):
    os.makedirs(outdir, exist_ok=True)
    generated = datetime.now(timezone.utc).isoformat(timespec="seconds")
    payload = {"generated": generated, "count": len(incidents), "incidents": incidents}
    with open(os.path.join(outdir, "incidents.json"), "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(outdir, "incidents.csv"), "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(FIELDS)
        for i in incidents:
            w.writerow([i["id"], i["first_seen"], i["last_seen"], i["category"], i["primary_type"],
                        "; ".join(i["types"]), i["make"], i["model"], i["country"], i["headline"],
                        i["headline_orig"], i["lang"], i["n_reports"], "; ".join(i["suppression"]),
                        i["sources"][0]["url"] if i["sources"] else ""])
    _rss(incidents, os.path.join(outdir, "feed.xml"), generated)
    _html(payload, os.path.join(outdir, "index.html"), stats or {})


def _rss(incidents, path, generated):
    items = []
    for i in incidents[:200]:
        if i["category"] == "micromobility":
            continue
        url = i["sources"][0]["url"] if i["sources"] else ""
        try:
            pub = format_datetime(datetime.fromisoformat(i["first_seen"]))
        except Exception:
            pub = ""
        desc = f'{i["primary_type"]} | {i["category"]} | {i["make"]} {i["model"]} | {i["country"]} | ' \
               f'{i["n_reports"]} report(s)'
        if i["suppression"]:
            desc += " | " + "; ".join(i["suppression"])
        items.append(f"<item><title>{html.escape(i['headline'])}</title><link>{html.escape(url)}</link>"
                     f"<guid isPermaLink='false'>evmon-{i['id']}</guid><pubDate>{pub}</pubDate>"
                     f"<description>{html.escape(desc)}</description></item>")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("<?xml version='1.0' encoding='UTF-8'?><rss version='2.0'><channel>"
                 "<title>Global EV Incident Monitor</title><link>./index.html</link>"
                 "<description>EV, hybrid, e-bus and e-truck fires, crashes and battery incidents"
                 f"</description><lastBuildDate>{generated}</lastBuildDate>{''.join(items)}"
                 "</channel></rss>")


def _html(payload, path, stats):
    data = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(TEMPLATE.replace("/*DATA*/null", data))


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Global EV Incident Monitor</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--ink:#16202b;--mut:#5b6775;--line:#dde2e8;--acc:#b3261e;--chip:#eef1f5}
@media (prefers-color-scheme:dark){:root{--bg:#101418;--card:#192027;--ink:#e6ebf0;--mut:#98a4b0;--line:#2a333d;--acc:#ff6b5e;--chip:#222b34}}
*{box-sizing:border-box}body{margin:0;font:15px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--ink)}
header{padding:18px 22px;border-bottom:1px solid var(--line);background:var(--card)}
h1{margin:0;font-size:20px}h1 span{color:var(--acc)}.sub{color:var(--mut);font-size:13px;margin-top:4px}
.bar{display:flex;flex-wrap:wrap;gap:8px;padding:12px 22px;position:sticky;top:0;background:var(--bg);border-bottom:1px solid var(--line);z-index:2}
select,input{font:inherit;padding:6px 8px;border:1px solid var(--line);border-radius:6px;background:var(--card);color:var(--ink)}
input{flex:1;min-width:180px}.stats{display:flex;gap:18px;padding:12px 22px;flex-wrap:wrap}
.stat b{display:block;font-size:22px}.stat{color:var(--mut);font-size:12px}
main{padding:6px 22px 40px;max-width:1100px}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px 14px;margin:10px 0}
.card h3{margin:0 0 4px;font-size:16px}.meta{color:var(--mut);font-size:13px}
.chip{display:inline-block;background:var(--chip);border-radius:999px;padding:1px 9px;margin:4px 4px 0 0;font-size:12px}
.chip.t{color:var(--acc);font-weight:600}.orig{color:var(--mut);font-size:13px;font-style:italic}
details{margin-top:6px;font-size:13px}a{color:inherit}.supp{margin-top:6px;font-size:13px}
.empty{color:var(--mut);padding:30px 0}
</style></head><body>
<header><h1><span>&#9889;</span> Global EV Incident Monitor</h1>
<div class="sub">EV, hybrid/PHEV, e-bus and e-truck fires, crashes, submersions and entrapments, screened from world news. <span id="gen"></span></div></header>
<div class="bar">
<input id="q" placeholder="Search headline, make, country">
<select id="cat"><option value="">All vehicles (no micromobility)</option><option>passenger EV</option><option>hybrid/PHEV</option><option>bus</option><option>truck</option><option value="micromobility">Micromobility only</option><option value="*">Everything</option></select>
<select id="typ"><option value="">All incident types</option></select>
<select id="cty"><option value="">All countries</option></select>
<select id="days"><option value="7">Last 7 days</option><option value="30" selected>Last 30 days</option><option value="120">Last 120 days</option><option value="0">All</option></select>
</div>
<div class="stats" id="stats"></div>
<main id="list"></main>
<script>
const DATA=/*DATA*/null;
const $=s=>document.querySelector(s);
const esc=s=>(s??"").toString().replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const safeUrl=u=>/^https?:\/\//i.test(u||"")?u:"#";
$("#gen").textContent="Updated "+new Date(DATA.generated).toLocaleString();
const uniq=k=>[...new Set(DATA.incidents.flatMap(i=>k==="types"?i.types:[i[k]]).filter(Boolean))].sort();
uniq("types").forEach(t=>$("#typ").add(new Option(t,t)));
uniq("country").forEach(t=>$("#cty").add(new Option(t,t)));
function render(){
 const q=$("#q").value.toLowerCase(),cat=$("#cat").value,typ=$("#typ").value,cty=$("#cty").value,days=+$("#days").value;
 const cut=days?Date.now()-days*864e5:0;
 const rows=DATA.incidents.filter(i=>{
  if(cat===""&&i.category==="micromobility")return false;
  if(cat&&cat!=="*"&&i.category!==cat)return false;
  if(typ&&!i.types.includes(typ))return false;
  if(cty&&i.country!==cty)return false;
  if(cut&&Date.parse(i.last_seen)<cut)return false;
  if(q&&!(i.headline+" "+i.headline_orig+" "+i.make+" "+i.model+" "+i.country).toLowerCase().includes(q))return false;
  return true});
 const count=f=>rows.filter(f).length;
 $("#stats").innerHTML=[["Incidents",rows.length],["Fires",count(i=>i.types.some(t=>t.includes("fire")))],
  ["While charging",count(i=>i.types.includes("fire while charging"))],["Post-crash fire",count(i=>i.types.includes("post-crash fire"))],
  ["Entrapment",count(i=>i.types.includes("entrapment/extrication"))],["Submersion",count(i=>i.types.includes("submersion"))],
  ["Countries",new Set(rows.map(i=>i.country).filter(Boolean)).size]]
  .map(([k,v])=>`<div class="stat"><b>${v}</b>${k}</div>`).join("");
 $("#list").innerHTML=rows.length?rows.map(i=>{
  const src=i.sources[0]||{};
  return `<div class="card"><h3><a href="${esc(safeUrl(src.url))}" target="_blank" rel="noopener noreferrer">${esc(i.headline)}</a></h3>
  ${i.lang!=="en"&&i.headline_orig!==i.headline?`<div class="orig">${esc(i.headline_orig)}</div>`:""}
  <div class="meta">${esc(new Date(i.first_seen).toLocaleDateString())} · ${esc(i.country||"country unknown")} · ${esc(i.n_reports)} report${i.n_reports>1?"s":""}</div>
  <div>${i.types.map(t=>`<span class="chip t">${esc(t)}</span>`).join("")}<span class="chip">${esc(i.category)}</span>${i.make?`<span class="chip">${esc(i.make+" "+(i.model||""))}</span>`:""}</div>
  ${i.suppression.length?`<div class="supp"><b>Suppression / ops notes:</b> ${i.suppression.map(esc).join(" · ")}</div>`:""}
  <details><summary>Sources (${i.sources.length})</summary>${i.sources.map(s=>`<div><a href="${esc(safeUrl(s.url))}" target="_blank" rel="noopener noreferrer">${esc(s.title_en||s.title)}</a> <span class="meta">${esc(s.outlet||"")} · ${esc(s.lang)}</span></div>`).join("")}</details>
  </div>`}).join(""):`<div class="empty">No incidents match these filters.</div>`;
}
["q","cat","typ","cty","days"].forEach(id=>$("#"+id).addEventListener("input",render));render();
</script></body></html>"""
