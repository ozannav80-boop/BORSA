"""Arama kutusu: kullanıcının yazdığını (kod, şirket adı, "bitcoin", "gram altın") sembole çevirir. Streamlit'siz; ağdan veri istemez.

Türler ve hızlı seçenekler de burada: açılış ekranı ile analiz sayfası aynı listeyi kullanır.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

HISSE, ALTIN, EMTIA, KRIPTO, DOVIZ, ENDEKS = "Hisse", "Altın", "Emtia", "Kripto", "Döviz", "Endeks"
TURLER = (HISSE, ALTIN, EMTIA, KRIPTO, DOVIZ, ENDEKS)
# [(ekranda yazan ad, sembol)]
HIZLI = {
    HISSE: [(k, k + ".IS") for k in "THYAO TUPRS ASELS BIMAS GARAN AKBNK ISCTR YKBNK KCHOL SAHOL EREGL SISE FROTO TCELL".split()] + [("Apple", "AAPL"), ("Nvidia", "NVDA"), ("Tesla", "TSLA")],
    ALTIN: [("Gram altın", "GRAM-ALTIN"), ("Ons altın", "GC=F"), ("Gram gümüş", "GRAM-GUMUS"), ("Ons gümüş", "SI=F")],
    EMTIA: [("Brent petrol", "BZ=F"), ("Ham petrol (WTI)", "CL=F"), ("Doğalgaz", "NG=F"), ("Bakır", "HG=F"), ("Platin", "PL=F")],
    KRIPTO: [("Bitcoin", "BTC-USD"), ("Ethereum", "ETH-USD"), ("Solana", "SOL-USD"), ("XRP", "XRP-USD"), ("BNB", "BNB-USD"), ("Dogecoin", "DOGE-USD"), ("Cardano", "ADA-USD"), ("Avalanche", "AVAX-USD"),
             ("Chainlink", "LINK-USD"), ("Litecoin", "LTC-USD")],
    DOVIZ: [("Dolar/TL", "USDTRY=X"), ("Euro/TL", "EURTRY=X"), ("Sterlin/TL", "GBPTRY=X"), ("Euro/Dolar", "EURUSD=X"), ("Dolar endeksi (DXY)", "DX-Y.NYB")],
    ENDEKS: [("BIST 100", "XU100.IS"), ("BIST 30", "XU030.IS"), ("BIST Banka", "XBANK.IS"), ("BIST Sınai", "XUSIN.IS"), ("S&P 500", "^GSPC"), ("Nasdaq", "^IXIC"), ("DAX", "^GDAXI")],
}
_AD = {
    "altin": "GRAM-ALTIN", "gramaltin": "GRAM-ALTIN", "onsaltin": "GC=F", "ons": "GC=F", "xau": "GC=F", "xauusd": "GC=F", "gumus": "GRAM-GUMUS", "gramgumus": "GRAM-GUMUS", "onsgumus": "SI=F", "xag": "SI=F", "xagusd": "SI=F",
    "petrol": "BZ=F", "brent": "BZ=F", "brentpetrol": "BZ=F", "wti": "CL=F", "hampetrol": "CL=F", "dogalgaz": "NG=F", "gaz": "NG=F", "bakir": "HG=F", "platin": "PL=F",
    "bitcoin": "BTC-USD", "btc": "BTC-USD", "ethereum": "ETH-USD", "eth": "ETH-USD", "solana": "SOL-USD", "sol": "SOL-USD", "xrp": "XRP-USD", "ripple": "XRP-USD", "bnb": "BNB-USD", "doge": "DOGE-USD", "dogecoin": "DOGE-USD",
    "cardano": "ADA-USD", "avalanche": "AVAX-USD", "avax": "AVAX-USD", "chainlink": "LINK-USD", "litecoin": "LTC-USD", "polkadot": "DOT-USD", "tron": "TRX-USD", "shiba": "SHIB-USD", "pepe": "PEPE-USD",
    "dolar": "USDTRY=X", "dolartl": "USDTRY=X", "usdtry": "USDTRY=X", "euro": "EURTRY=X", "eurotl": "EURTRY=X", "eurtry": "EURTRY=X", "sterlin": "GBPTRY=X", "gbptry": "GBPTRY=X", "eurusd": "EURUSD=X", "eurodolar": "EURUSD=X", "dxy": "DX-Y.NYB",
    "bist100": "XU100.IS", "xu100": "XU100.IS", "bist": "XU100.IS", "bist30": "XU030.IS", "xu030": "XU030.IS", "xbank": "XBANK.IS", "xusin": "XUSIN.IS", "sp500": "^GSPC", "nasdaq": "^IXIC", "dax": "^GDAXI",
    "thy": "THYAO.IS", "turkhavayollari": "THYAO.IS", "tupras": "TUPRS.IS", "aselsan": "ASELS.IS", "bim": "BIMAS.IS", "garanti": "GARAN.IS", "akbank": "AKBNK.IS", "isbankasi": "ISCTR.IS", "isbank": "ISCTR.IS", "yapikredi": "YKBNK.IS",
    "vakifbank": "VAKBN.IS", "halkbank": "HALKB.IS", "koc": "KCHOL.IS", "kocholding": "KCHOL.IS", "sabanci": "SAHOL.IS", "eregli": "EREGL.IS", "erdemir": "EREGL.IS", "sisecam": "SISE.IS", "ford": "FROTO.IS", "fordotosan": "FROTO.IS",
    "tofas": "TOASO.IS", "turkcell": "TCELL.IS", "turktelekom": "TTKOM.IS", "pegasus": "PGSUS.IS", "petkim": "PETKM.IS", "migros": "MGROS.IS", "ulker": "ULKER.IS", "arcelik": "ARCLK.IS", "emlakkonut": "EKGYO.IS", "kardemir": "KRDMD.IS",
    "cocacolaicecek": "CCOLA.IS", "sokmarket": "SOKM.IS", "enka": "ENKAI.IS", "tav": "TAVHL.IS", "hektas": "HEKTS.IS", "gubretas": "GUBRF.IS", "mavigiyim": "MAVI.IS", "dogusotomotiv": "DOAS.IS", "efes": "AEFES.IS",
    "apple": "AAPL", "microsoft": "MSFT", "nvidia": "NVDA", "amazon": "AMZN", "google": "GOOGL", "alphabet": "GOOGL", "meta": "META", "facebook": "META", "tesla": "TSLA", "netflix": "NFLX", "intel": "INTC", "cocacola": "KO", "disney": "DIS",
    "palantir": "PLTR", "coinbase": "COIN", "boeing": "BA", "visa": "V", "mastercard": "MA", "walmart": "WMT", "nike": "NKE", "pfizer": "PFE", "starbucks": "SBUX", "uber": "UBER", "spotify": "SPOT",
}
_HARF = str.maketrans({"İ": "i", "I": "i", "ı": "i", "Ş": "s", "ş": "s", "Ğ": "g", "ğ": "g", "Ü": "u", "ü": "u", "Ö": "o", "ö": "o", "Ç": "c", "ç": "c", "Â": "a", "â": "a", "î": "i"})
EN_UZUN = 40


def sade(m: str) -> str:
    """Türkçe harfleri ve boşlukları kaldırır: 'İş Bankası' -> 'isbankasi'."""
    return "".join(c for c in (m or "").translate(_HARF).lower() if c.isascii() and c.isalnum())


for _l in HIZLI.values():                                                        # hızlı seçenekler kendi adlarıyla da bulunur
    _AD.update({sade(a): s for a, s in _l if not s.endswith(".IS") or " " in a})


@lru_cache(maxsize=1)
def bist_kodlari() -> frozenset[str]:
    from olcum.genis_evren import GENIS
    return frozenset(s.removesuffix(".IS") for s in GENIS) | frozenset(b50())


@lru_cache(maxsize=1)
def b50() -> dict[str, str]:
    """BIST 50 kodu -> sade resmî ad."""
    try:
        d = json.loads((Path(__file__).resolve().parent / "bist50.json").read_text(encoding="utf-8"))
        return {k.removesuffix(".IS"): sade(v) for k, v in d["adlar"].items()}
    except (OSError, ValueError, KeyError):
        return {}


def _bilinen_hisse(kod: str) -> bool:
    """BIST 50 ya da büyük ABD hissesi mi? Tür Kripto'dayken de hisse açılır (24.12.2026: Bitcoin'e bakıp XOM yazan, aynı kısaltmalı küçük bir coine gidiyordu)."""
    from kurum.temel_veri import ABD
    return kod in b50() or kod in ABD


def coz(metin: str, tur: str = HISSE) -> str | None:
    """Yazılanın sembolü ya da None (boş, anlamsız). Sıra: tam sembol, kripto sekmesindeki kod, BIST kodu, bilinen ad, BIST 50 adının başı, yazılan kod."""
    ham = (metin or "").strip()
    if not ham or len(ham) > EN_UZUN:
        return None
    # "i".upper() Türkçede İ olur; kodlarda her zaman I'dır
    kod = "".join(c for c in ham.translate(str.maketrans("ıiİ", "III")).upper() if c not in " \t")
    s = sade(ham)
    if not s:
        return None
    if " " in ham and s in _AD:                                                  # "Ham petrol (WTI)", "S&P 500"
        return _AD[s]
    if "/" in ham and s in _AD:
        return _AD[s]
    if len(kod) > 2 and kod[-2:] in (".A", ".B"):                               # BRK.B: Yahoo'da BRK-B
        kod = kod[:-2] + "-" + kod[-1]
    if any(c in kod for c in ".=^") or kod.endswith(("-USD", "-USDT")) or kod.startswith("GRAM-"):
        return kod if all(c.isascii() and (c.isalnum() or c in ".-=^") for c in kod) else None
    if tur == KRIPTO and s in _AD and _AD[s].endswith("-USD"):
        return _AD[s]
    if tur == KRIPTO and kod.isascii() and kod.isalnum() and len(kod) <= 6 and s not in _AD and not _bilinen_hisse(kod):
        return kod + "-USD"
    if kod in bist_kodlari():
        return kod + ".IS"
    if s in _AD:
        return _AD[s]
    if len(s) >= 4:
        e = [k for k, ad in b50().items() if ad.startswith(s)]
        if len(e) == 1:
            return e[0] + ".IS"
    return kod if kod.isascii() and len(kod) <= 12 and all(c.isalnum() or c == "-" for c in kod) else None


def turu(sembol: str) -> str:
    """Sembolün sekmesi."""
    for t, l in HIZLI.items():
        if any(s == sembol for _, s in l):
            return t
    return KRIPTO if sembol.endswith(("-USD", "-USDT")) else ALTIN if sembol.startswith("GRAM-") else EMTIA if sembol.endswith("=F") else DOVIZ if sembol.endswith("=X") else ENDEKS if sembol.startswith("^") else HISSE


def adi(sembol: str) -> str:
    """Kutuda yazacak kısa ad: hızlı listedeki ad, BIST'te .IS'siz kod."""
    return next((a for l in HIZLI.values() for a, s in l if s == sembol), sembol.removesuffix(".IS"))


KISA_AD = {"THYAO": "Türk Hava Yolları", "TUPRS": "Tüpraş", "ASELS": "Aselsan", "BIMAS": "BİM", "GARAN": "Garanti BBVA", "AKBNK": "Akbank", "ISCTR": "İş Bankası", "YKBNK": "Yapı Kredi", "VAKBN": "VakıfBank", "HALKB": "Halkbank", "KCHOL": "Koç Holding",
           "SAHOL": "Sabancı Holding", "EREGL": "Erdemir", "SISE": "Şişecam", "FROTO": "Ford Otosan", "TOASO": "Tofaş", "TCELL": "Turkcell", "TTKOM": "Türk Telekom", "PGSUS": "Pegasus", "PETKM": "Petkim", "MGROS": "Migros", "ULKER": "Ülker",
           "ARCLK": "Arçelik", "EKGYO": "Emlak Konut", "KRDMD": "Kardemir", "CCOLA": "Coca-Cola İçecek", "ENKAI": "Enka İnşaat", "TAVHL": "TAV Havalimanları", "HEKTS": "Hektaş", "GUBRF": "Gübretaş", "DOAS": "Doğuş Otomotiv", "AEFES": "Anadolu Efes",
           "ASTOR": "Astor Enerji", "SASA": "Sasa Polyester", "CIMSA": "Çimsa", "TKFEN": "Tekfen", "ALARK": "Alarko Holding", "DOHOL": "Doğan Holding", "AGHOL": "AG Anadolu Grubu", "OYAKC": "Oyak Çimento", "ENJSA": "Enerjisa"}


def kisa_ad(sembol: str) -> str | None:
    """Haberde geçen adı. Listede olmayan şirket yalnız koduyla aranır: benzer adlı başka şirket karışmasın."""
    return KISA_AD.get(sembol.removesuffix(".IS"))
