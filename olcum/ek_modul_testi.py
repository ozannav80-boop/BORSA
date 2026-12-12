"""Aşama 5.1 ve 5.3: ek modüllerin evren genelinde ölçümü → RAPOR_4_EKLER.md ve sonuclar/ekler.json

Kullanım: python -m olcum.ek_modul_testi       (önce python -m olcum.kurulum_testi en az bir kez çalışmış olmalı)

Ölçülenler (hepsi geliştirme 2018–2023 / doğrulama 2024 – 10.12.2025 ayrımıyla, maliyet sonrası):
  A. Aşama 2 kurulumlarının yeniden değerlendirmesi: endekse göre fazla getiri, haftaya göre kümelenmiş bootstrap
     güven aralığı, çoklu test düzeltmesi (Benjamini–Hochberg) ve maliyet duyarlılığı (%0,10 / %0,20 / %0,30).
  B. plan.py işlem planı kuralı (panelin "alım bölgesi" planı) 31 BIST + 10 ABD hissesinde.
  C. etkenler.py: etken sert hareket ettiğinde hisse sonraki hafta beklenen yönde gitti mi?
  D. piyasa_yapici.py: toplama / kırılım / mal boşaltma / silkeleme olaylarından sonra ne oldu?
Kanıt şartı (Aşama 2 ile aynı ruhta): geliştirmede ve doğrulamada beklenen getiri pozitif ve kıyası geçiyor,
geliştirmede en az 30, doğrulamada en az 10 örnek. Sonuç ekler.json'a yazılır; panel buna göre karar verir:
kanıtlanmayan modül kararı DEĞİŞTİREMEZ, yalnızca bilgi olarak görünür.
"""
import json
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

import etkenler as E
import piyasa_yapici as PY
import plan as P
from olcum.altyapi import (MALIYET_SENARYO, bh_duzeltme, bootstrap_p, endeks_donemi_getirisi, ileri_getiri, md_tablo,
                           supheli_gunler, tarih_bootstrap, yuzde)
from olcum.evren import BIST, EVREN, GIDIS_DONUS, OLCUM_BAS, donem, endeks_of
from olcum.siralama_testi import ozellik_oku
from olcum.veri_indir import ONBELLEK, yukle

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
EKLER = KOK / "sonuclar" / "ekler.json"
DON = ("gelistirme", "dogrulama")
DON_AD = {"gelistirme": "Geliştirme", "dogrulama": "Doğrulama"}


def _kanit(g, v, alan="fark"):
    """g, v: {n, ort, fark}. Kanıtlı = iki dönemde de `alan` > 0 ve yeterli örnek."""
    return bool(g and v and g["n"] >= 30 and v["n"] >= 10 and g[alan] > 0 and v[alan] > 0 and g["ort"] > 0 and v["ort"] > 0)


# ---------------------------------------------------------------- A. kurulumlar
def kurulumlar_yeniden():
    f_ist = KOK / "sonuclar" / "kurulum_istatistik.json"
    olay = pd.read_parquet(ONBELLEK / "olaylar_asama2.parquet")
    ist = json.loads(f_ist.read_text(encoding="utf-8"))
    olay = olay[olay.donem.isin(DON)].copy()
    # endeks getirisi aynı pencerede (sinyal günü kapanışından çıkış günü kapanışına; yaklaşık)
    endeks_getiri = np.full(len(olay), np.nan)
    for s, grup in olay.groupby("sembol"):
        idx = ozellik_oku(s).index
        ec = yukle(endeks_of(s))["Close"]
        t = grup.t.to_numpy()
        g = grup.gun.to_numpy()
        ok = t + g < len(idx)
        gir = np.where(ok, t, 0)
        cik = np.where(ok, t + g, 0)
        r = endeks_donemi_getirisi(ec, idx[gir], idx[cik])
        r[~ok] = np.nan
        endeks_getiri[olay.index.get_indexer(grup.index)] = r
    olay["endeks"] = endeks_getiri
    olay["fazla"] = olay.getiri - olay.yon * olay.endeks
    olay["brut"] = olay.getiri + ist["maliyet_gidis_donus"]
    satir = []
    for (k, ufuk), grup in olay.groupby(["kurulum", "ufuk"]):
        baslik = ist["kurulumlar"][k]["baslik"]
        v = grup[grup.donem == "dogrulama"]
        if len(v) < 10:
            continue
        bs = tarih_bootstrap(v.getiri.values, v.tarih.values)
        bsf = tarih_bootstrap(v.fazla.values, v.tarih.values)
        mal = [float((v.brut - m).mean()) for m in MALIYET_SENARYO]
        satir.append(dict(kurulum=k, baslik=baslik, ufuk=int(ufuk), n=len(v), ort=float(v.getiri.mean()),
                          alt=bs["alt"], ust=bs["ust"], fazla=float(v.fazla.mean()), fazla_alt=bsf["alt"],
                          fazla_ust=bsf["ust"], p=bootstrap_p(v.getiri.values, v.tarih.values), mal=mal))
    anlamli = bh_duzeltme([s["p"] for s in satir], q=0.10)
    for s, a in zip(satir, anlamli):
        s["bh"] = bool(a)
    return satir


