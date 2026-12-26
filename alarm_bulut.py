"""Fiyat alarmı: bilgisayar KAPALIYKEN de çalışır. GitHub'ın zamanlayıcısı (.github/workflows/fiyat-alarmi.yml) bu dosyayı birkaç dakikada bir çalıştırır.

Alarm Telegram'dan kurulur: bota "THYAO 350" yazılır. Liste, bota ait SABİTLENMİŞ mesajda durur; başka hiçbir yerde kayıt yoktur (depo ve çalışma günlükleri herkese açık).
Bu yüzden buradan ekrana alarm, hisse, fiyat, sohbet numarası ya da anahtar YAZILMAZ; yalnız adet ve hata türü yazılır.

Her çalışmada: 1) yeni mesajlar okunur (yalnız sahibinin sohbeti), 2) fiyatlar alınır, 3) hedefe değen alarm haber verilir ve listeden düşer.
Fiyat, alarmın kurulduğu andan beri geçen 5 dakikalık mumların en yüksek/en düşüğüyle sınanır: iki çalışma arasında değip dönen fiyat kaçmaz.
Gizli bilgiler ortam değişkenindedir: TELEGRAM_ANAHTAR, TELEGRAM_SOHBET. Kurulum: ALARM_KURULUM.md
"""
from __future__ import annotations

import math
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from typing import Callable

import pandas as pd

import arama

TR = timezone(timedelta(hours=3))
BASLIK = "🔔 Fiyat alarmların"
BOS = "Kurulu alarm yok."
SON = "Bu mesajı silme: listen burada duruyor."
EN_COK = 30
ONS_GRAM = 31.1035
SENTETIK = {"GRAM-ALTIN": "GC=F", "GRAM-GUMUS": "SI=F"}
YARDIM = ("Alarm kurmak için adı ve fiyatı yaz:\nTHYAO 350\ngram altın 6500\nbitcoin 45000\n\nliste: alarmlarını gösterir\nsil 2: 2 numaralı alarmı siler\nsil hepsi: hepsini siler\n\n"
          "Birkaç dakikada bir bakarım; yoğun saatte 15–30 dakika gecikebilir. Borsa İstanbul fiyatları ayrıca yaklaşık 15 dakika gecikmelidir. Yatırım tavsiyesi değildir.")
SATIR = re.compile(r"^\d+\. (\S+) (≥|≤) (\S+) · (\d{2}\.\d{2}\.\d{4} \d{2}:\d{2})$")


class Hata(Exception):
    """Mesajı günlüğe yazılabilir: kişisel bilgi içermez."""


# ---------------------------------------------------------------- sayı ve metin
def yaz_fiyat(v: float) -> str:
    n = 2 if v >= 1 else 10
    s = f"{v:,.{n}f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return s.rstrip("0").rstrip(",") if "," in s else s


def oku_fiyat(m: str, simdi: float | None = None) -> float | None:
    """"350", "350,50", "1.234,50", "6.500". Tek noktalı sayı iki türlü okunabilir (6.500 = 6500 ya da 6,5): şimdiki fiyata yakın olan seçilir."""
    m = m.strip().rstrip(".,")
    if not re.fullmatch(r"\d[\d.,]*", m):
        return None
    if "," in m and "." in m:
        aday = [m.replace(".", "").replace(",", ".") if m.rfind(",") > m.rfind(".") else m.replace(",", "")]
    elif "," in m:
        aday = [m.replace(",", ".")] if m.count(",") == 1 else [m.replace(",", "")]
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", m):
        aday = [m.replace(".", "")] + ([m] if m.count(".") == 1 else [])
    else:
        aday = [m]
    try:
        v = [q for q in map(float, aday) if q > 0]
    except ValueError:
        return None
    if not v:
        return None
    return min(v, key=lambda q: abs(math.log(q / simdi))) if simdi else v[0]


