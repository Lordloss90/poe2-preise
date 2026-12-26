"""Preisverlauf: legt Tagesstaende ab und baut daraus die Datei fuer das Diagramm.

Aufruf: python tools/verlauf.py data/prices.js <Zielordner> [data/verlauf.js]
1. <Zielordner>/<liga>/JJJJ-MM-TT.json (Datum in UTC), ein Stand pro Tag.
   Ein vollstaendiger Tagesstand wird nie ueberschrieben, einer mit fehlenden Kategorien nur durch einen besseren.
   Felder wie in prices.js: p = Preis in Divine, v = Angebote bzw. Handelsvolumen, c/s = 7-Tage-Trend in Prozent.
2. Mit dritter Angabe: data/verlauf.js aus start.json (siehe verlauf-start.py) und allen Tagesstaenden.
   start = erster Tag, p = je Item ein Preis in Divine pro Tag (null = kein Preis), chaos/exalted = Kurs von 1 Divine.
"""
import json, re, sys
from datetime import date, datetime, timedelta
from pathlib import Path

EXCHANGE = "Currency Fragments Abyss UncutGems LineageSupportGems Essences SoulCores Idols Runes Ritual Expedition Delirium Breach Verisium Forgemarks".split()
STASH = "UniqueWeapons UniqueArmours UniqueAccessories UniqueFlasks UniqueCharms UniqueJewels UniqueSanctumRelics UniqueTablets PrecursorTablets".split()

def rund(x):
    return None if not x else float(f"{x:.4g}") if x < 1000 else round(x)

def schluessel(l):
    """Gleich gebaut wie vkey() in index.html."""
    return "|".join([l["t"], l["n"], l.get("b") or "", l.get("r") or "", "1" if l.get("k") else ""])

def baue(ordner, ziel):
    start = ordner / "start.json"
    d = json.loads(start.read_text(encoding="utf-8")) if start.exists() else None
    tage, bis, liga = {}, None, d and d["league"]
    if d:
        a = date.fromisoformat(d["start"])
        for i, (c, e) in enumerate(zip(d["chaos"], d["exalted"])):
            tage[a + timedelta(days=i)] = (c, e, {k: w[i] for k, w in d["p"].items() if w[i]})
        bis = max(tage)
    for f in sorted(ordner.glob("????-??-??.json")):
        s = json.loads(f.read_text(encoding="utf-8"))
        # Ein Stand aus den ersten Stunden (UTC) enthaelt noch die Preise des Vortags.
        t = (datetime.fromisoformat(s["updated"].replace("Z", "")) - timedelta(hours=6)).date()
        if bis and t <= bis:
            continue
        liga = s["league"]
        tage[t] = (s["rates"]["chaos"], s["rates"]["exalted"], {schluessel(l): l["p"] for l in s["lines"]})
    if not tage:
        raise SystemExit("Noch keine Tagesstaende vorhanden.")
    a = min(tage)
    alle = [tage.get(a + timedelta(days=i), (None, None, {})) for i in range((max(tage) - a).days + 1)]
    keys = sorted({k for t in alle for k in t[2]})
    res = {"league": liga, "start": str(a), "chaos": [rund(t[0]) for t in alle], "exalted": [rund(t[1]) for t in alle], "p": {k: [rund(t[2].get(k)) for t in alle] for k in keys}}
    Path(ziel).write_text("window.VERLAUF=" + json.dumps(res, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8", newline="\n")
    print(f"{Path(ziel).name}: {len(keys)} Verlaeufe, {len(alle)} Tage ab {a}.")

def lies_preise(datei):
    s = Path(datei).read_text(encoding="utf-8").strip()
    if not s.startswith("window.PRICES="):
        raise SystemExit(f"{datei}: unbekanntes Format")
    return json.loads(s[len("window.PRICES="):].rstrip(";"))

def speichere(quelle, ziel):
    d = lies_preise(quelle)
    if len(d["lines"]) < 300 or not d.get("rates"):
        raise SystemExit("Zu wenige Daten, kein Tagesstand gespeichert.")
    tag = d["updated"][:10]
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", tag):
        raise SystemExit(f"Ungueltiges Datum: {d['updated']}")
    liga = re.sub(r"[^a-z0-9]+", "-", d["league"].lower()).strip("-")
    datei = Path(ziel) / liga / f"{tag}.json"
    fehlt = d.get("failed") or []
    if datei.exists():
        alt = json.loads(datei.read_text(encoding="utf-8")).get("failed") or []
        if len(alt) <= len(fehlt):
            print(f"{datei.name} gibt es schon.")
            return datei.parent
    zeilen = [json.dumps({k: v for k, v in l.items() if k != "i"}, ensure_ascii=False, separators=(",", ":")) for l in d["lines"]]
    kopf = json.dumps({"league": d["league"], "updated": d["updated"], "rates": d["rates"], "failed": fehlt}, ensure_ascii=False)
    datei.parent.mkdir(parents=True, exist_ok=True)
    datei.write_text(kopf[:-1] + ', "lines": [\n' + ",\n".join(zeilen) + "\n]}\n", encoding="utf-8", newline="\n")
    print(f"{datei.name}: {len(zeilen)} Preise gespeichert.")
    return datei.parent

if __name__ == "__main__":
    ordner = speichere(*sys.argv[1:3])
    if len(sys.argv) > 3:
        baue(ordner, sys.argv[3])
