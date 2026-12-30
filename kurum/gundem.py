"""Hissenin önündeki günler: bilanço, temettü ve piyasayı oynatan genel günler (bilanco/takvim.py). Tarih üretmez; kaynağın tahmini olan gün öyle yazılır. Karar değiştirmez (28.12.2026, kullanıcı isteği)."""
from __future__ import annotations

from datetime import date, timedelta

from bilanco import takvim
from kurum.bicim import f, y

YAKIN_GUN, GUN, OZEL_GUN, EN_COK = 7, 45, 100, 5
NOT = "Bu günlerde fiyat boşlukla açılabilir; stop yazdığın fiyattan çalışmayabilir."


def yerli(sembol: str) -> bool:
    """Türkiye'nin takvimi ilgilendirir mi? BIST, gram altın ve TL kurları."""
    return sembol.endswith(".IS") or sembol.startswith("GRAM-") or "TRY" in sembol


def surpriz_soz(b: float, g: float) -> str:
    """Beklenen ve açıklanan hisse başı kâr -> söz. Beklenti sıfıra yakın ya da eksiyse yüzde yazılmaz: anlamsız büyür."""
    if b <= 0 or g <= 0:
        return "beklentiden iyi" if g > b else "beklentiden kötü" if g < b else "beklenti kadar"
    q = g / b - 1
    return "beklentiye yakın" if abs(q) < .05 else f"beklentinin {'iki katından çok üstünde' if q > 1 else y(abs(q), 0) + (' üstünde' if q > 0 else ' altında')}"


def olaylar(sembol: str, bugun: date, bilanco: date | None = None, temettu: date | None = None) -> list[dict]:
    """Özet için yalnız GÜN: bilançonun kendisi ve beklentiye göre sonucu Temel'dedir (26.12.2026, kullanıcı: ilk sayfada bilanço kalksın)."""
    genel = [q for q in takvim.olaylar(bugun, GUN, abd=not yerli(sembol)) if q["tur"] != "tatil" or sembol.endswith(".IS")]
    l, son_gun = [], bugun + timedelta(days=OZEL_GUN)
    if bilanco and bugun <= bilanco <= son_gun:
        l.append(dict(tarih=bilanco, ad="Bilanço günü", saat=None, kesin=False, tur="bilanco", neden="hissenin en sert oynadığı günlerdendir"))
    if temettu and bugun <= temettu <= son_gun:
        l.append(dict(tarih=temettu, ad="Temettü günü", saat=None, kesin=False, tur="temettu", neden="o sabah fiyat ödenen temettü kadar düşük açılır; bu bir kayıp değildir"))
    return sorted(l + genel[:EN_COK - len(l)], key=lambda q: (q["tarih"], q["ad"]))      # hissenin kendi günü kalabalıkta kaybolmaz


def satirlar(l: list[dict], bugun: date) -> list[str]:
    zaman = lambda t: (z := takvim.ne_zaman(t, bugun).replace(" gün sonra)", " gün)"))[0].upper() + z[1:]
    gordu = set()                                                                # aynı açıklama iki güne iki kez yazılmaz (ocak ve şubat enflasyonu)
    ne = lambda q: "" if q["neden"] in gordu or gordu.add(q["neden"]) else f" {q['neden'][0].upper() + q['neden'][1:]}."
    return [f"**{zaman(q['tarih'])}:** {q['ad']}" + (f", saat {q['saat']}" if q["saat"] and q["saat"][0].isdigit() else ", akşam" if q["saat"] else "")
            + ("" if q["kesin"] else " (tahminî)") + "." + ne(q) for q in l]


def yakin(l: list[dict], bugun: date) -> str:
    """Karttaki tek satır: yalnız bir hafta içindeki KENDİ günleri (bilanço, temettü). Genel günler aşağıdaki kutuda ve ana sayfada; kartta yinelenmez (29.12.2026, kullanıcı isteği: tekrar azalsın)."""
    q = [z for z in l if z["tur"] in ("bilanco", "temettu") and (z["tarih"] - bugun).days <= YAKIN_GUN]
    if not q:
        return ""
    return "**Yaklaşan gün:** " + "; ".join(f"{takvim.ne_zaman(z['tarih'], bugun).split(' (')[0]}: {z['ad']}" + ("" if z["kesin"] else ", tahminî") for z in q) + "."


def serit(bugun: date, n: int = 3) -> str:
    """Ana sayfadaki tek satır."""
    l = takvim.olaylar(bugun, GUN)[:n]
    return " · ".join(f"**{takvim.ne_zaman(q['tarih'], bugun)}** {q['ad']}" + ("" if q["kesin"] else " (tahminî)") for q in l)


def beklenti_tablosu(b: list[dict]) -> list[dict]:
    """Son açıklamalar, yeniden eskiye. b: temel_veri'nin bilanco listesi."""
    return [{"Açıklandı": f"{date.fromisoformat(z['tarih'][:10]):%d.%m.%Y}", "Beklenen": f(round(z["beklenen"], 2)), "Gelen": f(round(z["gerceklesen"], 2)), "Sonuç": surpriz_soz(z["beklenen"], z["gerceklesen"])}
            for z in reversed(b[-5:]) if z.get("beklenen") is not None and z.get("gerceklesen") is not None]
