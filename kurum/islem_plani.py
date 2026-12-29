"""İşlem planı kartı: motorun bulduğu planları adım adım sıraya koyar. Yeni fiyat, yeni kural ya da AL sinyali üretmez.

Stop, satış ve süre kuralları geçmiş sınavdakiyle aynıdır (olcum/kurum_testi.sim): fiyat stopa değince çıkılır, yarısı ilk yarısı ikinci hedefte satılır,
ilk satıştan sonra stop yerinde kalır, en çok 20 işlem günü beklenir.
"""
from __future__ import annotations

from datetime import date

import numpy as np

from kurum import cumle, pazar, yorum
from kurum.pozisyon import lot_eki
from kurum.anlam import hesap_hedefi
from kurum.bicim import adet, bolge, f, s, y
from kurum.kilit import sirada

SURE = 20                                                                       # olcum/kurum_testi.SURE ile aynı (tests/test_kurum_islem_plani.py denetler)


def planlar(a: dict) -> list[dict]:
    return a["anlam"]["planlar"] if a["gecerli"] else []


def _sart(p: dict) -> str:
    if p.get("calisti") or p.get("son_calisti"):
        return f"şart son kapanışta geldi; giriş ertesi açılış, {f(p['giris_ust'])} üstünde açılırsa girilmez"
    if p["kod"] == "yukari":
        return f"{f(p['tetik'])} üstünde günlük kapanış ve ortalamanın en az 1,2 katı hacim; giriş ertesi açılış, {f(p['giris_ust'])} üstünde açılırsa girilmez"
    return (f"{f(p['tetik'])} civarına yeniden inip" if p.get("yer_hali") == "yeni" else f"fiyat zaten {f(p['tetik'])} civarında: gün içinde buraya değip" if p["orada"] else f"{f(p['tetik'])} civarına inip") + f" o gün yükselerek ve bu fiyatın üstünde kapanış; giriş ertesi açılış, {f(p['giris_ust'])} üstünde açılırsa girilmez"


def _bilanco(tarih: date | None, bugun: date) -> str:
    if tarih is None or tarih < bugun:
        return "Sıradaki bilanço tarihi kaynakta yok. Girmeden önce KAP'tan bak."
    n = int(np.busday_count(bugun, tarih))
    if n <= SURE:
        return f"Dikkat: bilanço tahminen {tarih:%d.%m.%Y}, yaklaşık {n} iş günü sonra; planın süresine denk geliyor. Bilanço ertesi fiyat stopu atlayarak açılabilir. Kesin tarihi KAP'tan doğrula."
    return f"Bilanço tahminen {tarih:%d.%m.%Y}; önümüzdeki {SURE} iş gününde görünmüyor. Kesin tarihi KAP'tan doğrula."


@pazar.metin
@cumle.dogrula
def dikkat(a: dict) -> list[tuple[float, str]]:
    """Dikkat fiyatları ve anlamları, yukarıdan aşağı. Aynı fiyatın anlamları birleşir."""
    if not a["gecerli"]:
        return []
    out: dict[float, list[str]] = {}
    for v, _, m in a["anlam"]["roller"]:
        l = out.setdefault(round(v, 4), [])
        if m not in l:
            l.append(m)
    return [(v, "; ".join(m)) for v, m in sorted(out.items(), reverse=True)]


def ekran(a: dict, bilanco: date | None = None, bugun: date | None = None, bilancolu: bool = True) -> list[tuple[str, list[str]]]:
    """Ekrandaki hali: hemen üstündeki Kısa plan'da yazan cümleler yinelenmez (plan yokken "Ne olursa" ve "Elinde varsa", plan varken bugünkü uzaklıklar). Hepsi adimlar(a)'da ve "Sorular"da durur."""
    l = adimlar(a, bilanco, bugun, bilancolu)
    if planlar(a):
        return [(b, [q.split(" Bugünkü fiyattan ")[0] for q in s_] if b == "Şimdi" else s_) for b, s_ in l]
    return [(b, s_) for b, s_ in l if b not in ("Ne olursa yeniden bakılır?", "Elinde varsa")]


