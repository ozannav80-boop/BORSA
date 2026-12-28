"""Hissenin fiyatını ne etkiler: şirketin işinden gelen başlıca etkenler, son bir aydaki halleri ve hissede izlerinin görülüp görülmediği (28.12.2026, kullanıcı isteği: "tüpraş petrol, thy petrol, tralt altın").

Nedenler şirket raporları ve aracı kurum notlarından doğrulandı (28.12.2026); sayısı olmayan etken (faiz, ihale, konut talebi) yalnız adıyla yazılır. Tahmin ya da karar ÜRETMEZ: dış etkenler hissenin yönünü önceden
haber vermedi (RAPOR_4). Harita elle tutulur; şirketin işi değişirse burası değişir.
Satır: (ad, Yahoo kodu ya da None, yön, neden). yön: +1 artması olumlu, -1 artması olumsuz, 0 iki yönlü.
"""
from __future__ import annotations

from datetime import date
from typing import Callable

import numpy as np
import pandas as pd

from kurum.bicim import f, y

FAIZ = "TCMB-FAIZ"                                                              # politika faizi: bilanco/takvim.py (TCMB'nin tablosu)
MARJ = "RAFINERI-MARJI"                                                          # HO=F (dizel, dolar/galon) x 42 - BZ=F (dolar/varil)
AY, HAFTA, EN_AZ_HAFTA = 30, 104, 60
IZ = .20                                                                         # haftalık ilişki bundan zayıfsa "belirgin iz yok": 104 haftada rastgele iki serinin 20'de 19'u bunun altında kalır
OYNADI, OYNADI_MARJ = .03, 3.0                                                   # bir ayda bundan az oynayan etken "yatay" sayılır
KUR = ("USDTRY=X", "EURTRY=X")                                                   # kur enflasyonla birlikte hep artar: "lehine" denmez, yalnız değişimi yazılır

_PETROL_UCAK = ("Petrol", "BZ=F", -1, "yakıt en büyük giderlerden biri")
_DOLAR_GELIR = ("Dolar", "USDTRY=X", 1, "gelirinin önemli kısmı döviz")
_EURO_GELIR = ("Euro", "EURTRY=X", 1, "satışının önemli kısmı Avrupa'ya")
_ALTIN = ("Altın", "GC=F", 1, "sattığı ürün altın")
_CELIK = ("ABD çelik fiyatı", "HRC=F", 1, "sattığı ürünün fiyatı; dünya fiyatının göstergesi")
_ELEKTRIK = ("Elektrik fiyatı", None, 1, "ürettiği elektriği piyasaya satar")
_FAIZ_BORC = ("Merkez Bankası faizi", FAIZ, -1, "borcunun maliyetini belirler")
_INSAAT = ("İnşaat ve konut talebi", None, 1, "çimento satışı inşaata bağlı")
_YAKIT_CIMENTO = ("Kömür ve elektrik fiyatı", None, -1, "fırınların en büyük gideri enerji")
_BANKA = [("Merkez Bankası faizi", FAIZ, -1, "faiz inince mevduata ödediği para, kredi gelirinden önce düşer"), ("Takipteki krediler", None, -1, "ödenmeyen kredi kârdan yer"), ("Yabancı yatırımcı ilgisi", None, 1, "banka hisseleri yabancının en çok alıp sattığı gruptur")]
_MARKET = [("Gıda enflasyonu", None, 0, "ciroyu büyütür ama alım gücü düşerse müşteri azalır"), ("Asgari ücret", None, -1, "personel en büyük giderlerden biri")]
_TELEKOM = [("Tarife zamları", None, 1, "zammın enflasyonu geçmesi kârı büyütür"), ("Dolar", "USDTRY=X", -1, "döviz borcu ve ithal cihaz gideri var"), ("5G ve şebeke yatırımı", None, -1, "kasadan büyük para çıkarır")]
_CIMENTO = [_INSAAT, _YAKIT_CIMENTO]
_GAZ_CAM = ("Avrupa doğalgazı", "TTF=F", -1, "cam fırınları gazla çalışır")
_GAZ_GUBRE = ("Avrupa doğalgazı", "TTF=F", -1, "gübrenin ana hammaddesi gazdan gelir")