def liste_yaz(alarmlar: list[dict]) -> str:
    s = [f"{i}. {a['sembol']} {'≥' if a['yon'] > 0 else '≤'} {yaz_fiyat(a['hedef'])} · {a['an'].astimezone(TR):%d.%m.%Y %H:%M}" for i, a in enumerate(alarmlar, 1)]
    return "\n".join([BASLIK, "", *(s or [BOS]), "", SON])


def liste_oku(metin: str) -> list[dict]:
    """liste_yaz'ın tersi. Tanınmayan satır sessizce atlanmaz: listenin bir kısmı kaybolmasın."""
    out = []
    for l in metin.splitlines():
        m = SATIR.match(l.strip())
        if m:
            out.append(dict(sembol=m[1], yon=1 if m[2] == "≥" else -1, hedef=float(m[3].replace(".", "").replace(",", ".")), an=datetime.strptime(m[4], "%d.%m.%Y %H:%M").replace(tzinfo=TR)))
        elif re.match(r"^\d+\.", l.strip()):
            raise Hata("alarm listesi okunamadi")
    return out


def cumle(a: dict) -> str:
    return f"{arama.adi(a['sembol'])} {yaz_fiyat(a['hedef'])} {'üstüne çıkarsa' if a['yon'] > 0 else 'altına inerse'}"


# ---------------------------------------------------------------- fiyat
def mumlar(sembol: str, indir: Callable[[str], pd.DataFrame] | None = None) -> pd.DataFrame | None:
    """5 dakikalık High/Low/Close, UTC. Gram altın ve gümüş: ons × dolar/TL ÷ 31,1035. Veri yoksa None."""
    indir = indir or _yahoo
    if sembol in SENTETIK:
        o, k = mumlar(SENTETIK[sembol], indir), mumlar("USDTRY=X", indir)
        if o is None or k is None:
            return None
        kur = k["Close"].reindex(o.index, method="ffill").bfill()
        return o[["High", "Low", "Close"]].mul(kur / ONS_GRAM, axis=0).dropna()
    h = indir(sembol)
    if h is None or not len(h):
        return None
    h = h[["High", "Low", "Close"]].dropna()
    h = h[(h > 0).all(axis=1)]
    return h.set_axis(h.index.tz_localize("UTC") if h.index.tz is None else h.index.tz_convert("UTC")) if len(h) else None


def _yahoo(sembol: str) -> pd.DataFrame:
    import yfinance as yf
    return yf.Ticker(sembol).history(period="5d", interval="5m", auto_adjust=False)


def degdi(a: dict, h: pd.DataFrame) -> float | None:
    """Alarm kurulduktan SONRA başlayan mumlarda hedefe değildi mi? Değdiyse en uç fiyat. Kurulmadan önceki hareket alarm sayılmaz."""
    x = h[h.index >= a["an"].astimezone(timezone.utc)]
    if not len(x):
        return None
    u = float(x["High"].max() if a["yon"] > 0 else x["Low"].min())
    return u if (u - a["hedef"]) * a["yon"] >= 0 else None


