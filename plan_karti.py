"""Dört durumlu plan kartı (PLAN.md madde 28): her hisse için ŞİMDİ ALINABİLİR / ŞU OLURSA AL / KIRILIMDA AL /
UZAK DUR, somut sayılarla. Seviyeler grafik okuması v3'ten (ozet.grafik_okuma_v3). Yatırım tavsiyesi değildir."""
import numpy as np

import ozet as O

RR_MIN = 2.0
KIRILIM_YAKIN_ATR = 0.5
KIRILIM_STOP_ATR = 1.0
BEKLE_STOP_MIN_ATR = 0.5
TETIK_GUN = 10
HACIM_KAT = 1.2
OLASILIK_GUN = 500
RISK = 0.01

DURUM_AD = {1: "ŞİMDİ ALINABİLİR", 2: "ŞU OLURSA AL", 3: "KIRILIMDA AL", 4: "UZAK DUR"}


def _rr(giris, stop, tp):
    if tp is None or stop is None or giris <= stop:
        return None
    return round((tp - giris) / (giris - stop), 2)


def durum1(g):
    """Şimdi alınabilir: güçlü destekte + onay, kırılım ve sert mum yok, R/Ö ≥ 2."""
    p = g["plan"]
    if g["kirilim"] or g["sert_mum"] or not g["alim_yerinde"] or not g["onay"] or not g["satis"]:
        return None
    giris = p["fiyat"]
    tp1 = g["satis"]["alt"]
    rr = _rr(giris, p["stop"], tp1)
    if rr is None or rr < RR_MIN:
        return None
    return {"giris": giris, "stop": p["stop"], "tp1": tp1, "tp2": g["satis2"]["alt"] if g.get("satis2") else None, "rr": rr,
            "bolge": (g["alim"]["alt"], g["alim"]["ust"])}


def durum3(g):
    """Kırılımda al: fiyat ilk güçlü dirence ≤ 0,5 ATR; Z üstü hacimli kapanışta al."""
    if g["sert_mum"]:
        return None
    p = g["plan"]
    a, c = p["atr"], p["fiyat"]
    guclu = [m for m in g["direncler"] if m["puan"] >= O.V3_GUCLU and m["ust"] >= c]
    if not guclu:
        return None
    r = guclu[0]
    if r["alt"] - c > KIRILIM_YAKIN_ATR * a:
        return None
    z = r["ust"]
    stop = z - KIRILIM_STOP_ATR * a
    ust = [m for m in guclu[1:] if m["alt"] >= z + a and m["alt"] <= c + O.V2_YUKARI_ATR * a]
    if not ust:
        return None
    tp = ust[0]["alt"]
    rr = _rr(z, stop, tp)
    if rr is None or rr < RR_MIN:
        return None
    return {"giris": z, "stop": stop, "tp1": tp, "tp2": ust[1]["alt"] if len(ust) > 1 else None, "rr": rr,
            "bolge": (r["alt"], r["ust"])}


def bekleme_adaylari(g):
    """Durum 2 için her bant: (bölge, giriş, stop, tp1, tp2, rr), yakından uzağa."""
    p = g["plan"]
    a, c = p["atr"], p["fiyat"]
    tum = sorted(g["destekler"] + g["direncler"], key=lambda m: m["alt"])
    sat = []
    for m in g["destekler"]:   # okuma_seviyeleri_v2: 4 ATR içinde, puan eşiğini geçenler, yakından uzağa
        giris = min(m["ust"], c)
        dip = min(m["dipler"]) if m.get("dipler") else m["alt"]
        stop = min(dip - O.V2_STOP_PAY_ATR * a, giris - BEKLE_STOP_MIN_ATR * a)
        yuk = [x["alt"] for x in tum if x["alt"] >= giris + a]
        tp1 = yuk[0] if yuk else None
        tp2 = yuk[1] if len(yuk) > 1 else None
        sat.append((m, giris, stop, tp1, tp2, _rr(giris, stop, tp1)))
    return sat


def durum2(g):
    for m, giris, stop, tp1, tp2, rr in bekleme_adaylari(g):
        if rr is not None and rr >= RR_MIN:
            return {"giris": giris, "stop": stop, "tp1": tp1, "tp2": tp2, "rr": rr, "bolge": (m["alt"], m["ust"]),
                    "bolge_m": m}
    return None


def banda_gelme_olasiligi(d, uzaklik_atr, gun=TETIK_GUN, bakis=OLASILIK_GUN):
    """Hissenin son `bakis` gününde, kapanıştan uzaklik_atr × ATR aşağıya `gun` iş günü içinde inme oranı.
    Yalnızca geçmiş (sonucu bilinen günler) kullanılır."""
    if uzaklik_atr <= 0:
        return 1.0
    lo, c, a = (d[k].to_numpy(float) for k in ("Low", "Close", "ATR"))
    n = len(c)
    bas = max(0, n - gun - bakis)
    say = top = 0
    for t in range(bas, n - gun):
        if not (a[t] > 0):
            continue
        top += 1
        say += lo[t + 1:t + 1 + gun].min() <= c[t] - uzaklik_atr * a[t]
    return say / top if top else None