HISSE: dict[str, list[tuple]] = {
    "THYAO": [_PETROL_UCAK, ("Yolcu talebi ve bölgedeki gerilim", None, 0, "savaş ve turizm uçuş sayısını değiştirir"), _DOLAR_GELIR],
    "PGSUS": [_PETROL_UCAK, ("Yolcu talebi ve bölgedeki gerilim", None, 0, "savaş ve turizm uçuş sayısını değiştirir"), ("Euro", "EURTRY=X", 1, "dış hat gelirinin önemli kısmı euro")],
    "TAVHL": [("Yolcu sayısı", None, 1, "geliri havalimanından geçen yolcuya bağlı"), ("Euro", "EURTRY=X", 1, "hesabını euro tutar"), ("Petrol", "BZ=F", -1, "pahalı jet yakıtı uçuşları azaltır")],
    "TUPRS": [("Rafineri marjı", MARJ, 1, "ham petrolü alır, dizel ve jet yakıtı satar; kârı aradaki farktır (burada dizel–petrol farkı)"), ("Petrol", "BZ=F", 0, "artarsa eldeki stok değerlenir, hızlı düşerse stok zarar yazar"), ("Dolar", "USDTRY=X", 1, "ürün fiyatları dolarla belirlenir")],
    "PETKM": [("Petrokimya marjı", None, 1, "plastik hammaddesi ile nafta arasındaki fark kârıdır"), ("Petrol", "BZ=F", 0, "hammaddesi nafta petrolden gelir, ürün fiyatı da onunla oynar"), _FAIZ_BORC],
    "SASA": [("Polyester ve PTA marjı", None, 1, "ürün ile hammadde arasındaki fark kârıdır"), _FAIZ_BORC, ("Petrol", "BZ=F", 0, "hammaddesi petrolden gelir; ürün fiyatı da onunla oynar")],
    "EREGL": [_CELIK, ("Demir cevheri ve kömür", None, -1, "iki ana hammaddesi"), ("Çin'in çelik ihracatı", None, -1, "ucuz Çin çeliği fiyatı düşürür")],
    "KRDMD": [_CELIK, ("İnşaat ve demiryolu talebi", None, 1, "ray, profil ve inşaat demiri satar"), ("Demir cevheri ve kömür", None, -1, "iki ana hammaddesi")],
    "BRSAN": [("ABD'nin çelik vergisi", None, 1, "ABD'de üretim yapar; vergi ithal rakibi pahalılaştırır"), ("Petrol", "BZ=F", 1, "petrol ve gaz yatırımı boru talebini artırır"), ("ABD çelik fiyatı", "HRC=F", 0, "hem hammaddesi hem satış fiyatı")],
    "TRALT": [_ALTIN, ("Dolar", "USDTRY=X", 1, "altının fiyatı dolardır"), ("Üretim miktarı ve ruhsatlar", None, 1, "kaç ons çıkardığı geliri belirler")],
    "TRMET": [("Türk Altın", "TRALT.IS", 1, "en büyük iştiraki"), ("Altın", "GC=F", 1, "iştirakinin sattığı ürün")],
    "CVKMD": [("Krom cevheri fiyatı", None, 1, "2026'nın ilk yarısında gelirinin yaklaşık üçte ikisi"), ("Altın", "GC=F", 1, "gelirinin dörtte birinden fazlası altın ve gümüş"), ("Dolar", "USDTRY=X", 1, "maden fiyatları dolarla belirlenir")],
    "GUBRF": [("Altın", "GC=F", 1, "Söğüt altın madenini işletir"), ("Gübre fiyatı ve tarım talebi", None, 1, "asıl işi gübre satışı"), _GAZ_GUBRE],
    "HEKTS": [("Tarım ilacı talebi ve hava", None, 1, "satışı ekim sezonuna bağlı"), _FAIZ_BORC, ("Dolar", "USDTRY=X", -1, "hammaddesinin çoğu ithal")],
    "TKFEN": [("Yeni taahhüt işleri", None, 1, "inşaat kolunun geliri aldığı işlere bağlı"), _GAZ_GUBRE, ("Dolar", "USDTRY=X", 1, "taahhüt işleri dövizle yapılır")],
    "ASELS": [("Yeni savunma siparişleri", None, 1, "gelecek yılların geliri bugünkü sözleşmelerdir"), ("Savunma bütçesi ve jeopolitik", None, 1, "gerilim savunma harcamasını artırır"), ("Dolar", "USDTRY=X", 1, "sözleşmelerinin önemli kısmı döviz")],
    "ASTOR": [("Trafo siparişleri", None, 1, "elektrik şebekesi ve veri merkezi yatırımları talebi belirler"), ("Bakır", "HG=F", -1, "trafonun ana malzemelerinden"), ("Dolar", "USDTRY=X", 1, "2026'nın ilk yarısında gelirinin yaklaşık yarısı ihracat")],
    "FROTO": [("Avrupa'da ticari araç satışı", None, 1, "ürettiğinin çoğunu Avrupa'ya satar"), _EURO_GELIR],
    "TOASO": [("Avrupa ve Türkiye araç satışı", None, 1, "üretim ve bayi satışı buna bağlı"), _EURO_GELIR, ("Taşıt kredisi faizi ve ÖTV", None, -1, "iç satışı belirler")],
    "DOAS": [("Taşıt kredisi faizi ve ÖTV", None, -1, "araç satışını belirler"), ("Euro", "EURTRY=X", -1, "sattığı araçları euroyla ithal eder")],
    "ARCLK": [("Beyaz eşya talebi", None, 1, "Avrupa ve Türkiye satışına bağlı"), _EURO_GELIR, _FAIZ_BORC],
    "VESTL": [_FAIZ_BORC, _EURO_GELIR, ("Beyaz eşya ve televizyon talebi", None, 1, "Avrupa satışına bağlı")],
    "SISE": [("İnşaat ve otomotiv talebi", None, 1, "düzcam ve oto camı buraya satılır"), _GAZ_CAM, _EURO_GELIR],
    "CIMSA": _CIMENTO, "OYAKC": _CIMENTO, "BTCIM": _CIMENTO,
    "AKSEN": [("Yurt dışı santralleri", None, 1, "Afrika ve Orta Asya'da uzun süreli sözleşmeyle elektrik satar"), _DOLAR_GELIR, _ELEKTRIK],
    "CANTE": [_ELEKTRIK, ("Dolar", "USDTRY=X", 1, "satış sözleşmesinin taban fiyatı dolarla"), _FAIZ_BORC],
    "ODAS": [_ELEKTRIK, _FAIZ_BORC],
    "ENJSA": [("Elektrik dağıtım tarifesi", None, 1, "gelirini EPDK'nın belirlediği tarife kurar"), _FAIZ_BORC],
    "ENERY": [("Doğalgaz dağıtım tarifesi", None, 1, "gelirini EPDK'nın belirlediği tarife kurar; yeni dönem 1 Ocak 2027'de başlıyor"), ("Altın", "GC=F", 1, "değerli metal madenciliği de yapıyor")],
    "ALARK": [("Elektrik fiyatı ve tarifesi", None, 1, "gelirinin büyük kısmı enerji"), ("Tarım yatırımları", None, 0, "sera işi büyüyor, sonucu henüz oturmadı"), _FAIZ_BORC],
    "CWENE": [("Güneş enerjisi yatırımları", None, 1, "panel satışı buna bağlı"), ("Panel ve hücre fiyatı", None, 0, "hem sattığı hem aldığı ürün"), ("Dolar", "USDTRY=X", 0, "hem alışı hem satışı dövize bağlı")],
    "ENKAI": [("Yeni sözleşmeler", None, 1, "elindeki iş gelecek yılların geliridir"), ("Dolar", "USDTRY=X", 1, "hesabını dolarla tutar"), ("Finansal yatırımları", None, 1, "büyük nakdini tahvil ve hissede değerlendirir")],
    "GLRMK": [("Yeni ihaleler", None, 1, "metro ve altyapı işleri geliri belirler"), ("Euro", "EURTRY=X", 1, "yurt dışı işlerinin geliri döviz")],
    "EKGYO": [("Konut kredisi faizi", None, -1, "faiz inince konut satışı artar"), ("Konut satışları", None, 1, "geliri sattığı konut ve arsadır")],
    "ISCTR": [_BANKA[0], _BANKA[1], ("Şişecam", "SISE.IS", 1, "en büyük sanayi iştiraki")],
    "TSKB": [_BANKA[0], ("Dolar", "USDTRY=X", 0, "kredilerinin çoğu döviz"), _BANKA[2]],
    "TURSG": [("Merkez Bankası faizi", FAIZ, 1, "primleri faizde değerlendirir; faiz inince bu gelir azalır"), ("Hasar ve afetler", None, -1, "ödediği tazminatı artırır")],
    "BIMAS": _MARKET, "MGROS": _MARKET, "SOKM": _MARKET,
    "AEFES": [("Rusya ve komşu ülkeler", None, 0, "bira işinin önemli kısmı orada"), ("Coca-Cola İçecek", "CCOLA.IS", 1, "en büyük iştiraki")],
    "CCOLA": [("Yurt dışı satışları", None, 1, "Pakistan ve Orta Asya satışın önemli kısmı"), ("Şeker", "SB=F", -1, "ana hammaddelerinden"), ("Hava ve alım gücü", None, 1, "yaz satışı yılı belirler")],
    "ULKER": [("Kakao", "CC=F", -1, "ana hammaddesi; önceden aldığı için etkisi aylar sonra görülür"), ("Şeker", "SB=F", -1, "ana hammaddelerinden"), ("Alım gücü", None, 1, "iç satışı belirler")],
    "MAVI": [("Alım gücü ve iç talep", None, 1, "satışının çoğu Türkiye'de"), ("Asgari ücret ve kira", None, -1, "mağaza giderini artırır")],
    "TCELL": _TELEKOM, "TTKOM": _TELEKOM,
    "ECILC": [("Devletin ilaç kuru", None, 1, "ilaç fiyatını devletin belirlediği euro kuru sınırlar"), ("Gayrimenkul projeleri", None, 1, "Kanyon ve Ayazağa gibi varlıkları var")],
    "KCHOL": [("Tüpraş", "TUPRS.IS", 1, "en büyük iştiraklerinden"), ("Ford Otosan", "FROTO.IS", 1, "en büyük iştiraklerinden"), ("Yapı Kredi", "YKBNK.IS", 1, "en büyük iştiraklerinden")],
    "SAHOL": [("Akbank", "AKBNK.IS", 1, "en büyük iştiraki"), ("Enerjisa", "ENJSA.IS", 1, "enerji iştiraki"), ("Çimsa", "CIMSA.IS", 1, "yapı malzemesi iştiraki")],
}
# BIST'in kalanı: Yahoo iş kolu (olcum/sonuclar/temel_sektor.json) içinde geçen söz -> etkenler. İlk eşleşen kullanılır.
KOL: list[tuple[str, list[tuple]]] = [
    ("Banks", _BANKA), ("Airlines", HISSE["THYAO"]), ("Oil & Gas Refining", [("Petrol", "BZ=F", 0, "alış ve satış fiyatı onunla oynar"), ("Dolar", "USDTRY=X", 0, "ürün fiyatları dolarla belirlenir")]), ("Oil & Gas", [("Petrol", "BZ=F", 1, "geliri petrol fiyatına bağlı")]),
    ("Gold", [_ALTIN, ("Dolar", "USDTRY=X", 1, "altının fiyatı dolardır")]), ("Steel", [_CELIK, ("Hurda, cevher ve enerji", None, -1, "ana giderleri")]), ("Metals & Mining", [("Maden fiyatları", None, 1, "sattığı ürünün fiyatı"), ("Dolar", "USDTRY=X", 1, "maden fiyatları dolarla belirlenir")]),
    ("Building Materials", _CIMENTO), ("Utilities—Renewable", [_ELEKTRIK, ("Yağış, rüzgâr ve güneş", None, 1, "üretim miktarını belirler"), _FAIZ_BORC]), ("Independent Power", [_ELEKTRIK, _FAIZ_BORC]), ("Regulated Gas", [("Doğalgaz dağıtım tarifesi", None, 1, "gelirini EPDK'nın belirlediği tarife kurar")]),
    ("Regulated Electric", HISSE["ENJSA"]), ("Solar", HISSE["CWENE"]), ("REIT", [("Faiz", None, -1, "faiz inince gayrimenkul değerlenir ve satış artar"), ("Konut ve kira talebi", None, 1, "geliri kira ve satıştan")]), ("Real Estate", [("Faiz", None, -1, "faiz inince gayrimenkul değerlenir ve satış artar"), ("Konut ve kira talebi", None, 1, "geliri kira ve satıştan")]),
    ("Insurance", HISSE["TURSG"]), ("Capital Markets", [("Borsadaki işlem hacmi", None, 1, "komisyon geliri buna bağlı"), ("Faiz", None, 0, "hem gelirini hem borcunu etkiler")]), ("Asset Management", [("Elindeki iştirakler", None, 1, "değeri sahip olduğu şirketlerden gelir")]), ("Credit Services", [("Merkez Bankası faizi", FAIZ, -1, "borçlanarak kredi verir; faiz inince maliyeti düşer"), ("Takipteki alacaklar", None, -1, "ödenmeyen alacak kârdan yer")]),
    ("Conglomerates", [("Elindeki iştirakler", None, 1, "değeri sahip olduğu şirketlerden gelir")]), ("Auto Parts", [("Avrupa araç üretimi", None, 1, "parçalarını araç üreticilerine satar"), _EURO_GELIR]), ("Auto Manufacturers", [("Araç satışları", None, 1, "üretimi buna bağlı"), _EURO_GELIR]), ("Auto & Truck Dealerships", HISSE["DOAS"]),
    ("Textile", [("Avrupa'dan gelen siparişler", None, 1, "satışının çoğu ihracat"), ("Asgari ücret", None, -1, "işçilik en büyük giderlerden")]), ("Apparel Manufacturing", [("Avrupa'dan gelen siparişler", None, 1, "satışının çoğu ihracat"), ("Asgari ücret", None, -1, "işçilik en büyük giderlerden")]), ("Apparel Retail", HISSE["MAVI"]),
    ("Grocery", _MARKET), ("Department Stores", _MARKET), ("Telecom", _TELEKOM), ("Agricultural Inputs", [("Gübre fiyatı ve tarım talebi", None, 1, "satışı ekim sezonuna bağlı"), _GAZ_GUBRE]), ("Aerospace", HISSE["ASELS"]), ("Engineering & Construction", [("Yeni ihaleler", None, 1, "aldığı işler gelecek yılların geliridir"), ("Faiz", None, -1, "projeler borçla yürür")]),
    ("Electrical Equipment", [("Elektrik şebekesi yatırımları", None, 1, "siparişleri belirler"), ("Bakır", "HG=F", -1, "ana malzemelerinden")]), ("Chemicals", [("Petrol", "BZ=F", -1, "hammaddelerinin çoğu petrolden gelir"), ("Dolar", "USDTRY=X", 0, "hem alışı hem satışı dövize bağlı")]), ("Packaged Foods", [("Tarım ürünü fiyatları", None, -1, "ana hammaddesi"), ("Alım gücü", None, 1, "satışı belirler")]),
    ("Confectioners", [("Şeker", "SB=F", 0, "hammadde ya da ürün fiyatı"), ("Alım gücü", None, 1, "satışı belirler")]), ("Beverages", [("Alım gücü ve hava", None, 1, "satışı belirler"), ("ÖTV", None, -1, "satış fiyatını artırır")]), ("Travel", [("Turist sayısı", None, 1, "geliri turizme bağlı"), _DOLAR_GELIR]), ("Resorts", [("Turist sayısı", None, 1, "geliri turizme bağlı"), _DOLAR_GELIR]), ("Lodging", [("Turist sayısı", None, 1, "geliri turizme bağlı"), _DOLAR_GELIR]),
    ("Marine Shipping", [("Navlun fiyatları", None, 1, "taşıma ücreti gelirini belirler"), ("Petrol", "BZ=F", -1, "gemi yakıtı büyük gider")]), ("Airports", HISSE["TAVHL"]), ("Drug", [("Devletin ilaç kuru", None, 1, "ilaç fiyatını devletin belirlediği euro kuru sınırlar")]), ("Medical Care", [("SGK fiyatları", None, 1, "tedavi gelirinin önemli kısmını belirler"), ("Personel gideri", None, -1, "en büyük giderlerden")]),
    ("Furnishings", [("Ev eşyası talebi", None, 1, "konut satışı ve alım gücüne bağlı"), _FAIZ_BORC]), ("Paper", [("Kâğıt ve selüloz fiyatı", None, 0, "hem hammaddesi hem ürünü")]), ("Packaging", [("Petrol ve hammadde fiyatı", "BZ=F", -1, "plastik ve enerji ana gideri")]), ("Restaurants", _MARKET), ("Software", [("Yeni sözleşmeler", None, 1, "geliri yazılım projelerinden"), ("Personel gideri", None, -1, "en büyük gideri yazılımcı ücreti")]),
    ("Information Technology", [("Yeni sözleşmeler", None, 1, "geliri projelerden"), ("Dolar", "USDTRY=X", 0, "ürünlerin çoğu ithal")]), ("Electronics", [("Dolar", "USDTRY=X", -1, "sattığı ürünleri ithal eder"), ("Alım gücü", None, 1, "satışı belirler")]),
]
# ABD: hisseye özgü olanlar, sonra sektör (Yahoo sektör adı)
_ABD_FAIZ = ("ABD 10 yıllık faizi", "^TNX", -1, "faiz artınca gelecekteki kârın bugünkü değeri düşer")
_CIP = [("Yapay zekâ ve çip talebi", None, 1, "satışını veri merkezi yatırımları belirler"), ("Çin'e satış kısıtlamaları", None, -1, "büyük bir pazarı daraltır"), _ABD_FAIZ]
ABD: dict[str, list[tuple]] = {
    **{k: _CIP for k in ("NVDA", "AMD", "AVGO", "TSM", "MU", "INTC", "QCOM", "TXN", "ASML", "MRVL", "ARM", "SMCI")},
    **{k: [("Petrol", "CL=F", 1, "sattığı ürün"), ("ABD doğalgazı", "NG=F", 1, "sattığı ürün")] for k in ("XOM", "CVX", "COP", "OXY", "EOG")},
    **{k: [("Petrol", "CL=F", -1, "yakıt en büyük giderlerden biri"), ("Yolcu talebi", None, 1, "bilet gelirini belirler")] for k in ("DAL", "UAL", "AAL", "LUV")},
    **{k: [("Bitcoin", "BTC-USD", 1, "işi kripto piyasasına bağlı")] for k in ("COIN", "MSTR", "MARA", "RIOT", "HOOD")}, **{k: [("Altın", "GC=F", 1, "sattığı ürün altın")] for k in ("NEM", "GOLD", "AEM", "B")},
    **{k: [("Faiz ve kredi talebi", "^TNX", 0, "yüksek faiz geliri artırır ama kredi talebini azaltır"), ("Ödenmeyen krediler", None, -1, "kârdan yer")] for k in ("JPM", "BAC", "WFC", "C", "GS", "MS")},
    "TSLA": [("Elektrikli araç satışı", None, 1, "gelirinin çoğu araç"), ("Çinli rakipler", None, -1, "fiyatı aşağı çeker"), _ABD_FAIZ], "F": [("Araç satışı", None, 1, "gelirinin çoğu araç"), ("Taşıt kredisi faizi", "^TNX", -1, "alıcının taksitini belirler")], "GM": [("Araç satışı", None, 1, "gelirinin çoğu araç"), ("Taşıt kredisi faizi", "^TNX", -1, "alıcının taksitini belirler")],
}
OZEL_AD = ("Merkez Bankası", "Çin", "Avrupa", "Rusya", "ABD", "SGK", "ÖTV", "5G", "Türk Altın", "Şişecam", "Coca-Cola", "Tüpraş", "Ford", "Yapı Kredi", "Akbank", "Enerjisa", "Çimsa", "Bitcoin")      # cümle içinde küçük harfe çevrilmez
ABD_SEKTOR = {
    "Technology": [("Kurumsal teknoloji harcaması", None, 1, "satışını belirler"), _ABD_FAIZ], "Communication Services": [("Reklam ve abonelik geliri", None, 1, "gelirinin çoğu buradan"), _ABD_FAIZ], "Consumer Cyclical": [("Tüketici harcaması", None, 1, "satışını belirler"), ("Gümrük vergileri", None, -1, "ithal ürünü pahalılaştırır")],
    "Consumer Defensive": [("Hammadde ve nakliye gideri", None, -1, "kâr payını daraltır"), ("Dolar endeksi", "DX-Y.NYB", -1, "güçlü dolar yurt dışı gelirini küçültür")], "Healthcare": [("İlaç onayları ve patent süreleri", None, 0, "yeni ürün kazandırır, biten patent kaybettirir"), ("ABD'nin ilaç fiyatı kuralları", None, -1, "satış fiyatını sınırlar")],
    "Financial Services": [("Faiz", "^TNX", 0, "geliri artırır ama kredi talebini azaltır")], "Industrials": [("Yeni siparişler", None, 1, "gelecek yılların geliridir"), ("Gümrük vergileri", None, -1, "parça maliyetini artırır")], "Energy": [("Petrol", "CL=F", 1, "geliri petrol fiyatına bağlı")],
    "Utilities": [("ABD 10 yıllık faizi", "^TNX", -1, "borçla yatırım yapar; temettüsü tahville yarışır")], "Basic Materials": [("Hammadde fiyatları", None, 1, "sattığı ürünün fiyatı")], "Real Estate": [("ABD 10 yıllık faizi", "^TNX", -1, "faiz inince gayrimenkul değerlenir")],
}


