"""Bankaların sermaye yeterliliği ve takipteki kredileri: Türkiye Bankalar Birliği'nin üç aylık "Banka Bilgileri, Seçilmiş Tablolar" dosyaları (kaynak gösterilerek kullanılabilir).

İş Yatırım'ın tablosunda bu iki bilgi yok. Dosyalar bilançodan bir iki ay sonra çıkar; hangi döneme ait olduğu her yerde yazılır. Konsolide (iştirakleriyle birlikte) tablo okunur,
bankanın orada satırı yoksa tek başına tablosu. Katılım bankaları (ALBRK) bu birliğin üyesi değildir. Elle: python -m bilanco.banka_oran
"""
from __future__ import annotations

import json
import re
import urllib.request
from datetime import date
from functools import lru_cache
from pathlib import Path

DOSYA = Path(__file__).resolve().parent.parent / "olcum" / "sonuclar" / "banka_oran.json"
KAYNAK, SITE = "Türkiye Bankalar Birliği", "https://www.tbb.org.tr"
SAYFA = SITE + "/istatistiki-raporlar/{yil}-{ay}-banka-bilgileri-secilmis-tablolar-{tur}"
TUR = {"konsolide": "konsolidekonsolidasyona-tabi", "solo": "konsolide-olmayansolo-banka"}
AY = {3: "mart", 6: "haziran", 9: "eylul", 12: "aralik"}
AY_AD = {3: "mart", 6: "haziran", 9: "eylül", 12: "aralık"}
BANKA = {"Türkiye Garanti Bankası": "GARAN", "Türkiye İş Bankası": "ISCTR", "Akbank": "AKBNK", "Yapı ve Kredi Bankası": "YKBNK", "Türkiye Halk Bankası": "HALKB", "Türkiye Vakıflar Bankası": "VAKBN", "QNB Bank": "QNBTR",
         "Enpara Bank": "ENPRA", "Şekerbank": "SKBNK", "ICBC Turkey Bank": "ICBCT", "Türkiye Kalkınma ve Yatırım Bankası": "KLNMA", "Türkiye Sınai Kalkınma Bankası": "TSKB"}
ALAN = ("syr", "tga", "tga_karsilik")
SINIR = dict(syr=(.05, 1.5), tga=(0.0, .4), tga_karsilik=(0.0, 1.5))                # dışındaki sayı okuma hatasıdır, yazılmaz


def _kod(ad: str) -> str | None:
    return next((k + ".IS" for a, k in BANKA.items() if str(ad).strip().startswith(a)), None)


def _satirlar(sayfa) -> dict[str, list]:
    return {k: sayfa.row_values(i) for i in range(sayfa.nrows) if (k := "SEKTÖR" if str(sayfa.cell_value(i, 0)).strip().startswith("Sektör") else _kod(sayfa.cell_value(i, 0)))}


def _sayi(v) -> float | None:
    return float(v) if isinstance(v, (int, float)) and v else None


def sermaye(kitap) -> dict[str, float]:
    """{sembol: sermaye yeterliliği (oran)}."""
    s = kitap.sheet_by_name("Sermaye Std. Oranı")
    if "Sermaye Yeterliliği" not in str(s.cell_value(4, 3)):
        raise ValueError("sermaye tablosunun sütunları değişmiş")
    return {k: v / 100 for k, r in _satirlar(s).items() if (v := _sayi(r[3]))}


def takip(kitap) -> dict[str, tuple[float, float | None]]:
    """{sembol: (takipteki / toplam kredi, takiptekine ayrılan karşılık)}. Toplam kredi: krediler, kiralama ve faktoring alacakları."""
    d, v = kitap.sheet_by_name("Donuk Alacak"), kitap.sheet_by_name("Varlıklar")
    bas = [str(q) for q in d.row_values(4)]
    son, kar = ([i for i, q in enumerate(bas) if q.strip().startswith(a)] for a in ("Dönem Sonu Bakiyesi", "Karşılık (-)"))
    kr = [i for i, q in enumerate(v.row_values(4)) if str(q).strip().startswith(("Krediler", "Kiralama İşlem", "Faktoring"))]
    if len(son) != 4 or len(kar) != 4 or len(kr) != 3:
        raise ValueError("takipteki kredi tablosunun sütunları değişmiş")
    ds, vs, out = _satirlar(d), _satirlar(v), {}
    for k, r in ds.items():
        uc, top, kredi = sum(_sayi(r[i]) or 0 for i in son[:3]), _sayi(r[son[3]]) or 0, sum(_sayi(vs[k][i]) or 0 for i in kr) if k in vs else 0
        if top and kredi and abs(uc - top) <= .01 * top + 2:                       # üç grubun toplamı genel toplamı tutmuyorsa satır okunmaz
            out[k] = (top / kredi, (_sayi(r[kar[3]]) or 0) / top)
    return out


