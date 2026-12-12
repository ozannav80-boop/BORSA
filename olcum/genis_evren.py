"""Aşama 7: hisseler arası sıralamanın GENİŞ BIST evreninde yeniden testi → RAPOR_7_GENIS_EVREN.md

Kullanım: python -m olcum.genis_evren            (ilk sefer ~200 hissenin verisini indirir, birkaç dakika)
          python -m olcum.genis_evren --yenile   (veriyi yeniden indirir)

Neden: RAPOR_5'te sıralama kuralı geçti ama evren BUGÜNÜN BIST30'uydu. Geçmişte çok yükselip büyüyen hisseler listede,
küçülenler yok (hayatta kalma yanlılığı); bu yanlılık en çok momentum sıralamasını iyi gösterir.

Yöntem (ölçmeden ÖNCE yazıldı, 12.12.2026):
  - Evren: Borsa İstanbul'da 2018–2026 arasında işlem görmüş ~200 hisse (bugün endekste olmayanlar dahil).
  - Her ay sonunda, O GÜNE KADARKİ veriyle, son 60 günün medyan TL işlem hacmine göre en likit 100 hisse seçilir
    (o günün BIST100'üne yakın bir evren; geleceği görmez). En az 1 yıllık verisi olmayan hisse sıralanmaz.
  - Sıralama kuralı DEĞİŞTİRİLMEDİ: siralama.py'deki beş işaret, eşit ağırlık, en güçlü 5 hisse, bir ay tutma.
  - Maliyet gidiş-dönüş %0,30; daha küçük hisselerde kayma büyük olabileceği için %0,60 senaryosu da gösterilir.
  - Kıyaslar: XU100 ve aynı ayın likit-100 evreninin eşit ağırlıklı ortalaması.
  Geçme şartı (RAPOR_5 ile aynı): geliştirme (2018–2023) ve doğrulama (2024 – 10.12.2025) dönemlerinin ikisinde de
  maliyet sonrası aylık ortalama fazla getiri hem XU100'e hem eşit ağırlıklı evrene karşı pozitif, ve doğrulamada
  yıllık getiri XU100'den yüksek. Son 12 ay ayrıca gösterilir.
  Bilgi amaçlı sağlamlık: likit-50 evreni, en güçlü 10 hisse, %0,60 maliyet.
Kalan yanlılık: borsadan tamamen çıkmış (kote olmayan) hisselerin verisi yfinance'te yok; bu yüzden yanlılık azalır ama
sıfırlanmaz.
"""
import json
import sys
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

import siralama as S
from olcum.altyapi import md_tablo, portfoy_ozet, supheli_gunler, tarih_bootstrap, yuzde
from olcum.evren import BIST, GIDIS_DONUS, OLCUM_BAS, donem
from olcum.siralama_testi import endeks_aylik
from olcum.veri_indir import BASLANGIC, ONBELLEK, _dosya, _temizle, yukle
from ozellikler import hizala, normalize
from rejim import rejim_serisi

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
RAPOR = KOK / "RAPOR_7_GENIS_EVREN.md"
SONUC = KOK / "sonuclar" / "genis_evren.json"
LIKIT_N = 100
LIKIT_GUN = 60
MIN_GUN = 260