ABD |= {"PLTR": ABD_SEKTOR["Technology"], "SHOP": ABD_SEKTOR["Technology"], "PYPL": ABD_SEKTOR["Financial Services"], "UBER": [("Yolculuk ve yemek siparişi", None, 1, "gelirini belirler"), ("Sürücü ücretleri ve kuralları", None, -1, "en büyük gideri")]}


def etkenler(sembol: str, kol: str | None = None) -> list[tuple]:
    """Hissenin etkenleri. kol: BIST'te Yahoo iş kolu, ABD'de Yahoo sektörü. Bilinmiyorsa boş: uydurma etken yazılmaz."""
    if not sembol.endswith(".IS"):
        return ABD.get(sembol) or ABD_SEKTOR.get(kol or "", [])
    kod = sembol.removesuffix(".IS")
    if kod in HISSE:
        return HISSE[kod]
    if kod in ("AKBNK", "GARAN", "YKBNK", "HALKB", "VAKBN"):
        return _BANKA
    return next((l for s, l in KOL if s.lower() in (kol or "").lower()), [])


def kodlar(sembol: str, kol: str | None = None) -> list[str]:
    """Gereken fiyat serileri (Yahoo kodları)."""
    out = []
    for _, t, _, _ in etkenler(sembol, kol):
        out += ["HO=F", "BZ=F"] if t == MARJ else [t] if t and t != FAIZ else []
    return list(dict.fromkeys(out))