# ---------------------------------------------------------------- B. plan kuralı
def plan_islemleri(x):
    """plan.plan_karnesi ile aynı kural, ama tarihli işlem listesi döner (tüm geçmiş, 250. günden itibaren)."""
    A = x["ATR"].to_numpy(float)
    o, h, l, c = (x[k].to_numpy(float) for k in ("Open", "High", "Low", "Close"))
    S1, R1 = x["S1"].to_numpy(float), x["R1"].to_numpy(float)
    n, t, out = len(x), 250, []
    while t < n - 1:
        k = P._kural(c[t], A[t], S1[t], R1[t])
        if not k or k[1] <= 0:
            t += 1
            continue
        giris, stop, hedef = k
        girdi = None
        for j in range(t + 1, min(n, t + 1 + P.GECERLILIK)):
            if l[j] <= giris:
                girdi = (j, min(o[j], giris))
                break
        if girdi is None:
            t += P.GECERLILIK
            continue
        j, gf = girdi
        cj, cf, sonuc = P._simule(o, h, l, c, j, gf, stop, hedef)
        if sonuc == "sure" and cj >= n - 1 and cj - j < P.MAKS_TUTMA:
            break
        net = (cf * (1 - P.MALIYET)) / (gf * (1 + P.MALIYET)) - 1
        out.append((x.index[t], x.index[j], x.index[cj], net, cj - j + 1, sonuc))
        t = cj + 1
    return pd.DataFrame(out, columns=["sinyal", "giris", "cikis", "getiri", "sure", "sonuc"])


def plan_testi():
    tum = []
    taban = {d: [] for d in DON}
    for s in EVREN:
        x = ozellik_oku(s)
        isl = plan_islemleri(x)
        if isl.empty:
            continue
        isl["sembol"] = s
        isl["donem"] = [donem(t) for t in isl.sinyal]
        sup = supheli_gunler(x, s)
        # veri hatası şüpheli günü içeren işlemleri at
        pos = x.index.get_indexer(isl.giris), x.index.get_indexer(isl.cikis)
        isl = isl[[not sup[a:b + 1].any() for a, b in zip(*pos)]]
        ec = yukle(endeks_of(s))["Close"]
        isl["fazla"] = isl.getiri - endeks_donemi_getirisi(ec, isl.giris, isl.cikis)
        tum.append(isl)
        # kıyas: aynı dönemde herhangi bir gün alıp ortalama süre kadar tutmak
        gun = max(1, int(round(isl.sure.mean())))
        r = ileri_getiri(x, gun, sup)
        dn = np.array([donem(t) for t in x.index])
        for d in DON:
            taban[d].append(r[dn == d])
    isl = pd.concat(tum, ignore_index=True)
    sonuc = {}
    for d in DON:
        v = isl[isl.donem == d]
        tb = np.concatenate(taban[d])
        tb = float(np.nanmean(tb))
        bs = tarih_bootstrap(v.getiri.values, v.sinyal.values)
        sonuc[d] = dict(n=len(v), ort=float(v.getiri.mean()), taban=tb, fark=float(v.getiri.mean()) - tb,
                        fazla=float(v.fazla.mean()), isabet=float((v.getiri > 0).mean()),
                        hedef=float((v.sonuc == "hedef").mean()), stop=float((v.sonuc == "stop").mean()),
                        sure=float(v.sure.mean()), alt=bs["alt"], ust=bs["ust"])
    sonuc["kanitli"] = _kanit(sonuc["gelistirme"], sonuc["dogrulama"]) and sonuc["dogrulama"]["fazla"] > 0
    bist = isl[isl.sembol.str.endswith(".IS") & (isl.donem == "dogrulama")]
    sonuc["bist_dogrulama"] = dict(n=len(bist), ort=float(bist.getiri.mean()) if len(bist) else None)
    return sonuc


