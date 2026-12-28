"""Aşama 5.5: canlı karneyi her iş günü otomatik biriktirir.

Kullanım: python -m olcum.gunluk_defter            (iş günü akşamı, BIST kapanışından sonra; ~2-4 dakika)

Ne yapar:
  1. Evrendeki her sembol için güncel veriyi indirir, motor.karar()'ı çalıştırır ve tahmin_defteri.csv'ye yazar
     (aynı sembol + aynı veri günü bir kez; defter.deftere_yaz). Böylece canlı karne yalnızca panelde açılan
     hisselerle değil, bütün evrenle ve seçim yanlılığı olmadan birikir.
  2. Hisseler arası sıralamayı (siralama.py) günceller, olcum/sonuclar/siralama.json'daki "son" bölümünü yeniler ve
     her ayın son işlem gününde ilk 5'i siralama_defteri.csv'ye yazar.
  3. Trader analizi olaylarını (trader.olay_serileri: tuzak, geri test, kırılım, ...) son veri günü görüldüyse
     olay_defteri.csv'ye yazar; kanıtlı uyarıların canlıda tutup tutmadığı böyle izlenir (PLAN.md Aşama 6b).
  4. Vadesi dolan kayıtları puanlar ve kısa bir karne yazdırır.
  5. BIST 50 tarayıcıyı çalıştırır, sonucu tarayici_defteri.csv'ye yazar ve 5 iş günü dolan UYGUN kayıtlarını puanlar
     (PLAN.md 35; olcum/sonuclar/tarayici_canli.json).
Bugünün mumu henüz kesinleşmediyse (BIST 18:30 öncesi, ABD seansı sürerken) o gün atılır.
Ay sonu kaydı kaçırıldıysa (o akşam çalışmadı) sonraki çalışmada o günün verisiyle tamamlanır (eksik_ay_sonlari).

Görev Zamanlayıcı bunu doğrudan değil olcum/aksam_gorevi.py üzerinden çalıştırır: pencere açılmaz, yarıda kalırsa ya da
bilgisayar kapalıysa sonra yeniden denenir, aynı akşam iki kez çalışmaz (kurulum: olcum/gorev_kur.ps1).

"""
import csv
import json
import warnings
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

import defter
import islem_defteri as ID
import seviye_ozeti as SO
import senaryo as SN
import motor
import siralama as S
from olcum.evren import BIST, ENDEKS, EVREN, endeks_of
from ozellikler import hazirla

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent.parent
SIRALAMA_DEFTER = KOK / "siralama_defteri.csv"
SIRALAMA_UFUK = 21     # yaklaşık bir ay (işlem günü)
# Sıralama defteri yalnızca piyasa verisinden türeyen bu kolonları tutar (kişisel veri yok; depoya gönderilir).
# kayit: satırın yazıldığı an (İstanbul); ay sonu kaydı sonradan tamamlandıysa bu tarih veri gününden sonradır.
SIRALAMA_ALAN = ["veri_gunu", "sira", "sembol", "puan", "fiyat", "kayit"]
# İlk canlı sıralama ayı Aralık 2026 (31.12.2026 kapanışı). Bundan önceki ay sonları sonradan doldurulmaz.
SIRALAMA_CANLI_BAS = pd.Timestamp("2026-12-01")


def _simdi():
    return datetime.now(timezone.utc) + timedelta(hours=3)


def _indir(sembol, period="5y", interval="1d"):
    for _ in range(3):
        try:
            h = yf.Ticker(sembol).history(period=period, interval=interval, auto_adjust=True)
            h = h[h["Close"].notna()]
            if len(h):
                if interval == "1d":                                  # Yahoo'nun geç ya da eksik verdiği işlem günü
                    from veri import bosluk_doldur
                    h = bosluk_doldur({sembol: h})[sembol]
                return h
        except Exception:
            pass
    return None


def _kesinlesmemisi_at(h, sembol, simdi):
    """Bugünün mumu henüz kapanmadıysa atar."""
    if h is None or not len(h):
        return h
    son = pd.Timestamp(h.index[-1]).date()
    if son == simdi.date():
        kapandi = (simdi.hour, simdi.minute) >= (18, 30) if sembol.endswith(".IS") else False
        if not kapandi:
            return h.iloc[:-1]
    return h


