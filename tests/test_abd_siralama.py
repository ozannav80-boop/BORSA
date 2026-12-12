"""RAPOR_21: ABD sıralaması geçme şartı."""
from olcum import abd_siralama_testi as T


def _o(fx=0.01, fe=0.005, ty=0.2, iy=0.1):
    z = {"fazla_idx": fx, "fazla_ew": fe, "top": {"yillik": ty}, "idx": {"yillik": iy}}
    return {d: dict(z) for d in T.DON}


def test_gecer_mi():
    assert T.gecer_mi(_o())
    assert not T.gecer_mi(_o(fe=-0.001))                     # eşit ağırlığı geçmeli
    o = _o()
    o["son_sinav"] = dict(o["son_sinav"], fazla_idx=-0.01)    # son 12 ay da şart
    assert not T.gecer_mi(o)
    o = _o()
    o["dogrulama"] = dict(o["dogrulama"], top={"yillik": 0.05})
    assert not T.gecer_mi(o)
    o = _o()
    del o["gelistirme"]
    assert not T.gecer_mi(o)


def test_liste_tekrarsiz():
    assert len(T.SP100) == len(set(T.SP100)) and "GOOG" not in T.SP100 and len(T.SP100) >= 95
