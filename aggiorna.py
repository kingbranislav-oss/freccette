"""Legge i feed di notizie e ricrea sito/index.html."""
import datetime as dt, html, os, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo

# Cambia qui le ricerche: (titolo della sezione, parole cercate)
SEZIONI = [
    ("Tornei e risultati", "freccette (torneo OR mondiale OR finale OR risultati) when:14d"),
    ("Ultime notizie", "freccette OR darts PDC when:7d"),
]
ROMA = ZoneInfo("Europe/Rome")

def leggi(query):
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": query, "hl": "it", "gl": "IT", "ceid": "IT:it"})
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        root = ET.fromstring(r.read())
    voci = []
    for i in root.iter("item"):
        link = i.findtext("link", "")
        if not link.startswith("https://"):
            continue
        voci.append((parsedate_to_datetime(i.findtext("pubDate")),
                     i.findtext("title", ""), link))
    return sorted(voci, reverse=True)

def pagina(sezioni, adesso):
    with open("curiosita.txt", encoding="utf-8") as f:
        fatti = [r.strip() for r in f if r.strip()]
    fatto = fatti[adesso.toordinal() % len(fatti)]
    blocchi, visti = "", set()
    for titolo, voci in sezioni:
        righe = ""
        nuove = [v for v in voci if v[2] not in visti][:10]
        for data, testo, link in nuove:
            visti.add(link)
            righe += (f'<li><a href="{html.escape(link)}" target="_blank" rel="noopener">'
                      f'{html.escape(testo)}</a><time>{data.astimezone(ROMA):%d/%m, %H:%M}</time></li>')
        righe = righe or "<li>Nessuna notizia per ora.</li>"
        blocchi += f"<section><h2>{titolo}</h2><ul>{righe}</ul></section>"
    with open("modello.html", encoding="utf-8") as f:
        out = f.read()
    return (out.replace("{{CURIOSITA}}", "<br><br>".join(html.escape(x) for x in fatti))
               .replace("{{AGGIORNATO}}", f"{adesso:%d/%m/%Y alle %H:%M}")
               .replace("{{SEZIONI}}", blocchi))

if __name__ == "__main__":
    # Se un feed non risponde lo script si ferma e resta online la versione precedente
    dati = [(t, leggi(q)) for t, q in SEZIONI]
    os.makedirs("sito", exist_ok=True)
    with open("sito/index.html", "w", encoding="utf-8") as f:
        f.write(pagina(dati, dt.datetime.now(ROMA)))
