"""Test evreni, dönem bölmesi ve maliyet varsayımları (tüm ölçümler buradan okur).

Hayatta kalan hisse yanlılığı: BIST listesi bugünkü büyük hisselerden seçildi. Geçmişte endeksten
çıkan ya da batan hisseler yok; bu, sonuçları olduğundan iyi gösterebilir. Raporlarda belirtilir.
"""
import pandas as pd

# Yaklaşık BIST30 (bugünkü büyük ve likit hisseler; resmi listeyle birebir aynı olmayabilir).
BIST = ["AKBNK", "ALARK", "ARCLK", "ASELS", "ASTOR", "BIMAS", "DOAS", "EKGYO", "ENKAI", "EREGL", "FROTO",
        "GARAN", "GUBRF", "HEKTS", "ISCTR", "KCHOL", "KONTR", "KRDMD", "MGROS", "OYAKC", "PETKM", "PGSUS",
        "SAHOL", "SASA", "SISE", "TAVHL", "TCELL", "THYAO", "TOASO", "TUPRS", "YKBNK"]
BIST = [s + ".IS" for s in BIST]
ABD = ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "JPM", "XOM", "JNJ", "KO"]
ENDEKS = {"BIST": "XU100.IS", "ABD": "^GSPC"}
EVREN = BIST + ABD


def endeks_of(sembol):
    return ENDEKS["BIST"] if sembol.endswith(".IS") else ENDEKS["ABD"]


BASLANGIC = "2017-01-01"          # göstergelerin ısınması için 1 yıl fazladan; ölçüm 2018'de başlar
OLCUM_BAS = pd.Timestamp("2018-01-01")
GELISTIRME_SON = pd.Timestamp("2023-12-31")   # kurallar ve eşikler bu döneme bakılarak seçilir
DOGRULAMA_SON = pd.Timestamp("2025-12-10")    # test görmemiş veri (Aşama 2 kararları burada doğrulanır)
SON_SINAV_BAS = pd.Timestamp("2025-12-11")    # son 12 ay: hiç dokunulmaz, sadece Aşama 3'ün en sonunda bir kez


def donem(t):
    t = pd.Timestamp(t)
    if t < OLCUM_BAS:
        return "isinma"
    if t <= GELISTIRME_SON:
        return "gelistirme"
    if t <= DOGRULAMA_SON:
        return "dogrulama"
    return "son_sinav"


# Maliyet: tek yön %0,10 komisyon + %0,05 kayma → gidiş-dönüş %0,30
KOMISYON = 0.0010
KAYMA = 0.0005
GIDIS_DONUS = 2 * (KOMISYON + KAYMA)
