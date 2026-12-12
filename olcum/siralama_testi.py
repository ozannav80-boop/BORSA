"""Aşama 5.2 ve 5.6: hisseler arası sıralama modelinin testi ve portföy düzeyi özet → RAPOR_5_SIRALAMA.md

Kullanım: python -m olcum.siralama_testi      (önce python -m olcum.kurulum_testi en az bir kez çalışmış olmalı)

Kural (siralama.py): her ayın son işlem günü kapanışında bileşik puanla en güçlü 5 BIST hissesi seçilir,
ertesi gün açılışta alınır, bir sonraki ay sonunun ertesi günü açılışta değiştirilir. Maliyet yalnızca değişen
hisselere uygulanır (gidiş-dönüş %0,30). Kıyaslar: XU100 (açılıştan açılışa, maliyetsiz) ve evrenin eşit ağırlıklı
ortalaması (maliyetsiz).

Geçme şartı (sonuçlar görülmeden önce yazıldı):
  geliştirme (2018–2023) VE doğrulama (2024 – 10.12.2025) dönemlerinin her birinde, maliyet sonrası aylık ortalama
  fazla getiri hem XU100'e hem eşit ağırlıklı evrene karşı pozitif, ve doğrulamada yıllık getiri XU100'den yüksek.
Son 12 ay ayrıca gösterilir; Aşama 3 bu dönemi zaten kullandığı için "görülmüş dönem" sayılır. Asıl temiz sınav
canlı defterdir (olcum/gunluk_defter.py).
"""
import json
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

import siralama as S
from olcum.altyapi import (MALIYET_SENARYO, md_tablo, ozet, portfoy_ozet, sayi, supheli_gunler, tarih_bootstrap,
                           yuzde)
from olcum.evren import BIST, ENDEKS, GIDIS_DONUS, KAYMA, KOMISYON, OLCUM_BAS, donem
from olcum.veri_indir import ONBELLEK, yukle

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
DONEM_AD = {"gelistirme": "Geliştirme (2018–2023)", "dogrulama": "Doğrulama (2024 – 10.12.2025)",
            "son_sinav": "Son 12 ay (görülmüş dönem)"}


def ozellik_oku(sembol):
    f = ONBELLEK / f"ozellik_{sembol.replace('^', '_').replace('.', '_')}.parquet"
    if f.exists():
        return pd.read_parquet(f)
    from olcum.kurulum_testi import ozellik
    return ozellik(sembol)


def aylik_getiriler(oz, takvim):
    """Her yeniden dengeleme günü için her hissenin sonraki dönem getirisi (açılıştan açılışa).
    Dönüş: (tarihler, DataFrame[ay x sembol]) ; veri hatası şüpheli günü içeren hisse-ay NaN."""
    ay = S.ay_sonlari(takvim[takvim >= OLCUM_BAS])
    getiri = {}
    for s, x in oz.items():
        o = x["Open"]
        sup = pd.Series(supheli_gunler(x, s), index=x.index)
        r = []
        for i in range(len(ay) - 1):
            a, b = ay[i], ay[i + 1]
            gir = o[o.index > a]
            cik = o[o.index > b]
            if gir.empty or cik.empty or (gir.index[0] - a).days > 7 or (cik.index[0] - b).days > 7:
                r.append(np.nan)
                continue
            pencere = sup[(sup.index > a) & (sup.index <= cik.index[0])]
            r.append(np.nan if pencere.any() else float(cik.iloc[0] / gir.iloc[0] - 1))
        getiri[s] = r
    return ay[:-1], pd.DataFrame(getiri, index=ay[:-1])


def endeks_aylik(ay, ec_open):
    r = []
    sonraki = list(ay[1:]) + [None]
    for a, b in zip(ay, sonraki):
        gir = ec_open[ec_open.index > a]
        if b is None or gir.empty:
            r.append(np.nan)
            continue
        cik = ec_open[ec_open.index > b]
        r.append(float(cik.iloc[0] / gir.iloc[0] - 1) if len(cik) else np.nan)
    return pd.Series(r, index=ay)


