"""BIST 50 tarayıcı, geçmiş veride (PLAN.md madde 35) → RAPOR_32_TARAYICI.md ve sonuclar/tarayici.json

Kullanım: python -m olcum.tarayici_testi            (tarihsel likit-50, 2018 – 11.12.2026; ~20–30 dk)
          python -m olcum.tarayici_testi --hizli    (6 hisse; rapor yazmaz)

Şartlar ölçümden ve koddan ÖNCE yazıldı (PLAN.md madde 35, ayrı commit d7d7c14). Tarama kuralı canlıdakiyle aynı fonksiyon
(tarayici.hisse_tara), her gün yalnız o güne kadarki veriyle. Evren o yılın tarihsel likit-50'si (evren_tarihce.csv);
bugünün BIST 50 listesi kullanılmaz. Maliyet: %0,15 komisyon + 1 fiyat adımı (her yön), Decimal.
"""
import json
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
RAPOR = KOK / "RAPOR_32_TARAYICI.md"
IST = KOK / "sonuclar" / "tarayici.json"
GUNLUK = KOK / "onbellek" / "tarayici_gunluk.parquet"
ISLEM = KOK / "onbellek" / "tarayici_islemler.parquet"
OLCUM_BAS = pd.Timestamp("2018-01-01")
EVREN_N = 50
DON = ("gelistirme", "dogrulama", "son_sinav")
DON_AD = {"gelistirme": "Geliştirme 2018–2022", "dogrulama": "Doğrulama 2023–2024",
          "son_sinav": "2025 – 11.12.2026 (yalnız bilgi; daha önce açıldı)"}
N_MIN = 30
KOMUT = "olcum/tarayici_testi.py"


def tarihce():
    t = pd.read_csv(KOK / "evren_tarihce.csv")
    t["secim_tarihi"] = pd.to_datetime(t["secim_tarihi"])
    return t


def evren_maskesi(index, sembol, tar, n=EVREN_N):
    """O gün tarihsel likit-n evreninde mi (seçim tarihinden SONRAKİ günden bir sonraki seçime kadar)."""
    m = np.zeros(len(index), bool)
    for y in sorted(tar.yil.unique()):
        sec = tar[(tar.yil == y) & (tar.sira <= n)]
        if sembol not in set(sec.sembol):
            continue
        a = sec.secim_tarihi.iloc[0]
        b = tar[tar.yil == y + 1].secim_tarihi.iloc[0] if (tar.yil == y + 1).any() else pd.Timestamp("2100-01-01")
        m |= (index > a) & (index <= b)
    return m


def piyasa_tablosu():
    import trader_kurulum as T
    from olcum.veri_duzelt import ham_oku
    xu = ham_oku("XU100.IS")
    p = pd.DataFrame({"durum": T.piyasa_serisi(xu), "sma200": xu["Close"].rolling(200).mean()})
    return xu, p


