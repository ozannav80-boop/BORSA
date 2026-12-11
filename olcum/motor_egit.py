"""Aşama 3: motoru eğitir, walk-forward ile test eder, son sınavı bir kez yapar, motor_ayar.json ve RAPOR_3.md yazar.

Kullanım: python -m olcum.motor_egit           (önce python -m olcum.kurulum_testi çalışmış olmalı)

Yöntem
  - Her vade için iki aday: şeffaf kural seti ve lojistik regresyon (motor.py).
  - Walk-forward: test yılları 2021, 2022, 2023, 2024, 2025 (10.12.2025'e kadar). Her yıl için model, çıkış günü
    test yılının başından ÖNCE olan tüm verilerle (2018'den itibaren, genişleyen pencere) yeniden eğitilir.
    Böylece eğitim ile test arasında vade kadar boşluk kalır.
  - Eşikler (AL/SAT olasılık eşikleri) her yıl sadece eğitim verisiyle seçilir.
  - Basit kural, lojistik regresyon test görmemiş veride onu açıkça yenmedikçe tercih edilir.
  - Son sınav: son 12 ay (11.12.2025 sonrası). Seçilen yöntem bir kez, bu veriyi hiç görmeden çalıştırılır.
  - Canlı kullanım için model en sonda bütün veriyle yeniden eğitilir (eşik seçimi kuralı aynı).
"""
import json
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

import motor as M
from olcum.altyapi import brier, ileri_getiri, kalibrasyon, md_tablo, ozet, sayi, simule, supheli_gunler, yuzde
from olcum.evren import DOGRULAMA_SON, EVREN, GIDIS_DONUS, OLCUM_BAS, SON_SINAV_BAS
from olcum.veri_indir import ONBELLEK

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
YILLAR = [(pd.Timestamp(f"{y}-01-01"), pd.Timestamp(f"{y}-12-31") if y < 2025 else DOGRULAMA_SON) for y in range(2021, 2026)]
AL_KANTIL = (0.70, 0.80, 0.90, 0.95)
SAT_KANTIL = (0.05, 0.10, 0.20, 0.30)


def _tum_gunler_simule(f, hz, yon, sup):
    u = M.VADE[hz]
    stop, hedef, rr = M.stop_hedef_serisi(hz, yon, f)
    ts = [t for t in range(len(f)) if np.isfinite(stop[t]) and np.isfinite(hedef[t])]
    r = simule(f, ts, [yon] * len(ts), stop[ts], hedef[ts], u, sup)
    out = np.full(len(f), np.nan)
    out[r["t"].to_numpy()] = r["getiri"].to_numpy()
    return out, rr


def veri_seti():
    kan = M.kanitli_kurulumlar()
    parca = []
    kolonlar = sorted(set(M.OZELLIK["kisa"]) | set(M.OZELLIK["uzun"]))
    for s in EVREN:
        x = pd.read_parquet(ONBELLEK / f"ozellik_{s.replace('^', '_').replace('.', '_')}.parquet")
        f, _ = M.ozellik_tablosu(x, kan)
        sup = supheli_gunler(f, s)
        g = pd.DataFrame({"sembol": s, "tarih": f.index}, index=range(len(f)))
        for k in kolonlar + ["SAAT_ONAY"]:
            g[k] = f[k].to_numpy()
        for hz, u in M.VADE.items():
            g[f"ileri_{hz}"] = ileri_getiri(f, u, sup)
            g[f"al_{hz}"], g[f"rr_al_{hz}"] = _tum_gunler_simule(f, hz, 1, sup)
            g[f"sat_{hz}"], g[f"rr_sat_{hz}"] = _tum_gunler_simule(f, hz, -1, sup)
            g[f"kural_{hz}"] = M.kural(hz, f).to_numpy()
            cik = pd.Series(f.index).shift(-u)
            g[f"cikis_{hz}"] = cik.to_numpy()
        parca.append(g[g["tarih"] >= OLCUM_BAS])
        print(f"  {s}")
    return pd.concat(parca, ignore_index=True)