def _seri(c: pd.Series) -> pd.Series:
    c = c.dropna().astype(float)
    ix = pd.DatetimeIndex(c.index)
    c.index = (ix.tz_localize(None) if ix.tz is not None else ix).normalize()
    return c[~c.index.duplicated(keep="last")].sort_index()


def seri(t: str, oku: Callable[[str], pd.Series | None]) -> pd.Series | None:
    """Etkenin kapanışları. Rafineri marjı iki seriden kurulur (dolar/varil). Bir aydan kısa seri kullanılmaz."""
    if t == MARJ:
        d, p = seri("HO=F", oku), seri("BZ=F", oku)
        if d is None or p is None:
            return None
        x = pd.concat([d * 42, p], axis=1, join="inner").dropna()
        return x.iloc[:, 0] - x.iloc[:, 1] if len(x) else None
    c = oku(t)
    c = _seri(c) if c is not None and len(c) else None
    return c if c is not None and len(c) and (c.index[-1] - c.index[0]).days > AY else None


def iz(hisse: pd.Series, endeks: pd.Series | None, e: pd.Series, marj: bool = False) -> float | None:
    """Son iki yılda haftalık ilişki: hissenin endeksten ayrılan kısmı ile etken. Endeks düşülmezse bütün hisseler birbirine ve her şeye bağlı görünür."""
    w = lambda c: _seri(c).resample("W-FRI").last().dropna()
    h = np.log(w(hisse)).diff()
    if endeks is not None:
        h = h - np.log(w(endeks)).diff()
    g = w(e)
    x = pd.concat([h, g.diff() if marj else np.log(g.where(g > 0)).diff()], axis=1, join="inner").replace([np.inf, -np.inf], np.nan).dropna().tail(HAFTA)
    return float(x.iloc[:, 0].corr(x.iloc[:, 1])) if len(x) >= EN_AZ_HAFTA and x.iloc[:, 1].std() > 0 else None