def portfoy(ay, G, oz, faktorler=S.FAKTORLER, ilk_n=S.ILK_N, maliyet=GIDIS_DONUS, ters=False):
    """Aylık portföy getirisi (maliyet sonrası) ve seçimler. ters=True: en zayıf ilk_n (kıyas için)."""
    out, secimler, onceki = [], [], set()
    for a in ay:
        tab = S.gun_tablosu(oz, a, faktorler)
        p = S.puan_tablosu(tab, faktorler).dropna(subset=["puan"])
        sec = list((p.iloc[::-1] if ters else p).index[:ilk_n])
        secimler.append(sec)
        r = G.loc[a, sec].dropna() if sec else pd.Series(dtype=float)
        brut = float(r.mean()) if len(r) else np.nan
        degisen = len(set(sec) - onceki) / max(len(sec), 1)
        tek_yon = maliyet / 2
        c = tek_yon * (1 if not onceki else 2 * degisen)
        out.append(brut - c if np.isfinite(brut) else np.nan)
        onceki = set(sec)
    return pd.Series(out, index=ay), secimler


def _satir(ad, o):
    if o.get("n", 0) < 3:
        return [ad, o.get("n", 0), "—", "—", "—", "—", "—"]
    return [ad, o["n"], yuzde(o["yillik"], isaret=True), yuzde(o["oynaklik"]), sayi(o["sharpe"]),
            yuzde(o["en_buyuk_dusus"]), yuzde(o["isabet"], 0)]


def kurulum_portfoyu(maks=5):
    """5.6: Uzun vade kanıtlı kurulumlarının (uygun rejimde AL) en fazla `maks` eşzamanlı pozisyonla portföy sonucu.
    Her pozisyon sermayenin 1/maks'ı; boş yer yoksa sinyal atlanır. Aylık getiri = o ay kapanan işlemlerin katkısı."""
    f_ist = KOK / "sonuclar" / "kurulum_istatistik.json"
    f_olay = ONBELLEK / "olaylar_asama2.parquet"
    if not f_ist.exists() or not f_olay.exists():
        return None
    ist = json.loads(f_ist.read_text(encoding="utf-8"))
    olay = pd.read_parquet(f_olay)
    uzun = ist["uzun_ufuk"]
    parca = []
    for k in ist.get("kanitli_uzun", []):
        uygun = ist["kurulumlar"][k]["uzun"]["uygun_rejimler"]
        parca.append(olay[(olay.kurulum == k) & (olay.ufuk == uzun) & (olay.yon > 0) & olay.rejim.isin(uygun)])
    if not parca:
        return None
    o = pd.concat(parca).sort_values("tarih").drop_duplicates(["sembol", "tarih"])
    takvim = {}
    acik, kabul = [], []
    for _, r in o.iterrows():
        idx = takvim.setdefault(r.sembol, ozellik_oku(r.sembol).index)
        if r.t + r.gun >= len(idx):
            continue
        gir, cik = idx[r.t + 1], idx[r.t + r.gun]
        acik = [c for c in acik if c >= gir]
        if len(acik) >= maks:
            continue
        acik.append(cik)
        kabul.append((cik, r.getiri / maks, r.donem))
    k = pd.DataFrame(kabul, columns=["cikis", "katki", "donem"])
    aylik = k.groupby(k.cikis.dt.to_period("M"))["katki"].sum()
    aylik.index = aylik.index.to_timestamp("M")
    return aylik, k


