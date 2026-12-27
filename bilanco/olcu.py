"""Ölçüler: tablodan kârlılık, borç, büyüme, nakit ve ucuzluk rakamları. Tek yerde hesaplanır; karne, usta listeleri, sektör tablosu ve yorum buradan okur.

"gerçek" = enflasyondan arındırılmış. TMS 29 uygulayan şirketin kârı ve özkaynağı zaten aynı paradadır; bankada ve tablosunu dolarla tutan şirkette büyüme enflasyona bölünür.
Verisi olmayan ölçü None kalır, sıfır yazılmaz.
"""
from __future__ import annotations

import statistics as st

from bilanco import enflasyon as E
from bilanco.tablo import BANKA, SANAYI, deger, son12


KAT_SINIR = 20.0


def b(a: float | None, c: float | None) -> float | None:
    return a / c if a is not None and c not in (None, 0) else None


def _top(*z: float | None) -> float | None:
    v = [q for q in z if q is not None]
    return sum(v) if v else None


def net_borc(t: dict, d=None, guc="kayit") -> float | None:
    if t["tur"] != SANAYI:
        return None
    d = d or t["son"]
    ek = t.get("guncel", {}) if d == t["son"] else {}
    g = lambda k: ek.get(k, deger(t, d, k, guc))
    borc = _top(g("fb_kisa"), g("fb_uzun"))
    return None if borc is None else borc - (g("nakit") or 0) - (g("fin_yat") or 0)


def yillar(t: dict, n: int = 10) -> list[int]:
    """Tamamlanmış ve yayımlanmış son n yıl, eskiden yeniye."""
    return [y for y, a in t["donem"] if a == 12][-n:]


def yil_serisi(t: dict, kalem: str, n: int = 10, guc="bugun") -> dict[int, float]:
    return {y: v for y in yillar(t, n) if (v := deger(t, (y, 12), kalem, guc)) is not None}


def favok(t: dict, d, guc="kayit") -> float | None:
    f, a = deger(t, d, "fvok", guc), deger(t, d, "amortisman", guc)
    return None if f is None or a is None else f + a


def roe_yil(t: dict, y: int) -> float | None:
    """Yılın özkaynak kârlılığı: kâr / yıl başı ile yıl sonunun ortalaması. TMS 29'da iki özkaynak da yıl sonunun parasıyla (gerçek oran); ötekilerde yayımlanan sayılarla (nominal)."""
    if t["endeksli"] and y == 2022:                                               # 2022 tabloları 2023 raporunda yeniden yazıldı, 2021 yazılmadı: yalnız yıl sonu özkaynağıyla
        k, s = (deger(t, (2022, 12), a, "kayit") for a in ("net", "ozkaynak"))
        return k / s if None not in (k, s) and s > 0 else None
    g = (y, 12) if t["endeksli"] and y >= 2023 else "kayit"
    k, s, o = (deger(t, d, a, g) for d, a in (((y, 12), "net"), ((y, 12), "ozkaynak"), ((y - 1, 12), "ozkaynak")))
    return k / ((s + o) / 2) if None not in (k, s, o) and s > 0 and s + o > 0 else None


def gercek_oran(t: dict, oran: float | None, y: int, a: int = 12) -> float | None:
    """Nominal getiriyi enflasyondan arındırır. TMS 29'da (2022 ve sonrası) oran zaten gerçektir. Tablosunu dolar ya da avroyla tutan sanayi şirketinde de lira enflasyonu düşülmez: özkaynağı
    kurla birlikte yeniden yazılır, oranı döviz bazında bir orandır. ABD'de olduğu gibi bırakılır."""
    if oran is None or t.get("para", "TRY") != "TRY" or (t["endeksli"] and y >= 2022) or (t["tur"] == SANAYI and not t["endeksli"]):
        return oran
    return (1 + oran) / (1 + E.yillik(y, a)) - 1


def gercek_roe_serisi(t: dict, n: int = 5) -> dict[int, float]:
    return {y: r for y in yillar(t, n) if (r := gercek_oran(t, roe_yil(t, y), y)) is not None}


def buyume(t: dict, kalem: str, d=None) -> float | None:
    """Yıl başından bugüne toplam, geçen yılın aynı dönemine göre; enflasyondan arındırılmış. Önceki dönem sıfır ya da eksiyse None."""
    d = d or t["son"]
    e, y = deger(t, (d[0] - 1, d[1]), kalem), deger(t, d, kalem)
    v = y / e - 1 if e is not None and y is not None and e > 0 else None
    return None if v is None or v > KAT_SINIR or (kalem == "satis" and v <= -1) else v      # yok denecek kadar küçük tabandan "bin kat büyüdü" çıkmasın


