"""Şarta en yakın hisseler: Bugün sayfasındaki tablo ve akşam Telegram mesajı. İkisi de aynı satırları okur.

Yeni fiyat, karar ya da puan ÜRETMEZ: planlar hisse sayfasındaki Teknik'in planlarıdır (a["anlam"]["planlar"]). UZAK DUR denen hissede plan olmadığı için tabloya giremez.
Alım kuralı geçmiş sınavı geçmedi: tablo izleme listesidir, AL demez.
"""
from __future__ import annotations

from kurum.bicim import f, y

PLAN_ALAN = {"kod", "ad", "tetik", "ust", "stop", "h1", "h2", "uzak", "yakin", "orada", "geldi"}
YALNIZ_SART = "alım yeri henüz çalışmadı"                                        # karar.py'nin sözü: öteki şartlar tamam, yalnız fiyat bekleniyor
NOT = "Bu alım kuralı geçmiş sınavı geçemedi; tablo izleme listesidir, alım listesi değil."
TAVSIYE = "Yatırım tavsiyesi değildir."


def planlar(a: dict) -> list[dict]:
    """Liste dosyasına yazılan kısa plan: yalnız piyasa fiyatları (adet ve para yazılmaz, dosya herkese açık)."""
    return [dict(kod=p["kod"], ad=p["ad"], tetik=p["tetik"], ust=p["giris_ust"], stop=p["stop"], h1=p["h1"], h2=p["h2"], uzak=round(p["uzaklik"], 4), yakin=bool(p["yakin"]),
                 orada=bool(p.get("orada")), geldi=bool(p.get("calisti") or p.get("son_calisti"))) for p in a["anlam"]["planlar"]]


def sart(p: dict) -> str:
    if p["geldi"]:
        return "şart son kapanışta geldi"
    if p["kod"] == "yukari":
        return f"{f(p['tetik'])} üstünde hacimli kapanış"
    return f"{f(p['tetik'])} seviyesine {'(fiyat zaten burada) değip' if p['orada'] else 'inip'} yükselerek üstünde kapanış"


def satirlar(d: dict | None) -> list[dict]:
    """Hisse başına en yakın plan. Önce şartı gelenler, sonra yalnız fiyatı beklenenler, sonra başka eksiği de olanlar; her grupta yakından uzağa."""
    out = []
    for z in (d or {}).get("kararlar") or []:
        l = [p for p in z.get("planlar") or [] if p["geldi"] or p["yakin"]]
        if z["etiket"] == "UZAK DUR" or not l:
            continue
        p = min(l, key=lambda q: (not q["geldi"], abs(q["uzak"])))
        eksik = "" if p["geldi"] or z["neden"] == YALNIZ_SART else z["neden"]
        out.append(dict(kod=z["sembol"].removesuffix(".IS"), fiyat=z["fiyat"], sart=sart(p), uzak=p["uzak"], ust=p["ust"], stop=p["stop"], h1=p["h1"], h2=p["h2"], geldi=p["geldi"], eksik=eksik))
    return sorted(out, key=lambda q: (not q["geldi"], bool(q["eksik"]), abs(q["uzak"]), q["kod"]))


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