# 2018–2026 arasında Borsa İstanbul'da işlem görmüş hisseler (bugün endeks dışı olanlar bilerek dahil).
# Yanlış ya da veri vermeyen semboller indirmede atlanır.
GENIS = sorted(set(x.replace(".IS", "") for x in BIST) | set("""
ADEL ADESE AEFES AFYON AGHOL AGROT AGYO AHGAZ AKBNK AKCNS AKENR AKFGY AKGRT AKSA AKSEN AKSGY ALARK ALBRK ALCTL ALFAS
ALGYO ALKIM ALTNY ANELE ANHYT ANSGR ARCLK ARDYZ ARENA ASELS ASTOR ASUZU ATAKP AVGYO AVOD AYCES AYDEM AYEN AYGAZ BAGFS
BAKAB BANVT BARMA BASGZ BERA BEYAZ BFREN BIENY BIMAS BINHO BIOEN BIZIM BJKAS BLCYT BMSTL BNTAS BOBET BORLS BORSK BOSSA
BRISA BRKSN BRSAN BRYAT BSOKE BTCIM BUCIM BURCE CANTE CATES CCOLA CELHA CEMAS CEMTS CIMSA CLEBI CRFSA CUSAN CVKMD CWENE
DAGHL DAPGM DARDL DENGE DERHL DERIM DESA DESPC DEVA DGATE DGNMO DITAS DMSAS DOAS DOCO DOGUB DOHOL DOKTA DURDO DYOBY
DZGYO EBEBK ECILC ECZYT EDATA EGEEN EGEPO EGGUB EGPRO EGSER EKGYO EKSUN ELITE EMKEL ENERY ENJSA ENKAI ENSRI ENTRA EPLAS
ERBOS ERCB EREGL ESCAR ESCOM ESEN EUPWR EUREN FADE FENER FLAP FMIZP FONET FORMT FORTE FROTO FZLGY GARAN GEDIK GEDZA
GENIL GENTS GEREL GESAN GLBMD GLRYH GLYHO GOKNR GOLTS GOODY GOZDE GRSEL GSDDE GSDHO GSRAY GUBRF GWIND HALKB HATEK HEDEF
HEKTS HKTM HLGYO HTTBT HUBVC HUNER ICBCT IEYHO IHAAS IHEVA IHGZT IHLAS IHLGM IHYAY IMASM INDES INFO INGRM INTEM INVEO
INVES IPEKE ISCTR ISDMR ISFIN ISGSY ISGYO ISKPL ISMEN IZENR IZFAS IZMDC JANTS KAREL KARSN KARTN KATMR KAYSE KCAER KCHOL
KENT KERVT KFEIN KGYO KIMMR KLGYO KLKIM KLMSN KLRHO KLSER KMPUR KNFRT KONKA KONTR KONYA KOPOL KORDS KOZAA KOZAL KRDMA
KRDMB KRDMD KRGYO KRONT KRPLS KRSTL KRVGD KTLEV KUTPO KZBGY LIDER LIDFA LINK LKMNH LMKDC LOGO LRSHO LUKSK MAALT MACKO
MAGEN MAKIM MAKTK MANAS MARKA MARTI MAVI MEDTR MEGAP MEPET MERCN MERIT MERKO METRO MGROS MIATK MNDRS MOBTL MPARK MRGYO
MRSHL MSGYO MTRKS NATEN NETAS NIBAS NTGAZ NTHOL NUGYO NUHCM OBASE ODAS ODINE ONCSM ORGE ORMA OSMEN OSTIM OTKAR OYAKC
OYLUM OYYAT OZGYO OZKGY OZRDN PAGYO PAMEL PAPIL PARSN PASEU PCILT PEKGY PENGD PENTA PETKM PETUN PGSUS PINSU PKART PKENT
PNLSN PNSUT POLHO POLTK PRDGS PRKAB PRKME PRZMA PSDTC PSGYO QUAGR RALYH RAYSG REEDR RNPOL RODRG RTALB RUBNS RYGYO RYSAS
SAFKR SAHOL SAMAT SANEL SANFM SANKO SARKY SASA SAYAS SDTTR SEGYO SEKFK SEKUR SELEC SELGD SELVA SEYKM SILVR SISE SKBNK
SKTAS SMART SMRTG SNGYO SNICA SNKRN SNPAM SODSN SOKE SOKM SONME SRVGY SUMAS SUNTK SURGY SUWEN TABGD TARKM TATEN TATGD
TAVHL TBORG TCELL TDGYO TEKTU TERA TETMT TEZOL TGSAS THYAO TKFEN TKNSA TLMAN TMPOL TMSN TNZTP TOASO TRCAS TRGYO TRILC
TSGYO TSKB TSPOR TTKOM TTRAK TUCLK TUKAS TUPRS TUREX TURGG TURSG UFUK ULAS ULKER ULUFA ULUSE ULUUN UNLU USAK VAKBN VAKFN
VAKKO VANGD VBTYZ VERTU VERUS VESBE VESTL VKFYO VKGYO VKING YAPRK YATAS YAYLA YEOTK YESIL YGGYO YKBNK YKSLN YONGA
YUNSA YYAPI YYLGD ZEDUR ZOREN ZRGYO
""".split()))
GENIS = [s + ".IS" for s in GENIS]


