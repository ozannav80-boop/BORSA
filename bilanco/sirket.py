"""Bir şirketin bütün temel okuması tek nesnede: tablo, ölçüler, çarpanlar, karşılaştırma, karne, usta listeleri. Ekran yalnız bunu okur."""
from __future__ import annotations

import pandas as pd

from bilanco import abd, banka_oran, evren, gecmis, karne as K, olcu, tablo, usta
from bilanco.tablo import SANAYI


def tablo_al(sembol: str) -> dict | None:
    """Derin tablo: BIST'te 20 çeyrek + 10 yıl, ABD'de kaynağın verdiği yıllar."""
    if sembol.endswith(".IS"):
        kay = evren.oku()["sirket"].get(sembol) or {}
        try:
            return tablo.hazirla(tablo.cek(sembol, tablo.derin(20, 10), tur=kay.get("tur")))
        except Exception:                                                         # kaynak yanıt vermiyor: büyük şirketlerin kayıtlı tablosu (daha az dönemle) kullanılır
            y = evren.yedek(sembol)
            if y is None:
                raise
            return y
    return abd.cek(sembol)


def kur(sembol: str, t: dict, fiyat: float, gunluk: pd.Series | None = None, temettu: pd.Series | None = None) -> dict:
    """gunluk: bölünmeye göre düzeltilmiş, temettüsü düşülmemiş kapanışlar."""
    bi = sembol.endswith(".IS")
    kay = (evren.oku() if bi else abd.oku())["sirket"]
    e = kay.get(sembol) or {}
    o = olcu.hesapla(t)
    o["azinlik"] = {**t["donem"][t["son"]], **t.get("guncel", {})}.get("azinlik")
    if bi:
        o.update(banka_oran.al(sembol))
        kol, para = evren.kol(sembol), "TL"
        yahoo = e.get("piyasa") * fiyat / e["fiyat"] if e.get("piyasa") and e.get("fiyat") else None
        piyasa = evren.piyasa_degeri(o, fiyat, yahoo)
    else:
        kol, para = t.get("kol"), "$"
        piyasa = t["piyasa"] * fiyat / t["fiyat"] if t.get("piyasa") and t.get("fiyat") else None
        if t["para"] != t["fiyat_para"]:
            piyasa, para = None, t["para"]
    sermaye = piyasa / fiyat if piyasa and fiyat else None                           # pay sayısı (nominali 1 TL olmayan şirkette de doğru)
    c = olcu.carpan(o, piyasa)
    ek = dict(para=para)
    if t.get("cb") is not None:
        ek["buyume_donemi"] = "Son çeyrekte, geçen yılın aynı çeyreğine göre"
    cg = None
    if gunluk is not None and len(gunluk) and sermaye:
        cg = gecmis.carpan_gecmisi(t, gunluk, sermaye)
        ek["fk_gecmis"], ek["alikonan"] = gecmis.orta(cg["fk"]), gecmis.alikonan(t, gunluk, sermaye)
    tv = None
    if temettu is not None and fiyat:
        m = temettu.copy()
        m.index = pd.DatetimeIndex(m.index).tz_localize(None)
        tv = float(m[m.index > pd.Timestamp.now() - pd.DateOffset(years=1)].sum()) / fiyat
    c["temettu_verimi"] = tv if tv is not None else t.get("temettu_verimi")
    ek["temettu_verimi"] = c["temettu_verimi"]
    hep = K.bist() if bi else {k: K.carpanli(v) for k, v in kay.items()}
    x = K.baglam(sembol, {**o, "sektor": e.get("sektor") or t.get("sektor")}, c, hep, bi, kol, **ek)
    hb = (lambda k: o[k] / sermaye if sermaye and o.get(k) is not None else None)
    gs = (22.5 * hb("net") * hb("ozkaynak")) ** .5 if (hb("net") or 0) > 0 and (hb("ozkaynak") or 0) > 0 else None
    return dict(sembol=sembol, bist=bi, fiyat=fiyat, para=para, t=t, o=o, c=c, x=x, kol=kol, sermaye=sermaye, hbk=hb("net"), hbd=hb("ozkaynak"), graham=gs, karne=K.karne(sembol, o, c, x), dikkat=K.dikkat(sembol, o, c, x), ustalar=usta.hepsi(o, c, x), okuma=K.okuma(t, o, x), notlar=K.notlar(t, o), gecmis=cg,
                tur=usta.lynch_turu(o, c, x) if o["tur"] == SANAYI else None, evren_tarihi=(evren.oku() if bi else abd.oku())["cekim"])
