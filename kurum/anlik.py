"""Gün içi satırları. Okuma şu anki fiyatlaysa kesin kararı ve fiyat değişince yenileme zamanını söyler; son kapanışlaysa durum cümlesini kurar: canlı fiyat, son kapanışta hesaplanan seviyelerin neresinde. Seviye ve karar kapanışta oluşur, burada değişmez."""
from __future__ import annotations

import pandas as pd

from kurum import anlam, cumle as ham, pazar
from kurum.an_dili import saat
from kurum.bicim import bolge, f, y


YENILE_DK = 5                                                                    # açık sayfa bu kadar dakikada bir yeni fiyatla baştan okunur


def eskidi(a: dict, c: dict | None) -> bool:
    """Gün içi okuma yenilensin mi? Fiyat değiştiyse ve en az YENILE_DK dakika geçtiyse."""
    k = a.get("canli")
    if not k or k["an"] is None or not c or c.get("an") is None or not a.get("gecerli"):
        return False
    return c["an"] - k["an"] >= pd.Timedelta(minutes=YENILE_DK) and abs(c["Close"] / a["fiyat"] - 1) > 1e-6


@pazar.metin
def kesin(a: dict, dun: dict | None) -> str:
    """Gün içi okumanın yanında duran kesin karar: son kapanışın kararı. Sinyal yalnız kapanışta oluşur."""
    if not dun or not dun["gecerli"]:
        return "Bu okuma şu anki fiyatladır; kesin karar gün kapanınca oluşur."
    e, n = dun["karar"]["etiket"], a["karar"]["etiket"]
    bas = f"**Kesin karar ({dun['tarih']:%d.%m.%Y} kapanışı, {f(dun['fiyat'])}): {e}.** "
    return bas + (f"Şu anki fiyat {f(a['fiyat'])} ile {'yine ' + n if e == n else n + '; gün böyle kapanırsa karar değişir'}." )


@pazar.metin
@ham.dogrula
def dun_plani(a: dict, dun: dict | None) -> str:
    """Dün akşam not edilen planın bugünkü hali. Kart zaten aynı fiyatı "bekleniyor" diye yazıyorsa boş döner (tekrar olmasın)."""
    q = anlam.dun_plani(a, dun)
    if not q or (q["hal"] == "bekliyor" and not q["oynadi"]):
        return ""
    p, t = q["plan"], f(q["plan"]["tetik"])
    soz = {"bekliyor": f"bugün en yüksek {f(q['ust'])} oldu; {t} daha geçilmedi." if p["kod"] == "yukari" else f"bugün en düşük {f(q['alt'])} oldu; {t} fiyatına daha inmedi.",
           "gecti": f"gün içinde {t} geçildi, fiyat şu an üstünde. Şart ancak günlük kapanış üstünde ve hacimli olursa gelir; kapanışı bekle.",
           "geri": f"bugün {t} geçildi ama fiyat şu an altında. Böyle kapanırsa şart gelmez.",
           "indi": f"bugün {t} fiyatına indi. Şart için günün yükselerek {t} üstünde kapanması gerekir; kapanışı bekle.",
           "ustunde": f"bugün {t} fiyatına indi, şu an yükselişle üstünde. Gün böyle kapanırsa şart gelebilir; kapanışı bekle.",
           "bozuldu": f"fiyat plandaki stopun ({f(p['stop'])}) altında. Gün böyle kapanırsa bu plan biter."}[q["hal"]]
    dunku = (a["tarih"].normalize() - dun["tarih"].normalize()).days == 1        # pazartesi ve tatil sonrası "dün akşam" denmez (28.12.2026)
    return f"**{'Dün akşamki' if dunku else format(dun['tarih'], '%d.%m') + ' kapanışındaki'} plan ({p['ad'].lower()} {t}):** {soz}" + (" Bu fiyat sabittir; aşağıdakiler gün içinde oynayabilir, akşam kesinleşir." if q["oynadi"] else "")


@pazar.metin
def cumle(a: dict, c: dict | None) -> str | None:
    """c: veri.canli_gun çıktısı. Canlı gün motorun son kapanışından yeni değilse None (söylenecek yeni şey yok)."""
    if a.get("canli"):
        return f"Şu an {f(c['Close'])} (saat {c['saat']}). Aşağıdaki yorum saat {saat(a)} fiyatıyla ({f(a['fiyat'])}) yazıldı; {YENILE_DK} dakikada bir kendisi yenilenir." if a["gecerli"] and c and saat(a) and abs(c["Close"] / a["fiyat"] - 1) > 1e-6 else None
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