def indir_hepsi(yenile=False):
    """Eksik sembolleri tek toplu yfinance çağrısıyla indirir, sembol başına önbelleğe yazar."""
    import yfinance as yf
    eksik = [s for s in GENIS if yenile or not _dosya(s, "1d").exists()]
    for i in range(0, len(eksik), 60):
        parca = eksik[i:i + 60]
        print(f"İndiriliyor {i + 1}–{i + len(parca)} / {len(eksik)}", flush=True)
        try:
            ham = yf.download(parca, start=BASLANGIC, auto_adjust=True, group_by="ticker", threads=True, progress=False)
        except Exception as e:
            print("  toplu indirme hatası:", e)
            continue
        for s in parca:
            try:
                df = _temizle(ham[s].copy()) if s in ham.columns.get_level_values(0) else None
            except Exception:
                df = None
            if df is not None and len(df) > 50:
                ONBELLEK.mkdir(parents=True, exist_ok=True)
                df.to_parquet(_dosya(s, "1d"))


def ozellik_hafif(d, endeks):
    """Sıralama için gereken işaretler (ozellikler.hazirla ile aynı tanımlar) + likidite."""
    x = normalize(d)
    c = x["Close"]
    r = rejim_serisi(x)
    ec = hizala(normalize(endeks)["Close"], x.index)
    out = pd.DataFrame(index=x.index)
    out["Open"], out["Close"] = x["Open"], c
    out["MOM_12_1"] = c.shift(21) / c.shift(252) - 1
    out["RS126"] = c.pct_change(126) - ec.pct_change(126)
    out["EGIM200"], out["ADX"], out["ATR_YUZDE"] = r["EGIM200"], r["ADX"], r["ATR_YUZDE"]
    out["TL_HACIM"] = (c * x["Volume"]).rolling(LIKIT_GUN, min_periods=40).median()
    out["GUN"] = np.arange(1, len(x) + 1)
    return out


def oku_hepsi():
    endeks = yukle("XU100.IS")
    oz, sup = {}, {}
    for s in GENIS:
        f = _dosya(s, "1d")
        if not f.exists():
            continue
        d = pd.read_parquet(f)
        if len(d) < MIN_GUN or d["Volume"].sum() <= 0:
            continue
        oz[s] = ozellik_hafif(d, endeks)
        sup[s] = pd.Series(supheli_gunler(oz[s], s), index=oz[s].index)
    return oz, sup, endeks


def likit_evren(oz, a, n):
    """a gününde (o güne kadarki veriyle) en likit n hisse; en az MIN_GUN günlük geçmiş şartı."""
    v = {}
    for s, x in oz.items():
        x = x[x.index <= a]
        if x.empty or (a - x.index[-1]).days > 7 or x["GUN"].iloc[-1] < MIN_GUN:
            continue
        h = x["TL_HACIM"].iloc[-1]
        if np.isfinite(h) and h > 0:
            v[s] = h
    return list(pd.Series(v).sort_values(ascending=False).index[:n])


def aylik_getiri_tablosu(oz, sup, ay):
    G = {}
    for s, x in oz.items():
        o = x["Open"]
        r = []
        for i in range(len(ay) - 1):
            a, b = ay[i], ay[i + 1]
            gir, cik = o[o.index > a], o[o.index > b]
            if gir.empty or cik.empty or (gir.index[0] - a).days > 7 or (cik.index[0] - b).days > 7:
                r.append(np.nan)
                continue
            p = sup[s][(sup[s].index > a) & (sup[s].index <= cik.index[0])]
            r.append(np.nan if p.any() else float(cik.iloc[0] / gir.iloc[0] - 1))
        G[s] = r
    return pd.DataFrame(G, index=ay[:-1])


def portfoy(oz, G, evrenler, ilk_n=S.ILK_N, maliyet=GIDIS_DONUS):
    out, ew, secim, onceki = [], [], [], set()
    for a in G.index:
        ev = evrenler[a]
        tab = S.gun_tablosu({s: oz[s] for s in ev}, a)
        p = S.puan_tablosu(tab).dropna(subset=["puan"])
        sec = list(p.index[:ilk_n])
        r = G.loc[a, sec].dropna()
        brut = float(r.mean()) if len(r) else np.nan
        degisen = len(set(sec) - onceki) / max(len(sec), 1)
        c = maliyet / 2 * (1 if not onceki else 2 * degisen)
        out.append(brut - c if np.isfinite(brut) else np.nan)
        ew.append(float(G.loc[a, ev].mean()))
        secim.append(sec)
        onceki = set(sec)
    return pd.Series(out, index=G.index), pd.Series(ew, index=G.index), secim


