"""İşlem planı kartı: motorun bulduğu planları adım adım sıraya koyar. Yeni fiyat, yeni kural ya da AL sinyali üretmez.

Stop, satış ve süre kuralları geçmiş sınavdakiyle aynıdır (olcum/kurum_testi.sim): fiyat stopa değince çıkılır, yarısı ilk yarısı ikinci hedefte satılır,
ilk satıştan sonra stop yerinde kalır, en çok 20 işlem günü beklenir.
"""
from __future__ import annotations

from datetime import date

import numpy as np

from kurum import pazar, yorum
from kurum.bicim import bolge, f, s, y

SURE = 20                                                                       # olcum/kurum_testi.SURE ile aynı (tests/test_kurum_islem_plani.py denetler)


def planlar(a: dict) -> list[dict]:
    """Kazancı riskine değen planlar, bugünkü fiyata yakından uzağa. UZAK DUR'da plan yoktur."""
    if not a["gecerli"] or a["karar"]["karar"] == "UZAK DUR":
        return []
    sn = a["senaryo"]
    return sorted((p for p in (sn.get("yakin"), sn["cekilme"], sn["kirilim"]) if p and p["uygun"]), key=lambda p: (not p.get("calisti"), abs(p["uzaklik"])))


def _sart(p: dict) -> str:
    if p.get("calisti") or p.get("son_calisti"):
        return f"şart son kapanışta geldi; giriş ertesi açılış, {f(p['giris_ust'])} üstünde açılırsa girilmez"
    if p["kod"] == "yukari":
        return f"{f(p['tetik'])} üstünde günlük kapanış ve ortalamanın en az 1,2 katı hacim; giriş ertesi açılış, {f(p['giris_ust'])} üstünde açılırsa girilmez"
    return f"{f(p['tetik'])} civarına inip o gün yükselerek ve bu fiyatın üstünde kapanış; giriş ertesi açılış, {f(p['giris_ust'])} üstünde açılırsa girilmez"


def _bilanco(tarih: date | None, bugun: date) -> str:
    if tarih is None or tarih < bugun:
        return "Sıradaki bilanço tarihi kaynakta yok. Girmeden önce KAP'tan bak."
    n = int(np.busday_count(bugun, tarih))
    if n <= SURE:
        return f"Dikkat: bilanço tahminen {tarih:%d.%m.%Y}, yaklaşık {n} iş günü sonra; planın süresine denk geliyor. Bilanço ertesi fiyat stopu atlayarak açılabilir. Kesin tarihi KAP'tan doğrula."
    return f"Bilanço tahminen {tarih:%d.%m.%Y}; önümüzdeki {SURE} iş gününde görünmüyor. Kesin tarihi KAP'tan doğrula."


@pazar.metin
def dikkat(a: dict) -> list[tuple[float, str]]:
    """Dikkat fiyatları ve anlamları, yukarıdan aşağı. Aynı fiyatın anlamları birleşir."""
    if not a["gecerli"]:
        return []
    out: dict[float, list[str]] = {}

    def ekle(v, m):
        if v is not None and m not in out.setdefault(round(float(v), 4), []):
            out[round(float(v), 4)].append(m)
    pl = planlar(a)
    for p in pl:
        ad = p["ad"].lower()
        ekle(p["tetik"], f"{ad} planının {'şart' if p['kod'] == 'yukari' else 'bekleme'} fiyatı")
        ekle(p["h1"], f"{ad}: ilk yarının satış yeri")
        ekle(p["h2"], f"{ad}: kalanın satış yeri")
        ekle(p["stop"], f"{ad} planının stopu (değerse çık)")
    dn, asg, ge = next((q for q in (a["birincil"], a["ikincil"]) if q and q["yon"] < 0), None), a["senaryo"]["asagi"], a["gecersizlik"]
    if dn:
        ekle(dn["tetik"], "altında günlük kapanışta tablo bozulur" if any(p["kod"] != "yukari" and dn["tetik"] < p["stop"] - 1e-9 for p in pl) or (asg and dn["tetik"] < asg["kayip"] - 1e-9) else "altında günlük kapanış ilk uyarı")
    if asg:
        ekle(asg["kayip"], f"altında günlük kapanışta {bolge(asg['bolge'])} desteği kaybedilmiş sayılır")
    if ge:
        ekle(ge["fiyat"], f"{'altında' if ge['yon'] < 0 else 'üstünde'} günlük kapanışta ana görüş {ge['fiil']}")
    tb = a.get("yeni_taban")
    if tb:
        ekle(tb["alt"], "altında günlük kapanışta yeni taban bozulur")
    return [(v, "; ".join(m)) for v, m in sorted(out.items(), reverse=True)]


