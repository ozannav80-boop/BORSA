"""Aşama 5.5: canlı karneyi her iş günü otomatik biriktirir.

Kullanım: python -m olcum.gunluk_defter            (iş günü akşamı, BIST kapanışından sonra; ~2-4 dakika)

Ne yapar:
  1. Evrendeki her sembol için güncel veriyi indirir, motor.karar()'ı çalıştırır ve tahmin_defteri.csv'ye yazar
     (aynı sembol + aynı veri günü bir kez; defter.deftere_yaz). Böylece canlı karne yalnızca panelde açılan
     hisselerle değil, bütün evrenle ve seçim yanlılığı olmadan birikir.
  2. Hisseler arası sıralamayı (siralama.py) günceller, olcum/sonuclar/siralama.json'daki "son" bölümünü yeniler ve
     her ayın son işlem gününde ilk 5'i siralama_defteri.csv'ye yazar.
  3. Vadesi dolan kayıtları puanlar ve kısa bir karne yazdırır.
Bugünün mumu henüz kesinleşmediyse (BIST 18:30 öncesi, ABD seansı sürerken) o gün atılır.

Windows Görev Zamanlayıcı ile her iş günü 19:00'da çalıştırmak için (proje klasöründe, bir kez):
  schtasks /Create /SC WEEKLY /D MON,TUE,WED,THU,FRI /ST 19:00 /TN "YatirimPaneliDefter" ^
    /TR "cmd /c cd /d \"<proje klasörü>\" && python -m olcum.gunluk_defter >> olcum\\gunluk_defter.log 2>&1"
"""
import csv
import json
import warnings
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

import defter
import motor
import siralama as S
from olcum.evren import BIST, ENDEKS, EVREN, endeks_of
from ozellikler import hazirla

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent.parent
SIRALAMA_DEFTER = KOK / "siralama_defteri.csv"
SIRALAMA_UFUK = 21     # yaklaşık bir ay (işlem günü)


def _simdi():
    return datetime.now(timezone.utc) + timedelta(hours=3)


def _indir(sembol, period="5y", interval="1d"):
    for _ in range(3):
        try:
            h = yf.Ticker(sembol).history(period=period, interval=interval, auto_adjust=True)
            h = h[h["Close"].notna()]
            if len(h):
                return h
        except Exception:
            pass
    return None


def _kesinlesmemisi_at(h, sembol, simdi):
    """Bugünün mumu henüz kapanmadıysa atar."""
    if h is None or not len(h):
        return h
    son = pd.Timestamp(h.index[-1]).date()
    if son == simdi.date():
        kapandi = (simdi.hour, simdi.minute) >= (18, 30) if sembol.endswith(".IS") else False
        if not kapandi:
            return h.iloc[:-1]
    return h


def siralama_deftere_yaz(son_gun, liste, kapanis, dosya=SIRALAMA_DEFTER):
    """Ayın son işlem günü ise ilk ILK_N'i yazar (aynı gün iki kez yazılmaz). Dönüş: yazılan satır sayısı."""
    gun = f"{son_gun:%Y-%m-%d}"
    if dosya.exists():
        eski = pd.read_csv(dosya, dtype=str, encoding="utf-8-sig")
        if (eski["veri_gunu"] == gun).any():
            return 0
    yeni = not dosya.exists()
    with open(dosya, "a", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=["veri_gunu", "sira", "sembol", "puan", "fiyat"])
        if yeni:
            w.writeheader()
        for i, (s, puan) in enumerate(liste[:S.ILK_N]):
            w.writerow({"veri_gunu": gun, "sira": i + 1, "sembol": s, "puan": round(puan, 1),
                        "fiyat": round(float(kapanis[s]), 4)})
    return min(len(liste), S.ILK_N)


def siralama_karnesi(kapanislar, endeks_c, dosya=SIRALAMA_DEFTER, ufuk=SIRALAMA_UFUK):
    """Canlı sıralama kayıtlarının ufuk gün sonraki getirisi ve XU100'e göre farkı (kapanıştan kapanışa, maliyetsiz)."""
    if not dosya.exists():
        return None
    df = pd.read_csv(dosya, dtype={"veri_gunu": str, "sembol": str}, encoding="utf-8-sig")
    fark = []
    for gun, g in df.groupby("veri_gunu"):
        t = pd.Timestamp(gun)
        if t not in endeks_c.index or endeks_c.index.get_loc(t) + ufuk >= len(endeks_c):
            continue
        i = endeks_c.index.get_loc(t)
        er = endeks_c.iloc[i + ufuk] / endeks_c.iloc[i] - 1
        r = []
        for s in g.sembol:
            c = kapanislar.get(s)
            if c is None or t not in c.index or c.index.get_loc(t) + ufuk >= len(c):
                continue
            j = c.index.get_loc(t)
            r.append(c.iloc[j + ufuk] / c.iloc[j] - 1)
        if r:
            fark.append(float(np.mean(r)) - float(er))
    return {"n": len(fark), "ort_fark": float(np.mean(fark)) if fark else None,
            "kazanan": float(np.mean(np.array(fark) > 0)) if fark else None}


