"""ABD şirketlerinin mali tabloları: SEC'e (ABD'nin sermaye piyasası kurulu) verilen resmî 10-K ve 10-Q bildirimleri. Ücretsizdir, bildirimle aynı gün güncellenir.

SEC'te hisse fiyatı, sektör ve piyasa değeri YOKTUR; onları abd.py Yahoo'dan alır. SEC yanıt vermezse ya da şirket bu biçimde bildirim yapmıyorsa (çoğu yabancı şirket) tablo da Yahoo'dan gelir.
Kaynak: https://data.sec.gov/api/xbrl/companyfacts (saniyede en çok 10 istek; istemci adı istenir, kişisel bilgi gönderilmez).
"""
from __future__ import annotations

import gzip
import json
import re
import time
import urllib.request
from datetime import date, timedelta
from functools import lru_cache

from bilanco.tablo import BANKA, SANAYI

KAYNAK = "SEC (ABD resmî bildirimleri)"
ADRES, ISTEMCI = "https://data.sec.gov/", "yatirim-paneli/1.0"
# Sembol -> SEC şirket numarası. 26.12.2026'da her biri SEC'in şirket kaydındaki sembolle doğrulandı. Exxon 2026'da yeni holdinge geçti: eski yıllar eski numarada.
CIK: dict[str, tuple[int, ...]] = {k: (v,) for k, v in dict(
    AAPL=320193, MSFT=789019, NVDA=1045810, GOOGL=1652044, GOOG=1652044, AMZN=1018724, META=1326801, AVGO=1730168, TSLA=1318605, ORCL=1341439, CRM=1108524, ADBE=796343, AMD=2488, INTC=50863, CSCO=858877, QCOM=804328, TXN=97476, IBM=51143,
    NFLX=1065280, DIS=1744489, CMCSA=1166691, T=732717, VZ=732712, TMUS=1283699, JPM=19617, BAC=70858, WFC=72971, C=831001, GS=886982, MS=895421, BLK=2012383, SCHW=316709, AXP=4962, V=1403161, MA=1141391, UNH=731766, JNJ=200406, LLY=59478,
    MRK=310158, PFE=78003, ABBV=1551152, ABT=1800, TMO=97745, DHR=313616, BMY=14272, AMGN=318154, GILD=882095, CVS=64803, PG=80424, KO=21344, PEP=77476, COST=909832, WMT=104169, PM=1413329, MO=764180, CL=21665, MCD=63908, NKE=320187,
    SBUX=829224, HD=354950, LOW=60667, TGT=27419, CVX=93410, COP=1163165, CAT=18230, DE=315189, HON=773840, GE=40545, BA=12927, LMT=936468, RTX=101829, UPS=1090727, UNP=100885, MMM=66740, NEE=753308, DUK=1326160, SO=92122, LIN=1707925,
    F=37996, GM=1467858).items()} | {"XOM": (2115436, 34088), "BLK": (2012383, 1364742)}

# Kalem -> SEC etiketleri, öncelik sırasıyla. Demet içindeki demet: parçaları toplanır.
SATIS = ("RevenuesNetOfInterestExpense", "Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet", "RevenueFromContractWithCustomerIncludingAssessedTax")
AKIS = dict(satis=SATIS, brut=("GrossProfit",), maliyet=("CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold"), fvok=("OperatingIncomeLoss",), net=("NetIncomeLossAvailableToCommonStockholdersBasic", "NetIncomeLoss", "ProfitLoss"),
            amortisman=("DepreciationDepletionAndAmortization", "DepreciationAmortizationAndAccretionNet", "DepreciationAndAmortization", "DepreciationAmortizationAndOther", ("Depreciation", "AmortizationOfIntangibleAssets"), ("Depreciation", "AdjustmentForAmortization"), "Depreciation"),
            arge=("ResearchAndDevelopmentExpense", "ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost"), faiz=("InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt", "InterestAndDebtExpense", "InterestExpenseOperating"),
            vergi_oncesi=("IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest", "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments",
                          "IncomeLossFromContinuingOperationsBeforeIncomeTaxesDomestic"),
            isletme_nakit=("NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"),
            capex=("PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets", "PaymentsToAcquirePropertyPlantAndEquipmentAndIntangibleAssets", "PaymentsToAcquireOtherPropertyPlantAndEquipment", "PaymentsToAcquireOtherProductiveAssets"),
            temettu=("PaymentsOfDividendsCommonStock", "PaymentsOfDividends", "PaymentsOfOrdinaryDividends"), hisse_satis=("ProceedsFromIssuanceOfCommonStock", "ProceedsFromIssuanceOrSaleOfEquity", "ProceedsFromStockOptionsExercised"),
            hisse_alim=("PaymentsForRepurchaseOfCommonStock", "PaymentsForRepurchaseOfEquity"))
