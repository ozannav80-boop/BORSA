"""Grafiğin hemen altındaki kısa plan: analistin ağzından alım, stop, satım, destek, direnç (23.12.2026, kullanıcı isteği).

Yeni fiyat ya da karar ÜRETMEZ: planlar a["anlam"]["planlar"], bölgeler a["seviyeler"], uyarı fiyatları a["anlam"]["kilit"] ve a["anlam"]["gorus"].
UZAK DUR'da alım yeri yazmaz. Her satır cumle.py'de ham fiyatla ve planın kendisiyle ayrıca sınanır; tutmayan satır ekrana çıkmaz.
"""
from __future__ import annotations

from kurum import cumle, pazar, yorum
from kurum.bicim import bolge, f, y
from kurum.kilit import ASAGI
from kurum.plan_denetim import ilk_engel

EN_COK, PLAN = 3, 2                                                              # yazılan bölge ve plan sayısı; kalanı aşağıdaki kartlarda ve tabloda


def _soz(a: dict, pl: list[dict]) -> str:
    k, an, ad = a["karar"], a["anlik"], a["ad"]
    if k["karar"] == "UZAK DUR":
        return f"{ad} için şu an yeni alım düşünmem: {k['neden']}."
    if any(p.get("calisti") or p.get("son_calisti") for p in pl):
        return f"{ad} için beklediğim şart son kapanışta geldi. Bu kural geçmişte kazandırmadığı için yalnız izlerim."
    if not pl:
        return f"{ad} için acele etmem: kazancı riskine değen bir alım yeri yok."
    return f"{ad} için bugünkü fiyattan ({f(a['fiyat'])}) almam, şartı beklerim" + (f": {yorum.yer_soz(a)}, aşağıda {y(an['kayip'], 1)} risk var." if an else ".")


def _plan(p: dict, a: dict | None = None) -> str:
    uzak = "" if p["yakin"] or p.get("calisti") or p.get("son_calisti") else f" Burası uzak: bugünkü fiyatın {y(abs(p['uzaklik']))} {'üstünde' if p['uzaklik'] > 0 else 'altında'}."
    b = a and ilk_engel(a, p)                                                    # ilk satıştan önceki direnç kutuda da söylenir (TOASO 24.12.2026: girişin 0,50 TL üstündeydi)
    engel = f"; yolda önce {bolge(b)} direnci var" if b else ""
    ne = "şart geldi" if p.get("calisti") or p.get("son_calisti") else f"{f(p['tetik'])} üstünde hacimli kapanış gelirse" if p["kod"] == "yukari" else f"{f(p['tetik'])} seviyesine (fiyat zaten burada) değip o gün yükselerek üstünde kapanırsa" if p["orada"] else f"{f(p['tetik'])} civarına inip o gün yükselerek üstünde kapanırsa"
    return f"**Alım ({p['ad'].lower()}):** {ne}, ertesi açılışta en çok {f(p['giris_ust'])}; **stop** {f(p['stop'])}; **satım** yarısı {f(p['h1'])}, kalanı {f(p['h2'])}{engel}.{uzak}"


def _bolgeler(a: dict, yan: str) -> str:
    ne = lambda b: f"yeni {b['uc']}, henüz sınanmadı" if b["yeni"] else "henüz sınanmadı" if b["uc"] == "bos" else "bir yıldan eski" if b["eski"] else b["guc"]
    l = [f"{bolge(b)} ({ne(b)})" for b in a["seviyeler"][yan][:EN_COK]]
    ad = "**Destek:** " if yan == "destek" else "**Direnç:** "
    if not l:
        return ad + ("altta kayıtlı destek yok." if yan == "destek" else "üstte kayıtlı direnç yok.")
    return ad + (f"önce {l[0]}, sonra {' ve '.join(l[1:])}." if len(l) > 1 else f"{l[0]}.")


@pazar.metin
@cumle.dogrula
def satirlar(a: dict) -> list[str]:
    """İlk satır söz, sonra alım planları (yakından uzağa), satım, destek ve direnç."""
    pazar.ayarla(a)
    if not a["gecerli"]:
        return []
    n = a["anlam"]
    pl, d, ge = n["planlar"], n["kilit"]["alt"], n["gorus"]
    out = [_soz(a, pl)]
    if pl:
        out += [_plan(p, a) for p in ([p for p in pl if p["yakin"] or p.get("calisti")] or pl)[:PLAN]]      # yakında plan varken uzaktaki yazılmaz
    else:
        ks, gr = yorum.kalkar_soz(ge), f"{f(ge['fiyat'])} üstünde günlük kapanış ana görüşü {'değiştirir' if ge['doner'] else 'yumuşatır'}" if ge and ge["yon"] > 0 else ""
        out.append("**Alım:** şu an yok." + ("" if not gr else f" {gr}, o zaman yeniden bakarım." if not ks else f" {ks[0].upper() + ks[1:]}; {gr}, alım yerini o zaman ararım." if ge["doner"] else f" {gr}; {ks}, o zaman yeniden bakarım."))
    if d:
        out.append(f"**Satım (elinde varsa):** {f(d['fiyat'])} {ASAGI[d['rol']]}" + (f"; sıradaki yer {f(d['hedef'])}." if d["hedef"] is not None else "; altında kayıtlı destek yok."))
    return out + [_bolgeler(a, "destek"), _bolgeler(a, "direnc")]
