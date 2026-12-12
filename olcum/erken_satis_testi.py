"""Sıralama hissesinde kanıtlı zayıflık uyarısı gelince erken satış → RAPOR_12_ERKEN_SATIS.md, sonuclar/erken_satis.json

Kullanım: python -m olcum.erken_satis_testi      (önce kurulum_testi ve genis_evren en az bir kez çalışmış olmalı)

Geçme şartları ölçümden ÖNCE yazıldı (PLAN.md Aşama 7 madde 12, 12.12.2026; ayrı commit):
  Seçim ve giriş RAPOR_5 ile aynı: ay sonu kapanışında en güçlü 5, ertesi gün açılışta al, sonraki ay sonunun ertesi
  açılışında çık. Ay içinde t günü kapanışında kanıtlı uyarı (geritest_asagi ya da tuzak_yukari, trader.olay_serileri)
  görülürse t+1 açılışta sat; t+1 normal çıkış gününden önce değilse değişiklik yok. Satıştan sonra para nakitte (getiri 0).
  Maliyet pozisyon başına: taşınmayan giriş ve çıkışta tek yön %0,15; "tut" portföyü aynı modelle.
  Evrenler: (A) RAPOR_5'in 31 BIST hissesi, (B) RAPOR_7'nin her ay en likit 100 hissesi.
  Geçer ancak (A) ve (B)'nin ikisinde de:
    1. geliştirme, doğrulama, son 12 ayın üçünde aylık ortalama getiri farkı (erken − tut) ≥ 0;
    2. geliştirme ve doğrulamada aylık eğrinin en büyük düşüşü erken satışta daha küçük VE pozisyon-ay getirilerinin
       en kötü %5'inin ortalaması daha iyi; son 12 ayda en büyük düşüş daha kötü değil.
  Bilgi: iki uyarı ayrı ayrı; satıştan sonra para endekse geçerse; erken satılanların ay sonuna kadar tutulsaydı getirisi.
motor.karar()'ı değiştirmez.
"""
import json
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

import siralama as S
import trader as T
from gostergeler import gostergeler
from olcum.altyapi import md_tablo, portfoy_ozet, supheli_gunler, tarih_bootstrap, yuzde
from olcum.evren import BIST, ENDEKS, GIDIS_DONUS, OLCUM_BAS, donem
from olcum.veri_indir import _dosya, yukle
from ozellikler import normalize

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
RAPOR = KOK / "RAPOR_12_ERKEN_SATIS.md"
SONUC = KOK / "sonuclar" / "erken_satis.json"
TEK_YON = GIDIS_DONUS / 2
UYARILAR = ("geritest_asagi", "tuzak_yukari")
VARYANT = {"ikisi": UYARILAR, "geritest_asagi": ("geritest_asagi",), "tuzak_yukari": ("tuzak_yukari",)}
DON = ("gelistirme", "dogrulama", "son_sinav")
DON_AD = {"gelistirme": "Geliştirme (2018–2023)", "dogrulama": "Doğrulama (2024 – 10.12.2025)", "son_sinav": "Son 12 ay"}
EVREN_AD = {"A": "BIST30 evreni (RAPOR_5)", "B": "Geniş evren, her ay en likit 100 (RAPOR_7)"}


class Fiyatlar:
    """Sembol başına OHLCV (normalize) ve uyarı günleri; tembel yüklenir."""

    def __init__(self):
        self._d, self._u, self._s = {}, {}, {}

    def d(self, s):
        if s not in self._d:
            f = _dosya(s, "1d")
            ham = pd.read_parquet(f) if f.exists() else yukle(s)
            self._d[s] = normalize(ham)
        return self._d[s]

    def uyari(self, s):
        if s not in self._u:
            x = gostergeler(self.d(s))
            ol = T.olay_serileri(x)
            self._u[s] = ol[list(UYARILAR)].reindex(self.d(s).index, fill_value=False).astype(bool)
        return self._u[s]

    def supheli(self, s):
        if s not in self._s:
            self._s[s] = supheli_gunler(self.d(s), s)
        return self._s[s]


