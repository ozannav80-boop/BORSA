"""Piyasayı oynatan günler: Merkez Bankası faiz kararı, enflasyon, Fed kararı, resmî tatiller; ayrıca politika faizinin geçmişi. Streamlit'siz.

Tarihler resmî sayfalardan okunur (TCMB takvimi, TÜİK ulusal veri yayımlama takvimi, Fed). TÜİK yeni yılı geç yayımlıyor: o zamana kadar enflasyon günü kuralla bulunur (ayın 3'ü, hafta sonu ya da resmî
tatilse sonraki iş günü) ve TAHMİNÎ yazılır. Bilinmeyen tarih uydurulmaz: dinî bayramlar burada yoktur.
python -m bilanco.takvim   dosyayı yeniler (olcum/sonuclar/takvim.json).
"""
from __future__ import annotations

import json
import re
import sys
import urllib.request
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

DOSYA = Path(__file__).resolve().parent.parent / "olcum" / "sonuclar" / "takvim.json"
_TCMB = "https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB+TR/Main+Menu/"
ADRES = dict(ppk=_TCMB + "Duyurular/Takvim", faiz=_TCMB + "Temel+Faaliyetler/Para+Politikasi/Merkez+Bankasi+Faiz+Oranlari/1+Hafta+Repo",
             fed="https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm", tufe="https://www.tuik.gov.tr/Kurumsal/GetYillikHaberBulteniListesi?yil={yil}")
AY = ("Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık")
GUN = ("Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar")
_FED_AY = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
TATIL = {(1, 1): "yılbaşı", (4, 23): "23 Nisan", (5, 1): "1 Mayıs", (5, 19): "19 Mayıs", (7, 15): "15 Temmuz", (8, 30): "30 Ağustos", (10, 29): "29 Ekim"}      # 2429 sayılı Kanun


# ---------- resmî sayfaları çözme ----------
def _duz(h: str) -> str:
    import html
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def coz_ppk(h: str) -> list[str]:
    """TCMB takviminde her satırın ilk hücresi: Para Politikası Kurulu kararının günü."""
    out = []
    for tr in re.findall(r"<tr\b.*?</tr>", h, re.S | re.I):
        td = re.findall(r"<td\b[^>]*>(.*?)</td>", tr, re.S | re.I)
        m = re.fullmatch(r"(\d{1,2}) (\w+) (20\d\d)", _duz(td[0])) if td else None
        if m and m[2] in AY:
            out.append(str(date(int(m[3]), AY.index(m[2]) + 1, int(m[1]))))
    return sorted(set(out))


def coz_faiz(h: str) -> list[list]:
    """[[yürürlük günü, %]]: bir haftalık repo (politika) faizi."""
    out = [[f"{y}-{a}-{g}", float(v.replace(",", "."))] for g, a, y, v in re.findall(r"(\d\d)\.(\d\d)\.(20\d\d)\s+-\s+(\d{1,3}[.,]\d{1,2})", _duz(h))]
    return sorted(out)


def coz_fed(h: str) -> list[str]:
    """Fed'in karar günleri (toplantının son günü). Karar alınmayan strateji toplantısı sayılmaz."""
    t, out = _duz(h), []
    for m in re.finditer(r"(20\d\d) FOMC Meetings(.*?)(?=20\d\d FOMC Meetings|Last Update|$)", t):
        for q in re.finditer(rf"({'|'.join(_FED_AY)})(?:/({'|'.join(_FED_AY)}))? (\d{{1,2}})-(\d{{1,2}})\*?(?= ?(.{{0,24}}))", m[2]):
            if not q[5].startswith("Monetary Policy Strat") and "scheduled for" not in m[2][max(0, q.start() - 40):q.start()]:
                out.append(str(date(int(m[1]), _FED_AY.index(q[2] or q[1]) + 1, int(q[4]))))
    return sorted(set(out))


def coz_tufe(d: dict) -> list[list[str]]:
    """[[gün, dönem]]: TÜİK'in tüketici fiyat endeksi bültenleri."""
    return sorted([z["gTarih"][:10], z["donemi"]] for l in d.values() if isinstance(l, list) for z in l if (z.get("adi") or "").startswith("Tüketici Fiyat Endeksi (TÜFE)") and z.get("sorumluKisaAd") == "TÜİK")


def _al(u: str) -> str:
    return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=40).read().decode("utf-8-sig", "ignore")


