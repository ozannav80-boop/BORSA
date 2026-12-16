"""Yapı motoru, geçmiş veride (PLAN.md 37B) → RAPOR_33_YAPI.md ve sonuclar/yapi.json

Kullanım: python -m olcum.yapi_testi            (tarihsel likit-50, 2018 – 11.12.2026)
          python -m olcum.yapi_testi --hizli    (6 hisse; rapor yazmaz, yalnız hata ayıklama)

Şartlar ölçümden ve koddan ÖNCE yazıldı (PLAN.md 37B, ayrı commit ffba9f1). Sinyal canlı paneldeki fonksiyonla aynı
(yapi_motoru.seriler; her gün yalnız o güne kadarki veri, testi tests/test_yapi_motoru.py). Evren, veri, maliyet, rastgele
seçim ve dönemler RAPOR_32 ile aynı (olcum/tarayici_testi.py fonksiyonları). Üç grup ayrı ayrı simüle edilir (her grupta
aynı hissede açık işlem varken yeni işlem yok): ana sinyal, kontrol (haftalık şart yok) ve eski kısa vade kartının
"ŞİMDİ ALINABİLİR" günleri (tarayici._kisa_kart; Özet'te hangisinin karar vereceği bu kıyasla seçilir).
"""
import json
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from olcum.tarayici_testi import (DON, EVREN_N, OLCUM_BAS, evren_maskesi, piyasa_tablosu, rastgele_havuz, tarihce,
                                  _y, _o)

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
RAPOR = KOK / "RAPOR_33_YAPI.md"
IST = KOK / "sonuclar" / "yapi.json"
ISLEM = KOK / "onbellek" / "yapi_islemler.parquet"
KART_ONBELLEK = KOK / "onbellek" / "tarayici_gunluk.parquet"   # RAPOR_32'de aynı fonksiyonla hesaplanan kart durumları
DON_AD = {"gelistirme": "Geliştirme 2018–2022", "dogrulama": "Doğrulama 2023–2024",
          "son_sinav": "2025 – 11.12.2026 (yalnız bilgi)"}
GRUP = ("yapi", "htfsiz", "eski")
GRUP_AD = {"yapi": "Yapı motoru (ana sinyal)", "htfsiz": "Kontrol: haftalık şart yok", "eski": "Eski kısa vade kartı (ŞİMDİ AL)"}
N_MIN = 30
KOMUT = "olcum/yapi_testi.py"
ON_KAYIT = "ffba9f1"


def _kart_durumlari(s):
    """RAPOR_32 önbelleğindeki kısa vade kartı durumları {tarih: durum} (yoksa boş: her gün yeniden hesaplanır)."""
    try:
        g = pd.read_parquet(KART_ONBELLEK, columns=["tarih", "sembol", "kisa_durum"])
    except Exception:
        return {}
    g = g[(g.sembol == s) & g.kisa_durum.notna()]
    return dict(zip(pd.to_datetime(g.tarih), g.kisa_durum))


def _simule(g, adaylar, car, sup, xu, grup, s):
    """adaylar: [(t, stop, tp1, bilgi)] sıralı; aynı hissede açık işlem varken yeni işlem yok."""
    import tarayici as TR
    out, son = [], -1
    for t, st, tp, bilgi in adaylar:
        if t <= son:
            continue
        z = TR.islem_sonucu(g, t, st, tp, car, sure=10)
        if z["durum"] == "bekliyor":
            continue
        kay = {"grup": grup, "sembol": s, "tarih": g.index[t], "t": t, "durum": z["durum"], **bilgi}
        if z["durum"] == "kapandi":
            son = z["t_cikis"]
            eg = TR.endeks_getirisi(xu, g.index[z["t_giris"]], g.index[z["t_cikis"]])
            kay.update(gun=int(z["gun"]), sonuc=z["sonuc"], giris=float(z["giris"]), cikis=float(z["cikis"]),
                       cikis_tarih=g.index[z["t_cikis"]], net=float(z["net"]),
                       fazla=None if eg is None else float(z["net"] - eg),
                       supheli=bool(sup[z["t_giris"]:z["t_cikis"] + 1].any()))
        out.append(kay)
    return out


