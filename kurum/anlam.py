"""Anlam listesi: hesaplanan fiyatların ve durumların NE DEMEK olduğu yalnız burada kararlaştırılır.

Kısa yorum, uzun anlatım, sorular, işlem planı kartı ve ekran bu nesneyi (a["anlam"]) okur; kendi eşiği ya da kendi kararı yoktur.
Aynı soruya iki yerde iki cevap verilmesin diye vardır (22.12.2026 okuması). tests/test_anlam.py metin modüllerinde ayrı eşik kurulmasını engeller.
"""
from __future__ import annotations

from kurum import olasilik, pazar, sebep
from kurum.bicim import bolge, f
from kurum.teknik import HACIM_KAT, UZAMA_ATR

YAKIN = 2.5               # ATR: "yakın destek / direnç" bundan yakın olandır
DIBINDE, DIBINDE_YUZDE = 0.75, 0.03   # ATR ve fiyatın payı, hangisi küçükse: "hemen altında / hemen üstünde / arasında sıkışık" (ASTOR 24.12.2026: günde %8 oynayan hissede %5 uzaktaki direnç "dibinde" sayılıyordu)
ORADA = 0.25              # ATR: fiyat geri çekilme yerine bu kadar yakınsa "oraya inip" değil "zaten orada" denir (TOASO 24.12.2026)
BUYUK_GUN = 1.2           # ATR: günün kendisi haberdir
BUYUK_HACIM = 2.0         # olağanın katı: söylenmeden geçilmez. Tek eşik: gucler.hacim de bunu okur (ISCTR 23.12.2026: %8,7 yükseliş 2,1 kat hacimle geldi, söylenmedi)
BANT_UCU = 0.1            # ATR: Bollinger bandına bundan yakın kapanış "dışında" değil "bandın ucunda"dır (ISCTR 23.12.2026: kapanış 12,21, bant 12,21)
TAZE_GUN, TUTMADI_GUN = 3, 10   # yapı kırılımı bu kadar gün "yeni", bu kadar gün "tutmadı" diye anılır
UZAMA = (1.5, UZAMA_ATR)   # ATR: 20 günlük ortalamadan uzaklık; üst sınır karar kuralındakiyle aynıdır
DUS_GUN = 0.5             # ATR: son gün bundan çok düştüyse "satışın hızı kesilmiş" denmez
DUS_5 = 2.5               # ATR: son 5 günde bundan çok düşen hisse "dinleniyor" sayılmaz, sert geri çekilmiştir
EPS = 1e-9

SOZ = {"ilk_uyari": "kapanış ilk uyarı olur", "destek_kaybi": "kapanışta risk artar", "bozulma": "kapanışta tablo bozulur"}
KART_SOZ = {"ilk_uyari": "altında günlük kapanış ilk uyarı", "destek_kaybi": "altında günlük kapanış ilk uyarı", "bozulma": "altında günlük kapanışta tablo bozulur"}


def planlar(a: dict) -> list[dict]:
    """Söylenebilecek planlar: kazancı riskine değen, bugünkü fiyata yakından uzağa. UZAK DUR'da plan yoktur; hiçbir metin alım yeri veremez."""
    if a["karar"]["karar"] == "UZAK DUR":
        return []
    sn = a["senaryo"]
    return sorted((p for p in (sn.get("yakin"), sn["cekilme"], sn["kirilim"]) if p and p["uygun"]), key=lambda p: (not p.get("calisti"), abs(p["uzaklik"])))


def plan_hali(kod: str, tetik: float, stop: float, ac: float, ust: float, alt: float, son: float) -> str:
    """Yazılmış bir planın sonraki günün mumuna göre hali: bekliyor, gecti (kırılım: şu an üstünde), geri (geçti, şu an altında), indi (geri çekilme yerine değdi), ustunde (değdi, gün yükselişle üstünde),
    bozuldu (stopun altında). Şartın geldiğini söylemez: o yalnız kapanışta ve motorda belli olur."""
    if kod == "yukari":
        return "gecti" if son > tetik + EPS else "geri" if ust > tetik + EPS else "bekliyor"
    return "bozuldu" if son < stop - EPS else "bekliyor" if alt > tetik + EPS else "ustunde" if son > tetik + EPS and son > ac + EPS else "indi"