AKIS_BANKA = dict(net_faiz=("InterestIncomeExpenseNet",), karsilik=("ProvisionForLoanLeaseAndOtherLosses", "ProvisionForCreditLosses", "ProvisionForLoanAndLeaseLosses", "ProvisionForLoanLossesExpensed", "FinancingReceivableExcludingAccruedInterestCreditLossExpenseReversal"),
                  gider=("NoninterestExpense",))
STOK = dict(donen=("AssetsCurrent",), nakit_=("CashAndCashEquivalentsAtCarryingValue", "CashAndCashEquivalentsFairValueDisclosure"), kisa_yatirim=("ShortTermInvestments", "MarketableSecuritiesCurrent", "AvailableForSaleSecuritiesDebtSecuritiesCurrent", "AvailableForSaleSecuritiesCurrent",
                                                                                                                                                                  "OtherShortTermInvestments", "DebtSecuritiesCurrent"),
            nakit_top=("CashCashEquivalentsAndShortTermInvestments",), alacak=("AccountsReceivableNetCurrent", "ReceivablesNetCurrent", "AccountsAndOtherReceivablesNetCurrent", "AccountsNotesAndLoansReceivableNetCurrent"),
            stok=("InventoryNet", "InventoryFinishedGoodsNetOfReserves"), maddi=("PropertyPlantAndEquipmentNet", "PropertyPlantAndEquipmentAndFinanceLeaseRightOfUseAssetAfterAccumulatedDepreciationAndAmortization"), aktif=("Assets",), kisa_yuk=("LiabilitiesCurrent",),
            borc_kisa=("DebtCurrent",), borc_taksit=("LongTermDebtCurrent", "LongTermDebtAndCapitalLeaseObligationsCurrent"), borc_gunluk=("ShortTermBorrowings", "CommercialPaper", "OtherShortTermBorrowings"),
            borc_uzun=("LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations", "LongTermDebt"), kira_kisa=("OperatingLeaseLiabilityCurrent",), kira_uzun=("OperatingLeaseLiabilityNoncurrent",),
            oz=("StockholdersEquity",), oz_toplam=("StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",), imtiyazli=("PreferredStockIncludingAdditionalPaidInCapitalNetOfDiscount", "PreferredStockValue", "PreferredStockValueOutstanding", "PreferredStockIncludingAdditionalPaidInCapital", "ConvertiblePreferredStockNonredeemableOrRedeemableIssuerOptionValue"), azinlik=("MinorityInterest",))
EN_BUYUK = {"amortisman", "maliyet", "kisa_yatirim"}                               # bu kalemlerde şirket aynı tabloya hem parçayı hem toplamı yazar: büyüğü toplamdır (MCD amortismanı 0,46 değil 2,27 milyar)
STOK_BANKA = dict(kredi=("FinancingReceivableExcludingAccruedInterestAfterAllowanceForCreditLoss", "LoansAndLeasesReceivableNetReportedAmount", "NotesReceivableNet"), mevduat=("Deposits",))