def pozisyonlar(ay, secimler, F, xu_open):
    """Her (ay, hisse) için tut ve erken satış getirileri (brüt), erken satış günü. ay[i] → ay[i+1] tutulur."""
    satir = []
    for i in range(len(ay) - 1):
        a, b = ay[i], ay[i + 1]
        for s in secimler[i]:
            d = F.d(s)
            o = d["Open"].to_numpy(float)
            idx = d.index
            gi, ci = idx.searchsorted(a, "right"), idx.searchsorted(b, "right")
            if gi >= len(idx) or ci >= len(idx) or (idx[gi] - a).days > 7 or (idx[ci] - b).days > 7:
                continue
            if F.supheli(s)[gi:ci + 1].any():
                continue
            g, c = o[gi], o[ci]
            r = {"ay": a, "sembol": s, "tut": c / g - 1}
            u = F.uyari(s).to_numpy()
            for v, anah in VARYANT.items():
                m = np.zeros(len(idx), bool)
                for k in anah:
                    m |= u[:, UYARILAR.index(k)]
                tt = [t for t in np.flatnonzero(m[gi:ci]) + gi if t + 1 < ci]
                if tt:
                    t = tt[0]
                    sat = o[t + 1]
                    r[f"{v}_sat"] = True
                    r[f"{v}_gun"] = idx[t + 1]
                    r[v] = sat / g - 1
                    r[f"{v}_kalan"] = c / sat - 1
                    e0, e1 = xu_open.asof(idx[t + 1]), xu_open.asof(idx[ci])
                    r[f"{v}_endeks"] = (sat / g) * (e1 / e0) - 1
                else:
                    r[f"{v}_sat"] = False
                    r[v] = r["tut"]
                    r[f"{v}_kalan"] = np.nan
                    r[f"{v}_endeks"] = r["tut"]
            satir.append(r)
    return pd.DataFrame(satir)


def maliyet_ekle(P, secimler, ay):
    """Pozisyon başına maliyet: taşınmayan girişte ve çıkışta tek yön. Erken satılan hisse taşınmaz."""
    sec = {ay[i]: set(x) for i, x in enumerate(secimler)}
    aylar = list(ay)
    P = P.copy()
    for v in ("tut",) + tuple(VARYANT):
        satildi = set()
        if v != "tut":
            satildi = set(zip(P.ay[P[f"{v}_sat"]], P.sembol[P[f"{v}_sat"]]))
        net, net_e = [], []
        for _, r in P.iterrows():
            i = aylar.index(r.ay)
            onceki = sec.get(aylar[i - 1], set()) if i > 0 else set()
            sonraki = sec.get(aylar[i + 1], set()) if i + 1 < len(aylar) else set()
            erken = v != "tut" and r[f"{v}_sat"]
            tasindi_gir = r.sembol in onceki and (v == "tut" or (aylar[i - 1], r.sembol) not in satildi)
            tasindi_cik = (r.sembol in sonraki) and not erken
            c = TEK_YON * ((0 if tasindi_gir else 1) + (0 if tasindi_cik else 1))
            net.append(r[v] - c)
            if v != "tut":
                net_e.append(r[f"{v}_endeks"] - c)
        P[f"{v}_net"] = net
        if v != "tut":
            P[f"{v}_endeks_net"] = net_e
    return P


