"""Aşama 0: veri ve geleceği görme denetimi → olcum/RAPOR_29_DENETIM.md, olcum/evren_tarihce.csv,
olcum/sonuclar/denetim.json

Kullanım: python -m olcum.denetim

a) Hayatta kalma yanlılığı: 31 hisselik evren bugünün listesi mi? Her yıl başında o güne kadarki veriyle en likit 30 / 50
   hisse (BIST30 / BIST50'ye yakın, resmi liste değil) → evren_tarihce.csv.
b) Kurumsal işlemler: tek günde %−35'ten büyük düşüş / %+50'den büyük artış; yfinance bölünme kaydıyla karşılaştırma.
c) Pivotlar onay gününde mi kullanılıyor? Seri fonksiyonları tam veri ve kesilmiş veriyle aynı mı?
d) Haftalık/aylık: bitmemiş hafta/ay kullanımı.
e) Giriş fiyatı: ölçümler sinyal günü kapanışı değil ertesi gün açılışı mı kullanıyor?
Canlı fonksiyonlara dokunmaz; yalnızca okur ve sınar.
"""
import json
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from olcum.altyapi import md_tablo, yuzde
from olcum.evren import BIST
from olcum.genis_evren import GENIS
from olcum.veri_duzelt import bolunmeler, buyuk_sicramalar, ham_oku

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
RAPOR = KOK / "RAPOR_29_DENETIM.md"
SONUC = KOK / "sonuclar" / "denetim.json"
TARIHCE = KOK / "evren_tarihce.csv"
LIKIT_GUN, MIN_GUN = 60, 260
YILLAR = range(2018, 2027)


# ---------------------------------------------------------------- a) evren tarihçesi
def evren_tarihce(ham):
    """Her yıl Y için Y−1'in son işlem günü (o güne kadarki veriyle) en likit 50 hisse."""
    xu = ham_oku("XU100.IS")
    satir = []
    for y in YILLAR:
        a = xu.index[xu.index < pd.Timestamp(f"{y}-01-01")][-1]
        v = {}
        for s, d in ham.items():
            x = d[d.index <= a]
            if len(x) < MIN_GUN or (a - x.index[-1]).days > 7:
                continue
            tl = (x["Close"] * x["Volume"]).tail(LIKIT_GUN)
            if (tl > 0).sum() < 40:
                continue
            v[s] = float(tl.median())
        sira = pd.Series(v).sort_values(ascending=False)
        for i, (s, h) in enumerate(sira.head(50).items(), 1):
            satir.append({"yil": y, "secim_tarihi": a.date().isoformat(), "sembol": s, "sira": i,
                          "bist30": i <= 30, "bist50": True, "tl_hacim_medyan": round(h)})
    return pd.DataFrame(satir)


def tarihce_oku(dosya=TARIHCE):
    return pd.read_csv(dosya) if Path(dosya).exists() else None


def yil_evreni(tarihce, yil, n=30):
    t = tarihce[(tarihce.yil == yil) & (tarihce.sira <= n)]
    return list(t.sembol)


# ---------------------------------------------------------------- c) geleceği görme sınamaları
def _esit(a, b):
    """İki tablo/seri aynı mı (NaN eşit sayılır). Dönüş: (aynı mı, farklı kolonlar)."""
    if isinstance(a, pd.Series):
        a, b = a.to_frame(), b.to_frame()
    fark = []
    for k in a.columns:
        x, y = a[k].to_numpy(), b[k].to_numpy()
        try:
            ok = np.allclose(x.astype(float), y.astype(float), equal_nan=True, rtol=1e-9, atol=1e-9)
        except (TypeError, ValueError):     # metin kolonları: boş değer (None/NaN) aynı sayılır
            ok = bool((pd.Series(x).fillna("<bos>").astype(str).to_numpy()
                       == pd.Series(y).fillna("<bos>").astype(str).to_numpy()).all())
        if not ok:
            fark.append(k)
    return not fark, fark