def _json(yol: str) -> dict:
    for k in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(ADRES + yol, headers={"User-Agent": ISTEMCI, "Accept-Encoding": "gzip"}), timeout=30) as r:
                b = r.read()
            return json.loads(gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b)
        except urllib.error.HTTPError as h:
            if h.code in (403, 404):
                raise
            time.sleep(1 + k)
        except (OSError, ValueError):
            time.sleep(1 + k)
    raise OSError("SEC yanıt vermedi")


def numara(sembol: str, bildirimler: list[dict] | None = None) -> tuple[int, ...]:
    """Şirket numarası. Listede olmayan hissede Yahoo'nun bildirim bağlantısındaki numara denenir ve SEC'in kendi kaydındaki sembolle DOĞRULANMADAN kullanılmaz."""
    if sembol in CIK:
        return CIK[sembol]
    for q in (bildirimler or [])[:5]:
        m = re.search(r"_(\d+)$", str(q.get("edgarUrl") or ""))
        if m and sembol.upper() in [str(z).upper() for z in _json(f"submissions/CIK{int(m[1]):010d}.json").get("tickers") or []]:
            return (int(m[1]),)
    return ()


def _oku(kayit: dict, etiket: str, bilinen: str | None = None) -> dict[tuple[str | None, str], float]:
    """bilinen verilirse yalnız o günden ÖNCE verilmiş bildirimler okunur (geçmiş sınavı geleceği görmesin). Etiketin dolar tutarları: {(başlangıç, bitiş): tutar}. Aynı dönem birden çok bildirimde geçiyorsa en son verilen (düzeltilmiş) geçerlidir."""
    d: dict = {}
    for f in (kayit.get(etiket) or {}).get("units", {}).get("USD", []):
        if bilinen and f["filed"] >= bilinen:
            continue
        k = (f.get("start"), f["end"])
        if k[0] and str(f.get("form")).startswith("10-Q") and (_g(k[1]) - _g(k[0])).days > 340:
            continue                                                              # Amazon çeyrek bildirimine de 12 aylık tutar yazar: mali yıl sanılmasın
        if k not in d or f["filed"] >= d[k][0]:
            d[k] = (f["filed"], float(f["val"]))
    return {k: v for k, (_, v) in d.items()}


@lru_cache(maxsize=20000)
def _g(s: str) -> date:
    return date.fromisoformat(s)


def _seri(kayit: dict, adlar: tuple, bilinen: str | None = None) -> list[dict]:
    """Öncelik sırasıyla seriler; parçalı etiketlerde yalnız bütün parçaları olan dönemler toplanır."""
    out = []
    for a in adlar:
        if isinstance(a, tuple):
            z = [_oku(kayit, q, bilinen) for q in a]
            out.append({k: sum(q[k] for q in z) for k in z[0] if all(k in q for q in z)})
        else:
            out.append(_oku(kayit, a, bilinen))
    return [z for z in out if z]


def mali_yil(bitis: str) -> int:
    """Mali yılın adı bittiği yıldır (NVDA: Ocak 2026 = 2026). Yılbaşını birkaç gün aşan 52/53 haftalık yıl önceki yıla aittir (JNJ: 1 Ocak 2023 = 2022)."""
    return (_g(bitis) - timedelta(days=7)).year


def yillik(seriler: list[dict]) -> dict[int, float]:
    d: dict = {}
    for z in reversed(seriler):                                                   # öncelikli etiket en son yazılır
        for (b, e), v in z.items():
            if b and 350 <= (_g(e) - _g(b)).days <= 380:
                d[mali_yil(e)] = v
    return d


def _yakin(z: dict, bas: date, son: date, pay: int = 10) -> float | None:
    return next((v for (b, e), v in z.items() if b and abs((_g(b) - bas).days) <= pay and abs((_g(e) - son).days) <= pay), None)