def plan_karti(d, trend=None, bist=True, onceki=None, g=None, olasilik=True):
    """Dönüş: {durum 1–4, ad, kod, plan (giris/stop/tp1/tp2/rr/bolge) ya da None, neden, tekrar_bak, fikir, elinde,
    olasilik, g (v3 okuması)}."""
    if g is None:
        g = O.grafik_okuma_v3(d, trend, bist, onceki=onceki)
    p = g["plan"]
    a, c = p["atr"], p["fiyat"]
    y = lambda v: O._yuvarla(v, g["adim"]) if v is not None else None
    kart = {"g": g, "plan": None, "olasilik": None, "neden": "", "tekrar_bak": None}
    asagi = g["uzun_vade"] == "aşağı"
    pl = None
    if not asagi:
        for dr, f in ((1, durum1), (3, durum3), (2, durum2)):
            pl = f(g)
            if pl:
                kart["durum"] = dr
                break
    if not pl:
        kart["durum"] = 4
        if asagi:
            kart["neden"] = "Düşüş trendi: fiyat 200 günlük ortalamanın altında."
        elif g["sert_mum"] and not any(x[5] is not None and x[5] >= RR_MIN for x in bekleme_adaylari(g)):
            kart["neden"] = "Sert satış mumu ve risk/ödülü 2'yi geçen bekleme bandı yok."
        else:
            en = max((x for x in bekleme_adaylari(g) if x[5] is not None), key=lambda x: x[5], default=None)
            kart["neden"] = ("Risk/ödül 2'yi geçen bant yok" + (f" (en iyisi {O._bolge_yazi(en[0])}: 1:{O._o(en[5])})" if en else "")
                             + ".")
        ilk = (g["engel_once"] or g["satis"])
        s200 = float(d["SMA200"].iloc[-1]) if "SMA200" in d else float("nan")
        if asagi and s200 == s200:
            kart["tekrar_bak"] = y(s200)
        else:
            kart["tekrar_bak"] = y(ilk["ust"]) if ilk else None
    else:
        kart["plan"] = {k: (y(v) if isinstance(v, float) and k not in ("rr",) else v) for k, v in pl.items() if k != "bolge_m"}
        kart["plan"]["bolge"] = (y(pl["bolge"][0]), y(pl["bolge"][1]))
        kart["plan"]["rr"] = _rr(kart["plan"]["giris"], kart["plan"]["stop"], kart["plan"]["tp1"]) or pl["rr"]
        if kart["durum"] == 2 and olasilik:
            kart["olasilik"] = banda_gelme_olasiligi(d, (c - pl["giris"]) / a if a > 0 else 0)
    kart["kod"] = {1: "simdi_al", 2: "bekleme_emri", 3: "kirilimda_al", 4: "uzak_dur"}[kart["durum"]]
    kart["ad"] = DURUM_AD[kart["durum"]]
    kart["fikir"] = fikir_cumlesi(kart)
    kart["elinde"] = elinde_varsa(g, y)
    return kart


def fikir_cumlesi(k):
    p, f = k["plan"], O._f
    if k["durum"] == 1:
        return f"{f(p['stop'])} altında günlük kapanış gelirse plan bozulur."
    if k["durum"] == 2:
        return (f"Emir 10 iş günü geçerli; banda gelmezse işlem yok. Alındıktan sonra {f(p['stop'])} altına inerse "
                "plan bozulur (zarar kes).")
    if k["durum"] == 3:
        return f"Kırılımdan sonra {f(p['giris'])} altına geri kapanış gelirse sahte kırılımdır; çık."
    return (f"{f(k['tekrar_bak'])} üstünde günlük kapanış gelirse yeniden bakılır." if k["tekrar_bak"]
            else "Yeni bir dip ve tutunma oluşursa yeniden bakılır.")