def donem_ozet(p, ew, xu):
    out = {}
    for dn in ("gelistirme", "dogrulama", "son_sinav"):
        m = [donem(a) == dn for a in p.index]
        pp, ee, xx = p[m], ew[m], xu.reindex(p.index)[m]
        fx, fe = (pp - xx).dropna(), (pp - ee).dropna()
        bx = tarih_bootstrap(fx.values, fx.index, kume="M") if len(fx) >= 5 else {}
        be = tarih_bootstrap(fe.values, fe.index, kume="M") if len(fe) >= 5 else {}
        out[dn] = {"portfoy": portfoy_ozet(pp), "esit": portfoy_ozet(ee), "xu100": portfoy_ozet(xx),
                   "fazla_xu": float(fx.mean()) if len(fx) else None, "fazla_xu_alt": bx.get("alt"), "fazla_xu_ust": bx.get("ust"),
                   "fazla_ew": float(fe.mean()) if len(fe) else None, "fazla_ew_alt": be.get("alt"), "fazla_ew_ust": be.get("ust")}
    return out


def gecti_mi(oz_):
    g, v = oz_["gelistirme"], oz_["dogrulama"]
    return bool(all(x is not None and x > 0 for x in (g["fazla_xu"], g["fazla_ew"], v["fazla_xu"], v["fazla_ew"]))
                and v["portfoy"].get("yillik", -9) > v["xu100"].get("yillik", 9))


