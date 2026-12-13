"""İşlem planı motoru v2 (kısa vade ve uzun vade ayrı), geçmiş veride → RAPOR_28_ISLEM_PLANI.md ve
sonuclar/islem_plani_istatistik.json

Kullanım: python -m olcum.islem_plani_testi            (bütün evren)
          python -m olcum.islem_plani_testi --hizli    (5 hisse; rapor yazmaz)

Geçme şartları ölçümden ÖNCE yazıldı (PLAN.md Aşama 7 madde 29, 13.12.2026; ayrı commit 73ba8e9).
Not: RAPOR_28 v2'yi ölçtü (kod commit 22149ef). Sonrasında islem_plani v2.1 oldu (tek seviye listesi, kırılan desteğin
geri testi, dönüş mumu tetiği, kısa TP2 ≤ 3 ATR); bu betik bugün çalıştırılırsa planları v2.1'le üretir ama tetik "v2"
kuralıyla sayılır. v2.1 geçmiş veride ölçülmedi (PLAN.md 29, "13.12.2026 düzeltmeleri").
"""
import json
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from olcum.altyapi import endeks_donemi_getirisi, md_tablo, simule, supheli_gunler, tarih_bootstrap, yuzde
from olcum.evren import BIST, EVREN, GIDIS_DONUS, OLCUM_BAS, donem, endeks_of

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
AD = "islem_plani"
RAPOR = KOK / "RAPOR_28_ISLEM_PLANI.md"
IST = KOK / "sonuclar" / f"{AD}_istatistik.json"
V1_JSON = KOK / "sonuclar" / "grafik_okuma_istatistik.json"
DON = ("gelistirme", "dogrulama", "son_sinav")
DON_AD = {"gelistirme": "Geliştirme (2018–2023)", "dogrulama": "Doğrulama (2024 – 10.12.2025)", "son_sinav": "Son 12 ay"}
N_MIN = {"gelistirme": 30, "dogrulama": 10, "son_sinav": 10}
VADE = ("kisa", "uzun")
VADE_AD = {"kisa": "Kısa vade (1–5 gün)", "uzun": "Uzun vade (haftalar–aylar)"}
DURUMLAR = {"kisa": ("simdi_al", "bekleme_emri", "kirilimda_al", "aciga_satis"),
            "uzun": ("simdi_al", "bekleme_emri", "kirilimda_al")}
DURUM_AD = {"simdi_al": "Şimdi alınabilir", "bekleme_emri": "Şu olursa al (tetiklenen)",
            "kirilimda_al": "Kırılımda al (tetiklenen)", "aciga_satis": "Açığa satış (tetiklenen)"}
ISINMA = 250
SUTUN = ["durum", "giris", "stop", "tp1", "b_alt", "b_ust", "t_stop", "t_tp1", "a_stop", "a_tp1", "a_alt", "a_ust"]


def gunluk_planlar(x, sembol="", bas=None):
    """Her gün t için iki vadenin planı, yalnızca x.iloc[:t+1] ile. Dönüş {vade: DataFrame (index tarih)}."""
    import islem_plani as P
    from seviyeler import trend_cizgileri
    prm = {"kisa": P.KISA, "uzun": P.UZUN}
    ilk = {v: {} for v in VADE}
    sat = {v: [] for v in VADE}
    bas_i = 0 if bas is None else max(int(np.searchsorted(x.index, bas)) - P.KIRILIM_GUN, 0)
    nan = np.nan
    for t in range(max(ISINMA, bas_i), len(x)):
        d = x.iloc[:t + 1]
        try:
            tc = trend_cizgileri(d)
        except Exception:
            tc = None
        for v in VADE:
            ilk[v][t] = P.ilk_guclu_destek(d, tc, prm[v])
        if bas is not None and x.index[t] < bas:
            continue
        on = {v: {k: ilk[v][t - k] for k in range(1, P.KIRILIM_GUN + 1) if t - k in ilk[v]} for v in VADE}
        har = P.ortak_harita(d, tc, on["kisa"], on["uzun"]) if hasattr(P, "ortak_harita") else None
        for v in VADE:
            s = P.plan_hesapla(d, tc, prm[v], onceki=on[v], sembol=sembol, harita=har)
            p = s["plan"] or {}
            b = p.get("bant", (nan, nan))
            tb = next((a for a in s["adaylar"][:1] if a["tp1"] is not None), None)
            ac = s.get("aciga") or {}
            sat[v].append((x.index[t], s["durum"], p.get("giris", nan), p.get("stop", nan), p.get("tp1", nan), b[0], b[1],
                           tb["stop"] if tb else nan, tb["tp1"] if tb else nan,
                           ac.get("stop", nan) if ac.get("tp1") is not None else nan,
                           ac.get("tp1") if ac.get("tp1") is not None else nan,
                           ac.get("bant", (nan, nan))[0], ac.get("bant", (nan, nan))[1]))
    return {v: pd.DataFrame(sat[v], columns=["tarih"] + SUTUN).set_index("tarih") for v in VADE}


