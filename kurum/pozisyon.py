"""Adet, açık işlemlere ve kayıp frenine göre küçülür. Karar, giriş, stop, hedef ve oran DEĞİŞMEZ; yalnız "en çok kaç lot" değişir.

Açık işlemler kişiseldir: ortak önbellekteki analize yazılmaz, her oturum kendi kopyasına uygular (kurum/ekran.kisisel). Akşam görevi ve ölçümler bunu kullanmaz.
Sınırların tek kaynağı risk/boyut.sinirla'dır, Araçlar > Risk de onu okur: açık işlemlerin toplam riski en çok %4, aynı sektörde en çok 2 işlem, tek varlığa en çok %20, kayıp ve düşüş freni.
Kazandırdıkları ölçülmedi, yalnız kaybı sınırlar.
"""
from __future__ import annotations

import math
from typing import Callable

from kurum import pazar
from kurum.bicim import adet
from kurum.risk import RISK_PAY, kesir
from risk.boyut import POZ_SINIR, TOPLAM_RISK, paraya_ayir, sinirla

GUNLUK_YERI = "Araçlar > Diğer > İşlem günlüğü"


def _planlar(a: dict) -> list[dict]:
    """Nesnedeki bütün planlar, her biri bir kez (anlam listesi aynı planları gösterir)."""
    sn = a["senaryo"]
    return list({id(p): p for p in (sn.get("yakin"), sn["cekilme"], sn["kirilim"], *a["anlam"]["planlar"]) if p}.values())


def uygula(a: dict, acik: list[dict], fren: dict | None = None, coz: Callable[[str], str | None] = lambda s: s, kapanan: dict | None = None) -> dict:
    """a: motorun nesnesi (yerinde değişir). acik: risk.gunluk.acik_islemler. coz: günlükte yazılan ad -> sembol ("THYAO" -> "THYAO.IS").
    kapanan: günlükte kapanan işlemlerin toplamı (risk.gunluk.hesap); a["sermaye"] bu toplamı içerir, düşüş freni zirveyi buradan bulur.
    Yazılanlar: a["pozisyon"] ve planlarda lot, en_cok_kayip, lot_tam (sınırsız adet), lot_neden."""
    if not a["gecerli"]:
        return a
    S, para = a["sermaye"], pazar.ayarla(a)["para"]
    acik = [{**z, "sembol": coz(z["sembol"]) or z["sembol"]} for z in acik]
    bizim, diger = paraya_ayir(acik, para)
    kp = (kapanan or {}).get(para)
    sn = sinirla(S, bizim, a["sembol"], fren, S - kp["toplam"] + kp["zirve"] if kp else None)
    a["pozisyon"] = dict(acik=bizim, risk=sn["risk"], sinir=TOPLAM_RISK * S, eksik=sn["eksik"], diger=diger, fren=(fren or {}).get("durum"), dusus=sn["dusus"], kapanan=kp)
    engel, ayni, kalan, pay = sn["engel"], sn["ayni"], sn["kalan"], S * RISK_PAY * sn["carpan"]
    for p in _planlar(a):
        if not p["lot"]:
            continue
        lot, birim, kes = p["lot"], p["en_cok_kayip"] / p["lot"], kesir(p["giris_ust"])
        aday = [(lot, None), (_asagi(pay / birim, kes), " ve ".join(sn["yari"]) or None),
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
    m += [kapanan_metni(z.get("kapanan"), a["sermaye"], para)] if z.get("kapanan") else []
    m += {"dur": ["Düşüş freni açık: paran en yüksek hâlinden %15 ya da fazla aşağıda, yeni işlem yok."], "yarim": ["Düşüş freni: paran en yüksek hâlinden %10 ya da fazla aşağıda, risk yarıya iner."]}.get(z.get("dusus"), [])
    return f"Adet, {GUNLUK_YERI} kayıtlarına göre hesaplandı. " + " ".join(m)


def kapanan_metni(kp: dict, S: float, para: str) -> str:
    """Günlükte kapanan işlemlerin paraya etkisi (Teknik ve Araçlar > Risk aynı cümleyi yazar)."""
    n = round(kp["toplam"])
    return (f"Kapanan işlemlerinin toplamı {'+' if n > 0 else '−' if n < 0 else ''}{adet(abs(n))} {para}; hesap şu anki paranla ({adet(round(S))} {para}) yapıldı."
            + (f" {kp['eksik']} kapanan işlemde giriş ya da adet yazmadığı için sonucu buna girmedi." if kp["eksik"] else "")
            + (f" {kp['tarihsiz']} kapanan işlemde çıkış tarihi yok: kayıp freni onu sayamıyor." if kp.get("tarihsiz") else ""))


def fren_metni(fren: dict | None) -> str:
    """Hisse sayfasının başındaki uyarı; fren kapalıysa boş."""
    d = (fren or {}).get("durum")
    if not d:
        return ""
    return f"{fren['neden'][0].upper() + fren['neden'][1:]}. " + ("Kural: bugün yeni işlem yok, sonraki işlemde risk yarıya iner." if d == "dur" else "Kural: sonraki işlemde risk yarıya iner; adetler buna göre küçültüldü.") + \
        " Bu uyarı hisseyle ilgili değil, kendi işlem günlüğünle ilgilidir; hissenin kararını değiştirmez."