def _marj(pay: float | None, satis: float | None, tavan: float = 3.0) -> float | None:
    """Pay / satış; satışı yok denecek kadar az olan (yatırım ortaklığı) ya da eksi yazan şirkette None."""
    v = b(pay, satis) if satis and satis > 0 else None
    return v if v is not None and -tavan <= v <= tavan else None


def yillik_hiz(seri: dict[int, float], n: int) -> float | None:
    """Son n yılın bileşik yıllık büyümesi (uçlar artı olmalı)."""
    y = sorted(seri)
    if len(y) < n + 1 or seri[y[-1]] <= 0 or seri[y[-1 - n]] <= 0:
        return None
    return (seri[y[-1]] / seri[y[-1 - n]]) ** (1 / n) - 1


def hesapla(t: dict) -> dict:
    """Fiyattan bağımsız bütün ölçüler."""
    o = _hesapla(t)
    if "cb" in t:                                                                 # ABD: büyüme, son çeyreğin geçen yılın aynı çeyreğine göre değişimi (banka ve sigorta dâhil)
        for k, z in (("satis_buyume", "satis"), ("faaliyet_kar_buyume", "fvok"), ("kar_buyume", "net")):
            if k in o:
                o[k] = t["cb"].get(z)
    return o


def _hesapla(t: dict) -> dict:
    d, tr = t["son"], {**t["donem"][t["son"]], **t.get("guncel", {})}
    gecen = (d[0] - 1, d[1])
    o: dict = dict(tur=t["tur"], donem=d, endeksli=t["endeksli"], aktif=tr.get("aktif"), ozkaynak=tr.get("ozkaynak"), sermaye=tr.get("sermaye"))
    s = lambda k: son12(t, k)
    o["net"] = s("net")
    ko = [deger(t, d, "ozkaynak", d), deger(t, gecen, "ozkaynak", d)]
    if t["endeksli"]:
        o["roe"] = o["net"] / (sum(ko) / 2) if None not in (o["net"], *ko) and ko[0] > 0 and sum(ko) > 0 else None
    else:
        kn = [tr.get("ozkaynak"), t["donem"].get(gecen, {}).get("ozkaynak")]
        o["roe"] = o["net"] / (sum(kn) / 2) if None not in (o["net"], *kn) and kn[0] > 0 and sum(kn) > 0 else None
    o["roe_gercek"] = gercek_oran(t, o["roe"], *d)
    o["dovizli"] = t["tur"] == SANAYI and not t["endeksli"] and t.get("para", "TRY") == "TRY"      # tablosunu dolar ya da avroyla tutan şirket
    o["roe_yillar"] = gercek_roe_serisi(t)
    ny = yil_serisi(t, "net")
    o["kar_yili"], o["zarar_yili"] = len(ny), sum(v <= 0 for v in ny.values())
    o["net_yillar"] = ny
    nv = list(ny.values())
    o["kar3_buyume"] = sum(nv[-3:]) / sum(nv[:3]) - 1 if len(nv) >= 8 and sum(nv[:3]) > 0 else None      # Graham: baştaki ve sondaki üç yılın ortalaması
    o["kar_hiz"] = yillik_hiz(ny, 3)
    tm = [t["donem"][(y, 12)].get("temettu") for y in yillar(t)]
    o["temettu_yil"] = [sum(1 for v in tm if v and v < 0), sum(v is not None for v in tm)] if any(v is not None for v in tm) else None
    o["kar_buyume"], o["oz_buyume"] = buyume(t, "net"), (ko[0] / ko[1] - 1 if None not in ko and ko[1] > 0 else None)
    if t["tur"] == BANKA:
        kr, gk = tr.get("kredi"), t["donem"].get(gecen, {}).get("kredi")
        ort = lambda k: _top(tr.get(k), t["donem"].get(gecen, {}).get(k))
        o.update(satis=s("faaliyet_gelir"), satis_buyume=buyume(t, "faaliyet_gelir"), net_faiz=s("net_faiz"),
                 faiz_marji=b(s("net_faiz"), (ort("aktif") or 0) / 2 or None), gider_gelir=b(s("gider"), s("faaliyet_gelir")), karsilik_orani=b(s("karsilik"), (ort("kredi") or 0) / 2 or None),
                 kredi_mevduat=b(kr, tr.get("mevduat")), ozkaynak_aktif=b(tr.get("ozkaynak"), tr.get("aktif")), komisyon_gider=b(s("komisyon"), s("gider")), aktif_karlilik=b(o["net"], (ort("aktif") or 0) / 2 or None),
                 kredi_buyume=(1 + kr / gk - 1) / E.carpan(gecen, d) - 1 if kr and gk else None)
        return o
    o["satis"], o["satis_buyume"] = s("satis"), buyume(t, "satis")
    o["satis_hiz"] = yillik_hiz(yil_serisi(t, "satis"), 3)
    if t["tur"] != SANAYI:                                                       # sigorta
        o.update(hasar_prim=b(abs(s("hasar") or 0) or None, s("kazanilmis_prim")), teknik_kar=s("teknik_kar"), yatirim_gelir=s("yatirim_gelir"), ozkaynak_aktif=b(tr.get("ozkaynak"), tr.get("aktif")), net_marj=b(o["net"], o["satis"]))
        return o
    br, fv, am, isl, cap = s("brut"), s("fvok"), s("amortisman"), s("isletme_nakit"), s("capex")
    fa = None if fv is None or am is None else fv + am
    sbt = None if isl is None or cap is None else isl + cap                        # capex kaynakta eksi yazılır
    nb, borc = net_borc(t), _top(tr.get("fb_kisa"), tr.get("fb_uzun"))
    o.update(brut=br, fvok=fv, amortisman=am, favok=fa, isletme_nakit=isl, capex=cap, serbest=sbt, net_borc=nb, borc=borc, brut_marj=_marj(br, o["satis"], 1.0), favok_marj=_marj(fa, o["satis"]), fvok_marj=_marj(fv, o["satis"]), net_marj=_marj(o["net"], o["satis"]),
             net_borc_favok=b(nb, fa) if fa and fa > 0 else None, borc_ozkaynak=b(borc, tr.get("oz_toplam") or tr.get("ozkaynak")) if (tr.get("ozkaynak") or 0) > 0 else None, cari=b(tr.get("donen"), tr.get("kisa_yuk")),
             asit=b((tr.get("donen") or 0) - (tr.get("stok") or 0), tr.get("kisa_yuk")), nakit_donusum=b(isl, fa) if fa and fa > 0 else None, serbest_kar=b(sbt, o["net"]) if (o["net"] or 0) > 0 else None,
             faaliyet_kar_buyume=buyume(t, "fvok"), arge_pay=b(abs(s("arge") or 0) or None, o["satis"]), ihracat_pay=b(s("ihracat"), _top(s("ihracat"), s("yurtici"))), kur_pozisyon=b(tr.get("kur_pozisyon"), tr.get("ozkaynak")))
    fg = s("fin_gider")
    o["finansman_arti"] = fg is not None and fg >= 0                               # parasal kazanç faiz giderini aşmış: faiz karşılama hesaplanamaz
    o["faiz_karsilama"] = fv / -fg if fv is not None and fg is not None and fg < 0 else None
    kul = _top(tr.get("oz_toplam") or tr.get("ozkaynak"), borc)
    o["roce"] = b(fv, kul) if kul and kul > 0 else None
    isletme_ser = max(0.0, (tr.get("donen") or 0) - (tr.get("nakit") or 0) - (tr.get("fin_yat") or 0) - ((tr.get("kisa_yuk") or 0) - (tr.get("fb_kisa") or 0)))
    duran = (tr.get("maddi") or 0) + (tr.get("kullanim") or 0)
    o["roc"] = b(fv, isletme_ser + duran) if isletme_ser + duran > 0 else None      # Greenblatt: faaliyet kârı / (net işletme sermayesi + net duran varlık)
    vo = s("vergi_oncesi")
    o["faaliyet_payi"] = b(fv, vo) if vo and vo > 0 and fv is not None else None    # vergi öncesi kârın ne kadarı ana işten
    o["sahip_kazanci"] = None if None in (o["net"], am, cap) else o["net"] + am + cap  # Buffett 1986: kâr + amortisman − yatırım harcaması
    st1, st0 = deger(t, d, "stok", d), deger(t, gecen, "stok", d)
    o["uzun_borc_isletme"] = b(tr.get("fb_uzun"), max(1.0, (tr.get("donen") or 0) - (tr.get("kisa_yuk") or 0))) if tr.get("fb_uzun") is not None else None      # Graham: uzun vadeli borç net işletme sermayesini aşmasın
    o["stok_buyume"] = st1 / st0 - 1 if st0 and st1 is not None and st0 > 0 else None
    o["gm_pay"] = b(tr.get("yatirim_gm"), tr.get("aktif"))
    o["stok_pay"] = b(tr.get("stok"), o["satis"]) if o["satis"] and o["satis"] > 0 else None
    al1, al0 = deger(t, d, "alacak", d), deger(t, gecen, "alacak", d)
    o["alacak_buyume"] = al1 / al0 - 1 if al0 and al1 is not None and al0 > 0 else None
    fy = {y: r for y in yillar(t, 5) if (r := _marj(t["donem"][(y, 12)].get("brut"), t["donem"][(y, 12)].get("satis"), 1.0)) is not None}
    o["brut_marj_yillar"] = fy
    o["fvok_marj_yillar"] = {y: r for y in yillar(t, 5) if (r := _marj(t["donem"][(y, 12)].get("fvok"), t["donem"][(y, 12)].get("satis"))) is not None}
    o["para_istedi"] = [y for y in yillar(t, 3) if (t["donem"][(y, 12)].get("sermaye_artirim") or 0) > .01 * abs(t["donem"][(y, 12)].get("ozkaynak") or 1)]
    o["serbest_yillar"] = {y: v for y in yillar(t, 5) if None not in (i_ := deger(t, (y, 12), "isletme_nakit"), c_ := deger(t, (y, 12), "capex")) and (v := i_ + c_) is not None}
    o["f"] = f_skor(t)
    return o


