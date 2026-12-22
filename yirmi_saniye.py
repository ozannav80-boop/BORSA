"""20 saniyede hisse: YouTube analisti gibi kısa anlatım, senaryo oklu grafik ve işlemcinin kontrol listesi.

Bütün seviyeler ve planlar seviye_haritasi'ndan gelir (ANA/ARA, güç, teknikler). Alttaki eski bölümler tepki_motoru ile hesaplar; sayılar
farklı olabilir ve kartta bu yazılır.
Karar üretmez, a.karar değişmez. Koşul cümleleri tahmin değil, 'şu olursa şu yapılır' planıdır. Yatırım tavsiyesi değildir.
"""
import json
from html import escape as _e

import pandas as pd

import kontrol_listesi as K
import seviye_haritasi as SH
import tepki_motoru as TM
import uzun_vade as UV
from analiz_motoru import KIRILIM_HACIM, naif, yuvarla
from vade_ekran import _k

EN_COK_KELIME = 75
RENK = {"yukari": "#22ab94", "cekilme": "#4c8dff", "asagi": "#f23645"}


def _ara(b):
    return _k(b["alt"]) if b["alt"] == b["ust"] else f"{_k(b['alt'])}–{_k(b['ust'])}"


def _engel(x, giris, hedef, atr):
    """Girişle ilk hedef arasındaki ilk ortalama: yolda takılabileceği yer."""
    c = x["Close"].astype(float)
    ort = [(float(c.iloc[-n:].mean()), n) for n in (50, 100, 200) if len(c) >= n]
    ort = sorted(z for z in ort if giris + 0.25 * atr < z[0] < hedef - 0.25 * atr)
    return ort[0] if ort else None


def _ham_ortalama(ham, a):
    """TradingView ile aynı ortalamalar (temettü düzeltmesiz fiyat). Fiyat ya da gün uyuşmuyorsa None: düzeltmeli fiyat kullanılır."""
    try:
        h = ham[["Open", "High", "Low", "Close"]].dropna()
        h.index = pd.DatetimeIndex(h.index).tz_localize(None).normalize()
        h = h[h.index <= a.tarih]
        if h.index[-1] == a.tarih and abs(float(h["Close"].iloc[-1]) / a.fiyat - 1) < 0.005:
            return SH.ortalamalar(h["Close"].astype(float))
    except Exception:
        pass
    return None


