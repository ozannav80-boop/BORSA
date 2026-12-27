"""Net aktif değer: holdingin elindeki şirketlerin bugünkü değeri, holdingin kendi fiyatıyla yan yana. Gayrimenkul şirketinde bunun yerini defterdeki net varlık tutar.

Pay oranları şirketin KENDİ belgesinden alınır, tahmin edilmez; belgesi olmayan holding için hesap yazılmaz.
SAHOL: şirketin her ay yayımladığı "Net Aktif Değer Tablosu" (halka açık olmayan şirketler ve net nakit dâhil). KCHOL: Aralık 2026 kurumsal sunumu ve 30.09.2026 finansal raporu; halka açık olmayanların
değeri orada yazmadığı için yalnız borsadaki payları toplanır. Elle: python -m bilanco.holding
"""
from __future__ import annotations

import io
import json
import re
import urllib.request
import zipfile
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from xml.etree import ElementTree

DOSYA = Path(__file__).resolve().parent.parent / "olcum" / "sonuclar" / "holding_nad.json"
SAHOL_ADRES = "https://yatirimciiliskileri.sabanci.com/tr/images/pdf/sabanci_holding_nad.xlsx"
SAHOL_AD = {"Akbank": "AKBNK", "Enerjisa Enerji": "ENJSA", "Aksigorta": "AKGRT", "Agesa": "AGESA", "Çimsa": "CIMSA", "Brisa": "BRISA", "Kordsa": "KORDS", "Teknosa": "TKNSA", "Akçansa": "AKCNS", "Carrefoursa": "CRFSA"}
# Yeni sunum ya da rapor çıkınca elle güncellenir. Tüpraş ve Yapı Kredi: sunumda "NAD hesabında dikkate alınan pay". Aygaz sunumdan (yuvarlak), ötekiler rapordaki etkin ortaklık oranı.
KOC = dict(tarih="2026-09-30", kaynak="Koç Holding Aralık 2026 sunumu ve 30.09.2026 finansal raporu", pay={"TUPRS": .394, "YKBNK": .548, "FROTO": .3932, "ARCLK": .4853, "TOASO": .3762, "TTRAK": .375, "OTKAR": .476, "AYGAZ": .41})


def _tablo(ham: bytes) -> list[list]:
    """xlsx'in ilk sayfası, ek kütüphane olmadan: satır satır hücre değerleri."""
    n = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    with zipfile.ZipFile(io.BytesIO(ham)) as z:
        if sum(q.file_size for q in z.infolist()) > 50_000_000:
            raise ValueError("dosya beklenenden büyük")
        ort = ["".join(t.text or "" for t in si.iter(n + "t")) for si in ElementTree.fromstring(z.read("xl/sharedStrings.xml")).iter(n + "si")]
        sayfa = ElementTree.fromstring(z.read("xl/worksheets/sheet1.xml"))
    out = []
    for r in sayfa.iter(n + "row"):
        h: dict[str, object] = {}
        for c in r.iter(n + "c"):
            v = c.find(n + "v")
            if v is not None and v.text:
                h[re.match(r"[A-Z]+", c.get("r")).group()] = ort[int(v.text)] if c.get("t") == "s" else float(v.text) if c.get("t") in (None, "n") else v.text
        out.append([h.get(k) for k in "ABCDEFGHI"])
    return out


def sahol_coz(satir: list[list]) -> dict:
    """Sabancı tablosu -> {tarih, pay, diger, nakit} (milyon dolar). Toplamlar tutmuyorsa ValueError."""
    ad = lambda r: str(r[2] or "").strip()
    bul = lambda a: next((r for r in satir if ad(r).startswith(a)), None)
    tarih = next(r[7] for r in satir[:4] if isinstance(r[7], float) and r[7] > 40000)
    i = next(n for n, r in enumerate(satir) if ad(r).startswith("Halka Açık Şirketler Toplamı"))
    pay, top = {}, 0.0
    for r in satir[:i]:
        if isinstance(r[4], float) and isinstance(r[7], float) and 0 < r[4] <= 1:
            if ad(r) not in SAHOL_AD:
                raise ValueError(f"tanınmayan iştirak: {ad(r)}")
            pay[SAHOL_AD[ad(r)]] = round(r[4], 5)
            top += r[7]
    diger, nakit, nad = (bul(a)[7] for a in ("Halka Açık Olmayan Şirketler Toplamı", "Sabancı Holding Net Nakit", "Sabancı Holding Net Aktif Değeri"))
    if abs(top + diger + nakit - nad) > .005 * nad or len(pay) < 5:
        raise ValueError("Sabancı tablosunun toplamları tutmuyor")
    return dict(tarih=str(date(1899, 12, 30) + timedelta(days=int(tarih))), kaynak="Sabancı Holding Net Aktif Değer Tablosu", pay=pay, diger=round(diger, 1), nakit=round(nakit, 1), nad=round(nad, 1))


def tazele(gun: int = 7) -> str:
    k = oku()
    if k.get("cekim") and (date.today() - date.fromisoformat(k["cekim"])).days < gun:
        return "güncel"
    d = sahol_coz(_tablo(urllib.request.urlopen(urllib.request.Request(SAHOL_ADRES, headers={"User-Agent": "Mozilla/5.0"}), timeout=40).read()))
    DOSYA.write_text(json.dumps(dict(cekim=str(date.today()), SAHOL=d), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return f"SAHOL {d['tarih']}"


def oku() -> dict:
    return _oku(DOSYA.stat().st_mtime_ns if DOSYA.exists() else 0)


@lru_cache(maxsize=2)
def _oku(surum: int) -> dict:
    return json.loads(DOSYA.read_text(encoding="utf-8")) if surum else {}


def var_mi(sembol: str) -> bool:
    return sembol == "KCHOL.IS" or sembol == "SAHOL.IS" and "SAHOL" in oku()


def hesap(sembol: str, piyasa: float | None, degerler: dict[str, float | None], kur: float | None) -> dict | None:
    """piyasa: holdingin kendi değeri (TL). degerler: {"AKBNK.IS": piyasa değeri}. kur: dolar/TL. Bir iştirakin değeri yoksa hesap yazılmaz: eksik toplam ucuz ya da pahalı gösterir.
    Dönüş: pay [(kod, oran, tutar)], borsa, diger, nakit, nad, oran (piyasa / nad), tam (halka açık olmayanlar ve nakit dâhil mi)."""
    if not var_mi(sembol) or not piyasa:
        return None
    k = KOC if sembol == "KCHOL.IS" else oku()["SAHOL"]
    l = [(kod, o, degerler.get(kod + ".IS")) for kod, o in k["pay"].items()]
    tam = "diger" in k
    if any(not v for _, _, v in l) or tam and not kur:
        return None
    p = sorted(((kod, o, o * v) for kod, o, v in l), key=lambda q: -q[2])
    borsa = sum(q[2] for q in p)
    diger, nakit = (k["diger"] * 1e6 * kur, k["nakit"] * 1e6 * kur) if tam else (None, None)
    nad = borsa + (diger or 0) + (nakit or 0)
    return dict(tarih=k["tarih"], kaynak=k["kaynak"], pay=p, borsa=borsa, diger=diger, nakit=nakit, nad=nad, oran=piyasa / nad, tam=tam, piyasa=piyasa)


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    print(tazele(gun=0))
