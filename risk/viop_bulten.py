"""Borsa İstanbul'un günlük VİOP bülteni: pay vadeli sözleşmelerin gerçek uzlaşma fiyatı, vadesi, büyüklüğü ve işlem miktarı.

Bülten akşam yayımlanır (gün başına bir dosya; hafta sonu ve tatilde yoktur). Fiyat, dosyanın tarihindeki gün sonu fiyatıdır; canlı değildir.
Kurallar: Borsa İstanbul VİOP Prosedürü, Ek B (Pay Vadeli İşlem Sözleşmeleri): standart sözleşme 100 pay, vade her ayın son iş günü, fiziki teslimat.
"""
from __future__ import annotations

import csv
import urllib.error
import urllib.request
from datetime import date, timedelta

ADRES = "https://www.borsaistanbul.com/data/vadeli/viop_{:%Y%m%d}.csv"
GERI = 10                                                                        # en çok kaç gün geriye bakılır (uzun bayram)
SUTUN = ("SOZLESME KODU", "PAZAR SEGMENTI", "SOZLESME TIPI", "DAYANAK VARLIK", "VADE TARIHI", "UZLASMA FIYATI", "ISLEM MIKTARI", "ISLEM HACMI", "AGIRLIKLI ORTALAMA FIYAT", "ACIK POZISYON", "TARIH")


# Hisse dışındaki vadeliler: {bültendeki önek: (ad, uygulamadaki sembol, sözleşme büyüklüğü, büyüklüğün birimi, fiyatın parası)}
# Büyüklükler 25.12.2026 bülteninde hacim / (miktar x ortalama fiyat) ile sınandı: gram altın 1, ons altın 1, ons gümüş 10, dolar 1.000, BIST 30 10
DIGER = {"XAUTRYM": ("Gram altın", "GRAM-ALTIN", 1, "gram", "TL"), "XAUUSD": ("Ons altın", "GC=F", 1, "ons", "dolar"), "XAGUSD": ("Ons gümüş", "SI=F", 10, "ons", "dolar"),
         "USDTRY": ("Dolar/TL", "USDTRY=X", 1000, "dolar", "TL"), "XU030": ("BIST 30", "XU030.IS", 10, "x endeks", "TL")}
DIGER_TIP = {"D_PM_FUT", "D_CR_FUT", "D_IX_FUT"}


def _s(x: str | None) -> float:
    try:
        return float(x or 0)
    except ValueError:
        return 0.0


def coz(metin: str) -> dict:
    """{"tarih": date, "pay": {"BIMAS": [{kod, vade, fiyat, miktar, acik, carpan}, ...vadeye göre]}, "diger": {"XAUTRYM": [...]}}. Tanınmayan dosyada ValueError."""
    r = list(csv.reader(metin.lstrip("\ufeff").splitlines(), delimiter=";"))
    bas = [q.strip() for q in r[0]] if r else []
    if set(SUTUN) - set(bas):
        raise ValueError("VİOP bülteninin sütunları değişmiş")
    pay: dict[str, list[dict]] = {}
    diger: dict[str, list[dict]] = {}
    gun = None
    for z in (dict(zip(bas, q)) for q in r[1:] if len(q) == len(bas)):
        onek = z["SOZLESME KODU"][2:-4]
        if z["SOZLESME TIPI"] in DIGER_TIP and onek in DIGER and _s(z["UZLASMA FIYATI"]) > 0:
            diger.setdefault(onek, []).append(dict(kod=z["SOZLESME KODU"], vade=date.fromisoformat(z["VADE TARIHI"]), fiyat=_s(z["UZLASMA FIYATI"]), miktar=int(_s(z["ISLEM MIKTARI"])), acik=int(_s(z["ACIK POZISYON"])), carpan=DIGER[onek][2]))
        if z["PAZAR SEGMENTI"] != "SSF" or z["SOZLESME TIPI"] != "D_EQ_FPD":         # yalnız fiziki teslimatlı pay vadeli
            continue
        fiyat, n, ort = _s(z["UZLASMA FIYATI"]), int(_s(z["ISLEM MIKTARI"])), _s(z["AGIRLIKLI ORTALAMA FIYAT"])
        if fiyat <= 0:
            continue
        gun = date.fromisoformat(z["TARIH"])
        # büyüklük dosyada yazmaz; hacim = miktar × fiyat × büyüklük. Bedelsiz sonrası 100'den farklı olabilir. İşlem yoksa bilinmez: None
        b = round(_s(z["ISLEM HACMI"]) / (n * ort)) if n and ort else None
        pay.setdefault(z["DAYANAK VARLIK"].split(".")[0], []).append(dict(kod=z["SOZLESME KODU"], vade=date.fromisoformat(z["VADE TARIHI"]), fiyat=fiyat, miktar=n, acik=int(_s(z["ACIK POZISYON"])), carpan=b))
    if not pay:
        raise ValueError("VİOP bülteninde pay vadeli satırı yok")
    sirala = lambda s: {k: sorted(l, key=lambda q: q["vade"]) for k, l in s.items()}
    return dict(tarih=gun, pay=sirala(pay), diger=sirala(diger))


def indir(gun: date, sure: float = 8) -> dict | None:
    """O günün bülteni; o gün bülten yoksa None. Bağlantı hatası yukarı çıkar."""
    try:
        with urllib.request.urlopen(urllib.request.Request(ADRES.format(gun), headers={"User-Agent": "Mozilla/5.0"}), timeout=sure) as y:
            return coz(y.read().decode("utf-8-sig"))
    except urllib.error.HTTPError as h:
        if h.code == 404:
            return None
        raise


def son(bugun: date, geri: int = GERI, al=indir) -> dict | None:
    """En yeni bülten."""
    for k in range(geri + 1):
        g = bugun - timedelta(days=k)
        if g.weekday() < 5 and (d := al(g)):
            return d
    return None