def sert_dizisi(x):
    import islem_plani as P
    return np.array([P.sert_gun(x, i) if i >= 21 else 0 for i in range(len(x))])


def tetik_gunleri(x, kart, sg, sure, v20=None, kural="v2"):
    """Durum 2, 3 ve açığa satış için tetik günü j (konum) ya da −1.
    kural "v2" (RAPOR_28'de ölçülen): bekleme → düşük ≤ bant üstü ve kapanış ≥ bant altı; açığa satış → yüksek ≥ bant
    altı ve kapanış ≤ bant üstü. kural "v2.1" (13.12.2026, ölçülmedi; canlı defter): bekleme → düşük ≤ bant üstü,
    kapanış ≥ bant ÜSTÜ ve dönüş mumu; açığa satış → yüksek ≥ bant altı, kapanış < bant ALTI ve dönüş mumu."""
    import islem_plani as P
    lo, hi, c, vol = (x[k].to_numpy(float) for k in ("Low", "High", "Close", "Volume"))
    if v20 is None:
        v20 = pd.Series(vol).rolling(20).mean().shift(1).to_numpy()
    pos = x.index.get_indexer(kart.index)
    du = kart["durum"].to_numpy()
    giris, alt, ust = (kart[k].to_numpy(float) for k in ("giris", "b_alt", "b_ust"))
    out = np.full(len(pos), -1)
    N = len(c)
    for i, t in enumerate(pos):
        for j in range(t + 1, min(t + 1 + sure, N - 1)):
            if kural != "v2":
                if (du[i] == "bekleme_emri" and lo[j] <= ust[i] and c[j] >= ust[i] and sg[j] != -1
                        and P.donus_mumu(x, j, 1)):
                    out[i] = j
                    break
                if (du[i] == "aciga_satis" and hi[j] >= alt[i] and c[j] < alt[i] and sg[j] != 1
                        and P.donus_mumu(x, j, -1)):
                    out[i] = j
                    break
                if du[i] in ("bekleme_emri", "aciga_satis"):
                    continue
            if du[i] == "bekleme_emri" and lo[j] <= ust[i] and c[j] >= alt[i] and sg[j] != -1:
                out[i] = j
                break
            if du[i] == "kirilimda_al" and c[j] > giris[i] and vol[j] >= 1.2 * v20[j]:
                out[i] = j
                break
            if du[i] == "aciga_satis" and hi[j] >= alt[i] and c[j] <= ust[i] and sg[j] != 1:
                out[i] = j
                break
    return out


def simule_uzun(x, giris_gunleri, stop, hedef, ufuk, supheli=None, maliyet=GIDIS_DONUS):
    """Uzun vade çıkışı: TP1 gün içinde (açılış üstündeyse açılışta); stop yalnızca haftanın son işlem günü kapanışı stop
    altındaysa o kapanıştan; giriş günü açılışı stop altındaysa açılışta; en geç ufuk. günün kapanışı."""
    o, h, c = (x[k].to_numpy(float) for k in ("Open", "High", "Close"))
    idx = x.index
    hafta = np.array([f"{t.isocalendar()[0]}-{t.isocalendar()[1]}" for t in idx])
    N = len(c)
    sat = []
    for t, s, hd in zip(giris_gunleri, stop, hedef):
        if t + ufuk >= N or not (np.isfinite(s) and np.isfinite(hd)):
            continue
        if supheli is not None and supheli[t:t + ufuk + 1].any():
            continue
        g = o[t + 1]
        if not np.isfinite(g) or g <= 0:
            continue
        cikis, sonuc, gun = None, "sure", ufuk
        if g <= s:
            cikis, sonuc, gun = g, "stop", 1
        else:
            for k in range(1, ufuk + 1):
                j = t + k
                if o[j] >= hd and k > 1:
                    cikis, sonuc = o[j], "hedef"
                elif h[j] >= hd:
                    cikis, sonuc = max(hd, o[j]) if k > 1 else hd, "hedef"
                elif j + 1 < N and hafta[j + 1] != hafta[j] and c[j] < s:
                    cikis, sonuc = c[j], "stop"
                if cikis is not None:
                    gun = k
                    break
        if cikis is None:
            cikis = c[t + ufuk]
        sat.append((t, 1, g, cikis, sonuc, gun, cikis / g - 1 - maliyet))
    return pd.DataFrame(sat, columns=["t", "yon", "giris", "cikis", "sonuc", "gun", "getiri"])


