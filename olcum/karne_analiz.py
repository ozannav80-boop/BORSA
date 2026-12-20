"""SARTNAME 7 karnesi: [2] ekranlar arası fark, [4] seviye rolü/tarih/neden, [5] gizlenen güçlü direnç ve elle hesap,
[6] yasak durumda ŞARTLAR TAMAM ve fiyatsız BEKLE, [7] fiyat ±0,1 ATR oynayınca karar değişen gün oranı ve gidip gelmeler.

31 hisse (olcum/evren.BIST) × son 250 işlem günü, ölçüm önbelleği (olcum/onbellek). Sonuç: olcum/sonuclar/karne_analiz.json
Kullanım: python -m olcum.karne_analiz [--gun 250] [--adim 1]
"""
import json
import math
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
SONUC = KOK / "olcum" / "sonuclar" / "karne_analiz.json"

_EV = _E = None


def _hazirla():
    global _EV, _E
    if _EV is None:
        import analiz_motoru as AM
        _EV = AM.evren_yukle(canli=False)
        _E = AM.onbellek_yukle("XU100.IS", canli=False)


def _oynat(d, t, kat):
    """t gününün kapanışını kat·ATR oynat (yüksek/düşük kapanışı kapsayacak şekilde)."""
    import analiz_motoru as AM
    x = AM.kes(d, t).copy()
    a = float(AM._atr(x).iloc[-1])
    c = float(x["Close"].iloc[-1]) + kat * a
    x.iloc[-1, x.columns.get_loc("Close")] = c
    x.iloc[-1, x.columns.get_loc("High")] = max(float(x["High"].iloc[-1]), c)
    x.iloc[-1, x.columns.get_loc("Low")] = min(float(x["Low"].iloc[-1]), c)
    return x


def donus_tekrari(yazilan, ayrinti):
    """Dönüş günleri, fiyat merdiveninde o günleri taşıyan satır sayısından çok yazıyorsa tekrardır.
    (Geniş bir gün iki ayrı seviyenin dönüşü olabilir: merdivende iki satır, tekrar değil.)"""
    satir = [x.strip() for x in re.findall(r"\d+ kez döndü: [^<;(]+", ayrinti.split("FİYAT MERDİVENİ")[-1])]
    return any(yazilan.count(x) > max(1, satir.count(x)) for x in set(yazilan))


