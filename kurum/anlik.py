"""Seans içi durum cümlesi: canlı fiyat, son kapanışta hesaplanan seviyelerin neresinde. Seviye ve karar kapanışta oluşur, burada değişmez."""
from __future__ import annotations

from kurum import pazar
from kurum.bicim import bolge, f, y


@pazar.metin
def cumle(a: dict, c: dict | None) -> str | None:
    """c: veri.canli_gun çıktısı. Canlı gün motorun son kapanışından yeni değilse None (söylenecek yeni şey yok)."""
    if not a["gecerli"] or not c or c["gun"] <= a["tarih"].date():
        return None
    p, sv, b = c["Close"], a["seviyeler"], a["birincil"]
    hep = sv["direnc"] + sv["destek"]
    ic = next((z for z in hep if z["alt"] <= p <= z["ust"]), None)
    ust, alt = min((z for z in hep if z["alt"] > p), key=lambda z: z["alt"], default=None), max((z for z in hep if z["ust"] < p), key=lambda z: z["ust"], default=None)
    m = [f"Şu an {f(p)} (saat {c['saat']}, dünkü kapanışa göre {y(p / a['fiyat'] - 1, 1, True)})."]
    m.append(f"{bolge(ic)} bölgesinin içinde." if ic else " ".join(q for q in (f"Üstte ilk yer {bolge(ust)} ({y(ust['alt'] / p - 1, 1, True)})." if ust else "", f"Altta ilk yer {bolge(alt)} ({y(alt['ust'] / p - 1, 1, True)})." if alt else "") if q))
    if b:
        gecti = (p - b["tetik"]) * b["yon"] > 0 and b["tur"] in ("kirilim", "asagi")
        iptal = b["iptal"] is not None and (p - b["iptal"]) * -b["iptal_yon"] < 0
        if b["tur"] not in ("kirilim", "asagi") and iptal:
            m.append(f"Fiyat iptal seviyesinin ({f(b['iptal'])}) {'altında' if b['iptal_yon'] < 0 else 'üstünde'}; gün böyle kapanırsa senaryo biter.")
        elif gecti:
            yer = ust["alt"] if b["yon"] > 0 and ust else alt["ust"] if b["yon"] < 0 and alt else None      # az önce "ilk yer" denen bölge: iki cümle aynı yeri söylesin
            hdf = [q for q in (yer, b["hedef"][0] if b["hedef"] else None) if q is not None and (q - p) * b["yon"] > 0]
            hdf = min(hdf, key=lambda q: abs(q - p)) if hdf else None
            m.append(f"Fiyat {f(b['tetik'])} seviyesini gün içinde geçti; koşul ancak günlük kapanışla tamamlanır" + (f". Gün böyle kapanırsa {'bakılacak yer' if b['yon'] > 0 else 'sonraki destek'} {f(hdf)}." if hdf is not None else ". Altında kayıtlı yakın bir destek yok." if b["yon"] < 0 else "."))
    tb, tv = a["islem"]["taban"], a["islem"]["tavan"]                            # günlük %10 sınırı (yalnız BIST'te dolu)
    if tb and p <= tb * 1.02:
        m.append(f"Bugün görülebilecek en düşük fiyat (taban) {f(tb)}" + ("; hisse tabanda, satmak isteyen alıcı bulamayabilir." if p <= tb + 1e-9 else ", çok yakın; tabana gelirse satış yapmak zorlaşır."))
    elif tv and p >= tv * .98:
        m.append(f"Bugün görülebilecek en yüksek fiyat (tavan) {f(tv)}" + ("; hisse tavanda, alım emri gerçekleşmeyebilir." if p >= tv - 1e-9 else ", çok yakın; buradan kovalamak riskli."))
    return " ".join(m)