def olc(P, xu_aylik):
    """Dönem başına aylık portföy (eşit ağırlık) özeti ve şartlar."""
    P = P.copy()
    P["donem"] = [donem(a) for a in P.ay]
    out = {}
    for dn in DON:
        g = P[P.donem == dn]
        if g.empty:
            continue
        aylik = g.groupby("ay")
        tut = aylik["tut_net"].mean()
        z = {"ay": int(len(tut)), "pozisyon": int(len(g)), "tut": portfoy_ozet(tut),
             "tut_kotu5": float(np.mean(np.sort(g["tut_net"])[:max(1, int(len(g) * 0.05))]))}
        if xu_aylik is not None:
            z["xu100"] = portfoy_ozet(xu_aylik.reindex(tut.index))
        for v in VARYANT:
            e = aylik[f"{v}_net"].mean()
            fark = (e - tut).dropna()
            bs = tarih_bootstrap(fark.values, fark.index, kume="M") if len(fark) >= 5 else {}
            sat = g[g[f"{v}_sat"]]
            z[v] = {"ozet": portfoy_ozet(e), "fark": float(fark.mean()), "fark_alt": bs.get("alt"), "fark_ust": bs.get("ust"),
                    "kotu5": float(np.mean(np.sort(g[f"{v}_net"])[:max(1, int(len(g) * 0.05))])),
                    "satis": int(len(sat)), "satis_orani": float(len(sat) / len(g)),
                    "kalan_ort": float(sat[f"{v}_kalan"].mean()) if len(sat) else None,
                    "kalan_pozitif": float((sat[f"{v}_kalan"] > 0).mean()) if len(sat) else None,
                    "endeks_fark": float((aylik[f"{v}_endeks_net"].mean() - tut).mean())}
        out[dn] = z
    return out


def sart(o, v="ikisi"):
    k = {}
    k["getiri"] = all(dn in o and o[dn][v]["fark"] >= 0 for dn in DON)
    k["risk"] = all(dn in o and o[dn][v]["ozet"]["en_buyuk_dusus"] > o[dn]["tut"]["en_buyuk_dusus"]
                    and o[dn][v]["kotu5"] > o[dn]["tut_kotu5"] for dn in ("gelistirme", "dogrulama"))
    k["risk_son"] = "son_sinav" in o and o["son_sinav"][v]["ozet"]["en_buyuk_dusus"] >= o["son_sinav"]["tut"]["en_buyuk_dusus"]
    k["gecti"] = bool(k["getiri"] and k["risk"] and k["risk_son"])
    return k


def endeks_aylik_seri(ay, xu_open):
    r = []
    for i in range(len(ay) - 1):
        g, c = xu_open[xu_open.index > ay[i]], xu_open[xu_open.index > ay[i + 1]]
        r.append(float(c.iloc[0] / g.iloc[0] - 1) if len(g) and len(c) else np.nan)
    return pd.Series(r, index=ay[:-1])


def evren_A(xu):
    from olcum.siralama_testi import ozellik_oku
    oz = {s: ozellik_oku(s) for s in BIST}
    takvim = pd.DatetimeIndex(xu.index)
    ay = S.ay_sonlari(takvim[takvim >= OLCUM_BAS])
    sec = [list(S.puan_tablosu(S.gun_tablosu(oz, a)).dropna(subset=["puan"]).index[:S.ILK_N]) for a in ay]
    return ay, sec


def evren_B(xu):
    from olcum import genis_evren as GE
    oz, _, _ = GE.oku_hepsi()
    takvim = pd.DatetimeIndex(xu.index)
    ay = S.ay_sonlari(takvim[takvim >= OLCUM_BAS])
    sec = []
    for a in ay:
        ev = GE.likit_evren(oz, a, GE.LIKIT_N)
        sec.append(list(S.puan_tablosu(S.gun_tablosu({s: oz[s] for s in ev}, a)).dropna(subset=["puan"]).index[:S.ILK_N]))
    return ay, sec


def calistir(ad, ay, sec, F, xu_open):
    P = pozisyonlar(ay, sec, F, xu_open)
    P = maliyet_ekle(P, sec, ay)
    o = olc(P, endeks_aylik_seri(ay, xu_open))
    print(ad, "pozisyon:", len(P), "erken satış:", int(P["ikisi_sat"].sum()), flush=True)
    return P, o


def _y(x, nd=2):
    return "—" if x is None or not np.isfinite(x) else yuzde(x, nd, isaret=True)