def _islemler(x, gun, yon, stop, tp, v, sup):
    import islem_plani as P
    if not len(gun):
        return pd.DataFrame(columns=["t", "yon", "giris", "cikis", "sonuc", "gun", "getiri"])
    if v == "kisa":
        return simule(x, gun, yon, stop, tp, P.KISA["sure"], sup)[["t", "yon", "giris", "cikis", "sonuc", "gun", "getiri"]]
    return simule_uzun(x, gun, stop, tp, P.UZUN["sure"], sup)


def _sembol(s):
    import islem_plani as P
    from gostergeler import gostergeler
    from olcum.veri_indir import yukle
    ham = yukle(s)
    if ham is None or len(ham) < 400:
        return None
    x = gostergeler(ham)
    x = x[x["Close"].notna()]
    planlar = gunluk_planlar(x, s, OLCUM_BAS)
    ec = yukle(endeks_of(s))["Close"]
    sup = supheli_gunler(x, s)
    sg = sert_dizisi(x)
    idx = x.index
    trs, sayim = [], []
    for v in VADE:
        kart = planlar[v]
        pos = idx.get_indexer(kart.index)
        du = kart["durum"].to_numpy()
        sure = P.KISA["tetik"] if v == "kisa" else P.UZUN["tetik"]
        j = tetik_gunleri(x, kart, sg, sure)
        for dr in DURUMLAR[v]:
            m = du == dr
            if dr != "simdi_al":
                m &= j >= 0
            gun = pos[m] if dr == "simdi_al" else j[m]
            yon = -1 if dr == "aciga_satis" else 1
            tr = _islemler(x, gun, np.full(m.sum(), yon), kart["stop"].to_numpy(float)[m], kart["tp1"].to_numpy(float)[m],
                           v, sup)
            tr["vade"], tr["durum"] = v, dr
            trs.append(tr)
        # taban (rastgele gün): en yakın güçlü desteğin alım adayı; açığa satış adayı
        m = np.isfinite(kart["t_stop"].to_numpy(float)) & np.isfinite(kart["t_tp1"].to_numpy(float))
        tr = _islemler(x, pos[m], np.ones(m.sum()), kart["t_stop"].to_numpy(float)[m], kart["t_tp1"].to_numpy(float)[m], v, sup)
        tr["vade"], tr["durum"] = v, "taban"
        trs.append(tr)
        if v == "kisa":
            m = np.isfinite(kart["a_stop"].to_numpy(float)) & np.isfinite(kart["a_tp1"].to_numpy(float))
            tr = _islemler(x, pos[m], -np.ones(m.sum()), kart["a_stop"].to_numpy(float)[m], kart["a_tp1"].to_numpy(float)[m],
                           v, sup)
            tr["vade"], tr["durum"] = v, "taban_satis"
            trs.append(tr)
        sayim.append(pd.DataFrame({"donem": [donem(t) for t in kart.index], "vade": v, "durum": du,
                                   "tetik": (j >= 0) | (du == "simdi_al")}))
    tr = pd.concat(trs, ignore_index=True)
    if len(tr):
        t0 = tr["t"].to_numpy(int)
        tr["tarih"] = idx[t0]
        tr["endeks"] = endeks_donemi_getirisi(ec, tr["tarih"], idx[t0 + tr["gun"].to_numpy(int)])
        tr["sembol"] = s
        tr["donem"] = [donem(t) for t in tr["tarih"]]
    return tr, pd.concat(sayim, ignore_index=True)


