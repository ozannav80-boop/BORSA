"""Bütün Borsa İstanbul şirketlerinin temel ölçüleri: sektör karşılaştırması, sıralama ve tarama bu dosyadan okunur. ABD hissesi bu listeye girmez: iki borsa birbiriyle kıyaslanmaz.

python -m bilanco.evren            olcum/sonuclar/temel_evren.json dosyasını yeniler (kaynağın hızına göre 5–30 dakika)
python -m bilanco.evren --hesapla  ağa çıkmadan, inmiş tablolardan yeniden hesaplar
python -m bilanco.evren --sektor   sektör eşlemesini de yeniler (olcum/sonuclar/temel_sektor.json)
Kaynak: şirket listesi, sektör ve fiyat Yahoo Finance; tablolar İş Yatırım (KAP bildirimleri).
"""
from __future__ import annotations

import json
import math
import sys
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

from bilanco import olcu, tablo

SONUC = Path(__file__).resolve().parent.parent / "olcum" / "sonuclar"
DOSYA, SEKTOR_DOSYA = SONUC / "temel_evren.json", SONUC / "temel_sektor.json"
YEDEK, YEDEK_N = SONUC / "temel_tablo.json", 100                                   # en büyük 100 şirketin ham tabloları: sitede kaynak yanıt vermezse
HAM = SONUC.parent / "onbellek_temel" / "tablolar.json"                            # ham tablolar; depoya girmez, hesap değişince ağa çıkmadan yeniden hesaplanır
SEKTOR_TR = {"Technology": "Teknoloji", "Financial Services": "Finans", "Healthcare": "Sağlık", "Consumer Cyclical": "Dayanıklı ve dönemsel tüketim", "Consumer Defensive": "Temel tüketim", "Communication Services": "İletişim, medya ve spor",
             "Industrials": "Sanayi", "Energy": "Enerji", "Utilities": "Elektrik, gaz ve su", "Basic Materials": "Hammadde", "Real Estate": "Gayrimenkul"}