def geldi_hali(stop: float, giris_ust: float, h1: float, ac: float, ust: float, alt: float) -> str | None:
    """Şartı son kapanışta gelen planın ertesi günkü hali; giriş o günün açılışıdır. yuksek: en çok alışın üstünde açıldı, girilmez; stop: fiyat stopa değdi, plan bitti; satis: ilk satış yerine değdi. Aynı gün ikisine de değdiyse
    stop sayılır (ölçümdeki gibi). BRSAN 30.12.2026: fiyat 666, stop 692,50 iken liste "alım şartı geldi" diyordu."""
    return "stop" if alt <= stop + EPS else "yuksek" if ac > giris_ust + EPS else "satis" if ust >= h1 - EPS else None


def yer_hali(a: dict, tetik: float, p: dict | None = None) -> str | None:
    """Son günün mumu geri çekilme yerine değip yükselişle üstünde bittiyse neden "şart geldi" denmiyor? yeni: yer o günün hareketiyle oluştu, dün başka yerdeydi (BIMAS 29.12.2026: 408,25 dün dirençti, fiyat aşağıdan
    gelip kırdı; bu bir geri çekilme değildir). eksik: yer dünküyle aynı, şart geldi ama kararın başka bir şartı eksik. Mum şartı sağlamıyorsa ya da plan zaten çalıştıysa None."""
    m, at = a["x"].iloc[-1], a["okuma"]["atr"]
    if (p and (p.get("calisti") or p.get("son_calisti"))) or not (m["Low"] <= tetik + EPS < m["Close"] and m["Close"] > m["Open"]):
        return None
    if p and p["kod"] == "yakin":
        return "yeni" if p["kuruldu"] == a["x"].index[-1] else None
    d = a.get("dun_yer")
    return "yeni" if d is None or abs(d - tetik) > KILIT_OYNA * at else "eksik"


def dun_plani(a: dict, dun: dict | None) -> dict | None:
    """Dün akşam yazılan planın gün içindeki hali; yalnız seans açıkken. Gün içinde seviyeler fiyatla oynar (ISCTR 28.12.2026: kırılım yeri 13,90 / 14,05 / 13,90), dün akşamki fiyat ise sabittir.
    hal: plan_hali."""
    if not a.get("canli") or not a["gecerli"] or not dun or not dun["gecerli"]:
        return None
    p = next((q for q in planlar(dun) if q["yakin"] and not q.get("calisti")), None)
    if not p:
        return None
    m, t = a["x"].iloc[-1], p["tetik"]
    return dict(plan=p, hal=plan_hali(p["kod"], t, p["stop"], m["Open"], m["High"], m["Low"], a["fiyat"]), ust=float(m["High"]), alt=float(m["Low"]), oynadi=not any(abs(q["tetik"] - t) < EPS for q in planlar(a)))


def bant_yeri(a: dict) -> str | None:
    """Son kapanış Bollinger bandının neresinde: ust / alt (dışında), ust_ucu / alt_ucu (tam kenarında), None (içinde)."""
    o, pay = a["okuma"]["ort"], BANT_UCU * a["okuma"]["atr"]
    ust, alt = a["fiyat"] - o["BBU"], o["BBL"] - a["fiyat"]
    return "ust" if ust > pay else "alt" if alt > pay else "ust_ucu" if ust >= -pay else "alt_ucu" if alt >= -pay else None


def ara_direncler(a: dict, bas: float, hedef: float | None) -> list[dict]:
    """bas ile hedef arasındaki dirençlerin HEPSİ. Kart, yorum, anlatım ve grafik aynı listeyi yazar (BIMAS 23.12.2026: iki direnç vardı, biri yazılıyordu)."""
    return [] if hedef is None else [b for b in a["seviyeler"]["direnc"] if bas - EPS <= b["alt"] and bas + EPS < b["ust"] < hedef]


