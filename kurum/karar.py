"""TEK karar motoru. Uygulamanın yeni yorumu, grafiği ve listesi yalnız buradan beslenir.

Girdi: teknik okuma (teknik.oku) + üç sütunlu hisse puanı (guc, kazanc, deger; her biri 0-100, evren içinde yüzdelik).
Çıktı: AL / BEKLE / UZAK DUR ve nedeni. Eşikler ölçümden önce yazıldı (PLAN.md madde 47). Yatırım tavsiyesi değildir.
"""
import numpy as np

from kurum.teknik import HACIM_KAT, RO_MIN, UZAMA_ATR

GUCLU, ZAYIF, RSI_SICAK = 67, 33, 75


def puan(guc=None, kazanc=None, deger=None):
    """Eşit ağırlık. Verisi olmayan sütun nötr (50) sayılır; hiç veri yoksa None."""
    v = [guc, kazanc, deger]
    if all(z is None or not np.isfinite(z) for z in v):
        return None
    return float(np.mean([50 if z is None or not np.isfinite(z) else z for z in v]))


def motor_puani(p: dict):
    """Kararda kullanılan puan. PLAN 47 T2: üç sütunlu puan sınavı geçtiyse o, geçmediyse yalnız göreli güç."""
    from kurum.olasilik import sonuc
    if sonuc().get("t2", {}).get("gecti"):
        return puan(p.get("guc"), p.get("kazanc"), p.get("deger"))
    g = p.get("guc")
    return None if g is None or not np.isfinite(g) else float(g)


def tetik(o, once):
    """Bugün bir alım yeri çalıştı mı? once: DÜNKÜ okuma (seviyeler dünden sabittir; bugünün mumu kendi seviyesini oluşturamaz).
    Dönüş: ('yukari' | 'cekilme' | None, plan)."""
    p = once["plan"]
    if "yukari" in p and p["yukari"]["bolge"] and once["fiyat"] <= p["yukari"]["giris"] < o["fiyat"] and (o["hacim"] or 0) >= HACIM_KAT:
        return "yukari", p["yukari"]
    if "cekilme" in p and o["dusuk"] <= p["cekilme"]["giris"] < o["fiyat"] and o["yesil"]:
        return "cekilme", p["cekilme"]
    return None, None


def karar(o, once, pn):
    """o: bugünkü okuma, once: dünkü okuma, pn: puan(). Dönüş: dict(karar, kod, plan, neden)."""
    if o["ana"] < 0 or (pn is not None and pn < ZAYIF):
        return dict(karar="UZAK DUR", kod=None, plan=None, neden="ana yön aşağı" if o["ana"] < 0 else "hisse diğerlerinden zayıf")
    eksik = []
    if o["ana"] < 1:
        eksik.append("ana yön henüz yukarı dönmedi")
    if pn is not None and pn < GUCLU:
        eksik.append("hisse en güçlü üçte birde değil")
    if o["uzama"] > UZAMA_ATR or o["rsi"] >= RSI_SICAK:
        eksik.append("fiyat ortalamasından çok uzaklaştı")
    kod, p = tetik(o, once)
    if kod is None:
        eksik.append("alım yeri henüz çalışmadı")
    else:
        g, m = o["fiyat"], 0.004 * o["fiyat"]
        ro = (0.5 * (p["h1"] + p["h2"]) - g - m) / (g - p["stop"] + m)
        p = dict(p, giris=g, ro2=ro)
        if ro < RO_MIN or p["h1"] <= g:
            eksik.append("kazanç yeri riske göre dar")
    if pn is None:                                                               # bilinmeyen güç "zayıf" sayılmaz ama AL da verilmez (BIST 50 dışı ya da endeks verisi yok)
        eksik.append("göreli gücü hesaplanmadı (yalnız BIST 50 hisselerinde hesaplanır)")
    return dict(karar="BEKLE" if eksik else "AL", kod=kod, plan=p, neden=eksik[0] if eksik else "bütün şartlar tamam", eksik=eksik)
