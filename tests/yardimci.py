"""Testler ve ölçüm betikleri için ortak yardımcılar (pytest'e bağımlı değildir)."""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

KOK = Path(__file__).resolve().parent.parent


def sabit_ohlcv(n=600, seed=0, baslangic="2022-01-03"):
    """Rastgele ama her seferinde aynı (seed sabit) günlük OHLCV tablosu. Ağ gerektirmez."""
    rng = np.random.default_rng(seed)
    getiri = rng.normal(0.0004, 0.02, n)
    kapanis = 100 * np.exp(np.cumsum(getiri))
    acilis = kapanis * np.exp(rng.normal(0, 0.005, n))
    ust = np.maximum(acilis, kapanis) * (1 + np.abs(rng.normal(0, 0.01, n)))
    alt = np.minimum(acilis, kapanis) * (1 - np.abs(rng.normal(0, 0.01, n)))
    hacim = rng.integers(100_000, 2_000_000, n).astype(float)
    idx = pd.bdate_range(baslangic, periods=n, name="Date")
    return pd.DataFrame({"Open": acilis, "High": ust, "Low": alt, "Close": kapanis, "Volume": hacim}, index=idx)


def eski_modul(dosya, ad):
    """eski/ klasöründeki dokunulmamış kopyayı ayrı bir modül olarak yükler."""
    if ad in sys.modules:
        return sys.modules[ad]
    spec = importlib.util.spec_from_file_location(ad, KOK / "eski" / dosya)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[ad] = mod
    spec.loader.exec_module(mod)
    return mod
