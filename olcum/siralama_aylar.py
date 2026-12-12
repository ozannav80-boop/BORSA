"""Sıralamanın son aylarda ne seçtiği ve ne yaptığı: panelde "tutuyor mu?" sorusunun görünen cevabı.

Kullanım: python -m olcum.siralama_aylar      (önbellekteki veriyle siralama.json'a "aylar" yazar)
Akşam defteri (olcum/gunluk_defter.py) her iş günü aynı fonksiyonla günceller; süren ayın sonucu her akşam yenilenir.

Her tamamlanmış ay sonu için: o günün ilk 5'i, ertesi açılıştan bir sonraki ay sonunun ertesi açılışına kadar getiri
(süren ayda son kapanışa kadar), aynı penceredeki XU100 ve fark. Maliyetsiz. Son 12 ay RAPOR_5'in "son sınav" dönemiyle
çakışır; canlı kayıt değildir, geçmiş testin aylık dökümüdür. Canlı kayıt olcum/siralama_defteri.csv'dedir.
"""
import json

import numpy as np
import pandas as pd

import siralama as S

AY_SAYISI = 12


def ay_sonu_mu(t):
    """t, ayın son iş günü mü (hafta içi takvimine göre; resmi tatiller hesaba katılmaz)."""
    t = pd.Timestamp(t)
    return (t + pd.offsets.BDay(1)).month != t.month


def tamamlanan_ay_sonlari(takvim):
    """Takvimdeki ay sonları; son ay tamamlanmamışsa (son gün ayın son iş günü değilse) o ay atılır."""
    ay = S.ay_sonlari(takvim)
    if len(ay) and not ay_sonu_mu(ay[-1]):
        ay = ay[:-1]
    return ay


def _getiri(x, a, b):
    """a gününden sonraki ilk açılıştan, b gününden sonraki ilk açılışa (b None ise son kapanışa). Yoksa None."""
    o = x["Open"]
    gir = o[o.index > a]
    if gir.empty or (gir.index[0] - a).days > 7:
        return None, None
    if b is None:
        return float(x["Close"].iloc[-1] / gir.iloc[0] - 1), x.index[-1]
    cik = o[o.index > b]
    if cik.empty:
        return float(x["Close"].iloc[-1] / gir.iloc[0] - 1), x.index[-1]
    return float(cik.iloc[0] / gir.iloc[0] - 1), cik.index[0]


def aylar_tablosu(oz, endeks, n=AY_SAYISI, ilk_n=S.ILK_N):
    """oz: {sembol: OHLC + sıralama özellikleri}; endeks: XU100 OHLC. Dönüş: eskiden yeniye
    [{secim_gunu, secim, hisse: {sembol: getiri}, getiri, endeks, fark, tamam, son_gun}] (son n+1 seçim; sonuncusu süren ay)."""
    ay = tamamlanan_ay_sonlari(pd.DatetimeIndex(endeks.index))
    ay = ay[-(n + 1):]
    out = []
    for i, a in enumerate(ay):
        b = ay[i + 1] if i + 1 < len(ay) else None
        sec = list(S.puan_tablosu(S.gun_tablosu(oz, a)).dropna(subset=["puan"]).index[:ilk_n])
        h = {}
        for s in sec:
            r, _ = _getiri(oz[s], a, b)
            if r is not None and np.isfinite(r):
                h[s] = r
        e, son = _getiri(endeks, a, b)
        g = float(np.mean(list(h.values()))) if h else None
        out.append({"secim_gunu": f"{a:%Y-%m-%d}", "secim": [s.replace(".IS", "") for s in sec],
                    "hisse": {s.replace(".IS", ""): round(v, 5) for s, v in h.items()},
                    "getiri": g, "endeks": e, "fark": (g - e) if g is not None and e is not None else None,
                    "tamam": b is not None, "son_gun": f"{son:%Y-%m-%d}" if son is not None else None})
    return out


def ozet(aylar):
    """Tamamlanan aylar için: n, ortalama fark, endeksi geçtiği ay sayısı."""
    f = [z["fark"] for z in aylar if z["tamam"] and z["fark"] is not None]
    return {"n": len(f), "ort_fark": float(np.mean(f)) if f else None, "gecen": int(sum(x > 0 for x in f))}


def yaz(aylar, dosya=S.SONUC_DOSYA):
    kayit = S.son_siralama_oku(dosya) or {"gecti": False, "ilk_n": S.ILK_N}
    kayit["aylar"] = aylar
    dosya.parent.mkdir(parents=True, exist_ok=True)
    dosya.write_text(json.dumps(kayit, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    from olcum.evren import BIST, ENDEKS
    from olcum.siralama_testi import ozellik_oku
    from olcum.veri_indir import yukle
    oz = {s: ozellik_oku(s) for s in BIST}
    aylar = aylar_tablosu(oz, yukle(ENDEKS["BIST"]))
    yaz(aylar)
    for z in aylar:
        print(z["secim_gunu"], ",".join(z["secim"]), None if z["fark"] is None else round(z["fark"] * 100, 2), z["tamam"])
    print(ozet(aylar))


if __name__ == "__main__":
    main()
