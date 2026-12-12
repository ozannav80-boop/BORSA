"""Piyasa yapıcı (büyük oyuncu) izi: geçmişte bu hissede hacim ve fiyatla ne yapılmış?

Kimin alıp sattığı (aracı kurum dağılımı, AKD) ücretsiz veride yok. Bu yüzden büyük oyuncunun izi
fiyat ve hacimden tahmin edilir. Dört olay türü aranır:

  toplama    Sessiz toplama: hacim normalin 2 katından fazla, fiyat neredeyse yerinde, gün yüksek kapanmış.
             Biri satılanların hepsini fiyatı kaçırmadan topluyor olabilir.
  kirilim    Hacimli kırılım: kapanış son 20 günün zirvesinin üstünde ve hacim 2 katın üstünde.
  dagitim    Mal boşaltma: sert düşüş (1 günlük ortalama oynaklıktan fazla) ve hacim 2 katın üstünde,
             ya da son 20 günün dibi hacimle kırılmış.
  silkeleme  Stop avı: gün içinde son 20 günün dibi belirgin biçimde kırılmış ama kapanış yeniden dibin üstünde,
             hacim normalin 1,5 katından fazla. Küçük yatırımcının zarar kes emirleri tetiklenip mal toplanmış olabilir.

Her olay türü için geçmişte ne olduğu ölçülür: sonraki 5/10/20 günün getirisi, yükselme oranı ve
"herhangi bir gün"le karşılaştırma. Olay tespiti geleceği görmez (sadece o güne kadarki veri);
sonuç ölçümü elbette olaydan sonraki günlere bakar.
"""
import math

import numpy as np
import pandas as pd

TURLER = {
    "toplama": dict(ad="Sessiz toplama", isaret="T", yon=+1,
                    ne="Hacim normalin 2 katından fazla ama fiyat neredeyse yerinde kaldı ve gün yüksek kapandı. "
                       "Biri satılanların hepsini fiyatı kaçırmadan topluyor olabilir."),
    "kirilim": dict(ad="Hacimli kırılım", isaret="K", yon=+1,
                    ne="Fiyat son 1 ayın zirvesini normalin 2 katı hacimle aştı. Büyük alıcı girişi işareti."),
    "dagitim": dict(ad="Mal boşaltma", isaret="D", yon=-1,
                    ne="Fiyat sert düştü ya da son 1 ayın dibini kırdı ve hacim normalin 2 katını geçti. "
                       "Büyük oyuncu çıkıyor olabilir."),
    "silkeleme": dict(ad="Silkeleme (stop avı)", isaret="S", yon=+1,
                      ne="Fiyat gün içinde son 1 ayın dibinin altına sarktı ama günü yeniden dibin üstünde kapattı. "
                         "Zarar kes emirleri tetiklenip ucuzdan mal toplanmış olabilir."),
}
UFUKLAR = (5, 10, 20)


def _atr(d, n=14):
    c = d["Close"]
    tr = pd.concat([d["High"] - d["Low"], (d["High"] - c.shift()).abs(), (d["Low"] - c.shift()).abs()], axis=1).max(axis=1)
    return tr.rolling(n).mean()


def olay_maskeleri(d):
    """{tür: bool Series}. Her gün yalnızca o güne kadarki veriyle değerlendirilir."""
    c, h, l_, v = d["Close"], d["High"], d["Low"], d["Volume"].astype(float)
    hacim_ort = v.shift(1).rolling(20).median()
    vr = v / hacim_ort.replace(0, np.nan)
    a = _atr(d).shift(1)
    ret = c.diff()
    zirve20 = h.shift(1).rolling(20).max()
    dip20 = l_.shift(1).rolling(20).min()
    orta = (h + l_) / 2
    m = {
        "toplama": (vr >= 2) & (ret.abs() <= 0.5 * a) & (c >= orta),
        "kirilim": (vr >= 2) & (c > zirve20),
        "dagitim": (vr >= 2) & ((ret <= -a) | (c < dip20)),
        "silkeleme": (vr >= 1.5) & (l_ < dip20 - 0.2 * a) & (c > dip20),
    }
    gecerli = (v > 0) & hacim_ort.notna() & a.notna()
    return {k: (x & gecerli).fillna(False) for k, x in m.items()}