def f_skor(t: dict) -> dict | None:
    """Piotroski'nin dokuz sorusu, son iki tam yıl. ABD'de yeni verilen yıllık bildirimin bazı satırları geç etiketlenir (DE 2026): o yıl hesaplanamıyorsa bir önceki yıla bakılır; yılı ekranda yazar."""
    return _f_skor(t, yillar(t, 3)) or (_f_skor(t, yillar(t, 3)[:-1]) if "cb" in t else None)


def _f_skor(t: dict, y: list[int]) -> dict | None:
    """Oranlar kullanıldığı için enflasyon karşılaştırmayı bozmaz."""
    if t["tur"] != SANAYI or len(y) < 2:
        return None
    a, c = t["donem"][(y[-2], 12)], t["donem"][(y[-1], 12)]
    if "satis" not in a or "satis" not in c:
        return None

    def oran(k, m, yon=1):
        u, v = b(c.get(k), c.get(m)), b(a.get(k), a.get(m))
        return None if u is None or v is None else yon * (u - v) > 0
    z = {"Şirket kâr etti": c["net"] > 0 if c.get("net") is not None else None, "Ana işinden nakit girdi": c["isletme_nakit"] > 0 if c.get("isletme_nakit") is not None else None,
         "Varlıklarını daha kârlı kullandı": oran("net", "aktif"), "Giren nakit, yazdığı kârdan büyük": c["isletme_nakit"] > c["net"] if None not in (c.get("isletme_nakit"), c.get("net")) else None,
         "Uzun vadeli borcun payı azaldı": oran("fb_uzun", "aktif", -1), "Kısa vadeli ödeme gücü arttı": oran("donen", "kisa_yuk"),
         "Ortaklardan yeni para istemedi": (c.get("sermaye_artirim") or 0) <= .01 * abs(c.get("ozkaynak") or 1), "Brüt kâr marjı arttı": oran("brut", "satis"), "Varlık başına satışı arttı": oran("satis", "aktif")}
    v = {k: bool(q) for k, q in z.items() if q is not None}
    return dict(puan=sum(v.values()), soru=len(v), maddeler=v, yil=y[-1]) if len(v) >= 7 else None