# ---------------------------------------------------------------- komutlar
def isle(metin: str, an: datetime, alarmlar: list[dict], fiyat: Callable[[str], pd.DataFrame | None]) -> tuple[list[dict], str]:
    """Bir mesaj -> (yeni liste, cevap)."""
    m = " ".join((metin or "").split())
    k = arama.sade(m)
    if k in ("", "start", "yardim", "help", "merhaba"):
        return alarmlar, YARDIM
    if k in ("liste", "alarmlar", "alarmlarim"):
        return alarmlar, "\n".join(f"{i}. {cumle(a)}" for i, a in enumerate(alarmlar, 1)) or BOS
    if m.split()[0].translate(str.maketrans("İI", "ii")).lower() == "sil":                                 # "SILVR 20" bir alarmdır
        r = arama.sade(m[3:])
        if r in ("hepsi", "hepsini", "tumu"):
            return [], f"{len(alarmlar)} alarm silindi."
        if r.isdigit() and 1 <= int(r) <= len(alarmlar):
            a = alarmlar[int(r) - 1]
            return [q for q in alarmlar if q is not a], f"Silindi: {cumle(a)}."
        return alarmlar, "Hangisini sileyim? Önce \"liste\" yaz, sonra \"sil 2\" gibi numarasını yaz."
    p = re.fullmatch(r"(?:alarm )?(.+?) ([\d.,]+)(?: ?(?:tl|lira|dolar|\$|₺))?(?: (?:üstü|altı|üstünde|altında|olursa))?", m, re.IGNORECASE)
    s = arama.coz(p[1]) if p else None
    if not s:
        return alarmlar, "Anlayamadım.\n\n" + YARDIM
    if len(alarmlar) >= EN_COK:
        return alarmlar, f"En çok {EN_COK} alarm kurulabilir. Önce birini sil."
    h = fiyat(s)
    if h is None and not s.endswith(".IS") and s.isalnum():
        s, h = s + ".IS", fiyat(s + ".IS")
    if h is None:
        return alarmlar, f"{p[1]} için fiyat bulamadım. Kodunu kontrol et (THYAO, AAPL, bitcoin, gram altın)."
    simdi = float(h["Close"].iloc[-1])
    v = oku_fiyat(p[2], simdi)
    if v is None:
        return alarmlar, "Fiyatı anlayamadım. Örnek: THYAO 350,50"
    v = float(f"{v:.2f}") if v >= 1 else float(f"{v:.10f}")
    if v <= 0 or abs(v / simdi - 1) < 5e-4:
        return alarmlar, f"{arama.adi(s)} zaten {yaz_fiyat(simdi)}. Daha uzak bir fiyat yaz."
    a = dict(sembol=s, yon=1 if v > simdi else -1, hedef=v, an=an)
    if any((q["sembol"], q["yon"], q["hedef"]) == (s, a["yon"], v) for q in alarmlar):
        return alarmlar, f"Bu alarm zaten kurulu: {cumle(a)}."
    uzak = " Hedef şu anki fiyata çok uzak; doğru yazdığından emin ol." if not .5 <= v / simdi <= 2 else ""
    return [*alarmlar, a], f"Kuruldu: {cumle(a)} haber veririm. Son fiyat {yaz_fiyat(simdi)}.{uzak}"


# ---------------------------------------------------------------- Telegram
class Telegram:
    def __init__(self, anahtar: str, sohbet: str, istek: Callable | None = None):
        from bildirim import telegram_istek
        self._a, self.sohbet, self._istek = anahtar, str(sohbet), istek or telegram_istek

    def __repr__(self):
        return "Telegram(***)"

    def cagir(self, yontem: str, **v):
        ok, r = self._istek(yontem, self._a, v)
        if not ok:
            raise Hata(f"Telegram {yontem}: {r if re.fullmatch(r'HTTP \d+', str(r)) else 'hata'}")
        return r

    def gonder(self, m: str) -> int:
        return self.cagir("sendMessage", chat_id=self.sohbet, text=m, disable_web_page_preview="true")["message_id"]

    def yeni_mesajlar(self) -> tuple[list[tuple[str, datetime]], int | None]:
        """[(metin, an)] ve onaylanacak son numara. Başka sohbetten gelen mesaj okunmaz, cevaplanmaz."""
        g = self.cagir("getUpdates", timeout=0, limit=100)
        ms = [q["message"] for q in g if q.get("message")]
        return [(q.get("text") or "", datetime.fromtimestamp(q["date"], timezone.utc)) for q in ms if str(q["chat"]["id"]) == self.sohbet and not q.get("pinned_message")], g[-1]["update_id"] if g else None

    def onayla(self, no: int) -> None:
        self.cagir("getUpdates", offset=no + 1, timeout=0, limit=1)

    def liste(self) -> tuple[int | None, list[dict]]:
        """(mesaj numarası, alarmlar). Araya sabitlenmiş başka mesaj varsa çözülür ve alttakine bakılır."""
        for _ in range(5):
            p = self.cagir("getChat", chat_id=self.sohbet).get("pinned_message")
            if not p:
                return None, []
            if (p.get("from") or {}).get("is_bot") and str(p.get("text") or "").startswith(BASLIK):
                return p["message_id"], liste_oku(p["text"])
            self.cagir("unpinChatMessage", chat_id=self.sohbet, message_id=p["message_id"])
        raise Hata("sabit mesaj bulunamadi")

    def liste_kaydet(self, no: int | None, alarmlar: list[dict]) -> None:
        m = liste_yaz(alarmlar)
        if no is not None:
            self.cagir("editMessageText", chat_id=self.sohbet, message_id=no, text=m)
        else:
            self.cagir("pinChatMessage", chat_id=self.sohbet, message_id=self.gonder(m), disable_notification="true")