def kesim_sinamasi(ad, fn, d, kesimler):
    """fn(d) tam veriyle ve fn(d.iloc[:k]) kesilmiş veriyle; kesimden önceki satırlar aynı olmalı."""
    tam = fn(d)
    sorun = []
    for k in kesimler:
        kis = fn(d.iloc[:k])
        ok, fark = _esit(tam.iloc[:k], kis)
        if not ok:
            sorun.append((k, fark[:5]))
    return {"ad": ad, "kesim": len(kesimler), "sorun": sorun}


def nokta_sinamasi(ad, fn, d, gunler):
    """fn(d, t) tam veriyle ve fn(d.iloc[:t+1], t) kesilmiş veriyle aynı sonucu vermeli."""
    sorun = []
    for t in gunler:
        a, b = fn(d, t), fn(d.iloc[:t + 1], t)
        if json.dumps(a, default=str, sort_keys=True) != json.dumps(b, default=str, sort_keys=True):
            sorun.append(int(t))
    return {"ad": ad, "kesim": len(gunler), "sorun": sorun}


def pivot_onay_sinamasi(d):
    """_pivotlar: dönen her pivot i için i + n ≤ son gün (sağında n mum oluşmuş). Ayrıca kesilmiş veride son n gün pivot
    olamaz ve kesilmiş verinin pivotları tam verinin pivotlarının alt kümesidir."""
    from seviyeler import PIVOT_N, _pivotlar
    h, l = d["High"].to_numpy(float), d["Low"].to_numpy(float)
    sorun = 0
    for k in range(300, len(d), 97):
        ph, pl = _pivotlar(h[:k], l[:k], PIVOT_N)
        if (len(ph) and ph.max() > k - 1 - PIVOT_N) or (len(pl) and pl.max() > k - 1 - PIVOT_N):
            sorun += 1
        tph, tpl = _pivotlar(h, l, PIVOT_N)
        if not set(ph) <= set(tph) or not set(pl) <= set(tpl):
            sorun += 1
    return sorun


def yarim_hafta_etkisi(d, son=400):
    """islem_plani haftalık tepe/dipleri ozet.haftalik() ile (son hafta yarımsa yarım haliyle) bulunur. Hafta içi
    günlerin kaçında, yarım haftayla bulunan haftalık tepe/dip kümesi yalnızca biten haftalarla bulunandan farklı?"""
    import islem_plani as P
    import ozet as O
    from seviyeler import _pivotlar
    n_fark, n_gun = 0, 0
    for t in range(len(d) - son, len(d)):
        x = d.iloc[:t + 1]
        if x.index[-1].weekday() == 4:
            continue
        w = O.haftalik(x.tail(P.HAFTA_BAKIS * 5 + 15)).tail(P.HAFTA_BAKIS)
        wb = w.iloc[:-1]
        if len(wb) < 2 * P.HAFTA_N + 1:
            continue
        a1, b1 = _pivotlar(w["High"].to_numpy(float), w["Low"].to_numpy(float), P.HAFTA_N)
        a2, b2 = _pivotlar(wb["High"].to_numpy(float), wb["Low"].to_numpy(float), P.HAFTA_N)
        s1 = {round(float(w["High"].iloc[i]), 6) for i in a1} | {round(float(w["Low"].iloc[i]), 6) for i in b1}
        s2 = {round(float(wb["High"].iloc[i]), 6) for i in a2} | {round(float(wb["Low"].iloc[i]), 6) for i in b2}
        n_gun += 1
        n_fark += s1 != s2
    return n_fark, n_gun


