"""Şarta en yakın hisseler: Bugün sayfasındaki tablo ve akşam Telegram mesajı. İkisi de aynı satırları okur.

Yeni fiyat, karar ya da puan ÜRETMEZ: planlar hisse sayfasındaki Teknik'in planlarıdır (a["anlam"]["planlar"]). UZAK DUR denen hissede plan olmadığı için tabloya giremez.
Alım kuralı geçmiş sınavı geçmedi: tablo izleme listesidir, AL demez.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Callable

from kurum import anlam
from kurum.bicim import f, y

PLAN_ALAN = {"kod", "ad", "tetik", "ust", "stop", "h1", "h2", "uzak", "yakin", "orada", "geldi", "yeni", "oran", "sis"}
YALNIZ_SART = "alım yeri henüz çalışmadı"                                        # karar.py'nin sözü: öteki şartlar tamam, yalnız fiyat bekleniyor
NOT = "Bu alım kuralı geçmiş sınavı geçemedi; tablo izleme listesidir, alım listesi değil."
TAVSIYE = "Yatırım tavsiyesi değildir."


def planlar(a: dict) -> list[dict]:
    """Liste dosyasına yazılan kısa plan: yalnız piyasa fiyatları (adet ve para yazılmaz, dosya herkese açık)."""
    return [dict(kod=p["kod"], ad=p["ad"], tetik=p["tetik"], ust=p["giris_ust"], stop=p["stop"], h1=p["h1"], h2=p["h2"], uzak=round(p["uzaklik"], 4), yakin=bool(p["yakin"]),
                 orada=bool(p.get("orada")), yeni=p.get("yer_hali") == "yeni", oran=round(p["ro"], 2), sis=bool(a["okuma"]["uzama"] > anlam.UZAMA[1]), geldi=bool(p.get("calisti") or p.get("son_calisti"))) for p in a["anlam"]["planlar"]]


def sart(p: dict) -> str:
    if p["geldi"]:
        return "şart son kapanışta geldi"
    if p["kod"] == "yukari":
        return f"{f(p['tetik'])} üstünde hacimli kapanış"
    return f"{f(p['tetik'])} seviyesine {'yeniden inip' if p.get('yeni') else '(fiyat zaten burada) değip' if p['orada'] else 'inip'} yükselerek üstünde kapanış"


def bolgede(kod: str, stop: float, ust: float, fiyat: float, sis: bool = False) -> bool:
    """Fiyat geri çekilme planının alış aralığında mı? Hisse sayfasındaki hal ile aynı kural (anlam.trade_hali)."""
    return anlam.trade_hali(dict(kod=kod, stop=stop, giris_ust=ust), fiyat, sis) == "bolgede"


def satirlar(d: dict | None) -> list[dict]:
    """Hisse başına en yakın plan. Önce şartı gelenler, sonra yalnız fiyatı beklenenler, sonra başka eksiği de olanlar; her grupta yakından uzağa."""
    out = []
    for z in (d or {}).get("kararlar") or []:
        l = [p for p in z.get("planlar") or [] if p["geldi"] or p["yakin"]]
        if z["etiket"] == "UZAK DUR" or not l:
            continue
        hal = lambda q: "geldi" if q["geldi"] else "bolgede" if bolgede(q["kod"], q["stop"], q["ust"], z["fiyat"], bool(q.get("sis"))) else "bekler"
        l = [q for q in l if q["h1"] > z["fiyat"]]                               # hisse sayfası da ilk satışı geçilmiş planı yazmaz
        if not l:
            continue
        p = min(l, key=lambda q: anlam.sira(hal(q), q["uzak"]))
        eksik = "" if p["geldi"] or z["neden"] == YALNIZ_SART else z["neden"]
        out.append(dict(kod=z["sembol"].removesuffix(".IS"), fiyat=z["fiyat"], sart=sart(p), tur=p["kod"], tetik=p["tetik"], uzak=p["uzak"], ust=p["ust"], stop=p["stop"], h1=p["h1"], h2=p["h2"], geldi=p["geldi"], eksik=eksik, oran=p.get("oran"), sis=bool(p.get("sis")), bolgede=bolgede(p["kod"], p["stop"], p["ust"], z["fiyat"], bool(p.get("sis")))))
    return sorted(out, key=lambda q: (not q["geldi"], bool(q["eksik"]), abs(q["uzak"]), q["kod"]))


HAL = {"gecti": "geçti, kapanışa bak", "geri": "geçti, altına döndü", "indi": "indi, kapanışa bak", "ustunde": "indi, kapanışa bak", "bozuldu": "stopun altında", "stop": "stopa değdi, plan bitti", "yuksek": "yüksek açıldı, girilmez", "satis": "ilk satışa değdi"}
BITTI = ("stop", "yuksek", "satis", "bozuldu")                                   # bugün alış fırsatı sayılmaz


def yeni_gun_var(d: dict | None, simdi: datetime) -> bool:
    """Listenin kapanışından sonra borsa açıldı mı (iş günü 10.00 sonrası)? Açılmadıysa anlık fiyat sormaya gerek yok."""
    return bool(d and not d.get("canli")) and date.fromisoformat(d["tarih"]) < simdi.date() and simdi.weekday() < 5 and simdi.hour >= 10


def bugunku(l: list[dict], gun: str, oku: Callable[[str], dict | None]) -> list[dict]:
    """Satırlara günün fiyatını ve planın halini ekler: fiyat, uzak, saat, hal. Plan fiyatları son kapanıştan kalır, değişmez. oku: veri.canli_gun. Fiyatı gelmeyen satır olduğu gibi durur."""
    out = []
    for q in l:
        try:
            c = oku(q["kod"] + ".IS")
        except Exception:
            c = None
        if c and c.get("an") is not None and c["gun"] > date.fromisoformat(gun) and c["Close"] > 0:
            hal = anlam.geldi_hali(q["stop"], q["ust"], q["h1"], c["Open"], c["High"], c["Low"]) if q["geldi"] else anlam.plan_hali(q["tur"], q["tetik"], q["stop"], c["Open"], c["High"], c["Low"], c["Close"])
            q = {**q, "fiyat": c["Close"], "uzak": q["tetik"] / c["Close"] - 1, "bolgede": bolgede(q["tur"], q["stop"], q["ust"], c["Close"], q["sis"]), "saat": c["saat"], "hal": hal}
        out.append(q)
    return out


def durum(q: dict) -> str:
    """Satırın tek sözlük hali: "şart geldi", "stopa değdi, plan bitti", "geçti, altına döndü" ya da "şarta %+2,1"."""
    return HAL.get(q.get("hal"), "şart geldi" if q["geldi"] else f"şarta {y(q['uzak'], 1, True)}")


def saat_notu(l: list[dict], gun: str) -> str:
    """Fiyatların saati; anlık fiyat yoksa boş."""
    s = sorted(q["saat"] for q in l if q.get("saat"))
    return f"Fiyatlar saat {s[0]}{'–' + s[-1] if s[-1] != s[0] else ''}; plan fiyatları {date.fromisoformat(gun):%d.%m} kapanışından, gün içinde değişmez." if s else ""


def ozet(d: dict) -> str:
    say = {}
    for z in d["kararlar"]:
        say[z["etiket"]] = say.get(z["etiket"], 0) + 1
    n = sum(q["geldi"] for q in satirlar(d))
    return "BIST 50: " + ", ".join(f"{v} {k}" for k, v in say.items()) + ". " + (f"{n} hissede plan şartı geldi (yalnız gözlem)." if n else "Şartı oluşan hisse yok.")


def mesaj(d: dict) -> str:
    """Telegram'a giden düz metin. Tablo telefonda bozulduğu için hisse başına üç kısa satır."""
    from kurum.liste import zaman
    l = satirlar(d)
    out = [f"Şarta en yakın hisseler · {zaman(d)}", ozet(d), ""]
    for i, q in enumerate(l, 1):
        out += [f"{i}) {q['kod']} {f(q['fiyat'])}" + (f" · {y(q['uzak'], 1, True)}" if not q["geldi"] else ""), f"Şart: {q['sart']}", f"En çok {f(q['ust'])} · stop {f(q['stop'])} · satış {f(q['h1'])} / {f(q['h2'])}"]
        out += [f"Eksik: {q['eksik']}"] if q["eksik"] else []
        out.append("")
    if not l:
        out += ["Yakınında alım şartı olan hisse yok.", ""]
    return "\n".join(out + ["Alım ertesi gün açılışta düşünülür; şart gelmezse plan yoktur.", NOT, TAVSIYE])