# Yahoo'nun iş kolu -> ekrandaki ad. Birbirine çok yakın kollar tek adda toplanır ki kıyaslanacak yeterli şirket olsun.
KOL_TR = {
    "Steel": "Demir çelik", "Metal Fabrication": "Metal işleme", "Building Materials": "Çimento ve yapı malzemesi", "Building Products & Equipment": "Yapı ürünleri", "Chemicals": "Kimya", "Specialty Chemicals": "Kimya",
    "Agricultural Inputs": "Gübre ve tarım", "Farm Products": "Gübre ve tarım", "Paper & Paper Products": "Kâğıt ve ambalaj", "Packaging & Containers": "Kâğıt ve ambalaj", "Lumber & Wood Production": "Kâğıt ve ambalaj",
    "Gold": "Madencilik", "Copper": "Madencilik", "Other Industrial Metals & Mining": "Madencilik", "Thermal Coal": "Madencilik", "Silver": "Madencilik", "Other Precious Metals & Mining": "Madencilik", "Aluminum": "Madencilik",
    "Entertainment": "Spor kulüpleri", "Publishing": "Medya", "Broadcasting": "Medya", "Advertising Agencies": "Medya", "Internet Content & Information": "Medya", "Telecom Services": "Telekom",
    "Footwear & Accessories": "Tekstil ve giyim", "Apparel Manufacturing": "Tekstil ve giyim", "Apparel Retail": "Tekstil ve giyim", "Textile Manufacturing": "Tekstil ve giyim", "Luxury Goods": "Tekstil ve giyim",
    "Specialty Retail": "Mağazacılık", "Department Stores": "Market ve mağaza", "Grocery Stores": "Market ve mağaza", "Food Distribution": "Market ve mağaza",
    "Lodging": "Turizm", "Resorts & Casinos": "Turizm", "Travel Services": "Turizm", "Restaurants": "Restoran", "Leisure": "Turizm",
    "Furnishings, Fixtures & Appliances": "Beyaz eşya ve mobilya", "Consumer Electronics": "Beyaz eşya ve mobilya", "Auto Manufacturers": "Otomotiv", "Auto Truck Dealerships": "Otomotiv", "Auto & Truck Dealerships": "Otomotiv",
    "Farm & Heavy Construction Machinery": "Otomotiv", "Auto Parts": "Otomotiv yan sanayi",
    "Beverages—Non-Alcoholic": "İçecek", "Beverages—Brewers": "İçecek", "Beverages—Wineries & Distilleries": "İçecek", "Packaged Foods": "Gıda", "Confectioners": "Gıda", "Household & Personal Products": "Kişisel bakım ve ev",
    "Oil & Gas Refining & Marketing": "Petrol ve gaz", "Oil & Gas Midstream": "Petrol ve gaz", "Banks—Regional": "Banka", "Banks—Diversified": "Banka", "Capital Markets": "Aracı kurum", "Financial Data & Stock Exchanges": "Aracı kurum",
    "Asset Management": "Yatırım ortaklığı", "Credit Services": "Leasing, faktoring ve finansman", "Insurance—Property & Casualty": "Sigorta", "Insurance—Diversified": "Sigorta", "Insurance—Life": "Sigorta", "Insurance—Reinsurance": "Sigorta",
    "Medical Distribution": "Sağlık", "Medical Instruments & Supplies": "Sağlık", "Drug Manufacturers—Specialty & Generic": "Sağlık", "Drug Manufacturers—General": "Sağlık", "Medical Care Facilities": "Sağlık", "Health Information Services": "Sağlık",
    "Biotechnology": "Sağlık", "Medical Devices": "Sağlık", "Diagnostics & Research": "Sağlık", "Specialty Industrial Machinery": "Makine", "Tools & Accessories": "Makine", "Industrial Distribution": "Makine", "Conglomerates": "Holding",
    "Railroads": "Taşımacılık ve lojistik", "Marine Shipping": "Taşımacılık ve lojistik", "Integrated Freight & Logistics": "Taşımacılık ve lojistik", "Trucking": "Taşımacılık ve lojistik", "Rental & Leasing Services": "Taşımacılık ve lojistik",
    "Engineering & Construction": "İnşaat ve taahhüt", "Electrical Equipment & Parts": "Elektrik ekipmanı", "Solar": "Güneş enerjisi", "Airports & Air Services": "Havacılık", "Airlines": "Havacılık", "Aerospace & Defense": "Savunma",
    "Security & Protection Services": "Hizmet", "Specialty Business Services": "Hizmet", "Staffing & Employment Services": "Hizmet", "Consulting Services": "Hizmet", "Business Equipment & Supplies": "Hizmet",
    "Electronics & Computer Distribution": "Bilişim", "Communication Equipment": "Bilişim", "Software—Infrastructure": "Bilişim", "Software—Application": "Bilişim", "Information Technology Services": "Bilişim", "Electronic Components": "Bilişim",
    "Utilities—Regulated Electric": "Elektrik ve gaz", "Utilities—Renewable": "Elektrik ve gaz", "Utilities—Regulated Gas": "Elektrik ve gaz", "Utilities—Independent Power Producers": "Elektrik ve gaz", "Utilities—Diversified": "Elektrik ve gaz"}
# Yahoo'nun yanlış ya da işe yaramaz koyduğu bilinen şirketler (elle)
KOL_DUZELT = {"SAHOL": "Holding", "SISE": "Cam, seramik ve sanayi", "GSDHO": "Holding", "POLHO": "Holding", "NTHOL": "Turizm", "TKFEN": "Holding", "AEFES": "İçecek", "KCHOL": "Holding", "SASA": "Kimya", "ENKAI": "İnşaat ve taahhüt", "SOKM": "Market ve mağaza",
              "AYGAZ": "Petrol ve gaz", "TRCAS": "Petrol ve gaz", "TUPRS": "Rafineri"}