def hesap_hedefi(a: dict, v: float | None) -> bool:
    """Satış yeri bir direnç mi, yoksa yalnız günlük oynamadan hesaplanan uzaklık mı? Kural hedefi girişten en çok 3 ve 5 ATR uzağa koyar."""
    pay = BANT_UCU * a["okuma"]["atr"]
    return v is not None and not any(b["alt"] - pay <= v <= b["ust"] + pay for b in a["seviyeler"]["direnc"] + a["okuma"]["direnc"])


def _dibinde(a: dict) -> float:
    """Bir yer fiyata en çok ne kadar uzaksa "hemen yanında" sayılır (fiyat birimi)."""
    return min(DIBINDE * a["okuma"]["atr"], DIBINDE_YUZDE * a["fiyat"])


def _dar_cikis(a: dict) -> int:
    """Sıkışmanın son gününde kapanış, önceki sıkışma günlerinin aralığından çıktı mı? +1 üstüne, -1 altına, 0 içinde (GLRMK 24.12.2026: tepeyi aşmışken "sıkışıyor" yazıyordu)."""
    oy, x = a["oynaklik"], a["x"]
    g = x.iloc[-oy["sikisma_gun"]:-1] if oy["sikisma"] and oy["sikisma_gun"] >= 2 else x.iloc[:0]
    c = float(x["Close"].iloc[-1])
    return 0 if not len(g) else 1 if c > float(g["High"].max()) + EPS else -1 if c < float(g["Low"].min()) - EPS else 0


def _gun(a: dict) -> float:
    c = a["x"]["Close"]
    return float(c.iloc[-1] / c.iloc[-2] - 1) if abs(c.iloc[-1] - c.iloc[-2]) >= BUYUK_GUN * a["okuma"]["atr"] else 0.0


def _olay(a: dict) -> dict | None:
    """Son yapı kırılımı ve bugünkü hali. hal: gecerli / tutmadi (fiyat geri döndü) / yeniden (dönmüştü, yeniden geçti) / bitti."""
    e = a["yapi"]["gunluk"]["son"]
    if not e:
        return None
    otede = (a["fiyat"] - e["seviye"]) * e["yon"] > 0
    hal = ("yeniden" if otede else "tutmadi") if e["basarisiz"] else "gecerli" if e["gecerli"] else "bitti"
    return dict(seviye=e["seviye"], yon=e["yon"], hal=hal, hacim=e["hacim"], taze=e["gun_once"] <= TAZE_GUN and hal == "gecerli" and f(e["seviye"]) != f(a["fiyat"]), anilir=e["gun_once"] <= TUTMADI_GUN and hal in ("tutmadi", "yeniden"))


DENEME_GUN = 5            # yukarı kırılım bu kadar gün içinde geri kapanırsa "yalancı" (olcum/trader_testi.py ile aynı süre, RAPOR_6)


def _kirilim(a: dict) -> dict | None:
    """Son TUTMADI_GUN gündeki son yukarı kırılım gerçek mi? hal: gun_ici (kırdı ama gün bitmedi) / gun_alti (gün içinde altına indi) / yalanci (ilk DENEME_GUN günde altında kapandı) / bozuldu (daha sonra altında kapandı)
    / yeniden (altında kapanmıştı, yeniden üstünde) / belirsiz (deneme süresi dolmadı) / tuttu. hacim_hal: destek / olagan / zayif / None. Yalnız kapanmış günler sayılır; bugünkü açık gün ayrıdır."""
    e = next((q for q in reversed(a["yapi"]["gunluk"]["olaylar"]) if q["yon"] > 0 and q["gun_once"] <= TUTMADI_GUN), None)
    if not e:
        return None
    n, p, fy, acik = e["gun_once"], e["seviye"], a["fiyat"], bool(a.get("canli"))
    alti = [bool(v < p) for v in a["x"]["Close"].iloc[len(a["x"]) - n:]]          # kırılımdan sonraki günler
    if acik and alti:
        alti = alti[:-1]
    if acik and (n == 0 or (fy < p and not (alti and alti[-1]))):
        hal = "gun_ici" if n == 0 else "gun_alti"
    elif fy < p:
        hal = "yalanci" if any(alti[:DENEME_GUN]) else "bozuldu"
    else:
        hal = "yeniden" if any(alti) else "belirsiz" if len(alti) < DENEME_GUN else "tuttu"
    h = e["hacim"]
    return dict(seviye=p, tarih=e["tarih"], hal=hal, gun=len(alti), hacim=h, hacim_hal=None if not h else "destek" if h >= HACIM_KAT else "zayif" if h < .9 else "olagan")