def hesapla(sembol: str, kol: str | None, hisse: pd.Series, endeks: pd.Series | None, oku: Callable[[str], pd.Series | None]) -> list[dict]:
    """Satır satır etkenler: ad, kod, yon, neden, once, simdi, degisim (oran; marjda dolar), hal (lehine/aleyhine/yatay/None), iz (korelasyon ya da None)."""
    out = []
    for ad, t, yon, neden in etkenler(sembol, kol):
        q = dict(ad=ad, kod=t, yon=yon, neden=neden, once=None, simdi=None, degisim=None, hal=None, iz=None)
        try:
            c = seri(t, oku) if t and t != FAIZ else None
        except Exception:                                                        # fiyatı gelmeyen etken yalnız adı ve nedeniyle yazılır
            c = None
        if c is not None:
            m = t == MARJ
            son, bir = float(c.iloc[-1]), float(c.asof(c.index[-1] - pd.Timedelta(days=AY)))
            d = son - bir if m or t == "^TNX" else son / bir - 1
            q |= dict(once=bir, simdi=son, degisim=d, iz=iz(hisse, endeks, c, m or t == "^TNX"))
            esik = OYNADI_MARJ if m else .15 if t == "^TNX" else OYNADI
            if yon and t not in KUR:
                q["hal"] = "yatay" if abs(d) < esik else "lehine" if d * yon > 0 else "aleyhine"
        out.append(q)
    return out