def calis(tg: Telegram, indir: Callable | None = None) -> dict:
    """Tek tur. Sıra önemli: liste kaydedilmeden mesaj onaylanmaz ve haber listeden düşmeden önce gider; yarıda kesilirse alarm kaybolmaz, en kötü ikinci kez haber gelir."""
    depo: dict[str, pd.DataFrame | None] = {}

    def fiyat(s: str):
        if s not in depo:
            try:
                depo[s] = mumlar(s, indir)
            except Exception:
                depo[s] = None
        return depo[s]
    no, l = tg.liste()
    ilk = liste_yaz(l)
    mesaj, son = tg.yeni_mesajlar()
    cevap = []
    for m, an in mesaj:
        l, c = isle(m, an, l, fiyat)
        cevap.append(c)
    if liste_yaz(l) != ilk or (no is None and mesaj):
        tg.liste_kaydet(no, l)
        no = tg.liste()[0] if no is None else no
        ilk = liste_yaz(l)
    if son is not None:
        tg.onayla(son)
    for c in cevap:
        tg.gonder(c)
    kalan, haber, verisiz = [], 0, 0
    for a in l:
        h = fiyat(a["sembol"])
        verisiz += h is None
        u = degdi(a, h) if h is not None else None
        if u is None:
            kalan.append(a)
            continue
        tg.gonder(f"🔔 {arama.adi(a['sembol'])} {yaz_fiyat(a['hedef'])} {'üstüne çıktı' if a['yon'] > 0 else 'altına indi'}.\nGördüğü {'en yüksek' if a['yon'] > 0 else 'en düşük'} fiyat {yaz_fiyat(u)}, son fiyat {yaz_fiyat(float(h['Close'].iloc[-1]))}.\n"
                  "Bu alarm listeden çıktı. Fiyatın buraya gelmesi tek başına alım satım nedeni değildir; yatırım tavsiyesi değildir.")
        haber += 1
    if liste_yaz(kalan) != ilk:
        tg.liste_kaydet(no, kalan)
    return dict(mesaj=len(mesaj), alarm=len(kalan), haber=haber, verisiz=verisiz)


def main() -> int:
    a, s = os.environ.get("TELEGRAM_ANAHTAR", "").strip(), os.environ.get("TELEGRAM_SOHBET", "").strip()
    if not a or not s:
        print("Alarm kurulmamis: GitHub'da TELEGRAM_ANAHTAR ve TELEGRAM_SOHBET yok (ALARM_KURULUM.md).")
        return 0
    try:
        r = calis(Telegram(a, s))
    except Hata as ex:
        print("Hata:", ex)
        return 1
    except Exception as ex:                                                        # günlük herkese açık: ayrıntı yazılmaz
        print("Hata:", type(ex).__name__)
        return 1
    print(f"Tamam. Yeni mesaj {r['mesaj']}, haber {r['haber']}, fiyati gelmeyen {r['verisiz']}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
