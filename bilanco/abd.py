"""ABD şirketleri, tablo.py ile aynı biçimde. Mali tablolar SEC'e verilen resmî bildirimlerden (sec.py); fiyat, piyasa değeri, sektör ve SEC'te eksik kalan satırlar Yahoo'dan. ABD şirketi yalnız ABD şirketleriyle kıyaslanır.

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

from bilanco import evren, olcu, sec
from bilanco.tablo import BANKA, SANAYI, SIGORTA

DOSYA = evren.SONUC / "temel_evren_abd.json"
AKIS = dict(satis=("Total Revenue", "Operating Revenue"), brut=("Gross Profit",), fvok=("Operating Income", "EBIT"), net=("Net Income Common Stockholders", "Net Income"), amortisman=("Reconciled Depreciation", "Depreciation And Amortization"), arge=("Research And Development",),
            faiz=("Interest Expense",), vergi_oncesi=("Pretax Income",), net_faiz=("Net Interest Income",), isletme_nakit=("Operating Cash Flow",), capex=("Capital Expenditure",), temettu=("Cash Dividends Paid", "Common Stock Dividend Paid"), sermaye_artirim=("Net Common Stock Issuance",))
STOK = dict(donen=("Current Assets",), nakit=("Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents"), alacak=("Receivables", "Accounts Receivable"), stok=("Inventory",), maddi=("Net PPE",), aktif=("Total Assets",), kisa_yuk=("Current Liabilities",),
            fb_kisa=("Current Debt And Capital Lease Obligation", "Current Debt"), fb_uzun=("Long Term Debt And Capital Lease Obligation", "Long Term Debt"), ozkaynak=("Common Stock Equity", "Stockholders Equity"), oz_toplam=("Total Equity Gross Minority Interest",),
            sermaye=("Ordinary Shares Number", "Share Issued"), azinlik=("Minority Interest",), imtiyazli=("Preferred Stock", "Preferred Stock Equity"))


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


AYNI_CEYREK = 35                                                                  # Yahoo çeyreği ay sonuna yuvarlar: PEP'in 5 Eylül'de biten çeyreği orada 30 Eylül
PARCALI = ("nakit", "fb_kisa", "fb_uzun")                                         # SEC'te parça parça etiketlenen satırlar: eksik toplanmışsa (Yahoo'dan küçükse) aynı günün Yahoo rakamı kullanılır
KALEM_AD = dict(nakit="nakit", fb_kisa="kısa vadeli borç", fb_uzun="uzun vadeli borç", brut="brüt kâr", amortisman="amortisman", capex="yatırım harcaması", isletme_nakit="ana işten giren nakit", alacak="alacaklar", stok="stoklar", fin_gider="faiz gideri", arge="ar-ge",
                temettu="temettü", donen="dönen varlıklar", kisa_yuk="kısa vadeli borçlar", maddi="maddi varlıklar", ozkaynak="özkaynak")


def _tamamlanan(s: dict, y: dict, brut_guvenilir: bool) -> tuple[dict, set[str]]:
    """Aynı dönemin SEC (s) ve Yahoo (y) kalemlerini birleştirir: SEC üstündür, yalnız eksik ya da yarım satır Yahoo'dan gelir. Dönüş: kalemler, Yahoo'dan gelen satırlar."""
    z, ek = dict(s), set()
    if not brut_guvenilir:
        z.pop("brut", None)
    for k, v in y.items():
        if k == "imtiyazli":
            continue
        if k not in z or k == "sermaye_artirim" or k in PARCALI and not .95 * v <= z[k] <= 1.3 * v:
            z[k] = v
            ek.add(k)
    if "ozkaynak" in s and not s.get("imtiyazli") and y.get("imtiyazli"):         # imtiyazlı pay SEC'te etiketsizse (BAC) adi ortakların payını bulmak için Yahoo'dan okunur
        z["ozkaynak"] = s["ozkaynak"] - y["imtiyazli"]
        ek.add("ozkaynak")
    z.pop("imtiyazli", None)
    return z, ek


def _sec_ile(y: dict, s: dict | None) -> dict:
    """Yahoo'dan kurulmuş tabloya SEC'in rakamlarını koyar. SEC'in son çeyreği Yahoo'dan eskiyse (birleşik bildirim yapan elektrik şirketleri) tablo Yahoo'da kalır."""
    gun = lambda q: date.fromisoformat(q) if q else date.min
    if not s or (gun(y["ceyrek"]) - gun(s["ceyrek"])).days > AYNI_CEYREK:
        return y
    ay, ek = y["donem"], set()
    son = max(s["donem"])
    a, b = s["donem"][son].get("brut"), ay.get(son, {}).get("brut")
    guv = not s["brut_turetildi"] or None not in (a, b) and abs(a - b) <= .05 * abs(b)      # maliyeti tek etikette toplamayan şirkette (UNH) türetilen brüt kâr yanlış çıkar
    donem = {d: _tamamlanan(z, ay.get(d, {}), guv)[0] for d, z in s["donem"].items()}
    ayni = abs((gun(y["ceyrek"]) - gun(s["ceyrek"])).days) <= AYNI_CEYREK
    s12, e1 = _tamamlanan(s["son12"], y["son12"] if ayni else {}, guv)
    gn, e2 = _tamamlanan(s["guncel"], y["guncel"] if ayni else {}, guv)
    for k in set(donem[son]) - set(s12):                                          # son 12 ayı bulunamayan akış kalemi eski yılın tamamıyla doldurulmaz; yavaş değişen ikisi dışında
        if k in AKIS or k in ("fin_gider", "karsilik", "gider"):
            s12[k] = donem[son][k] if k in ("amortisman", "capex") else None
    if y["sektor"] == "Financial Services" and y["son12"].get("fvok") is None and s["fvok_turetildi"]:
        for z in (s12, *donem.values()):                                          # aracı kurumda vergi ve faiz öncesi kâr "ana iş kârı" değildir: faiz zaten işin kendisi
            z.pop("fvok", None)
    return {**y, "donem": donem, "son": son, "son12": s12, "guncel": gn, "cb": {**(y["cb"] if ayni else {}), **s["cb"]}, "ceyrek": s["ceyrek"], "yil_sonu": s["yil_sonu"], "kaynak": sec.KAYNAK, "yahoo_kalem": sorted(KALEM_AD[k] for k in e1 | e2 if k in KALEM_AD)}