def son_12_ay(seriler: list[dict], son: date) -> float | None:
    """Son 12 ay = son tam yıl + bu yılın başından bugüne − geçen yılın aynı dönemi. Üçü de AYNI etiketten okunur; biri eksikse uydurulmaz, sıradaki etikete geçilir."""
    for z in seriler:
        y = sorted(((_g(b), _g(e), v) for (b, e), v in z.items() if b and 350 <= (_g(e) - _g(b)).days <= 380 and _g(e) <= son), key=lambda q: q[1])
        if not y:
            continue
        b, e, v = y[-1]
        if (son - e).days <= 10:
            return v
        if (son - e).days > 300:
            continue
        s, o = _yakin(z, e + timedelta(days=1), son), _yakin(z, b, son - timedelta(days=364))
        if None not in (s, o):
            return v + s - o
    return None


def son_ceyrek(seriler: list[dict], son: date) -> float | None:
    """Tek çeyreğin tutarı: bildirimde yazıyorsa o, yoksa yıl başından birikimli iki dönemin farkı."""
    for z in seriler:
        v = next((v for (b, e), v in z.items() if b and 80 <= (_g(e) - _g(b)).days <= 100 and abs((_g(e) - son).days) <= 10), None)
        if v is None:
            for (b, e), t in z.items():
                if b and abs((_g(e) - son).days) <= 10 and (_g(e) - _g(b)).days > 150 and (o := _yakin(z, _g(b), son - timedelta(days=91), 12)) is not None:
                    v = t - o
                    break
        if v is not None:
            return v
    return None


def _an(seriler: list[dict], gun: date, en_buyuk: bool = False) -> float | None:
    v = [v for z in seriler for (_, e), v in z.items() if abs((_g(e) - gun).days) <= 3]
    return None if not v else max(v) if en_buyuk else v[0]


def _sec(is_, seriler: list[dict], k: str, *ek):
    """Kalemin değeri: önceliğe göre ilk bulunan ya da EN_BUYUK kalemlerde etiketlerin en büyüğü."""
    if k not in EN_BUYUK:
        return is_(seriler, *ek)
    v = [q for z in seriler if (q := is_([z], *ek)) is not None]
    return max(v) if v else None


def _akis_duzelt(z: dict, tur: str, brut_turet: bool = True) -> dict:
    z = {k: v for k, v in z.items() if v is not None}
    m, hs, ha = z.pop("maliyet", None), z.pop("hisse_satis", None), z.pop("hisse_alim", None)
    if "brut" not in z and brut_turet and m is not None and "satis" in z and tur == SANAYI:
        z["brut"] = z["satis"] - m
    if (hs, ha) != (None, None):
        z["sermaye_artirim"] = (hs or 0) - (ha or 0)
    for k in ("capex", "temettu"):
        if k in z:
            z[k] = -abs(z[k])                                                     # öteki kaynaklarda da eksi yazılır
    f = z.pop("faiz", None)
    if "fvok" not in z and tur == SANAYI and "vergi_oncesi" in z:
        z["fvok"] = z["vergi_oncesi"] + abs(f or 0)                               # faaliyet kârını ayrı yazmayan şirket: vergi ve faiz öncesi kâr
    if f is not None:
        z["fin_gider"] = -abs(f)
    if tur == BANKA and "satis" in z:
        z["faaliyet_gelir"] = z["satis"]
    return z


def _stok_duzelt(z: dict) -> dict:
    z = {k: v for k, v in z.items() if v is not None}
    n, ky, nt, oz, im = (z.pop(k, None) for k in ("nakit_", "kisa_yatirim", "nakit_top", "oz", "imtiyazli"))
    if n is not None or nt is not None:
        z["nakit"] = max((n or 0) + (ky or 0), nt or 0)
    if oz is None and "oz_toplam" in z:                                           # bazı şirketler yalnız azınlık dâhil toplamı etiketler
        oz = z["oz_toplam"] - z.get("azinlik", 0)
    if oz is not None:
        z["ozkaynak"], z["imtiyazli"] = oz - (im or 0), im or 0
        z.setdefault("oz_toplam", oz)
    dc, tk, gn, uz, kk, ku = (z.pop(k, None) for k in ("borc_kisa", "borc_taksit", "borc_gunluk", "borc_uzun", "kira_kisa", "kira_uzun"))
    kisa = [q for q in (dc, None if tk is None and gn is None else tk if tk == gn else (tk or 0) + (gn or 0)) if q is not None]
    if kisa or kk is not None:
        z["fb_kisa"] = (max(kisa) if kisa else 0) + (kk or 0)
    if uz is not None:
        z["fb_uzun"] = uz + (ku or 0)
    return z