# ---------------------------------------------------------------- C. etkenler
def _sayim(t):
    return (0, 0.0, 0.0) if not t else (t["n"], t["n"] * t["isabet"], t["n"] * t["taban"])


def etken_testi():
    """Her BIST hissesinin sektör etkenleri + XU100 + USDTRY için takip testi. Dönemler, testin kesilmiş veriyle iki
    kez çalıştırılıp farkı alınarak ayrılır (test her hafta yalnızca geçmiş haftaları kullanır)."""
    satir, toplam = [], {d: [0, 0.0, 0.0] for d in DON}
    for s in BIST:
        h = yukle(s)["Close"]
        for tk, yon, neden in E.adaylar(s):
            e = yukle(tk)
            if e is None or len(e) < 200:
                continue
            ec = e["Close"]
            kes = {d: pd.Timestamp(t) for d, t in (("gelistirme", "2023-12-31"), ("dogrulama", "2025-12-10"))}
            g = _sayim(E.takip_testi(h[h.index <= kes["gelistirme"]], ec[ec.index <= kes["gelistirme"]]))
            gv = _sayim(E.takip_testi(h[h.index <= kes["dogrulama"]], ec[ec.index <= kes["dogrulama"]]))
            v = tuple(b - a for a, b in zip(g, gv))
            for d, sy in (("gelistirme", g), ("dogrulama", v)):
                for i in range(3):
                    toplam[d][i] += sy[i]
            if v[0] >= 5:
                satir.append((s, E.AD.get(tk, tk), g[0], g[1] / g[0] if g[0] else np.nan, g[2] / g[0] if g[0] else np.nan,
                              v[0], v[1] / v[0], v[2] / v[0]))
    ozet = {d: dict(n=int(n), isabet=i / n if n else np.nan, taban=t / n if n else np.nan) for d, (n, i, t) in toplam.items()}
    for d in DON:
        o = ozet[d]
        o["ort"], o["fark"] = o["isabet"], o["isabet"] - o["taban"]
    kanitli = bool(ozet["gelistirme"]["n"] >= 30 and ozet["dogrulama"]["n"] >= 10 and
                   ozet["gelistirme"]["fark"] > 0.02 and ozet["dogrulama"]["fark"] > 0.02)
    return {"ozet": ozet, "satir": satir, "kanitli": kanitli}