def _sembol(s):
    import tarayici as TR
    import yapi_motoru as Y
    from gostergeler import gostergeler
    from olcum.altyapi import supheli_gunler
    from olcum.veri_duzelt import temiz_veri
    r = temiz_veri(s)
    if r is None:
        return None
    d, carpan, _ = r
    g = gostergeler(d[["Open", "High", "Low", "Close", "Volume"]])
    g = g[g["Close"].notna()]
    car = carpan.reindex(g.index).ffill().bfill().to_numpy(float)
    sup = supheli_gunler(g, s)
    tar = tarihce()
    xu, piy = piyasa_tablosu()
    m = evren_maskesi(g.index, s, tar) & (g.index >= OLCUM_BAS)
    m[:TR.MIN_GUN - 1] = False
    ys = Y.seriler(g, bist=True, fiyat_carpani=car)
    onb = _kart_durumlari(s)
    ad = {k: [] for k in GRUP}
    say = {"gun": 0, "kart_hesap": 0, "kart_hata": 0}
    for t in np.flatnonzero(m):
        gun = g.index[t]
        say["gun"] += 1
        r_ = ys.iloc[t]
        pz = piy.loc[gun] if gun in piy.index else None
        bilgi = {"piyasa": None if pz is None or pd.isna(pz.durum) else pz.durum, "kir_tur": r_["kir_tur"],
                 "supurme": bool(r_["supurme"]), "htf": r_["htf"], "rr": float(r_["rr"])}
        if r_["sinyal"]:
            ad["yapi"].append((t, r_["stop"], r_["tp1"], bilgi))
        if r_["sinyal_htfsiz"]:
            ad["htfsiz"].append((t, r_["stop"], r_["tp1"], bilgi))
        # eski kart: önbellek 'simdi_al' dışı diyorsa yeniden hesaplanmaz (aynı fonksiyon, aynı veri)
        if gun in onb and onb[gun] != "simdi_al":
            continue
        say["kart_hesap"] += 1
        try:
            k = TR._kisa_kart(g.iloc[:t + 1], s)
        except Exception:
            say["kart_hata"] += 1
            continue
        p = k.get("plan") or {}
        if k.get("durum") == "simdi_al" and p.get("stop") is not None and p.get("tp1") is not None:
            ad["eski"].append((t, float(p["stop"]), float(p["tp1"]), {"piyasa": bilgi["piyasa"], "rr": p.get("rr")}))
    isl = []
    for k in GRUP:
        isl += _simule(g, ad[k], car, sup, xu, k, s)
    ohlc = g[["Open", "Close"]].copy()
    ohlc["CARPAN"] = car
    ohlc["SUPHELI"] = sup
    ohlc["EVREN"] = evren_maskesi(g.index, s, tar)
    sayim = {k: int(len(ad[k])) for k in GRUP}
    neden = ys.loc[m, "neden"].value_counts().to_dict()
    return pd.DataFrame(isl), ohlc, {**say, "sinyal_gun": sayim, "neden": neden}


