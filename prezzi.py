"""Scarica i prezzi in euro degli ETF di etf_lista.json (gira ogni giorno di Borsa su GitHub Actions).

Per ogni ETF salva in prezzi.json:
- il prezzo del primo giorno di Borsa dal 2 di ogni mese (il giorno in cui la simulazione compra);
- l'ultimo prezzo di chiusura e le variazioni a 1 mese, 1 anno e 5 anni.
Gli ETF senza dati in euro vengono saltati e scritti nel log.
"""
import bisect, json, pathlib, statistics, time, urllib.request
from datetime import datetime, timedelta, timezone

QUI = pathlib.Path(__file__).parent
UA = {"User-Agent": "Mozilla/5.0"}
GIORNO = 2


def get(url):
    for t in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read().decode()
        except Exception as e:
            print("  riprovo", url, e)
            time.sleep(4 * (t + 1))
    return None


def yahoo(sim):
    testo = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sim}?period1=1262304000&period2=9999999999&interval=1d")
    try:
        r = json.loads(testo)["chart"]["result"][0]
    except Exception:
        return None, {}
    out = {}
    for ts, v in zip(r.get("timestamp") or [], r["indicators"]["quote"][0]["close"]):
        if v:
            out[datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d")] = v
    return r["meta"].get("currency"), out


def pulisci(serie):
    """Toglie i prezzi isolati palesemente sbagliati (più del 25% lontani da entrambi i vicini)."""
    giorni = sorted(serie)
    tolti = 0
    for i in range(1, len(giorni) - 1):
        a, b, c = serie[giorni[i - 1]], serie[giorni[i]], serie[giorni[i + 1]]
        if abs(b / a - 1) > 0.25 and abs(b / c - 1) > 0.25:
            del serie[giorni[i]]
            tolti += 1
    return tolti


def mensili(serie):
    giorni = sorted(serie)
    y, m = map(int, giorni[0][:7].split("-"))
    if giorni[0][8:] > f"{GIORNO:02d}":       # il primo mese è incompleto: parti dal successivo
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    out, primo = [], f"{y:04d}-{m:02d}"
    while True:
        i = bisect.bisect_left(giorni, f"{y:04d}-{m:02d}-{GIORNO:02d}")
        if i >= len(giorni) or giorni[i][:7] != f"{y:04d}-{m:02d}":
            break
        out.append(round(serie[giorni[i]], 4))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return primo, out


def variazione(serie, giorni_fa):
    giorni = sorted(serie)
    ultimo = giorni[-1]
    data = (datetime.fromisoformat(ultimo) - timedelta(days=giorni_fa)).strftime("%Y-%m-%d")
    i = bisect.bisect_right(giorni, data) - 1
    if i < 0 or (datetime.fromisoformat(ultimo) - datetime.fromisoformat(giorni[0])).days < giorni_fa - 5:
        return None
    return round((serie[ultimo] / serie[giorni[i]] - 1) * 100, 2)


lista = json.loads((QUI / "etf_lista.json").read_text())
risultato = []
for e in lista:
    scelto = None
    for sim in e["yahoo"]:
        valuta, serie = yahoo(sim)
        print(f"{e['id']:6s} {sim:10s} {valuta} {len(serie)} giorni", (min(serie), max(serie)) if serie else "")
        if valuta == "EUR" and len(serie) > 250 and max(serie) >= (datetime.now(timezone.utc) - timedelta(days=10)).strftime("%Y-%m-%d"):
            scelto = (sim, serie)
            break
    if not scelto:
        print(f"  SALTATO {e['id']}: nessun prezzo in euro aggiornato")
        continue
    sim, serie = scelto
    tolti = pulisci(serie)
    if tolti:
        print(f"  tolti {tolti} prezzi anomali")
    dal, m = mensili(serie)
    ultimo = max(serie)
    risultato.append({**{k: e[k] for k in ("id", "cat", "nome", "isin", "ticker", "tassa")}, "fonte": sim,
                      "dal": dal, "m": m, "ultimo": round(serie[ultimo], 4), "data": ultimo,
                      "v1m": variazione(serie, 30), "v1a": variazione(serie, 365), "v5a": variazione(serie, 5 * 365)})

(QUI / "prezzi.json").write_text(json.dumps({
    "aggiornato": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    "giorno_acquisto": GIORNO,
    "etf": risultato,
}, ensure_ascii=False, separators=(",", ":")))
print(f"salvati {len(risultato)} ETF su {len(lista)}")