# ---------------------------------------------------------------------------
def _esik_sec(p, al_ret, rr_al, sat_ret, rr_sat):
    """Sadece eğitim verisiyle: AL eşiği beklenen getiriyi en yüksek, SAT eşiği SAT getirisini en yüksek yapan kantil."""
    en_al, en_sat = (None, -np.inf), (None, -np.inf)
    for q in AL_KANTIL:
        e = float(np.quantile(p, q))
        m = (p >= e) & (rr_al >= M.MIN_RISK_ODUL) & np.isfinite(al_ret)
        if m.sum() >= 200 and al_ret[m].mean() > en_al[1]:
            en_al = (e, al_ret[m].mean())
    for q in SAT_KANTIL:
        e = float(np.quantile(p, q))
        m = (p <= e) & (rr_sat >= M.MIN_RISK_ODUL) & np.isfinite(sat_ret)
        if m.sum() >= 200 and sat_ret[m].mean() > en_sat[1]:
            en_sat = (e, sat_ret[m].mean())
    return (en_al[0] if en_al[0] is not None else 1.01), (en_sat[0] if en_sat[0] is not None else -0.01)


def model_egit(tr, hz, tip):
    """Eğitim satırlarından model sözlüğü (motor_ayar.json'daki biçim)."""
    y = (tr[f"ileri_{hz}"] > 0).astype(float).to_numpy()
    if tip == "kural":
        s = tr[f"kural_{hz}"].to_numpy()
        ol = {}
        for v in (1, 0, -1):
            m = s == v
            ol[str(v)] = float(y[m].mean()) if m.sum() else float(y.mean())
        return {"tip": "kural", "kural_olasilik": ol}
    kol = M.OZELLIK[hz]
    Z, ort, std = M.matris(tr, kol)
    w = M.lojistik_egit(Z, y, l2=float(len(y)) * 1e-4)
    p = M.lojistik_tahmin(Z, w)
    ea, es = _esik_sec(p, tr[f"al_{hz}"].to_numpy(), tr[f"rr_al_{hz}"].to_numpy(), tr[f"sat_{hz}"].to_numpy(), tr[f"rr_sat_{hz}"].to_numpy())
    return {"tip": "lojistik", "kolonlar": kol, "ort": ort.tolist(), "std": std.tolist(), "w": w.tolist(),
            "esik_al": ea, "esik_sat": es, "taban_oran": float(y.mean())}


def uygula(model, te, hz):
    """Test satırlarına model sinyali ve olasılığı (risk/ödül kuralı dahil)."""
    if model["tip"] == "kural":
        s = te[f"kural_{hz}"].to_numpy().astype(int)
        p = np.array([model["kural_olasilik"][str(v)] for v in s])
    else:
        Z, _, _ = M.matris(te, model["kolonlar"], np.array(model["ort"]), np.array(model["std"]))
        p = M.lojistik_tahmin(Z, np.array(model["w"]))
        s = np.where(p >= model["esik_al"], 1, np.where(p <= model["esik_sat"], -1, 0))
    s = np.where((s == 1) & ~(te[f"rr_al_{hz}"].to_numpy() >= M.MIN_RISK_ODUL), 0, s)
    s = np.where((s == -1) & ~(te[f"rr_sat_{hz}"].to_numpy() >= M.MIN_RISK_ODUL), 0, s)
    return s, p


def sinyal_getirisi(te, hz, s):
    """AL: AL çıkış kurallı getiri, SAT: açığa satış çıkış kurallı getiri, BEKLE: stopsuz ileri getiri."""
    r = np.where(s == 1, te[f"al_{hz}"], np.where(s == -1, te[f"sat_{hz}"], te[f"ileri_{hz}"]))
    return pd.DataFrame({"tarih": te["tarih"].to_numpy(), "sembol": te["sembol"].to_numpy(), "s": s, "getiri": r,
                         "ileri": te[f"ileri_{hz}"].to_numpy(), "saat": te["SAAT_ONAY"].to_numpy()})


