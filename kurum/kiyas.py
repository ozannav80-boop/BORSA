"""Yeni motor ile uygulamadaki öteki listeler ayrışıyorsa nedenini yazar. Karar üretmez, yalnız kayıtlı dosyaları okur."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

SONUC = Path(__file__).resolve().parent.parent / "olcum" / "sonuclar"
ESKI_GUN = 7                                                                    # bundan eski kayıtla kıyas yapılmaz


def _oku(ad: str) -> dict:
    try:
        d = json.loads((SONUC / ad).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _taze(gun: str | None, tarih: date) -> bool:
    try:
        return abs((tarih - date.fromisoformat(str(gun))).days) <= ESKI_GUN
    except ValueError:
        return False


def farklar(a: dict, siralama: dict | None = None) -> list[str]:
    """Ekranda gösterilecek cümleler; ayrışma yoksa boş liste."""
    if not a["gecerli"]:
        return []
    yeni, tarih, out = a["karar"]["etiket"], a["tarih"].date(), []
    s = (_oku("siralama.json") if siralama is None else siralama)
    son = s.get("son") or {}
    ilk = [k.get("sembol") for k in son.get("liste", [])[:s.get("ilk_n", 5)]]
    if yeni == "UZAK DUR" and a["sembol"] in ilk and _taze(son.get("tarih"), tarih):
        out.append("Bu hisse Aylık ilk 5 listesinde de var. O liste hisseleri birbirine göre sıralar ve bir ay taşınır; buradaki uyarı ise hissenin kendi yönüne bakar. İki kural ayrı ayrı sınandı, birlikte ölçülmedi.")
    return out


def analist_cagrisi(x, tarih, giris, sembol: str) -> dict:
    """Analistin o günkü giriş fiyatı, Teknik'in AYNI GÜN (yalnız o güne kadarki mumlarla) verdiği yerlerle aynı mı? Karar üretmez.
    Döner: {'eslesme': 'tepki'|'tetik'|'direnc'|'destek'|'farkli'|'veri yok', 'metin': ...}."""
    from datetime import timedelta

    import pandas as pd

    from kurum import motor
    from kurum.bicim import bolge, f
    try:
        g, gun = float(giris), pd.Timestamp(tarih).tz_localize(None).normalize()
        a = motor.analiz(x[x.index <= gun], sembol=sembol, simdi=(gun + timedelta(days=1, hours=9)).to_pydatetime(), bist=sembol.endswith(".IS"))
        if not a["gecerli"]:
            return {"eslesme": "veri yok", "metin": f"Teknik o gün okuma üretmiyordu: {a['karar']['neden']}"}
        pay, kr = .25 * a["okuma"]["atr"], f"; o günkü karar {a['karar']['etiket']}"
        for p in a["anlam"]["planlar"]:
            if p["tetik"] - pay <= g <= p["giris_ust"] + pay:
                return {"eslesme": "tepki" if p["kod"] == "cekilme" else "tetik", "metin": f"aynı yer: Teknik'in {p['ad'].lower()} planı {f(p['tetik'])}–{f(p['giris_ust'])}{kr}"}
        for yan, ad in (("destek", "destek"), ("direnc", "direnç")):
            for b in a["seviyeler"][yan]:
                if b["alt"] - pay <= g <= b["ust"] + pay:
                    return {"eslesme": yan, "metin": f"Teknik'te {ad} {bolge(b)} (o yerde plan yoktu){kr}"}
        return {"eslesme": "farkli", "metin": f"Teknik'te bu fiyatta seviye yoktu{kr}"}
    except Exception as e:                                                      # kıyas bozulursa karne yine açılır, nedeni yazılır
        return {"eslesme": "veri yok", "metin": f"karşılaştırılamadı ({type(e).__name__})"}
