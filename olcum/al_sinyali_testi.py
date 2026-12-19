"""AL sinyali kurulumları (A1–A5), geçmiş veride → RAPOR_35_AL_SINYALI.md, sonuclar/al_sinyali.json

Kullanım: python -m olcum.al_sinyali_testi   (ön kayıt: AL_SINYALI_PLAN.md)
"""
import json
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

import al_sinyali as S
from olcum.altyapi import supheli_gunler, tarih_bootstrap
from olcum.dogrulama import DONEM_AD, donem
from olcum.maliyet import KOMISYON, alis_fiyati, satis_fiyati
from olcum.tarayici_testi import evren_maskesi, tarihce
from olcum.veri_duzelt import bolunmeler, ham_oku, temiz_veri

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
TEKRAR = 1000


def veri():
    tar = tarihce()
    sem = sorted(set(tar[tar.sira <= 50].sembol))
    xu = ham_oku("XU100.IS")
    sp = bolunmeler(sem)
    paket, uye, car, sup, eksik = {}, {}, {}, {}, []
    for s in sem:
        r = temiz_veri(s, sp)
        if r is None:
            eksik.append(s)
            continue
        d = r[0][r[0].index >= "2016-01-01"]
        x = S.hazirla(d, xu)
        paket[s] = x
        uye[s] = pd.Series(evren_maskesi(x.index, s, tar) & (x.index >= "2018-01-01"), index=x.index)
        car[s] = r[1].reindex(x.index).to_numpy(float)
        sup[s] = supheli_gunler(x, s)
    return paket, uye, car, sup, xu, eksik


def endeks(xu, a, b):
    o, c = xu["Open"].get(a), xu["Close"].get(b)
    return c / o - 1 if o and c and o > 0 else np.nan


def islemler(paket, uye, car, sup, xu):
    guclu = S.goreli_esik(paket, uye)
    out, say = [], {k: {"sinyal": 0, "acilmadi": 0} for k in S.KOD}
    for s, x in paket.items():
        ks = S.kosullar(x, guclu[s])
        for kod in S.KOD:
            serbest = 0
            for t in np.flatnonzero(ks[kod].to_numpy() & uye[s].to_numpy()):
                if t < serbest:
                    continue
                p = S.plan(x, t, kod)
                if p is None:
                    continue
                say[kod]["sinyal"] += 1
                z = S.islem(x, t, kod, p, car[s])
                if z["durum"] == "acilmadi":
                    say[kod]["acilmadi"] += 1
                if z["durum"] != "kapandi":
                    continue
                serbest = z["t_cikis"] + 1
                if sup[s][t:z["t_cikis"] + 1].any():
                    continue
                e = endeks(xu, x.index[t + 1], x.index[z["t_cikis"]])
                out.append(dict(kod=kod, sembol=s, tarih=x.index[t], cikis=x.index[z["t_cikis"]], gun=z["gun"], net=z["net"],
                                R=z["R"], fazla=z["net"] - e, sebep=z["sebep"], rejim=x["REJIM"].iloc[t]))
    return pd.DataFrame(out).dropna(subset=["fazla"]), say


def rastgele(tr, paket, uye, car, sup, xu):
    """Her işlem için aynı gün, aynı evrenden, aynı süreyle rastgele hisse: ortalama fazlanın dağılımı."""
    hv = {}
    for tarih, gun in set(zip(tr.tarih, tr.gun)):
        z = []
        for s, x in paket.items():
            if tarih not in x.index:
                continue
            t = x.index.get_loc(tarih)
            if not uye[s].iloc[t] or t + gun >= len(x) or sup[s][t:t + gun + 1].any():
                continue
            o, c = x["Open"].iloc[t + 1], x["Close"].iloc[t + gun]
            if not o > 0:
                continue
            net = satis_fiyati(c, car[s][t + gun]) * (1 - KOMISYON) / (alis_fiyati(o, car[s][t + 1]) * (1 + KOMISYON)) - 1
            z.append(float(net) - endeks(xu, x.index[t + 1], x.index[t + gun]))
        hv[(tarih, gun)] = np.array([v for v in z if np.isfinite(v)])
    rng = np.random.default_rng(0)
    top = np.zeros(TEKRAR)
    k = 0
    for a in zip(tr.tarih, tr.gun):
        if len(hv[a]):
            top += rng.choice(hv[a], TEKRAR)
            k += 1
    return top / max(k, 1)