# ---------------------------------------------------------------- D. piyasa yapıcı izi
def py_testi(ufuklar=(5, 10, 20)):
    kayit = []
    for s in EVREN:
        x = ozellik_oku(s)
        if x["Volume"].tail(250).sum() <= 0:
            continue
        sup = supheli_gunler(x, s)
        ec = yukle(endeks_of(s))["Close"]
        dn = np.array([donem(t) for t in x.index])
        maske = {k: PY._seyrelt(v).to_numpy() for k, v in PY.olay_maskeleri(x).items()}
        for u in ufuklar:
            r = ileri_getiri(x, u, sup)
            er = endeks_donemi_getirisi(ec, x.index, x.index[np.minimum(np.arange(len(x)) + u, len(x) - 1)])
            for d in DON:
                m_d = (dn == d) & np.isfinite(r)
                kayit.append((s, "taban", u, d, r[m_d], (r - er)[m_d], x.index[m_d]))
                for tur, mk in maske.items():
                    m = m_d & mk
                    kayit.append((s, tur, u, d, r[m], (r - er)[m], x.index[m]))
    out = {}
    for tur in list(PY.TURLER):
        out[tur] = {"yon": PY.TURLER[tur]["yon"], "ad": PY.TURLER[tur]["ad"]}
        for u in ufuklar:
            for d in DON:
                ol = [k for k in kayit if k[1] == tur and k[2] == u and k[3] == d]
                tb = [k for k in kayit if k[1] == "taban" and k[2] == u and k[3] == d]
                r = np.concatenate([k[4] for k in ol]) if ol else np.array([])
                fz = np.concatenate([k[5] for k in ol]) if ol else np.array([])
                tr = np.concatenate([k[6] for k in ol]) if ol else np.array([], "datetime64[ns]")
                taban = float(np.nanmean(np.concatenate([k[4] for k in tb])))
                bs = tarih_bootstrap(r, tr)
                out[tur][f"{d}_{u}"] = dict(n=len(r), ort=float(np.nanmean(r)) if len(r) else np.nan, taban=taban,
                                            fark=float(np.nanmean(r)) - taban if len(r) else np.nan,
                                            fazla=float(np.nanmean(fz)) if len(fz) else np.nan,
                                            alt=bs["alt"], ust=bs["ust"])
        g, v = out[tur]["gelistirme_10"], out[tur]["dogrulama_10"]
        y = out[tur]["yon"]
        # yön: olumlu olaylarda fark > 0, olumsuz (mal boşaltma) olaylarda fark < 0 beklenir
        out[tur]["kanitli"] = bool(g["n"] >= 30 and v["n"] >= 10 and y * g["fark"] > 0 and y * v["fark"] > 0
                                   and y * v["fazla"] > 0)
    return out


