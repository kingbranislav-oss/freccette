"""Legge i feed di notizie e ricrea sito/index.html."""
import datetime as dt, html, json, os, re, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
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

# Voci di Wikipedia (in inglese) di cui mostrare la foto: aggiungi o togli nomi qui
FOTO = ["Luke Littler", "Luke Humphries", "Michael van Gerwen", "Gerwyn Price",
        "Phil Taylor (darts player)", "Fallon Sherrock",
        "PDC World Darts Championship", "Alexandra Palace"]

def wiki(sito, **p):
    p.update(action="query", format="json", formatversion="2")
    req = urllib.request.Request(f"https://{sito}/w/api.php?" + urllib.parse.urlencode(p),
        headers={"User-Agent": "PaginaFreccette/1.0 (pagina amatoriale su GitHub Pages)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["query"]

def galleria():
    figure = ""
    for nome in FOTO:
        try:
            voce = wiki("en.wikipedia.org", titles=nome, redirects="1", prop="pageimages",
                        piprop="name", pilicense="free")["pages"][0]
            info = wiki("commons.wikimedia.org", titles="File:" + voce["pageimage"], prop="imageinfo",
                        iiprop="url|extmetadata", iiurlwidth="500")["pages"][0]["imageinfo"][0]
            meta = info["extmetadata"]
            autore = re.sub("<[^>]+>", "", meta.get("Artist", {}).get("value", "autore non indicato"))
            licenza = meta.get("LicenseShortName", {}).get("value", "")
            titolo = html.escape(nome.split(" (")[0])
            figure += (f'<figure><img src="{html.escape(info["thumburl"])}" alt="{titolo}" loading="lazy">'
                       f'<figcaption><b>{titolo}</b><br><a href="{html.escape(info["descriptionurl"])}">'
                       f'Foto: {html.escape(html.unescape(autore).strip())}, {html.escape(licenza)}</a></figcaption></figure>')
        except Exception as e:
            print("Foto non trovata:", nome, e)
    if not figure:
        return ""
    return ('<style>#foto{display:grid;grid-template-columns:repeat(auto-fill,minmax(11rem,1fr));gap:1rem}'
            '#foto h2{grid-column:1/-1}figure{margin:0}figure img{width:100%;height:14rem;object-fit:cover;object-position:top}'
            'figcaption{font-size:.8rem}</style>'
            f'<div id="foto"><h2>Protagonisti e tornei</h2>{figure}</div>'
            '<script>addEventListener("DOMContentLoaded",()=>document.querySelector("footer").before(document.getElementById("foto")))</script>')

class Tabella(HTMLParser):
    """Raccoglie le righe delle tabelle di Wikipedia."""
    def __init__(self):
        super().__init__(); self.righe=[]; self.riga=None; self.cella=None
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "tr": self.riga = []
        elif tag in ("td", "th") and self.riga is not None: self.cella = ""
        elif tag == "img" and self.cella is not None: self.cella += a.get("alt") if a.get("alt") in ("Increase", "Decrease", "Steady") else ""
    def handle_data(self, d):
        if self.cella is not None: self.cella += d
    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cella is not None:
            self.riga.append(self.cella.strip()); self.cella = None
        elif tag == "tr" and self.riga is not None:
            self.righe.append(self.riga); self.riga = None

def classifica():
    try:
        url = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode({"action": "parse",
            "page": "PDC World Rankings", "prop": "text", "redirects": "1", "format": "json", "formatversion": "2"})
        req = urllib.request.Request(url, headers={"User-Agent": "PaginaFreccette/1.0 (https://github.com/kingbranislav-oss/freccette)"})
        with urllib.request.urlopen(req, timeout=30) as r:
            testo = json.load(r)["parse"]["text"]
        t = Tabella(); t.feed(testo)
        righe = [c for c in t.righe if len(c) == 4 and c[0].isdigit() and "£" in c[3]]
        if not righe:
            raise ValueError("tabella non trovata")
    except Exception as e:
        print("Classifica non disponibile:", e)
        return ('<div id="classifica"><h2>Classifica mondiale PDC</h2><p>Non disponibile: '
                + html.escape(str(e)) + '</p><input id="trova" hidden><table><tbody></tbody></table></div>' + SCRIPT_MENU)
    data = re.search(r"Rankings as of (\d{1,2} \w+ \d{4})", re.sub("<[^>]+>", "", testo))
    corpo = ""
    for pos, var, nome, soldi in righe:
        var = "=" if var in ("", "Steady") else var.replace("Increase", "▲").replace("Decrease", "▼").replace(" ", "")
        corpo += (f'<tr tabindex="0"><td>{pos}</td><td>{html.escape(var)}</td>'
                  f'<td>{html.escape(nome)}</td><td>{html.escape(soldi)}</td></tr>')
    return ('<div id="classifica"><h2>Classifica mondiale PDC</h2>'
            f'<p>Premi in denaro validi per la classifica{", dati al " + data[1] + " (in inglese)" if data else ""}. Fonte: '
            '<a href="https://en.wikipedia.org/wiki/PDC_World_Rankings">Wikipedia</a>, CC BY-SA.</p>'
            '<input id="trova" type="search" placeholder="Cerca un giocatore" aria-label="Cerca un giocatore">'
            '<p id="scheda" class="grande" aria-live="polite">Tocca un giocatore per le sue statistiche.</p>'
            '<div class="scorri"><table><thead><tr><th>Pos.</th><th>Var.</th><th>Giocatore</th><th>Premi</th></tr></thead>'
            f'<tbody>{corpo}</tbody></table></div></div>' + SCRIPT_MENU)

SCRIPT_MENU = """<style>.menu{position:sticky;top:0;z-index:5;display:flex;flex-wrap:wrap;gap:1.25rem;background:var(--fondo);padding:.75rem 0;border-bottom:1px solid var(--testo)}
.scorri{max-height:28rem;overflow:auto}table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:.4rem;border-bottom:1px solid var(--riga)}tbody tr{cursor:pointer}tbody tr:hover{background:var(--riga)}</style>
<script>addEventListener("DOMContentLoaded",()=>{
const c=document.getElementById("classifica"),f=document.querySelector("footer");f.before(c);
const righe=[...c.querySelectorAll("tbody tr")],soldi=r=>Number(r.cells[3].textContent.replace(/[^0-9]/g,""));
document.getElementById("trova").oninput=e=>{const q=e.target.value.toLowerCase();righe.forEach(r=>r.hidden=!r.cells[2].textContent.toLowerCase().includes(q))};
righe.forEach((r,i)=>{const apri=()=>{const d=i?soldi(righe[i-1])-soldi(r):0;
document.getElementById("scheda").textContent=r.cells[2].textContent+"\\nPosizione: "+r.cells[0].textContent+" ("+r.cells[1].textContent+")\\nPremi: "+r.cells[3].textContent+(i?"\\nDistacco da chi precede: £"+d.toLocaleString("it-IT"):"\\nNumero 1 del mondo")};
r.onclick=apri;r.onkeydown=e=>{if(e.key=="Enter")apri()}});
const nav=document.createElement("nav");nav.className="menu";
for(const[n,s]of[["Notizie",".colonne"],["Giochi","#giochi"],["Classifica e statistiche","#classifica"],["Foto","#foto"]]){const t=document.querySelector(s);if(!t)continue;t.style.scrollMarginTop="4rem";const b=document.createElement("a");b.textContent=n;b.href="#";b.onclick=e=>{e.preventDefault();t.scrollIntoView({behavior:"smooth"})};nav.append(b)}
document.querySelector(".data").after(nav)})</script>"""

# Titolo della pagina: cambialo qui
TITOLO = "Sbronzi di Sisal"

# Foto di sfondo: voce di Wikipedia di cui usare l'immagine
SFONDO = "Alexandra Palace"

def tema():
    """Grafica scura da palco con foto vera sullo sfondo."""
    foto, credito = "", ""
    try:
        voce = wiki("en.wikipedia.org", titles=SFONDO, redirects="1", prop="pageimages",
                    piprop="name", pilicense="free")["pages"][0]
        info = wiki("commons.wikimedia.org", titles="File:" + voce["pageimage"], prop="imageinfo",
                    iiprop="url|extmetadata", iiurlwidth="1920")["pages"][0]["imageinfo"][0]
        meta = info["extmetadata"]
        autore = html.unescape(re.sub("<[^>]+>", "", meta.get("Artist", {}).get("value", "autore non indicato"))).strip()
        licenza = meta.get("LicenseShortName", {}).get("value", "")
        foto = f',url("{info["thumburl"]}") center/cover fixed'
        credito = (f'<p><a href="{html.escape(info["descriptionurl"])}">Foto di sfondo: '
                   f'{html.escape(autore)}, {html.escape(licenza)}</a></p>')
    except Exception as e:
        print("Sfondo non disponibile:", e)
    return ('<style>:root{color-scheme:dark;--fondo:#0b1020;--testo:#f2f4f8;--verde:#2ee59d;--rosso:#ff3b4e;--riga:#2a3350}'
            f'body{{background:linear-gradient(#050814b0,#050814d9){foto};background-color:#050814}}'
            '#bersaglio,body::before{display:none}main{background:#0b1020ed;border-top:6px solid var(--rosso)}'
            'h1{font-family:"Arial Narrow",Impact,system-ui,sans-serif;font-style:italic;text-transform:uppercase}'
            'h2{border-bottom-color:var(--rosso)}</style>'
            f'<div class="credito">{credito}<small>Versione 5</small></div>')

def pagina(sezioni, adesso, foto=""):
    with open("curiosita.txt", encoding="utf-8") as f:
        fatti = [r.strip() for r in f if r.strip()]
    elenco = "<br><br>".join(html.escape(x) for x in fatti)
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
    out = re.sub(r"<h1>.*?</h1>", lambda m: f"<h1>{html.escape(TITOLO)}</h1>", out)
    out = re.sub(r"<title>.*?</title>", lambda m: f"<title>{html.escape(TITOLO)}</title>", out)
    return (out.replace("{{CURIOSITA}}", elenco)
               .replace("{{AGGIORNATO}}", f"{adesso:%d/%m/%Y alle %H:%M}")
               .replace("{{SEZIONI}}", blocchi)
               .replace("<footer>", foto + "<footer>"))

if __name__ == "__main__":
    # Se un feed non risponde lo script si ferma e resta online la versione precedente
    dati = [(t, leggi(q)) for t, q in SEZIONI]
    os.makedirs("sito", exist_ok=True)
    with open("sito/index.html", "w", encoding="utf-8") as f:
        f.write(pagina(dati, dt.datetime.now(ROMA), galleria() + classifica() + tema()))