def donem_ozeti(tr, hv, a, b):
    import tarayici as TR
    from olcum.altyapi import tarih_bootstrap
    t = tr[(tr.tarih >= a) & (tr.tarih <= b)]
    k = t[(t.durum == "kapandi") & (~t.supheli.fillna(False).astype(bool)) & t.fazla.notna()]
    out = {"n": int(len(k)), "acilmadi": int((t.durum == "acilmadi").sum()),
           "supheli": int(((t.durum == "kapandi") & t.supheli.fillna(False).astype(bool)).sum())}
    if not len(k):
        out.update(ort_net=None, ort_fazla=None, gecer=False)
        return out
    net, fz = k.net.astype(float).to_numpy(), k.fazla.astype(float).to_numpy()
    dag = TR.rastgele_dagilim(list(zip(k.tarih, k.gun.astype(int))), hv)
    bs = tarih_bootstrap(fz, k.tarih)
    out.update(ort_net=float(net.mean()), ort_fazla=float(fz.mean()), isabet=float((net > 0).mean()),
               tp1=float((k.sonuc == "tp1").mean()), stop=float((k.sonuc == "stop").mean()),
               sure=float((k.sonuc == "sure").mean()), ort_gun=float(k.gun.mean()),
               bs_alt=bs["alt"], bs_ust=bs["ust"],
               rastgele_ort=float(dag.mean()) if len(dag) else None,
               rastgele_95=float(np.quantile(dag, 0.95)) if len(dag) else None,
               yuzdelik=float((dag < fz.mean()).mean()) if len(dag) else None)
    out["gecer"] = bool(out["n"] >= N_MIN and out["ort_net"] > 0 and out["ort_fazla"] > 0
                        and out["rastgele_95"] is not None and out["ort_fazla"] > out["rastgele_95"])

    def alt(mask):
        z = k[mask]
        return {"n": int(len(z)), "ort_fazla": float(z.fazla.astype(float).mean()) if len(z) else None}
    if "kir_tur" in k:
        out["kir_tur"] = {x: alt(k.kir_tur == x) for x in ("BOS", "CHoCH") if (k.kir_tur == x).any()}
        sp = k.supurme.fillna(False).astype(bool)
        out["supurme"] = {"var": alt(sp), "yok": alt(~sp)}
    out["piyasa"] = {x: alt(k.piyasa == x) for x in ("yesil", "sari", "kirmizi") if (k.piyasa == x).any()}
    return out


def olc(tr, ohlc, xu):
    from olcum.dogrulama import DONEMLER
    k = tr[(tr.durum == "kapandi") & (~tr.supheli.fillna(False).astype(bool)) & tr.fazla.notna()]
    anah = list(zip(k.tarih, k.gun.astype(int)))
    print(f"Rastgele havuz: {len(set(anah))} anahtar...", flush=True)
    hv = rastgele_havuz(anah, ohlc, xu)
    ist = {"tarih": datetime.now().strftime("%Y-%m-%d %H:%M"), "evren": f"tarihsel likit-{EVREN_N}", "on_kayit": ON_KAYIT,
           "grup": {}}
    for g in GRUP:
        ist["grup"][g] = {dn: donem_ozeti(tr[tr.grup == g], hv, *DONEMLER[dn]) for dn in DON}
    Y_ = ist["grup"]["yapi"]
    E_ = ist["grup"]["eski"]
    ist["gecti"] = bool(Y_["gelistirme"]["gecer"] and Y_["dogrulama"]["gecer"])
    kv = any(Y_[dn]["n"] < N_MIN for dn in ("gelistirme", "dogrulama"))
    ist["karar"] = ("GEÇTİ (canlı kayıt bekleniyor)" if ist["gecti"] else
                    "KARAR VERİLEMEZ (az işlem)" if kv else "GEÇMEDİ")

    def ustun(dn):
        a, b = Y_[dn], E_[dn]
        return (a["n"] >= N_MIN and b.get("ort_fazla") is not None and a.get("ort_fazla") is not None
                and a["ort_fazla"] > b["ort_fazla"])
    ist["eskiden_iyi"] = bool(ustun("gelistirme") and ustun("dogrulama"))
    ist["ozet_karari"] = "yapi" if (ist["gecti"] or ist["eskiden_iyi"]) else "eski"
    return ist


def _s(x, nd=1):
    return "—" if x is None or not np.isfinite(x) else f"{x:.{nd}f}".replace(".", ",")