def _seyrelt(maske, ara=10):
    """Aynı türden olaylar `ara` iş günü içinde tekrarlanırsa ilki sayılır (aynı hikâye iki kez sayılmasın)."""
    secili, son = [], -10 ** 9
    for i, var in enumerate(maske.values):
        if var and i - son >= ara:
            secili.append(i)
            son = i
    out = pd.Series(False, index=maske.index)
    out.iloc[secili] = True
    return out


def ileri_getiriler(c, h=None):
    """{ufuk: sonraki ufuk günün getirisi}, ve sonraki 20 günün en yüksek/en düşük noktası."""
    out = {u: c.shift(-u) / c - 1 for u in UFUKLAR}
    if h is not None:
        out["en_yuksek20"] = h[::-1].rolling(20, min_periods=20).max()[::-1].shift(-1) / c - 1
    return out


def olay_istatistigi(d, bakis_gun=2500):
    """Her tür için geçmiş sonuç. Dönüş: {tür: {n, ufuk: {ort, yukselme, taban_ort, taban_yukselme}, en_yuksek20, son_olaylar}}."""
    x = d.tail(bakis_gun + 260)
    maske = {k: _seyrelt(v) for k, v in olay_maskeleri(x).items()}
    c = x["Close"]
    ileri = ileri_getiriler(c, x["High"])
    alt = x.index[-min(bakis_gun, len(x)):][0]
    out = {}
    for tur, mk in maske.items():
        mk = mk[mk.index >= alt]
        tarihler = list(mk[mk].index)
        st = {"n": 0, "tarihler": tarihler}
        for u in UFUKLAR:
            r = ileri[u].reindex(tarihler).dropna()
            taban = ileri[u][ileri[u].index >= alt].dropna()
            st[u] = {"n": len(r), "ort": float(r.mean()) if len(r) else None,
                     "yukselme": float((r > 0).mean()) if len(r) else None,
                     "taban_ort": float(taban.mean()) if len(taban) else None,
                     "taban_yukselme": float((taban > 0).mean()) if len(taban) else None}
        ey = ileri["en_yuksek20"].reindex(tarihler).dropna()
        st["en_yuksek20"] = float(ey.median()) if len(ey) else None
        st["n"] = st[10]["n"]
        son = []
        for t in tarihler[-5:]:
            r10 = ileri[10].get(t)
            son.append({"tarih": t, "fiyat": float(c.loc[t]),
                        "sonuc10": None if r10 is None or not math.isfinite(r10) else float(r10)})
        st["son_olaylar"] = son
        out[tur] = st
    return out


