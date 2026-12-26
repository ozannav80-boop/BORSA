"""Adet, açık işlemlere ve kayıp frenine göre küçülür. Karar, giriş, stop, hedef ve oran DEĞİŞMEZ; yalnız "en çok kaç lot" değişir.

Açık işlemler kişiseldir: ortak önbellekteki analize yazılmaz, her oturum kendi kopyasına uygular (kurum/ekran.kisisel). Akşam görevi ve ölçümler bunu kullanmaz.
Sınırlar risk/boyut.py'dekilerdir (Araçlar > Risk ile aynı): açık işlemlerin toplam riski en çok %4, aynı sektörde en çok 2 işlem. Kazandırdıkları ölçülmedi, yalnız kaybı sınırlar.
"""
from __future__ import annotations

import math
from typing import Callable

from kurum import pazar
from kurum.bicim import adet
from kurum.risk import POZ_SINIR, RISK_PAY, kesir
from risk.boyut import SEKTOR_MAKS, TOPLAM_RISK
from risk.sektor import sektor

GUNLUK_YERI = "Araçlar > Diğer > İşlem günlüğü"


def acik_risk(z: dict) -> float:
    """Açık işlemin stopa kadar kaybı. Stop girişin ötesine (kâra) çekildiyse 0."""
    return max(0.0, (z["giris"] - z["stop"]) * z["yon"]) * z["lot"]


def _planlar(a: dict) -> list[dict]:
    """Nesnedeki bütün planlar, her biri bir kez (anlam listesi aynı planları gösterir)."""
    sn = a["senaryo"]
    return list({id(p): p for p in (sn.get("yakin"), sn["cekilme"], sn["kirilim"], *a["anlam"]["planlar"]) if p}.values())


def uygula(a: dict, acik: list[dict], fren: dict | None = None, coz: Callable[[str], str | None] = lambda s: s) -> dict:
    """a: motorun nesnesi (yerinde değişir). acik: risk.gunluk.acik_islemler. coz: günlükte yazılan ad -> sembol ("THYAO" -> "THYAO.IS").
    Yazılanlar: a["pozisyon"] ve planlarda lot, en_cok_kayip, lot_tam (sınırsız adet), lot_neden."""
    if not a["gecerli"]:
        return a
    S, para = a["sermaye"], pazar.ayarla(a)["para"]
    acik = [{**z, "sembol": coz(z["sembol"]) or z["sembol"]} for z in acik]
    bizim = [z for z in acik if pazar.PAZAR[pazar.bul(z["sembol"])]["para"] == para]
    tam = [z for z in bizim if z["giris"] and z["stop"] and z["lot"]]
    top = sum(map(acik_risk, tam))
    ayni = sum(z["giris"] * z["lot"] for z in bizim if z["sembol"] == a["sembol"] and z["giris"] and z["lot"])
    sk = sektor(a["sembol"]) if a["pazar"] == "bist" else "Diğer"
    sk_n = sum(sektor(z["sembol"]) == sk for z in bizim) if sk != "Diğer" else 0
    durum = (fren or {}).get("durum")
    a["pozisyon"] = dict(acik=bizim, risk=top, sinir=TOPLAM_RISK * S, eksik=len(bizim) - len(tam), diger=len(acik) - len(bizim), fren=durum)
    engel = "kayıp freni açık, bugün yeni işlem yok" if durum == "dur" else f"aynı sektörde ({sk}) zaten {sk_n} açık işlemin var, sınır {SEKTOR_MAKS}" if sk_n >= SEKTOR_MAKS else None
    pay = S * RISK_PAY * (.5 if durum == "yarim" else 1)
    kalan = max(0.0, TOPLAM_RISK * S - top)
    for p in _planlar(a):
        if not p["lot"]:
            continue
        lot, birim, kes = p["lot"], p["en_cok_kayip"] / p["lot"], kesir(p["giris_ust"])
        aday = [(lot, None), (_asagi(pay / birim, kes), "kayıp freni riski yarıya indirdi" if durum == "yarim" else None),
                (_asagi(kalan / birim, kes), "açık işlemlerinin toplam riski paranın %4 sınırına dayandı"),
                (_asagi(max(0.0, POZ_SINIR * S - ayni) / p["giris_ust"], kes), "bu varlıkta zaten açık işlemin var, tek yere en çok paranın %20 kadarı konur")]
        yeni, neden = (0, engel) if engel else min(aday, key=lambda q: q[0])
        if yeni < lot:
            p.update(lot=yeni, en_cok_kayip=yeni * birim, lot_tam=lot, lot_neden=neden)
    return a


def _asagi(v: float, kes: int) -> float:
    n = math.floor(v * kes + 1e-9)
    return n / kes if kes > 1 else n


def lot_eki(p: dict) -> str:
    """Adet sınırlandıysa nedeni; sınırlanmadıysa boş."""
    if not p.get("lot_neden"):
        return ""
    return f" Tek başına {adet(p['lot_tam'])} lot olurdu; {p['lot_neden']}." if p["lot"] else f" Şimdi adet yazılmaz: {p['lot_neden']}."


@pazar.metin
def ozet(a: dict) -> str:
    """Para kutusunun altındaki satır: adet hangi açık işlemlere göre hesaplandı."""
    z = a.get("pozisyon")
    if not z:
        return ""
    para = pazar.PAZAR[a["pazar"]]["para"]
    m = [f"{len(z['acik'])} açık işlemin var, stopların hepsi çalışırsa kayıp yaklaşık {adet(round(z['risk']))} {para} (sınır {adet(round(z['sinir']))} {para})." if z["acik"] else "Günlükte açık işlem yok."]
    if z["eksik"]:
        m.append(f"{z['eksik']} açık işlemde giriş, stop ya da adet yazmıyor: riski hesaba katılamadı, gerçek riskin daha büyük.")
    if z["diger"]:
        m.append(f"Başka para birimindeki {z['diger']} açık işlem bu toplama girmez.")
    m.append({"dur": "Kayıp freni açık: bugün yeni işlem yok.", "yarim": "Kayıp freni: sonraki işlemde risk yarıya iner."}.get(z["fren"], "Kayıp freni kapalı."))
    return f"Adet, {GUNLUK_YERI} kayıtlarına göre hesaplandı. " + " ".join(m)


def fren_metni(fren: dict | None) -> str:
    """Hisse sayfasının başındaki uyarı; fren kapalıysa boş."""
    d = (fren or {}).get("durum")
    if not d:
        return ""
    return f"{fren['neden'][0].upper() + fren['neden'][1:]}. " + ("Kural: bugün yeni işlem yok, sonraki işlemde risk yarıya iner." if d == "dur" else "Kural: sonraki işlemde risk yarıya iner; adetler buna göre küçültüldü.") + \
        " Bu uyarı hisseyle ilgili değil, kendi işlem günlüğünle ilgilidir; hissenin kararını değiştirmez."