def _sembol(s):
    """Bir hissenin her evren günü için tarama sonucu ve UYGUN işlemleri."""
    import tarayici as TR
    import trader_kurulum as T
    from gostergeler import gostergeler
    from olcum.altyapi import supheli_gunler
    from olcum.veri_duzelt import temiz_veri
    r = temiz_veri(s)
    if r is None:
        return None
    d, carpan, _ = r
    g = gostergeler(d[["Open", "High", "Low", "Close", "Volume"]])
    g = g[g["Close"].notna()]
    hd = T.hazirla(g)
    car = carpan.reindex(g.index).ffill().bfill().to_numpy(float)
    sup = supheli_gunler(g, s)
    tar = tarihce()
    xu, piy = piyasa_tablosu()
    m = evren_maskesi(g.index, s, tar) & (g.index >= OLCUM_BAS)
    m[:TR.MIN_GUN - 1] = False
    sat = []
    for t in np.flatnonzero(m):
        gun = g.index[t]
        dt = g.iloc[:t + 1]
        pz = piy.loc[gun] if gun in piy.index else None
        p_ = {"durum": None if pz is None or pd.isna(pz.durum) else pz.durum,
              "sma200": None if pz is None else float(pz.sma200)}
        try:
            kart = TR._kisa_kart(dt, s)
            ks = T.kurulumlar_t(hd, t)
            z = TR.hisse_tara(dt, s, p_, kart=kart, kurulum=ks)
        except Exception as ex:
            sat.append({"tarih": gun, "sembol": s, "t": t, "sonuc": "hata", "neden": str(ex)[:80]})
            continue
        sat.append({"tarih": gun, "sembol": s, "t": t, "sonuc": z["sonuc"], "kaynak": z["kaynak"],
                    "giris": None if z["giris"] is None else str(z["giris"]),
                    "stop": None if z["stop"] is None else str(z["stop"]),
                    "tp1": None if z["tp1"] is None else str(z["tp1"]),
                    "rr": None if z["rr"] is None else float(z["rr"]), "kisa_durum": z["kisa_durum"],
                    "piyasa": p_["durum"], "uygun_aday_kirmizi": z["sonuc"] == TR.BEKLE and z["kosul"].startswith("BIST100")})
    gunluk = pd.DataFrame(sat)
    # işlemler: aynı hissede açık işlem varken yeni işlem yok
    isl = []
    son = -1
    if len(gunluk):
        for _, r_ in gunluk[gunluk.sonuc == TR.UYGUN].sort_values("t").iterrows():
            t = int(r_.t)
            if t <= son:
                continue
            z = TR.islem_sonucu(g, t, r_.stop, r_.tp1, car)
            if z["durum"] == "bekliyor":
                continue
            kay = {"tarih": r_.tarih, "sembol": s, "t": t, "kaynak": r_.kaynak, "rr": r_.rr, "piyasa": r_.piyasa,
                   "durum": z["durum"]}
            if z["durum"] == "kapandi":
                son = z["t_cikis"]
                eg = TR.endeks_getirisi(xu, g.index[z["t_giris"]], g.index[z["t_cikis"]])
                kay.update(gun=int(z["gun"]), sonuc=z["sonuc"], giris=float(z["giris"]), cikis=float(z["cikis"]),
                           cikis_tarih=g.index[z["t_cikis"]], net=str(z["net"]),
                           fazla=None if eg is None else str(z["net"] - eg),
                           supheli=bool(sup[z["t_giris"]:z["t_cikis"] + 1].any()))
            isl.append(kay)
    ohlc = g[["Open", "Close"]].copy()
    ohlc["CARPAN"] = car
    ohlc["SUPHELI"] = sup
    ohlc["EVREN"] = evren_maskesi(g.index, s, tar)
    return gunluk, pd.DataFrame(isl), ohlc


def rastgele_havuz(anahtarlar, ohlc, xu):
    """{(tarih, gun): [fazla, ...]}: o gün evrende olan her hisse için t+1 açılış → t+gun kapanış, aynı maliyet."""
    import tarayici as TR
    hv = {}
    for k in anahtarlar:
        if k in hv:
            continue
        tarih, gun = k
        z = []
        for s, x in ohlc.items():
            if tarih not in x.index:
                continue
            t = int(x.index.get_loc(tarih))
            if not x["EVREN"].iloc[t] or t + gun >= len(x):
                continue
            if x["SUPHELI"].iloc[t + 1:t + gun + 1].any():
                continue
            o, c = x["Open"].iloc[t + 1], x["Close"].iloc[t + gun]
            if not (np.isfinite(o) and np.isfinite(c) and o > 0):
                continue
            eg = TR.endeks_getirisi(xu, x.index[t + 1], x.index[t + gun])
            if eg is None:
                continue
            z.append(float(TR.net_getiri(o, c, x["CARPAN"].iloc[t + 1], x["CARPAN"].iloc[t + gun]) - eg))
        hv[k] = z
    return hv