def siralama_deftere_yaz(son_gun, liste, kapanis, dosya=SIRALAMA_DEFTER):
    """Ayın son işlem günü ise ilk ILK_N'i yazar (aynı gün iki kez yazılmaz). Dönüş: yazılan satır sayısı."""
    gun = f"{son_gun:%Y-%m-%d}"
    if dosya.exists():
        eski = pd.read_csv(dosya, dtype=str, encoding="utf-8-sig")
        if (eski["veri_gunu"] == gun).any():
            return 0
    yeni = not dosya.exists()
    alan = SIRALAMA_ALAN if yeni else list(eski.columns)      # eski biçimli dosyada kolon eklenmez
    zaman = f"{_simdi():%Y-%m-%d %H:%M}"
    with open(dosya, "a", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=alan, extrasaction="ignore")
        if yeni:
            w.writeheader()
        for i, (s, puan) in enumerate(liste[:S.ILK_N]):
            w.writerow({"veri_gunu": gun, "sira": i + 1, "sembol": s, "puan": round(puan, 1),
                        "fiyat": round(float(kapanis[s]), 4), "kayit": zaman})
    return min(len(liste), S.ILK_N)


def ay_sonu_mu(gun):
    """Verinin son günü ayın son iş günü mü (hafta içi takvimi; resmî tatiller bilinmez)."""
    gun = pd.Timestamp(gun)
    return gun.month != (gun + pd.offsets.BDay(1)).month


def eksik_ay_sonlari(gunler, son_gun, dosya=SIRALAMA_DEFTER, bas=SIRALAMA_CANLI_BAS):
    """Deftere yazılması gerekirken yazılmamış ay sonu günleri (eskiden yeniye).
    gunler: BIST işlem günleri (veriden). Bir ayın son işlem günü, veride sonraki aydan bir gün görülünce kesinleşir;
    verinin son günü ayın son iş günüyse o gün de ay sonudur. Akşam defteri ay sonu akşamı çalışmadıysa (bilgisayar
    kapalı, yarıda kesildi, veri gecikti) sonraki çalışmada aynı kuralla ve yalnızca o güne kadarki veriyle yazılır."""
    son_gun = pd.Timestamp(son_gun).normalize()
    idx = pd.DatetimeIndex(sorted(set(pd.DatetimeIndex(gunler).normalize())))
    idx = idx[idx <= son_gun]
    aday = [pd.Timestamp(t) for t in S.ay_sonlari(idx) if pd.Timestamp(t).to_period("M") < son_gun.to_period("M")]
    if ay_sonu_mu(son_gun):
        aday.append(son_gun)
    var = set()
    if dosya.exists():
        var = set(pd.read_csv(dosya, dtype=str, encoding="utf-8-sig")["veri_gunu"])
    return [t for t in aday if t >= bas and f"{t:%Y-%m-%d}" not in var]


def ay_sonu_listesi(ozellik, kapanislar, gun):
    """`gun` kapanışındaki sıralama (yalnızca o güne kadarki veriyle) ve deftere yazılacak (sembol, puan), {sembol: kapanış}."""
    gun = pd.Timestamp(gun)
    p = S.puan_tablosu(S.gun_tablosu(ozellik, gun)).dropna(subset=["puan"])
    kap = {}
    for s in p.index:
        c = kapanislar[s][kapanislar[s].index <= gun]
        if len(c):
            kap[s] = float(c.iloc[-1])
    liste = [(s, float(r.puan)) for s, r in p.iterrows() if s in kap]
    return liste, kap


def ay_sonlarini_yaz(ozellik, kapanislar, son_gun, dosya=SIRALAMA_DEFTER, bas=SIRALAMA_CANLI_BAS, yazdir=print):
    """Eksik ay sonu kayıtlarını yazar (bugünkü dahil). Dönüş: [(gün, yazılan satır)]."""
    gunler = sorted({t for x in ozellik.values() for t in x.index})
    out = []
    for t in eksik_ay_sonlari(gunler, son_gun, dosya, bas):
        liste, kap = ay_sonu_listesi(ozellik, kapanislar, t)
        n = siralama_deftere_yaz(t, liste, kap, dosya)
        gec = "" if t == pd.Timestamp(son_gun).normalize() else " (sonradan tamamlandı)"
        yazdir(f"Ay sonu {t:%d.%m.%Y}: sıralama defterine {n} satır yazıldı{gec}: "
               + ", ".join(s.replace(".IS", "") for s, _ in liste[:S.ILK_N]))
        out.append((t, n))
    return out


