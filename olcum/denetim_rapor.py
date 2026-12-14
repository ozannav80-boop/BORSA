"""olcum/RAPOR_DENETIM.md yazımı (14.12.2026 denetimi). Sayılar yalnız JSON'lardan: denetim.json (RAPOR_29 sınamaları),
denetim_ilk5.json (aylık ilk-5 yeniden ölçümü) ve eski raporların istatistik JSON'ları."""
import json
from pathlib import Path

import numpy as np

KOK = Path(__file__).resolve().parent
S = KOK / "sonuclar"
RAPOR = KOK / "RAPOR_DENETIM.md"


def _j(ad):
    try:
        return json.loads((S / ad).read_text(encoding="utf-8"))
    except Exception:
        return None


def y(x, nd=1, isaret=True):
    if x is None or not isinstance(x, (int, float)) or not np.isfinite(x):
        return "—"
    return (f"%{x * 100:+.{nd}f}" if isaret else f"%{x * 100:.{nd}f}").replace(".", ",").replace("-", "−")


def _tablo(bas, satir):
    return ["| " + " | ".join(bas) + " |", "|" + "---|" * len(bas), *["| " + " | ".join(map(str, r)) + " |" for r in satir]]


def ilk5_tablo(o, bolme, donemler, yapilar):
    from olcum.denetim_ilk5 import EVREN_AD, KAYMA_AD, VERI_AD
    sat = []
    for ad in yapilar:
        ev, vr, ky = ad.split("|")
        for dk, dad in donemler.items():
            d = o["yapilandirma"][ad][bolme][dk]
            if not d.get("ay"):
                continue
            sat.append([f"{EVREN_AD[ev]}, {VERI_AD[vr]}, {KAYMA_AD[ky]}", dad, d["ay"], y(d["yillik"]), y(d["xu100_yillik"]),
                        y(d["fark_xu"], 2), y(d["fark_esit"], 2), y(d["gecti_oran"], 0, False), y(d["usd_yillik"]),
                        y(d["xu100_usd_yillik"]), y(d["rastgele_yuzdelik"], 0, False)])
    return _tablo(["Yapılandırma", "Dönem", "Ay", "TL yıllık", "XU100 yıllık", "Aylık fark (XU100)", "Aylık fark (eşit ağırlık)",
                   "Endeksi geçtiği ay", "USD yıllık", "XU100 USD yıllık", "Rastgele 5'e göre yüzdelik"], sat)


def eski_raporlar(adim):
    """Pivot düzeltmesi gerekmedi; fiyat adımı eklenince olay ve taban aynı ölçüde düşer. Doğrulama dönemi değerleri."""
    sat = []
    k = float(np.mean([v for yil, v in adim.items() if yil in ("2024", "2025", 2024, 2025)])) if adim else np.nan

    def ekle(ad, olay, taban, karar):
        sat.append([ad, "gerekmedi", y(olay, 2), y(taban, 2), y(olay - k, 2) if olay is not None else "—", karar])

    for dosya, ad in (("grafik_okuma_istatistik.json", "Grafik okuma v1 (RAPOR_24)"),
                      ("grafik_okuma_v2_istatistik.json", "Grafik okuma v2 (RAPOR_25)"),
                      ("grafik_okuma_v3_istatistik.json", "Grafik okuma v3 (RAPOR_26)")):
        j = _j(dosya)
        if j:
            ekle(ad, j["dogrulama"]["olay"]["fazla"], j["dogrulama"]["taban"]["fazla"], "GEÇMEDİ → GEÇMEDİ")
    j = _j("plan_karti_istatistik.json")
    if j:
        for kod, ad in (("1", "ŞİMDİ ALINABİLİR"), ("2", "ŞU OLURSA AL"), ("3", "KIRILIMDA AL")):
            ekle(f"Plan kartı: {ad} (RAPOR_27)", j["dogrulama"][kod]["fazla"], j["dogrulama"]["taban"]["fazla"], "GEÇMEDİ → GEÇMEDİ")
    j = _j("islem_plani_istatistik.json")
    if j:
        for vade in ("kisa", "uzun"):
            for kod, ad in (("simdi_al", "şimdi al"), ("bekleme_emri", "şu olursa al"), ("kirilimda_al", "kırılımda al")):
                ekle(f"İşlem planı {'kısa' if vade == 'kisa' else 'uzun'} vade: {ad} (RAPOR_28)",
                     j[vade]["dogrulama"][kod]["fazla"], j[vade]["dogrulama"]["taban"]["fazla"], "GEÇMEDİ → GEÇMEDİ")
    return k, _tablo(["Rapor", "Pivot düzeltmesi", "Doğrulamada XU100'e göre (eski)", "Rastgele gün tabanı (eski)",
                      "Fiyat adımı eklenince (yaklaşık)", "Sonuç"], sat)