@pazar.metin
@cumle.dogrula
def adimlar(a: dict, bilanco: date | None = None, bugun: date | None = None, bilancolu: bool = True) -> list[tuple[str, list[str]]]:
    """[(başlık, satırlar)]. bilanco: sıradaki tahminî bilanço günü; bilancolu=False altın ve gümüş içindir."""
    if not a["gecerli"]:
        return []
    k, an, pl, ge = a["karar"], a["anlik"], planlar(a), a["gecersizlik"]
    bugun = bugun or a["tarih"].date()
    bl = [("Bilanço", [_bilanco(bilanco, bugun)])] if bilancolu else []
    yer = f" Bugünkü fiyattan {yorum.yer_soz(a)}, aşağıda {y(an['kayip'], 1)} risk var." if an else ""
    if not pl:
        dn = a["anlam"]["asagi"]
        uzak = k["karar"] == "UZAK DUR"
        ks = yorum.kalkar_soz(ge, bas=True) if ge and ge["doner"] else ""
        ne = ([f"{ks}; bu ilk işarettir, alım şartı değildir."] if ks else []) + [f"{f(ge['fiyat'])} üstünde günlük kapanış ana görüşü " + ("değiştirir." if ge["doner"] else f"yumuşatır; ana yönün dönmesi için 200 günlük ortalama ({f(yorum.sn_fiyat(a['okuma']['ort']['S200']))}) da aşılmalı.")] if ge and ge["yon"] > 0 else [f"Önce ana yön dönmeli: 200 günlük ortalamanın ({f(yorum.sn_fiyat(a['okuma']['ort']['S200']))}) üstünde kalıcılık gerekir."] if uzak and a["okuma"]["ana"] < 0 else ["Kazancı riskine değen bir alım yeri oluşursa burada yazar."]
        el = [f"{f(dn['fiyat'])} altında günlük kapanış {yorum.risk_soz(dn)}" + sirada(dn, a["fiyat"])] if dn else []
        return [("Şimdi", [f"Yeni alım yok: {k['neden']}." if uzak else f"Bekle: kazancı riskine değen bir plan yok.{yer}"]), ("Ne olursa yeniden bakılır?", ne)] + ([("Elinde varsa", el)] if el else []) + bl
    calisan = [p for p in pl if p.get("calisti") or p.get("son_calisti")]
    ad = lambda p: f"**{p['ad']}{'' if p['yakin'] else ' (uzak)'}:**"
    kayip = lambda p: (f" En çok {adet(p['lot'])} lot; {f(p['giris_ust'])} fiyatından girilse bile kayıp yaklaşık {f(round(p['en_cok_kayip']))} TL." if p["lot"] else "") + lot_eki(p)

    def ic(p):                                                                   # stopun yeri sınanan kuraldır, değiştirilmez; okuyan bilsin
        b = next((b for b in a["seviyeler"]["destek"] + a["seviyeler"]["direnc"] if b["alt"] < p["stop"] <= b["ust"] < p["giris"]), None)
        return f" Bu stop {bolge(b)} bölgesinin içinde: fiyat değip geri dönebilir." if b else ""
    def hesap(p):                                                                # satış yeri grafikte bir direnç değilse öyle yazılır; kural değişmez
        v = [f(q) for q in dict.fromkeys((p["h1"], p["h2"])) if hesap_hedefi(a, q)]
        return f" {' ve '.join(v)} direnç değil, uzaklık hesabıdır: kural satış yerini günlük oynamaya göre sınırlar." if v else ""
    return [("Şimdi", [("Bir planın şartı geldi, ama bu kural geçmişte kazandırmadı: yalnız izle." if calisan else "Bekle: hiçbir planın şartı henüz gelmedi.") + yer]),
            ("Alım şartı (hangisi önce gelirse, yalnız biri)", [f"{ad(p)} {_sart(p)}." for p in pl]),
            ("Stop (fiyat değince çık, kapanışı bekleme)", [f"{ad(p)} {f(p['stop'])}.{kayip(p)}{ic(p)}" for p in pl] + ["Fiyat stopun altında açılırsa kayıp bundan büyük olur."]),
            ("Satış", [f"{ad(p)} yarısı {f(p['h1'])}, kalanı {f(p['h2'])} (1 lira riske {s(p['ro'])} lira kazanç yeri)." + (f" İlk satış yeri girişe yakın, orada 1 lira riske yalnız {s(max(p['ro1'], 0))} lira var; asıl kazanç ikinci satışa bağlı." if p["ilk_dar"] else "") + hesap(p) for p in pl]
             + ["İlk yarı satılınca kalanın stopu yerinde kalır; sınanan kural budur. Stopu yukarı çekmek sınanmadı."]),
            ("Süre", ["Şart gelene kadar bağlayıcı bir plan yoktur: seviyeler her akşam yeniden hesaplanır, dünkü değil o günkü planı izle.", f"Şart gelip alındıysa en çok {SURE} işlem günü. Stop ya da satış fiyatı görülmediyse elinde kalanı {SURE}. günün kapanışında sat."])] + bl
