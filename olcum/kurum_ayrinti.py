"""KURUM kararının ayrıntılı karnesi: işlem ölçüleri, piyasa koşuluna göre dağılım ve eşik oynatma. Yalnız TARİF eder.

Geçme kararı kurum_testi.py'dedir ve burada DEĞİŞMEZ: eşik oynatmada daha iyi çıkan ayar motora alınmaz (sonuca bakıp ayar seçmek olur).
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from kurum import karar as KR
from kurum import teknik as T
from olcum.kurum_testi import DN, SONUC, TEMEL, Veri, hisse_isi, isler

CIKTI = SONUC.with_name("kurum_ayrinti.json")
AYAR = {"asıl": {}, "kazanç/risk en az 1,2": {"RO_MIN": 1.2}, "kazanç/risk en az 2": {"RO_MIN": 2.0}, "hacim şartı 1,0": {"HACIM_KAT": 1.0}, "hacim şartı 1,5": {"HACIM_KAT": 1.5},
        "uzama sınırı 2": {"UZAMA_ATR": 2.0}, "uzama sınırı 3": {"UZAMA_ATR": 3.0}, "en güçlü yarı": {"GUCLU": 50}, "en güçlü beşte bir": {"GUCLU": 80},
        "seviye puanı 1,0": {"EN_AZ_PUAN": 1.0}, "seviye puanı 2,5": {"EN_AZ_PUAN": 2.5}}


def _is(arg):
    ayar, a = arg
    for m in (KR, T):
        for k, v in ayar.items():
            if hasattr(m, k):
                setattr(m, k, v)
    T.SURUM = 1                                                                 # RAPOR_39 v1 seviyeleriyle ölçüldü
    if "EN_AZ_PUAN" in ayar:
        T.ESIK[1] = (0.75, ayar["EN_AZ_PUAN"], 3.0)
    return hisse_isi(a)[0]


def _ayarli(ayar, liste):
    """Her ayar için yeni işlem havuzu: önceki ayarın değerleri taşınmaz."""
    with ProcessPoolExecutor() as ex:
        return pd.DataFrame([e for q in ex.map(_is, [(ayar, a) for a in liste]) for e in q])


def egri(r: pd.Series) -> dict:
    """Haftalık getiri dizisinden özet. Risksiz faiz düşülmedi (TL faizi yüksektir, gerçek Sharpe daha düşüktür)."""
    r = r.fillna(0.0)
    e = (1 + r).cumprod()
    asagi = np.sqrt((np.minimum(r, 0) ** 2).mean())
    return dict(toplam=float(e.iloc[-1] - 1), dusus=float((e / np.maximum(e.cummax(), 1) - 1).min()), sharpe=float(r.mean() / r.std() * np.sqrt(52)) if r.std() > 0 else None,
                sortino=float(r.mean() / asagi * np.sqrt(52)) if asagi > 0 else None)


def karne(al: pd.DataFrame, xu: pd.Series) -> dict:
    """Her hafta sermayenin dörtte biri o haftanın işlemlerine eşit bölünür (işlem en çok 4 hafta sürer); işlem yoksa nakit, faizsiz."""
    k, z = al.loc[al["net"] > 0, "net"], al.loc[al["net"] <= 0, "net"]
    bas, son = al["tarih"].min(), al["tarih"].max()
    hf = al.groupby(al["tarih"].dt.to_period("W"))["net"].mean() / 4
    hf = hf.reindex(pd.period_range(bas, son, freq="W")).fillna(0.0)
    xw = xu[(xu.index >= bas) & (xu.index <= son)].resample("W").last().pct_change().dropna()
    return dict(n=len(al), isabet=float((al["net"] > 0).mean()), ort_kazanc=float(k.mean()), ort_kayip=float(z.mean()), kar_carpani=float(k.sum() / abs(z.sum())) if len(z) else None,
                beklenti=float(al["net"].mean()), beklenti_R=float(al["R"].mean()), kontrol_R=float(al["kontrol"].mean()), **egri(hf), endeks=egri(xw))


def main():
    V = Veri()
    puan = V.puanlar()
    uclu = json.loads(SONUC.read_text(encoding="utf-8"))["t2"]["gecti"]
    liste = list(isler(V, puan, uclu))
    c = V.xu["Close"]
    ust = (c > c.rolling(200).mean())
    tek = [a for a in AYAR if len(sys.argv) > 1 and sys.argv[1] in a]            # yalnız adı geçen ayarları yeniden koş
    out = json.loads(CIKTI.read_text(encoding="utf-8")) if tek else {"ayar": {}}
    for ad, ayar in ((k, v) for k, v in AYAR.items() if not tek or k in tek):
        al = _ayarli(ayar, liste)
        if ad == "asıl":
            eski = pd.read_parquet(TEMEL / "kurum_al.parquet")
            out["tekrar_ayni"] = bool(len(al) == len(eski) and np.allclose(al.sort_values(["sembol", "tarih"])["R"], eski.sort_values(["sembol", "tarih"])["R"]))
            out["donem"] = {d: karne(al[al["donem"] == d], c) for d in DN}
            al["piyasa"] = [("endeks 200 gün ortalamasının " + ("üstünde" if ust.asof(t) else "altında")) for t in al["tarih"]]
            out["piyasa"] = {k: dict(n=len(g), R=float(g["R"].mean()), kontrol=float(g["kontrol"].mean()), isabet=float((g["net"] > 0).mean())) for k, g in al.groupby("piyasa")}
            hs = al.groupby("sembol")["R"].agg(["mean", "size"])
            hs = hs[hs["size"] >= 5]
            out["hisse"] = dict(n=len(hs), arti_pay=float((hs["mean"] > 0).mean()))
        out["ayar"][ad] = {d: dict(n=int((al["donem"] == d).sum()), R=float(al.loc[al["donem"] == d, "R"].mean()), kontrol=float(al.loc[al["donem"] == d, "kontrol"].mean())) for d in DN}
        print(ad, json.dumps(out["ayar"][ad]), flush=True)
        CIKTI.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "ayar"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
