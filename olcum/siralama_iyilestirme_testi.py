"""PLAN.md Aşama 7 madde 20: sıralamayı güçlendirme, üç aday → RAPOR_20_SIRALAMA_IYILESTIRME.md

Kullanım: python -m olcum.siralama_iyilestirme_testi            (Evren A ve B)
          python -m olcum.siralama_iyilestirme_testi --hizli    (yalnızca Evren A, dosya yazmaz)

Şartlar ölçümden ÖNCE yazıldı (PLAN.md madde 20, commit 7edf7ad):
  20a artık momentum (MOM_12_1 yerine; Blitz, Huij & Martens 2011)
  20b kanıtlı uyarı filtresi (son 5 iş gününde geritest_asagi / tuzak_yukari olan hisse atlanır)
  20c tutma tamponu (elde olan hisse sırası ≤ 2 × ILK_N kaldıkça tutulur; Novy-Marx & Velikov 2016)
Geçer ancak iki evrende ve üç dönemde aylık fark (aday − mevcut) ≥ 0 ve doğrulamada iki evrende en büyük düşüş kötü değil.
Giriş/çıkış ve maliyet RAPOR_17 (usta_portfoy_testi.aylik_portfoy) ile aynı.
"""
import json
import sys
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

import siralama as S
import trader as T
from gostergeler import gostergeler
from olcum.altyapi import md_tablo, yuzde
from olcum.evren import BIST, ENDEKS, OLCUM_BAS
from olcum.usta_portfoy_testi import DON, DON_AD, EVREN_AD, Fiyat, aylik_portfoy, ozet
from olcum.veri_indir import yukle
from ozellikler import normalize

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
RAPOR = KOK / "RAPOR_20_SIRALAMA_IYILESTIRME.md"
JSON = KOK / "sonuclar" / "siralama_iyilestirme.json"
UYARILAR = ("geritest_asagi", "tuzak_yukari")
UYARI_GUN = 5
TAMPON = 2 * S.ILK_N
PENCERE, MIN_AY = 36, 24
ADAYLAR = {"artik": "20a Artık momentum", "uyari": "20b Kanıtlı uyarı filtresi", "tampon": "20c Tutma tamponu"}
FAK_ARTIK = {("ARTIK_MOM" if k == "MOM_12_1" else k): v for k, v in S.FAKTORLER.items()}


def aylik_getiri(c):
    """Günlük kapanıştan aylık getiri (ay = takvim ayı, son kapanış); index Period[M]."""
    m = c.groupby(c.index.to_period("M")).last()
    return m.pct_change()


def artik_momentum(r, rm, pencere=PENCERE, min_ay=MIN_AY):
    """r, rm: hisse ve piyasa aylık getirisi (Period[M]). Her ay P için: P−pencere+1 … P aylarında r = α + β·rm,
    artıkların P−11 … P−1 toplamı / pencere artıklarının std'si. Dönüş: Series[Period] (P ayı kapanışında bilinir)."""
    df = pd.concat([r.rename("r"), rm.rename("m")], axis=1).dropna()
    out = {}
    for i in range(len(df)):
        w = df.iloc[max(0, i - pencere + 1): i + 1]
        if len(w) < min_ay:
            continue
        b, a = np.polyfit(w["m"].to_numpy(), w["r"].to_numpy(), 1)
        e = w["r"] - (a + b * w["m"])
        sd = e.std(ddof=1)
        if not np.isfinite(sd) or sd <= 0 or len(e) < 12:
            continue
        out[df.index[i]] = float(e.iloc[-12:-1].sum() / sd)
    return pd.Series(out, dtype=float)


