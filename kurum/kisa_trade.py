"""Alış tarafındakiler: fiyatı yakın desteğinin hemen üstünde duran hisseler (27.12.2026, kullanıcı: "trade benim için destekten alıp dirençte satmak").

Hisse kartındaki "Kısa trade aralığı"nın listesidir: aralık a["anlam"]["aralik"]. Karar, plan ya da puan ÜRETMEZ; UZAK DUR denen hissede de yazar ama öyle olduğunu söyler.
Destekten alım geçmiş ölçümde kazandırmadı (olcum/aralik_testi.py, RAPOR_54): izleme listesidir, alım listesi değildir.
"""
from __future__ import annotations

from kurum import pazar
from kurum.bicim import f, y

ALAN = {"a0", "a1", "s0", "s1", "yer"}


def notu() -> str:
    """Listenin altındaki uyarı; geçmiş sonucu hisse kartındakiyle aynı ölçümden okur (RAPOR_54)."""
    from kurum import kutu
    return (kutu.aralik_gecmisi("bist") + " Bu bir izleme listesidir, alım listesi değildir.").strip()


def ozet(a: dict) -> dict | None:
    """Liste dosyasına yazılan kısa aralık; dar aralık (masrafa değmeyen) yazılmaz."""
    q = a["anlam"]["aralik"]
    return None if not q or q["dar"] else dict(a0=float(q["alis"]["alt"]), a1=float(q["alis"]["ust"]), s0=float(q["satis"]["alt"]), s1=float(q["satis"]["ust"]), yer=q["yer"])


def satirlar(d: dict | None) -> list[dict]:
    """Alış tarafındakiler: önce UZAK DUR olmayanlar, sonra desteğin altına en yakın olandan uzağa. kazanc: bugünkü fiyattan direncin başına, kayip: desteğin altına; ikisi de masraf sonrası."""
    pazar.ayarla("bist")
    out = []
    for z in (d or {}).get("kararlar") or []:
        q = z.get("aralik")
        if q and q["yer"] == "alis":
            out.append(dict(kod=z["sembol"].removesuffix(".IS"), fiyat=z["fiyat"], etiket=z["etiket"], kazanc=float(pazar.net_getiri(z["fiyat"], q["s0"])), kayip=float(pazar.net_getiri(z["fiyat"], q["a0"])), **q))
    return sorted(out, key=lambda q: (q["etiket"] == "UZAK DUR", q["fiyat"] / q["a0"], q["kod"]))


def tablo(l: list[dict]) -> list[dict]:
    b = lambda u, v: f(u) if u == v else f"{f(u)}–{f(v)}"
    return [{"Hisse": q["kod"], "Fiyat": f(q["fiyat"]), "Alış tarafı": b(q["a0"], q["a1"]), "Satış tarafı": b(q["s0"], q["s1"]), "Dirence kadar": y(q["kazanc"], 1, True), "Destek bozulursa": y(q["kayip"], 1, True), "Teknik kararı": q["etiket"]} for q in l]


def var_mi(d: dict | None) -> bool:
    """Kayıt bu alanı içeriyor mu? Eski kayıtta yoktur; "hiç yok" denmesin."""
    return any("aralik" in z for z in (d or {}).get("kararlar") or [])