def donem_ozeti(tr, hv, gunluk, xu, a, b):
    """Bir dönemin istatistikleri."""
    import tarayici as TR
    from olcum.altyapi import tarih_bootstrap
    t = tr[(tr.tarih >= a) & (tr.tarih <= b)]
    acil = t[t.durum == "acilmadi"]
    k = t[(t.durum == "kapandi") & (~t.supheli.astype(bool)) & t.fazla.notna()]
    out = {"n": int(len(k)), "acilmadi": int(len(acil)), "supheli": int(((t.durum == "kapandi") & t.supheli.astype(bool)).sum())}
    gl = gunluk[(gunluk.tarih >= a) & (gunluk.tarih <= b)]
    gun_say = gl.groupby("tarih").sonuc.apply(lambda s: (s == TR.UYGUN).sum())
    out.update(gun=int(len(gun_say)), gunde_uygun=float(gun_say.mean()) if len(gun_say) else None,
               uygun_yok_gun=float((gun_say == 0).mean()) if len(gun_say) else None,
               gunde_bekle=float(gl.groupby("tarih").sonuc.apply(lambda s: (s == TR.BEKLE).sum()).mean()) if len(gl) else None,
               kirmizi_engel=int(gl.uygun_aday_kirmizi.fillna(False).astype(bool).sum()),
               uygun_kayit=int((gl.sonuc == TR.UYGUN).sum()), hisse_gun=int(len(gl)))
    xa = xu[(xu.index >= a) & (xu.index <= b)]["Close"]
    yil = (xa.index[-1] - xa.index[0]).days / 365.25 if len(xa) > 1 else np.nan
    out["xu100_yillik"] = float((xa.iloc[-1] / xa.iloc[0]) ** (1 / yil) - 1) if len(xa) > 1 else None
    if not len(k):
        out.update(ort_net=None, ort_fazla=None, gecer=False)
        return out
    net, fz = k.net.astype(float).to_numpy(), k.fazla.astype(float).to_numpy()
    anah = list(zip(k.tarih, k.gun.astype(int)))
    dag = TR.rastgele_dagilim(anah, hv)
    bs = tarih_bootstrap(fz, k.tarih)
    out.update(ort_net=float(net.mean()), ort_fazla=float(fz.mean()), isabet=float((net > 0).mean()),
               tp1=float((k.sonuc == "tp1").mean()), stop=float((k.sonuc == "stop").mean()),
               sure=float((k.sonuc == "sure").mean()), ort_gun=float(k.gun.mean()),
               bs_alt=bs["alt"], bs_ust=bs["ust"], bs_kume=bs["kume_sayisi"],
               rastgele_ort=float(dag.mean()) if len(dag) else None,
               rastgele_95=float(np.quantile(dag, 0.95)) if len(dag) else None,
               yuzdelik=float((dag < fz.mean()).mean()) if len(dag) else None)
    out["gecer"] = bool(out["n"] >= N_MIN and out["ort_net"] > 0 and out["ort_fazla"] > 0
                        and out["rastgele_95"] is not None and out["ort_fazla"] > out["rastgele_95"])
    # bilgi kırılımları
    def alt(mask):
        z = k[mask]
        return {"n": int(len(z)), "ort_fazla": float(z.fazla.astype(float).mean()) if len(z) else None,
                "ort_net": float(z.net.astype(float).mean()) if len(z) else None}
    out["ilk5"] = alt(k.ilk5.astype(bool))
    out["kaynak"] = {kk: alt(k.kaynak == kk) for kk in ("kisa", "K1", "K2", "K3", "K4") if (k.kaynak == kk).any()}
    out["piyasa"] = {pp: alt(k.piyasa == pp) for pp in ("yesil", "sari") if (k.piyasa == pp).any()}
    return out


