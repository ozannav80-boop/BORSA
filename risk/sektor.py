"""BIST hisseleri için kaba sektör eşlemesi (aynı sektörde en fazla 2 pozisyon kuralı için). Elle girildi; listede
olmayan hisse "Diğer" sayılır ve sektör sınırına takılmaz."""

_SEKTOR = {
    "Banka": "AKBNK ALBRK GARAN HALKB ICBCT ISCTR SKBNK TSKB VAKBN YKBNK",
    "Holding": "AGHOL ALARK DOHOL GLYHO GSDHO IEYHO IHLAS KCHOL SAHOL TKFEN POLHO NTHOL",
    "Finans/Sigorta": "ISFIN ISMEN TURSG ANSGR AKGRT",
    "Gayrimenkul (GYO)": "AKFGY AVGYO EKGYO HLGYO ISGYO KLGYO OZGYO PEKGY PSGYO TRGYO",
    "Havacılık/Ulaşım": "PGSUS TAVHL THYAO CLEBI",
    "Otomotiv": "DOAS FROTO KARSN OTKAR TOASO TTRAK",
    "Demir-çelik/Metal": "EREGL ISDMR KRDMD BRSAN CEMAS KCAER",
    "Enerji/Elektrik": "AKSEN AYDEM CANTE CWENE ENJSA EUPWR GESAN ODAS ZOREN SMRTG ALFAS YEOTK GEREL ASTOR KONTR",
    "Petrol/Kimya": "PETKM TUPRS SASA GUBRF HEKTS AYGAZ",
    "Gıda/İçecek": "AEFES BANVT CCOLA TUKAS ULKER KONYA",
    "Perakende": "BIMAS MGROS SOKM MAVI",
    "Telekom/Teknoloji": "TCELL TTKOM NETAS ASELS KAREL LINK MIATK",
    "Çimento/İnşaat": "AFYON CIMSA ENKAI OYAKC",
    "Cam/Seramik/Kâğıt": "SISE TRCAS",
    "Spor": "BJKAS FENER GSRAY TSPOR",
    "Beyaz eşya/Elektronik": "ARCLK VESTL",
}
SEKTOR = {s: ad for ad, liste in _SEKTOR.items() for s in liste.split()}


def sektor(sembol):
    return SEKTOR.get(str(sembol).replace(".IS", "").upper(), "Diğer")
