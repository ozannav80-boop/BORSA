"""Analist gibi anlatım ve plan tablosu. Hazır seviyeleri ve ortalamaları sözle anlatır; karar a.karar'dır, burada karar üretilmez.

Plan bir gözlem senaryosudur: benzer destek planları ölçüldü, avantaj çıkmadı (RAPOR_26, 27, 28, 34); Kaufman 21 de geçmedi (RAPOR_36). Yatırım tavsiyesi değildir.
"""
import json
from html import escape
from pathlib import Path

import pandas as pd

import tepki_motoru as TM
from analist_grafik import YORUM, hesapla
from analiz_motoru import KIRILIM_HACIM, RO_MIN, en_fazla_giris, net_ro, yuvarla

YAKIN_ATR = 0.5
KAUFMAN_OLCUM = Path(__file__).resolve().parent / "olcum" / "sonuclar" / "kaufman_istatistik.json"
OLAY_GUN = 3
SAYIM = KAUFMAN_OLCUM.with_name("analist_sayim.json")


def _f(v, n=2):
    return f"{v:.{n}f}".replace(".", ",")


def plan(a, ort):
    """ort: [(değer, ad)]. İzlenecek destek, zarar kes, ilk engel, hedef ve masraf sonrası oranlar. Yer yoksa None."""
    bz, c, atr = (a.kisa_vade or {}).get("bolgeler"), a.fiyat, a.atr
    if not bz:
        return None
    ic = bz.get("icinde")
    aday = ([ic] if ic and ic["guclu"] else []) + [b for b in bz["alt"] if b["guclu"]]
    if not aday:
        return None
    b = aday[0]
    yakin = [(v, ad) for v, ad in ort if b["alt"] - YAKIN_ATR * atr <= v <= min(c, b["ust"] + YAKIN_ATR * atr)]
    alt, ust = min([b["alt"]] + [v for v, _ in yakin]), min(c, max([b["ust"]] + [v for v, _ in yakin]))
    giris = yuvarla(min(c, (alt + ust) / 2))
    stop = TM._zk(alt, giris, atr, True)
    ustler = [z for z in bz["ust"] if z["alt"] > giris]
    engel = [(z["alt"], z["ust"], "direnç bölgesi") for z in ustler] + [(v, v, ad + " ortalama") for v, ad in ort if v > max(c, giris)]
    engel.sort()
    ilk = engel[0] if engel else None
    sonra = [z for z in engel if ilk and z[0] > max(ilk[1], ilk[0] + YAKIN_ATR * atr)]
    hedef = sonra[0] if sonra else ilk
    if not ilk or not 0 < stop < giris < ilk[0]:
        return None
    h1, h2 = yuvarla(ilk[0]), yuvarla(hedef[0])
    if h1 <= giris:
        return None
    return dict(alt=yuvarla(alt), ust=yuvarla(ust), giris=giris, stop=stop, ilk=h1, ilk_ad=ilk[2], hedef=h2, hedef_ad=hedef[2],
                ortalar=[ad for _, ad in yakin], uzak=100 * (1 - giris / c), icinde=b is ic,
                oran_ilk=net_ro(giris, stop, h1), oran=net_ro(giris, stop, h2),
                oran_bugun=net_ro(c, stop, h2) if stop < c < h2 else None)


def _trend(c, g):
    s = {k: float(g[k].iloc[-1]) for k, _ in YORUM if pd.notna(g[k].iloc[-1])}
    ustte = [k for k, v in s.items() if c > v]
    s50 = g["SMA 50"].dropna()
    artan = len(s50) > 5 and s50.iloc[-1] > s50.iloc[-6]
    if s and len(ustte) == len(s):
        return "yukselis" if artan else "toparlanma"
    if not ustte:
        return "dusus"
    if {"Kaufman 21", "SMA 50"} <= set(ustte):
        return "tepki"
    return "karisik"


def _trend_cumle(c, g):
    uzun = [ad for k, ad in YORUM[2:] if pd.notna(g[k].iloc[-1]) and c <= g[k].iloc[-1]]
    return TREND[_trend(c, g)].replace("{uzun}", " ve ".join(uzun))


TREND = {"yukselis": "Fiyat bütün ortalamaların üstünde ve 50 günlük ortalama yükseliyor: yükseliş trendi sürüyor.",
         "toparlanma": "Fiyat bütün ortalamaların üstünde ama 50 günlük ortalama henüz yükselmiyor: toparlanma var, trend tam oturmadı.",
         "dusus": "Fiyat bütün ortalamaların altında: düşüş sürüyor, dip aramak için erken.",
         "tepki": "Fiyat Kaufman ve 50 günlük ortalamanın üstünde ama {uzun} ortalamanın altında: bu bir tepki, trend dönüşü demek için erken.",
         "karisik": "Fiyat ortalamaların arasında: net bir yön yok."}