def siralama_aylari(kapanislar, endeks_c, dosya=SIRALAMA_DEFTER, ufuk=SIRALAMA_UFUK):
    """Her canlı sıralama kaydı (ay) için: seçilen hisseler, ufuk gün sonraki (ya da süren ayda bugüne kadarki) ortalama
    getiri, aynı penceredeki XU100 getirisi ve fark. Kapanıştan kapanışa, maliyetsiz.
    Dönüş: [{gun, semboller, gun_sayisi, tamam, getiri, endeks, fark, hisse: {sembol: getiri}}] (eskiden yeniye)."""
    if not dosya.exists():
        return []
    df = pd.read_csv(dosya, dtype={"veri_gunu": str, "sembol": str}, encoding="utf-8-sig")
    out = []
    for gun, g in df.groupby("veri_gunu"):
        t = pd.Timestamp(gun)
        if t not in endeks_c.index:
            continue
        i = endeks_c.index.get_loc(t)
        k = min(ufuk, len(endeks_c) - 1 - i)
        z = {"gun": gun, "semboller": list(g.sembol), "gun_sayisi": int(k), "tamam": k >= ufuk,
             "getiri": None, "endeks": None, "fark": None, "hisse": {}}
        if k > 0:
            son_t = endeks_c.index[i + k]
            z["endeks"] = float(endeks_c.iloc[i + k] / endeks_c.iloc[i] - 1)
            for s in g.sembol:
                c = kapanislar.get(s)
                if c is None or t not in c.index:
                    continue
                cc = c[c.index <= son_t]
                z["hisse"][s] = float(cc.iloc[-1] / c.loc[t] - 1)
            if z["hisse"]:
                z["getiri"] = float(np.mean(list(z["hisse"].values())))
                z["fark"] = z["getiri"] - z["endeks"]
        out.append(z)
    return out


def siralama_karnesi(kapanislar, endeks_c, dosya=SIRALAMA_DEFTER, ufuk=SIRALAMA_UFUK):
    """Canlı sıralama kayıtlarının ufuk gün sonraki getirisi ve XU100'e göre farkı (yalnızca tamamlanan aylar)."""
    if not dosya.exists():
        return None
    fark = [z["fark"] for z in siralama_aylari(kapanislar, endeks_c, dosya, ufuk) if z["tamam"] and z["fark"] is not None]
    return {"n": len(fark), "ort_fark": float(np.mean(fark)) if fark else None,
            "kazanan": float(np.mean(np.array(fark) > 0)) if fark else None}


CANLI_KARNE = KOK / "olcum" / "sonuclar" / "canli_karne.json"
# Önceden yazılan karar ölçütleri (PLAN.md Aşama 6b ve 5.5). Panel ilerlemeyi bunlara göre gösterir.
OLCUT_OLAY_N = 30          # kanıtlı uyarı: en az 30 canlı kayıt, endekse göre ortalama < 0, beklenen yönde > %50
OLCUT_SIRALAMA_AY = 12     # sıralama: en az 12 ay; ortalama fark > 0 ve endeksi geçtiği ay oranı > %50