def derle(donem: tuple[int, int], kitaplar: dict[str, tuple]) -> dict:
    """kitaplar: {"konsolide" / "solo": (mali bünye, aktifler)}. Konsolide önce gelir."""
    z: dict[str, dict] = {}
    for t in ("solo", "konsolide"):
        if t in kitaplar:
            for k, v in sermaye(kitaplar[t][0]).items():
                z.setdefault(k, {}).update(syr=v)
            for k, (a, b) in takip(kitaplar[t][1]).items():
                z.setdefault(k, {}).update(tga=a, tga_karsilik=b)
    z = {k: {a: round(v, 5) for a, v in o.items() if SINIR[a][0] <= v <= SINIR[a][1]} for k, o in z.items()}
    sek = z.pop("SEKTÖR", {})
    if len(z) < 8:
        raise ValueError(f"yalnız {len(z)} banka okunabildi")
    return dict(cekim=str(date.today()), kaynak=KAYNAK, donem=list(donem), sektor=sek, banka=dict(sorted(z.items())))


def _al(adres: str) -> bytes:
    return urllib.request.urlopen(urllib.request.Request(adres, headers={"User-Agent": "Mozilla/5.0"}), timeout=40).read()


def _dosyalar(html: str) -> tuple[str, str] | None:
    """Rapor sayfasındaki "Mali bünye" ve "Aktifler" dosyalarının adresleri."""
    l = [(h, re.sub(r"<[^>]+>|\s+", " ", a)) for h, a in re.findall(r'<a[^>]+href="(/download/[^"]+)"[^>]*>(.*?)</a>', html, re.S)]
    b = lambda ad: next((SITE + h for h, a in l if ad in a), None)
    m, a = b("Mali b"), b("Aktifler")
    return (m, a) if m and a else None


def cek(donem: tuple[int, int]) -> dict | None:
    """Dönemin dosyaları yayımlanmadıysa None."""
    import urllib.error

    import xlrd
    kit = {}
    for t, ek in TUR.items():
        try:
            d = _dosyalar(_al(SAYFA.format(yil=donem[0], ay=AY[donem[1]], tur=ek)).decode("utf-8", "ignore"))
        except urllib.error.HTTPError as h:
            if h.code != 404:
                raise
            d = None
        if d:
            kit[t] = tuple(xlrd.open_workbook(file_contents=_al(q)) for q in d)
    return derle(donem, kit) if kit else None


def tazele(bugun: date | None = None, gun: int = 7) -> str:
    """Yeni dönem çıktıysa dosyayı yeniler. Kaynağa haftada en çok bir kez sorulur; dönem bittikten 30 gün geçmeden hiç sorulmaz."""
    from bilanco.tablo import geri, son_ceyrek
    b, k = bugun or date.today(), oku()
    d = son_ceyrek(b)
    if (b - date(d[0] + (d[1] == 12), d[1] % 12 + 1, 1)).days < 30:
        d = geri(d)
    if k["banka"] and (tuple(k["donem"]) >= d or (b - date.fromisoformat(k.get("bakildi") or k["cekim"])).days < gun):
        return "güncel"
    for q in (d, geri(d)):
        if k["banka"] and tuple(k["donem"]) >= q:
            break
        y = cek(q)
        if y:
            _yaz(y)
            return f"{q[0]}-{q[1]:02d}, {len(y['banka'])} banka"
    if k["banka"]:
        _yaz({**k, "bakildi": str(b)})
    return "yeni dönem henüz yok"


def _yaz(d: dict) -> None:
    DOSYA.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def oku() -> dict:
    return _oku(DOSYA.stat().st_mtime_ns if DOSYA.exists() else 0)


@lru_cache(maxsize=2)
def _oku(surum: int) -> dict:
    return json.loads(DOSYA.read_text(encoding="utf-8")) if surum else dict(cekim=None, donem=None, sektor={}, banka={})


def al(sembol: str) -> dict:
    """{syr, tga, tga_karsilik}; bankanın verisi yoksa boş."""
    return oku()["banka"].get(sembol, {})


def donem_soz() -> str:
    d = oku()["donem"]
    return f"{AY_AD[d[1]]} {d[0]}" if d else ""


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    print(tazele(gun=0))