def indir(numaralar: tuple[int, ...]) -> dict:
    """Şirketin bütün bildirimlerindeki dolar tutarları: {etiket: {"units": {"USD": [...]}}}."""
    kayit: dict = {}
    for n in numaralar:
        for et, v in (_json(f"api/xbrl/companyfacts/CIK{n:010d}.json").get("facts") or {}).get("us-gaap", {}).items():
            h = kayit.setdefault(et, {"units": {}})["units"].setdefault("USD", [])
            h.extend(v.get("units", {}).get("USD", []))
    return kayit


def cek(sembol: str, tur: str, bildirimler: list[dict] | None = None) -> dict | None:
    """Şirketin bugünkü tablosu ya da None (SEC'te bu biçimde tablo yok)."""
    return kur(indir(numara(sembol, bildirimler)), tur)


def kur(kayit: dict, tur: str, bilinen: str | None = None) -> dict | None:
    """{donem: {(yıl, 12): kalemler}, son12, guncel, cb, ceyrek, yil_sonu}. bilinen: 'YYYY-AA-GG'; yalnız o günden önce verilen bildirimlerle."""
    akis = {k: _seri(kayit, a, bilinen) for k, a in {**AKIS, **(AKIS_BANKA if tur == BANKA else {})}.items()}
    stok = {k: _seri(kayit, a, bilinen) for k, a in {**STOK, **(STOK_BANKA if tur == BANKA else {})}.items()}
    sonlar = [_g(e) for z in stok["aktif"] for _, e in z]
    if not sonlar or not akis["net"]:
        return None
    son = max(sonlar)
    yb: dict[int, date] = {}                                                      # mali yılın bittiği gün
    for z in akis["net"]:
        for b, e in z:
            if b and 350 <= (_g(e) - _g(b)).days <= 380:
                yb[mali_yil(e)] = _g(e)
    yl = {k: {y: max(q[y] for q in l if y in q) for y in set().union(*l)} if k in EN_BUYUK and (l := [yillik([z]) for z in s]) else yillik(s) for k, s in akis.items()}
    donem = {}
    for y, g in sorted(yb.items())[-11:]:
        d = {**_akis_duzelt({k: v.get(y) for k, v in yl.items()}, tur), **_stok_duzelt({k: _an(s, g, k in EN_BUYUK) for k, s in stok.items()})}
        if d.get("aktif") and d.get("net") is not None:
            donem[(y, 12)] = d
    if not donem or (son - max(yb.values())).days > 380:
        return None
    s12 = _akis_duzelt({k: _sec(son_12_ay, s, k, son) for k, s in akis.items()}, tur)
    if s12.get("net") is None:
        return None
    ck = {k: tuple(_sec(son_ceyrek, akis[k], k, son - timedelta(days=g)) for g in (0, 364)) for k in akis}
    a, o = (_akis_duzelt({k: v[i] for k, v in ck.items()}, tur) for i in (0, 1))
    return dict(donem=donem, son12=s12, guncel=_stok_duzelt({k: _an(s, son, k in EN_BUYUK) for k, s in stok.items()}), cb={k: a[k] / o[k] - 1 for k in a if k in o and o[k] > 0}, ceyrek=str(son), yil_sonu=str(max(yb.values())), brut_turetildi=max(yb) not in yl["brut"], fvok_turetildi=max(yb) not in yl["fvok"])