def yaz(o):
    from olcum.denetim_ilk5 import ESKI_DONEM, YENI_DONEM
    dn = _j("denetim.json") or {}
    Y = o["yapilandirma"]
    ana, eski = Y["tarihsel|duz|adim"], Y["eski31|ham|eski"]
    adim = o.get("adim_maliyeti", {})
    k, eski_tab = eski_raporlar(adim)
    sic = dn.get("sicramalar", [])
    evr = [s for s in sic if s.get("evrende")]
    gecen = sum(1 for s in dn.get("sinamalar", []) if not s.get("sorun"))
    L = ["# RAPOR DENETİM — veri ve geleceği görme denetimi (14.12.2026)", "",
         f"Üretim: {o['tarih']}. Yeni kural yok; yalnız denetim. Ön kayıt: PLAN.md madde 34 (commit `1fcd493`, ölçümden önce). "
         "Ayrıntılı sınama tabloları: RAPOR_29_DENETIM.md (13.12.2026). `motor.karar()` ve canlı karne değişmedi.", "",
         "## Kısa cevap", "",
         f"- **Hata var mıydı?** Evet, iki veri hatası ve bir eksik: (1) eski ölçümlerin evreni bugünün büyük hisseleriydi "
         f"(hayatta kalma yanlılığı); (2) yfinance verisinde {len(sic)} tane düzeltilmemiş bedelsiz/bölünme günü var "
         f"({len(evr)} tanesi ölçüm evreninde); (3) eski altyapıda kayma fiyat adımıyla değil sabit %0,05 ile hesaplanıyordu. "
         "Geleceği görme hatası **yok**: pivotlar onay gününde kullanılıyor, giriş ertesi gün açılışta.",
         f"- **Eski sonuçlar değişti mi?** Grafik okuma v1–v3, plan kartı ve işlem planı sonuçları değişmedi (zaten "
         f"tutmuyorlardı; fiyat adımı onları biraz daha kötüleştirir). Aylık ilk-5'in **geçmiş başarısı küçüldü**: eski ölçüm "
         f"doğrulamada aylık {y(eski['eski_donem']['dogrulama']['fark_xu'], 2)} fark buluyordu, düzeltilmiş ölçüm "
         f"{y(ana['eski_donem']['dogrulama']['fark_xu'], 2)}.",
         f"- **Aylık ilk-5 hâlâ geçiyor mu?** Ön kayıtlı şarta göre (eski ölçümün kendi şartı ve dönem bölmesi): **{o['karar']}**. "
         f"Ama sağlam değil: aynı şart yılları Aşama 2–3'teki gibi bölünce (doğrulama 2023–2024) "
         f"{'geçiyor' if ana['yeni_sart'] else '**geçmiyor**'}; 2023–2024'te aylık fark "
         f"{y(ana['yeni_donem']['dogrulama']['fark_xu'], 2)}, rastgele 5 hisseye göre yüzdelik "
         f"{y(ana['yeni_donem']['dogrulama']['rastgele_yuzdelik'], 0, False)}. Sonuç hangi yılların doğrulama sayıldığına bağlı.", "",
         "## a) Hayatta kalma yanlılığı", "",
         "**Evet, 31 hisselik evren bugünün listesinden** (`olcum/evren.py`: \"bugünkü büyük ve likit hisseler\"). Resmi yıl başı "
         "BIST30/BIST50 bileşen listeleri makine okunur biçimde bulunamadığı için `olcum/evren_tarihce.csv` her yıl başında o güne "
         "kadarki 60 günlük medyan TL işlem hacmine göre en likit 30 ve 50 hisseyle kuruldu (resmi endekse yakın, birebir değil; "
         f"borsadan çıkmış hisseler hâlâ yok). Yıllık listelerin birleşimi {dn.get('tarihce_bist30_birlesim', '—')} hisse.", "",
         *_tablo(["Yıl", "Bugünkü 31'den o yılın likit-30'unda olan", "O yıl listede olmayan bugünkü hisseler"],
                 [[r["yil"], r["bugunku_31_icinden"], ", ".join(r["o_yil_listede_olmayan"])] for r in dn.get("ortusme", [])]),
         "", "### Aylık ilk-5: eski ve yeni evren yan yana (eski dönem bölmesi)", "",
         *ilk5_tablo(o, "eski_donem", ESKI_DONEM, ["eski31|ham|eski", "tarihsel|ham|eski"]), "",
         "## b) Kurumsal işlemler (tek günde %−35'ten büyük düşüş / %+50'den büyük artış)", "",
         "Borsa İstanbul'da günlük fiyat sınırı ±%10 olduğu için bu büyüklükte tek günlük hareket ya yansıtılmamış bedelsiz/bölünme "
         "ya da veri hatasıdır.", "",
         *_tablo(["Hisse", "Gün", "Tek gün", "yfinance bölünme kaydı", "Teşhis", "Ölçüm evreninde"],
                 [[s["sembol"][:-3], s["tarih"], y(s["getiri"]), s.get("yf_bolunme", "—"), s["teshis"],
                   "evet" if s.get("evrende") else "hayır"] for s in sorted(sic, key=lambda s: (not s.get("evrende"), s["sembol"]))]),
         "", f"Temettü: veri `auto_adjust=True` ile temettüye göre düzeltilmiş geliyor; tek günde %−35 eşiğini aşan temettü "
         "düzeltme hatası görülmedi (listedeki bütün olaylar bedelsiz/bölünme büyüklüğünde).",
         "Düzeltme: kalıcı sıçramalarda o günden önceki fiyatlar oranla geriye doğru düzeltildi (ölçüm kopyası, "
         "`olcum/veri_duzelt.py`; canlı veri değişmedi). Etkisi — aylık ilk-5, ham ve düzeltilmiş veri yan yana:", "",
         *ilk5_tablo(o, "eski_donem", ESKI_DONEM, ["eski31|ham|eski", "eski31|duz|eski", "tarihsel|ham|eski", "tarihsel|duz|eski"]),
         "", "Beklenen etki: düzeltilmemiş bir bedelsiz, hisseyi 12 ay boyunca \"sert düşmüş\" gösterir ve sıralama onu listeden "
         "düşürebilir. Gerçekte: ham ve düzeltilmiş veriyle ilk-5 listesi " + ", ".join(
             f"{'bugünkü 31' if e == 'eski31' else 'tarihsel likit-30'} evreninde {o.get('ay_sayisi', '—')} "
             f"ayın {v} tanesinde farklı" for e, v in (o.get("liste_farki") or {}).items()) + ". Düzeltilen hisseler "
         "düzeltmeden sonra da listenin dibindeydi (gerçekten düşen hisselerdi), bu yüzden seçim değişmedi; küçük farklar yalnız "
         "eşit ağırlıklı evrende (bedelsiz gününü içeren hisse-ay ham veride ölçüm dışı kalıyor):", "",
         *_tablo(["Hisse", "Sıçrama günü", "Ay sonu", "Sıra (ham)", "Sıra (düzeltilmiş)", "Evren"],
                 [[r["sembol"][:-3], r["sicrama"], r["ay"], r["ham"], r["duz"], r["evren"]] for r in o.get("duzeltilen_siralari", [])]),
         "",
         "## c) Pivotlar ve destek/direnç: onay günü", "",
         f"Her fonksiyon tam veriyle ve kesilmiş veriyle hesaplandı ({len(dn.get('sinamalar', []))} sınama, {gecen} tanesi geçti): "
         "pivot i günü değil, sağında n mum oluştuktan sonra (i + n) kullanılıyor; ölçümler planı o güne kadar kesilmiş veriyle "
         "kuruyor. **Düzeltilecek bir şey çıkmadı, bu yüzden eski sonuçlar pivot açısından değişmiyor.** Fiyat adımı kaymasının "
         f"etkisi de eklendi (31 hissede 2024–2025 ortalama gidiş-dönüş adım maliyeti {y(k, 2, False)}; olay ve taban aynı "
         "ölçüde düşer, karşılaştırma değişmez):", "", *eski_tab, "",
         "Aylık ilk-5 pivot kullanmıyor (beş işaret: 12 aylık momentum, 6 aylık endekse göre güç, 200 gün ortalama eğimi, ADX, "
         "düşük oynaklık).", "",
         "## d) Haftalık/aylık: bitmemiş dönem", "",
         "Kalıcı test: `tests/test_denetim_adim_donem.py`.", "",
         *_tablo(["Yer", "Bitmemiş dönemi kullanıyor mu", "Sonuç"], [
             ["zaman_dilimi.haftalik_yon_serisi / haftalik_yuksek_dusuk (motor, seviyeler)", "hayır — yalnız biten önceki hafta",
              "hafta içinde değer sabit (test)"],
             ["ozet.haftalik (işlem planı uzun vade, grafik okuma v2 haftalık seviye, TRADER haftalık uyum)", "evet — yarım hafta",
              "geleceği görmüyor; hafta bitince okuma değişebilir"],
             ["trader.haftalik, yatirim_paneli.haftalik_trend, etkenler._haftalik (ekran)", "evet — yarım hafta", "yalnız ekran"],
             ["siralama.ay_sonlari (aylık ilk-5)", "son ay bitmemişse son gün ay sonu sayılır",
              "yalnız canlı önizleme; ölçümde o aydan sonra getiri olmadığından ölçüme girmez"],
             ["Aylık gösterge", "yok — momentum işaretleri iş günü sayısıyla (21/126/252 gün)", "—"]]),
         "", "Yarım hafta etkisi (son 400 gün, hafta içi günler): " + "; ".join(
             f"{s[:-3]} {v['farkli_gun']}/{v['hafta_ici_gun']} günde haftalık tepe/dip kümesi biten haftalardan farklı"
             for s, v in (dn.get("yarim_hafta") or {}).items()) + ". Ölçümler canlıyla aynı yarım haftayı kullandığı için "
         "geleceği görmüyor.", "",
         "## e) Giriş ve çıkış fiyatı", "",
         "- Bütün ölçümler sinyal günü kapanışında karar verip **ertesi gün açılışta** giriyor (RAPOR_29 tablo e).",
         "- **Eski altyapı (`olcum/altyapi.py`) fiyat adımı kullanmıyordu:** gidiş-dönüş %0,30 = tek yön %0,10 komisyon + %0,05 "
         "sabit kayma. Eklendi: `ileri_getiri(..., adim=çarpan)` ve `simule(..., adim=çarpan)` alışta +1, satışta −1 BIST fiyat "
         "adımı (gerçek fiyata göre: <20: 0,01; 20–50: 0,02; 50–100: 0,05; 100–250: 0,10; 250–500: 0,25; 500–1000: 0,50; "
         "1000–2500: 1,00; 2500+: 2,50). Varsayılan kapalı: eski raporlar aynen yeniden üretilebilsin. Yeni altyapı "
         "(`olcum/maliyet.py`, Aşama 2–3 ölçümleri) zaten %0,15 + 1 adımla ölçüyor.",
         "", "Ortalama gidiş-dönüş fiyat adımı maliyeti (bugünkü 31 hisse, gerçek açılış fiyatı):", "",
         *_tablo(["Yıl", "2 adım / fiyat"], [[yil, y(v, 2, False)] for yil, v in adim.items()]), "",
         "## f) Aylık ilk-5: bütün yapılandırmalar (XU100'e göre ve USD bazında)", "",
         "Eski dönem bölmesi (eski ölçümün şartı bu bölmeyle):", "",
         *ilk5_tablo(o, "eski_donem", ESKI_DONEM, list(Y)), "",
         "Yeni dönem bölmesi (Aşama 2–3 ile aynı; bilgi):", "", *ilk5_tablo(o, "yeni_donem", YENI_DONEM, list(Y)), "",
         "Rastgele yüzdelik: aynı ay, aynı evrenden rastgele 5 hisse seçen 1000 portföyün (maliyetsiz) aylık ortalamalarına göre "
         "ilk-5'in maliyetsiz aylık ortalamasının yeri. USD: TL getirisi giriş ve çıkış günü kuruyla dolara çevrildi.", "",
         "### Yıl yıl (ay sonu tarihinin yılı; ilk satır eski ölçüm, ikinci satır düzeltilmiş ana yapılandırma)", "",
         *_tablo(["Yıl", "Ay", "İlk-5 (eski)", "İlk-5 (ana)", "XU100", "Aylık fark (eski)", "Aylık fark (ana)",
                  "İlk-5 USD (ana)", "XU100 USD"],
                 [[yl, a_["ay"], y(e_["yillik"]), y(a_["yillik"]), y(a_["xu100_yillik"]), y(e_["fark_xu"], 2), y(a_["fark_xu"], 2),
                   y(a_["usd_yillik"]), y(a_["xu100_usd_yillik"])]
                  for (yl, a_), e_ in zip(ana.get("yillar", {}).items(), eski.get("yillar", {}).values()) if a_.get("ay")]), "",
         "(Kısmi yıllarda \"yıllık\" o ayların yıllığa çevrilmiş bileşik getirisidir.)", "",
         "### Karar (ön kayıtlı şart, PLAN 34)", "",
         *_tablo(["Yapılandırma", "Eski şart (eski bölme)", "Aynı şart yeni bölmeyle (bilgi)"],
                 [[a.replace("|", ", "), "geçiyor" if v["eski_sart"] else "geçmiyor", "geçiyor" if v["yeni_sart"] else "geçmiyor"]
                  for a, v in Y.items()]), "",
         f"**Ana yapılandırma (tarihsel likit-30, düzeltilmiş veri, fiyat adımı): {o['karar']}.** Şart: geliştirme ve "
         "doğrulamada aylık fark hem XU100'e hem eşit ağırlıklı evrene göre > 0 ve doğrulamada yıllık getiri XU100'den yüksek. "
         "Bu denetim kuralı, ekranı ve canlı defteri değiştirmez; asıl sınav canlı sıralama defteri (en az 12 canlı ay).", "",
         "Yatırım tavsiyesi değildir."]
    RAPOR.write_text("\n".join(L), encoding="utf-8")
    return RAPOR


if __name__ == "__main__":
    yaz(json.loads((S / "denetim_ilk5.json").read_text(encoding="utf-8")))
