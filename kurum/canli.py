"""Uygulamanın motoru beslediği yer: göreli güç puanı, piyasa genişliği ve sektör arkadaşları. Hesap ölçümdekiyle aynı koddur.

Fark: ölçümde güç, ayın en likit 100 hissesi içinde sıralandı; canlıda BIST 50 içinde sıralanır (elde o veri var).
"""
from __future__ import annotations

import pandas as pd

import siralama as S
from kurum import piyasa
from olcum.genis_evren import ozellik_hafif
from risk.sektor import sektor


def duzeltilmis(h: pd.DataFrame) -> pd.DataFrame:
    """Temettüsü düzeltilmiş fiyat ('Adj Close' oranıyla). Göreli güç sınavlarda bununla ölçüldü; ham fiyatla temettü ödeyen hisse haksız yere zayıf çıkar (TOASO 22.12.2026)."""
    if "Adj Close" not in h.columns:
        return h
    x = h[["Open", "High", "Low", "Close", "Volume"]].copy()
    x[["Open", "High", "Low", "Close"]] = x[["Open", "High", "Low", "Close"]].mul(h["Adj Close"] / h["Close"], axis=0)
    return x


def guc_puanlari(evren: dict[str, pd.DataFrame], endeks: pd.DataFrame) -> dict[str, float]:
    """{sembol: 0-100}. Ölçümdeki gibi geçen ay sonunda belirlenir, ay boyunca değişmez."""
    oz = {s: ozellik_hafif(d, endeks) for s, d in evren.items() if len(d) >= 260}
    if len(oz) < 20:
        return {}
    son = max(x.index[-1] for x in oz.values())
    onceki = son.to_period("M").start_time
    gun = max((x.index[x.index < onceki][-1] for x in oz.values() if (x.index < onceki).any()), default=None)
    if gun is None:
        return {}
    t = S.puan_tablosu(S.gun_tablosu(oz, gun)).dropna(subset=["puan"])
    return {s: float(v) for s, v in (t["puan"].rank(pct=True) * 100).items()}


def genislik(evren: dict[str, pd.DataFrame]) -> dict | None:
    return piyasa.genislik(pd.DataFrame({s: d["Close"] for s, d in evren.items()}))


SANAYI = {"Otomotiv", "Demir-çelik/Metal", "Petrol/Kimya", "Gıda/İçecek", "Çimento/İnşaat", "Cam/Seramik/Kâğıt", "Beyaz eşya/Elektronik"}


def sektor_endeksi(sembol: str) -> tuple[str, str] | None:
    """(Yahoo kodu, adı). Yahoo yalnız Banka ve Sınai endekslerinin geçmişini veriyor (22.12.2026); ötekilerde sektör arkadaşları kullanılır."""
    s = sektor(sembol)
    return ("XBANK.IS", "BIST Banka") if s == "Banka" else ("XUSIN.IS", "BIST Sınai") if s in SANAYI else None


def sektor_kapanis(sembol: str, evren: dict[str, pd.DataFrame]) -> dict[str, pd.Series]:
    sk = sektor(sembol)
    return {} if sk == "Diğer" else {s: d["Close"] for s, d in evren.items() if s != sembol and sektor(s) == sk}