def buyuk_resim(a):
    """Haftalık ve günlük yön, güç sırası, sektör: hepsi a'da hazır."""
    out, yp, gc = [], a.yapi or {}, a.guc or {}
    ad = [(k, (yp.get(v) or {}).get("yon_ad")) for k, v in (("Haftalık", "haftalik"), ("günlük", "gunluk"))]
    ad = [f"{k} yapı {v}".replace("ters CHoCH geldi", "ters yönde dönüş işareti geldi") for k, v in ad if v]
    if ad:
        h, g = ((yp.get(v) or {}).get("yon") for v in ("haftalik", "gunluk"))
        out.append(", ".join(ad) + (": iki vade ters, büyük yön ile kısa yön çelişiyor" if {h, g} == {"yukselis", "dusus"} else ""))
    if gc.get("sira") and gc.get("adet"):
        out.append(f"Güç sırası {gc['sira']}/{gc['adet']}")
    s1 = ((a.sektor or {}).get("1a") or {}).get("hisse_sektore") if (a.sektor or {}).get("yeterli") else None
    if s1 is not None and pd.notna(s1):
        out.append(f"son 1 ayda sektöründen %{_f(100 * abs(s1), 1)} {'iyi' if s1 >= 0 else 'kötü'}")
    return " · ".join(out)


def senaryolar(a, p):
    """[(başlık, metin)]: yukarı, geri çekilme, aşağı. Seviyeler kisa_vade'den; koşul cümlesidir, sinyal değildir."""
    kv, out = a.kisa_vade, []
    t = next((z for z in kv.get("planlar", []) if z["kod"] == "tetik"), None)
    if t:
        o = net_ro(t["giris"], t["zarar_kes"], t["hedef1"])
        out.append(("Yukarı kırarsa", f"{_f(t['giris'])} üstünde, hacim en az {_f(KIRILIM_HACIM, 1)} kat ile kapanırsa {_f(t['hedef1'])} açılır; "
                    f"{_f(t['zarar_kes'])} altı kırılımı bozar · kazanç/risk {_f(o) if o is not None else 'hesaplanamadı'}"
                    + (" (yer dar)" if (o or 0) < RO_MIN else "")))
    if p:
        out.append(("Geri çekilirse", f"{_f(p['alt'])}–{_f(p['ust'])} arasına değip günü {_f(p['ust'])} üstünde ve yeşil kapatması aranır"))
        alt = next((b for b in kv["bolgeler"]["alt"] if b["guclu"] and b["ust"] < p["alt"]), None)
        out.append(("Aşağı kırarsa", f"{_f(p['alt'])} altında kapanırsa " + (f"sıradaki güçlü destek {_f(alt['alt'])}–{_f(alt['ust'])}" if alt else
                    "altta güçlü destek görünmüyor")))
    return out


def tutma():
    """Bu kutudaki planların geçmişte ne kadar tuttuğu (olcum/analist_sayim.py). Dosya yoksa None."""
    try:
        z = json.loads(SAYIM.read_text(encoding="utf-8"))
        p, r = z["plan"], z["rastgele"]
        yz = lambda v: f"%{100 * v:.0f}"
        hukum = ("rastgeleden iyi değil" if p["hedef"] <= r["hedef"] else "rastgeleye yakın" if p["hedef"] - r["hedef"] < 0.05 else
                 "rastgeleden yüksek, ama bu kaba bir sayım")
        return (f"Bu tür planlar {pd.Timestamp(z['ilk']):%m.%Y}–{pd.Timestamp(z['son']):%m.%Y} arasında {p['n']} kez girişe indi: {yz(p['hedef'])} önce hedefe, "
                f"{yz(p['zarar_kes'])} önce zarar kese gitti. Rastgele planlarda {yz(r['hedef'])} ve {yz(r['zarar_kes'])}: {hukum}")
    except Exception:
        return None


def kanit(x):
    """Ölçülmüş sonuçlar, sayılar JSON'dan. Kaufman olayı son 3 işlem gününde olduysa geçmişte ne olduğu da yazılır."""
    out = [z for z in (tutma(), "Desteğe dayalı alım planları bu projede ölçüldü, rastgele günden iyi çıkmadı") if z]
    try:
        ist = json.loads(KAUFMAN_OLCUM.read_text(encoding="utf-8"))
        from olcum.kaufman_testi import olay_serileri
        son = olay_serileri(x).tail(OLAY_GUN)
        for k, ad in (("kaufman_ustu", "Kaufman 21 ve 50 günlüğün üstüne çıktı"), ("kaufman_alti", "Kaufman 21'in altına indi")):
            if son[k].any():
                gun = son.index[son[k]][-1]
                d = [ist[k][z]["10"] for z in ("dogrulama", "son_sinav")]
                f = [f"%{_f(abs(100 * z['fazla']))} {'iyi' if z['fazla'] > 0 else 'kötü'}" for z in d]
                out.append(f"{gun:%d.%m}'de {ad}: geçmişte bu olaydan sonraki 10 gün BIST 100'e göre ortalama {f[0]} (2024–2025), {f[1]} (son 12 ay); "
                           f"son 12 ayda 100 olayın {100 * d[1]['isabet']:.0f} kadarı kârda bitti")
        if not (ist["kaufman_ustu"]["gecti"] or ist["kaufman_alti"]["gecti"]):
            out.append("Kaufman 21 çizgisi testi geçmedi, tek başına alım ya da satım nedeni değil")
    except Exception:                                     # ölçüm dosyası yoksa yalnız genel cümle
        pass
    return ". ".join(out) + "."


