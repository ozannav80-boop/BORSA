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


def ceyrek_gelir(t) -> float | None:
    """Son dört çeyreğin satış toplamı: özet satış rakamını denetlemek için."""
    q = t.quarterly_income_stmt
    for ad in ("Total Revenue", "Operating Revenue"):
        if q is not None and ad in q.index:
            z = q.loc[ad].dropna().sort_index()[-4:]
            if len(z) == 4 and (z.index[-1] - z.index[0]).days <= 290:
                return float(z.sum())
    return None


def serbest_nakit(ceyrekler: list[tuple], yillik: dict) -> tuple[float | None, str | None]:
    """Serbest nakit akışı: art arda son dört çeyreğin toplamı; olmazsa son yıllık tablo. ceyrekler: [(tarih, tutar)] eskiden yeniye.
    Yahoo'nun özet alanı (freeCashflow) kullanılmaz: 22.12.2026'da 41 BIST şirketinin 17'sinde yıllık tabloyla ters işaretliydi (FROTO: özet −36, dört çeyrek +43 milyar)."""
    y = sorted(yillik)
    yil = yillik[y[-1]].get("serbest") if y else None
    hep = [(d, float(v)) for d, v in ceyrekler if v is not None and np.isfinite(v)]
    q = hep[-4:]
    birikimli = any(str(d)[:10] in yillik and yillik[str(d)[:10]].get("serbest") and abs(v / yillik[str(d)[:10]]["serbest"] - 1) < .01 for d, v in q)      # yıl sonu çeyreği yılın tamamına eşitse tablo birikimlidir
    if len(q) == 4 and (q[-1][0] - q[0][0]).days <= 290 and not birikimli:
        return sum(v for _, v in q), "son dört çeyrek"
    if birikimli and yil is not None and str(q[-1][0])[:10] > y[-1]:            # yıl başından birikimli tablo: bu yıl + geçen yıl − geçen yılın aynı dönemi
        es = next((v for d, v in hep if 350 <= (q[-1][0] - d).days <= 380), None)
        if es is not None:
            return q[-1][1] + yil - es, "son 12 ay"
    return (yil, f"{y[-1][:4]} yılı") if yil is not None else (None, None)


def _ceyrek_serbest(t) -> list[tuple]:
    q = t.quarterly_cashflow
    return [(d, _f(q.at["Free Cash Flow", d])) for d in sorted(q.columns)] if q is not None and "Free Cash Flow" in q.index else []


def _satir(d, adlar: tuple) -> list[tuple]:
    """Tablodan ilk dolu satır: [(tarih, tutar)], eskiden yeniye."""
    for a in adlar:
        if d is not None and a in d.index:
            z = [(k, _f(v)) for k, v in d.loc[a].sort_index().items() if _f(v) is not None]
            if z:
                return z
    return []