@pazar.metin
def adimlar(a: dict, bilanco: date | None = None, bugun: date | None = None, bilancolu: bool = True) -> list[tuple[str, list[str]]]:
    """[(başlık, satırlar)]. bilanco: sıradaki tahminî bilanço günü; bilancolu=False altın ve gümüş içindir."""
    if not a["gecerli"]:
        return []
    k, an, pl, ge = a["karar"], a["anlik"], planlar(a), a["gecersizlik"]
    bugun = bugun or a["tarih"].date()
    bl = [("Bilanço", [_bilanco(bilanco, bugun)])] if bilancolu else []
    yer = f" Bugünkü fiyattan ilk dirence {y(an['kazanc'], 1)} yer, aşağıda {y(an['kayip'], 1)} risk var." if an else ""
    if not pl:
        dn = next((q for q in (a["birincil"], a["ikincil"]) if q and q["yon"] < 0), None)
        uzak = k["karar"] == "UZAK DUR"
        ne = [f"{f(ge['fiyat'])} üstünde günlük kapanış ana görüşü " + ("değiştirir." if ge["doner"] else f"yumuşatır; ana yönün dönmesi için 200 günlük ortalama ({f(yorum.sn_fiyat(a['okuma']['ort']['S200']))}) da aşılmalı.")] if ge and ge["yon"] > 0 else ["Kazancı riskine değen bir alım yeri oluşursa burada yazar."]
        el = [f"{f(dn['tetik'])} altında günlük kapanış risk artışıdır" + (f"; sonraki destek {f(dn['hedef'][0])}." if dn["hedef"] else "; altında kayıtlı destek yok.")] if dn else []
        return [("Şimdi", [f"Yeni alım yok: {k['neden']}." if uzak else f"Bekle: kazancı riskine değen bir plan yok.{yer}"]), ("Ne olursa yeniden bakılır?", ne)] + ([("Elinde varsa", el)] if el else []) + bl
    calisan = [p for p in pl if p.get("calisti") or p.get("son_calisti")]
    ad = lambda p: f"**{p['ad']}{'' if p['yakin'] else ' (uzak)'}:**"
    kayip = lambda p: f" En çok {f(p['lot'])} lot; {f(p['giris_ust'])} fiyatından girilse bile kayıp yaklaşık {f(round(p['en_cok_kayip']))} TL." if p["lot"] else ""

    def ic(p):                                                                   # stopun yeri sınanan kuraldır, değiştirilmez; okuyan bilsin
        b = next((b for b in a["seviyeler"]["destek"] + a["seviyeler"]["direnc"] if b["alt"] < p["stop"] <= b["ust"] < p["giris"]), None)
        return f" Bu stop {bolge(b)} bölgesinin içinde: fiyat değip geri dönebilir." if b else ""
    return [("Şimdi", [("Bir planın şartı geldi, ama bu kural geçmişte kazandırmadı: yalnız izle." if calisan else "Bekle: hiçbir planın şartı henüz gelmedi.") + yer]),
            ("Alım şartı (hangisi önce gelirse, yalnız biri)", [f"{ad(p)} {_sart(p)}." for p in pl]),
            ("Stop (fiyat değince çık, kapanışı bekleme)", [f"{ad(p)} {f(p['stop'])}.{kayip(p)}{ic(p)}" for p in pl] + ["Fiyat stopun altında açılırsa kayıp bundan büyük olur."]),
            ("Satış", [f"{ad(p)} yarısı {f(p['h1'])}, kalanı {f(p['h2'])} (1 lira riske {s(p['ro'])} lira kazanç yeri)." + (f" İlk satış yeri girişe yakın, orada 1 lira riske yalnız {s(max(p['ro1'], 0))} lira var; asıl kazanç ikinci satışa bağlı." if p["ilk_dar"] else "") for p in pl]
             + ["İlk yarı satılınca kalanın stopu yerinde kalır; sınanan kural budur. Stopu yukarı çekmek sınanmadı."]),
            ("Süre", [f"En çok {SURE} işlem günü. Stop ya da satış fiyatı görülmediyse elinde kalanı {SURE}. günün kapanışında sat."])] + bl