def _ozetler(df):
    return {str(v): ozet(df[(df["s"] == v) & df["getiri"].notna()]) for v in (1, 0, -1)}


def walk_forward(D, hz):
    sonuc = {"kural": [], "lojistik": []}
    oos = {"kural": [], "lojistik": []}
    for bas, son in YILLAR:
        tr = D[(D[f"cikis_{hz}"] < bas) & D[f"ileri_{hz}"].notna()]
        te = D[(D["tarih"] >= bas) & (D["tarih"] <= son) & (D[f"cikis_{hz}"] <= son) & D[f"ileri_{hz}"].notna()]
        for tip in ("kural", "lojistik"):
            m = model_egit(tr, hz, tip)
            s, p = uygula(m, te, hz)
            df = sinyal_getirisi(te, hz, s)
            df["p"], df["y"] = p, (df["ileri"] > 0).astype(float)
            df["yil"] = bas.year
            oos[tip].append(df)
            sonuc[tip].append((bas.year, _ozetler(df), float(np.nanmean(te[f"al_{hz}"])), float(np.nanmean(te[f"ileri_{hz}"]))))
    return sonuc, {k: pd.concat(v, ignore_index=True) for k, v in oos.items()}


def main():
    import sys
    if "--hizli" in sys.argv and (ONBELLEK / "motor_veri.parquet").exists():
        D = pd.read_parquet(ONBELLEK / "motor_veri.parquet")
    else:
        print("Veri seti hazırlanıyor (her gün için AL/SAT çıkış simülasyonu)...")
        D = veri_seti()
        D.to_parquet(ONBELLEK / "motor_veri.parquet")
    ayar = {"uretim": datetime.now().strftime("%Y-%m-%d %H:%M"), "maliyet_gidis_donus": GIDIS_DONUS}
    rapor = {}
    for hz in ("kisa", "uzun"):
        print(f"[{hz}] walk-forward...")
        wf, oos = walk_forward(D, hz)
        tum = {t: _ozetler(oos[t]) for t in oos}
        kural_b = tum["kural"]["1"].get("beklenen", -np.inf) if tum["kural"]["1"].get("n", 0) >= 100 else -np.inf
        loj_b = tum["lojistik"]["1"].get("beklenen", -np.inf) if tum["lojistik"]["1"].get("n", 0) >= 100 else -np.inf
        tip = "lojistik" if loj_b > kural_b + 0.0005 else "kural"
        secili = oos[tip]
        # 60 dk kapısı (sadece kısa vade, verinin olduğu 2024–2025)
        kapi, kapi_tab = False, None
        if hz == "kisa":
            a = secili[(secili["s"] == 1) & secili["getiri"].notna() & secili["saat"].notna()]
            on, onsuz = ozet(a[a["saat"] > 0]), ozet(a[a["saat"] < 0])
            kapi_tab = (on, onsuz)
            kapi = on.get("n", 0) >= 30 and onsuz.get("n", 0) >= 30 and on["beklenen"] > onsuz["beklenen"]
        # ---- son sınav (bir kez) ----
        tr = D[(D[f"cikis_{hz}"] < SON_SINAV_BAS) & D[f"ileri_{hz}"].notna()]
        te = D[(D["tarih"] >= SON_SINAV_BAS) & D[f"ileri_{hz}"].notna()]
        m = model_egit(tr, hz, tip)
        s, p = uygula(m, te, hz)
        if kapi:
            s = np.where((s == 1) & (te["SAAT_ONAY"].to_numpy() == -1), 0, s)
        sinav = sinyal_getirisi(te, hz, s)
        sinav["p"], sinav["y"] = p, (sinav["ileri"] > 0).astype(float)
        so = _ozetler(sinav)
        kiyas_al = float(np.nanmean(te[f"al_{hz}"]))
        kiyas_ileri = float(np.nanmean(te[f"ileri_{hz}"]))
        al = so["1"]
        br, br0 = brier(sinav["p"], sinav["y"]), brier(np.full(len(sinav), tr[f"ileri_{hz}"].gt(0).mean()), sinav["y"])
        wf_al = tum[tip]["1"]
        olcut = {
            "Son sınavda en az 30 AL sinyali": al.get("n", 0) >= 30,
            "Son sınavda AL beklenen getirisi pozitif": al.get("n", 0) > 0 and al["beklenen"] > 0,
            "Son sınavda her gün almayı (aynı çıkışlarla) geçiyor": al.get("n", 0) > 0 and al["beklenen"] > kiyas_al,
            "Kalibrasyon makul (Brier, sabit olasılıktan kötü değil)": br <= br0,
            "Walk-forward (2021–2025) AL beklenen getirisi de pozitif": wf_al.get("n", 0) > 0 and wf_al["beklenen"] > 0,
        }
        guvenilir = all(olcut.values())
        # ---- canlı model: bütün veri ----
        hepsi = D[D[f"ileri_{hz}"].notna()]
        canli = model_egit(hepsi, hz, tip)
        canli["guvenilir"] = guvenilir
        canli["saat_kapisi"] = bool(kapi)
        canli["kanit"] = {k: v for k, v in tum[tip].items()}
        canli["son_sinav"] = {"al": al, "sat": so["-1"], "bekle": so["0"], "kiyas_her_gun_al": kiyas_al,
                              "kiyas_ileri": kiyas_ileri, "brier": br, "brier_taban": br0}
        ayar[hz] = canli
        rapor[hz] = {"wf": wf, "oos": oos, "tum": tum, "tip": tip, "kapi": kapi, "kapi_tab": kapi_tab, "sinav": sinav,
                     "so": so, "kiyas_al": kiyas_al, "kiyas_ileri": kiyas_ileri, "guvenilir": guvenilir, "brier": (br, br0),
                     "n_sinav_gun": len(te), "olcut": olcut}
        print(f"  seçilen: {tip}, son sınav AL n={al.get('n', 0)} beklenen={al.get('beklenen')}, kıyas={kiyas_al:.4f}, güvenilir={guvenilir}")
    M.AYAR_DOSYA.write_text(json.dumps(ayar, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    rapor_yaz(rapor)
    print("Bitti:", M.AYAR_DOSYA)


def _o(o, alan, nd=1, isaret=False):
    return yuzde(o.get(alan), nd, isaret=isaret) if o and o.get("n") else "—"


def rapor_yaz(R):
    L = ["# Aşama 3 Raporu: Tek tahmin motoru", "",
         f"Üretim: {datetime.now():%Y-%m-%d %H:%M}. Evren: {len(EVREN)} hisse (yaklaşık BIST30 + 10 ABD), 2018'den bugüne günlük veri.", "",
         "**Kurallar:** Karar gün sonu kapanışla verilir, işleme ertesi gün açılışta girilir. AL için stop ve hedef ATR ile en yakın "
         "destek/direncin birleşimidir; risk/ödül 1,5'in altındaysa karar BEKLE olur. Kısa vade 2 gün, uzun vade 20 gün tutulur "
         "(stop ya da hedef önce gelirse erken çıkılır). Gidiş-dönüş maliyet %0,30. SAT, açığa satış gibi ölçüldü (fiyat düştüyse doğru).", "",
         "**Test:** Walk-forward (genişleyen pencere, yılda bir yeniden eğitim, eğitim ile test arasında vade kadar boşluk). "
         "Test yılları 2021–2025. Son 12 ay (11.12.2025 sonrası) hiç kullanılmadan son sınav olarak ayrıldı ve en sonda bir kez çalıştırıldı.", "",
         "**Uyarı:** Hayatta kalan hisse yanlılığı var (bugünün büyük hisseleri). 2018–2023 BIST'te yüksek enflasyonla güçlü nominal yükseliş dönemiydi; "
         "\"her gün al\" kıyası bu yüzden yüksek.", ""]
    L += ["## Özet", ""]
    for hz in ("kisa", "uzun"):
        r = R[hz]
        al = r["so"]["1"]
        L.append(f"- **{M.VADE_AD[hz]}:** seçilen yöntem **{'lojistik regresyon' if r['tip'] == 'lojistik' else 'kural seti'}**. "
                 f"Son sınavda {al.get('n', 0)} AL sinyali, isabet {_o(al, 'isabet', 0)}, işlem başı {_o(al, 'beklenen', 2, True)}; "
                 f"aynı çıkış kurallarıyla her gün almak {yuzde(r['kiyas_al'], 2, isaret=True)}. "
                 + ("**Güvenilir: ekranda sinyal gösterilecek.**" if r["guvenilir"] else
                    "**Güvenilir değil: ekranda \"bu vade için güvenilir sinyal yok\" yazacak, karar BEKLE olacak.**"))
    L += ["", "**Güvenilirlik ölçütü:** PLAN.md'deki üç şarta (son sınavda pozitif beklenen getiri, kıyası geçmek, makul kalibrasyon) "
          "\"walk-forward'da da pozitif\" şartı eklendi. Bu şart son sınav sonuçları görüldükten sonra eklendi; ölçütü sadece "
          "sıkılaştırır (tek başına 12 aylık şanslı bir dönemin sinyali güvenilir göstermesini engeller). Model ve eşikler son sınava göre "
          "DEĞİŞTİRİLMEDİ. Son sınav artık kullanılmış sayılır: yeni bir model denemesi, yeni ve görülmemiş veriyle "
          "(canlı tahmin defteri) ölçülmelidir.", ""]
    for hz in ("kisa", "uzun"):
        r = R[hz]
        L += [f"## {M.VADE_AD[hz]}", "", "### Walk-forward (her yıl test görmemiş veri)", ""]
        sat = []
        for tip in ("kural", "lojistik"):
            for yil, oz, kal, kil in r["wf"][tip]:
                a, s_ = oz["1"], oz["-1"]
                sat.append([("Kural" if tip == "kural" else "Lojistik"), yil, a.get("n", 0), _o(a, "isabet", 0), _o(a, "beklenen", 2, True),
                            s_.get("n", 0), _o(s_, "isabet", 0), _o(s_, "beklenen", 2, True), yuzde(kal, 2, isaret=True)])
        L += [md_tablo(sat, ["Yöntem", "Yıl", "AL n", "AL isabet", "AL beklenen", "SAT n", "SAT isabet", "SAT beklenen", "Her gün al"]), ""]
        sat = []
        for tip in ("kural", "lojistik"):
            oz = r["tum"][tip]
            for v, ad in (("1", "AL"), ("-1", "SAT"), ("0", "BEKLE")):
                o = oz[v]
                sat.append([("Kural" if tip == "kural" else "Lojistik"), ad, o.get("n", 0), _o(o, "isabet", 0), _o(o, "ort_kazanc"),
                            _o(o, "ort_kayip"), _o(o, "beklenen", 2, True), sayi(o.get("t"), 1) if o.get("n") else "—"])
        L += ["Toplam (2021–2025). t: ortalamanın sıfırdan farkının istatistiksel gücü (|t| > 2 anlamlı sayılır; aynı günlerde açılan "
              "işlemler birbirine bağlı olduğu için olduğundan güçlü görünür).", "",
              md_tablo(sat, ["Yöntem", "Karar", "n", "İsabet", "Ort. kazanç", "Ort. kayıp", "Beklenen", "t"]), ""]
        L.append(f"Seçim: **{'lojistik regresyon' if r['tip'] == 'lojistik' else 'kural seti'}** "
                 "(lojistik, AL beklenen getiride kuralı en az 0,05 puan geçmedikçe kural seçilir).")
        L.append("")
        if hz == "kisa" and r["kapi_tab"]:
            on, onsuz = r["kapi_tab"]
            L += [f"60 dakikalık onay (2024–2025, seçilen yöntemin AL sinyalleri): onaylı {on.get('n', 0)} işlem {_o(on, 'beklenen', 2, True)}, "
                  f"onaysız {onsuz.get('n', 0)} işlem {_o(onsuz, 'beklenen', 2, True)}. Kapı {'kullanılıyor' if r['kapi'] else 'kullanılmıyor'}.", ""]
        if r["tip"] == "lojistik":
            o = r["oos"]["lojistik"]
            L += ["Kalibrasyon (2021–2025, lojistik olasılık → gerçekleşen):", "",
                  md_tablo([(a, n, yuzde(p_, 0), yuzde(y_, 0)) for a, n, p_, y_ in kalibrasyon(o["p"], o["y"])],
                           ["Olasılık", "n", "Ortalama tahmin", "Gerçekleşen"]),
                  "", f"Brier skoru {sayi(brier(o['p'], o['y']), 4)} (sabit olasılıkla {sayi(brier(np.full(len(o), o['y'].mean()), o['y']), 4)}; düşük = iyi).", ""]
        L += ["### Son sınav (son 12 ay, bir kez)", ""]
        so = r["so"]
        sat = [[ad, so[v].get("n", 0), _o(so[v], "isabet", 0), _o(so[v], "ort_kazanc"), _o(so[v], "ort_kayip"), _o(so[v], "beklenen", 2, True)]
               for v, ad in (("1", "AL"), ("-1", "SAT"), ("0", "BEKLE"))]
        L += [md_tablo(sat, ["Karar", "n", "İsabet", "Ort. kazanç", "Ort. kayıp", "Beklenen"]), "",
              f"Kıyas: aynı çıkış kurallarıyla her gün almak {yuzde(r['kiyas_al'], 2, isaret=True)}, her gün alıp vade sonunda satmak "
              f"{yuzde(r['kiyas_ileri'], 2, isaret=True)} (işlem başı). Brier {sayi(r['brier'][0], 4)} (taban {sayi(r['brier'][1], 4)}).", ""]
        if r["tip"] == "lojistik" and len(r["sinav"]):
            L += ["Son sınav kalibrasyonu:", "", md_tablo([(a, n, yuzde(p_, 0), yuzde(y_, 0)) for a, n, p_, y_ in kalibrasyon(r["sinav"]["p"], r["sinav"]["y"])],
                                                         ["Olasılık", "n", "Ortalama tahmin", "Gerçekleşen"]), ""]
        L += ["Güvenilirlik ölçütleri:", ""]
        L += [f"- {'✔' if v else '✘'} {k}" for k, v in r["olcut"].items()]
        L.append("")
        wf_al, wf_b = r["tum"][r["tip"]]["1"], r["tum"][r["tip"]]["0"]
        if wf_al.get("n") and wf_b.get("n") and wf_al["beklenen"] < wf_b["beklenen"]:
            L += [f"Not: Walk-forward'da AL günlerinin ortalaması ({_o(wf_al, 'beklenen', 2, True)}), BEKLE günlerinin vade sonu ortalamasından "
                  f"({_o(wf_b, 'beklenen', 2, True)}) düşük. Yani kural, rastgele bir günde almaktan daha iyi gün seçmiyor.", ""]
        L.append(f"**Karar:** {'Güvenilir. Motor bu vadede sinyal verecek.' if r['guvenilir'] else 'Güvenilir değil. Bu vadede ekran BEKLE gösterecek ve nedenini yazacak.'}")
        L.append("")
    L += ["## Notlar", "",
          "- Canlı kullanılan model, aynı seçim kuralıyla bütün veriyle (son sınav dahil) yeniden eğitildi. Raporlanan sonuçlar bu son eğitimden önceki modellere aittir.",
          "- Temel analiz filtresi (kritik bilanço bayrağı varsa uzun vade AL → BEKLE) geçmiş bilanço verisi olmadığı için test edilemedi.",
          "- Eşikler motor_ayar.json'da sabittir; paneldeki ayarlar motorun kararını değiştirmez.", "",
          "Yatırım tavsiyesi değildir. Geçmiş sonuçlar geleceği garanti etmez."]
    (KOK / "RAPOR_3.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