def _norm(h):
    x = h.copy()
    idx = pd.DatetimeIndex(x.index)
    x.index = (idx.tz_localize(None) if idx.tz is not None else idx).normalize()
    return x[~x.index.duplicated(keep="last")]


def main():
    simdi = _simdi()
    endeksler = {k: _kesinlesmemisi_at(_indir(v, "10y"), v, simdi) for k, v in ENDEKS.items()}
    endeks_by = {v: endeksler[k] for k, v in ENDEKS.items()}
    yazilan, hata, kapanislar, ozellik = 0, [], {}, {}
    for s in EVREN:
        h = _kesinlesmemisi_at(_indir(s), s, simdi)
        if h is None or len(h) < 300:
            hata.append(s)
            continue
        e = endeks_by[endeks_of(s)]
        d60 = _indir(s, "5d", "60m")
        try:
            k = motor.karar(h, e, None, d60, sembol=s)
            r = defter.deftere_yaz(s, k, float(h["Close"].iloc[-1]))
            yazilan += r == 1
        except Exception as ex:
            hata.append(f"{s} ({ex})")
            continue
        hn = _norm(h)
        kapanislar[s] = hn["Close"]
        if s in BIST:
            try:
                ozellik[s] = hazirla(h, e, seviye=False)
            except Exception as ex:
                hata.append(f"{s} sıralama ({ex})")
    print(f"Tahmin defteri: {yazilan} yeni kayıt ({len(EVREN) - len(hata)} sembol işlendi).")
    if hata:
        print("Atlananlar:", ", ".join(hata))

    # sıralama
    if ozellik:
        son_gun = max(x.index[-1] for x in ozellik.values())
        p = S.puan_tablosu(S.gun_tablosu(ozellik, son_gun)).dropna(subset=["puan"])
        kayit = S.son_siralama_oku() or {"gecti": False, "ilk_n": S.ILK_N}
        kayit["son"] = {"tarih": f"{son_gun:%Y-%m-%d}",
                        "liste": [{"sembol": s, "puan": round(float(r.puan), 1)} for s, r in p.iterrows()]}
        S.SONUC_DOSYA.parent.mkdir(parents=True, exist_ok=True)
        S.SONUC_DOSYA.write_text(json.dumps(kayit, ensure_ascii=False, indent=1), encoding="utf-8")
        ay_sonu = son_gun.month != (son_gun + pd.offsets.BDay(1)).month   # ayın son iş günü (tatiller hariç)
        print(f"Sıralama ({son_gun:%d.%m.%Y}) ilk {S.ILK_N}: " + ", ".join(x.replace(".IS", "") for x in p.index[:S.ILK_N]))
        if ay_sonu:
            n = siralama_deftere_yaz(son_gun, list(zip(p.index, p.puan)), {s: kapanislar[s].iloc[-1] for s in p.index})
            print(f"Ay sonu: sıralama defterine {n} satır yazıldı.")

    # karne
    pz = defter.puanla({s: c for s, c in kapanislar.items()})
    for hz, z in pz.items():
        ham = f"%{z['ham_isabet'] * 100:.0f}" if z["ham_isabet"] is not None else "—"
        print(f"Karne {motor.VADE_AD[hz]}: puanlanan nihai karar {z['n']}, kural görüşü {z['ham_n']} (isabet {ham}), "
              f"bekleyen {z['bekleyen']}.")
    sk = siralama_karnesi(kapanislar, _norm(endeksler["BIST"])["Close"])
    if sk and sk["n"]:
        print(f"Sıralama karnesi: {sk['n']} ay, ilk {S.ILK_N}'in XU100'e göre ortalama farkı %{sk['ort_fark'] * 100:+.2f}, "
              f"endeksi geçtiği ay oranı %{sk['kazanan'] * 100:.0f}.")
    print("Yatırım tavsiyesi değildir.")


if __name__ == "__main__":
    main()