def _satis(a: dict, gun: float) -> str:
    """Düşen hissede satışın hali: 'sertlesti' / 'suruyor' / 'yavas'. 'Hızı kesilmiş' ancak MACD farkı son üç günde yükseldiyse ve son gün belirgin düşmediyse
    (ASTOR 22.12.2026: iki gün %10 düşerken; FROTO 22.12.2026: %3,5 düştüğü gün; ons altın 21.12.2026: momentum aşağı eğilirken öyle yazıyordu)."""
    c = a["x"]["Close"]
    dustu = c.iloc[-2] - c.iloc[-1] >= DUS_GUN * a["okuma"]["atr"]
    return "sertlesti" if gun < 0 else "yavas" if a["momentum"]["egim3"] > 0 and not dustu else "suruyor"


def _asagi(a: dict, pl: list[dict]) -> dict | None:
    """Aşağıda ilk söylenecek fiyat ve rolü. 'İlk uyarı' ancak gerçekten ilkse: hiçbir plan stopunun ve desteğin kaybının altında olamaz."""
    dn, asg = next((q for q in (a["birincil"], a["ikincil"]) if q and q["yon"] < 0), None), a["senaryo"]["asagi"]
    if not dn:
        return None
    gec = any(p["kod"] != "yukari" and dn["tetik"] < p["stop"] - EPS for p in pl) or bool(asg and dn["tetik"] < asg["kayip"] - EPS)
    rol = "bozulma" if gec else "destek_kaybi" if asg and abs(dn["tetik"] - asg["kayip"]) < EPS else "ilk_uyari"
    return dict(fiyat=dn["tetik"], rol=rol, hedef=dn["hedef"][0] if dn["hedef"] else None, uzak=dn["uzak"], bosluk=dn["bosluk"])


def _durus(a: dict, pl: list[dict]) -> str:
    k, o, sn = a["karar"], a["okuma"], a["senaryo"]
    eksik = k.get("eksik") or [""]
    if k["karar"] == "AL":
        return "al"
    if k["karar"] == "UZAK DUR":
        return "uzak_zayif" if k["neden"].startswith("hisse") else "uzak_yon"
    if "uzaklaştı" in eksik[0]:
        return "kovalama"
    if any(p["kod"] == "cekilme" and p["yakin"] for p in pl):
        return "alim_bekle"
    if "güçlü üçte birde" in " ".join(eksik) and o["ana"] > 0 and not sn["cekilme"]:
        return "guclu_degil"
    if any(p["kod"] == "yukari" for p in pl):
        return "kirilim_bekle"
    return "bekle" if pl else "plan_yok"


def _erken(a: dict) -> bool:
    """Ana yön henüz yukarıyken fiyat kısa ortalamaların altına indi mi? Yalnız sınandığı pazarda ve sınavı geçtiyse (PLAN.md 59). Karar değişmez; UZAK DUR'da zaten daha güçlü uyarı var."""
    return bool(pazar.etkin()["olculdu"] and a["okuma"]["ana"] > 0 and a["okuma"]["kisa"] < 0 and a["karar"]["karar"] != "UZAK DUR" and olasilik.erken_sinavi().get("gecti"))


def _tepki(a: dict) -> dict | None:
    """Ana yönü aşağı hissede kısa yönün hali (PLAN.md 61). None: ana yön aşağı değil ya da ölçülmemiş pazar. var: fiyat 20 günlük, Kaufman ve 50 günlük ortalamanın üstünde; esik: bunların en yükseği, yani
    işaretin geldiği ve kalktığı fiyat; gun: kaç gündür. Karar ve plan üretmez."""
    from kurum.teknik import yon
    if not pazar.etkin()["olculdu"] or a["okuma"]["ana"] >= 0:
        return None
    x, son = a["x"], a["x"].iloc[-1]
    v = [float(son[k]) for k in ("S20", "K21", "S50") if son[k] == son[k]]
    if not v:
        return None
    var, gun = a["okuma"]["kisa"] > 0, 0
    while var and gun < 60 and gun < len(x) - 1 and yon(x, len(x) - 1 - gun)[1] > 0:
        gun += 1
    return dict(var=var, gun=gun, esik=max(v))


