"""Uzun vade özeti (haftalar-aylar): evre, uzun trend şartları, bir yıllık konum. Teknik ile aynı fiyatı okur; alım yeri, stop ya da karar ÜRETMEZ.

Evre (Weinstein) ve trend şablonu (Minervini) tanımdır, geçmişte sınanmadı; hesap uzun_vade.py'dedir, burada ikinci kez yazılmaz.
Eski uzun vade kartı temettü düzeltmeli fiyat kullandığı için seviyeleri Teknik'ten farklı çıkıyordu (TUPRS 22.12.2026: 416,75 / 424,25).
"""
from __future__ import annotations

from kurum import cumle, pazar
from kurum.bicim import f, y
from kurum.veri_motoru import adima_yuvarla
from piyasa_yapisi import haftalik_veri

AD = {1: "Taban evresi: yön arıyor", 2: "Yükseliş evresi", 3: "Tepe evresi: yükseliş yoruldu", 4: "Düşüş evresi"}
UZAK_YAPI = 0.25                                                                 # bundan uzaktaki yapı fiyatı söylenmez


def oku(a: dict) -> dict | None:
    """Yalnız kapanmış günlük mumlardan ve tamamlanmış haftalardan. Veri yetmezse None."""
    import uzun_vade as UV
    if not a["gecerli"]:
        return None
    x = a["x"]
    w = haftalik_veri(x[["Open", "High", "Low", "Close", "Volume"]])
    ev, _ = UV.evre(w)
    if ev is None or len(x) < 252:
        return None
    sb, hi, lo = UV.sablon(x)
    h = a["yapi"]["haftalik"]
    bozan = h["bozan"] if h["yon"] and h["bozan"] and abs(h["bozan"] / a["fiyat"] - 1) <= UZAK_YAPI and (a["fiyat"] - h["bozan"]) * h["yon"] > 0 else None
    return dict(evre=ev["evre"], ad=AD[ev["evre"]], ort=ev["s30"], egim=ev["egim"] / 100, kapanis=float(w["Close"].iloc[-1]), hafta=w.index[-1], sart=sb, gecen=sum(ok for _, ok in sb), zirve=hi, dip=lo,
                yapi=h["yon"], bozan=bozan and adima_yuvarla(bozan, -h["yon"]))


@pazar.metin
@cumle.dogrula
def satirlar(a: dict) -> list[str]:
    pazar.ayarla(a)
    u = oku(a)
    if u is None:
        return []
    o, ust, bugun_ust = f(adima_yuvarla(u["ort"])), u["kapanis"] > u["ort"], a["fiyat"] > u["ort"]
    m = [f"**{u['ad']}.** Son haftalık kapanış {f(u['kapanis'])}, 30 haftalık ortalamanın ({o}) {'üstünde' if ust else 'altında'}; ortalama son dört haftada {y(abs(u['egim']), 1)} {'yükseldi' if u['egim'] > 0 else 'düştü'}."]
    if bugun_ust != ust:
        m.append(f"Bu hafta fiyat ortalamanın {'üstüne çıktı' if bugun_ust else 'altına indi'}; hafta böyle kapanırsa evre değişebilir.")
    m.append(f"Uzun vadeli yükselişin 7 şartından {u['gecen']} tanesi tamam: trend {'güçlü' if u['gecen'] >= 6 else 'orta' if u['gecen'] >= 4 else 'zayıf'}.")
    m.append(f"Son bir yılın zirvesi {f(u['zirve'])} ({y(u['zirve'] / a['fiyat'] - 1)} yukarıda), dibi {f(u['dip'])} ({y(1 - u['dip'] / a['fiyat'])} aşağıda).")
    if u["evre"] == 2:
        m.append(f"Haftalık kapanış {o} altına inerse uzun vadeli yükseliş zayıflar.")
    elif u["evre"] == 4:
        m.append(f"Haftalık kapanış {o} üstüne çıkmadan uzun vadeli dönüşten söz edilmez.")
    else:
        m.append("30 haftalık ortalama yeniden yön kazanmadan uzun vade net değildir.")
    if u["bozan"]:
        m.append(f"Haftalık tepe ve dip düzeni {'yukarı' if u['yapi'] > 0 else 'aşağı'}; {f(u['bozan'])} {'altında' if u['yapi'] > 0 else 'üstünde'} haftalık kapanışla bozulur.")
    ana = a["okuma"]["ana"]                                                      # ana yön günlük ortalamalardan gelir; evreyle ayrışırsa nedeni söylenir
    if (ana < 0 and u["evre"] == 2) or (ana > 0 and u["evre"] == 4):
        m.append(f"Teknik'teki ana yön ise {'aşağı' if ana < 0 else 'yukarı'}: o 50 ve 200 günlük ortalamaya, burası 30 haftalık ortalamaya bakar. Yeni alımda Teknik esastır.")
    elif a["karar"]["karar"] == "UZAK DUR" and u["evre"] == 2:
        m.append(f"Teknik karar yine de uzak dur: {a['karar']['neden']}. Yeni alımda Teknik esastır.")
    return m


def sira_metni(sembol: str, g: dict | None) -> list[str]:
    """Aylık ilk 5 kuralında hissenin yeri. g: degisim.gecerli_liste() (Bugün sayfasıyla aynı liste)."""
    import bugun as B
    if not g or not g.get("liste"):
        return []
    k = B.ilk5_karti(sembol, g)
    ad = ", ".join(s.replace(".IS", "") for s in g["liste"])
    bas = f"**{k['baslik']}.** {k['durum']}" if k else f"**Bu ayın ilk {len(g['liste'])} listesinde değil.** Liste: {ad}."
    return [bas, "Bu kural hisseleri birbiriyle kıyaslar, fiyatın yükseleceğini söylemez. " + B.ILK5_KANIT]
