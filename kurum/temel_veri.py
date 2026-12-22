"""Temel veri toplayıcı: Yahoo'dan şirket özeti, yıllık tablolar ve bilanço takvimi. Hesap yapmaz, yalnız ham değerleri düzenler.

python -m kurum.temel_veri   BIST 50 için olcum/sonuclar/kurum_temel.json dosyasını yeniler.
Veri olmayan alan None kalır; doldurulmaz. Kaynak sınırlıdır: şirketin KAP bildirimi her zaman üstündür.
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import numpy as np

KOK = Path(__file__).resolve().parent.parent
DOSYA = KOK / "olcum" / "sonuclar" / "kurum_temel.json"
DOSYA_ABD = DOSYA.with_name("kurum_temel_abd.json")
# Büyük ABD şirketleri: yalnız emsal kıyası için elle seçildi, öneri listesi değildir
ABD = ("AAPL MSFT NVDA GOOGL AMZN META AVGO TSLA ORCL CRM ADBE AMD INTC CSCO QCOM TXN IBM NFLX DIS CMCSA T VZ TMUS JPM BAC WFC C GS MS BLK SCHW AXP V MA UNH JNJ LLY MRK PFE ABBV "
       "ABT TMO DHR BMY AMGN GILD CVS PG KO PEP COST WMT PM MO CL MCD NKE SBUX HD LOW TGT XOM CVX COP CAT DE HON GE BA LMT RTX UPS UNP MMM NEE DUK SO LIN F GM").split()
ALAN = dict(ad="longName", sektor_y="sector", endustri="industry", fiyat="currentPrice", piyasa_degeri="marketCap", fk="trailingPE", ileri_fk="forwardPE", pddd="priceToBook",
            fd_favok="enterpriseToEbitda", fd="enterpriseValue", roe="returnOnEquity", roa="returnOnAssets", net_marj="profitMargins", favok_marj="ebitdaMargins", brut_marj="grossMargins",
            borc_oz="debtToEquity", cari="currentRatio", nakit="totalCash", borc="totalDebt", favok="ebitda", gelir="totalRevenue", gelir_buyume="revenueGrowth", kar_buyume="earningsGrowth",
            nakit_akisi="freeCashflow", eps="trailingEps", ileri_eps="forwardEps", defter="bookValue", adet="sharesOutstanding", temettu="dividendYield", hedef="targetMeanPrice",
            hedef_alt="targetLowPrice", hedef_ust="targetHighPrice", hedef_medyan="targetMedianPrice", analist="numberOfAnalystOpinions", tavsiye="recommendationMean", para="currency", tablo_para="financialCurrency", son_ceyrek="mostRecentQuarter")
SATIR = dict(kar=("Net Income",), aktif=("Total Assets",), isletme_nakit=("Operating Cash Flow", "Cash Flow From Continuing Operating Activities"), uzun_borc=("Long Term Debt",),
             donen=("Current Assets",), kisa_borc=("Current Liabilities",), pay=("Ordinary Shares Number", "Share Issued"), brut=("Gross Profit",), gelir=("Total Revenue", "Operating Revenue"),
             faaliyet=("EBIT", "Operating Income"), faiz=("Interest Expense",), serbest=("Free Cash Flow",), ozkaynak=("Stockholders Equity", "Common Stock Equity"))


def _f(v):
    try:
        v = float(v)
        return v if np.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def ceyrek_kar(t) -> list | None:
    """Son çeyreğin ve geçen yılın aynı çeyreğinin net kârı: Yahoo'nun hazır büyüme rakamını denetlemek için."""
    q = t.quarterly_income_stmt
    for ad in ("Net Income Common Stockholders", "Net Income"):
        if q is not None and ad in q.index:
            z = q.loc[ad].dropna().sort_index()
            e = [float(v) for d, v in z.items() if 350 <= (z.index[-1] - d).days <= 380] if len(z) else []
            if e:
                return [float(z.iloc[-1]), e[0]]
    return None


def topla(sembol: str) -> dict:
    """Tek hisse. Her parça ayrı denenir; biri gelmezse öbürü yine yazılır."""
    import yfinance as yf
    t = yf.Ticker(sembol)
    out: dict = dict(sembol=sembol, cekim=str(date.today()), yillik={}, bilanco=[], sonraki=None)
    i = t.info or {}
    for k, y in ALAN.items():
        v = i.get(y)
        out[k] = v if isinstance(v, str) else _f(v)
    try:
        for tb in (t.income_stmt, t.balance_sheet, t.cashflow):
            for sut in (tb.columns if tb is not None else []):
                g = out["yillik"].setdefault(str(sut.date()), {})
                for ad, adaylar in SATIR.items():
                    for a in adaylar:
                        if a in tb.index and _f(tb.at[a, sut]) is not None and ad not in g:
                            g[ad] = _f(tb.at[a, sut])
    except Exception as h:
        out["hata_tablo"] = type(h).__name__
    out["yillik"] = {k: v for k, v in sorted(out["yillik"].items()) if v.get("aktif") and v.get("kar") is not None}
    try:
        out["ceyrek_kar"] = ceyrek_kar(t)
    except Exception as h:
        out["hata_ceyrek"] = type(h).__name__
    try:
        e = t.get_earnings_dates(limit=16)
        if e is not None and len(e):
            e = e.sort_index()
            for z, r in e.iterrows():
                b, g, s = (_f(r.get(k)) for k in ("EPS Estimate", "Reported EPS", "Surprise(%)"))
                if g is not None:
                    out["bilanco"].append(dict(tarih=str(z.tz_convert("Europe/Istanbul"))[:16], beklenen=b, gerceklesen=g, surpriz=s))
                elif z.tz_convert("Europe/Istanbul").date() >= date.today() and out["sonraki"] is None:
                    out["sonraki"] = str(z.tz_convert("Europe/Istanbul").date())
    except Exception as h:
        out["hata_bilanco"] = type(h).__name__
    return out


def tazele(semboller: list[str], dosya: Path, isci: int = 1) -> int:
    """Verilen listeyi toplayıp dosyaya yazar; gelmeyen hissenin eski kaydı korunur."""
    eski = json.loads(dosya.read_text(encoding="utf-8"))["hisseler"] if dosya.exists() else {}

    def al(s):
        for _ in range(3):
            try:
                r = topla(s)
                time.sleep(0.5)
                return s, r
            except Exception as h:
                print(s, type(h).__name__, flush=True)
                time.sleep(4)
        return s, None
    with ThreadPoolExecutor(isci) as p:
        for s, r in p.map(al, semboller):
            if r and (r.get("piyasa_degeri") or s not in eski):
                eski[s] = r
    dosya.write_text(json.dumps(dict(tarih=str(date.today()), kaynak="Yahoo Finance", hisseler=eski), ensure_ascii=False, indent=0), encoding="utf-8")
    print("yazıldı", dosya.name, len(eski))
    return len(eski)


def main(abd: bool = False):
    if abd or "--abd" in sys.argv:
        tazele(ABD, DOSYA_ABD, 4)
        return
    semb = json.loads((KOK / "bist50.json").read_text(encoding="utf-8"))["semboller"]
    tazele([s if s.endswith(".IS") else s + ".IS" for s in semb], DOSYA)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