def favok_hesapla(gelir_tablosu, yillik_tablo, son12_gelir: float | None = None) -> dict | None:
    """FAVÖK = faaliyet kârı + amortisman, tablolardan: art arda son dört çeyrek; aradan çeyrek eksikse eldeki en az üç çeyreğin marjı × son 12 ay satışı; o da yoksa son yıl.
    Enflasyonda iki yıl önceki tutar bugünün borcuyla kıyaslanmaz (TCELL 24.12.2026: kaynakta bir çeyrek eksikti). Dönüş: {favok, gelir, kaynak}
    Yahoo'nun özet alanı (ebitda) kullanılmaz: 24.12.2026'da TCELL marjını %17 gösteriyordu, şirketin açıkladığı %41,9. Bu hesap TCELL, BIMAS ve PGSUS'ta şirketin kendi rakamına
    yarım puan yakın çıktı. Tablodaki hazır 'EBITDA' satırı da kullanılmaz: enflasyon düzeltmesi kazancını (TMS 29) içerir."""
    gun, amo = ("Total Revenue", "Operating Revenue"), ("Reconciled Depreciation",)
    q = [dict(_satir(gelir_tablosu, s)) for s in (("Operating Income",), amo, gun)]
    y = [dict(_satir(yillik_tablo, s)) for s in (("Operating Income",), amo, gun)]
    hep = sorted(set(q[0]) & set(q[1]) & set(q[2]))
    g = hep[-4:]
    birikimli = any(d in y[2] and y[2][d] and abs(q[2][d] / y[2][d] - 1) < .01 for d in g)      # yıl sonu çeyreği yılın tamamına eşitse tablo birikimlidir, toplanmaz
    if len(g) == 4 and (g[-1] - g[0]).days <= 290 and not birikimli:
        return dict(favok=sum(q[0][d] + q[1][d] for d in g), gelir=sum(q[2][d] for d in g), kaynak="son dört çeyrek")
    e = [d for d in hep if (hep[-1] - d).days <= 460]
    if len(e) >= 3 and son12_gelir and not birikimli and sum(q[2][d] for d in e) > 0:
        return dict(favok=sum(q[0][d] + q[1][d] for d in e) / sum(q[2][d] for d in e) * son12_gelir, gelir=son12_gelir, kaynak=f"eldeki {len(e)} çeyreğin marjı")
    g = sorted(set(y[0]) & set(y[1]) & set(y[2]))[-1:]
    return dict(favok=y[0][g[0]] + y[1][g[0]], gelir=y[2][g[0]], kaynak=f"{g[0].year} yılı") if g else None


def tablodan(out: dict, ceyrek, yillik, bilanco) -> None:
    """Özet alanlarının yerine tablodan kurulan FAVÖK, borç, nakit ve firma değeri. Hepsi tablo para birimindedir; firma değeri ancak fiyatla aynı paradaysa kurulur.
    Özet, para birimlerini karıştırabiliyor (TAVHL: özet TL, tablo avro). Eski değerler '_ozet' ekiyle kalır."""
    for k in ("favok", "favok_marj", "borc", "nakit", "fd", "fd_favok"):
        out[f"{k}_ozet"] = out.get(k)
    ayni = not out.get("tablo_para") or out.get("para") == out["tablo_para"]      # kaynak para birimini boş bıraktıysa aynı sayılır (temel.olculer ile aynı kural)
    f = favok_hesapla(ceyrek, yillik, out.get("gelir") if ayni else None)
    out["favok_kaynak"] = f["kaynak"] if f else None
    son = lambda *a: (_satir(bilanco, a) or [(None, None)])[-1][1]
    borc, nakit = son("Total Debt"), son("Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents")
    if f and f["gelir"]:
        out["favok"], out["favok_marj"] = f["favok"], f["favok"] / f["gelir"]
    if nakit is not None:                                                       # borç satırı hiç yoksa şirketin finansal borcu yoktur ya da bilinmiyor: ikisini ayıramayız, özet kalır
        out["nakit"] = nakit
        out["borc"] = borc if borc is not None else out.get("borc")
    if ayni and out.get("piyasa_degeri") and out.get("borc") is not None and out.get("nakit") is not None:
        out["fd"] = out["piyasa_degeri"] + out["borc"] - out["nakit"] + (son("Minority Interest") or 0)
    elif not ayni:
        out["fd"] = None
    out["fd_favok"] = out["fd"] / out["favok"] if out.get("fd") and out.get("favok") and out["favok"] > 0 else None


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
        out["ceyrek_kar"], out["gelir_4c"] = ceyrek_kar(t), ceyrek_gelir(t)
    except Exception as h:
        out["hata_ceyrek"] = type(h).__name__
    try:
        tablodan(out, t.quarterly_income_stmt, t.income_stmt, t.quarterly_balance_sheet)
    except Exception as h:
        out["hata_favok"] = type(h).__name__
    try:
        cs = _ceyrek_serbest(t)
    except Exception as h:
        cs, out["hata_nakit"] = [], type(h).__name__
    out["nakit_akisi_ozet"] = out["nakit_akisi"]
    out["nakit_akisi"], out["nakit_kaynak"] = serbest_nakit(cs, out["yillik"])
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