def olustur(a, ham):
    """Dönüş: {'cumle': [...], 'plan': dict | None, 'net': str} ya da ham fiyat analiz günüyle eşleşmiyorsa None."""
    if not a.veri.get("yeterli") or not a.kisa_vade or a.kisa_vade.get("hata"):
        return None
    x, g = hesapla(ham, a.tarih)
    if len(x) < 60 or x.index[-1] != pd.Timestamp(a.tarih).normalize() or abs(x["Close"].iloc[-1] / a.fiyat - 1) > 0.005:
        return None
    c, son, atr = a.fiyat, x.iloc[-1], a.atr
    ort = sorted((float(g[k].iloc[-1]), ad) for k, ad in YORUM if pd.notna(g[k].iloc[-1]))
    p = plan(a, ort)
    cumle = [_trend_cumle(float(x["Close"].iloc[-1]), g)]

    d, boy, ho = 100 * a.gun["degisim"], float(son.High - son.Low), a.hacim.get("hacim_orani")
    m = f"Bugün %{_f(abs(d))} " + ("yükseldi" if d > 0 else "düştü") if abs(d) >= 0.05 else "Bugün neredeyse yerinde saydı"
    if boy > 0 and (son.High - son.Close) / boy >= 0.5:
        m += f"; gün içi zirvesi {_f(son.High)}, ama orada tutunamadı"
    elif boy > 0 and (son.Close - son.Low) / boy >= 0.7:
        m += "; günü tepeye yakın kapattı"
    if ho is not None and pd.notna(ho):
        m += f". Hacim ortalamanın {_f(ho)} katı" + (", arkasında güç var" if ho >= KIRILIM_HACIM and d > 0 else
                                                     ", satış güçlü" if ho >= KIRILIM_HACIM and d < 0 else ", güçlü değil")
    cumle.append(m + ".")

    if p:
        with_ = f" ({' ve '.join(p['ortalar'])} ortalama da burada)" if p["ortalar"] else ""
        cumle.append(f"{'Fiyat şu an destekte' if p['icinde'] else 'Zemin'}: {_f(p['alt'])}–{_f(p['ust'])}{with_}. "
                     f"{_f(p['alt'])} altında kapanış ilk uyarıdır.")
        yuk = f"Yukarıda ilk engel {_f(p['ilk'])} ({p['ilk_ad']})"
        cumle.append(yuk + (f". Hacimle geçerse sıradaki yer {_f(p['hedef'])} ({p['hedef_ad']})." if p["hedef"] > p["ilk"] else "."))
    else:
        bz = a.kisa_vade["bolgeler"]
        guclu = any(b["guclu"] for b in bz["alt"] + ([bz["icinde"]] if bz.get("icinde") else []))
        zayif = ([bz["icinde"]] if bz.get("icinde") else []) + bz["alt"]
        s = "Altta destek var ama yukarıda hedef olacak yer bulunamadı" if guclu else "Altta güçlü bir destek yok"
        if zayif and not guclu:
            s += f"; en yakın zayıf destek {_f(zayif[0]['alt'])}–{_f(zayif[0]['ust'])}"
        if bz["ust"]:
            s += f". Yukarıda ilk direnç {_f(bz['ust'][0]['alt'])}–{_f(bz['ust'][0]['ust'])}"
        cumle.append(s + ".")

    r, mc, h = float(g["RSI"].iloc[-1]), float(g["MACD"].iloc[-1]), g["Histogram"]
    cumle.append(f"RSI {_f(r, 0)}, " + ("fazla ısınmış" if r >= 70 else "alıcı tarafta" if r >= 55 else "nötr" if r >= 45 else
                                       "satıcı tarafta" if r >= 30 else "aşırı satılmış")
                 + f". MACD sinyalin {'üstünde' if h.iloc[-1] > 0 else 'altında'}, sıfırın {'üstünde' if mc > 0 else 'altında'}.")
    pz = a.piyasa
    if pz.get("sma200") and pz.get("endeks"):
        cumle.append("Borsa zayıf: BIST 100, 200 günlük ortalamasının altında." if pz["endeks"] < pz["sma200"] else
                     "Borsa destekliyor: BIST 100, 200 günlük ortalamasının üstünde.")

    if not p:
        net = "güçlü destek ve hedef birlikte yok, bu yüzden plan yazılmadı."
    elif (p["oran"] or 0) < RO_MIN:
        net = "geri çekilse bile hedefe kadar kazanç, riske değmiyor."
    elif (p["oran_ilk"] or 0) < RO_MIN:
        net = f"destekten hedefe oran yeterli, ama arada {_f(p['ilk'])} engeli var; orada takılabilir."
    elif p["uzak"] > 1 and (p["oran_bugun"] or 0) < RO_MIN:
        net = f"bu fiyattan kovalanmaz, {_f(p['alt'])}–{_f(p['ust'])} izlenir."
    elif a.karar["giris"] == "UZAK DUR":
        net = "oran yeterli görünse de panelin şartları tutmuyor."
    else:
        net = "yer fena değil, ama günlük kapanış teyidi gerekir."
    return dict(cumle=cumle, plan=p, resim=buyuk_resim(a), senaryo=senaryolar(a, p), kanit=kanit(x), dis=(a.baglam or {}).get("metin"), net=f"Panel kararı {a.karar['giris']} · {net}")