def main():
    if "--yenile" in sys.argv or not any(_dosya(s, "1d").exists() for s in GENIS if s not in BIST):
        indir_hepsi(yenile="--yenile" in sys.argv)
    oz, sup, endeks = oku_hepsi()
    print(f"Verisi olan hisse: {len(oz)}")
    takvim = normalize(endeks).index
    ay = S.ay_sonlari(takvim[takvim >= OLCUM_BAS])
    G = aylik_getiri_tablosu(oz, sup, ay)
    xu = endeks_aylik(G.index, normalize(endeks)["Open"])
    evren100 = {a: likit_evren(oz, a, LIKIT_N) for a in G.index}
    evren50 = {a: ev[:50] for a, ev in evren100.items()}
    senaryo = {
        "likit100_ilk5": portfoy(oz, G, evren100),
        "likit100_ilk5_maliyet060": portfoy(oz, G, evren100, maliyet=0.006),
        "likit100_ilk10": portfoy(oz, G, evren100, ilk_n=10),
        "likit50_ilk5": portfoy(oz, G, evren50),
    }
    sonuc = {k: donem_ozet(p, ew, xu) for k, (p, ew, _) in senaryo.items()}
    gecti = gecti_mi(sonuc["likit100_ilk5"])
    # yıllar
    p, ew, sec = senaryo["likit100_ilk5"]
    yil = pd.DataFrame({"p": p, "ew": ew, "xu": xu.reindex(p.index)}).groupby(p.index.year).apply(lambda g: (1 + g).prod() - 1)
    # dışarıdan gelen (bugün BIST30 listemizde olmayan) seçimlerin payı
    bist30 = set(BIST)
    dis_pay = float(np.mean([np.mean([s not in bist30 for s in x]) for x in sec if x]))
    # bugünkü liste (önbellekteki son veri)
    son = max(x.index[-1] for x in oz.values())
    ev_son = likit_evren(oz, son, LIKIT_N)
    bugun = S.puan_tablosu(S.gun_tablosu({s: oz[s] for s in ev_son}, son)).dropna(subset=["puan"])
    SONUC.parent.mkdir(parents=True, exist_ok=True)
    SONUC.write_text(json.dumps({
        "tarih": datetime.now().strftime("%d.%m.%Y"), "gecti": gecti, "hisse_sayisi": len(oz), "likit_n": LIKIT_N,
        "dis_pay": dis_pay,
        "ozet": {k: {dn: {kk: vv for kk, vv in d.items() if kk.startswith("fazla")} | {"yillik": d["portfoy"].get("yillik"),
                                                                                         "xu_yillik": d["xu100"].get("yillik")}
                     for dn, d in v.items()} for k, v in sonuc.items()},
        "son": {"tarih": f"{son:%Y-%m-%d}", "liste": [{"sembol": s, "puan": round(float(r.puan), 1)} for s, r in bugun.iterrows()]},
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    rapor_yaz(sonuc, gecti, yil, len(oz), dis_pay, bugun, son, sec[-1] if sec else [])
    for k, v in sonuc.items():
        print(k, {dn: (yuzde(d["fazla_xu"], 2, True) if d["fazla_xu"] is not None else "—") for dn, d in v.items()})
    print("GEÇTİ" if gecti else "GEÇMEDİ", "· Rapor:", RAPOR)


def _y(x, nd=2):
    return "—" if x is None or not np.isfinite(x) else yuzde(x, nd, isaret=True)


def rapor_yaz(sonuc, gecti, yil, n_hisse, dis_pay, bugun, son, son_secim):
    AD = {"gelistirme": "Geliştirme (2018–2023)", "dogrulama": "Doğrulama (2024 – 10.12.2025)", "son_sinav": "Son 12 ay"}
    L = ["# Rapor 7: Sıralama kuralı geniş BIST evreninde", "",
         f"Üretim: {datetime.now():%Y-%m-%d %H:%M} · `python -m olcum.genis_evren` · verisi olan {n_hisse} BIST hissesi.", "",
         "**Neden:** RAPOR_5'teki sıralama testi bugünün BIST30 hisseleriyle yapıldı (hayatta kalma yanlılığı). Burada her ay "
         f"sonunda, o güne kadarki veriyle en likit {LIKIT_N} hisse seçilir (o günkü BIST100'e yakın); bugün endekste olmayan "
         "hisseler de dahildir. Kural değiştirilmedi. Kote olmaktan tamamen çıkmış hisselerin verisi olmadığı için yanlılık "
         "azalır ama sıfırlanmaz.", "",
         "**Geçme şartı (önceden yazıldı, RAPOR_5 ile aynı):** geliştirme ve doğrulamada aylık fazla getiri hem XU100'e hem "
         "eşit ağırlıklı likit-100 evrenine karşı pozitif; doğrulamada yıllık getiri XU100'den yüksek.", "",
         f"## Sonuç: **{'GEÇTİ' if gecti else 'GEÇMEDİ'}**", ""]
    sat = []
    for k, ad in (("likit100_ilk5", "Likit-100, en güçlü 5 (ana test)"), ("likit100_ilk5_maliyet060", "Aynısı, maliyet %0,60"),
                  ("likit100_ilk10", "Likit-100, en güçlü 10"), ("likit50_ilk5", "Likit-50, en güçlü 5")):
        for dn in ("gelistirme", "dogrulama", "son_sinav"):
            d = sonuc[k][dn]
            sat.append([ad, AD[dn], _y(d["portfoy"].get("yillik"), 1), _y(d["xu100"].get("yillik"), 1), _y(d["esit"].get("yillik"), 1),
                        f"{_y(d['fazla_xu'])} ({_y(d['fazla_xu_alt'])} … {_y(d['fazla_xu_ust'])})",
                        f"{_y(d['fazla_ew'])} ({_y(d['fazla_ew_alt'])} … {_y(d['fazla_ew_ust'])})",
                        _y(d["portfoy"].get("en_buyuk_dusus"), 1)])
    L.append(md_tablo(sat, ["Senaryo", "Dönem", "Yıllık", "XU100 yıllık", "Eşit ağırlık yıllık",
                            "Aylık fazla (XU100'e göre, %90 aralık)", "Aylık fazla (eşit ağırlığa göre, %90 aralık)", "En büyük düşüş"]))
    L += ["", f"Seçilen hisselerin ortalama %{dis_pay * 100:.0f}'ı bugünkü BIST30 listemizde (eski test evreni) yok.", "",
          "## Yıllara göre (ana test, maliyet sonrası, nominal TL)", ""]
    L.append(md_tablo([[str(y), _y(r.p, 1), _y(r.xu, 1), _y(r.ew, 1), _y(r.p - r.xu, 1)] for y, r in yil.iterrows()],
                      ["Yıl", "En güçlü 5", "XU100", "Eşit ağırlık", "Fark (XU100'e göre)"]))
    L += ["", f"## Bugünkü sıralama (likit-100, {son:%d.%m.%Y}, ilk 20)", ""]
    L.append(md_tablo([[i + 1, s.replace(".IS", ""), f"{r.puan:.0f}"] for i, (s, r) in enumerate(bugun.head(20).iterrows())],
                      ["Sıra", "Hisse", "Puan"]))
    L += ["", "Son ay sonu seçimi: " + ", ".join(s.replace(".IS", "") for s in son_secim), "",
          "Yatırım tavsiyesi değildir. Geçmiş sonuçlar geleceği garanti etmez."]
    RAPOR.write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
