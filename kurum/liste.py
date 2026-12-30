"""BIST 50'nin günlük Teknik kararları: Bugün sayfası bunu gösterir. Hisse sayfasıyla aynı motor, aynı sayılar.

Akşam görevi yazar (olcum/kurum_defteri.calis). Elle: python -m kurum.liste
"""
from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

from kurum import an_dili, destek_donus, kisa_trade, sebep, yakin, yatay
from kurum.bicim import f, y

DOSYA = Path(__file__).resolve().parent.parent / "olcum" / "sonuclar" / "kurum_liste.json"
SIRA = ("AL", "GÖZLEM", "BEKLE", "UZAK DUR", "VERİ YETERSİZ")
ALAN = {"tarih", "yazildi", "kararlar", "denetim"}
KARAR_ALAN = {"sembol", "fiyat", "etiket", "neden", "kosul", "yon", "tetik", "hedef", "iptal", "uygun", "ara", "dar", "planlar", "bant", "aralik", "sebep", "guclu"}
DENETIM_ALAN = {"hisse", "iddia", "sorun", "hata"}


def satir(a: dict) -> dict:
    b = a["birincil"]
    return dict(sembol=a["sembol"], fiyat=a["fiyat"], etiket=a["karar"]["etiket"], neden=a["karar"]["neden"], kosul=b and b["kosul"], yon=b and b["yon"], tetik=b and b["tetik"],
                hedef=b["hedef"][0] if b and b["hedef"] else None, iptal=b and b["iptal"], uygun=bool(b and b["uygun"]), ara=bool(b and b["ara"]), dar=bool(b and b["dar"]),
                planlar=yakin.planlar(a), bant=yatay.bant(a["x"]["Close"]), aralik=kisa_trade.ozet(a), sebep=sebep.ozet(a), guclu=a.get("guclu"))


def derle(analizler: list[dict]) -> dict:
    """Listeyi kurar, dosyaya yazmaz. Geçerli analiz yoksa boş sözlük."""
    k = [satir(a) for a in analizler if a["gecerli"]]
    if not k:
        return {}
    d = dict(tarih=f"{max(a['tarih'] for a in analizler if a['gecerli']):%Y-%m-%d}", yazildi=f"{datetime.now():%Y-%m-%d %H:%M}", kararlar=sorted(k, key=lambda z: (SIRA.index(z["etiket"]), z["sembol"])))
    gi = [a for a in analizler if a["gecerli"] and a.get("canli")]
    if gi:                                                                     # gün içi okuma: dosyaya yazılmaz (denetle bu alanı kabul etmez)
        d["canli"] = max((an_dili.saat(a) for a in gi if an_dili.saat(a)), default="gün içi")
    try:                                                                       # denetim çökse de liste yazılır
        from kurum import denetim
        d["denetim"] = denetim.tara(analizler)
    except Exception as h:
        d["denetim"] = dict(hata=type(h).__name__)
    return d


def yaz(analizler: list[dict], dosya: Path = DOSYA) -> dict:
    """Boş liste dünkü dosyayı ezmez."""
    d = derle(analizler)
    if d:
        Path(dosya).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return d


def denetle(d, izin: set | None = None) -> list[str]:
    """Herkese açık depoya gitmeden önce: yalnız beklenen alanlar ve BIST 50 hisseleri mi var? Sorun listesi (boşsa temiz)."""
    if not isinstance(d, dict):
        return ["sözlük değil"]
    if izin is None:
        izin = set(json.loads((DOSYA.parents[2] / "bist50.json").read_text(encoding="utf-8"))["semboller"])
    s = [f"beklenmeyen alan {sorted(set(d) - ALAN)}"] if set(d) - ALAN else []
    for z in d.get("kararlar") or []:
        if not isinstance(z, dict) or set(z) - KARAR_ALAN or any(not isinstance(p, dict) or set(p) - yakin.PLAN_ALAN for p in z.get("planlar") or []) or not isinstance(z.get("bant") or {}, dict) or set(z.get("bant") or {}) - yatay.ALAN \
                or not isinstance(z.get("aralik") or {}, dict) or set(z.get("aralik") or {}) - kisa_trade.ALAN \
                or not isinstance(z.get("sebep") or {}, dict) or set(z.get("sebep") or {}) - sebep.ALAN or set((z.get("sebep") or {}).get("var") or []) - set(sebep.KOD) \
                or not isinstance(z.get("guclu") or {}, dict) or set(z.get("guclu") or {}) - destek_donus.ALAN:
            s.append("karar: beklenmeyen alan")
        elif z.get("sembol") not in izin:
            s.append("karar: listede olmayan sembol")
        elif z.get("etiket") not in SIRA:
            s.append("karar: bilinmeyen etiket")
    q = d.get("denetim") or {}
    if not isinstance(q, dict) or set(q) - DENETIM_ALAN or any(not isinstance(z, dict) or set(z) - {"sembol", "ne"} or z.get("sembol") not in izin for z in q.get("sorun") or []):
        s.append("yorum denetimi: beklenmeyen alan")
    return sorted(set(s))


def oku(dosya: Path = DOSYA) -> dict | None:
    try:
        d = json.loads(Path(dosya).read_text(encoding="utf-8"))
        return d if d.get("kararlar") else None
    except (OSError, ValueError):
        return None


def tarih(d: dict) -> date:
    return date.fromisoformat(d["tarih"])


