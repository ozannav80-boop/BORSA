"""Temel veri dosyaları herkese açık depoya gitmeden önce denetlenir: yalnız bilinen alanlar, yalnız borsa sembolleri. Kişisel bir alan (adet, maliyet...) girerse akşam gönderimi durur.

olcu.py'ye yeni bir ölçü eklenirse adı buraya da yazılır; tests/test_aksam_gorevi.py gerçek dosyaları da sınar, unutulursa test kalır.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from bilanco import banka_oran, tablo

DOSYALAR = ("temel_evren.json", "temel_evren_abd.json", "temel_sektor.json", "temel_tablo.json", "tufe.json", "banka_oran.json", "holding_nad.json", "takvim.json")          # olcum/sonuclar içinde
_BIST, _ABD, _AY = re.compile(r"[A-Z0-9]{2,8}\.IS"), re.compile(r"[A-Z]{1,5}(-[A-Z])?"), re.compile(r"\d{4}-\d{2}")
METIN = {"tur", "ad", "sektor", "kol", "kaynak", "ceyrek"}
YILLIK = {"roe_yillar", "net_yillar", "brut_marj_yillar", "fvok_marj_yillar", "serbest_yillar"}
SAYI = set("""aktif aktif_karlilik alacak_buyume amortisman arge_pay asit azinlik borc borc_ozkaynak brut brut_marj capex cari dovizli endeksli faaliyet_kar_buyume faaliyet_payi faiz_karsilama faiz_marji favok
favok_marj finansman_arti fiyat gm_pay fvok fvok_marj gider_gelir hacim hasar_prim ihracat_pay isletme_nakit kar3_buyume kar_buyume kar_hiz kar_yili karsilik_orani komisyon_gider kredi_buyume kredi_mevduat kur_pozisyon
nakit_donusum net net_borc net_borc_favok net_faiz net_marj oz_buyume ozkaynak ozkaynak_aktif piyasa roc roce roe roe_gercek sahip_kazanci satis satis_buyume satis_hiz serbest serbest_kar sermaye stok_buyume stok_pay
teknik_kar uzun_borc_isletme yatirim_gelir yil_getiri zarar_yili""".split())
LISTE = {"donem", "temettu_yil", "para_istedi"}
TABLO_ALAN = {"kod", "tur", "son", "donem", "cekim", "para", "kaynak"}
KALEM = {k for z in tablo.KOD.values() for k in z}


def _sayi(v) -> bool:
    return v is None or isinstance(v, (bool, int, float))


def _metin(v) -> bool:
    return v is None or isinstance(v, str) and len(v) <= 120


def _alan(k: str, v) -> bool:
    if k in SAYI:
        return _sayi(v)
    if k in METIN:
        return _metin(v)
    if k in LISTE:
        return v is None or isinstance(v, list) and all(map(_sayi, v))
    if k in YILLIK:
        return v is None or isinstance(v, dict) and all(re.fullmatch(r"\d{4}", y) and _sayi(q) for y, q in v.items())
    return k == "f" and (v is None or isinstance(v, dict) and set(v) <= {"puan", "soru", "yil", "maddeler"})


def _ust(d: dict, izin: set) -> list[str]:
    return [f"beklenmeyen alan {sorted(set(d) - izin)}"] if set(d) - izin else []


def _evren(d: dict, sembol: re.Pattern) -> list[str]:
    s = _ust(d, {"cekim", "kaynak", "eksik", "sirket"})
    for k, o in d["sirket"].items():
        if not sembol.fullmatch(k):
            s.append("şirket: beklenmeyen sembol")
        s += [f"şirket: beklenmeyen alan {a}" for a, v in o.items() if not _alan(a, v)]
    if not all(re.fullmatch(r"[A-Z0-9]{2,8}\.IS:[\w ]{1,40}", q) for q in d.get("eksik") or []):
        s.append("eksik listesi: beklenmeyen satır")
    return s


def _sektor(d: dict) -> list[str]:
    return _ust(d, {"cekim", "kaynak", "kol"}) + (["sektör: beklenmeyen satır"] if not all(_BIST.fullmatch(k) and _metin(v) for k, v in d["kol"].items()) else [])


def _tablo(d: dict) -> list[str]:
    s = []
    for k, t in d.items():
        if not _BIST.fullmatch(k):
            s.append("tablo: beklenmeyen sembol")
        elif set(t) - TABLO_ALAN or not all(_metin(v) for a, v in t.items() if a != "donem"):
            s.append("tablo: beklenmeyen alan")
        elif not all(_AY.fullmatch(g) and not set(z) - KALEM and all(map(_sayi, z.values())) for g, z in t["donem"].items()):
            s.append("tablo: beklenmeyen kalem")
    return s


def _tufe(d: dict) -> list[str]:
    return _ust(d, {"cekim", "kaynak", "adres", "aylar"}) + (["TÜFE: beklenmeyen satır"] if not all(_AY.fullmatch(k) and len(v) == 2 and all(map(_sayi, v)) for k, v in d["aylar"].items()) else [])


def _oran(d: dict) -> list[str]:
    s = _ust(d, {"cekim", "bakildi", "kaynak", "donem", "sektor", "banka"})
    if not all(_BIST.fullmatch(k) and set(v) <= set(banka_oran.ALAN) and all(map(_sayi, v.values())) for k, v in {**d["banka"], "SEKTOR.IS": d["sektor"]}.items()) or not all(map(_sayi, d["donem"])):
        s.append("banka oranı: beklenmeyen satır")
    return s


def _nad(d: dict) -> list[str]:
    z = d["SAHOL"]
    return _ust(d, {"cekim", "SAHOL"}) + _ust(z, {"tarih", "kaynak", "pay", "diger", "nakit", "nad"}) + (["net aktif değer: beklenmeyen satır"] if not all(re.fullmatch(r"[A-Z0-9]{2,8}", k) and _sayi(v) for k, v in z["pay"].items()) or not all(map(_sayi, (z["diger"], z["nakit"], z["nad"]))) or not all(map(_metin, (z["tarih"], z["kaynak"], d["cekim"]))) else [])


def _takvim(d: dict) -> list[str]:
    g = re.compile(r"\d{4}-\d{2}-\d{2}")
    tam = all(isinstance(q, str) and g.fullmatch(q) for k in ("ppk", "fed") for q in d.get(k) or []) and all(len(q) == 2 and g.fullmatch(q[0]) and _sayi(q[1]) for q in d.get("faiz") or []) \
        and all(len(q) == 2 and g.fullmatch(q[0]) and re.fullmatch(r"[A-Za-zÇĞİÖŞÜçğıöşü]{4,8} \d{4}", q[1]) for q in d.get("tufe") or [])
    return _ust(d, {"cekim", "kaynak", "ppk", "fed", "faiz", "tufe"}) + ([] if tam else ["takvim: beklenmeyen satır"])


_KURAL = dict(zip(DOSYALAR, (lambda d: _evren(d, _BIST), lambda d: _evren(d, _ABD), _sektor, _tablo, _tufe, _oran, _nad, _takvim)))


def denetle(ad: str, d) -> list[str]:
    """Sorun listesi (boşsa temiz)."""
    try:
        return sorted(set(_KURAL[ad](d)))
    except (AttributeError, KeyError, TypeError):
        return ["beklenen biçimde değil"]


def dosya_denetle(yol: Path) -> list[str]:
    try:
        d = json.loads(Path(yol).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ["okunamadı"]
    return denetle(Path(yol).name, d)