def tazele(bugun: date | None = None, al=_al) -> str:
    """Her kaynak ayrı denenir. Gelmeyen, boş ya da eskisinden eksik kaynakta eldeki tarihler durur."""
    b, d, gelen = bugun or date.today(), dict(oku()), []
    son = max(b.year, (b + timedelta(days=60)).year)

    def tufe():
        out = []
        for y in range(b.year, son + 1):
            out += coz_tufe(json.loads(al(ADRES["tufe"].format(yil=y))))
        return out
    for k, is_ in (("ppk", lambda: coz_ppk(al(ADRES["ppk"]))), ("faiz", lambda: coz_faiz(al(ADRES["faiz"]))), ("fed", lambda: coz_fed(al(ADRES["fed"]))), ("tufe", tufe)):
        try:
            yeni = is_()
        except Exception:
            continue
        gun = lambda q: q if isinstance(q, str) else q[0]
        eski = d.get(k) or []
        if yeni and (k != "faiz" or len(yeni) >= len(eski)) and (k == "faiz" or sum(gun(q) >= str(b) for q in yeni) or not any(gun(q) >= str(b) for q in eski)):
            d[k] = [q for q in yeni if k == "faiz" or gun(q) >= str(b - timedelta(days=60))]
            gelen.append(k)
    if gelen:
        d |= dict(cekim=str(b), kaynak="TCMB, TÜİK, Fed")
        DOSYA.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return "yenilendi: " + ", ".join(gelen) if gelen else "kaynaklar yanıt vermedi, eskisi duruyor"


# ---------- okuma ----------
def oku() -> dict:
    return _oku(DOSYA.stat().st_mtime_ns if DOSYA.exists() else 0)


@lru_cache(maxsize=1)
def _oku(s: int) -> dict:
    return json.loads(DOSYA.read_text(encoding="utf-8")) if s else {}


def tatil(g: date) -> str | None:
    return TATIL.get((g.month, g.day))


def is_gunu(g: date) -> date:
    while g.weekday() > 4 or tatil(g):
        g += timedelta(days=1)
    return g


def politika_faizi() -> dict | None:
    """{oran, tarih, onceki}: son politika faizi, yürürlük günü ve ondan önceki oran."""
    f = oku().get("faiz") or []
    return dict(oran=f[-1][1], tarih=date.fromisoformat(f[-1][0]), onceki=f[-2][1] if len(f) > 1 else None) if f else None


def sonraki(k: str, bugun: date) -> date | None:
    """Sıradaki resmî karar günü (ppk ya da fed)."""
    return next((date.fromisoformat(q) for q in sorted(oku().get(k) or []) if q >= str(bugun)), None)


def _tufe(bugun: date, son: date) -> list[dict]:
    resmi = {q[1]: date.fromisoformat(q[0]) for q in oku().get("tufe") or []}
    out, y, a = [], bugun.year, bugun.month
    while date(y, a, 1) <= son:
        dy, da = (y - 1, 12) if a == 1 else (y, a - 1)                           # ayın başında bir önceki ayın enflasyonu açıklanır
        ad = f"{AY[da - 1]} {dy}"
        out.append(dict(tarih=resmi.get(ad) or is_gunu(date(y, a, 3)), ad=f"{AY[da - 1]} ayı enflasyonu", saat="10.00", kesin=ad in resmi, tur="tufe", neden="faiz beklentisini değiştirir, bütün borsayı oynatabilir"))
        y, a = (y + 1, 1) if a == 12 else (y, a + 1)
    return out


def olaylar(bugun: date, gun: int = 45, abd: bool = False) -> list[dict]:
    """Yaklaşan genel günler, yakından uzağa: {tarih, ad, saat, kesin, tur, neden}. abd: ABD varlıkları için yalnız Fed."""
    son = bugun + timedelta(days=gun)
    out = [dict(tarih=date.fromisoformat(q), ad="ABD Merkez Bankası (Fed) faiz kararı", saat="akşam", kesin=True, tur="fed", neden="dünya borsalarını, altını ve doları oynatır") for q in oku().get("fed") or []]
    if not abd:
        out += [dict(tarih=date.fromisoformat(q), ad="Merkez Bankası faiz kararı", saat="14.00", kesin=True, tur="ppk", neden="en çok bankaları ve borçlu şirketleri oynatır") for q in oku().get("ppk") or []]
        out += _tufe(bugun, son)
        for i in range(gun + 1):
            g = bugun + timedelta(days=i)
            if tatil(g) and g.weekday() < 5:
                out.append(dict(tarih=g, ad=f"Borsa İstanbul kapalı ({tatil(g)})", saat=None, kesin=True, tur="tatil", neden="o gün alım satım yapılamaz"))
    return sorted((q for q in out if bugun <= q["tarih"] <= son), key=lambda q: (q["tarih"], q["ad"]))


def ne_zaman(g: date, bugun: date) -> str:
    """"bugün", "yarın" ya da "4 Ocak Pazartesi (7 gün sonra)"."""
    n = (g - bugun).days
    return "bugün" if n == 0 else "yarın" if n == 1 else f"{g.day} {AY[g.month - 1]} {GUN[g.weekday()]} ({n} gün sonra)"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(tazele())
    for q in olaylar(date.today(), 120):
        print(q["tarih"], q["ad"], "" if q["kesin"] else "(tahminî)")
    print(politika_faizi())