def olc(gunluk, tr, ohlc, xu):
    from olcum.dogrulama import DONEMLER
    import tarayici as TR
    # her günün ilk 5 kartı (R/Ö büyükten küçüğe, eşitse sembol)
    u = gunluk[gunluk.sonuc == TR.UYGUN].sort_values(["tarih", "rr", "sembol"], ascending=[True, False, True])
    u["sira"] = u.groupby("tarih").cumcount() + 1
    ilk5 = set(zip(u[u.sira <= TR.KART_N].tarih, u[u.sira <= TR.KART_N].sembol))
    tr = tr.copy()
    tr["ilk5"] = [(a, b) in ilk5 for a, b in zip(tr.tarih, tr.sembol)]
    k = tr[(tr.durum == "kapandi") & (~tr.supheli.astype(bool)) & tr.fazla.notna()]
    print(f"Rastgele havuz: {k[['tarih', 'gun']].drop_duplicates().shape[0]} anahtar...", flush=True)
    hv = rastgele_havuz(list(zip(k.tarih, k.gun.astype(int))), ohlc, xu)
    ist = {"tarih": datetime.now().strftime("%Y-%m-%d %H:%M"), "evren": f"tarihsel likit-{EVREN_N}",
           "hisse": int(gunluk.sembol.nunique()), "hata": int((gunluk.sonuc == "hata").sum()), "donem": {}}
    for dn in DON:
        a, b = DONEMLER[dn]
        ist["donem"][dn] = donem_ozeti(tr, hv, gunluk, xu, a, b)
    ist["gecti"] = bool(ist["donem"]["gelistirme"]["gecer"] and ist["donem"]["dogrulama"]["gecer"])
    ist["karar"] = "GEÇTİ (canlı kayıt bekleniyor)" if ist["gecti"] else "GEÇMEDİ"
    return ist, tr


def _y(x, nd=2):
    if x is None or not np.isfinite(x):
        return "—"
    return f"%{x * 100:+.{nd}f}".replace(".", ",").replace("-", "−")


def _o(x, nd=0):
    return "—" if x is None or not np.isfinite(x) else f"%{x * 100:.{nd}f}"


def _s(x, nd=1):
    return "—" if x is None or not np.isfinite(x) else f"{x:.{nd}f}".replace(".", ",")


def rapor_yaz(ist, elle=""):
    from olcum.altyapi import md_tablo
    D = ist["donem"]
    L = ["# RAPOR_32 — BIST 50 Tarayıcı (geçmiş veri)", "",
         f"Ölçüm: {ist['tarih']} · `{KOMUT}` · ön kayıt PLAN.md madde 35 (commit d7d7c14). Evren: o yılın {ist['evren']}'si "
         f"(`evren_tarihce.csv`, {ist['hisse']} farklı hisse); bugünün BIST 50 listesi geçmişte kullanılmadı. Veri bedelsiz/"
         "bölünme düzeltilmiş kopya; maliyet her yönde %0,15 komisyon + 1 fiyat adımı (Decimal). XU100'e göre = net − XU100 "
         "(t+1 açılış → çıkış kapanışı). Rastgele seçim: aynı gün aynı evrenden rastgele hisse, aynı tutma süresi, 1000 tekrar.",
         "", f"## Sonuç: **{ist['karar']}**", "",
         "Geçme şartı (geliştirme VE doğrulama): işlem ≥ 30, ortalama net > 0, XU100'e göre > 0 ve rastgele seçimin %95 "
         "diliminden büyük. 2025–2026 yalnız bilgi (son sınav 13.12.2026'da açıldı; temiz sınav sayılmaz). Son karar canlı "
         "kayıtta (`tarayici_defteri.csv`, ≥ 30 sonuçlanan UYGUN); geçmiş test geçmediyse canlı sonuç tek başına kanıt sayılmaz.",
         "", "## Dönem tablosu", ""]
    sat = []
    for dn in DON:
        z = D[dn]
        sat.append([DON_AD[dn], z["n"], z["acilmadi"], _y(z.get("ort_net")), _y(z.get("ort_fazla")),
                    f"{_y(z.get('bs_alt'))} … {_y(z.get('bs_ust'))}", _y(z.get("rastgele_ort")), _y(z.get("rastgele_95")),
                    _o(z.get("yuzdelik")), _o(z.get("isabet")), _o(z.get("tp1")), _o(z.get("stop")),
                    "evet" if z.get("gecer") else "hayır"])
    L.append(md_tablo(sat, ["Dönem", "İşlem", "Açılmayan", "Ort. net", "XU100'e göre", "%90 aralık (haftalık küme)",
                            "Rastgele ort.", "Rastgele %95", "Rastgeleye göre yüzdelik", "Kazanan", "TP1", "Zarar kes",
                            "Şart"]))
    L += ["", "## Ne kadar sık?", ""]
    sat = [[DON_AD[dn], D[dn]["gun"], _s(D[dn].get("gunde_uygun"), 2), _o(D[dn].get("uygun_yok_gun")),
            _s(D[dn].get("gunde_bekle"), 1), D[dn].get("kirmizi_engel"), _y(D[dn].get("xu100_yillik"), 1)] for dn in DON]
    L.append(md_tablo(sat, ["Dönem", "İşlem günü", "Günde UYGUN (ort.)", "Uygun hisse olmayan gün", "Günde BEKLE (ort.)",
                            "Piyasa kırmızı diye UYGUN olmayan", "XU100 yıllık"]))
    L += ["", "## Bilgi kırılımları (karar vermez)", ""]
    sat = []
    for dn in DON:
        z = D[dn]
        if not z.get("n"):
            continue
        sat.append([DON_AD[dn], "Her günün ilk 5 kartı", z["ilk5"]["n"], _y(z["ilk5"]["ort_fazla"])])
        for kk, v in z["kaynak"].items():
            sat.append([DON_AD[dn], f"Kaynak: {kk}", v["n"], _y(v["ort_fazla"])])
        for pp, v in z["piyasa"].items():
            sat.append([DON_AD[dn], f"Piyasa: {pp}", v["n"], _y(v["ort_fazla"])])
    L.append(md_tablo(sat, ["Dönem", "Alt grup", "İşlem", "XU100'e göre"]))
    if elle:
        L += ["", "## Elle kontrol", "", elle]
    L += ["", "## Panelde", "",
          "Kartlarda her durumda \"Geçmiş testte kanıtlanmadı, emir değil adaydır.\" yazar (kanıtlı sayılmak için geçmiş test "
          "VE canlı kayıt gerekir). Altta \"Yatırım tavsiyesi değildir.\"", ""]
    RAPOR.write_text("\n".join(L), encoding="utf-8")


