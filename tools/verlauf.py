"""Legt aus data/prices.js einen Tagesstand fuer den Preisverlauf ab.

Aufruf: python tools/verlauf.py data/prices.js <Zielordner>
Ergebnis: <Zielordner>/<liga>/JJJJ-MM-TT.json (Datum in UTC), ein Stand pro Tag.
Ein vollstaendiger Tagesstand wird nie ueberschrieben, einer mit fehlenden Kategorien nur durch einen besseren.
Felder wie in prices.js: p = Preis in Divine, v = Angebote bzw. Handelsvolumen, c/s = 7-Tage-Trend in Prozent.
"""
import json, re, sys
from pathlib import Path

def lies_preise(datei):
    s = Path(datei).read_text(encoding="utf-8").strip()
    if not s.startswith("window.PRICES="):
        raise SystemExit(f"{datei}: unbekanntes Format")
    return json.loads(s[len("window.PRICES="):].rstrip(";"))

def main(quelle, ziel):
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
            return
    zeilen = [json.dumps({k: v for k, v in l.items() if k != "i"}, ensure_ascii=False, separators=(",", ":")) for l in d["lines"]]
    kopf = json.dumps({"league": d["league"], "updated": d["updated"], "rates": d["rates"], "failed": fehlt}, ensure_ascii=False)
    datei.parent.mkdir(parents=True, exist_ok=True)
    datei.write_text(kopf[:-1] + ', "lines": [\n' + ",\n".join(zeilen) + "\n]}\n", encoding="utf-8", newline="\n")
    print(f"{datei.name}: {len(zeilen)} Preise gespeichert.")

if __name__ == "__main__":
    main(*sys.argv[1:3])
