"""Üçlü bariyer etiketi ve ileri getiriler (PLAN.md 33). YALNIZ ölçümde kullanılır: gelecekteki fiyatlara bakar.

E = t+1 açılış, S = yapısal stop (son 10 gün dibi − 0,5 ATR), R = E − S, U = E + R, ufuk 10 işlem günü.
"""
import numpy as np
import pandas as pd

from olcum.h_kurallar import yapisal_stop
from olcum.maliyet import KOMISYON, alis_fiyati, satis_fiyati

UFUK = 10


def etiketle(x, ufuk=UFUK):
    """Dönüş: DataFrame(index = x.index): SINIF (1 üst / -1 alt / 0 süre), Y (üst önce), NET_R, NET (maliyet sonrası),
    BAR_FAZLA (bariyer işleminin XU100'e göre fazla getirisi), GUN, FAZLA10, FAZLA5 (t+1 açılıştan, maliyetsiz),
    HAM5 (t kapanışından 5 gün sonrası kapanışa), GECERLI."""
    o, h, l, c = (x[k].to_numpy(float) for k in ("Open", "High", "Low", "Close"))
    k_ = x["CARPAN"].to_numpy(float)
    xo, xc = x["XU_ACILIS"].to_numpy(float), x["XU_KAPANIS"].to_numpy(float)
    sup = x["SUPHELI"].to_numpy(bool)
    S = yapisal_stop(x).to_numpy(float)
    N = len(x)
    sinif = np.full(N, np.nan)
    net_r, net = np.full(N, np.nan), np.full(N, np.nan)
    f10, f5, h5 = np.full(N, np.nan), np.full(N, np.nan), np.full(N, np.nan)
    bar_f, gun = np.full(N, np.nan), np.full(N, np.nan)
    supk = np.concatenate([[0], np.cumsum(sup.astype(int))])
    for t in range(N - ufuk - 1):
        if supk[t + ufuk + 1] - supk[t] > 0:
            continue
        g = t + 1
        E, s = o[g], S[t]
        if not (np.isfinite(E) and np.isfinite(s)) or E <= s:
            continue
        U = E + (E - s)
        sn, cik, j_c = 0, None, t + ufuk
        for j in range(g, t + ufuk + 1):
            if (j > g and o[j] <= s) or l[j] <= s:
                sn, cik, j_c = -1, (o[j] if j > g and o[j] <= s else s), j
                break
            if (j > g and o[j] >= U) or h[j] >= U:
                sn, cik, j_c = 1, (o[j] if j > g and o[j] >= U else U), j
                break
        if cik is None:
            cik = c[t + ufuk]
        al = float(alis_fiyati(E, k_[g]))
        sat = float(satis_fiyati(cik, k_[j_c]))
        n_ = sat * (1 - KOMISYON) / (al * (1 + KOMISYON)) - 1
        risk = (al - s) / al
        sinif[t], net[t] = sn, n_
        net_r[t] = n_ / risk if risk > 0 else np.nan
        bar_f[t] = n_ - (xc[j_c] / xo[g] - 1)
        gun[t] = j_c - t
        f10[t] = (c[t + ufuk] / E - 1) - (xc[t + ufuk] / xo[g] - 1)
        f5[t] = (c[t + 5] / E - 1) - (xc[t + 5] / xo[g] - 1)
        h5[t] = c[t + 5] / c[t] - 1
    return pd.DataFrame({"SINIF": sinif, "Y": (sinif == 1).astype(float), "NET_R": net_r, "NET": net, "FAZLA10": f10,
                         "FAZLA5": f5, "HAM5": h5, "BAR_FAZLA": bar_f, "GUN": gun,
                         "GECERLI": np.isfinite(sinif)}, index=x.index)