TEK_KOL = {"Telekom", "Petrol ve gaz", "Rafineri", "Cam, seramik ve sanayi"}                 # rakibi azsa sektörün geri kalanı (spor kulübü, kömür...) benzer sayılmaz; bütün borsaya bakılır
# her ölçünün ekrandaki adı, iyi yönü ve biçimi: (ad, yön, biçim, ne demek)
OLCU = {
    "roe_gercek": ("Özkaynak kârlılığı", 1, "y", "Ortakların parasıyla yılda ne kazandı (enflasyondan arındırılmış)"), "roce": ("Kullanılan sermayenin kârlılığı", 1, "y", "Özkaynak ve borcun toplamıyla ana işten ne kazandı"),
    "brut_marj": ("Brüt kâr marjı", 1, "y", "100 liralık satışta malın maliyetinden sonra kalan"), "favok_marj": ("FAVÖK marjı", 1, "y", "100 liralık satışta ana işin bıraktığı nakde yakın kâr"), "net_marj": ("Net kâr marjı", 1, "y", "100 liralık satışta en sonda kalan"),
    "satis_buyume": ("Gerçek satış büyümesi", 1, "y", "Bu yıl, geçen yılın aynı dönemine göre; enflasyon düşülmüş"), "faaliyet_kar_buyume": ("Gerçek faaliyet kârı büyümesi", 1, "y", "Ana işin kârı; enflasyon düşülmüş"), "kar_buyume": ("Gerçek net kâr büyümesi", 1, "y", "Bu yıl, geçen yılın aynı dönemine göre; enflasyon düşülmüş"),
    "net_borc_favok": ("Net borç / FAVÖK", -1, "k", "Borcunu ana işinin kaç yıllık kazancıyla öder"), "borc_ozkaynak": ("Borç / özkaynak", -1, "k", "Ortakların 1 lirasına karşı kaç lira finansal borç var"), "cari": ("Cari oran", 1, "k", "Bir yılda ödenecek 1 lira borca karşı kaç lira dönen varlık var"),
    "nakit_donusum": ("FAVÖK'ün nakde dönüşü", 1, "y", "Kâğıt üstündeki kazancın kasaya giren kısmı"), "fk": ("F/K", -1, "k", "Fiyat, yıllık kârın kaç katı"), "fd_favok": ("FD/FAVÖK", -1, "k", "Borcuyla birlikte şirketin fiyatı, ana işin yıllık kazancının kaç katı"),
    "pddd": ("PD/DD", -1, "k", "Fiyat, defterdeki özkaynağın kaç katı"), "nakit_verimi": ("Serbest nakit verimi", 1, "y", "100 liralık hissede yılda kasaya kalan para"), "fd_satis": ("FD/Satış", -1, "k", "Borcuyla birlikte fiyatı, yıllık satışın kaç katı"),
    "faiz_marji": ("Net faiz marjı", 1, "y", "Varlıklarına göre faizden kazandığı net para"), "gider_gelir": ("Gider / gelir", -1, "y", "100 liralık gelir için kaç lira harcadı"), "karsilik_orani": ("Karşılık gideri / kredi", -1, "y", "Batabilecek krediler için yılda ayırdığı pay"),
    "ozkaynak_aktif": ("Özkaynak / varlık", 1, "y", "Varlıkların ortak parasıyla karşılanan kısmı"),
    "syr": ("Sermaye yeterliliği", 1, "y", "Riskli varlıklarının ne kadarını kendi sermayesi karşılıyor (Bankalar Birliği)"), "tga": ("Takipteki kredi", -1, "y", "Verdiği kredilerin ödenmeyip takibe düşen kısmı (Bankalar Birliği)"), "tga_karsilik": ("Takiptekine ayrılan karşılık", 1, "y", "Takipteki kredinin ne kadarı için şimdiden para ayırdı (Bankalar Birliği)"), "komisyon_gider": ("Komisyon / gider", 1, "y", "Giderin ne kadarını ücret ve komisyonla karşılıyor"), "hasar_prim": ("Hasar / prim", -1, "y", "100 liralık primin ne kadarı hasara gitti")}