def _yon_soz(yon: int) -> str:
    return "artması olumlu" if yon > 0 else "artması olumsuz" if yon < 0 else "iki yönlü"


def _degisim_soz(q: dict) -> str:
    if q["kod"] == MARJ:
        return f"son 1 ayda {f(round(q['once'], 1))} dolardan {f(round(q['simdi'], 1))} dolara (varil başına)"
    if q["kod"] == "^TNX":
        return f"son 1 ayda %{f(round(q['once'], 2))} düzeyinden %{f(round(q['simdi'], 2))} düzeyine"
    return f"son 1 ayda {y(q['degisim'], 1, True)}"


def faiz_soz(bugun: date | None = None) -> str:
    """Politika faizinin bugünkü hali ve sıradaki karar; tablo yoksa boş."""
    from bilanco import takvim
    p, b = takvim.politika_faizi(), bugun or date.today()
    if not p:
        return ""
    n = takvim.sonraki("ppk", b)
    m = f" Şu an %{f(p['oran'])}" + (f"; {p['tarih']:%d.%m.%Y} tarihinde %{f(p['onceki'])} iken {'indi' if p['oran'] < p['onceki'] else 'çıktı'}." if p["onceki"] is not None and p["onceki"] != p["oran"] else ".")
    return m + (f" Sıradaki karar {n:%d.%m.%Y}." if n else "")


