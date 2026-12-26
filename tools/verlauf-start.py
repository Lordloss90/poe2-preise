"""Holt einmalig den bisherigen Preisverlauf einer Liga von poe.ninja (ein Preis pro Tag seit Ligastart).

Aufruf: python tools/verlauf-start.py <Zielordner>   (am besten nachmittags, dann sind die Tageswerte frisch)
Ergebnis: <Zielordner>/<liga>/start.json, Aufbau siehe tools/verlauf.py. Spaetere Tage liefert der taegliche Stand.
poe.ninja begrenzt die Anfragen (HTTP 429). Darum hoechstens eine pro Sekunde, und eine verlangte Wartezeit wird eingehalten.
Dauert etwa 30 Minuten. Jede Antwort landet in <Zielordner>/../verlauf-cache, nach einem Abbruch geht es dort weiter.
"""
import hashlib, json, re, sys, time, urllib.error, urllib.parse, urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from verlauf import EXCHANGE, STASH, rund, schluessel

API = "https://poe.ninja/poe2/api/economy"

CACHE = Path(sys.argv[1]).resolve().parent / "verlauf-cache" if len(sys.argv) > 1 else None

def hole(pfad, **q):
    url = f"{API}/{pfad}?{urllib.parse.urlencode(q)}"
    datei = CACHE / (str(datetime.now(timezone.utc).date()) + "-" + hashlib.sha1(url.encode()).hexdigest()[:16] + ".json")
    if datei.exists():
        return json.loads(datei.read_text(encoding="utf-8"))
    for versuch in range(1, 6):
        time.sleep(1)
        try:
            r = urllib.request.Request(url, headers={"User-Agent": "poe2-item-reference/1.0 (personal tool)"})
            with urllib.request.urlopen(r, timeout=30) as a:
                d = json.load(a)
            datei.parent.mkdir(parents=True, exist_ok=True)
            datei.write_text(json.dumps(d), encoding="utf-8")
            return d
        except urllib.error.HTTPError as e:
            if e.code != 429 or versuch == 5:
                raise
            warten = int(e.headers.get("Retry-After") or 120) + 5
            print(f"  Limit erreicht, warte {warten} s", flush=True)
            time.sleep(warten)
        except OSError:
            if versuch >= 3:
                raise
            time.sleep(5 * versuch)

def paare(liga, typ, details_id):
    """{Waehrung: {Tag: (Kurs, Volumen in Divine)}}"""
    d = hole("exchange/current/details", league=liga, type=typ, id=details_id)
    return {p["id"]: {h["timestamp"][:10]: (h["rate"], h["volumePrimaryValue"]) for h in p["history"]} for p in d["pairs"]}

def main(ziel):
    liga, heute = hole("leagues")[0]["id"], datetime.now(timezone.utc).date()
    div = paare(liga, "Currency", "divine-orb")
    kurs = {w: {t: k for t, (k, _) in div[w].items() if k} for w in ("chaos", "exalted")}
    werte, fehler = {}, []
    for typ in EXCHANGE + STASH:
        ex = typ in EXCHANGE
        d = hole("exchange/current/overview" if ex else "stash/current/item/overview", league=liga, type=typ)
        namen = {i["id"]: i for i in d.get("items") or []}
        for x in d["lines"]:
            try:
                tage = {}
                if ex:
                    meta = namen[x["id"]]
                    key = schluessel({"t": typ, "n": meta["name"]})
                    if x["id"] != "divine":
                        # Wie poe.ninja: an jedem Tag zaehlt die Waehrung, in der die meisten Stueck gehandelt wurden.
                        p, bestes = paare(liga, typ, meta["detailsId"]), {}
                        for w, tw in p.items():
                            for t, (k, v) in tw.items():
                                inDiv = k if w == "divine" else k / kurs[w][t] if w in kurs and t in kurs[w] else None
                                if inDiv and v and v / inDiv >= bestes.get(t, 0):   # Tage ohne Handel haben nur Platzhalterpreise
                                    bestes[t], tage[t] = v / inDiv, inDiv
                else:
                    key = schluessel({"t": typ, "n": x["name"], "b": x.get("baseType"), "r": x.get("variant"), "k": x.get("corrupted")})
                    for h in hole("stash/current/item/history", league=liga, type=typ, id=x["id"]):
                        tage[str(heute - timedelta(days=h["daysAgo"]))] = h["value"]
                werte[key] = tage
            except Exception as e:
                fehler.append(f"{typ} {x.get('name') or x['id']}: {e}")
        print(f"{typ}: {len(d['lines'])}", flush=True)
    if len(fehler) > 20:
        raise SystemExit(f"{len(fehler)} Fehler, nichts gespeichert. Spaeter noch einmal starten.\n" + "\n".join(fehler[:20]))
    # Der laufende Tag fehlt mit Absicht, er kommt aus dem aktuellen Preis.
    # Tage mit nur wenigen Preisen (vor dem Ligastart) sind Ausreisser und fallen weg.
    anzahl = Counter(t for w in werte.values() for t in w if t < str(heute))
    tage = sorted(t for t, n in anzahl.items() if n >= 100)
    anfang, n = datetime.fromisoformat(tage[0]).date(), (heute - datetime.fromisoformat(tage[0]).date()).days
    alle = [str(anfang + timedelta(days=i)) for i in range(n)]
    res = {"league": liga, "start": tage[0], "chaos": [rund(kurs["chaos"].get(t)) for t in alle], "exalted": [rund(kurs["exalted"].get(t)) for t in alle],
           "p": {k: [rund(w.get(t)) for t in alle] for k, w in werte.items() if any(t in w for t in alle)}}
    datei = Path(ziel) / re.sub(r"[^a-z0-9]+", "-", liga.lower()).strip("-") / "start.json"
    datei.parent.mkdir(parents=True, exist_ok=True)
    datei.write_text(json.dumps(res, ensure_ascii=False, separators=(",", ":")).replace('],"', '],\n"'), encoding="utf-8", newline="\n")
    print(f"{len(res['p'])} Verlaeufe ab {tage[0]} gespeichert, {len(fehler)} Fehler", *fehler[:20], sep="\n")

if __name__ == "__main__":
    main(sys.argv[1])