def main():
    from olcum import deneme_kaydi as DK
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    hizli = "--hizli" in sys.argv
    tar = tarihce()
    evren = sorted(set(tar[tar.sira <= EVREN_N].sembol))
    if hizli:
        evren = ["THYAO.IS", "ASELS.IS", "AKBNK.IS", "SASA.IS", "PETKM.IS", "VESTL.IS"]
    xu, _ = piyasa_tablosu()
    gun, isl, ohlc = [], [], {}
    with ProcessPoolExecutor(max_workers=14) as ex:
        for i, (s, r) in enumerate(zip(evren, ex.map(_sembol, evren)), 1):
            if r is not None:
                gun.append(r[0])
                isl.append(r[1])
                ohlc[s] = r[2]
            print(f"{i}/{len(evren)} {s} {0 if r is None else len(r[0])} gün, "
                  f"{0 if r is None or not len(r[1]) else len(r[1])} işlem", flush=True)
    gunluk = pd.concat(gun, ignore_index=True)
    tr = pd.concat([x for x in isl if len(x)], ignore_index=True)
    if not hizli:
        GUNLUK.parent.mkdir(parents=True, exist_ok=True)
        gunluk.to_parquet(GUNLUK)
    ist, tr = olc(gunluk, tr, ohlc, xu)
    if hizli:
        print(json.dumps({dn: {k: v for k, v in z.items() if not isinstance(v, dict)} for dn, z in ist["donem"].items()},
                         ensure_ascii=False, indent=1, default=str))
        return
    tr.to_parquet(ISLEM)
    IST.write_text(json.dumps(ist, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    rapor_yaz(ist)
    z = ist["donem"]["dogrulama"]
    DK.kaydet("madde35:TARAYICI", asama="35", aile="tarayici", ad="TARAYICI",
              aciklama="BIST 50 tarayıcı: kısa vade şimdi al + K1–K4 + piyasa ışığı, R/Ö ≥ 1,5, 5 gün",
              donem="dogrulama", n=z["n"], ort_fazla=z.get("ort_fazla"), sonuc=ist["karar"])
    print(ist["karar"])
    for dn in DON:
        z = ist["donem"][dn]
        print(dn, z["n"], _y(z.get("ort_net")), _y(z.get("ort_fazla")), "r95", _y(z.get("rastgele_95")), z["gecer"])


if __name__ == "__main__":
    main()