def main():
    oz = {s: ozellik_oku(s) for s in BIST}
    xu = yukle(ENDEKS["BIST"])
    takvim = pd.DatetimeIndex(xu.index)
    ay, G = aylik_getiriler(oz, takvim)
    xu_r = endeks_aylik(ay, xu["Open"])
    ew = G.mean(axis=1)
    top, secim = portfoy(ay, G, oz)
    alt, _ = portfoy(ay, G, oz, ters=True)
    dn = pd.Series([donem(a) for a in ay], index=ay)

    # tek tek faktörler (bilgi; seçim bileşik puanla yapılır)
    tekil = {k: portfoy(ay, G, oz, {k: v})[0] for k, v in S.FAKTORLER.items()}
    # maliyet duyarlılığı
    mal = {m: portfoy(ay, G, oz, maliyet=m)[0] for m in MALIYET_SENARYO}

    sonuc = {}
    for d in ("gelistirme", "dogrulama", "son_sinav"):
        m = (dn == d) & top.notna() & xu_r.notna()
        if m.sum() < 3:
            continue
        fx, fe = top[m] - xu_r[m], top[m] - ew[m]
        sonuc[d] = {
            "top": portfoy_ozet(top[m]), "xu": portfoy_ozet(xu_r[m]), "ew": portfoy_ozet(ew[m]),
            "alt": portfoy_ozet(alt[m]),
            "fazla_xu": float(fx.mean()), "fazla_ew": float(fe.mean()),
            "bs_xu": tarih_bootstrap(fx.values, fx.index, kume="M"),
            "bs_ew": tarih_bootstrap(fe.values, fe.index, kume="M"),
            "tekil": {k: float((v[m] - xu_r[m]).mean()) for k, v in tekil.items()},
            "maliyet": {m_: float((v[m] - xu_r[m]).mean()) for m_, v in mal.items()},
        }

    g, v = sonuc.get("gelistirme"), sonuc.get("dogrulama")
    gecti = bool(g and v and g["fazla_xu"] > 0 and g["fazla_ew"] > 0 and v["fazla_xu"] > 0 and v["fazla_ew"] > 0
                 and v["top"]["yillik"] > v["xu"]["yillik"])

    # bugünkü sıralama (önbellekteki son veriyle; canlıda gunluk_defter.py yeniler)
    son_gun = max(x.index[-1] for x in oz.values())
    p_son = S.puan_tablosu(S.gun_tablosu(oz, son_gun)).dropna(subset=["puan"])
    kp = kurulum_portfoyu()

    kayit = {"uretim": f"{datetime.now():%Y-%m-%d %H:%M}", "gecti": gecti, "ilk_n": S.ILK_N,
             "faktorler": S.FAKTORLER,
             "dogrulama": {"fazla_xu": v["fazla_xu"], "fazla_ew": v["fazla_ew"]} if v else None,
             "son": {"tarih": f"{son_gun:%Y-%m-%d}",
                     "liste": [{"sembol": s, "puan": round(float(r.puan), 1)} for s, r in p_son.iterrows()]}}
    S.SONUC_DOSYA.parent.mkdir(parents=True, exist_ok=True)
    S.SONUC_DOSYA.write_text(json.dumps(kayit, ensure_ascii=False, indent=1), encoding="utf-8")
    rapor_yaz(sonuc, gecti, top, xu_r, ew, dn, secim, ay, p_son, kp, son_gun)
    print("RAPOR_5_SIRALAMA.md yazıldı. Geçti:", gecti)