def _tavan(p):
    t = en_fazla_giris(p["stop"], p["hedef"])
    if t is None or t <= p["stop"]:
        return "yok"
    return _f(t) + (" · desteğin altında kalıyor, bu yüzden yer dar" if t < p["alt"] else "")


def html(a, ham):
    y = olustur(a, ham)
    if not y:
        return None
    p, satir = y["plan"], []
    from olcum.analist_defteri import karne_oku
    canli = (karne_oku() or {}).get("metin")
    if p:
        o = lambda v: "hesaplanamadı" if v is None else _f(v)
        satir = [("Nerede ilgilenilir?", f"{_f(p['alt'])}–{_f(p['ust'])} (örnek giriş {_f(p['giris'])}"
                  + (f", %{_f(p['uzak'], 1)} aşağıda)" if p["uzak"] >= 0.05 else ")")),
                 ("Nerede yanılınır?", f"{_f(p['stop'])} altı; {_f(p['alt'])} altı kapanış ilk uyarı"),
                 (f"Oran {_f(RO_MIN, 1)} için en yüksek giriş", _tavan(p)),
                 ("İlk engel", f"{_f(p['ilk'])} · kazanç/risk {o(p['oran_ilk'])}"),
                 ("Hedef", f"{_f(p['hedef'])} · kazanç/risk {o(p['oran'])}"),
                 (f"Bugünkü fiyattan ({_f(a.fiyat)})", f"hedefe kazanç/risk {o(p['oran_bugun'])}"),
                 ("Planı ne bozar?", "Desteğe sert ve hacimli düşüş ya da borsanın yeni dip yapması")]
    satir += y["senaryo"]
    tablo = "".join(f"<tr><td style='color:#9CA3AF;padding:4px 12px 4px 0;vertical-align:top'>{escape(k)}</td>"
                    f"<td style='padding:4px 0'><b>{escape(v)}</b></td></tr>" for k, v in satir)
    return ("<div style='overflow-wrap:anywhere;color:#E5E7EB;line-height:1.5'>"
            f"<div style='font-weight:700;font-size:1.05rem'>Analist yorumu · {escape(a.sembol.removesuffix('.IS'))} {_f(a.fiyat)}</div>"
            f"<div style='color:#FBBF24;font-weight:600;margin:4px 0'>{escape(y['net'])}</div>"
            + (f"<div style='color:#9CA3AF;margin-bottom:4px'>{escape(y['resim'])}</div>" if y["resim"] else "")
            + f"<div>{escape(' '.join(y['cumle']))}</div>"
            + (f"<table style='border-collapse:collapse;margin-top:8px;font-size:.92rem'>{tablo}</table>" if satir else "")
            + f"<div style='font-size:.85rem;color:#FBBF24;margin-top:6px'><b>Kanıt:</b> {escape(y['kanit'])}</div>"
            + (f"<div style='font-size:.85rem;color:#D1D5DB;margin-top:6px'>{escape(canli)}</div>" if canli else "")
            + (f"<div style='font-size:.85rem;color:#D1D5DB;margin-top:6px'><b>Grafik dışı:</b> {escape(y['dis'])}</div>" if y["dis"] else "")
            + f"<div style='font-size:.75rem;color:#9CA3AF;margin-top:6px'>Oranlar masraf sonrası, aranan en az {_f(RO_MIN)}. "
              "Otomatik yazılmış gözlemdir, sinyal değildir. Yatırım tavsiyesi değildir.</div></div>")