def bugun(d):
    """Son günde (ve son 3 günde) hangi olaylar oluştu; oluşmak üzere olan koşul var mı?
    Dönüş: {bugun: [tür], son3: [(tür, tarih)], yaklasan: [metin]}."""
    m = olay_maskeleri(d.tail(300))
    bug = [k for k, s in m.items() if bool(s.iloc[-1])]
    son3 = [(k, t) for k, s in m.items() for t in s.tail(3)[s.tail(3)].index]
    yak = []
    x = d.tail(300)
    c, h, l_, v = x["Close"], x["High"], x["Low"], x["Volume"].astype(float)
    if v.iloc[-1] > 0 and len(x) > 270:
        vr = float(v.iloc[-1] / v.shift(1).rolling(20).median().iloc[-1])
        genislik = (h.rolling(20).max() - l_.rolling(20).min()) / c
        sikisma = float(genislik.iloc[-1]) <= float(genislik.tail(250).quantile(0.25))
        if sikisma:
            yak.append("Fiyat son 1 ayda dar bir aralığa sıkıştı (son 1 yılın en dar dönemlerinden). Büyük oyuncular "
                       "çoğu zaman böyle sessiz dönemlerde mal toplar ya da boşaltır; ardından sert bir hareket gelir.")
        if 1.4 <= vr < 2:
            yak.append(f"Son gün hacim normalin {vr:.1f} katı: olağandışı ilgi başlıyor ama henüz eşik (2 kat) aşılmadı.")
        zirve, dip = float(h.shift(1).rolling(20).max().iloc[-1]), float(l_.shift(1).rolling(20).min().iloc[-1])
        a = float(_atr(x).iloc[-1])
        if 0 < zirve - float(c.iloc[-1]) <= 0.5 * a:
            yak.append(f"Fiyat son 1 ayın zirvesine ({zirve:,.2f}) çok yakın: hacimli bir kapanışla aşılırsa 'hacimli kırılım' oluşur.")
        if 0 < float(c.iloc[-1]) - dip <= 0.5 * a:
            yak.append(f"Fiyat son 1 ayın dibine ({dip:,.2f}) çok yakın: bu seviye altında silkeleme ya da hacimli kırılma görülebilir.")
    return {"bugun": bug, "son3": son3, "yaklasan": yak}


def _y(x):
    return "—" if x is None or not math.isfinite(x) else f"{'+' if x >= 0 else '-'}%{abs(x) * 100:.1f}"


def tur_ozeti(tur, st, kod=""):
    """Bir olay türünün geçmişini tek, sade cümleyle anlatır."""
    t = TURLER[tur]
    s10 = st[10]
    if not st["n"]:
        return f"{t['ad']}: son yıllarda {kod} için bu iz görülmedi."
    cumle = (f"{t['ad']}: son {len(st['tarihler'])} olayda, sonraki 10 iş gününde fiyat %{s10['yukselme'] * 100:.0f} oranında yükselmiş, "
             f"ortalama sonuç {_y(s10['ort'])} (herhangi bir günde alsaydın: yükselme %{s10['taban_yukselme'] * 100:.0f}, ortalama "
             f"{_y(s10['taban_ort'])}).")
    if st.get("en_yuksek20") is not None:
        cumle += f" Sonraki 20 günde fiyat tipik olarak {_y(st['en_yuksek20'])} seviyesine kadar uzanmış."
    if st["n"] < 8:
        cumle += " Olay sayısı az; sonuca az güven."
    return cumle


def uyarilar(d, istatistik, kod=""):
    """Ekranda gösterilecek uyarılar: [{seviye: 'olumlu'|'olumsuz'|'bilgi', metin}]."""
    b = bugun(d)
    out = []
    goruldu = set()
    for tur, t in b["son3"]:
        if tur in goruldu:
            continue
        goruldu.add(tur)
        st = istatistik.get(tur) or {}
        s10 = (st.get(10) or {})
        gun = "bugün" if t == d.index[-1] else f"{t:%d.%m}"
        metin = f"{TURLER[tur]['ad']} izi ({gun}). {TURLER[tur]['ne']}"
        if st.get("n"):
            metin += (f" Geçmişte {kod} için bu iz {st['n']} kez görüldü; sonraki 10 günde ortalama {_y(s10.get('ort'))}, "
                      f"yükselme oranı %{(s10.get('yukselme') or 0) * 100:.0f}.")
            if st["n"] >= 8 and s10.get("ort") is not None and s10.get("taban_ort") is not None:
                fark = s10["ort"] - s10["taban_ort"]
                if abs(fark) < 0.005:
                    metin += " Bu hissede bu izin sonrası normal günlerden pek farklı olmamış."
        out.append({"seviye": "olumlu" if TURLER[tur]["yon"] > 0 else "olumsuz", "tur": tur, "metin": metin})
    for y in b["yaklasan"]:
        out.append({"seviye": "bilgi", "tur": None, "metin": y})
    return out
