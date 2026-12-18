"""Il mio PAC, sotto controllo - aggiorna i dati della pagina (gira su GitHub Actions).

Cosa fa:
1. scarica i prezzi giornalieri in euro dei 5 ETF del piano (Yahoo Finance);
2. ripercorre il PAC mese per mese: ogni mese, nel giorno di acquisto, divide il versamento
   come suggerito (più soldi a chi è sotto il suo peso obiettivo, senza mai vendere);
3. calcola valore, pesi attuali, scostamenti e come dividere il prossimo versamento;
4. fa la stessa cosa come simulazione dal 2021, per confronto con una divisione fissa;
5. scrive dati.json, che la pagina index.html legge.

Gli importi sono in "quote di versamento" (1 = un versamento mensile): nessun euro nel file pubblico.
"""
import json, pathlib, sys, time, urllib.request
from datetime import date, datetime, timedelta, timezone

QUI = pathlib.Path(__file__).parent
UA = {"User-Agent": "Mozilla/5.0"}


# ---------- dati ----------
def get(url):
    for t in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read().decode()
        except Exception as e:
            print("riprovo", url, e)
            time.sleep(5 * (t + 1))
    return None


def prezzi_yahoo(sim, dal="2019-01-01"):
    p1 = int(datetime.fromisoformat(dal).replace(tzinfo=timezone.utc).timestamp())
    testo = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sim}?period1={p1}&period2=9999999999&interval=1d")
    if not testo:
        return None, None
    try:
        r = json.loads(testo)["chart"]["result"][0]
    except Exception:
        return None, None
    valuta = r["meta"].get("currency")
    out = {}
    for ts, v in zip(r.get("timestamp", []), r["indicators"]["quote"][0]["close"]):
        if v:
            out[datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d")] = round(v, 4)
    return valuta, out


def scarica(cfg):
    prezzi, fonti = {}, {}
    for e in cfg["etf"]:
        for sim in e["yahoo"]:
            valuta, serie = prezzi_yahoo(sim)
            n = len(serie or {})
            print(f"{e['id']:9s} {sim:10s} valuta={valuta} giorni={n}", (min(serie), max(serie)) if n else "")
            if valuta == "EUR" and n > 250:
                prezzi[e["id"]], fonti[e["id"]] = serie, sim
                break
        if e["id"] not in prezzi:
            sys.exit(f"nessun prezzo in euro per {e['ticker']}")
    return prezzi, fonti


# ---------- calcoli ----------
class Prezzi:
    """Prezzo di ogni ETF in una data: l'ultimo disponibile fino a quel giorno."""
    def __init__(self, prezzi, calendario_da):
        self.p = prezzi
        self.cal = sorted(prezzi[calendario_da])          # giorni di Borsa
        self.ord = {k: sorted(v) for k, v in prezzi.items()}

    def al(self, k, giorno):
        import bisect
        d = self.ord[k]
        i = bisect.bisect_right(d, giorno) - 1
        return self.p[k][d[i]] if i >= 0 else None

    def primo_giorno_da(self, giorno):
        import bisect
        i = bisect.bisect_left(self.cal, giorno)
        return self.cal[i] if i < len(self.cal) else None

    @property
    def ultimo(self):
        return self.cal[-1]


def mesi(da, fino):
    y, m = map(int, da.split("-"))
    while f"{y:04d}-{m:02d}" <= fino:
        yield f"{y:04d}-{m:02d}"
        m += 1
        if m == 13:
            y, m = y + 1, 1


def dividi(versamento, valori, pesi, modo):
    """Come dividere un versamento. 'suggerito': colma prima chi è sotto peso, senza vendere."""
    if modo == "fisso":
        return {k: versamento * pesi[k] for k in pesi}
    totale = sum(valori.values()) + versamento
    manca = {k: max(0.0, totale * pesi[k] - valori[k]) for k in pesi}
    s = sum(manca.values())
    return {k: versamento * manca[k] / s for k in pesi}


def xirr(flussi):
    """Rendimento annuo del denaro investito (flussi: lista di (data, importo), versamenti negativi)."""
    d0 = datetime.fromisoformat(flussi[0][0])
    def vnp(r):
        return sum(v / (1 + r) ** ((datetime.fromisoformat(d) - d0).days / 365.25) for d, v in flussi)
    lo, hi = -0.99, 5.0
    if vnp(lo) * vnp(hi) > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        if vnp(lo) * vnp(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def ripercorri(P, cfg, inizio, modo):
    ids = [e["id"] for e in cfg["etf"]]
    pesi = {e["id"]: e["peso"] / 100 for e in cfg["etf"]}
    quote = {k: 0.0 for k in ids}
    versato, flussi, storia = 0.0, [], []
    oggi_mese = P.ultimo[:7]
    for i, mese in enumerate(mesi(inizio, oggi_mese)):
        giorno = P.primo_giorno_da(f"{mese}-{cfg['giorno_acquisto']:02d}")
        if giorno is None:
            break
        prezzi = {k: P.al(k, giorno) for k in ids}
        valori = {k: quote[k] * prezzi[k] for k in ids}
        v = cfg["versamento_iniziale"] if i == 0 else 1.0
        tot_prima = sum(valori.values())
        pesi_prima = {k: (valori[k] / tot_prima if tot_prima else 0) for k in ids}
        acquisti = dividi(v, valori, pesi, modo)
        for k in ids:
            quote[k] += acquisti[k] / prezzi[k]
        versato += v
        flussi.append((giorno, -v))
        valori = {k: quote[k] * prezzi[k] for k in ids}
        tot = sum(valori.values())
        storia.append({
            "mese": mese, "giorno": giorno, "versamento": v, "versato": round(versato, 4),
            "valore": round(tot, 4),
            "pesi_prima": {k: round(pesi_prima[k] * 100, 2) for k in ids},
            "pesi": {k: round(valori[k] / tot * 100, 2) for k in ids},
            "acquisti_pct": {k: round(acquisti[k] / v * 100, 1) for k in ids},
        })
    if not storia:
        return None
    L = P.ultimo
    prezzi = {k: P.al(k, L) for k in ids}
    valori = {k: quote[k] * prezzi[k] for k in ids}
    tot = sum(valori.values())
    pesi_ora = {k: valori[k] / tot * 100 for k in ids}
    r = xirr(flussi + [(L, tot)])
    max_scost = max(abs(h["pesi_prima"][k] - pesi[k] * 100) for h in storia[1:] for k in ids) if len(storia) > 1 else 0
    return {
        "storia": storia,
        "oggi": {
            "giorno": L, "versato": round(versato, 4), "valore": round(tot, 4),
            "guadagno_pct": round((tot / versato - 1) * 100, 2),
            "rendimento_annuo_pct": round(r * 100, 2) if r is not None and (datetime.fromisoformat(L) - datetime.fromisoformat(flussi[0][0])).days > 180 else None,
            "pesi": {k: round(pesi_ora[k], 2) for k in ids},
            "scostamenti": {k: round(pesi_ora[k] - pesi[k] * 100, 2) for k in ids},
        },
        "max_scostamento_prima_acquisto": round(max_scost, 2),
        "_quote": quote,
    }


def prossimo(P, cfg, stato):
    ids = [e["id"] for e in cfg["etf"]]
    pesi = {e["id"]: e["peso"] / 100 for e in cfg["etf"]}
    L = P.ultimo
    if stato is None:   # il piano non è ancora partito: primo versamento, diviso come i pesi obiettivo
        mese, v, valori = cfg["inizio"], cfg["versamento_iniziale"], {k: 0.0 for k in ids}
    else:
        ultimo = stato["storia"][-1]["mese"]
        y, m = map(int, ultimo.split("-"))
        mese = f"{y + (m == 12):04d}-{m % 12 + 1:02d}"
        v = 1.0
        valori = {k: stato["_quote"][k] * P.al(k, L) for k in ids}
    acquisti = dividi(v, valori, pesi, "suggerito")
    return {
        "mese": mese, "giorno_indicativo": f"{mese}-{cfg['giorno_acquisto']:02d}", "versamento": v,
        "calcolato_con_prezzi_del": L,
        "divisione_pct": {k: round(acquisti[k] / v * 100, 2) for k in ids},
    }


def movimenti(P, cfg):
    out = {}
    L = P.ultimo
    d = datetime.fromisoformat(L)
    for e in cfg["etf"]:
        k = e["id"]
        ora = P.al(k, L)
        def var(giorni):
            prima = P.al(k, (d - timedelta(days=giorni)).strftime("%Y-%m-%d"))
            return round((ora / prima - 1) * 100, 2) if prima else None
        out[k] = {"prezzo": ora, "1m": var(30), "1a": var(365), "5a": var(5 * 365)}
    return out


def calcola(prezzi, fonti, cfg):
    P = Prezzi(prezzi, "nasdaq")
    reale = ripercorri(P, cfg, cfg["inizio"], "suggerito") if cfg["inizio"] <= P.ultimo[:7] else None
    if reale and P.primo_giorno_da(f"{cfg['inizio']}-{cfg['giorno_acquisto']:02d}") is None:
        reale = None
    sim = {m: ripercorri(P, cfg, cfg["inizio_simulazione"], m) for m in ("suggerito", "fisso")}
    dati = {
        "aggiornato": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "prezzi_al": P.ultimo,
        "piano": {k: cfg[k] for k in ("inizio", "versamento_iniziale", "giorno_acquisto", "soglia_scostamento", "inizio_simulazione")},
        "etf": [{**{k: e[k] for k in ("id", "nome", "esteso", "isin", "ticker", "peso", "ruolo")}, "fonte": fonti[e["id"]]} for e in cfg["etf"]],
        "stato": "attivo" if reale else "in_attesa",
        "reale": {k: v for k, v in reale.items() if k != "_quote"} if reale else None,
        "prossimo": prossimo(P, cfg, reale),
        "mercati": movimenti(P, cfg),
        "simulazione": {m: {k: v for k, v in s.items() if k != "_quote"} for m, s in sim.items()},
    }
    return dati


if __name__ == "__main__":
    cfg = json.loads((QUI / "config.json").read_text())
    prezzi, fonti = scarica(cfg)
    dati = calcola(prezzi, fonti, cfg)
    (QUI / "dati.json").write_text(json.dumps(dati, ensure_ascii=False, separators=(",", ":")))
    print("stato:", dati["stato"], "| prezzi al", dati["prezzi_al"])
    print("prossimo:", dati["prossimo"])
    for m, s in dati["simulazione"].items():
        print(m, s["oggi"], "max scostamento", s["max_scostamento_prima_acquisto"])