def rapor_yaz(sonuc, gecti):
    L = ["# Rapor 12: Sıralama hissesinde uyarı gelince erken satış", "",
         f"Üretim: {datetime.now():%d.%m.%Y} · `python -m olcum.erken_satis_testi`.", "",
         "**Soru:** Aylık sıralamadan seçilen hisse, tutulduğu ay içinde kanıtlı iki zayıflık uyarısından birini (aşağı kırılım "
         "sonrası geri test, başarısız yukarı kırılım) verirse ertesi gün açılışta satmak sonucu iyileştiriyor mu, en büyük "
         "düşüşü azaltıyor mu?", "",
         "**Kural:** seçim ve giriş RAPOR_5 ile aynı. Uyarı t kapanışında bilinir, t+1 açılışta satılır; satıştan sonra para ay "
         "sonuna kadar nakitte, getirisi 0 (temkinli: BIST'te faiz yüksek, bu erken satışın aleyhine). Maliyet pozisyon başına: "
         "taşınmayan girişte ve çıkışta tek yön %0,15; erken satılan hisse ertesi ay yeniden seçilirse yeniden giriş maliyeti "
         "ödenir. Karşılaştırılan 'tut' portföyü aynı maliyet modeliyle hesaplandı (RAPOR_5'in portföy düzeyindeki maliyet "
         "yaklaşımından biraz farklıdır, bu yüzden 'tut' rakamları RAPOR_5 ile birebir aynı değildir).", "",
         "**Geçme şartı (ölçümden önce PLAN.md Aşama 7 madde 12'ye yazıldı, ayrı commit):** her iki evrende de (1) üç dönemde aylık "
         "ortalama fark ≥ 0; (2) geliştirme ve doğrulamada en büyük düşüş daha küçük ve en kötü %5 pozisyon-ay daha iyi; son 12 "
         "ayda en büyük düşüş daha kötü değil.", "",
         f"## Sonuç: **{'GEÇTİ' if gecti else 'GEÇMEDİ'}**", ""]
    for ev, (o, k) in sonuc.items():
        L += [f"### {EVREN_AD[ev]}", "",
              f"Şart 1 (getiri): **{'tuttu' if k['getiri'] else 'tutmadı'}** · şart 2 (risk, gel./doğ.): "
              f"**{'tuttu' if k['risk'] else 'tutmadı'}** · son 12 ayda düşüş: **{'tuttu' if k['risk_son'] else 'tutmadı'}**", ""]
        sat = []
        for dn in DON:
            if dn not in o:
                continue
            z, e = o[dn], o[dn]["ikisi"]
            sat.append([DON_AD[dn], f"{z['ay']} / {z['pozisyon']}", f"{e['satis']} (%{e['satis_orani'] * 100:.0f})",
                        f"{_y(z['tut']['yillik'], 1)} / {_y(e['ozet']['yillik'], 1)}",
                        f"{_y(e['fark'])} ({_y(e['fark_alt'])} … {_y(e['fark_ust'])})",
                        f"{_y(z['tut']['en_buyuk_dusus'], 1)} / {_y(e['ozet']['en_buyuk_dusus'], 1)}",
                        f"{_y(z['tut_kotu5'], 1)} / {_y(e['kotu5'], 1)}",
                        f"{z['tut']['sharpe']:.2f} / {e['ozet']['sharpe']:.2f}".replace(".", ","),
                        f"{_y(e['kalan_ort'])} · %{(e['kalan_pozitif'] or 0) * 100:.0f}"])
        L.append(md_tablo(sat, ["Dönem", "Ay / pozisyon", "Erken satış", "Yıllık (tut / erken)",
                                "Aylık fark erken − tut (%90 aralık)", "En büyük düşüş (tut / erken)",
                                "En kötü %5 pozisyon-ay (tut / erken)", "Sharpe (tut / erken, bilgi)", "Satılanın ay sonuna kadar kalan getirisi · pozitif"]))
        L += ["", "Uyarılar ayrı ayrı ve satıştan sonra endekse geçiş (bilgi, şart değil; aylık ortalama fark erken − tut):", ""]
        sat = []
        for dn in DON:
            if dn not in o:
                continue
            z = o[dn]
            sat.append([DON_AD[dn], f"{_y(z['geritest_asagi']['fark'])} ({z['geritest_asagi']['satis']})",
                        f"{_y(z['tuzak_yukari']['fark'])} ({z['tuzak_yukari']['satis']})", _y(z["ikisi"]["endeks_fark"])])
        L.append(md_tablo(sat, ["Dönem", "Yalnız aşağı geri test (satış)", "Yalnız başarısız yukarı kırılım (satış)",
                                "İkisi, para endekse geçerse"]))
        L.append("")
    L += ["## Okuma", "",
          "- 'Satılanın kalan getirisi' pozitifse erken satılan hisse ay sonuna kadar satış fiyatının üstüne çıkmış demektir "
          "(erken satış o pozisyonda zarar ettirmiş).",
          "- Uyarılar Aşama 6b'de bu dönemlerde ve BIST30 + ABD evreninde ölçüldü; (A) evreni bu yüzden uyarı için bağımsız "
          "değildir. (B) evreni o ölçümde olmayan hisseleri de içerir.",
          "- Geniş evrende kote olmaktan çıkmış hisselerin verisi yok (hayatta kalma yanlılığı azaldı, sıfırlanmadı).", "",
          "Yatırım tavsiyesi değildir. Geçmiş sonuçlar geleceği garanti etmez."]
    RAPOR.write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    xu = normalize(yukle(ENDEKS["BIST"]))
    xu_open = xu["Open"]
    F = Fiyatlar()
    sonuc, kayit = {}, {}
    for ev, fn in (("A", evren_A), ("B", evren_B)):
        ay, sec = fn(xu)
        P, o = calistir(ev, ay, sec, F, xu_open)
        k = sart(o)
        sonuc[ev] = (o, k)
        kayit[ev] = {"sart": k, "ozet": {dn: {"fark": z["ikisi"]["fark"], "fark_alt": z["ikisi"]["fark_alt"],
                                              "fark_ust": z["ikisi"]["fark_ust"],
                                              "dusus_tut": z["tut"]["en_buyuk_dusus"],
                                              "dusus_erken": z["ikisi"]["ozet"]["en_buyuk_dusus"],
                                              "kotu5_tut": z["tut_kotu5"], "kotu5_erken": z["ikisi"]["kotu5"],
                                              "sharpe_tut": z["tut"]["sharpe"], "sharpe_erken": z["ikisi"]["ozet"]["sharpe"],
                                              "yillik_tut": z["tut"]["yillik"], "yillik_erken": z["ikisi"]["ozet"]["yillik"],
                                              "satis_orani": z["ikisi"]["satis_orani"], "kalan_ort": z["ikisi"]["kalan_ort"]}
                                         for dn, z in o.items()}}
        P.to_parquet(KOK / "onbellek" / f"erken_satis_{ev}.parquet")
        for dn, z in o.items():
            print(f"  {dn:11s} fark={_y(z['ikisi']['fark'])} düşüş tut={_y(z['tut']['en_buyuk_dusus'], 1)} "
                  f"erken={_y(z['ikisi']['ozet']['en_buyuk_dusus'], 1)} kötü5 {_y(z['tut_kotu5'], 1)}/{_y(z['ikisi']['kotu5'], 1)}")
        print(" ", k)
    gecti = all(k["gecti"] for _, k in sonuc.values())
    SONUC.write_text(json.dumps({"tarih": datetime.now().strftime("%d.%m.%Y"), "gecti": gecti, "evren": kayit},
                                ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    rapor_yaz(sonuc, gecti)
    print("GEÇTİ" if gecti else "GEÇMEDİ", "· Rapor:", RAPOR)


if __name__ == "__main__":
    main()