def karne_ozeti(kapanislar, endeks_c_bist, endeks_by_sembol, pz=None, olay_dosya=None, siralama_dosya=SIRALAMA_DEFTER,
                senaryo=None, islem=None):
    """Panelin 'Canlı karne' sekmesi için tek sözlük (JSON'a yazılabilir)."""
    import trader as T
    olay_dosya = olay_dosya if olay_dosya is not None else OLAY_DEFTER
    aylar = siralama_aylari(kapanislar, endeks_c_bist, siralama_dosya)
    tam = [z["fark"] for z in aylar if z["tamam"] and z["fark"] is not None]
    kar = olay_karnesi(kapanislar, endeks_by_sembol, olay_dosya)
    olay = []
    for k, z in sorted(kar.items(), key=lambda kv: (not kv[1]["kanitli"], kv[0])):
        tuttu = None
        if z["kanitli"] and z["n"] >= OLCUT_OLAY_N:
            tuttu = bool(z["yon"] * z["fazla"] > 0 and z["beklenen_yonde"] > 0.5)
        olay.append({"anahtar": k, "ad": T.KANIT_ANAHTAR.get(k, k), **z, "olcut_n": OLCUT_OLAY_N, "canlida_tuttu": tuttu})
    s_tuttu = None
    if len(tam) >= OLCUT_SIRALAMA_AY:
        s_tuttu = bool(np.mean(tam) > 0 and np.mean(np.array(tam) > 0) > 0.5)
    return {
        "uretim": _simdi().strftime("%Y-%m-%d %H:%M"),
        "canli_bas": f"{OLAY_CANLI_BAS:%Y-%m-%d}",
        "siralama": {"aylar": aylar, "n": len(tam), "ort_fark": float(np.mean(tam)) if tam else None,
                     "kazanan": float(np.mean(np.array(tam) > 0)) if tam else None, "olcut_ay": OLCUT_SIRALAMA_AY,
                     "canlida_tuttu": s_tuttu, "ufuk": SIRALAMA_UFUK},
        "olay": olay, "olay_ufuk": OLAY_UFUK,
        "tahmin": pz or {},
        "senaryo": senaryo or {},
        "islem_plani": islem or {},
    }


def karne_json_yaz(ozet, dosya=CANLI_KARNE):
    dosya.parent.mkdir(parents=True, exist_ok=True)
    dosya.write_text(json.dumps(ozet, ensure_ascii=False, indent=1, default=float), encoding="utf-8")


OLAY_DEFTER = KOK / "olay_defteri.csv"
OLAY_UFUK = 10         # trader_testi.py'deki ana vade
OLAY_ALAN = ["veri_gunu", "sembol", "olay", "yon", "kanitli", "kapanis"]
OLAY_GERIYE = 5        # veri kaynağı bir günü geç verirse olay kaçmasın: son 5 veri günü taranır (tekrar yazılmaz)
# Canlı sınavın başlangıcı: kurallar 12.12.2026'da 11.12.2026'ya kadarki veriyle ölçüldü; öncesi örneklem içidir.
OLAY_CANLI_BAS = pd.Timestamp("2026-12-12")


def olay_deftere_yaz(sembol, ol, kapanis, ist, dosya=OLAY_DEFTER, bas=OLAY_CANLI_BAS):
    """Son günlerde görülen trader olaylarını yazar (aynı gün + sembol + olay bir kez; `bas` öncesi yazılmaz).
    ol: trader.olay_serileri(...).tail(OLAY_GERIYE) (tarih indeksli bool tablo); kapanis: tarih indeksli kapanış serisi.
    Olay t günü kapanışında yalnızca t'ye kadarki veriyle bulunur; geç yazılması sonucu değiştirmez (puanlama t kapanışından).
    Dönüş: yazılan satır sayısı."""
    import trader as T
    ol = ol[ol.index >= bas]
    kayit = [(t, k) for t, r in ol.iterrows() for k in T.OLAY_YON if k in r.index and bool(r[k])]
    if not kayit:
        return 0
    var = set()
    if dosya.exists():
        eski = pd.read_csv(dosya, dtype=str, encoding="utf-8-sig")
        var = set(zip(eski.veri_gunu, eski.sembol, eski.olay))
    yeni_dosya = not dosya.exists()
    n = 0
    with open(dosya, "a", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=OLAY_ALAN)
        if yeni_dosya:
            w.writeheader()
        for t, k in kayit:
            gun = f"{pd.Timestamp(t):%Y-%m-%d}"
            if (gun, sembol, k) in var:
                continue
            w.writerow({"veri_gunu": gun, "sembol": sembol, "olay": k, "yon": T.OLAY_YON[k],
                        "kanitli": int(bool((ist.get(k) or {}).get("kanitli"))), "kapanis": round(float(kapanis.loc[t]), 4)})
            n += 1
    return n