def hisse_karnesi(args):
    sembol, gun, adim_oynat = args
    _hazirla()
    import analiz_ekran as AE
    import analiz_motoru as AM
    from plan import fiyat_adimi
    d, e, ev = _EV[sembol], _E, _EV
    gunler = list(d.index[-gun:])
    s = {"analiz": 0, "fark2": 0, "rol_hata4": 0, "tarihsiz4": 0, "gizli5": 0, "hesap5": 0, "yasak6": 0,
         "fiyatsiz6": 0, "yok_yazan": 0, "uzun_iptal_ustte": 0, "genis_seviye": 0, "uzak_seviye": 0, "uzak_alim": 0,
         "zayif_ro_alim": 0, "kilit": 0, "uzun_anlatim": 0, "cok_sayili_cumle": 0, "tekrar_donus": 0, "oynat_gun": 0, "oynat_degisen": 0, "gidip_gelme": 0,
         "karar": {}, "ornek_hata": []}
    gecmis = []
    for i, t in enumerate(gunler):
        a = AM.analiz_et(sembol, d, e, ev, tarih=t, benzer=False)
        if a is None:
            continue
        s["analiz"] += 1
        k, r = a.karar, a.risk
        s["karar"][k["giris"]] = s["karar"].get(k["giris"], 0) + 1
        # [2] tüketiciler: aynı sayılar
        tg, pdf, ib = AE.telegram_metni(a), AE.pdf_bolumu(a), AE.ilk_bakis(a)
        cz, yo = AE.grafik_cizgileri(a)
        ok = all(AM._f(k["iptal_kisa"]) in m and k["giris"] in m and k["hisse"] in m for m in (tg, pdf, a.ozet))
        ok &= k["iptal_kisa_metin"] in ib["iptal"] and any(abs(p - k["iptal_kisa"]) < 1e-9 for p, _, _ in cz)
        # GOREV_10 madde 2: her seviye tek çizgi (dönüşlerin medyanı); alım yeri varsa girişi grafikte, planı bütün metinlerde
        ok &= all(any(abs(p - b["ana"]) < 1e-9 for p, _, _ in cz) for b in a.seviyeler["destekler"] + a.seviyeler["direncler"])
        uygun = a.seviyeler["kapilar"]["uygunlar"]
        if k["giris"] in ("BEKLE", "ŞARTLAR TAMAM"):
            for z in uygun:
                ok &= any(abs(p - z["giris"]) < 1e-9 for p, _, _ in cz)
                ok &= all(AM._f(z[q]) in m for q in ("zarar_kes", "hedef") for m in (tg, pdf, AE.karar_karti_html(a)))
        ok &= yo == a.yapi["grafik"] and (r["hedef"] is None or k["giris"] == "UZAK DUR" or AM._f(r["hedef"]) in pdf)
        s["kilit"] += bool(AE.celiski(a))
        # GOREV_10 madde 4 ve karne 8: en çok 110 kelime, cümlede en çok 2 sayı, aynı dönüş günleri ekranda bir kez
        s["uzun_anlatim"] += len(" ".join(a.anlatim).split()) > 110
        s["cok_sayili_cumle"] += any(len(re.findall(r"\d+(?:[.,]\d+)*", c)) > 2 for c in a.anlatim)
        ekran = AE.karar_karti_html(a) + AE.ayrinti_karti_html(a) + " ".join(b["metin"] for b in AE.koc_bolumleri(a))
        dg = [x.strip() for x in re.findall(r"\d+ kez döndü: [^<;(]+", ekran)]
        s["tekrar_donus"] += donus_tekrari(dg, AE.ayrinti_karti_html(a))
        # GOREV_10 karnesi 1, 3, 4, 6
        sn = min(AM.UZAK_ATR * a.atr, AM.UZAK_ORAN * a.fiyat)
        for b in a.seviyeler["destekler"] + a.seviyeler["direncler"]:
            s["genis_seviye"] += b["ust"] - b["alt"] > AM.GENISLIK_MAX_ATR * a.atr + 1e-6
            s["uzak_seviye"] += abs(b["ana"] - a.fiyat) > sn + 1e-6
        for z in uygun:
            s["uzak_alim"] += z["ad"] == "geri_cekilme" and a.fiyat - z["giris"] > AM.GERI_MAX_ATR * a.atr + 1e-6
            s["zayif_ro_alim"] += z["net_ro"] < AM.RO_MIN
        s["uzun_iptal_ustte"] += k["iptal_uzun"] is not None and k["iptal_uzun"] >= a.fiyat
        if not ok:
            s["fark2"] += 1
        # [4] rol ve tarih/neden
        for b in a.seviyeler["destekler"]:
            if not (b["ust"] < a.fiyat) or b["rol"].startswith("direnç") or b["rol"] == "içinde":
                s["rol_hata4"] += 1
        for b in a.seviyeler["direncler"]:
            if not (b["alt"] > a.fiyat) or b["rol"].startswith("destek") or b["rol"].startswith("yeni aşıldı"):
                s["rol_hata4"] += 1
        for b in a.seviyeler["destekler"] + a.seviyeler["direncler"]:
            if not b.get("son_tarih") or not b.get("neden"):
                s["tarihsiz4"] += 1
        # [5] gizlenen güçlü direnç + elle hesap
        if r["hedef"] is not None:
            ara = [b for b in a.seviyeler["tum_ust"] if r["giris"] < b["alt"] < r["hedef"] - 1e-9 and b["guclu"]]
            gosterilen = {id(b) for b in a.seviyeler["direncler"]}
            # uzaklık sınırını (GOREV_10 karnesi 1) aşan ilk güçlü direnç merdivende değil, "uzak seviyeler" satırında durur:
            # orada fiyatı yazmıyorsa gizlenmiş sayılır
            ilk = a.seviyeler["ilk_guclu_direnc"]
            notta = ilk is not None and abs(ilk["ana"] - a.fiyat) > sn and AM._f(ilk["ana"]) in " ".join(AE.seviye_notlari(a))
            if ara or (ilk is not None and id(ilk) not in gosterilen and not notta):
                s["gizli5"] += 1
                s["ornek_hata"].append(f"{sembol} {t:%Y-%m-%d} gizli direnç {ilk and ilk['ana']}")
            al = (r["giris"] + fiyat_adimi(r["giris"], True)) * 1.0015      # masraf sonrası: binde 1,5 + 1 fiyat adımı
            sat = lambda p: (p - fiyat_adimi(p, True)) * 0.9985
            ro_el = (sat(r["hedef"]) - al) / (al - sat(r["zarar_kes"]))
            if abs(ro_el - r["ro"]) > 1e-9:
                s["hesap5"] += 1
        lot_el = math.floor(r["sermaye"] * r["risk_orani"] / (r["giris"] - r["zarar_kes"]))
        if lot_el != r["lot"]:
            s["hesap5"] += 1
        for p in (r["giris"], r["zarar_kes"]) + ((r["hedef"],) if r["hedef"] else ()):
            adim = fiyat_adimi(p, True)
            if abs(round(p / adim) * adim - p) > 1e-6:
                s["hesap5"] += 1
        # [6]
        if k["giris"] == "ŞARTLAR TAMAM":
            if yasak_mi(a):
                s["yasak6"] += 1
                s["ornek_hata"].append(f"{sembol} {t:%Y-%m-%d} yasak ŞARTLAR TAMAM")
        if k["giris"] == "BEKLE" and k.get("beklenen_fiyat") is None:
            # GOREV_10 madde 3: uygun yer yoksa fiyat uydurulmaz; "yok" açıkça yazılmamışsa hatadır
            if not uygun and AM.YOK_METNI in k["beklenen_metin"] and AM.YOK_METNI in tg:
                s["yok_yazan"] += 1
            else:
                s["fiyatsiz6"] += 1
        # [7] ±0,1 ATR
        if i % adim_oynat == 0:
            s["oynat_gun"] += 1
            for kat in (+0.1, -0.1):
                x = _oynat(d, t, kat)
                b = AM.analiz_et(sembol, x, e, ev, tarih=t, benzer=False)
                if b is not None and b.karar["giris"] != k["giris"]:
                    s["oynat_degisen"] += 1
                    break
        gecmis.append(k["giris"])
        if len(gecmis) >= 3 and gecmis[-1] == gecmis[-3] != gecmis[-2]:
            s["gidip_gelme"] += 1
    return sembol, s