def rapor_yaz(sonuc, gecti, top, xu_r, ew, dn, secim, ay, p_son, kp, son_gun):
    L = ["# Aşama 5 Raporu: Hisseler arası sıralama ve portföy düzeyi sonuç", "",
         f"Üretim: {datetime.now():%Y-%m-%d %H:%M}. Evren: {len(BIST)} BIST hissesi (yaklaşık BIST30). "
         f"Kıyas: XU100 ve evrenin eşit ağırlıklı ortalaması.", "",
         "**Kural:** Her ayın son işlem günü kapanışında beş işaret (" +
         ", ".join(S.FAKTOR_AD.values()) + ") için hisseler sıralanır; ortalama sıra bileşik puandır, ağırlıklar eşit "
         f"ve optimize edilmedi. En güçlü {S.ILK_N} hisse ertesi gün açılışta alınır, bir ay tutulur. Maliyet "
         "(gidiş-dönüş %0,30) yalnızca değişen hisselere uygulanır. Kıyaslar maliyetsizdir (temkinli).", "",
         "**Geçme şartı (önceden yazıldı):** geliştirme ve doğrulama dönemlerinin ikisinde de aylık ortalama fazla getiri "
         "hem XU100'e hem eşit ağırlıklı evrene karşı pozitif, doğrulamada yıllık getiri XU100'den yüksek.", "",
         "**Uyarılar:** Hayatta kalan hisse yanlılığı var ve bu yanlılık en çok momentum sıralamasını iyi gösterir: "
         "evren bugünün büyük hisselerinden seçildi, yani geçmişte çok yükselip büyüyen hisseler (ör. ASTOR, KONTR) "
         "listede, batan ya da küçülenler yok. Gerçek sonuç buradakinden belirgin şekilde zayıf olabilir; bu yüzden "
         "canlı defter (olcum/gunluk_defter.py) asıl sınavdır. İşaretler, Aşama 2'nin geliştirme dönemindeki gösterge tablosuna bakılarak seçildi; "
         "bu yüzden geliştirme dönemi sonucu iyimserdir, asıl ölçü doğrulama dönemidir. Veri hatası şüpheli gün "
         "(±%10,5) içeren hisse-aylar her portföyden çıkarıldı.", "",
         "## Özet", ""]
    v = sonuc.get("dogrulama")
    if v:
        L.append(f"- **Sonuç: {'GEÇTİ' if gecti else 'GEÇMEDİ'}.** Doğrulamada en güçlü {S.ILK_N} hisse yıllık "
                 f"{yuzde(v['top']['yillik'], isaret=True)}, XU100 {yuzde(v['xu']['yillik'], isaret=True)}, eşit ağırlıklı "
                 f"evren {yuzde(v['ew']['yillik'], isaret=True)}.")
        L.append(f"- Doğrulamada aylık ortalama fazla getiri: XU100'e göre {yuzde(v['fazla_xu'], 2, True)} "
                 f"(%90 aralık {yuzde(v['bs_xu']['alt'], 2, True)} … {yuzde(v['bs_xu']['ust'], 2, True)}), "
                 f"eşit ağırlıklı evrene göre {yuzde(v['fazla_ew'], 2, True)} "
                 f"(%90 aralık {yuzde(v['bs_ew']['alt'], 2, True)} … {yuzde(v['bs_ew']['ust'], 2, True)}).")
        L.append(f"- Aralık sıfırı içeriyorsa sonuç şanstan ayırt edilemez; doğrulama yalnızca {v['top']['n']} ay.")
    L.append("- Geçtiyse panel uzun vade kartında hissenin sıralamadaki yerini gösterir; geçmediyse yalnızca bilgi olarak "
             "Detay'da durur. Her durumda karar motor.karar()'dan gelir.")
    L += ["", "## Dönemlere göre (maliyet sonrası)", ""]
    for d, s in sonuc.items():
        L += [f"### {DONEM_AD[d]}", "",
              md_tablo([_satir(f"En güçlü {S.ILK_N}", s["top"]), _satir(f"En zayıf {S.ILK_N} (kıyas)", s["alt"]),
                        _satir("Eşit ağırlıklı evren", s["ew"]), _satir("XU100", s["xu"])],
                       ["Portföy", "Ay", "Yıllık", "Oynaklık", "Sharpe", "En büyük düşüş", "Kazandıran ay"]), "",
              f"Aylık fazla getiri: XU100'e göre {yuzde(s['fazla_xu'], 2, True)} (%90 aralık "
              f"{yuzde(s['bs_xu']['alt'], 2, True)} … {yuzde(s['bs_xu']['ust'], 2, True)}, pozitif olma olasılığı "
              f"%{s['bs_xu']['pozitif_olasilik'] * 100:.0f}); eşit ağırlığa göre {yuzde(s['fazla_ew'], 2, True)} "
              f"(%90 aralık {yuzde(s['bs_ew']['alt'], 2, True)} … {yuzde(s['bs_ew']['ust'], 2, True)}).", ""]
    L += ["## Maliyet duyarlılığı (aylık ortalama, XU100'e göre fazla getiri)", "",
          "Kurumların komisyonu farklı olduğu için sonucu kendi maliyetinize göre okuyun.", ""]
    L.append(md_tablo([[DONEM_AD[d]] + [yuzde(s["maliyet"][m], 2, True) for m in MALIYET_SENARYO] for d, s in sonuc.items()],
                      ["Dönem"] + [f"Gidiş-dönüş %{m * 100:.1f}".replace(".", ",") for m in MALIYET_SENARYO]))
    L += ["", "## İşaretler tek başına (bilgi; seçim bileşik puanla yapılır)", "",
          f"Her işaretin tek başına seçtiği en güçlü {S.ILK_N} hissenin XU100'e göre aylık ortalama fazla getirisi.", ""]
    L.append(md_tablo([[S.FAKTOR_AD[k]] + [yuzde(s["tekil"][k], 2, True) for s in sonuc.values()] for k in S.FAKTORLER],
                      ["İşaret"] + [DONEM_AD[d] for d in sonuc]))
    L += ["", "## Yıllara göre (maliyet sonrası, yıllık toplam)", ""]
    yil = pd.DataFrame({"top": top, "xu": xu_r, "ew": ew}).dropna()
    yt = yil.groupby(yil.index.year).apply(lambda x: (1 + x).prod() - 1)
    L.append(md_tablo([[y, yuzde(r.top, isaret=True), yuzde(r.xu, isaret=True), yuzde(r.ew, isaret=True),
                        yuzde(r.top - r.xu, isaret=True)] for y, r in yt.iterrows()],
                      ["Yıl", f"En güçlü {S.ILK_N}", "XU100", "Eşit ağırlık", "Fark (XU100'e göre)"]))
    L += ["", "Yıllar nominal TL'dir; enflasyon dönemlerinde hepsi şişer, önemli olan farktır.", ""]
    if kp is not None:
        aylik, islem = kp
        L += ["## Portföy düzeyi: uzun vade kanıtlı kurulumları (5.6)", "",
              "Aşama 2'de uzun vadede kanıtlı çıkan kurulumların (uygun rejimde AL) en fazla 5 eşzamanlı pozisyonla "
              "uygulanması. Her pozisyon sermayenin %20'si; yer yoksa sinyal atlanır. İşlem başı ortalamadan farklı olarak "
              "burada gerçek hayattaki sermaye sınırı görülür.", ""]
        satir = []
        for d in ("gelistirme", "dogrulama"):
            m = aylik[[donem(t) == d for t in aylik.index]]
            satir.append(_satir(DONEM_AD[d], portfoy_ozet(m)) + [int((islem.donem == d).sum())])
        L.append(md_tablo(satir, ["Dönem", "Ay", "Yıllık", "Oynaklık", "Sharpe", "En büyük düşüş", "Kazandıran ay", "İşlem"]))
        L.append("")
    L += [f"## Bugünkü sıralama ({son_gun:%d.%m.%Y}, önbellekteki son veri)", ""]
    L.append(md_tablo([[i + 1, s.replace(".IS", ""), sayi(r.puan, 0)] for i, (s, r) in enumerate(p_son.iterrows())],
                      ["Sıra", "Hisse", "Puan"]))
    L += ["", f"Son ay seçimi (sinyal {ay[-1]:%d.%m.%Y}): " + ", ".join(x.replace(".IS", "") for x in secim[-1]), "",
          "Yatırım tavsiyesi değildir. Geçmiş sonuçlar geleceği garanti etmez."]
    (KOK / "RAPOR_5_SIRALAMA.md").write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    main()