def olay_karnesi(kapanislar, endeks_by_sembol, dosya=OLAY_DEFTER, ufuk=OLAY_UFUK):
    """Vadesi dolan olay kayıtları: ufuk gün sonraki getiri (kapanıştan kapanışa, maliyet öncesi), aynı penceredeki endekse
    ve aynı gün evrenin ortalamasına göre fark. 'Beklenen yönde' = yön × endekse göre fark > 0.
    Dönüş: {olay: {n, kanitli, yon, fazla, evrene_gore, beklenen_yonde, bekleyen}}"""
    if not dosya.exists():
        return {}
    df = pd.read_csv(dosya, dtype={"veri_gunu": str, "sembol": str, "olay": str}, encoding="utf-8-sig")
    df = df[pd.to_datetime(df.veri_gunu) >= OLAY_CANLI_BAS]

    def getiri(c, t):
        if c is None or t not in c.index:
            return None
        j = c.index.get_loc(t)
        return float(c.iloc[j + ufuk] / c.iloc[j] - 1) if j + ufuk < len(c) else None

    evren_ort = {}
    out = {}
    for _, r in df.iterrows():
        t = pd.Timestamp(r.veri_gunu)
        z = out.setdefault(r.olay, {"n": 0, "kanitli": bool(int(r.kanitli)), "yon": int(r.yon), "_f": [], "_e": [], "bekleyen": 0})
        g = getiri(kapanislar.get(r.sembol), t)
        eg = getiri(endeks_by_sembol.get(r.sembol), t)
        if g is None or eg is None:
            z["bekleyen"] += 1
            continue
        if t not in evren_ort:
            rr = [x for x in (getiri(c, t) for c in kapanislar.values()) if x is not None]
            evren_ort[t] = float(np.mean(rr)) if rr else np.nan
        z["n"] += 1
        z["_f"].append(g - eg)
        z["_e"].append(g - evren_ort[t])
    for z in out.values():
        f, e = np.array(z.pop("_f")), np.array(z.pop("_e"))
        z["fazla"] = float(f.mean()) if len(f) else None
        z["evrene_gore"] = float(np.nanmean(e)) if len(e) else None
        z["beklenen_yonde"] = float((z["yon"] * f > 0).mean()) if len(f) else None
    return out


def olay_karnesi_yaz(kar):
    import trader as T
    if not kar:
        print("Olay defteri: henüz kayıt yok.")
        return
    for k in sorted(kar, key=lambda k: (not kar[k]["kanitli"], k)):
        z = kar[k]
        bas = "KANITLI UYARI" if z["kanitli"] and z["yon"] < 0 else "KANITLI" if z["kanitli"] else "kanıtsız"
        if z["n"]:
            print(f"Olay karnesi [{bas}] {T.KANIT_ANAHTAR.get(k, k)}: {z['n']} kayıt, {OLAY_UFUK} gün sonra endekse göre "
                  f"%{z['fazla'] * 100:+.2f}, evrene göre %{z['evrene_gore'] * 100:+.2f}, beklenen yönde %{z['beklenen_yonde'] * 100:.0f} "
                  f"(bekleyen {z['bekleyen']}).")
        else:
            print(f"Olay karnesi [{bas}] {T.KANIT_ANAHTAR.get(k, k)}: vadesi dolan kayıt yok (bekleyen {z['bekleyen']}).")


def _norm(h):
    x = h.copy()
    idx = pd.DatetimeIndex(x.index)
    x.index = (idx.tz_localize(None) if idx.tz is not None else idx).normalize()
    return x[~x.index.duplicated(keep="last")]


