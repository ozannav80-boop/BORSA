"""Bugünün iki kilit fiyatı ve düne göre ne değiştiği. Yeni fiyat ya da karar ÜRETMEZ: yorumdaki ve grafikteki yukarı/aşağı fiyatların aynısını öne çıkarır.

Neden: harita her yanda beş bölge gösteriyor, okuyan hangisinin önemli olduğunu seçemiyordu; izlenen fiyat günden güne değişince de nedeni yazmıyordu
(22.12.2026 ölçümü: fiyatın az oynadığı günlerin %12'sinde izlenen fiyat bir günlük olağan hareketten fazla değişiyor).
"""
from __future__ import annotations

from kurum import cumle, pazar
from kurum.bicim import direncler, f, y

_NEDEN = {"gecildi": "kapanış {e} seviyesinin {y} geçti.", "yaklasti": "fiyat {e} yerine çok yaklaştı, bu yüzden bir sonraki yere bakılıyor.",
          "araya": "araya daha yakın bir yer girdi.", "duruyor": "{e} haritada duruyor ama öne çıkan yer değişti.", "kalmadi": "yeni günün mumuyla {e} ayrı bir bölge olmaktan çıktı; kapanış orayı geçmedi."}
ASAGI = {"ilk_uyari": "altında günlük kapanış ilk uyarıdır", "destek_kaybi": "altında günlük kapanışta risk artar", "bozulma": "altında günlük kapanışta tablo bozulur"}

KISA = {"ilk_uyari": "ilk uyarı", "destek_kaybi": "risk artar", "bozulma": "tablo bozulur"}


def sirada(d: dict, fy: float) -> str:
    """Aşağıdaki ilk fiyattan sonra nereye bakılır. Arada tutunacak yer yoksa uzaktaki eski seviye "sıradaki yer" diye yazılmaz (MAVI 25.12.2026: 24,80 altında "sıradaki yer 14,86", %40 aşağıda)."""
    if d["hedef"] is None:
        return "; altında kayıtlı destek yok."
    return f"; altında yakın destek yok, kayıtlı ilk yer {f(d['hedef'])} ({y(d['hedef'] / fy - 1, 0, True)})." if d["bosluk"] else f"; sıradaki yer {f(d['hedef'])}."


@pazar.metin
@cumle.dogrula
def satirlar(a: dict) -> list[str]:
    """[yukarı, aşağı] — ikisi de her zaman yazılır; fiyat yoksa yok denir."""
    pazar.ayarla(a)
    if not a["gecerli"]:
        return []
    k, fy = a["anlam"]["kilit"], a["fiyat"]
    u, d = k["ust"], k["alt"]
    ust = f"**Yukarıda {f(u['fiyat'])}** ({y(u['fiyat'] / fy - 1, 1, True)}) üstünde günlük kapanış → " + (f"{f(u['hedef'])}{', arada ' + direncler(u['aralar']) + ' var' if u['aralar'] else ''}{'; ' + f(u['hedef']) + ' direnç değil, uzaklık hesabıdır' if u['hesap'] else ''}." if u["hedef"] is not None else "üstte kayıtlı engel kalmaz.") if u else "**Yukarıda** kayıtlı bir direnç yok."
    alt = f"**Aşağıda {f(d['fiyat'])}** ({y(d['fiyat'] / fy - 1, 1, True)}) altında günlük kapanış: {KISA[d['rol']]}" + (sirada(d, fy) if d["hedef"] is None or d["bosluk"] else f" → {f(d['hedef'])}.") if d else "**Aşağıda** kayıtlı bir destek yok."
    return [ust, alt]


def degisim(a: dict, dun: dict | None) -> list[dict]:
    """Dünkü analizle farklar: [{ne, eski, yeni, neden}]. neden: anlam.kilit_neden kodu."""
    if not dun or not a["gecerli"] or not dun["gecerli"]:
        return []
    out, at = [], a["okuma"]["atr"]
    if a["karar"]["karar"] != dun["karar"]["karar"]:
        out.append(dict(ne="karar", eski=dun["karar"]["etiket"], yeni=a["karar"]["etiket"], neden=a["karar"]["neden"]))
    for ne, yon in (("ust", 1), ("alt", -1)):
        e, n = dun["anlam"]["kilit"][ne], a["anlam"]["kilit"][ne]
        if not e or (n and not a["anlam"]["kilit_oynadi"](e["fiyat"], n["fiyat"], at)):
            continue
        out.append(dict(ne=ne, eski=e["fiyat"], yeni=n and n["fiyat"], neden=a["anlam"]["kilit_neden"](a, e["fiyat"], yon, n and n["fiyat"])))
    return out


@pazar.metin
@cumle.dogrula
def dunden(a: dict, dun: dict | None) -> str:
    """Tek paragraf; hiçbir şey değişmediyse kısa bir onay."""
    pazar.ayarla(a)
    if not dun or not a["gecerli"] or not dun["gecerli"]:
        return ""
    d, m = degisim(a, dun), []
    for q in d:
        if q["ne"] == "karar":
            m.append(f"Karar {q['eski']} idi, {q['yeni']} oldu: {q['neden']}." if q["eski"] != q["yeni"] else f"Karar sözü aynı ama nedeni değişti: {q['neden']}.")
            continue
        ad = "Yukarıdaki" if q["ne"] == "ust" else "Aşağıdaki"
        yeni = f"artık {f(q['yeni'])}" if q["yeni"] is not None else "yerine kayıtlı bir yer yok"
        m.append(f"{ad} fiyat dün {f(q['eski'])} idi, {yeni}: " + _NEDEN[q["neden"]].format(e=f(q["eski"]), y="üstüne" if q["ne"] == "ust" else "altına"))
    return "**Düne göre:** " + (" ".join(m) if m else "karar ve iki kilit fiyat değişmedi.")


def dunku(a: dict, gunluk, endeks, puanlar: dict, **k) -> dict | None:
    """Aynı motorla bir önceki kapanışın analizi. Kayıt tutulmaz; her açılışta aynı sonuç çıkar."""
    from datetime import datetime, time, timedelta

    import pandas as pd

    from kurum import motor
    if not a["gecerli"] or gunluk is None:
        return None
    ix = pd.DatetimeIndex(gunluk.index)
    g = gunluk[(ix.tz_localize(None) if ix.tz is not None else ix).normalize() < a["tarih"]]
    if not len(g):
        return None
    try:
        d = motor.analiz(g, endeks, None, puanlar, a["sembol"], simdi=datetime.combine(pd.Timestamp(g.index[-1]).date() + timedelta(days=1), time(23, 0)), bist=a["pazar"] == "bist", **k)
    finally:
        pazar.ayarla(a)
    return d