def carpan(o: dict, piyasa: float | None) -> dict:
    """Piyasa değerine bağlı ölçüler. Eksi ya da sıfır payda çarpan vermez."""
    p = lambda k: o.get(k) if o.get(k) is not None else None
    c: dict = dict(piyasa=piyasa)
    if not piyasa:
        return c
    art = lambda v: v if v is not None and v > 0 else None
    c["fk"], c["pddd"] = b(piyasa, art(p("net"))), b(piyasa, art(p("ozkaynak")))
    c["fs"] = b(piyasa, art(p("satis")))
    ny = list((o.get("net_yillar") or {}).values())[-3:]
    c["fk3"] = b(piyasa, art(sum(ny) / 3)) if len(ny) == 3 else None                # Graham: son üç yılın ortalama kârı (bugünkü parayla)
    if o["tur"] == SANAYI:
        fd = piyasa + p("net_borc") + (o.get("azinlik") or 0) if p("net_borc") is not None else None
        c["fd"], c["fd_favok"] = fd, b(fd, art(p("favok"))) if fd and fd > 0 else None
        c["fd_satis"] = b(fd, art(p("satis"))) if fd and fd > 0 else None
        c["kazanc_verimi"] = b(p("fvok"), fd) if fd and fd > 0 else None             # Greenblatt: faaliyet kârı / firma değeri
        c["nakit_verimi"], c["sahip_verimi"] = b(p("serbest"), piyasa), b(p("sahip_kazanci"), piyasa)
        c["net_nakit_pay"] = -p("net_borc") / piyasa if p("net_borc") is not None and p("net_borc") < 0 else None
    c["graham_carpim"] = c["fk"] * c["pddd"] if c["fk"] and c["pddd"] else None
    return c


def medyan(v: list) -> float | None:
    v = [q for q in v if q is not None]
    return st.median(v) if len(v) >= 3 else None
