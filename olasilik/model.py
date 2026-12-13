"""Lojistik + izotonik kalibrasyon + kantil regresyon (PLAN.md 33). Modeller JSON'a yazılır (pickle yok).

Ön işlem (yalnız eğitim verisinden): %1 / %99 kırpma, medyanla doldurma, standartlaştırma.
Lojistik: L2, C = 0,1 sabit. İzotonik: kalibrasyon yılında. Kantil: QuantileRegressor(alpha = 0,0001, highs).
"""
import json
from pathlib import Path

import numpy as np

C_SABIT = 0.1
KANTIL_ALPHA = 1e-4
KANTILLER = (0.1, 0.5, 0.9)
KANTIL_MAKS = 20000
COZUCU = "highs-ipm"   # HiGHS iç nokta: "highs" ile aynı doğrusal program, aynı çözüm, ~3 kat hızlı
MODEL_DOSYA = Path(__file__).resolve().parent / "model.json"


class OnIslem:
    def fit(self, X):
        self.alt = np.nanquantile(X, 0.01, axis=0)
        self.ust = np.nanquantile(X, 0.99, axis=0)
        Xk = np.clip(X, self.alt, self.ust)
        self.med = np.nanmedian(Xk, axis=0)
        self.med = np.where(np.isfinite(self.med), self.med, 0.0)
        Xk = np.where(np.isfinite(Xk), Xk, self.med)
        self.ort, self.ss = Xk.mean(axis=0), Xk.std(axis=0)
        self.ss = np.where(self.ss > 0, self.ss, 1.0)
        return self

    def donustur(self, X):
        Xk = np.clip(np.asarray(X, float), self.alt, self.ust)
        Xk = np.where(np.isfinite(Xk), Xk, self.med)
        return (Xk - self.ort) / self.ss

    def sozluk(self):
        return {k: getattr(self, k).tolist() for k in ("alt", "ust", "med", "ort", "ss")}

    @classmethod
    def yukle(cls, s):
        o = cls()
        for k, v in s.items():
            setattr(o, k, np.asarray(v, float))
        return o


class Izotonik:
    """Basamaklı izotonik eşleme (x eşikleri, y değerleri); arada doğrusal ara değer, dışında uç değer."""

    def fit(self, p, y):
        from sklearn.isotonic import IsotonicRegression
        m = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0).fit(p, y)
        self.x, self.y = np.asarray(m.X_thresholds_, float), np.asarray(m.y_thresholds_, float)
        return self

    def uygula(self, p):
        return np.interp(np.asarray(p, float), self.x, self.y)


class OlasilikModeli:
    def __init__(self, ozellikler):
        self.ozellikler = list(ozellikler)

    def egit(self, X, y, Xk=None, yk=None):
        from sklearn.linear_model import LogisticRegression
        self.on = OnIslem().fit(X)
        m = LogisticRegression(C=C_SABIT, max_iter=3000).fit(self.on.donustur(X), y)
        self.w, self.b = m.coef_[0].astype(float), float(m.intercept_[0])
        self.taban = float(np.mean(y))
        self.iz, self.esik = None, None
        if Xk is not None and len(Xk) >= 200:
            pk = self.ham(Xk)
            self.iz = Izotonik().fit(pk, yk)
            self.esik = float(np.quantile(self.iz.uygula(pk), 0.90))
        return self

    def ham(self, X):
        z = self.on.donustur(X) @ self.w + self.b
        return 1 / (1 + np.exp(-z))

    def olasilik(self, X):
        p = self.ham(X)
        return self.iz.uygula(p) if self.iz is not None else p

    def katkilar(self, x_satir):
        """Tek örnek için özellik katkıları (standartlaştırılmış değer × katsayı), büyükten küçüğe."""
        z = self.on.donustur(np.asarray(x_satir, float)[None, :])[0] * self.w
        return sorted(zip(self.ozellikler, z.tolist()), key=lambda a: -abs(a[1]))

    def sozluk(self):
        return {"ozellikler": self.ozellikler, "on": self.on.sozluk(), "w": self.w.tolist(), "b": self.b,
                "taban": self.taban, "esik": self.esik,
                "iz": None if self.iz is None else {"x": self.iz.x.tolist(), "y": self.iz.y.tolist()}}

    @classmethod
    def yukle(cls, s):
        m = cls(s["ozellikler"])
        m.on = OnIslem.yukle(s["on"])
        m.w, m.b, m.taban, m.esik = np.asarray(s["w"], float), float(s["b"]), float(s["taban"]), s.get("esik")
        m.iz = None
        if s.get("iz"):
            m.iz = Izotonik()
            m.iz.x, m.iz.y = np.asarray(s["iz"]["x"], float), np.asarray(s["iz"]["y"], float)
        return m


class KantilModeli:
    """Her kantil için ayrı doğrusal kantil regresyonu; tahminler sıralı tutulur (q10 ≤ q50 ≤ q90)."""

    def __init__(self, ozellikler, kantiller=KANTILLER):
        self.ozellikler, self.kantiller = list(ozellikler), tuple(kantiller)

    def egit(self, X, y, tohum=0):
        from sklearn.linear_model import QuantileRegressor
        m = np.isfinite(y)
        X, y = X[m], y[m]
        if len(y) > KANTIL_MAKS:
            sec = np.random.default_rng(tohum).choice(len(y), KANTIL_MAKS, replace=False)
            X, y = X[sec], y[sec]
        self.on = OnIslem().fit(X)
        Z = self.on.donustur(X)
        self.katsayi = {}
        for q in self.kantiller:
            r = QuantileRegressor(quantile=q, alpha=KANTIL_ALPHA, solver=COZUCU).fit(Z, y)
            self.katsayi[q] = (r.coef_.astype(float), float(r.intercept_))
        self.sabit = {q: float(np.quantile(y, q)) for q in self.kantiller}
        return self

    def tahmin(self, X):
        Z = self.on.donustur(X)
        out = np.column_stack([Z @ self.katsayi[q][0] + self.katsayi[q][1] for q in self.kantiller])
        return np.sort(out, axis=1)

    def sozluk(self):
        return {"ozellikler": self.ozellikler, "on": self.on.sozluk(), "sabit": {str(q): v for q, v in self.sabit.items()},
                "katsayi": {str(q): [w.tolist(), b] for q, (w, b) in self.katsayi.items()}}

    @classmethod
    def yukle(cls, s):
        qs = tuple(float(q) for q in s["katsayi"])
        m = cls(s["ozellikler"], qs)
        m.on = OnIslem.yukle(s["on"])
        m.katsayi = {float(q): (np.asarray(w, float), float(b)) for q, (w, b) in s["katsayi"].items()}
        m.sabit = {float(q): v for q, v in s["sabit"].items()}
        return m


def pinball(y, tahmin, kantiller=KANTILLER):
    y = np.asarray(y, float)[:, None]
    q = np.asarray(kantiller)[None, :]
    e = y - tahmin
    return float(np.mean(np.maximum(q * e, (q - 1) * e)))


def kaydet(icerik, dosya=MODEL_DOSYA):
    Path(dosya).write_text(json.dumps(icerik, ensure_ascii=False), encoding="utf-8")


def yukle(dosya=MODEL_DOSYA):
    try:
        s = json.loads(Path(dosya).read_text(encoding="utf-8"))
    except Exception:
        return None
    out = dict(s)
    out["olasilik"] = OlasilikModeli.yukle(s["olasilik"]) if s.get("olasilik") else None
    out["kantil"] = {k: KantilModeli.yukle(v) for k, v in (s.get("kantil") or {}).items()}
    return out