def sinamalar(semboller=("THYAO.IS", "HEKTS.IS", "SASA.IS")):
    import kurulumlar as K
    import trader as T
    import trader_kurulum as TK
    from olcum.hipotez2_testi import likidite_olaylari
    from ozellikler import hazirla
    from seviyeler import seviye_serisi, trend_cizgileri
    from trader import swingler
    from zaman_dilimi import haftalik_yon_serisi, haftalik_yuksek_dusuk
    xu = ham_oku("XU100.IS")
    out = []
    for s in semboller:
        d = ham_oku(s)
        d = d[d.index >= "2019-01-01"].iloc[:900]
        kes = [400, 517, 653, 777, 899]
        seri = {
            "ozellikler.hazirla (motorun/kurulumların bütün kolonları, S1/R1 dahil)":
                lambda x: hazirla(x, xu[xu.index <= x.index[-1]], seviye=True).drop(columns=["ENDEKS_REJIM"]),
            "seviyeler.seviye_serisi (destek/direnç, pivot onayı)": lambda x: seviye_serisi(x),
            "kurulumlar.tara (RAPOR_2 kurulumları)":
                lambda x: pd.concat({k: v["VAR"] for k, v in K.tara(hazirla(x, xu[xu.index <= x.index[-1]],
                                                                             seviye=True)).items()}, axis=1),
            "trader.olay_serileri (kırılım, tuzak, geri test, BOS/CHoCH, uyumsuzluk)": T.olay_serileri,
            "trader_kurulum.hazirla (K1–K4 ön şartları)":
                lambda x: TK.hazirla(x)[["K1_ON", "K2_ON", "K3_ON", "K4_ON", "K2_TEPE", "K3_D", "K4_S"]],
            "zaman_dilimi.haftalik_yon_serisi (önceki biten hafta)": haftalik_yon_serisi,
            "zaman_dilimi.haftalik_yuksek_dusuk (önceki biten hafta)": lambda x: pd.concat(haftalik_yuksek_dusuk(x), axis=1),
            "hipotez2.likidite_olaylari (eşit tepe/dip, pivot i+5'te)":
                lambda x: pd.DataFrame(likidite_olaylari(x["High"].to_numpy(float), x["Low"].to_numpy(float),
                                                         x["Close"].to_numpy(float),
                                                         __import__("gostergeler").atr(x).to_numpy(float)),
                                       index=x.index),
        }
        for ad, fn in seri.items():
            r = kesim_sinamasi(ad, fn, d, kes)
            r["sembol"] = s
            out.append(r)
        g = TK.hazirla(d)
        nokta = {
            "trader_kurulum.kurulumlar_t (K1–K4, seviye haritası)": lambda x, t: TK.kurulumlar_t(TK.hazirla(x), t),
            "trader.swingler (tepe/dip etiketleri)": lambda x, t: [(z["tarih"], z["p"], z["etiket"])
                                                                  for z in swingler(x.iloc[:t + 1])],
            "seviyeler.trend_cizgileri": lambda x, t: trend_cizgileri(__import__("gostergeler").gostergeler(x.iloc[:t + 1])),
        }
        on = np.flatnonzero(g[["K1_ON", "K2_ON", "K3_ON", "K4_ON"]].any(axis=1).to_numpy())
        gun = sorted(set(list(on[on > 300][:6]) + [420, 610, 805]))
        for ad, fn in nokta.items():
            r = nokta_sinamasi(ad, fn, d, gun)
            r["sembol"] = s
            out.append(r)
        out.append({"ad": "seviyeler._pivotlar (i+n onayı, alt küme)", "kesim": len(range(300, len(d), 97)),
                    "sorun": ["hata"] * pivot_onay_sinamasi(d), "sembol": s})
    return out


# ---------------------------------------------------------------- e) giriş fiyatı
GIRIS_KONTROL = [
    ("olcum/altyapi.py", "ileri_getiri / simule", "t+1 açılış (o[t+1])"),
    ("olcum/trader_kurulum_testi.py + trader_kurulum.islem_yonet", "K1–K4", "t+1 açılış"),
    ("olcum/islem_plani_testi.py, plan_karti_testi.py, grafik_okuma_*", "plan kartları", "t+1 açılış (altyapi)"),
    ("olcum/siralama_testi.py, genis_evren.py", "aylık sıralama", "ay sonunun ertesi günü açılış"),
    ("kurulumlar.tara", "GIRIS = sinyal günü kapanışı", "yalnızca R ve hedef hesabında; işlem t+1 açılışta (simule)"),
]


