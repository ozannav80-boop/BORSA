"""Gün içi okumanın dili: gün bitmeden "kapattı", "son gün", "son kapanış" denmez. Yalnız söz değişir; fiyat, karar ve eşik burada üretilmez.

Cümleler önce kapanış diliyle kurulur ve cumle.py'de ham fiyatla sınanır, sonra buradaki karşılıklarına çevrilir. Yeni bir "son kapanış" sözü yazan karşılığını buraya ekler
(tests/test_canli_okuma.py gün içi metinde kapanış sözü kalmadığını denetler).
"""
from __future__ import annotations

import re

import pandas as pd

N = r"(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?)"
KIP = ("Şu anki fiyat", "Son kapanış")                                          # ekrandaki seçim; ilki varsayılandır
_SOZ = [(re.compile(k), v) for k, v in (
    (rf"(\S.*?) günü {N} (lira|dolar|puan)dan, (.+?) kapattı\.", r"\1 şu an \2 \3da, gün \4."),
    (r"son kapanış (?=\d)", "son fiyat "), (r"tarafında kapanış (?=\d)", "tarafında fiyat "),
    (r"Son kapanış Bollinger bandının dışında", "Fiyat şu an Bollinger bandının dışında"),
    (r"^(.*)Fiyat (Bollinger \S+ bandının \([^)]*\)) dışında kapandı", r"\1Fiyat şu an \2 dışında"),
    (r"dar alanının (üstünde|altında) kapattı", r"dar alanının şu an \1"),
    (rf"kapanış {N} seviyesinin (üstüne|altına) geçti", r"fiyat gün içinde \1 seviyesinin \2 geçti"), (r"kapanış orayı geçmedi", "fiyat orayı geçmedi"),
    (r"(?:Sonraki seansta|Yeni günde) ilk bakacağım şey", "Bugünkü kapanışta ilk bakacağım şey"),
    (r"sınırı yüzünden ertesi gün ", "sınırı yüzünden bugün "),
    (r"Hisse tavanda kapandı: ertesi gün istediğin fiyattan alamayabilirsin", "Hisse şu an tavanda: alım emri gerçekleşmeyebilir"),
    (r"Hisse tabanda kapandı: satmak", "Hisse şu an tabanda: satmak"),
    (r"seviyeler her akşam yeniden hesaplanır, dünkü değil o günkü planı izle", "seviyeler gün içinde fiyatla birlikte değişebilir, kapanışta kesinleşir; dünkü değil o günkü planı izle"),
    (r"kapanışa kadar geri", "şimdiye kadar geri"), (r"Son mum sert bir itki: tek günde", "Bugünkü mum şimdilik sert bir itki: tek günde"), (r"Son mum (?=\S)", "Bugünkü mum şimdilik "),
    (r"(\d+) kapanmış gün", r"\1 gün (bugünkü açık)"),
    (r"Bugün hacim düşüktü;", "Bugün hacim gün sonu tahminiyle düşük;"),
    (rf"Bugünkü hacim 20 günlük", "Bugünkü hacim (gün sonu tahmini) 20 günlük"), (rf"Son günün hacmi olağanın", "Bugünün hacmi (gün sonu tahmini) olağanın"),
    (rf"Son gün hacim olağanın {N} katıydı", r"Bugün hacim gün sonu tahminiyle olağanın \1 katı"), (rf"hacim olağanın {N} katıydı", r"hacim gün sonu tahminiyle olağanın \1 katı"),
    (rf"hacim desteği son gün geldi: olağanın", "hacim desteği bugün geldi: gün sonu tahminiyle olağanın"),
    (r"; son gün ([\d.,]+(?: milyon| milyar)?) oldu", r"; bugünün gün sonu tahmini \1"),
    (rf"Son gün (?=%)", "Bugün şu ana kadar "), (r"\bSon gün\b", "Bugün"), (r"\bson gün\b", "bugün"),
)]
_HACIM_YOK = [(re.compile(k), v) for k, v in (                                   # günün başında gün sonu hacmi kestirilemez: sayı yerine öyle denir
    (rf"Bugünkü hacim 20 günlük ortalamanın {N} katı", "Bugünkü hacim için saat henüz erken"), (r"; son gün [\d.,]+(?: milyon| milyar)? oldu", "; bugünkü hacim için saat henüz erken"))]


def saat(a: dict) -> str | None:
    """Okunan fiyatın Türkiye saati ("14:32"); bilinmiyorsa None."""
    c = a.get("canli")
    return f"{pd.Timestamp(c['an']).tz_convert('Europe/Istanbul'):%H:%M}" if c and c["an"] is not None else None


def ne_zaman(a: dict) -> str:
    """Okumanın dayandığı an: "24.12.2026 kapanışı" ya da "25.12.2026 saat 14:32 fiyatı (gün bitmedi)"."""
    if not a.get("canli"):
        return f"{a['tarih']:%d.%m.%Y} kapanışı"
    return f"{a['tarih']:%d.%m.%Y} " + (f"saat {saat(a)} fiyatı" if saat(a) else "gün içi son fiyatı") + " (gün bitmedi)"


def cevir(m: str, a: dict) -> str:
    if not m or not a.get("canli"):
        return m
    if a["canli"]["pay"] is None:
        for k, v in _HACIM_YOK:
            m = k.sub(v, m)
    if a.get("gecerli"):
        e, gun = a["yapi"]["gunluk"]["son"], a["tarih"].weekday()
        if e and e["gun_once"] == 0:
            m = re.sub(rf"{N} seviyesini (yukarı|aşağı) kırdı", r"\1 seviyesini gün içinde \2 geçti (kapanışla kesinleşir)", m)
        if gun == (6 if a["pazar"] == "kripto" else 4):                          # haftanın son günü: hafta da daha kapanmadı
            m = re.sub(rf"Son haftalık kapanış {N}", r"Haftanın şu anki fiyatı \1", m)
    for k, v in _SOZ:
        m = k.sub(v, m)
    return m