DAR_KAR = .02             # alış–satış aralığında en iyi hâldeki net kazanç bundan azsa "dar, trade'e değmez" (THYAO 27.12.2026: en dipten en tepeye %1,6)
UC = .25                  # alış–satış aralığının alt ve üst dörtte biri: fiyat "alış tarafında" / "satış tarafında"


def _aralik(a: dict, d1: dict | None, r1: dict | None) -> dict | None:
    """Kısa trade aralığı: ilk destek (alış tarafı) ile ilk direnç (satış tarafı), ikisi de yakınsa. CCOLA 27.12.2026: destek 74,50–75,80, direnç 76,40–77,40. yer: fiyat aralığın neresinde.
    kar: desteğin dibinden alıp direncin tepesinde satınca, yani en iyi hâlde masraf sonrası getiri. sonra: destek bozulunca sıradaki destek.
    dar: en iyi hâl masrafa değmiyor ya da desteğin üstünden alıp direncin başında satmanın kazancı, destek bozulunca kaybedilenden küçük (TSLA 30.12.2026: 384,04'ten al, 385,39'da sat, 375,22'de çık; 1,35 için 8,82 risk)."""
    fy, at = a["fiyat"], a["okuma"]["atr"]
    if pazar.etkin().get("alinmaz") or not d1 or not r1 or fy - d1["ust"] > YAKIN * at or r1["alt"] - fy > YAKIN * at:
        return None
    k = (fy - d1["alt"]) / (r1["ust"] - d1["alt"])
    ds = a["seviyeler"]["destek"]
    kar = float(pazar.net_getiri(d1["alt"], r1["ust"]))
    return dict(alis=d1, satis=r1, yer="alis" if k <= UC else "satis" if k >= 1 - UC else "orta", kar=kar, dar=kar < DAR_KAR or r1["alt"] - d1["ust"] < d1["ust"] - d1["alt"] - EPS or float(pazar.net_getiri(d1["ust"], r1["alt"])) <= 0, sonra=ds[1]["ust"] if len(ds) > 1 else None)


def _roller(a: dict, pl: list[dict], asagi: dict | None) -> list[tuple[float, str, str]]:
    """[(fiyat, rol, ne demek)], yukarıdan aşağı. Aynı fiyat birden çok rol taşıyabilir."""
    out: list[tuple[float, str, str]] = []
    for p in pl:
        ad = p["ad"].lower()
        out += [(p["tetik"], "sart", f"{ad} planının {'şart' if p['kod'] == 'yukari' else 'bekleme'} fiyatı"), (p["h1"], "satis1", f"{ad}: ilk yarının satış yeri"),
                (p["h2"], "satis2", f"{ad}: kalanın satış yeri"), (p["stop"], "stop", f"{ad} planının stopu (değerse çık)")]
    asg, ge, tb = a["senaryo"]["asagi"], a["gecersizlik"], a.get("yeni_taban")
    if asagi:
        out.append((asagi["fiyat"], asagi["rol"], KART_SOZ[asagi["rol"]]))
    if asg:
        out.append((asg["kayip"], "kayip", f"altında günlük kapanışta {bolge(asg['bolge'])} desteği kaybedilmiş sayılır"))
    if ge:
        out.append((ge["fiyat"], "gorus", f"{'altında' if ge['yon'] < 0 else 'üstünde'} günlük kapanışta ana görüş {ge['fiil']}"))
    if tb:
        out.append((tb["alt"], "taban", "altında günlük kapanışta yeni taban bozulur"))
    return sorted(((float(v), r, m) for v, r, m in out), key=lambda q: -q[0])


KILIT_OYNA = 0.25         # ATR: izlenen fiyat bundan az kaydıysa "değişti" denmez