def elinde_varsa(g, y):
    """Elinde olan için tut / azalt / sat ve seviye (ekran bilgisi, ölçülmedi)."""
    p, f = g["plan"], O._f
    des = g["destekler"]
    alt = des[0]["alt"] if des else None
    if g["uzun_vade"] == "aşağı":
        return ("sat", "Düşüş trendinde: " + (f"{f(y(alt))} altında kapanışta çık, " if alt else "") + "yükselişleri azaltma fırsatı say.")
    if g["kirilim"] or g["sert_mum"]:
        ne = "Dirençten dönüş" if g.get("kirilim") and g.get("kirilim_tur") == "direnc_donusu" else "Destek kırıldı"
        return ("azalt", f"{ne} / sert satış: bir kısmını azalt; " +
                (f"{f(y(alt))} altında günlük kapanışta kalanını sat." if alt else "altta güçlü destek yok, sıkı dur."))
    stop = p["stop"] if p.get("stop") else (y(alt - O.V2_STOP_PAY_ATR * p["atr"]) if alt else None)
    return ("tut", f"Tut; {f(stop)} altında günlük kapanışta çık." if stop else "Tut; altta net destek yok, sıkı izle.")


def lot(giris, stop, hesap, risk=RISK):
    """Hesabın %1'i riske: lot = hesap × risk / (giriş − stop), aşağı yuvarlanır."""
    if not hesap or giris is None or stop is None or giris <= stop:
        return 0
    return int(np.floor(hesap * risk / (giris - stop)))


SONUC_JSON = "plan_karti_istatistik.json"


def olcum_cumlesi(durum, ist):
    """'bu plan geçmiş veride ölçüldü / ölçülmedi' satırı (RAPOR_27)."""
    if durum == 4:
        return "Uzak dur bir alım planı değil; geçmişte ölçülen alım durumları için Araçlar → Canlı karne / RAPOR_27."
    if not ist or "gecti" not in ist:
        return "Bu plan geçmiş veride henüz ölçülmedi."
    z = [ist[d][str(durum)] for d in ("gelistirme", "dogrulama", "son_sinav")]
    fz = " / ".join("—" if x["fazla"] is None else O._y(x["fazla"], 2) for x in z)
    if ist["gecti"].get(str(durum)):
        return f"Bu plan türü geçmişte ölçüldü ve tuttu (RAPOR_27; endekse göre işlem başı {fz})."
    return (f"Bu plan türü geçmişte ölçüldü, endeksi geçmedi (RAPOR_27; endekse göre işlem başı {fz}): tek başına "
            "sinyal değil, seviye planı olarak kullan.")


def kart_metni(k, hesap=None, ist=None, sira=None):
    """Ekran için: {baslik, renk, ana, satirlar [(ad, değer)], fikir, elinde, sira, olcum}."""
    f, p = O._f, k["plan"]
    renk = {1: "poz", 2: "ai", 3: "turuncu", 4: "neg"}[k["durum"]]
    satir = []
    if k["durum"] == 1:
        ana = f"Fiyat güçlü destekte ({f(p['bolge'][0])}–{f(p['bolge'][1])}) ve tutunma onayı var."
        satir += [("Giriş", f(p["giris"]))]
    elif k["durum"] == 2:
        ana = (f"{f(p['bolge'][0])}–{f(p['bolge'][1])} bandına iner ve günlük kapanış {f(p['bolge'][0])} üstünde kalırsa "
               f"al (bekleme emri, 10 iş günü geçerli).")
        satir += [("Bekleme bandı", f"{f(p['bolge'][0])} – {f(p['bolge'][1])}"), ("Giriş", f(p["giris"]))]
    elif k["durum"] == 3:
        ana = (f"{f(p['giris'])} üstünde hacimli (ortalamanın ≥ 1,2 katı) günlük kapanış gelirse al; "
               "gelmezse işlem yok.")
        satir += [("Kırılım seviyesi", f(p["giris"]))]
    else:
        ana = k["neden"] + (f" Tekrar bakılacak yer: {f(k['tekrar_bak'])} üstünde günlük kapanış." if k["tekrar_bak"] else "")
    if p:
        satir += [("Zarar kes", f(p["stop"])), ("TP1", f(p["tp1"]))]
        if p.get("tp2"):
            satir.append(("TP2", f(p["tp2"])))
        satir.append(("Risk / ödül", f"1 : {O._o(p['rr'])}"))
        if k["durum"] == 2 and k.get("olasilik") is not None:
            satir.append(("10 günde banda gelme", f"%{round(100 * k['olasilik'])} (hissenin son 2 yılında)"))
        if hesap:
            satir.append(("Lot (hesabın %1'i riskte)", f"{lot(p['giris'], p['stop'], hesap):,}".replace(",", ".")))
    el = {"tut": "Tut", "azalt": "Azalt", "sat": "Sat"}[k["elinde"][0]]
    s = None
    if sira and sira.get("sira") is not None:
        s = f"{sira['liste_n']} hisse içinde {sira['sira']}. (ilk {sira['ilk_n']} alınır; testte tutan tek alım kuralı)"
    return {"baslik": k["ad"], "renk": renk, "ana": ana, "satirlar": satir, "fikir": k["fikir"],
            "elinde": (el, k["elinde"][1]), "sira": s, "olcum": olcum_cumlesi(k["durum"], ist)}