def yasak_mi(a):
    """ŞARTLAR TAMAM yasakları (SARTNAME 'Karar', GOREV_10 madde 3). Geri çekilme alımında dayanak burada yeniden bulunur: en yakın
    güçlü ve sınanmış destek. Kapının kullandığı bölge o değilse, uzaksa ya da gün içinde değilmemişse yasaktır. (Eskiden fiyata en
    yakın desteğe bakıyordu; araya bugün aşılmış, alımın dayanmadığı bir seviye girince yanlış alarm veriyordu: TUPRS 05.06.2026.)"""
    import analiz_motoru as AM
    r, kp = a.risk, a.seviyeler["kapilar"]["aktif"]
    if a.piyasa.get("isik") == "kirmizi" or r["ro"] is None or r["ro"] < AM.RO_MIN or kp is None or not kp["onay"]:
        return True
    if kp["ad"] != "geri_cekilme":
        return a.kurulum["tur"] == "geri_cekilme"
    b = next((z for z in a.seviyeler["tum_alt"] if z["guclu"] and z["sinandi"] and z["rol"] == "destek"), None)
    return b is None or abs(b["ana"] - kp["bolge"]["ana"]) > 1e-9 or a.fiyat - b["ana"] > AM.GERI_MAX_ATR * a.atr


def main(gun=250, adim=5, isci=6):
    from olcum.evren import BIST
    toplam, hisseler = {}, {}
    with ProcessPoolExecutor(isci) as ex:
        for sembol, s in ex.map(hisse_karnesi, [(b, gun, adim) for b in BIST]):
            hisseler[sembol] = s
            for k_, v in s.items():
                if isinstance(v, int):
                    toplam[k_] = toplam.get(k_, 0) + v
            print(sembol, s["analiz"], s["karar"], "fark", s["fark2"], "yasak", s["yasak6"], flush=True)
    karar = {}
    for s in hisseler.values():
        for k_, v in s["karar"].items():
            karar[k_] = karar.get(k_, 0) + v
    toplam["karar"] = karar
    toplam["oynat_oran"] = toplam["oynat_degisen"] / max(toplam["oynat_gun"], 1)
    toplam["gidip_gelme_oran"] = toplam["gidip_gelme"] / max(toplam["analiz"], 1)
    out = {"gun": gun, "oynatma_adim": adim, "evren": len(hisseler), "toplam": toplam,
           "ornek_hata": sum((s["ornek_hata"][:3] for s in hisseler.values()), [])[:20]}
    SONUC.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(json.dumps(toplam, ensure_ascii=False, indent=1))
    return out


if __name__ == "__main__":
    g = int(sys.argv[sys.argv.index("--gun") + 1]) if "--gun" in sys.argv else 250
    ad = int(sys.argv[sys.argv.index("--adim") + 1]) if "--adim" in sys.argv else 5
    main(g, ad)