def _iz_soz(q: dict) -> str:
    if q["iz"] is None:
        return ""
    if abs(q["iz"]) < IZ:
        return " Son iki yılda hissede belirgin izi görünmüyor."
    if not q["yon"]:
        return f" Son iki yılda hisse onunla {'aynı' if q['iz'] > 0 else 'ters'} yönde oynadı."
    return " Son iki yılda hissede izi görünüyor." if q["iz"] * q["yon"] > 0 else " Dikkat: son iki yılda hisse beklenenin tersine oynadı."


def satirlar(l: list[dict], beta: float | None = None, endeks: str | None = None) -> list[str]:
    """Kutunun maddeleri."""
    out = []
    for q in l:
        m = f"**{q['ad']}** ({_yon_soz(q['yon'])}): {q['neden']}."
        if q["kod"] == FAIZ:
            m += faiz_soz()
        elif q["degisim"] is not None:
            d = _degisim_soz(q)
            m += f" {d[0].upper() + d[1:]}" + {"lehine": ", şirketin **lehine**.", "aleyhine": ", şirketin **aleyhine**.", "yatay": ", fazla oynamadı."}.get(q["hal"], ".") + _iz_soz(q)
        out.append(m)
    if beta is not None and endeks and np.isfinite(beta) and beta > 0:
        out.append(f"**Borsanın geneli ({endeks}):** endeks %1 oynadığında hisse son bir yılda ortalama %{f(round(beta, 1))} oynadı.")
    return out


def ozet(l: list[dict]) -> str:
    """Karttaki tek satır."""
    if not l:
        return ""
    kucuk = lambda s: s if s.startswith(OZEL_AD) else ("i" if s[0] == "İ" else "ı" if s[0] == "I" else s[0].lower()) + s[1:]
    return "**Fiyatını etkileyenler:** " + ", ".join(kucuk(q["ad"]) + (f" (son ay {q['hal']})" if q["hal"] in ("lehine", "aleyhine") else "") for q in l) + ". Nedenleri aşağıda."


NOT = "Şirketin işinden gelen nedenlerdir; hissenin ne yapacağını söylemez. Ölçümde dış etkenler hissenin yönünü önceden haber vermedi. Yatırım tavsiyesi değildir."