def rapor_yaz(ist, ek):
    from olcum.altyapi import md_tablo
    G = ist["grup"]
    L = ["# RAPOR_33 — Yapı motoru (haftalık yapı + günlük kırılım + talep bölgesine ilk dönüş)", "",
         f"Ölçüm: {ist['tarih']} · `{KOMUT}` · ön kayıt PLAN.md 37B (commit {ON_KAYIT}). Evren: o yılın {ist['evren']}'si "
         f"(`evren_tarihce.csv`, {ek['hisse']} hisse). Veri bedelsiz/bölünme düzeltilmiş kopya; maliyet her yönde %0,15 komisyon "
         "+ 1 fiyat adımı (Decimal). Giriş t+1 açılış, zarar kes / TP1 gün içinde, en geç 10 iş günü. XU100'e göre = net − XU100 "
         "(t+1 açılış → çıkış kapanışı). Rastgele seçim: aynı gün aynı evrenden rastgele hisse, aynı tutma süresi, 1000 tekrar.",
         "", f"## Sonuç: **{ist['karar']}**", "",
         "Geçme şartı (geliştirme VE doğrulama): işlem ≥ 30, ortalama net > 0, XU100'e göre > 0 ve rastgele seçimin %95 "
         "diliminden büyük. 2025–2026 yalnız bilgi.", "",
         f"**Özet ekranında kısa vade kararını veren:** {'yapı motoru' if ist['ozet_karari'] == 'yapi' else 'eski kısa vade kartı'} "
         f"(ön kayıt: yapı motoru geçerse ya da geliştirme VE doğrulamada ≥ 30 işlemle XU100'e göre eski kartın üstündeyse yerine "
         f"geçer; eskiden iyi mi: {'evet' if ist['eskiden_iyi'] else 'hayır'}).", "", "## Dönem tablosu", ""]
    sat = []
    for g in GRUP:
        for dn in DON:
            z = G[g][dn]
            sat.append([GRUP_AD[g], DON_AD[dn], z["n"], z["acilmadi"], _y(z.get("ort_net")), _y(z.get("ort_fazla")),
                        f"{_y(z.get('bs_alt'))} … {_y(z.get('bs_ust'))}", _y(z.get("rastgele_95")), _o(z.get("yuzdelik")),
                        _o(z.get("isabet")), _o(z.get("tp1")), _o(z.get("stop")), _s(z.get("ort_gun")),
                        ("evet" if z.get("gecer") else "hayır") if g == "yapi" else "bilgi"])
    L.append(md_tablo(sat, ["Grup", "Dönem", "İşlem", "Açılmayan", "Ort. net", "XU100'e göre", "%90 aralık (haftalık küme)",
                            "Rastgele %95", "Rastgeleye göre yüzdelik", "Kazanan", "TP1", "Zarar kes", "Ort. gün", "Şart"]))
    L += ["", "## Bilgi kırılımları (karar vermez; ters bulgu kural yapılmaz)", ""]
    sat = []
    for dn in DON:
        z = G["yapi"][dn]
        for kk, v in (z.get("kir_tur") or {}).items():
            sat.append([DON_AD[dn], f"Kırılım türü: {kk}", v["n"], _y(v["ort_fazla"])])
        for kk, v in (z.get("supurme") or {}).items():
            sat.append([DON_AD[dn], f"Bölgede likidite süpürmesi: {kk}", v["n"], _y(v["ort_fazla"])])
        for kk, v in (z.get("piyasa") or {}).items():
            sat.append([DON_AD[dn], f"Piyasa ışığı: {kk}", v["n"], _y(v["ort_fazla"])])
    L.append(md_tablo(sat, ["Dönem", "Alt grup", "İşlem", "XU100'e göre"]) if sat else "İşlem yok.")
    L += ["", "## Şart hunisi (evren günleri, son okunan neden)", ""]
    L.append(md_tablo([[k, v] for k, v in sorted(ek["neden"].items(), key=lambda z: -z[1])], ["Neden", "Hisse-gün"]))
    L += ["", f"Sinyal günü (tekrar dahil): yapı {ek['sinyal_gun']['yapi']}, kontrol {ek['sinyal_gun']['htfsiz']}, eski kart "
          f"{ek['sinyal_gun']['eski']}. Eski kart yalnız RAPOR_32 önbelleğinin 'simdi_al' dediği ya da önbellekte olmayan "
          f"günlerde yeniden hesaplandı ({ek['kart_hesap']} hisse-gün; {ek['kart_hata']} hata); diğer günlerde aynı fonksiyonun "
          "aynı veriyle verdiği sonuç kullanıldı.", ""]
    if ek.get("elle"):
        L += ["## Elle kontrol", "", ek["elle"], ""]
    L += ["## Notlar", "",
          "- Yalnız alım ölçüldü. Açığa satış (VİOP), ABD hissesi ve emtia ölçülmedi: panelde \"ölçülmedi\" yazar.",
          "- Eşikler (pivot 3/2, bölge 0,25–1 ATR, hacim 1,2×, zarar kes 0,5–2,5 ATR, R/Ö ≥ 2) ölçümden önce yazıldı; "
          "sonuca bakılarak değiştirilmez.",
          "- Hayatta kalma yanlılığı: evren o yılın listesi, ama veri yalnız bugün hâlâ veri veren hisseler için var.",
          "- Fikir kullanıcının \"kurumsal yapı\" isteğinden doğdu; BOS/CHoCH, süpürme ve destekten alım daha önce tek başına "
          "tutmamıştı (RAPOR_6, RAPOR_24–28).", ""]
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
    isl, ohlc = [], {}
    ek = {"hisse": 0, "gun": 0, "kart_hesap": 0, "kart_hata": 0, "sinyal_gun": {k: 0 for k in GRUP}, "neden": {}}
    with ProcessPoolExecutor(max_workers=14) as ex:
        for i, (s, r) in enumerate(zip(evren, ex.map(_sembol, evren)), 1):
            if r is not None:
                isl.append(r[0])
                ohlc[s] = r[1]
                ek["hisse"] += 1
                for k in ("gun", "kart_hesap", "kart_hata"):
                    ek[k] += r[2][k]
                for k in GRUP:
                    ek["sinyal_gun"][k] += r[2]["sinyal_gun"][k]
                for k, v in r[2]["neden"].items():
                    ek["neden"][k] = ek["neden"].get(k, 0) + int(v)
            print(f"{i}/{len(evren)} {s} " + ("veri yok" if r is None else
                  " ".join(f"{k}:{(r[0].grup == k).sum() if len(r[0]) else 0}" for k in GRUP)), flush=True)
    tr = pd.concat([x for x in isl if len(x)], ignore_index=True)
    ist = olc(tr, ohlc, xu)
    ist["ek"] = ek
    if hizli:
        for g in GRUP:
            for dn in DON:
                z = ist["grup"][g][dn]
                print(g, dn, z["n"], _y(z.get("ort_net")), _y(z.get("ort_fazla")), "r95", _y(z.get("rastgele_95")))
        print(ist["karar"], ist["ozet_karari"], ek["neden"])
        return
    ISLEM.parent.mkdir(parents=True, exist_ok=True)
    tr.to_parquet(ISLEM)
    IST.write_text(json.dumps(ist, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    rapor_yaz(ist, ek)
    z = ist["grup"]["yapi"]["dogrulama"]
    DK.kaydet("madde37B:YAPI", asama="37", aile="yapi", ad="YAPI",
              aciklama="Yapı motoru: haftalık HH-HL + günlük BOS/CHoCH + talep bölgesine ilk dönüş + mum + hacim 1,2×, "
                       "yapısal zarar kes, R/Ö ≥ 2, 10 gün",
              donem="dogrulama", n=z["n"], ort_fazla=z.get("ort_fazla"), sonuc=ist["karar"])
    print(ist["karar"], "özet:", ist["ozet_karari"])
    for g in GRUP:
        for dn in DON:
            z = ist["grup"][g][dn]
            print(g, dn, z["n"], _y(z.get("ort_net")), _y(z.get("ort_fazla")), "r95", _y(z.get("rastgele_95")), z["gecer"])


if __name__ == "__main__":
    main()