def _oynadi(eski: float, yeni: float, atr: float) -> bool:
    return abs(eski - yeni) > KILIT_OYNA * atr


def kilit_neden(a: dict, eski: float, yon: int, yeni: float | None = None) -> str:
    """Dün izlenen fiyat bugün neden izlenmiyor? gecildi: kapanış öbür yanına geçti; araya: fiyata daha yakın bir yer oluştu; yaklasti: hâlâ bir bölgenin kenarı ama fiyat dibinde, bir sonrakine bakılır;
    duruyor: bölge haritada, öne çıkan yer değişti; kalmadi: yeni mumla o kenar bölge olmaktan çıktı."""
    fy, at = a["fiyat"], a["okuma"]["atr"]
    if (fy - eski) * yon > EPS:
        return "gecildi"
    if yeni is not None and abs(yeni - fy) < abs(eski - fy):
        return "araya"
    kenar = [v for q in ("direnc", "destek") for b in a["seviyeler"][q] for v in (b["alt"], b["ust"])]
    if not any(abs(v - eski) <= KILIT_OYNA * at for v in kenar):
        return "kalmadi"
    return "yaklasti" if abs(fy - eski) <= _dibinde(a) else "duruyor"


def _kilit(a: dict, asagi: dict | None) -> dict:
    """İki kilit fiyat: yorumdaki, karttaki ve grafikteki yukarı kırılım fiyatı ile aşağıdaki ilk fiyat. ust: {fiyat, hedef, arada}; alt: {fiyat, rol, hedef, bosluk}."""
    kp = next((q for q in (a["birincil"], a["ikincil"], a["yollar"].get("kirilim")) if q and q["tur"] == "kirilim"), None)
    dr = a["seviyeler"]["direnc"]
    sonraki = kp and min((b["alt"] for b in dr if b["alt"] > kp["tetik"] + EPS), default=None)      # yolun hedefi eşiğin altında kalıp elendiyse üstteki direnç yine söylenir (OYAKC 14.07.2023: 14,58 varken "engel kalmaz")
    ust = dict(fiyat=kp["tetik"], hedef=kp["hedef"][0] if kp["hedef"] else sonraki) if kp else dict(fiyat=dr[0]["ust"], hedef=dr[1]["alt"] if len(dr) > 1 else None) if dr else None
    if ust:
        ust |= dict(aralar=ara_direncler(a, ust["fiyat"], ust["hedef"]), hesap=hesap_hedefi(a, ust["hedef"]))
    return dict(ust=ust, alt=asagi and dict(fiyat=asagi["fiyat"], rol=asagi["rol"], hedef=asagi["hedef"], bosluk=asagi["bosluk"]))


def _sebep(a: dict) -> dict | None:
    """Trendden bağımsız alım sebeplerinin hali (kurum/sebep.py). hal: firsat (yeterli sebep, fiyatta alıcı işareti var, kovalama değil) / uzak (sebep çok ama fiyat ortalamasından çok uzaklaşmış) / olaysiz (sebep çok ama fiyatta yeni alıcı işareti yok) / az / yok."""
    q = a.get("sebep")
    if not q:
        return None
    return dict(hal="firsat" if q["firsat"] else "yok" if not q["n"] else "az" if q["n"] < sebep.FIRSAT else "uzak" if q["olay"] else "olaysiz", var=q["var"], eksik=[k for k in sebep.KOD if k not in q["var"]], n=q["n"])


def _guclu(a: dict) -> dict | None:
    """Güçlü destek planı (kurum/destek_donus.py), yalnız söylenecek bir şey varsa. Motorun planı aynı desteğe kuruluysa yinelenmez."""
    q = a.get("guclu")
    if not q or not q["hal"] or any(abs(p["tetik"] - q["giris"]) <= ORADA * a["okuma"]["atr"] for p in planlar(a) if p["kod"] != "yukari" or p.get("calisti")):
        return None
    return q


