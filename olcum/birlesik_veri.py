"""PLAN.md 60 için ABD'nin geçmiş verisi: evren, SEC bildirimleri (veriliş günleriyle) ve günlük fiyatlar. Önbellek depoya girmez.

python -m olcum.birlesik_veri evren | sec | fiyat     (sırayla; yarım kalırsa kaldığı yerden sürer)
"""
from __future__ import annotations

import json
import pickle
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from bilanco import sec

KLASOR = Path(__file__).resolve().parent / "onbellek_temel" / "abd_gecmis"
EN_AZ_PIYASA, BORSA = 3e9, ["NMS", "NYQ", "NGM", "NCM"]
BAS = "2009-06-01"


def etiketler() -> set[str]:
    e: set = set()
    for d in (sec.AKIS, sec.AKIS_BANKA, sec.STOK, sec.STOK_BANKA):
        for a in d.values():
            for q in a:
                e |= set(q) if isinstance(q, tuple) else {q}
    return e


def evren() -> None:
    import yfinance as yf
    from yfinance import EquityQuery as Q
    from yfinance.const import EQUITY_SCREENER_EQ_MAP as M

    def hepsi(*ek):
        out, o = [], 0
        while True:
            r = yf.screen(Q("and", [Q("eq", ["region", "us"]), Q("is-in", ["exchange", *BORSA]), Q("gte", ["intradaymarketcap", EN_AZ_PIYASA]), *ek]), size=250, offset=o)
            out += r["quotes"]
            o += 250
            if o >= r["total"] or not r["quotes"]:
                return out
    from bilanco.evren import SEKTOR_TR
    d = {}
    for s in SEKTOR_TR:
        for q in hepsi(Q("eq", ["sector", s])):
            d[q["symbol"]] = dict(ad=q.get("longName") or q.get("shortName"), sektor=s, piyasa=q.get("marketCap"), fiyat=q.get("regularMarketPrice"), hacim=q.get("averageDailyVolume3Month"), tur="sanayi")
    for i in [i for l in M["industry"].values() for i in l if i.startswith(("Bank", "Insurance")) and "Broker" not in i]:
        for q in hepsi(Q("eq", ["industry", i])):
            if q["symbol"] in d:
                d[q["symbol"]]["tur"] = "banka" if i.startswith("Bank") else "sigorta"
    KLASOR.mkdir(parents=True, exist_ok=True)
    (KLASOR / "evren.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    print(len(d), pd.Series([v["tur"] for v in d.values()]).value_counts().to_dict(), pd.Series([v["sektor"] for v in d.values()]).value_counts().to_dict())


def _numara(s: str) -> tuple[int, ...]:
    if s in sec.CIK:
        return sec.CIK[s]
    import yfinance as yf
    f = yf.Ticker(s).sec_filings or []
    m = next((m for q in f[:5] if (m := re.search(r"_(\d+)$", str(q.get("edgarUrl") or "")))), None)
    if not m:
        return ()
    j = sec._json(f"submissions/CIK{int(m[1]):010d}.json")
    return (int(m[1]),) if s.upper() in [str(z).upper() for z in j.get("tickers") or []] else ()


def bildirim(sure: float = 540) -> None:
    ev, yol, z0 = json.loads((KLASOR / "evren.json").read_text(encoding="utf-8")), KLASOR / "sec", time.time()
    yol.mkdir(exist_ok=True)
    et = etiketler()

    def bir(s):
        p = yol / f"{s}.pkl"
        if p.exists() or time.time() - z0 > sure:
            return None
        for k in range(2):
            try:
                n = _numara(s)
                ham = {}
                pay: list = []
                for c in n:
                    g = sec._json(f"api/xbrl/companyfacts/CIK{c:010d}.json").get("facts") or {}
                    u = g.get("us-gaap") or {}
                    for e in et & set(u):
                        ham.setdefault(e, {"units": {"USD": []}})["units"]["USD"].extend({a: f[a] for a in ("start", "end", "val", "filed", "form") if a in f} for f in u[e].get("units", {}).get("USD", []))
                    for e in ("WeightedAverageNumberOfDilutedSharesOutstanding", "WeightedAverageNumberOfSharesOutstandingBasic"):
                        if u.get(e):
                            pay += [(e, f["end"], f["filed"], f["val"], f.get("start")) for f in u[e].get("units", {}).get("shares", [])]
                    pay += [("dei", f["end"], f["filed"], f["val"], None) for f in ((g.get("dei") or {}).get("EntityCommonStockSharesOutstanding") or {}).get("units", {}).get("shares", [])]
                p.write_bytes(pickle.dumps(dict(cik=n, ham=ham, pay=pay)))
                return s
            except sec.urllib.error.HTTPError as h:
                if h.code == 404:
                    p.write_bytes(pickle.dumps(dict(cik=(), ham={}, pay=[])))
                    return s
                time.sleep(3)
            except Exception:
                time.sleep(2)
        return None
    with ThreadPoolExecutor(5) as ex:
        list(ex.map(bir, sorted(ev, key=lambda s: -(ev[s]["piyasa"] or 0))))
    v = [pickle.loads(q.read_bytes()) for q in yol.glob("*.pkl")]
    print("kalan", len(ev) - len(v), "tablolu", sum(bool(q["ham"].get("Assets")) for q in v), f"{time.time() - z0:.0f} sn")


def fiyat(sure: float = 540) -> None:
    import yfinance as yf
    ev, yol, z0 = json.loads((KLASOR / "evren.json").read_text(encoding="utf-8")), KLASOR / "fiyat", time.time()
    yol.mkdir(exist_ok=True)
    L = ["SPY"] + [s for s in ev if (KLASOR / "sec" / f"{s}.pkl").exists() and pickle.loads((KLASOR / "sec" / f"{s}.pkl").read_bytes())["ham"].get("Assets")]
    kalan = [s for s in L if not (yol / f"{s}.parquet").exists()]
    for i in range(0, len(kalan), 40):
        if time.time() - z0 > sure:
            break
        g = yf.download(kalan[i:i + 40], start=BAS, auto_adjust=False, actions=True, group_by="ticker", threads=8, progress=False)
        for s in kalan[i:i + 40]:
            try:
                x = g[s].dropna(subset=["Close"])
            except KeyError:
                continue
            if len(x) > 60:
                x.index = pd.DatetimeIndex(x.index).tz_localize(None).normalize()
                x[["Open", "High", "Low", "Close", "Adj Close", "Volume", "Stock Splits"]].astype(float).to_parquet(yol / f"{s}.parquet")
    print("istenen", len(L), "var", len(list(yol.glob("*.parquet"))), f"{time.time() - z0:.0f} sn")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    dict(evren=evren, sec=bildirim, fiyat=fiyat)[sys.argv[1]]()
