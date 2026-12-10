"""Bericht als Text, JSON oder HTML ausgeben."""
from __future__ import annotations

import base64
import datetime as dt
import html
import json

from .version import APP_NAME, APP_VERSION


def als_text(b) -> str:
    z = []
    z.append("%s v%s – Prüfbericht" % (APP_NAME, APP_VERSION))
    z.append("=" * 72)
    z.append("Datei:   %s" % b.pfad)
    z.append("Format:  %s" % b.format_name)
    z.append("Geprüft: %s" % dt.datetime.now().strftime("%d.%m.%Y %H:%M:%S"))
    z.append("")
    z.append("KERNANGABEN")
    z.append("-" * 72)
    for k, v in b.fakten_sortiert():
        quelle = b.fakten_quelle.get(k)
        z.append("%-28s %s%s" % (k + ":", v, ("   [Quelle: %s]" % quelle) if quelle else ""))
    for a in b.abschnitte:
        z.append("")
        z.append(a.titel.upper())
        z.append("-" * 72)
        for k, v in a.eintraege:
            z.append("%-36s %s" % (k + ":", str(v).replace("\n", "\n" + " " * 37)))
    for t in b.tabellen:
        z.append("")
        z.append(t.titel.upper())
        z.append("-" * 72)
        z.append(" | ".join(t.spalten))
        for zeile in t.zeilen:
            z.append(" | ".join(str(x) for x in zeile))
    if b.hinweise:
        z.append("")
        z.append("HINWEISE")
        z.append("-" * 72)
        for h in b.hinweise:
            z.append("- " + h)
    return "\n".join(z) + "\n"


def als_json(b) -> str:
    daten = {
        "programm": "%s %s" % (APP_NAME, APP_VERSION),
        "datei": str(b.pfad),
        "format": b.format_name,
        "geprueft": dt.datetime.now().isoformat(timespec="seconds"),
        "kernangaben": [{"name": k, "wert": v, "quelle": b.fakten_quelle.get(k, "")} for k, v in b.fakten_sortiert()],
        "abschnitte": [{"titel": a.titel, "eintraege": [{"name": k, "wert": v} for k, v in a.eintraege]}
                       for a in b.abschnitte],
        "tabellen": [{"titel": t.titel, "spalten": t.spalten, "zeilen": t.zeilen} for t in b.tabellen],
        "bilder": [{"titel": i.titel, "typ": i.typ, "groesse": len(i.daten)} for i in b.bilder],
        "hinweise": b.hinweise,
    }
    return json.dumps(daten, ensure_ascii=False, indent=2)


def als_html(b) -> str:
    e = html.escape
    teile = ["""<!DOCTYPE html><html lang="de"><head><meta charset="utf-8">
<title>Prüfbericht – %s</title>
<style>
body{background:#14171C;color:#E6E9EE;font-family:"Segoe UI",system-ui,sans-serif;margin:0;padding:28px;}
h1{font-size:20px;margin:0 0 4px} h2{font-size:14px;color:#8A92A0;text-transform:uppercase;letter-spacing:.08em;
margin:28px 0 8px;display:flex;align-items:center;gap:8px}
h2::before{content:"";width:8px;height:8px;border-radius:50%%;background:#35D0BA;display:inline-block}
.karte{background:#181C22;border:1px solid #262B33;border-radius:10px;padding:14px 18px;margin-bottom:10px}
table{border-collapse:collapse;width:100%%;font-size:13px} td,th{padding:6px 10px;border-bottom:1px solid #262B33;
text-align:left;vertical-align:top} th{color:#8A92A0;font-weight:600} td.k{color:#8A92A0;width:34%%}
.fakten{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:10px}
.fakt{background:#0F1216;border:1px solid #262B33;border-radius:8px;padding:10px 12px}
.fakt .n{color:#8A92A0;font-size:11px;text-transform:uppercase;letter-spacing:.06em}
.fakt .w{color:#35D0BA;font-size:15px;margin-top:4px;word-break:break-word}
.hinweis{color:#FFB84D} img{max-width:320px;border-radius:8px;border:1px solid #262B33;margin:6px 12px 6px 0}
.klein{color:#8A92A0;font-size:12px}
</style></head><body>""" % e(b.pfad.name)]
    teile.append("<h1>%s</h1><div class='klein'>%s · %s · geprüft %s mit %s v%s</div>" % (
        e(b.pfad.name), e(b.format_name), e(str(b.pfad)), dt.datetime.now().strftime("%d.%m.%Y %H:%M"),
        e(APP_NAME), e(APP_VERSION)))
    if b.fakten:
        teile.append("<h2>Kernangaben</h2><div class='fakten'>")
        for k, v in b.fakten_sortiert():
            teile.append("<div class='fakt'><div class='n'>%s</div><div class='w'>%s</div>"
                         "<div class='klein'>%s</div></div>" % (e(k), e(v), e(b.fakten_quelle.get(k, ""))))
        teile.append("</div>")
    if b.bilder:
        teile.append("<h2>Vorschaubilder</h2><div class='karte'>")
        for bild in b.bilder:
            mime = {"jpg": "image/jpeg", "png": "image/png", "bmp": "image/bmp", "gif": "image/gif"}[bild.typ]
            teile.append("<img title='%s' src='data:%s;base64,%s'>" % (
                e(bild.titel), mime, base64.b64encode(bild.daten).decode()))
        teile.append("</div>")
    for a in b.abschnitte:
        teile.append("<h2>%s</h2><div class='karte'><table>" % e(a.titel))
        for k, v in a.eintraege:
            teile.append("<tr><td class='k'>%s</td><td>%s</td></tr>" % (e(k), e(str(v)).replace("\n", "<br>")))
        teile.append("</table></div>")
    for t in b.tabellen:
        teile.append("<h2>%s</h2><div class='karte'><table><tr>%s</tr>" % (
            e(t.titel), "".join("<th>%s</th>" % e(s) for s in t.spalten)))
        for zeile in t.zeilen:
            teile.append("<tr>%s</tr>" % "".join("<td>%s</td>" % e(str(x)) for x in zeile))
        teile.append("</table></div>")
    if b.hinweise:
        teile.append("<h2>Hinweise</h2><div class='karte'>")
        for h in b.hinweise:
            teile.append("<p class='hinweis'>%s</p>" % e(h))
        teile.append("</div>")
    teile.append("</body></html>")
    return "".join(teile)