def trade_hali(p: dict, fiyat: float, sisti: bool = False) -> str:
    """Planın alıcı için hali: geldi (şart tamamlandı) / bolgede (fiyat alış aralığında, dönüş onayı yok) / sisti (aralıkta ama fiyat ortalamasından çok uzak, kovalama) / gec (fiyat alış aralığının üstünde) /
    kirilim (kırılması beklenir) / alti (stopun altına inmiş)."""
    if p.get("calisti") or p.get("son_calisti"):
        return "geldi"
    if p["kod"] == "yukari":
        return "kirilim"
    return "gec" if fiyat > p["giris_ust"] + EPS else "sisti" if sisti and fiyat > p["stop"] + EPS else "bolgede" if fiyat > p["stop"] + EPS else "alti"


def sira(hal: str, uzak: float) -> tuple:
    """Birden çok plan varsa hangisi önce yazılır: şartı gelen, alış bölgesindeki, sonra fiyata en yakın olan. Kart, Plan, grafik ve ana sayfa listesi aynı sırayı kullanır
    (TUPRS 30.12.2026: liste %2 yukarıdaki 369'u, kart %5 aşağıdaki 342,75'i yazıyordu)."""
    return 0 if hal == "geldi" else 1 if hal == "bolgede" else 2, abs(uzak)


def destegin_alti(a: dict, stop: float | None) -> dict | None:
    """Stop bir desteğin İÇİNDEYSE o desteğin altı; değilse ya da stop yoksa ilk güçlü desteğin altı. Uzaklık motorun kendi stop payıdır (0,4 ATR). {bolge, fiyat, ic} ya da None."""
    from kurum.veri_motoru import adima_yuvarla
    ds, at = [b for b in a["seviyeler"]["destek"] if b["ust"] <= a["fiyat"] + EPS], a["okuma"]["atr"]
    ic = next((b for b in ds if stop is not None and b["alt"] < stop <= b["ust"] + EPS), None)
    b = ic or next((b for b in ds if b["sinif"] == 2), None)
    g = a.get("guclu") or {}
    v = b and (g["stop"] if g.get("hal") and abs(g["giris"] - b["ust"]) < 1e-9 else adima_yuvarla(b["alt"] - .4 * at, -1))      # aynı desteğin altı tek sayıdır
    return dict(bolge=b, fiyat=v, ic=ic is not None) if b and v > 0 and a["fiyat"] - v <= 2 * YAKIN * at and (stop is None or v < stop - EPS) else None


def _trade(a: dict, guclu: dict | None) -> list[dict]:
    """Plan bölümünün satırları: motorun planları (yakını varken uzağı yazılmaz), yoksa güçlü destek planı. simdi: bugünkü fiyattan alınsa masraf dahil 1 liralık riske kaç lira. Yeni yer, stop ya da karar üretmez."""
    from kurum.risk import _oran
    sis = a["okuma"]["uzama"] > UZAMA[1]
    pl = [p for p in planlar(a) if p["h1"] > a["fiyat"] + EPS and (p["yakin"] or p.get("calisti") or p.get("son_calisti"))]      # uzaktaki ya da satış yeri çoktan geçilmiş plan bugünün planı değildir (ENERY: 14,75'ten al, 15,63'te sat; fiyat 17,32)
    l = sorted(pl, key=lambda p: sira(trade_hali(p, a["fiyat"], sis), p["uzaklik"]))[:2]
    if not l and guclu:
        l = [dict(kod="guclu", ad="Güçlü destek", tetik=guclu["giris"], giris=guclu["giris"], giris_ust=guclu["en_cok"], stop=guclu["stop"], h1=guclu["h1"], h2=guclu["h2"], ro=guclu["oran"], lot=0, orada=False, yakin=True, calisti="cekilme" if guclu["hal"] == "dondu" else None, yer_hali=None)]
    out = []
    for p in l:
        h = trade_hali(p, a["fiyat"], sis)
        out.append(dict(p, hal=h, simdi=float(_oran(a["fiyat"], p["stop"], p["h1"], p["h2"])) if h in ("bolgede", "sisti", "gec") else None, alti=destegin_alti(a, p["stop"])))
    return out