def ozet(t, ras):
    if not len(t):
        return {"n": 0}
    kz, ky = t.net[t.net > 0], t.net[t.net <= 0]
    b = tarih_bootstrap(t.fazla, t.tarih)
    return {"n": int(len(t)), "isabet": float((t.net > 0).mean()), "net": float(t.net.mean()), "fazla": float(t.fazla.mean()),
            "alt": b["alt"], "ust": b["ust"], "R": float(t.R.mean()), "ort_kazanc": float(kz.mean()) if len(kz) else None,
            "ort_kayip": float(ky.mean()) if len(ky) else None, "pf": float(kz.sum() / -ky.sum()) if ky.sum() < 0 else None,
            "medyan_fazla": float(t.fazla.median()),
            "en_iyi10_haric": float(t.fazla.sort_values().iloc[:-10].mean()) if len(t) > 30 else None,
            "gun": float(t.gun.mean()), "rastgele95": float(np.quantile(ras, 0.95)), "yuzdelik": float((ras < t.fazla.mean()).mean())}


def y(v, nd=2):
    return "—" if v is None or not np.isfinite(v) else f"%{v * 100:+.{nd}f}".replace(".", ",").replace("-", "−")


def main():
    paket, uye, car, sup, xu, eksik = veri()
    tr, say = islemler(paket, uye, car, sup, xu)
    tr["donem"] = [donem(a) for a in tr.tarih]
    js = {"olcum": f"{datetime.now():%Y-%m-%d %H:%M}", "on_kayit": "AL_SINYALI_PLAN.md", "kurulum": {}}
    sat = []
    for kod in S.KOD:
        a = tr[tr.kod == kod]
        o = {}
        for ad, m in (("gelistirme", a.donem == "gelistirme"), ("dogrulama", a.donem == "dogrulama"),
                      ("birlikte", a.donem.isin(["gelistirme", "dogrulama"])), ("bilgi_2025_2026", a.donem == "son_sinav")):
            g = a[m]
            o[ad] = ozet(g, rastgele(g, paket, uye, car, sup, xu) if len(g) else None)
        o["gecti"] = all(o[d]["n"] >= 30 and o[d]["net"] > 0 and o[d]["fazla"] > 0 and o[d]["fazla"] > o[d]["rastgele95"]
                         for d in ("gelistirme", "dogrulama"))
        o.update(say[kod])
        o["etiket"] = S.etiket(o)
        js["kurulum"][kod] = o
        for ad, ba in (("gelistirme", DONEM_AD["gelistirme"]), ("dogrulama", DONEM_AD["dogrulama"]),
                       ("birlikte", "**2018–2024 birlikte**"), ("bilgi_2025_2026", "2025–2026 (yalnız bilgi)")):
            z = o[ad]
            if z["n"]:
                sat.append(f"| {kod} {S.AD[kod]} | {ba} | {z['n']} | %{z['isabet'] * 100:.0f} | {y(z['ort_kazanc'])} / {y(z['ort_kayip'])} "
                           f"| {y(z['net'])} | {y(z['fazla'])} | {y(z['alt'])} … {y(z['ust'])} | {y(z['rastgele95'])} | %{z['yuzdelik'] * 100:.0f} | {z['gun']:.1f} |")
    S.OLCUM.write_text(json.dumps(js, ensure_ascii=False, indent=1), encoding="utf-8")
    tr.to_csv(KOK / "sonuclar" / "al_sinyali_islemler.csv", index=False, float_format="%.5f")
    md = ["# RAPOR_35 — AL sinyali kurulumları (A1–A5)", "", f"Ölçüm: {js['olcum']} · ön kayıt AL_SINYALI_PLAN.md. Evren: tarihsel "
          f"likit-50 ({len(paket)} hissenin verisi var). Maliyet her yönde %0,15 + 1 fiyat adımı.", "",
          "| Kurulum | Dönem | İşlem | İsabet | Ort. kazanç / kayıp | Ort. net | XU100'e göre | %90 aralık | Rastgele %95 | Rastgeleye göre yüzdelik | Gün |",
          "|---|---|---|---|---|---|---|---|---|---|---|"] + sat + ["", "## Etiket", ""]
    md += [f"- {k} {S.AD[k]}: **{v['etiket']}** (ön kayıttaki tam geçme şartı: {'geçti' if v['gecti'] else 'geçmedi'}; "
           f"{v['sinyal']} sinyalin {v['acilmadi']} tanesinde emir dolmadı)" for k, v in js["kurulum"].items()]
    b = js["kurulum"]["A5"]["birlikte"]
    md += ["", f"**A5 uyarısı:** medyan işlem XU100'e göre {y(b['medyan_fazla'])}; en iyi 10 işlem çıkarılınca ortalama "
           f"{y(b['en_iyi10_haric'])}. Avantaj az sayıda büyük kazanca dayanıyor, doğrulama döneminde endeksi geçemedi."]
    md += ["", "Hayatta kalma yanlılığı sürüyor (borsadan çıkan hisselerin verisi yok): sonuçlar olduğundan iyi görünebilir. "
           + S.TAVSIYE, ""]
    (KOK / "RAPOR_35_AL_SINYALI.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