def zaman(d: dict) -> str:
    """"24.12.2026 kapanışı" ya da "25.12.2026 saat 14:32 fiyatı"."""
    return f"{tarih(d):%d.%m.%Y} " + (f"saat {d['canli']} fiyatı" if d.get("canli") else "kapanışı")


def ilk5_notu(kodlar: list[str], d: dict | None) -> str | None:
    """Aylık listedeki bir hisse Teknik'te UZAK DUR ise neden ayrıştıklarını söyler; iki kutu birbirini yalanlıyor sanılmasın."""
    if not d:
        return None
    et = {z["sembol"].removesuffix(".IS"): z["etiket"] for z in d["kararlar"]}
    u = [k for k in kodlar if et.get(k) == "UZAK DUR"]
    if not u:
        return None
    ad = u[0] if len(u) == 1 else ", ".join(u[:-1]) + " ve " + u[-1]
    return (f"{ad} için Teknik kararı UZAK DUR. İki kutu farklı soruya bakar: bu liste hisseleri birbiriyle kıyaslar (hangisi daha güçlü), "
            "Teknik ise hissenin kendi yönüne bakar. Geçmişte listeyi yükseliş trendi şartıyla süzmek sonucu iyileştirmedi (RAPOR_17), yani bu ayrışma tek başına listenin yanlış olduğunu göstermez.")


def metin(z: dict) -> str:
    """Tek satır, sade: karar, neyi bekliyoruz, ne olursa vazgeçilir."""
    m = f"**{z['sembol'].replace('.IS', '')}** {f(z['fiyat'])} · {z['etiket']}: {z['neden']}."
    if z["kosul"] and z["etiket"] != "UZAK DUR":
        m += f" İzlenen: {z['kosul']} ({y(z['tetik'] / z['fiyat'] - 1, 1, True)})" + (f"; hemen ötesinde {f(z['hedef'])} var, yeri dar" if z.get("dar") else f", bakılacak yer {f(z['hedef'])}" if z["hedef"] else "") + ("" if z["uygun"] else "; yalnız izleme yeri" if z.get("ara") else "" if z.get("dar") else "; oran dar") + "."
    return m


def topla(canli_oku: bool = False) -> dict:
    """BIST 50'nin güncel verisi ve ortak ölçüleri: {fiyat: {sembol: OHLCV}, endeks, saatlik, anlar, guc, genislik}. anlar: günü bitmemiş hisselerin son fiyat saati (yalnız canli_oku)."""
    from concurrent.futures import ThreadPoolExecutor

    import yfinance as yf

    import veri
    from analiz_motoru import bist50
    from enstruman import son_mum_kesin
    from kurum import canli

    anlar, saatlik = {}, {}

    def al(s):
        c = veri.canli_gun(s)
        h = veri.kaynak_duzelt(veri.canli_ekle(veri.fiyatsiz_satirlari_at(yf.Ticker(s).history(period="5y", auto_adjust=False)), c), s if s != "XU100.IS" else "")
        if canli_oku and c and s != "XU100.IS" and not son_mum_kesin(c["gun"], s):
            anlar[s] = c.get("an")
            try:                                                               # yalnız gün sonu hacmi için; gelmezse hacim "belli değil" sayılır
                saatlik[s] = yf.Ticker(s).history(period="60d", interval="60m", auto_adjust=False)
            except Exception:
                pass
        return s, h
    with ThreadPoolExecutor(6) as p:
        hep = [*bist50(), "XU100.IS"]
        v = {s: h for s, h in p.map(al, hep) if h is not None and len(h)}
    eksik = [s for s in hep if s not in v]
    if 0 < len(eksik) <= 10:                                                   # kaynak ara sıra birkaç hisseyi boş verir (29.12.2026: liste 48 hisseyle yazıldı); çoğu gelmediyse ağ yoktur, beklenmez
        import time
        time.sleep(3)
        v |= {s: h for s, h in map(al, eksik) if h is not None and len(h)}
    e = v.pop("XU100.IS")
    dz = {s: canli.duzeltilmis(h) for s, h in v.items()}
    guc, gen = canli.guc_puanlari(dz, e), canli.genislik(dz)
    return dict(fiyat=v, endeks=e, saatlik=saatlik, anlar=anlar, guc=guc, genislik=gen)


def coz(t: dict, s: str, canli_oku: bool = False) -> dict:
    """Toplanan veriden tek hissenin analizi."""
    from kurum import motor
    return motor.analiz(t["fiyat"][s], t["endeks"], t["saatlik"].get(s), {"guc": t["guc"].get(s)}, s, genislik=t["genislik"], canli=canli_oku, an=t["anlar"].get(s))


def hesapla(kur=derle, canli_oku: bool = False) -> dict:
    """Güncel veriyi indirip listeyi kurar; dosyaya ve deftere yazmaz (Araçlar > Tarayıcı düğmesi). canli_oku: seans açıksa bugünün açık mumuyla, o anki fiyattan okur."""
    t = topla(canli_oku)
    return kur([coz(t, s, canli_oku) for s in t["fiyat"]])


def olustur() -> dict:
    """Güncel veriyi indirip listeyi dosyaya yazar (deftere dokunmaz)."""
    return hesapla(yaz)


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    d = olustur()
    print(d.get("tarih"), len(d.get("kararlar", [])))
