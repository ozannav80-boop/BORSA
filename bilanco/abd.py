"""ABD şirketleri: Yahoo'nun yıllık ve çeyreklik tabloları, tablo.py ile aynı biçimde. ABD şirketi yalnız ABD şirketleriyle kıyaslanır.

python -m bilanco.abd   büyük ABD şirketlerinin ölçülerini yeniler (olcum/sonuclar/temel_evren_abd.json)
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from functools import lru_cache

import numpy as np

from bilanco import evren, olcu
from bilanco.tablo import BANKA, SANAYI, SIGORTA

DOSYA = evren.SONUC / "temel_evren_abd.json"
AKIS = dict(satis=("Total Revenue", "Operating Revenue"), brut=("Gross Profit",), fvok=("Operating Income", "EBIT"), net=("Net Income Common Stockholders", "Net Income"), amortisman=("Reconciled Depreciation", "Depreciation And Amortization"), arge=("Research And Development",),
            faiz=("Interest Expense",), vergi_oncesi=("Pretax Income",), net_faiz=("Net Interest Income",), isletme_nakit=("Operating Cash Flow",), capex=("Capital Expenditure",), temettu=("Cash Dividends Paid", "Common Stock Dividend Paid"), sermaye_artirim=("Net Common Stock Issuance",))
STOK = dict(donen=("Current Assets",), nakit=("Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents"), alacak=("Receivables", "Accounts Receivable"), stok=("Inventory",), maddi=("Net PPE",), aktif=("Total Assets",), kisa_yuk=("Current Liabilities",),
            fb_kisa=("Current Debt And Capital Lease Obligation", "Current Debt"), fb_uzun=("Long Term Debt And Capital Lease Obligation", "Long Term Debt"), ozkaynak=("Common Stock Equity", "Stockholders Equity"), oz_toplam=("Total Equity Gross Minority Interest",),
            sermaye=("Ordinary Shares Number", "Share Issued"), azinlik=("Minority Interest",))


def _al(tb, sut, adlar) -> float | None:
    for a in adlar:
        if tb is not None and a in tb.index:
            v = tb.at[a, sut]
            if v is not None and np.isfinite(float(v)):
                return float(v)
    return None


def _duzelt(z: dict, tur: str) -> dict:
    z = {k: v for k, v in z.items() if v is not None}
    if "faiz" in z:
        z["fin_gider"] = -abs(z.pop("faiz"))
    if tur == BANKA and "satis" in z:
        z["faaliyet_gelir"] = z["satis"]
    return z


def _tamamla(v: list, gun, toplam: float | None) -> list:
    """Yahoo'nun çeyrek listesinde bazen en yeni çeyrek eksik gelir (26.12.2026: NVDA Ekim 2026). Son 12 ayın toplamı varsa eksik çeyrek, toplamdan önceki üç çeyrek çıkarılarak bulunur."""
    if gun is None or toplam is None or len(v) < 3 or not 80 <= (gun - v[-1][0]).days <= 100 or (v[-1][0] - v[-3][0]).days > 200:
        return v
    return [*v, (gun, toplam - sum(x for _, x in v[-3:]))]