GRUPLAR = {"sanayi": {"Kârlılık": ("roe_gercek", "roce", "brut_marj", "favok_marj", "net_marj"), "Büyüme": ("satis_buyume", "faaliyet_kar_buyume", "kar_buyume"), "Borç": ("net_borc_favok", "borc_ozkaynak", "cari"), "Nakit": ("nakit_donusum", "nakit_verimi"),
                     "Fiyat": ("fk", "fd_favok", "pddd", "fd_satis")},
           "banka": {"Kârlılık": ("roe_gercek", "faiz_marji", "gider_gelir", "komisyon_gider"), "Büyüme": ("satis_buyume", "kar_buyume"), "Sağlamlık": ("syr", "ozkaynak_aktif", "tga", "tga_karsilik", "karsilik_orani"), "Fiyat": ("fk", "pddd")},
           "sigorta": {"Kârlılık": ("roe_gercek", "net_marj", "hasar_prim"), "Büyüme": ("satis_buyume", "kar_buyume"), "Sağlamlık": ("ozkaynak_aktif",), "Fiyat": ("fk", "pddd")}}
AYNI_SIRKET = {"ISATR", "ISBTR", "ISKUR", "KRDMA", "KRDMB"}                       # İş Bankası ve Kardemir'in öteki pay grupları: aynı şirket listeye iki kez girmesin
EN_AZ = 3                                                                          # bir grupta en az bu kadar başka şirket yoksa bir üst gruba çıkılır (THYAO: Pegasus, TAV, Çelebi)


def inatci(is_, l, sabir: float = 4.0, deneme: int = 3, isci: int = 4) -> list:
    """is_(q) sonuçları, l sırasıyla. Yahoo arada bir isteği 30 saniye askıda bırakıp düşürüyor (27.12.2026: 14 denemede 2): sabir saniyede gelmeyen ya da hata veren istek yeniden gönderilir, ilk gelen alınır.
    deneme turunda hâlâ eksik varsa son hata yükselir; yarım liste dönmez."""
    l = list(l)
    p, out, giden, hata = ThreadPoolExecutor(isci * deneme), {}, {}, None
    try:
        for t in range(deneme):
            for q in l:
                if q not in out:
                    giden[p.submit(is_, q)] = q
            son = time.monotonic() + sabir * (1 if t < deneme - 1 else 2)
            while len(out) < len(l) and giden and time.monotonic() < son:
                for f in wait(giden, max(.01, son - time.monotonic()), FIRST_COMPLETED)[0]:
                    q = giden.pop(f)
                    if f.exception():
                        hata = f.exception()
                    else:
                        out.setdefault(q, f.result())
            if len(out) == len(l):
                return [out[q] for q in l]
        raise hata or TimeoutError("fiyat listesi zamanında gelmedi")
    finally:
        p.shutdown(wait=False, cancel_futures=True)                               # askıdaki istek beklenmez


def kotasyon() -> dict[str, dict]:
    """Borsa İstanbul'daki bütün şirketler: ad, fiyat, piyasa değeri, sektör. On bir istek, bir iki saniye."""
    import yfinance as yf
    from yfinance import EquityQuery as Q

    def bir(s: str) -> list:
        out, o = [], 0
        while True:
            r = yf.screen(Q("and", [Q("eq", ["region", "tr"]), Q("eq", ["sector", s])]), size=250, offset=o)
            out += r["quotes"]
            o += 250
            if o >= r["total"] or not r["quotes"]:
                return [(s, q) for q in out]
    d = {}
    for l in inatci(bir, SEKTOR_TR):
        for s, q in l:
            if q.get("regularMarketPrice") and q["symbol"].removesuffix(".IS") not in AYNI_SIRKET:
                d[q["symbol"]] = dict(ad=q.get("longName") or q.get("shortName") or q["symbol"], fiyat=float(q["regularMarketPrice"]), piyasa=q.get("marketCap"), degisim=q.get("regularMarketChangePercent"), hacim=q.get("averageDailyVolume3Month"),
                                      yil_getiri=q.get("fiftyTwoWeekChangePercent"), sektor=s)
    return d


