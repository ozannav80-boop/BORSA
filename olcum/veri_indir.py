"""Test evreninin günlük ve 60 dakikalık verisini indirip olcum/onbellek/ içine kaydeder.

Kullanım: python -m olcum.veri_indir            (eksikleri indirir)
          python -m olcum.veri_indir --yenile   (hepsini yeniden indirir)
"""
import sys
import time
from pathlib import Path

import pandas as pd
import yfinance as yf

from olcum.evren import BASLANGIC, ENDEKS, EVREN

ONBELLEK = Path(__file__).resolve().parent / "onbellek"
KOLON = ["Open", "High", "Low", "Close", "Volume"]


def _dosya(sembol, aralik):
    return ONBELLEK / f"{sembol.replace('^', '_').replace('.', '_')}_{aralik}.parquet"


def _temizle(df):
    if df is None or df.empty:
        return None
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df[[k for k in KOLON if k in df.columns]].copy()
    df.index = pd.to_datetime(df.index)
    if df.index.tz is not None:
        df.index = df.index.tz_convert("Europe/Istanbul").tz_localize(None)
    df = df[~df.index.duplicated(keep="last")].sort_index()
    return df.dropna(subset=["Close"])


def indir(sembol, aralik="1d", yenile=False):
    f = _dosya(sembol, aralik)
    if f.exists() and not yenile:
        return pd.read_parquet(f)
    for deneme in range(3):
        try:
            t = yf.Ticker(sembol)
            if aralik == "1d":
                df = t.history(start=BASLANGIC, auto_adjust=True)
            else:
                df = t.history(period="730d", interval=aralik, auto_adjust=True)
            df = _temizle(df)
            if df is not None and len(df):
                ONBELLEK.mkdir(parents=True, exist_ok=True)
                df.to_parquet(f)
                return df
        except Exception as e:  # ağ hatası: tekrar dene
            print(f"  {sembol} {aralik} hata: {e}")
        time.sleep(2 * (deneme + 1))
    return None


def yukle(sembol, aralik="1d"):
    """Önbellekten okur (yoksa indirir). Günlük veride saat bilgisi atılır."""
    df = indir(sembol, aralik)
    if df is not None and aralik == "1d":
        df = df.copy()
        df.index = df.index.normalize()
    return df


def main():
    yenile = "--yenile" in sys.argv
    hepsi = EVREN + list(ENDEKS.values())
    for i, s in enumerate(hepsi, 1):
        g = indir(s, "1d", yenile)
        h = indir(s, "60m", yenile) if s in EVREN else None
        print(f"[{i}/{len(hepsi)}] {s}: günlük {0 if g is None else len(g)}, 60dk {0 if h is None else len(h)}")


if __name__ == "__main__":
    main()