class Evren:
    """Bir evrenin ay sonları, her ay aday hisselerin özellik tabloları ve sıralamaları."""

    def __init__(self, ad, xu):
        self.ad, self.xu = ad, normalize(xu)
        takvim = pd.DatetimeIndex(self.xu.index)
        self.ay = S.ay_sonlari(takvim[takvim >= OLCUM_BAS])
        if ad == "A":
            from olcum.siralama_testi import ozellik_oku
            self.oz = {s: ozellik_oku(s) for s in BIST}
            self.aday = [list(self.oz) for _ in self.ay]
        else:
            from olcum import genis_evren as GE
            self.oz, _, _ = GE.oku_hepsi()
            self.aday = [GE.likit_evren(self.oz, a, GE.LIKIT_N) for a in self.ay]
        self._artik, self._uyari = {}, {}
        self.rm = aylik_getiri(self.xu["Close"])

    def artik(self, s):
        if s not in self._artik:
            self._artik[s] = artik_momentum(aylik_getiri(self.oz[s]["Close"].dropna()), self.rm)
        return self._artik[s]

    def uyari(self, s, F):
        """Gün bazında kanıtlı uyarı (bool Series)."""
        if s not in self._uyari:
            try:
                ol = T.olay_serileri(gostergeler(F.d(s)))
                self._uyari[s] = ol[list(UYARILAR)].fillna(False).any(axis=1)
            except Exception:
                self._uyari[s] = pd.Series(False, index=F.d(s).index)
        return self._uyari[s]

    def liste(self, i, artik=False):
        a = self.ay[i]
        oz = {s: self.oz[s] for s in self.aday[i]}
        tab = S.gun_tablosu(oz, a)
        if tab.empty:
            return []
        if artik:
            p = a.to_period("M")
            tab = tab.drop(columns=["MOM_12_1"], errors="ignore")
            tab["ARTIK_MOM"] = [self.artik(s).get(p, np.nan) for s in tab.index]
            return list(S.puan_tablosu(tab, FAK_ARTIK).dropna(subset=["puan"]).index)
        return list(S.puan_tablosu(tab).dropna(subset=["puan"]).index)


def uyari_var(seri, a, gun=UYARI_GUN):
    s = seri[seri.index <= a]
    return bool(s.tail(gun).any())


def secim_uyari(ev, listeler, F, n=S.ILK_N):
    out = []
    for a, lst in zip(ev.ay, listeler):
        sec = []
        for s in lst:
            if len(sec) == n:
                break
            if not uyari_var(ev.uyari(s, F), a):
                sec.append(s)
        out.append(sec)
    return out


def secim_tampon(listeler, n=S.ILK_N, tampon=TAMPON):
    out, elde = [], []
    for lst in listeler:
        sira = {s: i + 1 for i, s in enumerate(lst)}
        kal = [s for s in elde if sira.get(s, 10 ** 6) <= tampon]
        for s in lst:
            if len(kal) >= n:
                break
            if s not in kal:
                kal.append(s)
        out.append(kal)
        elde = kal
    return out


def devir(secimler):
    """Ortalama aylık değişen hisse oranı."""
    d = [len(set(b) - set(a)) / max(len(b), 1) for a, b in zip(secimler[:-1], secimler[1:])]
    return float(np.mean(d)) if d else np.nan


def evren_olc(ad, xu, F):
    ev = Evren(ad, xu)
    taban_l = [ev.liste(i) for i in range(len(ev.ay))]
    sec = {"taban": [x[:S.ILK_N] for x in taban_l]}
    sec["artik"] = [ev.liste(i, artik=True)[:S.ILK_N] for i in range(len(ev.ay))]
    sec["uyari"] = secim_uyari(ev, taban_l, F)
    sec["tampon"] = secim_tampon(taban_l)
    seri = {k: aylik_portfoy(ev.ay, v, F) for k, v in sec.items()}
    z = {k: ozet(seri[k], seri["taban"]) for k in sec}
    z["devir"] = {k: devir(v) for k, v in sec.items()}
    z["son"] = {"tarih": f"{ev.ay[-1]:%Y-%m-%d}", **{k: v[-1] for k, v in sec.items()}}
    z["ayni_oran"] = {k: float(np.mean([set(a) == set(b) for a, b in zip(v, sec["taban"])])) for k, v in sec.items()}
    return z


def gecer_mi(sonuc):
    """PLAN.md madde 20: her aday için {gecti, ort_fark}; secilen = geçenlerden ortalama farkı en yüksek (yoksa None)."""
    out = {}
    for k in ADAYLAR:
        hucre = [sonuc[ev][k][dn]["fark"] for ev in ("A", "B") for dn in DON]
        dd = all(sonuc[ev][k]["dogrulama"]["ozet"]["en_buyuk_dusus"] >= sonuc[ev]["taban"]["dogrulama"]["ozet"]["en_buyuk_dusus"]
                 for ev in ("A", "B"))
        out[k] = {"gecti": bool(all(np.isfinite(h) and h >= 0 for h in hucre) and dd), "ort_fark": float(np.mean(hucre))}
    gecen = [k for k, v in out.items() if v["gecti"]]
    return out, (max(gecen, key=lambda k: out[k]["ort_fark"]) if gecen else None)


def _y(x, nd=2):
    return "—" if x is None or not np.isfinite(x) else yuzde(x, nd, isaret=True)