def sektor_tazele() -> int:
    """Sembol -> Yahoo iş kolu. Yılda bir iki kez yeter."""
    import yfinance as yf
    from yfinance import EquityQuery as Q
    from yfinance.const import EQUITY_SCREENER_EQ_MAP as M
    d = {}

    def bir(i: str) -> list:
        for k in range(3):
            try:
                return [(q["symbol"], i) for q in yf.screen(Q("and", [Q("eq", ["region", "tr"]), Q("eq", ["industry", i])]), size=250)["quotes"]]
            except Exception:
                time.sleep(1 + k)
        return []
    with ThreadPoolExecutor(4) as p:
        for l in p.map(bir, [i for l in M["industry"].values() for i in l]):
            d.update(l)
    if len(d) < 400:
        print("sektör listesi eksik geldi, eskisi duruyor", len(d))
        return 0
    SEKTOR_DOSYA.write_text(json.dumps(dict(cekim=str(date.today()), kaynak="Yahoo Finance", kol=dict(sorted(d.items()))), ensure_ascii=False, indent=0), encoding="utf-8")
    kollar.cache_clear()
    return len(d)


@lru_cache(maxsize=1)
def kollar() -> dict[str, str]:
    return json.loads(SEKTOR_DOSYA.read_text(encoding="utf-8"))["kol"] if SEKTOR_DOSYA.exists() else {}


def kol(sembol: str) -> str | None:
    """İş kolunun ekrandaki adı."""
    k = sembol.removesuffix(".IS")
    y = kollar().get(sembol)
    return KOL_DUZELT.get(k) or ("Gayrimenkul" if y and y.startswith(("REIT", "Real Estate")) else KOL_TR.get(y or "", None))


def piyasa_degeri(o: dict, fiyat: float, yahoo: float | None) -> float | None:
    """Fiyat × ödenmiş sermaye (payın nominali 1 TL) ile Yahoo'nunkinin büyüğü. Ayrışma pay sayısının bir yanda eski kalmasından gelir: son bilançodan sonra bedelsiz veren şirkette tablo,
    bilançodan önce verende Yahoo geride kalır (26.12.2026: 607 şirketin 18'i). İki durumda da büyük olan günceldir."""
    s = fiyat * o["sermaye"] if o.get("sermaye") and fiyat else None
    return max(s, yahoo) if s and yahoo else s or yahoo


def _sade(v):
    if isinstance(v, float):
        return None if not math.isfinite(v) else round(v) if abs(v) >= 1000 else float(f"{v:.5g}")
    if isinstance(v, dict):
        return {str(k): _sade(z) for k, z in v.items()}
    return [_sade(z) for z in v] if isinstance(v, (list, tuple)) else v


def kayit(t: dict) -> dict:
    """Bir şirketin dosyaya yazılan hali."""
    o = olcu.hesapla(t)
    o["azinlik"] = t["donem"][t["son"]].get("azinlik")
    return _sade({k: v for k, v in o.items() if v is not None})


def gereken(son: tuple[int, int]) -> list:
    """İki istekte alınan sekiz dönem: son 12 ay, geçen yılla kıyas ve altı yıllık geçmiş için yeter."""
    y = son[0] if son[1] != 12 else son[0] + 1
    return list(dict.fromkeys([son, (son[0] - 1, son[1]), (y - 1, 12), (y - 2, 12)] + [(y - n, 12) for n in range(3, 8)]))[:8]


def topla(semboller: list[str], isci: int = 5, ara=None) -> tuple[dict[str, dict], list[str]]:
    """Ham tablolar: {sembol: tablo}. Gelmeyenler ayrıca listelenir. ara(d): her 40 şirkette bir çağrılır (yarıda kalırsa emek boşa gitmesin)."""
    def bir(s: str):
        neden = "tablo yok"
        for k in range(2):
            try:
                return s, tablo.cek(s, gereken, isci=1), neden
            except Exception as h:
                neden = type(h).__name__
                time.sleep(2 + 3 * k)
        return s, None, neden
    d, yok = {}, []
    with ThreadPoolExecutor(isci) as p:
        for i, (s, t, n) in enumerate(p.map(bir, semboller)):
            if t:
                d[s] = t
            else:
                yok.append(f"{s}:{n}")
            if ara and i % 40 == 39:
                ara(d)
                print(i + 1, "/", len(semboller), flush=True)
    return d, yok