def main():
    simdi = _simdi()
    endeksler = {k: _kesinlesmemisi_at(_indir(v, "10y"), v, simdi) for k, v in ENDEKS.items()}
    if endeksler["BIST"] is None or not len(endeksler["BIST"]):       # endekssiz karne kurulamaz; yarım kayıt yerine sonra yeniden denensin
        raise RuntimeError("BIST 100 fiyatı alınamadı")
    endeks_by = {v: endeksler[k] for k, v in ENDEKS.items()}
    import trader as T
    from gostergeler import gostergeler
    ist = T.istatistik_oku()
    yazilan, olay_n, hata, kapanislar, ozellik = 0, 0, [], {}, {}
    senaryo_n, islem_n, ohlc = 0, 0, {}
    seviye_n = 0
    try:   # BIST100 piyasa ışığı (seviye özeti "iyi fiyat" şartı; karar_dili ile aynı okuma)
        import karar_dili as KD
        piyasa = KD.piyasa_oku(endeks_by.get(ENDEKS["BIST"]))
    except Exception:
        piyasa = None
    # çalıştırıcı (olcum/aksam_gorevi.py) bu özete bakıp çalışmayı başarılı sayar ya da sonra yeniden dener
    ozet = {"toplam": len(EVREN), "veri_yok": [], "son_gun": None, "ay_sonu": [], "tarayici": False}
    for s in EVREN:
        h = _kesinlesmemisi_at(_indir(s), s, simdi)
        if h is None or len(h) < 300:
            hata.append(s)
            ozet["veri_yok"].append(s)
            continue
        e = endeks_by[endeks_of(s)]
        d60 = _indir(s, "5d", "60m")
        try:
            k = motor.karar(h, e, None, d60, sembol=s)
            r = defter.deftere_yaz(s, k, float(h["Close"].iloc[-1]))
            yazilan += r == 1
        except Exception as ex:
            hata.append(f"{s} ({ex})")
            ozet["veri_yok"].append(s)
            continue
        hn = _norm(h)
        kapanislar[s] = hn["Close"]
        try:
            olay_n += olay_deftere_yaz(s, T.olay_serileri(gostergeler(hn)).tail(OLAY_GERIYE), hn["Close"], ist)
        except Exception as ex:
            hata.append(f"{s} olay ({ex})")
        ohlc[s] = hn
        try:   # grafik okuması senaryo defteri (PLAN.md 24)
            senaryo_n += SN.yaz(SN.kayit(s, gostergeler(hn), s.endswith(".IS"))) == 1
        except Exception as ex:
            hata.append(f"{s} senaryo ({ex})")
        try:   # işlem planı v2 defteri (PLAN.md 29): kısa ve uzun vade kararı
            islem_n += max(ID.yaz(ID.kayit(s, gostergeler(hn), s.endswith(".IS"))), 0)
        except Exception as ex:
            hata.append(f"{s} işlem planı ({ex})")
        if s.endswith(".IS"):
            try:   # seviye özeti defteri (PLAN.md 44): ayrı dosya, ayrı sürüm; AL sinyali değil
                seviye_n += max(SO.yaz(SO.kayit(s, gostergeler(hn), piyasa)), 0)
            except Exception as ex:
                hata.append(f"{s} seviye özeti ({ex})")
        if s in BIST:
            try:
                ozellik[s] = hazirla(h, e, seviye=False)
            except Exception as ex:
                hata.append(f"{s} sıralama ({ex})")
    print(f"Tahmin defteri: {yazilan} yeni kayıt ({len(EVREN) - len(hata)} sembol işlendi).")
    print(f"Olay defteri: {olay_n} yeni olay kaydı.")
    print(f"Senaryo defteri: {senaryo_n} yeni okuma kaydı.")
    print(f"İşlem planı v2 defteri: {islem_n} yeni karar kaydı.")
    print(f"Seviye özeti defteri ({SO.SURUM}): {seviye_n} yeni kayıt.")
    if hata:
        print("Atlananlar:", ", ".join(hata))

    # sıralama
    if ozellik:
        son_gun = max(x.index[-1] for x in ozellik.values())
        ozet["son_gun"] = f"{son_gun:%Y-%m-%d}"
        p = S.puan_tablosu(S.gun_tablosu(ozellik, son_gun)).dropna(subset=["puan"])
        kayit = S.son_siralama_oku() or {"gecti": False, "ilk_n": S.ILK_N}
        kayit["son"] = {"tarih": f"{son_gun:%Y-%m-%d}",
                        "liste": [{"sembol": s, "puan": round(float(r.puan), 1)} for s, r in p.iterrows()]}
        S.SONUC_DOSYA.parent.mkdir(parents=True, exist_ok=True)
        S.SONUC_DOSYA.write_text(json.dumps(kayit, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"Sıralama ({son_gun:%d.%m.%Y}) ilk {S.ILK_N}: " + ", ".join(x.replace(".IS", "") for x in p.index[:S.ILK_N]))
        # ayın son iş günü kaydı; kaçırılmış ay sonu varsa (çalışmadı / yarıda kaldı) aynı kuralla tamamlanır
        ozet["ay_sonu"] = [(f"{t:%Y-%m-%d}", n) for t, n in ay_sonlarini_yaz(ozellik, kapanislar, son_gun)]
        try:   # son 12 ayın seçimleri ve süren ayın sonucu (panelde "tutuyor mu?" tablosu)
            from olcum import siralama_aylar as SA
            aylar = SA.aylar_tablosu(ozellik, _norm(endeksler["BIST"]))
            SA.yaz(aylar)
            oz_ = SA.ozet(aylar)
            print(f"Sıralama son {oz_['n']} ay: endeksi geçtiği ay {oz_['gecen']}, ortalama fark "
                  f"{(oz_['ort_fark'] or 0) * 100:+.2f}%.")
        except Exception as ex:
            print("Sıralama ayları güncellenemedi:", ex)

    # karne
    pz = defter.puanla({s: c for s, c in kapanislar.items()})
    for hz, z in pz.items():
        ham = f"%{z['ham_isabet'] * 100:.0f}" if z["ham_isabet"] is not None else "—"
        print(f"Karne {motor.VADE_AD[hz]}: puanlanan nihai karar {z['n']}, kural görüşü {z['ham_n']} (isabet {ham}), "
              f"bekleyen {z['bekleyen']}.")
    endeks_c = {k: _norm(v)["Close"] for k, v in endeksler.items() if v is not None}
    endeks_by_s = {s: endeks_c.get("BIST" if s in BIST else "ABD") for s in kapanislar}
    olay_karnesi_yaz(olay_karnesi(kapanislar, endeks_by_s))
    sk_ = None
    try:
        sk_ = SN.puanla(ohlc, endeks_by_s)
        print(SN.karne_cumlesi(sk_))
    except Exception as ex:
        print("Senaryo karnesi puanlanamadı:", ex)
    ik_ = None
    try:
        ik_ = ID.puanla(ohlc, endeks_by_s)
        print(ID.karne_cumlesi(ik_))
    except Exception as ex:
        print("İşlem planı karnesi puanlanamadı:", ex)
    sk = siralama_karnesi(kapanislar, _norm(endeksler["BIST"])["Close"])
    if sk and sk["n"]:
        print(f"Sıralama karnesi: {sk['n']} ay, ilk {S.ILK_N}'in XU100'e göre ortalama farkı %{sk['ort_fark'] * 100:+.2f}, "
              f"endeksi geçtiği ay oranı %{sk['kazanan'] * 100:.0f}.")
    try:   # panelin 'Canlı karne' sekmesi bu dosyayı okur (ağ gerektirmez)
        karne_json_yaz(karne_ozeti(kapanislar, _norm(endeksler["BIST"])["Close"], endeks_by_s, pz, senaryo=sk_, islem=ik_))
        print(f"Canlı karne yazıldı: {CANLI_KARNE.relative_to(KOK)}")
    except Exception as ex:
        print("Canlı karne yazılamadı:", ex)
    try:   # BIST 50 tarayıcı (PLAN.md 35): tara, tarayici_defteri.csv'ye yaz, 5 iş günü dolanları puanla
        import tarayici as TR
        ozet["tarama"] = TR.aksam_calis(simdi)[0]      # bildirim adımı (bildirim.py) aynı taramayı kullanır
        ozet["tarayici"] = True
    except Exception as ex:
        print("BIST 50 tarayıcı defteri yazılamadı:", ex)
    try:   # kısa vade (tepki_motoru) ve analist planı canlı defterleri: ikisi de aynı taze veriyle (olcum/analist_defteri.py)
        from olcum import analist_defteri as AD
        AD.aksam(simdi)
    except Exception as ex:
        print("Kısa vade / analist defteri yazılamadı:", ex)
    print("Yatırım tavsiyesi değildir.")
    return ozet


if __name__ == "__main__":
    main()
