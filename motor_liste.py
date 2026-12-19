"""BIST 50 kararlarının tek listesi (DUZELTME F1, F2). Karar yalnız analiz_motoru'ndan gelir.

Bugün sayfası akşam görevinin yazdığı dosyayı (olcum/sonuclar/motor_kararlari.json) okur; BIST 50 tarayıcısı aynı listeyi
indirdiği veriyle kurar; hisse sayfası kendi kararını bu listeyle karşılaştırır (çelişki kilidi). Dosyada yalnız piyasa verisi
vardır; `denetle` alan adlarını denetler. Yatırım tavsiyesi değildir.
"""
import json
import os
from datetime import date
from pathlib import Path

KOK = Path(__file__).resolve().parent
DOSYA = KOK / "olcum" / "sonuclar" / "motor_kararlari.json"
SURUM = "motor-2"            # kural değişince artar: eski sürümün kaydı yeni kararla kıyaslanmaz
ALAN = {"surum", "veri_gunu", "yazildi", "isik", "kararlar"}
KARAR_ALAN = {"sembol", "gun", "fiyat", "hisse", "giris", "sart", "kanit", "iptal", "alim"}
ALIM_ALAN = {"ad", "kural", "giris", "zarar_kes", "hedef"}
GIRISLER = ("ŞARTLAR TAMAM", "BEKLE", "UZAK DUR", "VERİ YETERSİZ")


def satir(a):
    """Analiz nesnesinden liste satırı (hesap yok)."""
    k = a.karar
    alim = a.seviyeler["kapilar"]["uygunlar"] if k["giris"] in ("BEKLE", "ŞARTLAR TAMAM") else []
    r = lambda v: None if v is None else round(float(v), 4)
    return {"sembol": a.sembol, "gun": f"{a.tarih:%Y-%m-%d}", "fiyat": r(a.fiyat), "hisse": k["hisse"], "giris": k["giris"],
            "sart": int(k["sart_sayisi"]), "kanit": k["kanit"], "iptal": r(k["iptal_kisa"]),
            "alim": [{"ad": z["ad"], "kural": z["kural"], "giris": r(z["giris"]), "zarar_kes": r(z["zarar_kes"]),
                      "hedef": r(z["hedef"])} for z in alim]}


def olustur(veri, endeks, semboller=None, yazildi=None):
    """veri: {sembol: günlük OHLCV} (güç listesi de aynı veriden). Dönüş: JSON'a yazılabilir sözlük."""
    import analiz_motoru as AM
    izin = set(semboller if semboller is not None else AM.bist50())
    ev = {s: d for s, d in veri.items() if s in izin and d is not None and len(d) > 60}
    out, isik, gun = [], None, None
    for s in sorted(ev):
        a = AM.analiz_et(s, ev[s], endeks, ev, benzer=False)
        if a is None:
            continue
        out.append(satir(a))
        if gun is None or a.tarih > gun:
            gun, isik = a.tarih, a.piyasa.get("isik")
    return {"surum": SURUM, "veri_gunu": None if gun is None else f"{gun:%Y-%m-%d}", "yazildi": yazildi, "isik": isik, "kararlar": out}


def denetle(d, izin=None):
    """Yalnız beklenen alanlar ve BIST 50 hisseleri mi var? Sorun listesi (boşsa temiz)."""
    if not isinstance(d, dict):
        return ["sözlük değil"]
    if izin is None:
        izin = set(json.loads((KOK / "bist50.json").read_text(encoding="utf-8"))["semboller"])
    s = [f"beklenmeyen alan {sorted(set(d) - ALAN)}"] if set(d) - ALAN else []
    for z in d.get("kararlar") or []:
        if not isinstance(z, dict) or set(z) - KARAR_ALAN or any(set(q) - ALIM_ALAN for q in z.get("alim") or []):
            s.append("karar: beklenmeyen alan")
        elif z.get("sembol") not in izin:
            s.append("karar: listede olmayan sembol")
        elif z.get("giris") not in GIRISLER:
            s.append("karar: bilinmeyen durum")
    return s


def yaz(d, dosya=None):
    s = denetle(d) or ([] if d.get("kararlar") else ["liste boş"])      # veri gelmediyse dünkü kayıt ezilmez
    if s:
        raise ValueError("motor listesi denetimi: " + "; ".join(sorted(set(s))))
    dosya = Path(dosya or DOSYA)
    g = dosya.with_suffix(".tmp")
    g.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(g, dosya)


def oku(dosya=None):
    """Dosya yok, bozuk ya da eski kural sürümündense None."""
    try:
        d = json.loads(Path(dosya or DOSYA).read_text(encoding="utf-8"))
        return d if not denetle(d) and d.get("surum") == SURUM else None
    except Exception:
        return None


def bul(d, sembol):
    return next((z for z in (d or {}).get("kararlar") or [] if z.get("sembol") == sembol), None)


def satir_metni(z):
    """Listedeki tek hisse: karar, kanıt, alım yeri, iptal (hisse sayfasındaki kartla aynı sayılar)."""
    from analiz_motoru import YOK_METNI, _f
    ac = [f"{q['kural']}; zarar kes {_f(q['zarar_kes'])}, hedef {_f(q['hedef'])}" for q in z["alim"]]
    yer = " · ".join(ac) if ac else {"BEKLE": YOK_METNI, "ŞARTLAR TAMAM": YOK_METNI}.get(z["giris"], "alım yeri aranmıyor")
    return (f"**{z['sembol'].replace('.IS', '')}** {_f(z['fiyat'])} · hisse {z['hisse']} · {z['giris']} ({z['sart']}/6 şart) · "
            f"{yer}. İptal: {_f(z['iptal'])} altında günlük kapanış.")


def gorunum(d):
    """Ekran için gruplar: {tarih, sayim, tamam, yerli, yersiz, uzak}."""
    if not d:
        return None
    k = d["kararlar"]
    g = {"tamam": [z for z in k if z["giris"] == "ŞARTLAR TAMAM"], "yerli": [z for z in k if z["giris"] == "BEKLE" and z["alim"]],
         "yersiz": [z for z in k if z["giris"] == "BEKLE" and not z["alim"]], "uzak": [z for z in k if z["giris"] == "UZAK DUR"],
         "veri": [z for z in k if z["giris"] == "VERİ YETERSİZ"]}
    g["yerli"].sort(key=lambda z: (z["hisse"] != "GÜÇLÜ", abs(z["alim"][0]["giris"] / z["fiyat"] - 1)))
    g["tarih"] = date.fromisoformat(d["veri_gunu"]) if d.get("veri_gunu") else None
    g["sayim"] = (f"{len(k)} hisse: {len(g['tamam'])} ŞARTLAR TAMAM, {len(g['yerli']) + len(g['yersiz'])} BEKLE "
                  f"({len(g['yerli'])} tanesinin izlenecek alım yeri var), {len(g['uzak'])} UZAK DUR"
                  + (f", {len(g['veri'])} VERİ YETERSİZ" if g["veri"] else "") + ".")
    g["isik"] = d.get("isik")
    return g


def main():
    """Önbellekteki son kapanış için dosyayı yazar (akşam görevi de aynı işi yapar)."""
    import analiz_motoru as AM
    d = olustur(AM.evren_yukle(), AM.onbellek_yukle("XU100.IS"))
    yaz(d)
    print(gorunum(d)["sayim"], d["veri_gunu"])


if __name__ == "__main__":
    main()
