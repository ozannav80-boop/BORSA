"""Yatırımcının soruları ve motorun cevapları (şartname bölüm 1 ve 4). Yalnız motorun nesnesini okur; yeni karar, fiyat ya da yüzde üretmez."""
from __future__ import annotations

from kurum import cumle, pazar
from kurum import yorum
from kurum.bicim import bolge, f, s, y

AILE = {"yapi": "piyasa yapısı", "trend": "trend", "momentum": "momentum", "hacim": "hacim", "goreli": "endekse göre güç"}


def _bas(m: str) -> str:
    return {"i": "İ", "ı": "I"}.get(m[0], m[0].upper()) + m[1:]


def _yalin(m: str) -> str:
    """Akış içinde yazılmış cümleyi tek başına okunur hale getirir."""
    for b in ("Buna karşın ", "Ama ", "Üstelik "):
        m = _bas(m[len(b):]) if m.startswith(b) else m
    return m.replace("geneli ise ", "geneli ").replace("geneli de ", "geneli ").replace("endeksin de ", "endeksin ")


@pazar.metin
@cumle.dogrula
def cevaplar(a: dict) -> list[tuple[str, str]]:
    pazar.ayarla(a)
    if not a["gecerli"]:
        return []
    o, k, sn, sv, kn = a["okuma"], a["karar"], a["senaryo"], a["seviyeler"], a["kanit"]
    ad = lambda q: ", ".join(AILE[z] for z in q)
    cr, ge, an = yorum._carpici(a), a["gecersizlik"], a["anlik"]
    u = kn["uyum"]
    dr = next((b for b in sv["direnc"] if b["sinif"] >= 1), None) or next(iter(sv["direnc"]), None)      # belirgin direnç yoksa ara direnç söylenir, soru boş geçilmez
    n = a["anlam"]
    p = next((q for q in n["planlar"] if q["yakin"]), None) or next(iter(n["planlar"]), None)      # yorumdaki ve karttaki planlarla aynı liste
    out = [("Hisse ne durumda?", f"{_bas(a['rejim']['ad'])}: {a['rejim']['neden']}."),
           ("Alıcılar mı, satıcılar mı daha güçlü?", "Alıcılar biraz daha güçlü." if 25 <= u < 50 else "Alıcılar belirgin güçlü." if u >= 50 else "Satıcılar belirgin güçlü." if u <= -50 else "Satıcılar biraz daha güçlü." if u <= -25 else "İki taraf dengede."),
           ("En önemli bulgu ne?", _yalin(cr[0]) if cr else "Bugün öne çıkan özel bir işaret yok."),
           ("Göstergeler aynı şeyi mi söylüyor?", " ".join(m for m in (f"Yukarıyı destekleyen: {ad(kn['arti'])}." if kn["arti"] else "", f"Aşağıyı destekleyen: {ad(kn['eksi'])}." if kn["eksi"] else "",
                                                               f"Kararsız: {ad(kn['notr'])}." if kn["notr"] else "", a["celiski"][0] if a["celiski"] else "Yani hepsi aynı yönü göstermiyor." if kn["arti"] and kn["eksi"] else "Belirgin bir çelişki yok.") if m))]
    if dr:
        yakin = n["yer"] in ("arada", "direnc") and n["ilk_direnc"] is dr
        ilk = sv["direnc"][0]
        out.append(("Fiyat nerede zorlanabilir?", (f"Önce {bolge(ilk)} ara direncinde, asıl olarak " if ilk is not dr else "") + f"{bolge(dr)} direncinde ({y(dr['uzaklik'], 1, True)}); {yorum.gecmis(dr)}." + (" Fiyat şu an tam oraya yakın." if yakin else "")))
    if a["eksik"] and k["karar"] != "AL":
        out.append(("Yükseliş için ne eksik?", f"{'; '.join(a['eksik'][:3])}."))
    if sn["asagi"]:
        ag = n["asagi"]                                                          # yorumdaki ve karttaki ilk uyarı fiyatıyla aynı söz (GUBRF 22.12.2026: kart 256,50, burası 244,30 diyordu)
        ilk_ = f"{f(ag['fiyat'])} altında günlük kapanış ilk uyarıdır; risk asıl " if ag and ag["rol"] == "ilk_uyari" and ag["fiyat"] > sn["asagi"]["kayip"] + 1e-9 else ""
        out.append(("Risk hangi fiyatta artar?", f"{ilk_}{f(sn['asagi']['kayip'])} altında günlük kapanışta." + (f" Sonraki destek {bolge(sn['asagi']['sonraki'])}." if sn["asagi"]["sonraki"] else " Altında yakın destek yok.")))
    if an and p and p.get("calisti"):
        out.append(("Şu anki fiyat alım için avantajlı mı?", f"İlk hedefe ({f(p['h1'])}) kadar {y(p['h1'] / a['fiyat'] - 1, 1)} yer, stopa ({f(p['stop'])}) kadar {y(1 - p['stop'] / a['fiyat'], 1)} risk var. "
                    + (f"Yalnız ilk hedefe bakarsan oran dar; plan ancak yarısı {f(p['h2'])} hedefine giderse riskine değer." if p["ro1"] < 1.5 else "Oran rahat, ama bu tek başına alım nedeni değildir.")))
    elif an:
        out.append(("Şu anki fiyat alım için avantajlı mı?", f"{_bas(yorum.yer_soz(a))}, {f(an['stop'])} fiyatına kadar {y(an['kayip'], 1)} risk var (1 lira riske {s(an['oran'])} lira).{yorum.ara_soz(a)} "
                    + ("O geçilmeden bu oran kâğıt üstünde kalır." if an["oran"] >= 1.5 and n["ara_yakin"] else "Oran rahat, ama bu tek başına alım nedeni değildir." if an["oran"] >= 1.5 else "Buradan almak riskine değmez.")))
    uz = n["uzama"]
    out.append(("Peşinden koşmak riskli mi?", "Evet: fiyat 20 günlük ortalamasından çok uzaklaştı." if uz == "cok" else "Biraz: fiyat ortalamasının belirgin üstünde." if uz == "biraz" else "Fiyat ortalamasından kopmuş değil; asıl risk yön ve seviyelerde."))
    if p:
        out.append(("Kâr nerede düşünülür?", f"{p['ad']} planında {f(p['h1'])} ve {f(p['h2'])}" + (f", güçlü sürerse {f(p['h3'])}." if p.get("h3") else ".") + " Önce direnç görülür, orada satış gelebilir."))
    else:
        out.append(("Kâr nerede düşünülür?", "Bugün kazancı riskine değen bir alım planı yok; bu yüzden satış yeri de yazmıyorum."))
    out.append(("Beklemek mi, fırsat kollamak mı?", yorum._durus(a)))
    if ge:
        out.append(("Bu görüş ne olursa değişir?", f"{f(ge['fiyat'])} {'altında' if ge['yon'] < 0 else 'üstünde'} günlük kapanış gelirse {ge['fiil']}." + (f" {yorum.kalkar_soz(ge, bas=True)}." if ge["doner"] and yorum.kalkar_soz(ge) else "") + ("" if ge["doner"] or (ge["yon"] < 0 and a["fiyat"] < o["ort"]["S200"]) else f" Ana yönün dönmesi için 200 günlük ortalama ({f(yorum.sn_fiyat(o['ort']['S200']))}) da {'aşılmalı' if ge['yon'] > 0 else 'kırılmalı'}.")))
    return out