def cek(sembol: str) -> dict | None:
    """Şirketin tablosu: önce SEC, olmazsa Yahoo (kaynak alanı hangisi olduğunu söyler)."""
    import yfinance as yf
    y = yahoo(sembol)
    if y is None:
        return None
    try:
        t = _sec_ile(y, sec.cek(sembol, y["tur"], None if sembol in sec.CIK else yf.Ticker(sembol).sec_filings))
    except Exception:                                                             # SEC yanıt vermedi: Yahoo'nun tablosu durur, kaynağı ekranda yazar
        t = y
    for z in (t["guncel"], *t["donem"].values()):
        z.pop("imtiyazli", None)
    yeni = t.pop("yeni_ceyrek", None)
    t["geride"] = t["ceyrek"] if yeni and t["ceyrek"] and (yeni - date.fromisoformat(t["ceyrek"])).days > 45 else None
    return t


def yahoo(sembol: str) -> dict | None:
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
    return dict(kod=sembol, yeni_ceyrek=yeni, tur=tur, son=son, donem=donem, son12=_duzelt(s12, tur), guncel=gun, cb=cb, ceyrek=str(max(qb.columns).date()) if gun else None, yil_sonu=str(max(t.income_stmt.columns).date()), cekim=str(date.today()), para=i.get("financialCurrency") or "USD", fiyat_para=i.get("currency") or "USD",
                kaynak="Yahoo Finance", endeksli=False, ad=i.get("longName") or sembol, kol=evren.SEKTOR_TR.get(i.get("sector"), i.get("sector")), sektor=i.get("sector"), piyasa=i.get("marketCap"), fiyat=i.get("currentPrice"), temettu_verimi=(i.get("dividendYield") or 0) / 100)


def kayit(t: dict) -> dict:
    o = olcu.hesapla(t)
    o["azinlik"], o["kaynak"], o["ceyrek"] = t["guncel"].get("azinlik"), t["kaynak"], t["ceyrek"]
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
    DOSYA.write_text(json.dumps(dict(cekim=str(date.today()), kaynak=f"{sec.KAYNAK}; fiyat, sektör ve eksik satırlar Yahoo Finance", sirket=d), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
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
