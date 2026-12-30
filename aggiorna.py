"""Legge i feed di notizie e ricrea sito/index.html."""
import datetime as dt, html, json, os, re, urllib.parse, urllib.request
import unicodedata
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from zoneinfo import ZoneInfo

# Fonti delle notizie per sezione: parole cercate su Google News (italiano o inglese) oppure indirizzo di un feed RSS
def g(lingua, parole):
    return (lingua, parole)

SEZIONI = [
    ("it", [g("it", "freccette when:7d"), g("it", "darts PDC when:7d"),
            g("it", "site:oasport.it freccette when:14d"), g("it", "site:gazzetta.it freccette when:14d"),
            g("it", "site:sport.sky.it freccette when:14d"), g("it", "site:eurosport.it freccette when:14d")]),
    ("en", ["https://feeds.bbci.co.uk/sport/darts/rss.xml",
            g("en", "site:pdc.tv darts when:7d"), g("en", "site:dartsnews.com when:3d"),
            g("en", "site:skysports.com darts when:7d"), g("en", "site:espn.com darts when:7d"),
            g("en", "site:livedarts.com when:7d"), g("en", "site:sportinglife.com darts when:7d"),
            g("en", "site:theguardian.com darts when:14d"), g("en", "site:wdf.sport darts when:14d")]),
]
ROMA = ZoneInfo("Europe/Rome")

def leggi(fonte):
    if isinstance(fonte, str):
        url = fonte
    else:
        lingua, parole = fonte
        paese = "IT" if lingua == "it" else "GB"
        url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
            {"q": parole, "hl": lingua, "gl": paese, "ceid": f"{paese}:{lingua}"})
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
    if isinstance(fonte, str) and "bbci" in fonte:
        voci = [(d, t + " - BBC Sport", l) for d, t, l in voci]
    return sorted(voci, reverse=True)

def raccogli(fonti):
    """Unisce più fonti; se una non risponde si usano le altre."""
    voci, titoli = [], set()
    for f in fonti:
        try:
            for v in leggi(f):
                chiave = v[1].rsplit(" - ", 1)[0].lower()
                if chiave not in titoli:
                    titoli.add(chiave)
                    voci.append(v)
        except Exception as e:
            print("Fonte non disponibile:", f, e)
    return sorted(voci, reverse=True)