def cek(sembol: str) -> dict | None:
    """tablo.cek ile aynı biçim: para USD, dönem anahtarı mali yıl (yıl, 12); 'son12' son dört çeyrek, 'guncel' son çeyrek bilançosu, 'cb' çeyreklik yıllık büyüme."""
    import yfinance as yf
    t = yf.Ticker(sembol)
    i = t.info or {}
    kol = i.get("industry") or ""
    tur = BANKA if kol.startswith("Bank") else SIGORTA if kol.startswith("Insurance") and "Broker" not in kol else SANAYI
    donem: dict = {}
    for tb, es in ((t.income_stmt, AKIS), (t.cashflow, AKIS), (t.balance_sheet, STOK)):
        for s in (tb.columns if tb is not None else []):
            d = donem.setdefault((s.year, 12), {})
            for k, a in es.items():
                if k not in d and (v := _al(tb, s, a)) is not None:
                    d[k] = v
    donem = {d: _duzelt(z, tur) for d, z in sorted(donem.items()) if z.get("aktif") and z.get("net") is not None}
    if not donem:
        return None
    s12, cb = {}, {}
    for tb, yt in ((t.quarterly_income_stmt, t.ttm_income_stmt), (t.quarterly_cashflow, t.ttm_cashflow)):
        if tb is None or not len(tb.columns):
            continue
        q, yg = sorted(tb.columns), max(yt.columns) if yt is not None and len(yt.columns) else None
        for k, a in AKIS.items():
            v = _tamamla([(s, x) for s in q if (x := _al(tb, s, a)) is not None], yg, None if yg is None else _al(yt, yg, a))
            if yg is not None and (x := _al(yt, yg, a)) is not None and (not v or yg >= v[-1][0]):
                s12.setdefault(k, x)
            elif len(v) >= 4 and (v[-1][0] - v[-4][0]).days <= 290:
                s12.setdefault(k, sum(x for _, x in v[-4:]))
            e = next((x for s, x in v if v and 350 <= (v[-1][0] - s).days <= 380), None)
            if e and e > 0:
                cb.setdefault(k, v[-1][1] / e - 1)
    fv, am, fa = s12.get("fvok"), s12.get("amortisman"), i.get("ebitda")
    if None not in (fv, am, fa) and fv > 0 and fa >= fv and fv + am > 1.5 * fa:
        s12["amortisman"] = fa - fv                                               # Netflix: satın aldığı içeriğin itfası amortisman değil, asıl giderdir; eklenirse FAVÖK iki katına çıkar (33,5 yerine 16,0 milyar)
    qb = t.quarterly_balance_sheet
    gun = {k: v for k, a in STOK.items() if qb is not None and len(qb.columns) and (v := _al(qb, max(qb.columns), a)) is not None}
    son = max(donem)
    yeni = date.fromtimestamp(i["mostRecentQuarter"]) if i.get("mostRecentQuarter") else None
    eski = min(max(b.columns).date() for b in (t.quarterly_income_stmt, qb) if b is not None and len(b.columns)) if gun else None
    return dict(kod=sembol, geride=str(eski) if yeni and eski and (yeni - eski).days > 45 else None, tur=tur, son=son, donem=donem, son12=_duzelt(s12, tur), guncel=gun, cb=cb, ceyrek=str(max(qb.columns).date()) if gun else None, yil_sonu=str(max(t.income_stmt.columns).date()), cekim=str(date.today()), para=i.get("financialCurrency") or "USD", fiyat_para=i.get("currency") or "USD",
                kaynak="Yahoo Finance", endeksli=False, ad=i.get("longName") or sembol, kol=evren.SEKTOR_TR.get(i.get("sector"), i.get("sector")), sektor=i.get("sector"), piyasa=i.get("marketCap"), fiyat=i.get("currentPrice"), temettu_verimi=(i.get("dividendYield") or 0) / 100)


def kayit(t: dict) -> dict:
    o = olcu.hesapla(t)
    o["azinlik"] = t["guncel"].get("azinlik")
    uy = t["para"] == t["fiyat_para"]                                              # tablosu başka parada olan (TSM) şirketin çarpanı hesaplanmaz
    return evren._sade({**{k: v for k, v in o.items() if v is not None}, "ad": t["ad"], "sektor": t["sektor"], "kol": t["kol"], "piyasa": t["piyasa"] if uy else None, "fiyat": t["fiyat"]})


def tazele(isci: int = 3) -> int:
    from kurum.temel_veri import ABD
    eski = oku()["sirket"]

    def bir(s):
        for k in range(2):
            try:
                t = cek(s)
                return s, kayit(t) if t else None
            except Exception as h:
                print(s, type(h).__name__, flush=True)
                time.sleep(3)
        return s, None
    with ThreadPoolExecutor(isci) as p:
        d = {s: o or eski.get(s) for s, o in p.map(bir, ABD)}
    d = {s: o for s, o in d.items() if o}
    if len(d) < 50:
        print("ABD listesi eksik geldi, eskisi duruyor", len(d))
        return 0
    DOSYA.write_text(json.dumps(dict(cekim=str(date.today()), kaynak="Yahoo Finance", sirket=d), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("yazıldı", len(d))
    return len(d)


def oku() -> dict:
    return _oku(evren.surum(DOSYA))


@lru_cache(maxsize=1)
def _oku(s: int) -> dict:
    if not s:
        return dict(cekim=None, sirket={})
    d = json.loads(DOSYA.read_text(encoding="utf-8"))
    for o in d["sirket"].values():
        o["donem"] = tuple(o["donem"])
        for k in ("net_yillar", "roe_yillar", "brut_marj_yillar", "fvok_marj_yillar", "serbest_yillar"):
            if o.get(k):
                o[k] = {int(y): v for y, v in o[k].items()}
    return d


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    t0 = time.time()
    tazele()
    print(f"{time.time() - t0:.0f} sn")