def alis_altta(asagi: dict | None, tr: list[dict]) -> float | None:
    """Aşağıdaki uyarı fiyatı planın alış yerinin üstündeyse o alış yeri: fiyat oraya inerken önce uyarı gelir, ikisi birbirini yalanlamasın (META 30.12.2026: 711,68 altı "ilk uyarı", plan 692,65'ten alıyor)."""
    p = next((p for p in tr if p["kod"] != "yukari" and p["hal"] != "geldi"), None)
    return p["giris"] if p and asagi and asagi["fiyat"] > p["giris"] + EPS else None


def satis_yeri(tr: list[dict]) -> str:
    """Elinde olan nereye bakar? 'plan': planın alışı gerçekleşti ya da fiyat alış bölgesinde; 'direnc': plan daha başlamadı, önce ilk direnç gelir (AMGN 30.12.2026: fiyat 476,59, "satış yeri 507,92" yazıyor, 484'teki direnci atlıyordu)."""
    return "plan" if tr and tr[0]["hal"] in ("geldi", "bolgede", "sisti") else "direnc"


def baslik(a: dict, tr: list[dict], pl: list[dict]) -> str:
    """Kartın başlığı: hangi durumdayız? planın hali / uzakta (yalnız uzak plan var) / neden (kararın kendi nedeni)."""
    k = a["karar"]
    if k["karar"] != "BEKLE" or a.get("canli") and k.get("eksik") == ["günlük kapanış"]:
        return "neden"
    return tr[0]["hal"] if tr else "uzakta" if pl else "neden"


def kur(a: dict) -> dict:
    sv, fy, at, pl = a["seviyeler"], a["fiyat"], a["okuma"]["atr"], planlar(a)
    dr, ds = sv["direnc"], sv["destek"]
    r1, r2, d1 = dr[0] if dr else None, dr[1] if len(dr) > 1 else None, ds[0] if ds else None
    dib = _dibinde(a)
    ur, ud = r1 is not None and r1["alt"] - fy <= dib, d1 is not None and fy - d1["ust"] <= dib
    for p in (a["senaryo"].get("cekilme"), a["senaryo"].get("yakin")):
        if p:
            p["yer_hali"] = yer_hali(a, p["tetik"], p)
            p["orada"] = not (p.get("calisti") or p.get("son_calisti")) and abs(fy - p["tetik"]) <= ORADA * at
    asagi, hk = _asagi(a, pl), a["okuma"]["hacim"]
    gun = _gun(a)
    c = a["x"]["Close"]
    gd = _guclu(a)
    ara = a["anlik"] and a["anlik"]["ara"]
    tr = _trade(a, gd)
    return dict(destek_alti=destegin_alti(a, None), guclu=gd, trade=tr, alis_altta=alis_altta(asagi, tr), satis_yeri=satis_yeri(tr), baslik=baslik(a, tr, pl), sebep=_sebep(a), erken=_erken(a), tepki=_tepki(a), aralik=_aralik(a, d1, r1), kirilim=_kirilim(a), kilit=_kilit(a, asagi), kilit_oynadi=_oynadi, kilit_neden=kilit_neden, sert_5=bool(c.iloc[-6] - c.iloc[-1] > DUS_5 * at), ara_yakin=bool(ara and ara["alt"] - fy <= dib), dar_cikis=_dar_cikis(a), planlar=pl, gun=gun, satis=_satis(a, gun), hacim_kat=hk if hk and hk >= BUYUK_HACIM else None, olay=_olay(a),
                ilk_direnc=r1, ikinci_direnc=r2, ilk_destek=d1, yakin_destek=d1 if d1 and fy - d1["ust"] <= YAKIN * at else None,
                uzama="cok" if a["okuma"]["uzama"] > UZAMA[1] else "biraz" if a["okuma"]["uzama"] > UZAMA[0] else "yok",
                yer="arada" if ur and ud else "direnc" if ur else "destek" if ud else "bos", asagi=asagi, gorus=a["gecersizlik"], durus=_durus(a, pl), roller=_roller(a, pl, asagi),
                alim=next((p for p in pl if p["kod"] == "cekilme" and p["yakin"] and not p.get("calisti") and a["okuma"]["ana"] >= 0), None), izle=next((p for p in pl if p["kod"] == "yakin"), None))