def rapor_yaz(sonuc, karar, secilen):
    L = ["# RAPOR_20: Sıralamayı güçlendirme, üç aday", "",
         f"Üretim: {datetime.now():%d.%m.%Y %H:%M}. Şartlar ölçümden önce yazıldı (PLAN.md Aşama 7 madde 20, commit 7edf7ad).", "",
         "Adaylar: **20a** 12 aylık momentum yerine piyasadan arındırılmış (artık) momentum; **20b** son 5 iş gününde kanıtlı "
         "uyarı (aşağı kırılım sonrası geri test, başarısız yukarı kırılım) görülen hisseyi atlamak; **20c** elde olan hisseyi "
         f"sırası {TAMPON} içinde kaldıkça tutmak. Giriş/çıkış ve maliyet RAPOR_17 ile aynı (gidiş-dönüş %0,30).", "",
         "**Geçme şartı:** iki evrende ve üç dönemde aylık fark (aday − mevcut, maliyet sonrası) ≥ 0, doğrulamada iki evrende de "
         "en büyük düşüş kötü değil.", ""]
    for ev, z in sonuc.items():
        L += [f"## {EVREN_AD[ev]}", ""]
        satir = []
        for k, ad in (("taban", "Mevcut sıralama"),) + tuple(ADAYLAR.items()):
            for dn in DON:
                o = z[k][dn]
                satir.append([ad if dn == "gelistirme" else "", DON_AD[dn], o["ay"], _y(o["ort"]),
                              "—" if not np.isfinite(o["sharpe"]) else f"{o['sharpe']:.2f}".replace(".", ","),
                              _y(o["ozet"].get("en_buyuk_dusus"), 1),
                              "" if k == "taban" else f"{_y(o['fark'])} ({_y(o['fark_alt'])} … {_y(o['fark_ust'])})",
                              f"%{z['devir'][k] * 100:.0f}" if dn == "gelistirme" else ""])
        L.append(md_tablo(satir, ["Kural", "Dönem", "Ay", "Aylık ort. (maliyet sonrası)", "Sharpe", "En büyük düşüş",
                                  "Aylık fark (%90 aralık)", "Aylık devir"]))
        L += ["", "Mevcut kuralla aynı hisseleri seçtiği ay oranı: " +
              ", ".join(f"{ADAYLAR[k]} %{z['ayni_oran'][k] * 100:.0f}" for k in ADAYLAR), ""]
    L += ["## Sonuç", ""]
    for k, ad in ADAYLAR.items():
        L.append(f"- {ad}: **{'GEÇTİ' if karar[k]['gecti'] else 'GEÇMEDİ'}** (altı hücrede ortalama fark {_y(karar[k]['ort_fark'])})")
    L += ["", (f"Seçilen: **{ADAYLAR[secilen]}**; siralama.py buna göre değişir." if secilen else
               "Hiçbir aday şartı geçmedi; sıralama değişmez."), "",
          "Üç aday aynı soruda denendi (çoklu deneme); bu yüzden şart altı hücrenin hepsini ister. Evren A bugünün büyük "
          "hisseleridir (hayatta kalma yanlılığı); Evren B bunu azaltır ama sıfırlamaz. Yatırım tavsiyesi değildir.", ""]
    RAPOR.write_text("\n".join(L), encoding="utf-8")


def main():
    hizli = "--hizli" in sys.argv
    xu = yukle(ENDEKS["BIST"])
    F = Fiyat()
    sonuc = {}
    for ev in (("A",) if hizli else ("A", "B")):
        print("Evren", ev, flush=True)
        sonuc[ev] = evren_olc(ev, xu, F)
        for k in ("taban",) + tuple(ADAYLAR):
            print(" ", k, {dn: (round(sonuc[ev][k][dn]["ort"] * 100, 2), round(sonuc[ev][k][dn]["fark"] * 100, 2),
                                round(sonuc[ev][k][dn]["ozet"]["en_buyuk_dusus"] * 100, 1)) for dn in DON}, flush=True)
    if hizli:
        return
    karar, secilen = gecer_mi(sonuc)
    JSON.write_text(json.dumps({"uretim": f"{datetime.now():%Y-%m-%d %H:%M}", "karar": karar, "secilen": secilen,
                                "evren": sonuc}, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    rapor_yaz(sonuc, karar, secilen)
    print("Karar:", karar, "Seçilen:", secilen)


if __name__ == "__main__":
    main()