def _ozet(g):
    g = g[g["getiri"].notna() & g["endeks"].notna()]
    if not len(g):
        return {"n": 0, "ort": None, "fazla": None, "fazla_alt": None, "fazla_ust": None, "hedef": None, "stop": None,
                "sure": None, "hedef_once": None, "ort_02": None, "sembol_sayisi": 0}
    yon = g["yon"].to_numpy(float)
    fz = (g["getiri"] + np.where(yon < 0, g["endeks"], -g["endeks"])).to_numpy(float)
    bs = tarih_bootstrap(fz, g["tarih"]) if len(g) >= 5 else {"alt": np.nan, "ust": np.nan}
    h, st = float((g["sonuc"] == "hedef").mean()), float((g["sonuc"] == "stop").mean())
    return {"n": int(len(g)), "ort": float(g["getiri"].mean()), "fazla": float(fz.mean()),
            "fazla_alt": float(bs["alt"]), "fazla_ust": float(bs["ust"]), "hedef": h, "stop": st,
            "sure": float((g["sonuc"] == "sure").mean()), "hedef_once": h / (h + st) if h + st > 0 else None,
            "ort_02": float(g["getiri"].mean() + 0.001), "sembol_sayisi": int(g["sembol"].nunique())}


def gecer_mi(ist, v, dr):
    """PLAN.md madde 29'un birebir kodu (bir vade, bir durum)."""
    for dn in DON:
        z = ist[v][dn][dr]
        tb = ist[v][dn]["taban_satis" if dr == "aciga_satis" else "taban"]
        if z["n"] < N_MIN[dn] or z["ort"] is None or tb.get("fazla") is None:
            return False
        if not (z["ort"] > 0 and z["fazla"] > 0 and z["fazla"] > tb["fazla"]):
            return False
        if dr != "aciga_satis" and not z["fazla"] > ist["v1"][dn]:
            return False
    return True


def olc(tr, sayim):
    tr, sayim = (z[z["donem"].isin(DON)] for z in (tr, sayim))
    v1 = json.loads(V1_JSON.read_text(encoding="utf-8"))
    ist = {"_tarih": datetime.now().strftime("%d.%m.%Y"), "_evren": f"{tr.sembol.nunique()} hisse",
           "v1": {dn: v1[dn]["olay"]["fazla"] for dn in DON}}
    for v in VADE:
        ist[v] = {}
        for dn in DON:
            g = tr[(tr.donem == dn) & (tr.vade == v)]
            z = {dr: _ozet(g[g.durum == dr]) for dr in DURUMLAR[v] + (("taban", "taban_satis") if v == "kisa" else ("taban",))}
            sy = sayim[(sayim.donem == dn) & (sayim.vade == v)]
            z["gun"] = {dr: int((sy.durum == dr).sum()) for dr in DURUMLAR[v] + ("uzak_dur",)}
            z["tetik_orani"] = {dr: float(sy[sy.durum == dr].tetik.mean()) if (sy.durum == dr).any() else None
                                for dr in DURUMLAR[v] if dr != "simdi_al"}
            ist[v][dn] = z
    ist["gecti"] = {v: {dr: bool(gecer_mi(ist, v, dr)) for dr in DURUMLAR[v]} for v in VADE}
    return ist


def _y(x, nd=2):
    return "—" if x is None or not np.isfinite(x) else yuzde(x, nd, isaret=True)


def _o(x):
    return "—" if x is None or not np.isfinite(x) else yuzde(x, 0)