# ---------------------------------------------------------------- rapor
def main():
    A = kurulumlar_yeniden()
    B = plan_testi()
    C = etken_testi()
    D = py_testi()
    ekler = {"uretim": f"{datetime.now():%Y-%m-%d %H:%M}",
             "plan": {"kanitli": B["kanitli"], "dogrulama": B["dogrulama"]},
             "etken": {"kanitli": C["kanitli"], "ozet": C["ozet"]},
             "piyasa_yapici": {t: {"kanitli": v["kanitli"]} for t, v in D.items()},
             "kurulum_bh": [s["kurulum"] + f"_{s['ufuk']}" for s in A if s["bh"]]}
    EKLER.parent.mkdir(parents=True, exist_ok=True)
    EKLER.write_text(json.dumps(ekler, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    rapor_yaz(A, B, C, D)
    print("RAPOR_4_EKLER.md yazıldı.", {k: (v["kanitli"] if isinstance(v, dict) and "kanitli" in v else v)
                                        for k, v in ekler.items() if k in ("plan", "etken")})


def _y(x, nd=2):
    return yuzde(x, nd, True)


def rapor_yaz(A, B, C, D):
    L = ["# Aşama 5 Raporu: Ek modüllerin evren genelinde ölçümü", "",
         f"Üretim: {datetime.now():%Y-%m-%d %H:%M}. Evren: {len(EVREN)} hisse (31 BIST + 10 ABD). "
         "Dönemler: geliştirme 2018–2023, doğrulama 2024 – 10.12.2025. Son 12 ay kullanılmadı.", "",
         "**Neden?** Panelde Aşama 3'ten sonra eklenen işlem planı, dış etkenler ve büyük oyuncu izi kararı "
         "etkiliyordu ama hiçbiri evren genelinde ölçülmemişti. Ayrıca Aşama 2 sonuçları yalnızca mutlak getiriyle, "
         "tek maliyet varsayımıyla ve aynı günlerde açılan işlemlerin birbirine bağlılığı düzeltilmeden raporlanmıştı.", "",
         "**Kural:** Bu rapordaki 'kanıtlı' etiketi taşımayan modül panelde kararı değiştiremez, yalnızca bilgi olarak "
         "görünür. Sonuç `olcum/sonuclar/ekler.json` dosyasına yazılır.", "",
         "## Özet", ""]
    L.append(f"- **İşlem planı (alım bölgesi) kuralı:** {'KANITLI' if B['kanitli'] else 'kanıtlı değil'}. Doğrulamada "
             f"{B['dogrulama']['n']} işlem, işlem başı {_y(B['dogrulama']['ort'])}, aynı süre rastgele tutmak "
             f"{_y(B['dogrulama']['taban'])}, endekse göre fazla {_y(B['dogrulama']['fazla'])}.")
    o = C["ozet"]
    L.append(f"- **Dış etkenler (takip testi):** {'KANITLI' if C['kanitli'] else 'kanıtlı değil'}. Doğrulamada "
             f"{o['dogrulama']['n']} sert etken haftası, isabet %{o['dogrulama']['isabet'] * 100:.0f}, bilgisiz tahmin "
             f"%{o['dogrulama']['taban'] * 100:.0f}.")
    L.append("- **Büyük oyuncu izi:** " + "; ".join(f"{v['ad']} {'kanıtlı' if v['kanitli'] else 'kanıtlı değil'}"
                                                  for v in D.values()) + ".")
    kisa = [s for s in A if s["ufuk"] == 2]
    pozitif_dusuk = [s["baslik"] for s in kisa if s["mal"][0] > 0]
    L.append(f"- **Kısa vade ve maliyet:** gidiş-dönüş %0,10 maliyette doğrulamada pozitif kalan 2 günlük kurulum: "
             f"{', '.join(pozitif_dusuk) if pozitif_dusuk else 'yok'}. "
             f"Çoklu test düzeltmesinden (BH, %10) geçen kurulum: "
             f"{', '.join(s['baslik'] + ' (' + str(s['ufuk']) + ' gün)' for s in A if s['bh']) or 'yok'}.")
    L += ["", "## A. Aşama 2 kurulumları, yeniden (doğrulama dönemi, rejim filtresi yok)", "",
          "Ortalama: maliyet (%0,30) sonrası işlem başı getiri. Aralık: aynı haftada açılan işlemler birlikte "
          "yeniden örneklenerek %90 güven aralığı. Endekse göre: işlem getirisinden aynı pencerede endeks getirisi "
          "düşülür (SAT için tersi). BH: 28 test birlikte düşünüldüğünde şans eseri olmadığı söylenebilir mi?", ""]
    rows = []
    for s in sorted(A, key=lambda s: (s["ufuk"], -s["ort"])):
        rows.append([s["baslik"], s["ufuk"], s["n"], _y(s["ort"]), f"{_y(s['alt'])} … {_y(s['ust'])}", _y(s["fazla"]),
                     f"{_y(s['fazla_alt'])} … {_y(s['fazla_ust'])}"] + [_y(m) for m in s["mal"]] +
                    ["evet" if s["bh"] else "hayır"])
    L.append(md_tablo(rows, ["Kurulum", "Gün", "n", "Ortalama", "%90 aralık", "Endekse göre", "%90 aralık"] +
                      [f"Maliyet %{m * 100:.1f}".replace(".", ",") for m in MALIYET_SENARYO] + ["BH"]))
    L += ["", "Okuma: aralık sıfırı içeriyorsa sonuç şanstan ayırt edilemez. 'Endekse göre' negatifken mutlak "
          "ortalama pozitifse, kazanç kurulumdan değil piyasanın genel yükselişinden gelmiştir.", "",
          "## B. İşlem planı kuralı (plan.py)", "",
          "Kural: en yakın güçlü desteğin 0,25 ATR üstüne limit alış, zarar kes desteğin 1 ATR altı, hedef en yakın "
          "direnç (ya da 2 × risk). Emir 10 gün geçerli, en çok 40 gün tutulur. Kıyas: aynı dönemde herhangi bir gün "
          "alıp kuralın ortalama süresi kadar tutmak.", ""]
    L.append(md_tablo([[DON_AD[d], B[d]["n"], f"%{B[d]['isabet'] * 100:.0f}", f"%{B[d]['hedef'] * 100:.0f}",
                        f"{B[d]['sure']:.0f}", _y(B[d]["ort"]), f"{_y(B[d]['alt'])} … {_y(B[d]['ust'])}",
                        _y(B[d]["taban"]), _y(B[d]["fazla"])] for d in DON],
                      ["Dönem", "İşlem", "Kârlı", "Hedefe ulaşan", "Ort. gün", "İşlem başı", "%90 aralık",
                       "Rastgele (aynı süre)", "Endekse göre"]))
    L += ["", f"Sonuç: **{'kanıtlı' if B['kanitli'] else 'kanıtlı değil'}** (şart: iki dönemde de pozitif, rastgeleyi "
          "geçiyor ve doğrulamada endekse göre pozitif). Kanıtlı değilse panel planı 'koşullu plan' olarak gösterir, "
          "üst etikette AL yazmaz.", "", "## C. Dış etkenler (etkenler.py)", "",
          "Test: etken bir haftada sert hareket ettiğinde (oynaklığının 1 katından fazla), hisse SONRAKİ hafta geçmiş "
          "betanın söylediği yönde gitti mi? Beta her hafta yalnızca önceki 2 yılla hesaplanır. Bilgisiz tahmin: "
          "hissenin geçmişteki yükselen hafta oranı. Kanıt şartı: iki dönemde de isabet bilgisiz tahminden en az 2 puan "
          "yüksek.", ""]
    L.append(md_tablo([[DON_AD[d], o[d]["n"], yuzde(o[d]["isabet"]), yuzde(o[d]["taban"]),
                        f"{o[d]['fark'] * 100:+.1f} puan".replace(".", ",")] for d in DON],
                      ["Dönem", "Sert etken haftası", "İsabet", "Bilgisiz tahmin", "Fark"]))
    if C["satir"]:
        L += ["", "Hisse–etken çiftleri (doğrulamada en az 5 örnek; tek tek örnek sayısı küçük, şansla iyi/kötü görünebilir):", ""]
        L.append(md_tablo([[s.replace(".IS", ""), e, gn, yuzde(gi, 0), vn, yuzde(vi, 0), yuzde(vt, 0)]
                           for s, e, gn, gi, gt, vn, vi, vt in C["satir"]],
                          ["Hisse", "Etken", "Gel. n", "Gel. isabet", "Doğ. n", "Doğ. isabet", "Doğ. bilgisiz"]))
    L += ["", "## D. Büyük oyuncu izi (piyasa_yapici.py)", "",
          "Olay günü kapanışında bilinir, ertesi gün açılışta alınır, 5/10/20 gün sonra kapanışta satılır (maliyet "
          "sonrası). Kıyas: aynı dönemde herhangi bir gün. Mal boşaltma olumsuz bir olaydır; orada 'fark'ın negatif "
          "olması beklenir.", ""]
    rows = []
    for t, v in D.items():
        for u in (5, 10, 20):
            for d in DON:
                s = v[f"{d}_{u}"]
                rows.append([v["ad"], u, DON_AD[d], s["n"], _y(s["ort"]), _y(s["taban"]), _y(s["fark"]), _y(s["fazla"]),
                             f"{_y(s['alt'])} … {_y(s['ust'])}"])
    L.append(md_tablo(rows, ["Olay", "Gün", "Dönem", "n", "Ortalama", "Herhangi gün", "Fark", "Endekse göre", "%90 aralık"]))
    L += ["", "Kanıt: " + "; ".join(f"{v['ad']}: {'kanıtlı' if v['kanitli'] else 'kanıtlı değil'}" for v in D.values()) +
          " (10 günlük ufuk, iki dönemde de beklenen yönde ve doğrulamada endekse göre de).", "",
          "Yatırım tavsiyesi değildir. Geçmiş sonuçlar geleceği garanti etmez."]
    (KOK / "RAPOR_4_EKLER.md").write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    main()