def topla(a, x, endeks, evren=None, sermaye=100_000.0, ham=None):
    """Ekranın bütün verisi. Hesaplanamazsa None."""
    if not a.veri.get("yeterli"):
        return None
    x, bist = naif(x), a.sembol.endswith(".IS")
    x = x[x.index <= a.tarih]
    if not len(x) or x.index[-1] != a.tarih:
        return None
    xu = naif(endeks)["Close"]
    xu = xu[xu.index <= a.tarih]
    ort = _ham_ortalama(ham, a) or SH.ortalamalar(x["Close"].astype(float))
    h = SH.harita(x, a.atr, a.seviyeler.get("hepsi"), bist, ort)
    pl, kirmizi = SH.planlar(h, bist), a.piyasa.get("isik") == "kirmizi"
    adet = {}
    for k, p in pl.items():
        n = TM.lot(p["giris"], p["zarar_kes"], sermaye, carpan=TM.KIRMIZI_CARPAN if kirmizi else 1.0)
        adet[k] = {"uygun": n, "zayif": n // 2, "degmez": 0}[p["derece"]]
    zemin = pl["tepki"]["bolge"] if "tepki" in pl else next((b for b in h["destek"] if b["guc"] != "Zayıf"), None)
    sonraki = next((b for b in h["destek"] if zemin and b["ust"] <= zemin["alt"] - 0.3 * a.atr and b["guc"] != "Zayıf"), None)
    oran = max((p["net_ro_kar"] or 0 for p in pl.values()), default=None)
    isik = K.isiklar(K.seriler(x, xu).iloc[-1], K.guc_yuzdesi(evren, xu, a.sembol, x), oran)
    bg = a.baglam or {}
    return dict(x=x, ort=ort, pl=pl, h=h, zemin=zemin, sonraki=sonraki, isik=isik, yesil=sum(z[1] is True for z in isik),
                uyari=K.uyarilar(x, bg.get("bilanco"), bg.get("temettu")), adet=adet, gosterge=SH.gosterge_satirlari(x, ort),
                hacim_esik=float(x["Volume"].astype(float).tail(20).mean()) * KIRILIM_HACIM, kirmizi=kirmizi, hafta=_hafta(a, x))


def _hafta(a, x):
    """Haftalık işlemci için iki cümle: ne zaman güçlenir, ne zaman bozulur (haftalık kapanış)."""
    try:
        u = UV.uzun_vade(x, a, a.sembol.endswith(".IS"))
    except Exception:
        return None
    ev, out = u["evre"], []
    s30 = yuvarla(ev["s30"], a.sembol.endswith(".IS")) if ev else None
    if u["haftalik_direnc"]:
        out.append(f"cuma kapanışı {_k(u['haftalik_direnc'][0]['ust'])} üstünde olursa yükseliş güçlenir")
    elif s30 and a.fiyat < s30:
        out.append(f"cuma kapanışı {_k(s30)} üstünde olursa toparlanma başlar")
    if u["iptal"] and (a.fiyat - u["iptal"]) / a.fiyat <= 0.15:
        out.append(f"{_k(u['iptal'])} altında olursa haftalık görünüm bozulur")
    elif s30 and s30 < a.fiyat:
        out.append(f"{_k(s30)} altında olursa haftalık görünüm zayıflar")
    return ", ".join(out) or None


def baslik(a, t):
    """(ne yapmalı, renk): tek satırlık cevap. Panel kararıyla çelişemez."""
    g, pl = a.karar["giris"], t["pl"]
    if g == "UZAK DUR":
        return "UZAK DUR", RENK["asagi"]
    if g == "ŞARTLAR TAMAM":
        return "ŞARTLAR TAMAM (gözlem, kazancı kanıtlanmadı)", "#f5b942"
    iyi = [p for p in pl.values() if p["derece"] != "degmez"]
    if not iyi:
        if "tepki" in pl and "tetik" in pl:
            return f"BEKLE, {_k(pl['tepki']['bolge']['ust'])} desteği ile {_k(pl['tetik']['bolge']['alt'])} direnci arasında yer dar", "#f5b942"
        return "BEKLE, şu an kazançlı bir yer yok", "#f5b942"
    p = max(iyi, key=lambda z: z["net_ro_kar"])
    return (f"BEKLE, {_ara(p['bolge'])} bölgesine çekilmesini izle" if p["kod"] != "tetik" else f"BEKLE, {_k(p['giris'])} üstü kapanışı izle"), "#f5b942"


def _hedef(p):
    return f"hedef {_k(p['hedef1'])}" + (f", sonra {_k(p['hedef2'])}" if p["hedef2"] > p["hedef1"] else "")


def konusma(a, t):
    """Analistin söyleyeceği 4-5 kısa cümle (en çok EN_COK_KELIME kelime)."""
    ad, pl, dr = a.sembol.removesuffix(".IS"), t["pl"], [b for b in t["h"]["direnc"] if b["guc"] != "Zayıf"]
    ok, dur = {z[0]: z[1] for z in t["isik"]}, a.karar["giris"] == "UZAK DUR"
    c = t["x"]["Close"].astype(float)
    buyuk, ustte = ok["Büyük yön (haftalık)"], c.iloc[-1] > c.tail(50).mean()
    hal = ("yönü yukarı" if buyuk and ok["Kısa yön (günlük)"] else "büyük yönü yukarı, kısa vadede toparlanıyor" if buyuk and ustte else
           "büyük yönü yukarı, kısa vadede dinleniyor" if buyuk else "toparlanıyor ama büyük yönü henüz yukarı dönmedi" if ustte else "zayıf, yönü yukarı değil")
    out = [f"{ad} {_k(yuvarla(a.fiyat))} lira, {hal}" + ("; borsa destekliyor." if ok["Borsa"] else "; borsa zayıf.")]
    if "tetik" in pl:
        p = pl["tetik"]
        out.append(f"{_k(p['giris'])} üstünde güçlü hacimle kapatırsa {_hedef(p)}"
                   + {"uygun": ".", "zayif": "; kazanç yeri orta" + ("." if dur else ", girilirse en çok yarım miktar."), "degmez": "; ama yer dar, oradan alınmaz."}[p["derece"]]
                   + (f" Stop {_k(p['zarar_kes'])}." if p["derece"] != "degmez" and not dur else ""))
    elif dr:
        out.append(f"Yukarıda ilk engel {_ara(dr[0])}.")
    if "tepki" in pl:
        p = pl["tepki"]
        out.append(f"{_ara(p['bolge'])} bölgesine çekilip yeşil kapatırsa "
                   + {"uygun": "izlenecek yer orası" if dur else "giriş için izlenecek yer orası", "zayif": "tepki izlenir" if dur else "tepki izlenir, girilirse en çok yarım miktar",
                      "degmez": f"yükseliş sürer, ama {_k(p['hedef1'])} direnci yakın, kazanç riske değmez"}[p["derece"]]
                   + (f": hedef {_k(p['hedef1'])}, stop {_k(p['zarar_kes'])}." if p["derece"] != "degmez" else "."))
    if t["zemin"]:
        out.append(f"{_k(t['zemin']['alt'])} altında kapatırsa " + ("bu plan biter" if "tepki" in pl else "görünüm bozulur")
                   + (f", sıradaki destek {_ara(t['sonraki'])}." if t["sonraki"] else ", altında yakın destek yok."))
    else:
        out.append("Altında yakın güçlü destek yok, düşerse nerede duracağı belli değil.")
    out.append({"UZAK DUR": "Şu an uzak durulur.", "ŞARTLAR TAMAM": "Şartlar tamam, stopsuz girilmez."}.get(a.karar["giris"], "Şimdilik beklenir, ortadan alınmaz."))
    return out


def _sans(a, t, v):
    """Fiyat v'ye ne sıklıkla iner: geçmişte aynı uzaklığa 10 işlem gününde inilen günlerin oranı."""
    return f"%{K._f(100 * (1 - v / a.fiyat))} aşağıda; geçmişte bu kadar uzağa 10 günde 100'de {100 * SH.ulasma((a.fiyat - v) / a.atr):.0f} kez inilmiş."


def _asagi_notu(a, t):
    z = t["sonraki"]
    return f"Sıradaki destek {_ara(z)} ({z['guc'].lower()}). {_sans(a, t, z['ust'])}" if z else "Altında yakın güçlü destek yok."


def senaryolar(a, t):
    """[{yon, eger, sonra, sayilar, not}]: üç dal, her biri tek bakışta okunur."""
    out, pl = [], t["pl"]
    dur = a.karar["giris"] == "UZAK DUR"
    for kod, yon in (("tetik", "yukari"), ("tepki", "cekilme")):
        if kod not in pl:
            continue
        p, b = pl[kod], pl[kod]["bolge"]
        eng = _engel(t["x"], p["giris"], p["hedef1"], a.atr)
        eger = (f"{_k(p['giris'])} üstünde kapanır ve hacim {K._f(t['hacim_esik'] / 1e6)} milyon lotu geçerse" if kod == "tetik"
                and t["hacim_esik"] >= 1e6 else f"{_k(p['giris'])} üstünde ve en az 1,2 kat hacimle kapanırsa" if kod == "tetik"
                else f"{_ara(b)} arasına iner ve {_k(b['ust'])} üstünde yeşil kapanırsa")
        n = t["adet"][kod]
        sans = _sans(a, t, p["giris"]) if kod == "tepki" else None
        yolda = f"Yolda {_k(yuvarla(eng[0]))} var ({eng[1]} günlük ortalama), takılabilir." if eng else None
        out.append(dict(yon=yon, ad="Yukarı kırarsa" if kod == "tetik" else "Geri çekilirse", eger=eger, derece=p["derece"],
                        sonra="ALMA, kazanç yeri dar" if p["derece"] == "degmez" else "HENÜZ ALMA, önce UZAK DUR kararı kalkmalı" if dur else
                        "GÖZLEM: olursa giriş yeri ertesi günün açılışı" if p["derece"] == "uygun" else "GÖZLEM, oran orta: girilirse en çok yarım miktar",
                        giris=p["giris"], stop=p["zarar_kes"], h1=p["hedef1"], h2=p["hedef2"], oran=p["net_ro_kar"],
                        adet=n, kayip=n * (p["giris"] - p["zarar_kes"]),
                        notu=" ".join(z for z in (sans, yolda) if z) or None))
    if t["zemin"]:
        z = t["zemin"]
        out.append(dict(yon="asagi", ad="Aşağı kırarsa", eger=f"{_k(z['alt'])} altında kapanırsa", sonra="ALMA, plan bitti" if "tepki" in pl else "ALMA, görünüm bozuldu",
                        notu=_asagi_notu(a, t)))
    return out


def gozlem_notu(t):
    """Ölçümü geçmeyen plan AL gibi okunmasın (CLAUDE.md). Bütün planlar geçmişse ya da plan yoksa None."""
    if all((p.get("olcum") or {}).get("gecti") for p in t["pl"].values()):
        return None
    return "Bu planlar geçmiş verideki başarı sınavını geçmedi. Al sinyali değil, yalnız gözlemdir."


def elinde_varsa(a, t):
    """Eldeki hissenin çıkış fiyatı; yeni alımın stopu daha aşağıdaysa farkın nedeni de yazılır."""
    ip = a.karar.get("iptal_kisa")
    if not ip:
        return None
    p = t["pl"].get("tepki")
    fark = p and p["derece"] != "degmez" and a.karar["giris"] != "UZAK DUR" and p["zarar_kes"] < ip
    return (f"gün {_k(ip)} altında kapanırsa çık."
            + (f" Aşağıdan yeni girenin stopu ayrıdır ({_k(p['zarar_kes'])}), çünkü daha ucuza girer." if fark else ""))


def _grafik(a, t, sen):
    """Tarayıcıda çizilecek veri: mumlar, analistin kullandığı ortalamalar ve bantlar, seviye bölgeleri, olası yollar."""
    x, z, f = t["x"], t["zemin"], a.fiyat
    son = x.tail(60)
    r = lambda v: None if pd.isna(v) else round(float(v), 4)
    mum = [[f"{i:%d.%m}", r(q.Open), r(q.High), r(q.Low), r(q.Close)] for i, q in son.iterrows()]
    cizgi = [dict(r=rk, w=w, v=[r(v) for v in t["ort"][k].tail(len(son))]) for k, rk, w in CIZGI if len(t["ort"][k]) >= len(son)]
    seviye = [dict(a=b["alt"], u=b["ust"], ana=b["tur"] == "ANA", r=RENK["yukari"] if y == "destek" else RENK["asagi"], t=_ara(b),
                   k=2 if b["guc"] in ("Güçlü", "Çok güçlü") else 1)
              for y in ("destek", "direnc") for b in SH.gosterilecek(t["h"][y]) if b["guc"] != "Zayıf" and b["uzak"] <= 4]
    yol, s = [], {q["yon"]: q for q in sen}
    if "yukari" in s:
        q = s["yukari"]
        yol.append(dict(renk=RENK["yukari"], n=[f, q["giris"], q["giris"] - 0.25 * a.atr, q["h1"], q["h2"]]))
    if "cekilme" in s:
        yol.append(dict(renk=RENK["cekilme"], n=[f, (z["alt"] + z["ust"]) / 2, s["cekilme"]["h1"]]))
    if z:
        yol.append(dict(renk="#f5b942", n=[f, z["alt"] - 0.4 * a.atr, t["sonraki"]["ust"] if t["sonraki"] else z["alt"] - 1.5 * a.atr]))
    return dict(mum=mum, cizgi=cizgi, yol=yol, seviye=seviye, fiyat=f, fiyat_t=_k(yuvarla(f)))


CIZGI = (("bb_ust", "#5b8def", 1), ("bb_alt", "#5b8def", 1), ("sma20", "#e8e8e8", 1.2), ("kaufman", "#ffeb3b", 2), ("sma50", "#2fae4e", 1.6),
         ("sma100", "#5566ff", 1.6), ("sma200", "#e0483f", 1.8))


def _merdiven(a, t):
    """Yukarıdan aşağıya bütün seviyeler: fiyat, ANA/ARA, güç, teknikler."""
    def sira(b, y):
        n = {"Zayıf": 1, "Orta": 2, "Güçlü": 3, "Çok güçlü": 4}[b["guc"]]
        return (f"<tr class={y}><th scope=row>{_ara(b)}<small>%{K._f(b['yuzde'])} {'yukarıda' if y == 'dr' else 'aşağıda'}</small></th>"
                f"<td><b class={b['tur'].lower()}>{b['tur']}</b></td><td class=gc><span aria-hidden=true>{'●' * n}{'○' * (4 - n)}</span><br>{b['guc']}</td>"
                f"<td>{_e(', '.join(b['teknik']))}</td></tr>")
    ust = "".join(sira(b, "dr") for b in reversed(SH.gosterilecek(t["h"]["direnc"])))
    alt = "".join(sira(b, "ds") for b in SH.gosterilecek(t["h"]["destek"]))
    return ("<h3>Destek ve dirençler</h3><table><thead><tr><th>Fiyat</th><th>Tür</th><th>Güç</th><th>Hangi teknikler burada?</th></tr></thead><tbody>"
            f"{ust or '<tr><td colspan=4>Üstte direnç yok, fiyat zirvede.</td></tr>'}<tr class=sm><td colspan=4>Şimdi {_k(yuvarla(a.fiyat))}</td></tr>"
            f"{alt or '<tr><td colspan=4>Altta destek yok.</td></tr>'}</tbody></table>"
            f"<p class=g>Güç, kaç tekniğin aynı yerde buluştuğudur; tutma garantisi değildir.{_e(SH.olcum_metni())}</p>")


def html(a, x, endeks, evren=None, sermaye=100_000.0, ham=None):
    t = topla(a, x, endeks, evren, sermaye, ham)
    if not t:
        return None
    bas, renk = baslik(a, t)
    soz, sen = konusma(a, t), senaryolar(a, t)
    kart = ""
    for s in sen:
        sayi = ""
        if "giris" in s and s["derece"] != "degmez" and a.karar["giris"] != "UZAK DUR":
            sayi = (f"<dl><div><dt>Giriş</dt><dd>{_k(s['giris'])}</dd></div><div><dt>Stop</dt><dd class=k>{_k(s['stop'])}</dd></div>"
                    + (f"<div><dt>Yarısını sat</dt><dd class=y>{_k(s['h1'])}</dd></div><div><dt>Kalanını sat</dt><dd class=y>{_k(s['h2'])}</dd></div></dl>"
                       if s["h2"] > s["h1"] else f"<div><dt>Hedefte sat</dt><dd class=y>{_k(s['h1'])}</dd></div></dl>") +
                    f"<p class=g>{_bin(s['adet'])} adet; stop çalışırsa kayıp yaklaşık {_bin(s['kayip'])} TL. "
                    f"1 lira riske {K.oran_yaz(s['oran'])} lira kazanç yeri.</p>")
        kart += (f"<section style='--r:{RENK[s['yon']]}'><h3>{_e(s['ad'])}</h3><p>{_e(s['eger'])}</p><p class=s>{_e(s['sonra'])}</p>{sayi}"
                 + (f"<p class=g>{_e(s['notu'])}</p>" if s.get("notu") else "") + "</section>")
    im = {True: ("✓", "var", "tamam"), False: ("✕", "yok", "eksik"), None: ("–", "bos", "kararsız ya da bilinmiyor")}
    li = lambda z: "".join(f"<li class={im[d][1]}><i aria-label={im[d][2]}>{im[d][0]}</i><span><b>{_e(ad)}</b> {_e(m)}</span></li>" for ad, d, m in z)
    ol = SH.plan_metni([p["derece"] for p in t["pl"].values()])
    govde = (f"<header><div><b>{_e(a.sembol.removesuffix('.IS'))}</b> <span>{_k(yuvarla(a.fiyat))} TL, {a.tarih:%d.%m.%Y} kapanışı</span></div>"
             f"<h2 style='color:{renk}'>{_e(bas)}</h2></header>"
             f"<div class=soz><p>{_e(' '.join(soz))}</p><button id=oku type=button>▶ Sesli dinle</button></div>"
             "<div id=g role=img aria-label='Son 60 gün ve olası yollar'></div>"
             "<p class=g>Kesikli oklar tahmin değil, olası yollardır. Hangisi olursa aşağıdaki kutusuna bak. Dolu bölge ANA, kesikli bölge ARA seviye.</p>"
             "<p class=g>Çizgiler: <i style='color:#e8e8e8'>20 günlük</i>, <i style='color:#ffeb3b'>Kaufman 21</i>, <i style='color:#2fae4e'>50 günlük</i>, "
             "<i style='color:#8590ff'>100 günlük</i>, <i style='color:#ff6f66'>200 günlük</i>, <i style='color:#7da6f5'>Bollinger</i></p>"
             f"{_merdiven(a, t)}<h3>Şu olursa şunu yap</h3>"
             + (f"<p class=g><b>Gözlem:</b> {_e(gozlem_notu(t))}</p>" if gozlem_notu(t) else "")
             + f"<div class=sen>{kart}</div>"
             + (f"<p class=hafta><b>Elinde varsa:</b> {_e(elinde_varsa(a, t))}</p>" if elinde_varsa(a, t) else "")
             + (f"<p><b>Haftalık işlem için:</b> {_e(t['hafta'])}.</p>" if t["hafta"] else "")
             + f"<h3>Göstergeler ne diyor?</h3><ul>{li([(ad, d, m) for ad, m, d in t['gosterge']])}</ul>"
             + f"<h3>Almadan önce bak: {t['yesil']}/7 tamam</h3><ul>{li(t['isik'])}</ul><h3>Dikkat</h3><ul>{li(t['uyari'])}</ul>"
             + f"<p class=g>{_e(ol) + ' ' if ol else ''}Tek işlemde en çok paranın %1'i, bütün açık işlemlerde toplam en çok %6'sı riske atılır"
             + ("; borsa zayıf olduğu için adetler yarıya indirildi" if t["kirmizi"] else "") + ". Bu karttaki seviyeler yeni haritadan gelir; alttaki eski bölümlerde farklı sayılar görebilirsin. Yatırım tavsiyesi değildir.</p>")
    veri = json.dumps(dict(_grafik(a, t, sen), soz=" ".join(soz).replace("–", " ile ")), ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    return SABLON.replace("/*GOVDE*/", govde).replace("/*VERI*/", veri)


def _bin(v):
    return f"{v:,.0f}".replace(",", ".")


SABLON = """<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>
*{box-sizing:border-box}body{margin:0;background:#131722;color:#d1d4dc;font:15px/1.5 "Segoe UI",system-ui,Arial,sans-serif;padding:16px;border-radius:10px;overflow-wrap:anywhere}
header b{font-size:20px;color:#fff}header span{color:#a3adc2}h2{margin:2px 0 10px;font-size:23px;line-height:1.25}h3{margin:18px 0 6px;font-size:15px;color:#fff}p{margin:0 0 6px}
.soz p{font-size:17px;line-height:1.55;color:#fff;max-width:72ch}button{background:#2a2e39;color:#fff;border:1px solid #434651;border-radius:6px;padding:8px 14px;font:inherit;cursor:pointer;min-height:40px}
button:hover{background:#363a45}button:focus-visible{outline:2px solid #4c8dff;outline-offset:2px}.g{font-size:13px;color:#a3adc2}#g{margin:12px 0 4px}
.sen{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px;margin-top:10px;align-items:start}section{background:#1c212e;border-radius:8px;padding:12px 14px}
section h3{margin:0 0 4px;color:var(--r)}.s{font-weight:700;color:#fff}dl{display:grid;grid-template-columns:1fr 1fr;gap:4px 14px;margin:8px 0}dt{font-size:12px;color:#a3adc2}
dd{margin:0;font-size:18px;font-weight:700;color:#fff}.k{color:#ff6b78}.y{color:#3cc9b0}.hafta{margin-top:14px}
ul{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:2px 18px}li{display:flex;gap:8px;padding:4px 0;font-size:14px;color:#a3adc2}
li b{color:#d1d4dc}li i{font-style:normal;font-weight:700;width:16px;flex:none;text-align:center}.var i{color:#3cc9b0}.yok i{color:#ff6b78}.bos i{color:#f5b942}
table{width:100%;border-collapse:collapse;font-size:14px}th,td{text-align:left;padding:7px 8px 7px 0;border-bottom:1px solid #2a2e39;vertical-align:top}thead th{font-size:12px;color:#a3adc2;font-weight:400}
tbody th{font-size:16px;white-space:nowrap}small{display:block;font-size:12px;font-weight:400;color:#a3adc2}.dr th{color:#ff6b78}.ds th{color:#3cc9b0}.gc{white-space:nowrap;font-size:13px}.gc span{letter-spacing:2px;color:#f5b942}
.ana,.ara{white-space:nowrap;overflow-wrap:normal}.ana{color:#fff;background:#434651;border-radius:4px;padding:2px 6px;font-size:12px}.ara{color:#a3adc2;border:1px solid #434651;border-radius:4px;padding:1px 6px;font-size:12px}.sm td{background:#1c212e;color:#fff;font-weight:700;padding:6px 8px}
.g i{font-style:normal}</style></head><body>/*GOVDE*/<script>
const d=/*VERI*/,g=document.getElementById('g');
function ciz(){
 const W=g.clientWidth;if(!W)return;const dar=W<520,H=dar?330:420,sag=dar?106:116,ust=10,alt=22,K=dar?36:60,m=d.mum.slice(-K);
 const gw=W-sag,mw=gw*.72,dx=mw/m.length;let hep=[d.fiyat];m.forEach(q=>hep.push(q[2],q[3]));d.yol.forEach(y=>hep.push(...y.n));d.seviye.forEach(e=>hep.push(e.a,e.u));
 let lo=Math.min(...hep),hi=Math.max(...hep);const p=(hi-lo)*.04;lo-=p;hi+=p;const Y=v=>ust+(hi-v)/(hi-lo)*(H-ust-alt),X=i=>i*dx+dx/2;
 let s='<svg width="'+W+'" height="'+H+'" viewBox="0 0 '+W+' '+H+'" style="display:block" font-family="Segoe UI,Arial" font-size="12">';
 s+='<defs><clipPath id="kes"><rect width="'+gw+'" height="'+(H-alt)+'"/></clipPath>'+d.yol.map((y,i)=>'<marker id="m'+i+'" viewBox="0 0 8 8" refX="6" refY="4" markerUnits="userSpaceOnUse" markerWidth="12" markerHeight="12" orient="auto"><path d="M0 0L8 4L0 8z" fill="'+y.renk+'"/></marker>').join('')+'</defs>';
 d.seviye.forEach(e=>{const h=Math.max(3,Y(e.a)-Y(e.u));s+='<rect x="0" width="'+gw+'" y="'+Y(e.u)+'" height="'+h+'" fill="'+e.r+'" fill-opacity="'+(e.ana?.3:.1)+'" stroke="'+e.r+'" stroke-opacity=".7"'+(e.ana?'':' stroke-dasharray="4 4"')+'/>'});
 s+='<g clip-path="url(#kes)">';d.cizgi.forEach(z=>{const n=z.v.slice(-K).map((v,i)=>v==null?null:X(i).toFixed(1)+','+Y(v).toFixed(1)).filter(Boolean);s+='<polyline points="'+n.join(' ')+'" fill="none" stroke="'+z.r+'" stroke-width="'+z.w+'" opacity=".85"/>'});s+='</g>';
 m.forEach((q,i)=>{const r=q[4]>=q[1]?'#22ab94':'#f23645',a=Y(Math.max(q[1],q[4])),b=Y(Math.min(q[1],q[4])),w=Math.max(2,dx*.65);s+='<path d="M'+X(i)+' '+Y(q[2])+'V'+Y(q[3])+'" stroke="'+r+'"/><rect x="'+(X(i)-w/2)+'" y="'+a+'" width="'+w+'" height="'+Math.max(1,b-a)+'" fill="'+r+'"/>';
  if(i%(dar?12:15)==0)s+='<text x="'+Math.max(16,X(i))+'" y="'+(H-5)+'" fill="#8b93a7" text-anchor="middle">'+q[0]+'</text>'});
 const x0=X(m.length-1)+dx/2,bw=gw-x0-8;
 d.yol.forEach((y,i)=>{const n=y.n.map((v,j)=>(x0+bw*j/(y.n.length-1)).toFixed(1)+','+Y(v).toFixed(1));s+='<polyline points="'+n.join(' ')+'" fill="none" stroke="'+y.renk+'" stroke-width="2.5" stroke-dasharray="7 4" stroke-linejoin="round" marker-end="url(#m'+i+')"/>'});
 s+='<circle cx="'+x0+'" cy="'+Y(d.fiyat)+'" r="4" fill="#fff"/>';
 const e=d.seviye.map(z=>({t:z.t,r:z.r,b:z.ana?700:400,y:Y((z.a+z.u)/2)}));e.push({t:d.fiyat_t+' şimdi',r:'#fff',b:700,y:Y(d.fiyat)});e.sort((a,b)=>a.y-b.y);
 for(let i=0;i<e.length;i++)e[i].k=Math.max(e[i].y,i?e[i-1].k+15:9);const tas=e.at(-1).k-(H-alt);if(tas>0){e.at(-1).k-=tas;for(let i=e.length-2;i>=0;i--)e[i].k=Math.min(e[i].k,e[i+1].k-15)}
 e.forEach(z=>s+='<path d="M'+gw+' '+z.y+'L'+(gw+5)+' '+z.k+'" stroke="'+z.r+'" fill="none"/><text x="'+(gw+8)+'" y="'+(z.k+4)+'" fill="'+z.r+'" font-weight="'+z.b+'">'+z.t+'</text>');
 g.innerHTML=s+'</svg>'}
ciz();let gen=0;new ResizeObserver(z=>{const w=z[0].contentRect.width;if(w!==gen){gen=w;ciz()}}).observe(g);
const o=document.getElementById('oku'),S=window.speechSynthesis;if(!S)o.hidden=true;else o.onclick=()=>{if(S.speaking){S.cancel();o.textContent='▶ Sesli dinle';return}
 const u=new SpeechSynthesisUtterance(d.soz);u.lang='tr-TR';u.rate=1.1;const v=S.getVoices().find(z=>z.lang.startsWith('tr'));if(v)u.voice=v;u.onend=u.onerror=()=>o.textContent='▶ Sesli dinle';o.textContent='■ Durdur';S.speak(u)};
</script></body></html>"""