def rapor_yaz(ist):
    L = ["# Rapor 28: İşlem planı motoru v2 (kısa vade ve uzun vade ayrı), geçmiş veride", "",
         f"Üretim: {ist['_tarih']} · `python -m olcum.{AD}_testi` · evren: {ist['_evren']} (31 BIST + 10 ABD), 2018 – bugün.", "",
         "Kural (PLAN.md madde 29, ön kayıt 73ba8e9): her gün yalnızca o güne kadarki veriyle `islem_plani.plan_hesapla`. "
         "Şimdi al ertesi gün açılışta; şu olursa al / kırılımda al / açığa satış yalnızca tetiklenirse (kısa 5, uzun 10 iş "
         "günü içinde), tetik gününün ertesi açılışında. Kısa çıkış: stop / TP1 / en geç 5. gün. Uzun çıkış: TP1 gün içinde, "
         "stop yalnızca haftalık kapanışla, en geç 40. gün. Maliyet gidiş-dönüş %0,30. Açığa satışta endekse göre = getiri + "
         "endeks getirisi (endekse karşı korumalı satış). Taban: aynı vadenin en yakın güçlü destekten alım adayı her gün "
         "(açığa satış için satış adayı). v1: RAPOR_24'teki \"alım düşünülebilir\". Aralıklar haftaya göre kümelenmiş "
         "bootstrap (%90).", ""]
    for v in VADE:
        L += [f"## {VADE_AD[v]}", ""]
        for dr in DURUMLAR[v]:
            sat = []
            for dn in DON:
                z = ist[v][dn][dr]
                tb = ist[v][dn]["taban_satis" if dr == "aciga_satis" else "taban"]
                sat.append([DON_AD[dn], f"{z['n']} ({z['sembol_sayisi']})", _y(z["ort"]), _y(z["fazla"]),
                            f"{_y(z['fazla_alt'])} … {_y(z['fazla_ust'])}", _y(tb["fazla"]),
                            "—" if dr == "aciga_satis" else _y(ist["v1"][dn]), _o(z["hedef_once"]),
                            f"{_o(z['hedef'])} / {_o(z['stop'])} / {_o(z['sure'])}"])
            L += [f"### {DURUM_AD[dr]}: **{'GEÇTİ' if ist['gecti'][v][dr] else 'GEÇMEDİ'}**", "",
                  md_tablo(sat, ["Dönem", "İşlem (hisse)", "Ortalama getiri", "Endekse göre", "%90 aralık", "Rastgele gün",
                                 "v1", "TP1'e stoptan önce", "TP1 / stop / süre"]), ""]
        L += ["### Bilgi: durumların sıklığı ve tetiklenme", ""]
        dl = DURUMLAR[v] + ("uzak_dur",)
        L.append(md_tablo([[DON_AD[dn]] + [f"{ist[v][dn]['gun'][dr]:,}".replace(",", ".") for dr in dl]
                           + [_o(ist[v][dn]["tetik_orani"][dr]) for dr in DURUMLAR[v] if dr != "simdi_al"] for dn in DON],
                          ["Dönem"] + [f"{dr} gün" for dr in dl] + [f"{dr} tetik" for dr in DURUMLAR[v] if dr != "simdi_al"]))
        L.append("")
    L += ["## Sonuç", ""]
    for v in VADE:
        L.append(f"- {VADE_AD[v]}: " + ", ".join(f"{DURUM_AD[dr]} **{'GEÇTİ' if ist['gecti'][v][dr] else 'GEÇMEDİ'}**"
                                                 for dr in DURUMLAR[v]) + ".")
    L += ["", "Kart her durumda gösterilir; geçmeyen durumun yanında \"ölçüldü, tutmadı – yalnızca harita\" yazar. "
          "\"Fikrimi değiştirecek şey\", \"Elinde varsa\", lot ve analist anlatımı ölçülmedi. Canlı karne v1'i ve "
          "ayrı defterde v2 kararlarını ölçer; motor.karar() değişmez; ters bulgu kural yapılmaz.", "",
          "Not: grafik okumasının beşinci ölçümü (RAPOR_24–28); şansla geçme olasılığı artıyor. Evren bugün BIST30'da olan "
          "hisseler (hayatta kalma yanlılığı). VİOP listesi bugünkü liste (geçmişte sözleşmesi olmayan dönemler de "
          "sayıldı). Yatırım tavsiyesi değildir."]
    RAPOR.write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    hizli = "--hizli" in sys.argv
    evren = (BIST[:3] + [s for s in EVREN if s not in BIST][:2]) if hizli else EVREN
    trs, sys_ = [], []
    with ProcessPoolExecutor(max_workers=8) as ex:
        for i, (s, r) in enumerate(zip(evren, ex.map(_sembol, evren)), 1):
            if r is not None:
                trs.append(r[0]); sys_.append(r[1])
            print(f"{i}/{len(evren)} {s}", flush=True)
    ist = olc(pd.concat(trs, ignore_index=True), pd.concat(sys_, ignore_index=True))
    if hizli:
        print("--hizli: rapor yazılmadı.", {v: {dn: {k: ist[v][dn][k]["n"] for k in DURUMLAR[v]} for dn in DON} for v in VADE})
        return
    IST.write_text(json.dumps(ist, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    rapor_yaz(ist)
    print(ist["gecti"])
    for v in VADE:
        print(v, {dn: {k: _y(ist[v][dn][k]["fazla"]) for k in DURUMLAR[v] + ("taban",)} for dn in DON})


if __name__ == "__main__":
    main()