def wiki(sito, **p):
    p.update(action="query", format="json", formatversion="2")
    req = urllib.request.Request(f"https://{sito}/w/api.php?" + urllib.parse.urlencode(p),
        headers={"User-Agent": "PaginaFreccette/1.0 (pagina amatoriale su GitHub Pages)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["query"]

GIOCATORI = []  # (nome, voce di Wikipedia), riempito da classifica()

def pdc(nome):
    """Indirizzo della pagina del giocatore sul sito PDC."""
    n = nome.translate(str.maketrans("łŁøØđĐ", "lLoOdD"))
    n = unicodedata.normalize("NFKD", n).encode("ascii", "ignore").decode().lower()
    return "https://www.pdc.tv/players/" + re.sub(r"[^a-z0-9]+", "-", n.replace("'", "")).strip("-")

def a_blocchi(sito, titoli, **p):
    """Interroga Wikipedia a gruppi di 50 e restituisce {titolo richiesto: pagina}."""
    out = {}
    for i in range(0, len(titoli), 50):
        gruppo = titoli[i:i+50]
        q = wiki(sito, titles="|".join(gruppo), redirects="1", **p)
        cambi = {c["from"]: c["to"] for k in ("normalized", "redirects") for c in q.get(k, [])}
        pagine = {v["title"]: v for v in q["pages"]}
        for t in gruppo:
            x = cambi.get(t, t)
            x = cambi.get(x, x)
            if x in pagine:
                out[t] = pagine[x]
    return out

def galleria():
    try:
        nomi = dict((voce, nome) for nome, voce in GIOCATORI)
        immagini = a_blocchi("en.wikipedia.org", list(nomi), prop="pageimages", piprop="name",
                             pilicense="free", pilimit="50")
        file = {v: "File:" + p["pageimage"].replace("_", " ") for v, p in immagini.items() if "pageimage" in p}
        info = a_blocchi("commons.wikimedia.org", list(set(file.values())), prop="imageinfo",
                         iiprop="url|extmetadata", iiurlwidth="400")
        foto = []
        for voce, f in file.items():
            if "imageinfo" not in info.get(f, {}):
                continue
            x = info[f]["imageinfo"][0]
            m = x["extmetadata"]
            autore = html.unescape(re.sub("<[^>]+>", "", m.get("Artist", {}).get("value", "autore non indicato"))).strip()
            foto.append([nomi[voce], x["thumburl"], x["descriptionurl"],
                         f'{autore}, {m.get("LicenseShortName", {}).get("value", "")}', pdc(nomi[voce])])
    except Exception as e:
        print("Foto non disponibili:", e)
        return ""
    if not foto:
        return ""
    dati = json.dumps(foto).replace("<", "\\u003c")
    return ('<style>#foto h2,#foto p{grid-column:1/-1;margin-bottom:0}#foto{display:grid;grid-template-columns:repeat(auto-fill,minmax(11rem,1fr));gap:1rem}'
            'figure{margin:0;animation:entra .6s}figure img{width:100%;height:15rem;object-fit:cover;object-position:top}figcaption{font-size:.8rem}</style>'
            '<div id="foto"></div><script>(()=>{const F=' + dati + ';' + """
const box=document.getElementById("foto"),el=(t,x,d)=>{const e=document.createElement(t);if(x)e.textContent=x;d.append(e);return e};
el("h2","I professionisti",box);el("p",F.length+" giocatori con una foto libera. Cambiano da sole.",box);
F.sort(()=>Math.random()-.5);let n=0;const posti=[];
function metti(p){const[nome,src,fonte,credito,pagina]=F[n++%F.length];p.textContent="";const f=el("figure","",p),a=el("a","",f);a.href=pagina;a.target="_blank";a.rel="noopener";
const i=el("img","",a);i.src=src;i.alt=nome;const c=el("figcaption","",f);el("b",nome,c);el("br","",c);const l=el("a","Foto: "+credito,c);l.href=fonte}
for(let i=0;i<Math.min(8,F.length);i++){const p=el("div","",box);posti.push(p);metti(p)}
let k=0;if(F.length>posti.length)setInterval(()=>{if(!box.matches(":hover,:focus-within"))metti(posti[k++%posti.length])},2500);
addEventListener("DOMContentLoaded",()=>document.querySelector("footer").before(box))})()</script>""")

class Tabella(HTMLParser):
    """Raccoglie le righe delle tabelle di Wikipedia."""
    def __init__(self):
        super().__init__(); self.righe=[]; self.riga=None; self.cella=None; self.voci={}; self.voce=None
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and self.cella is not None and a.get("href", "").startswith("/wiki/") and ":" not in a["href"]:
            self.voce = urllib.parse.unquote(a["href"][6:]).replace("_", " ")
        if tag == "tr": self.riga = []
        elif tag in ("td", "th") and self.riga is not None: self.cella = ""
        elif tag == "img" and self.cella is not None: self.cella += a.get("alt") if a.get("alt") in ("Increase", "Decrease", "Steady") else ""
    def handle_data(self, d):
        if self.cella is not None: self.cella += d
    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cella is not None:
            self.riga.append(self.cella.strip()); self.cella = None
            if self.voce:
                self.voci[self.riga[-1]] = self.voce; self.voce = None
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
    GIOCATORI[:] = [(c[2], t.voci.get(c[2], c[2])) for c in righe]
    corpo = ""
    for pos, var, nome, soldi in righe:
        var = "=" if var in ("", "Steady") else var.replace("Increase", "▲").replace("Decrease", "▼").replace(" ", "")
        corpo += (f'<tr tabindex="0"><td>{pos}</td><td>{html.escape(var)}</td>'
                  f'<td><a href="{pdc(nome)}" target="_blank" rel="noopener" onclick="event.stopPropagation()">{html.escape(nome)}</a></td><td>{html.escape(soldi)}</td></tr>')
    return ('<div id="classifica"><h2>Classifica mondiale PDC</h2>'
            f'<p>Premi in denaro validi per la classifica{", dati al " + data[1] + " (in inglese)" if data else ""}. Fonte: '
            '<a href="https://en.wikipedia.org/wiki/PDC_World_Rankings">Wikipedia</a>, CC BY-SA.</p>'
            '<input id="trova" type="search" placeholder="Cerca un giocatore" aria-label="Cerca un giocatore">'
            '<p id="scheda" class="grande" aria-live="polite">Il nome apre la pagina PDC; il resto della riga mostra i dettagli.</p>'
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
})</script>"""

# Titolo della pagina: cambialo qui
TITOLO = "Sbronzi di Sisal"

# Foto di sfondo: voce di Wikipedia di cui usare l'immagine
SFONDO = "File:GreatHall03.jpg"  # interno: Great Hall di Alexandra Palace

def tema():
    """Grafica scura da palco con foto vera sullo sfondo."""
    foto, credito = "", ""
    try:
        info = wiki("commons.wikimedia.org", titles=SFONDO, prop="imageinfo",
                    iiprop="url|extmetadata", iiurlwidth="1600")["pages"][0]["imageinfo"][0]
        meta = info["extmetadata"]
        autore = html.unescape(re.sub("<[^>]+>", "", meta.get("Artist", {}).get("value", "autore non indicato"))).strip()
        licenza = meta.get("LicenseShortName", {}).get("value", "")
        foto = f',url("{info["thumburl"]}")'
        credito = (f'<p><a href="{html.escape(info["descriptionurl"])}">Foto di sfondo: '
                   f'{html.escape(autore)}, {html.escape(licenza)}</a></p>')
    except Exception as e:
        print("Sfondo non disponibile:", e)
    return ('<style>body::before{content:"";position:fixed;inset:0;z-index:-1;'
            f'background:linear-gradient(#0a0b1266,#0a0b12d9){foto} center/cover}}</style>'
            f'<div class="credito">{credito}<small>Versione 8</small></div>')

def pagina(sezioni, adesso, foto=""):
    with open("curiosita.txt", encoding="utf-8") as f:
        fatti = [r.strip() for r in f if r.strip()]
    elenco = "<br><br>".join(html.escape(x) for x in fatti)
    tutte, visti = [], set()
    for lingua, voci in sezioni:
        for data, testo, link in voci[:40]:
            titolo, _, fonte = testo.rpartition(" - ")
            titolo = titolo or testo
            if titolo.lower() not in visti:
                visti.add(titolo.lower())
                tutte.append((data.astimezone(ROMA), titolo, fonte if titolo != testo else "Notizia", link, lingua))
    blocchi, giorno = "", None
    for n, (data, titolo, fonte, link, lingua) in enumerate(sorted(tutte, reverse=True)):
        if data.date() != giorno:
            giorno = data.date()
            diff = (adesso.date() - giorno).days
            nome = "Oggi" if diff == 0 else "Ieri" if diff == 1 else f"{data:%d/%m}"
            blocchi += ("</div>" if blocchi else "") + f'<div class="gruppo"><h3 class="giorno">{nome}</h3>'
        cat = lingua + (" mondiale" if re.search(r"mondial|world|ally pally", titolo, re.I) else "")
        blocchi += (f'<a class="news card{" top" if n == 0 else ""}" data-cat="{cat}" href="{html.escape(link)}" target="_blank" rel="noopener">'
                    f'<small><b>{html.escape(fonte)}</b><time>{data:%H:%M}</time></small>{html.escape(titolo)}</a>')
    chips = "".join(f'<button data-f="{v}" aria-pressed="{str(not v).lower()}">{t}</button>'
                    for v, t in [("", "Tutte"), ("mondiale", "Mondiale"), ("it", "In italiano"), ("en", "In inglese")])
    blocchi = (f'<div id="notizie"><div class="barra chips">{chips}</div><input id="cerca" type="search" placeholder="Cerca notizia o giocatore">'
               + (blocchi + "</div>" if blocchi else "<p>Nessuna notizia per ora.</p>") + "</div>")
    with open("modello.html", encoding="utf-8") as f:
        out = f.read()
    out = re.sub(r"<h1>.*?</h1>", lambda m: f"<h1>{html.escape(TITOLO)}</h1>", out)
    out = re.sub(r"<title>.*?</title>", lambda m: f"<title>{html.escape(TITOLO)}</title>", out)
    out = out.replace("Fonte delle notizie: Google News;", "Fonti delle notizie: Google News e BBC Sport;")
    return (out.replace("{{CURIOSITA}}", elenco)
               .replace("{{AGGIORNATO}}", f"{adesso:%d/%m/%Y alle %H:%M}")
               .replace("{{SEZIONI}}", blocchi)
               .replace("<footer>", foto + "<footer>"))

if __name__ == "__main__":
    # Se un feed non risponde lo script si ferma e resta online la versione precedente
    dati = [(t, raccogli(f)) for t, f in SEZIONI]
    if not any(v for _, v in dati):
        raise SystemExit("Nessuna fonte risponde")
    os.makedirs("sito", exist_ok=True)
    with open("sito/index.html", "w", encoding="utf-8") as f:
        f.write(pagina(dati, dt.datetime.now(ROMA), classifica() + galleria() + tema()))
    with open("sito/app.webmanifest", "w", encoding="utf-8") as f:
        f.write("{\n  \"id\": \"/freccette/\",\n  \"name\": \"Darts Arena – Sbronzi di Sisal\",\n  \"short_name\": \"Darts Arena\",\n  \"description\": \"Segnapunti, statistiche e mondo delle freccette.\",\n  \"lang\": \"it\",\n  \"start_url\": \"/freccette/\",\n  \"scope\": \"/freccette/\",\n  \"display\": \"standalone\",\n  \"orientation\": \"portrait\",\n  \"background_color\": \"#080d19\",\n  \"theme_color\": \"#080d19\",\n  \"icons\": [{\"src\":\"icon.svg\",\"sizes\":\"any\",\"type\":\"image/svg+xml\",\"purpose\":\"any\"}]\n}")
    with open("sito/icon.svg", "w", encoding="utf-8") as f:
        f.write("<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 512 512\"><rect width=\"512\" height=\"512\" rx=\"112\" fill=\"#080d19\"/><circle cx=\"256\" cy=\"256\" r=\"190\" fill=\"none\" stroke=\"#35e6a2\" stroke-width=\"18\"/><circle cx=\"256\" cy=\"256\" r=\"120\" fill=\"none\" stroke=\"#ff4057\" stroke-width=\"18\"/><circle cx=\"256\" cy=\"256\" r=\"48\" fill=\"#35e6a2\"/><path d=\"M256 256 390 105l-24 110z\" fill=\"#fff\"/><path d=\"m366 215 24-110 25 24-49 86z\" fill=\"#ff4057\"/></svg>")
    with open("sito/sw.js", "w", encoding="utf-8") as f:
        f.write("const CACHE = \"darts-arena-v1\";\nself.addEventListener(\"install\", event => event.waitUntil(caches.open(CACHE).then(cache => cache.addAll([\"./\", \"./app.webmanifest\", \"./icon.svg\"])).then(() => self.skipWaiting())));\nself.addEventListener(\"activate\", event => event.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(key => key !== CACHE).map(key => caches.delete(key)))).then(() => self.clients.claim())));\nself.addEventListener(\"fetch\", event => {\n const request=event.request;\n if(request.method!==\"GET\" || new URL(request.url).origin!==self.location.origin) return;\n if(request.mode===\"navigate\") event.respondWith(fetch(request).then(response=>{caches.open(CACHE).then(cache=>cache.put(\"./\",response.clone()));return response;}).catch(()=>caches.match(\"./\")));\n});")