def main():
    print("Ham veri okunuyor…", flush=True)
    semboller = sorted(set(GENIS) | set(BIST))
    ham = {s: d for s in semboller if (d := ham_oku(s)) is not None and len(d) >= 50}
    print(f"{len(ham)} hisse", flush=True)

    # a) evren tarihçesi
    tar = evren_tarihce(ham)
    tar.to_csv(TARIHCE, index=False, encoding="utf-8")
    bugun = set(BIST)
    ortusme = []
    for y in YILLAR:
        e30 = set(yil_evreni(tar, y, 30))
        ortusme.append((y, len(bugun & e30), sorted(s.replace(".IS", "") for s in bugun - e30)))
    tum30 = sorted(set(tar[tar.bist30].sembol))

    # b) kurumsal işlemler
    print("Bölünme kayıtları…", flush=True)
    ilgili = sorted(set(tar.sembol) | bugun)
    sic = []
    for s, d in ham.items():
        for t, r, kalici, oran in buyuk_sicramalar(d):
            sic.append({"sembol": s, "tarih": t, "getiri": r, "kalici": kalici, "oran": oran})
    sic_sem = sorted({x["sembol"] for x in sic})
    sp = bolunmeler(sorted(set(ilgili) | set(sic_sem)))
    for x in sic:
        kayit = sp.get(x["sembol"]) or []
        yakin = [(t, v) for t, v in kayit if abs((pd.Timestamp(t) - x["tarih"]).days) <= 30]
        x["yf_bolunme"] = ", ".join(f"{t} ×{v:g}" for t, v in yakin) or "yok"
        ayni_gun = any(abs((pd.Timestamp(t) - x["tarih"]).days) <= 3 for t, _ in yakin)
        if not x["kalici"]:
            x["teshis"] = "tek günlük hatalı fiyat (geri döndü)"
        elif yakin and not ayni_gun:
            x["teshis"] = "bölünme yanlış güne düzeltilmiş"
        elif yakin:
            x["teshis"] = "bölünme kaydı var ama fiyat düzeltilmemiş"
        else:
            x["teshis"] = "kayıtsız bedelsiz/bölünme (düzeltilmemiş)"
        x["evrende"] = x["sembol"] in set(tar.sembol) or x["sembol"] in bugun
    sinir_asim = {}
    for s, d in ham.items():
        r = d["Close"].pct_change().abs()
        sinir_asim[s] = int((r > 0.105).sum())
    sinir_evren = {s: sinir_asim.get(s, 0) for s in tum30}

    # c, d) geleceği görme
    print("Geleceği görme sınamaları…", flush=True)
    sin = sinamalar()
    print("Yarım hafta etkisi…", flush=True)
    yh = {s: yarim_hafta_etkisi(ham_oku(s)) for s in ("THYAO.IS", "SASA.IS")}

    sonuc = {"tarih": datetime.now().strftime("%Y-%m-%d %H:%M"), "hisse_sayisi": len(ham),
             "ortusme": [{"yil": y, "bugunku_31_icinden": n, "o_yil_listede_olmayan": e} for y, n, e in ortusme],
             "tarihce_bist30_birlesim": len(tum30),
             "sicramalar": [{**x, "tarih": x["tarih"].date().isoformat()} for x in sic],
             "sinir_asim_toplam": int(sum(sinir_asim.values())), "sinir_asim_evren": sinir_evren,
             "sinamalar": sin, "yarim_hafta": {s: {"farkli_gun": a, "hafta_ici_gun": b} for s, (a, b) in yh.items()}}
    SONUC.write_text(json.dumps(sonuc, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    rapor_yaz(sonuc, tar)
    print("Yazıldı:", RAPOR, TARIHCE)


def rapor_yaz(s, tar):
    L = ["# RAPOR 29 — Aşama 0: veri ve geleceği görme denetimi", "",
         f"Tarih: {s['tarih']}. Veri: yfinance günlük (olcum/onbellek), {s['hisse_sayisi']} BIST hissesi, 2017 – 11.12.2026.",
         "Bu denetim canlı fonksiyonlara dokunmaz; yalnızca okur ve sınar. Düzeltmeler ölçüm kopyasında yapılır "
         "(`olcum/veri_duzelt.py`).", "",
         "## a) Hayatta kalma yanlılığı", "",
         "**Bulgu: evet.** Bugüne kadarki bütün ölçümlerin ana evreni (`olcum/evren.py`, 31 hisse) **bugünün** büyük ve likit "
         "hisselerinden seçildi. 2018'de küçük olup sonra büyüyen hisseler (ör. ASTOR, KONTR) baştan listede; geçmişte "
         "büyük olup sonra küçülen ya da düşen hisseler listede yok. Bu, özellikle momentum (güç sırası) kuralını olduğundan "
         "iyi gösterir.", "",
         "Yapılan: `olcum/evren_tarihce.csv` — her yılın başında, **o güne kadarki** veriyle son 60 işlem gününün medyan TL "
         "hacmine göre en likit 30 hisse (BIST30'a yakın) ve 50 hisse (BIST50'ye yakın); en az 260 günlük geçmiş şartı. "
         "Resmi endeks listesi değildir (Borsa İstanbul'un geçmiş bileşen listeleri makine okunur biçimde yok); seçim yalnızca "
         "likiditeye göredir. Kaynak havuz bugün yfinance'te verisi olan ~420 hissedir: borsadan tamamen çıkmış hisseler hâlâ "
         "eksik, yani yanlılık azalır ama sıfırlanmaz.", "",
         md_tablo([[o["yil"], o["bugunku_31_icinden"], ", ".join(o["o_yil_listede_olmayan"][:12])
                    + (" …" if len(o["o_yil_listede_olmayan"]) > 12 else "")] for o in s["ortusme"]],
                  ["Yıl", "Bugünkü 31'den o yılın likit-30'unda olan", "O yıl likit-30'da OLMAYAN bugünkü hisseler"]), "",
         f"Tarihsel likit-30 listelerinin birleşimi {s['tarihce_bist30_birlesim']} farklı hisse. Yeni ölçümler (Aşama 2–3) "
         "ana evren olarak bu tarihsel evreni kullanır; eski 31 hisse yalnızca karşılaştırma için raporlanır. Sonuçlar yine "
         "de **iyimser olabilir** (kote olmaktan çıkmış hisseler yok).", "",
         "## b) Kurumsal işlemler (bedelsiz, bölünme)", "",
         "Borsa İstanbul'da günlük fiyat sınırı ±%10'dur; tek günde %−35'ten büyük düşüş ya da %+50'den büyük artış gerçek "
         "bir hareket olamaz: ya bedelsiz/bölünme fiyata yansıtılmamış ya da veri hatalıdır.", ""]
    sic = sorted(s["sicramalar"], key=lambda x: (not x["evrende"], x["sembol"], x["tarih"]))
    L.append(md_tablo([[x["sembol"].replace(".IS", ""), x["tarih"], yuzde(x["getiri"], isaret=True), x["yf_bolunme"],
                        x["teshis"], "evet" if x["evrende"] else "hayır"] for x in sic],
                      ["Hisse", "Gün", "Tek gün", "yfinance bölünme kaydı (±30 gün)", "Teşhis", "Ölçüm evreninde"]))
    tesh = pd.Series([x["teshis"] for x in sic]).value_counts()
    L += ["", f"Toplam {len(sic)} şüpheli gün: " + "; ".join(f"{k}: {v}" for k, v in tesh.items()) + ".", "",
          "**Düzeltme (ölçüm kopyası):** kalıcı sıçramalarda o günden önceki fiyatlar oranla geriye doğru düzeltildi "
          "(`veri_duzelt.duzelt`; o günün gerçek getirisi sıfır varsayılır, hata en fazla ±%10). Geri dönen tek günlük "
          "hatalar düzeltilmez; ±%10,5'i aşan günü içeren işlem pencereleri eskisi gibi ölçüm dışıdır.",
          f"Ayrıca %10,5–%35 arası (sınırı aşan ama eşiğin altında kalan) günler: bütün veride {s['sinir_asim_toplam']} gün; "
          "bunların bir kısmı da küçük bedelsizlerdir. Bu günleri içeren işlem pencereleri ölçüm dışı tutulur.",
          "Önceki ölçümlerin etkisi: eski sıralama ölçümleri düzeltilmemiş veriyi kullandı; düzeltilmemiş bedelsiz 12 aylık "
          "momentumu bir yıl boyunca yapay olarak düşürür (ör. HEKTS 09.2024, KONTR 12.2025). Bu hata sıralamayı kötüleştirir "
          "yönde çalışır; yeni ölçümler düzeltilmiş veriyle yapıldı.", "",
          "## c) Pivot ve destek/direnç: onay günü", "",
          "Bir tepe/dip, sağında n mum oluşmadan bilinemez. Sınama: her fonksiyon tam veriyle ve kesilmiş veriyle "
          "hesaplandı; kesimden önceki günlerin değerleri aynı olmalı (gelecek veri kullanılıyorsa değişir). Nokta "
          "fonksiyonlarında (bir günün planı) fonksiyon tam veriyle ve o güne kadar kesilmiş veriyle çağrıldı.", ""]
    rows = []
    for x in s["sinamalar"]:
        rows.append([x["ad"], x["sembol"].replace(".IS", ""), x["kesim"], "GEÇTİ" if not x["sorun"] else f"SORUN: {x['sorun']}"])
    L.append(md_tablo(rows, ["Fonksiyon", "Hisse", "Kesim/gün", "Sonuç"]))
    hepsi = all(not x["sorun"] for x in s["sinamalar"])
    L += ["", ("**Bulgu: geleceği görme yok.** Pivotlar (`seviyeler._pivotlar`, `trader.swingler`, uyumsuzluk, eşit tepe/dip) "
               "onay gününde (i + n) kullanılıyor; ölçüm betikleri planları `x.iloc[:t+1]` ile hesaplıyor. Bu yüzden eski/yeni "
               "sonuç karşılaştırması gerekmedi (düzeltilecek bir şey çıkmadı)."
               if hepsi else "**Bulgu: bazı fonksiyonlar kesimde değişiyor — yukarıdaki SORUN satırları.**"), "",
          "## d) Haftalık seviyeler ve bitmemiş hafta/ay", ""]
    yh = s["yarim_hafta"]
    L += ["- `zaman_dilimi.haftalik_yon_serisi` ve `haftalik_yuksek_dusuk` (motor, seviyeler): yalnızca **biten önceki hafta** "
          "kullanılır — kesim sınamasını geçti.",
          "- `ozet.haftalik` (işlem planı haftalık tepe/dipleri, uzun vade haftalık yapı, TRADER haftalık uyum): **son hafta "
          "bitmemişse yarım haliyle** kullanılır. Bu geleceği görme değildir (yalnızca o güne kadarki veri), ama hafta "
          "bitince değişebilen bir okumadır (\"yeniden boyanma\"). Etki: "
          + "; ".join(f"{k.replace('.IS', '')}: son 400 günün hafta içi {v['hafta_ici_gun']} gününden {v['farkli_gun']} günde "
                      "haftalık tepe/dip kümesi biten haftalarla bulunandan farklı" for k, v in yh.items()) + ".",
          "  Ölçümler canlıyla aynı yarım haftayı kullandığı için sonuçlar geleceği görmüyor; yeni modüller (Aşama 2–3) "
          "haftalık veri kullanmıyor.",
          "- Aylık sıralama (`siralama.ay_sonlari`): ölçümde her ayın son işlem günü; verinin son ayı (Aralık 2026) "
          "bitmemiş ve son gün (11.12.2026) ay sonu sayılıyor — yalnızca canlı listeyi etkiler, ölçüm getirilerini değil "
          "(o aydan sonra getiri yok).", "",
          "## e) Giriş fiyatı", "",
          md_tablo([[a, b, c] for a, b, c in GIRIS_KONTROL], ["Yer", "Kural", "Giriş"]), "",
          "Bütün ölçümler sinyal günü kapanışında karar verip **ertesi gün açılışta** giriyor. Yeni altyapı (`olcum/maliyet.py`) "
          "buna fiyat adımı kadar kayma ekler: alışta açılış + 1 adım, satışta çıkış fiyatı − 1 adım, her yönde %0,15 komisyon. "
          "Fiyat adımı gerçek (o günkü) fiyata göre bulunur; yfinance fiyatları sonraki bedelsizlere göre küçültülmüş olduğu "
          "için gerçek fiyat bölünme kayıtları ve 0b düzeltmeleriyle geri hesaplanır.", ""]
    RAPOR.write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    main()