def _ham_yaz(ham: dict) -> None:
    HAM.parent.mkdir(exist_ok=True)
    g = HAM.with_suffix(".tmp")
    g.write_text(json.dumps(ham, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    g.replace(HAM)


def yedek(sembol: str) -> dict | None:
    """Kayıtlı ham tablo (son 12 ay ve altı yıl) ya da None. Önce bilgisayardaki bütün borsa, yoksa depodaki en büyük 100 şirket."""
    j = _kayitli(HAM, surum(HAM)).get("tablo", {}).get(sembol) or _kayitli(YEDEK, surum(YEDEK)).get(sembol)
    return tablo.hazirla({**tablo.oku(j), "yedek": True}) if j else None


@lru_cache(maxsize=4)
def _kayitli(yol: Path, s: int) -> dict:
    return json.loads(yol.read_text(encoding="utf-8")) if s else {}


def tazele(isci: int = 5, ag: bool = True, en_cok: int | None = None, gun: int = 0) -> int:
    """Listeyi yeniler; fiyat ve piyasa değeri her seferinde, tablolar en_cok şirkette (en eskisinden) ve yalnız 'gun' günden eskiyse. Bugün inmiş olan yeniden istenmez. Gelmeyen şirketin eski tablosu korunur. ag=False: inmiş tablolardan yeniden hesaplar.
    Kaynak yoğun istekte yavaşlar: 600 şirket birkaç dakikadan yarım saate kadar sürebilir."""
    ham = json.loads(HAM.read_text(encoding="utf-8")) if HAM.exists() else dict(kotasyon={}, tablo={})
    if ag:
        k, bugun = kotasyon(), str(date.today())
        ham.update(cekim=bugun, kotasyon=k)
        cekim = lambda s: ham["tablo"].get(s, {}).get("cekim") or ""
        sinir = str(date.today() - timedelta(days=gun))
        eksik = [s for s in sorted(k, key=lambda s: (cekim(s), -(k[s]["piyasa"] or 0))) if cekim(s) < sinir or not cekim(s) and s not in ham.get("yok", ()) or gun == 0 and cekim(s) != bugun][:en_cok]

        def ara(d):
            ham["tablo"].update({s: tablo.yaz(t) for s, t in d.items()})
            _ham_yaz(ham)
        yeni, yok = topla(eksik, isci, ara)
        ham["yok"] = sorted((set(ham.get("yok", ())) | {q.split(":")[0] for q in yok if q.endswith("tablo yok")}) - set(yeni))      # leasing, faktoring: kaynakta hiç tablosu olmayanlar her akşam yeniden sorulmaz
        ham["eksik"] = sorted(set(yok) | {f"{s}:tablo yok" for s in ham["yok"]})
        ara(yeni)
    d = {}
    for s, q in ham["kotasyon"].items():
        if s in ham["tablo"] and s.removesuffix(".IS") not in AYNI_SIRKET:
            o = kayit(tablo.hazirla(tablo.oku(ham["tablo"][s])))
            d[s] = {**o, **{z: q[z] for z in ("ad", "fiyat", "sektor", "yil_getiri", "hacim") if q.get(z) is not None}, "piyasa": piyasa_degeri(o, q["fiyat"], q["piyasa"]), "kol": kol(s)}
    if len(d) < .9 * len(oku()["sirket"]):
        print("temel evren eksik geldi, eskisi duruyor", len(d))
        return 0
    DOSYA.write_text(json.dumps(dict(cekim=ham["cekim"], kaynak=f"{tablo.KAYNAK}; fiyat ve sektör Yahoo Finance", eksik=ham.get("eksik"), sirket=d), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    buyuk = sorted(d, key=lambda s: -(d[s]["piyasa"] or 0))[:YEDEK_N]
    YEDEK.write_text(json.dumps({s: ham["tablo"][s] for s in buyuk}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("yazıldı", len(d), "eksik", len(ham.get("eksik") or []))
    return len(d)


def surum(yol: Path) -> int:
    """Dosya değişince önbelleklerin kendiliğinden yenilenmesi için."""
    return yol.stat().st_mtime_ns if yol.exists() else 0


def oku() -> dict:
    return _oku(surum(DOSYA))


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
    if "--sektor" in sys.argv or not SEKTOR_DOSYA.exists():
        print("sektör", sektor_tazele())
    tazele(ag="--hesapla" not in sys.argv)
    print(f"{time.time() - t0:.0f} sn")
