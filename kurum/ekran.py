"""KURUM motorunun iki ekranı: Teknik ve Temel. Yalnız motorun nesnesini gösterir; karar, fiyat ya da yüzde üretmez."""
from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

import para_kutusu
from kurum import pazar
from kurum import an_dili, anlatim, anlik, canli as CN, etki, grafik, gundem, islem_plani, kilit, kiyas, kutu, motor, olasilik, plan_denetim, pozisyon, saglama, sorular, temel, temel_yorum, uzun, yorum
from kurum.bicim import adet, bolge, f, oran, s, y

RENK = {"AL": "green", "BEKLE": "orange", "UZAK DUR": "red", "GÖZLEM": "blue", "VERİ YETERSİZ": "gray"}
SIMGE = {"AL": ":material/check_circle:", "BEKLE": ":material/hourglass_empty:", "UZAK DUR": ":material/block:", "GÖZLEM": ":material/visibility:", "VERİ YETERSİZ": ":material/help:"}
TAVSIYE = "Yatırım tavsiyesi değildir."


@st.cache_data(ttl=900, show_spinner=False)
def _saatlik(sembol: str) -> pd.DataFrame | None:
    if sembol.startswith("GRAM-"):                                               # gram seriler hesaplanır, kaynakta böyle bir sembol yok
        return None
    import yfinance as yf
    return yf.Ticker(sembol).history(period="730d", interval="60m", auto_adjust=False)


def _evren_anahtari(evren: dict, endeks: pd.DataFrame | None) -> str:
    """Güç sırasının önbellek anahtarı: yalnız BIST 50 ve endeks verisine bağlıdır. Önce açılan hissenin fiyatı da anahtardaydı; her hisse sayfasında baştan hesaplanıyordu (27.12.2026)."""
    son = lambda x: f"{x.index[-1]}|{float(x['Close'].iloc[-1]):.6f}" if x is not None and len(x) else "yok"
    return "|".join([son(endeks), *(f"{k}:{len(x)}:{son(x)}" for k, x in sorted(evren.items()))])


@st.cache_data(ttl=3600, show_spinner=False)
def _evren_ozeti(gun: str, _evren: dict, _endeks: pd.DataFrame) -> tuple[dict, dict | None]:
    return CN.guc_puanlari(_evren, _endeks) if _endeks is not None and len(_endeks) else {}, CN.genislik(_evren)


@st.cache_data(ttl=900, max_entries=60, show_spinner=False)
def _analiz(sembol: str, gun: str, sermaye: float, _ham, _endeks, _evren, _sektor=None, canli: bool = False, an: pd.Timestamp | None = None) -> dict:
    try:
        sa = _saatlik(sembol)
    except Exception:                                                          # saatlik veri isteğe bağlı: yoksa o dilim boş kalır
        sa = None
    guc, gen = _evren_ozeti(_evren_anahtari(_evren, _endeks), _evren, _endeks) if _evren else ({}, None)
    return motor.analiz(_ham, _endeks, sa, {"guc": guc.get(sembol)}, sembol, sektor_kapanis=CN.sektor_kapanis(sembol, _evren), sektor_endeks=_sektor, genislik=gen, sermaye=sermaye, bist=pazar.bul(sembol) == "bist", canli=canli, an=an)


def kisisel(a: dict, hesap: dict | None) -> dict:
    """Adetleri kullanıcının açık işlemlerine ve kayıp frenine göre küçültür. _analiz önbelleği herkese ortaktır ve her çağrıda kopya verir: kişisel veri oraya girmez.
    hesap: risk.gunluk.hesap çıktısı ({acik, fren, kapanan, coz}) + uyari, ya da None (kişisel kayıt okunmadı)."""
    return a if hesap is None else pozisyon.uygula(a, hesap["acik"], hesap["fren"], hesap["coz"], hesap.get("kapanan"))


def para_adi(sembol: str) -> str:
    return pazar.PAZAR[pazar.bul(sembol)]["para"]


def sermaye(para: str, hesap: dict | None) -> float:
    """Adetlerin dayandığı para: kutuya yazılan tutar + günlükte kapanan işlemlerin sonucu. Teknik ve Araçlar > Risk aynı sayıyı buradan okur."""
    return max(0.0, para_kutusu.oku(para) + ((hesap or {}).get("kapanan") or {}).get(para, {"toplam": 0.0})["toplam"])


@st.cache_data(ttl=900, max_entries=60, show_spinner=False)
def _dun(sembol: str, gun: str, _a, _ham, _endeks) -> dict | None:
    """Bir önceki kapanışın analizi: 'düne göre ne değişti' satırı için."""
    return kilit.dunku(_a, _ham, _endeks, _a.get("puanlar") or {})


def _plan_karti(p: dict, ol: dict | None = None, uzak_dur: bool = False) -> None:
    pz = pazar.etkin()
    with st.container(border=True, height="stretch"):
        durum = ":blue-badge[son kapanışta çalıştı]" if p.get("calisti") or p.get("son_calisti") else ":blue-badge[gözlem]" if p["kod"] == "yakin" else ":gray-badge[oran uygun, ama karar UZAK DUR]" if p["uygun"] and uzak_dur else ":orange-badge[ilk satışta kazanç dar]" if p["uygun"] and p["ilk_dar"] else ":green-badge[oran uygun]" if p["uygun"] else ":orange-badge[oran dar]"
        st.markdown(f"**{p['ad']}** {durum}" + ("" if p["yakin"] else " :gray-badge[uzak]"))
        st.markdown(f"Giriş **{f(p['tetik'])}** · Stop **{f(p['stop'])}** (fiyat değerse çık)  \nHedefler **{f(p['h1'])}** ve **{f(p['h2'])}**" + (f" · üçüncü **{f(p['h3'])}**" if p.get("h3") else ""))
        ek = f"Kazanç/risk, masraf dahil: ilk hedefe 1:{s(max(p['ro1'], 0))}, iki hedefe yarı yarıya 1:{oran(p['ro'])}. Koşul gerçekleşmezse plan yoktur."
        if ol:
            ek += f" Yalnız uzaklığa bakan geçmiş paya göre 20 günde önce ilk hedef {y(ol['ust'])}, önce stop {y(ol['alt'])}."
        if p["lot"]:
            ek += f" En çok {adet(p['lot'])} {'lot' if pz['kod'] == 'bist' else 'adet'}; {f(p['giris_ust'])} fiyatından girilse bile stopta kayıp yaklaşık {f(round(p['en_cok_kayip']))} {pz['para']}."
        ek += pazar.uyarla(pozisyon.lot_eki(p))
        st.caption(ek)


@st.cache_data(ttl=43200, show_spinner=False)
def _bilanco_gunu(sembol: str, bugun: str) -> date | None:
    """Sıradaki tahminî bilanço günü: önce kayıtlı temel veri, yoksa Yahoo takvimi. Alınamazsa None."""
    try:
        h = (temel.oku_dosya() if sembol.endswith(".IS") else temel.oku_abd())["hisseler"].get(sembol) or {}
        if h.get("sonraki") and h["sonraki"] >= bugun:
            return date.fromisoformat(h["sonraki"])
    except Exception:
        pass
    try:
        import yfinance as yf
        g = [z for z in (yf.Ticker(sembol).calendar or {}).get("Earnings Date") or [] if str(z) >= bugun]
        return min(g) if g else None
    except Exception:
        return None


@st.cache_data(ttl=43200, show_spinner=False)
def _temettu_gunu(sembol: str, bugun: str) -> date | None:
    """Kaynakta yazan sıradaki temettü (hak kullanım) günü. Yahoo BIST'te çoğu zaman yalnız geçmiş günü verir; o zaman None."""
    try:
        import yfinance as yf
        t = (yf.Ticker(sembol).calendar or {}).get("Ex-Dividend Date")
        return t if t and str(t) >= bugun else None
    except Exception:
        return None


def _plan_kontrolu(a: dict, sembol: str, bilanco: date | None, bugun: date, hisse: bool) -> None:
    """Her planın işlem öncesi kontrolü: zayıf yanları sayıyla. Karar ya da puan üretmez."""
    for p in a["anlam"]["planlar"]:
        l = plan_denetim.denetle(a, p, bilanco, _temettu_gunu(sembol, str(bugun)) if hisse else None, bugun)
        n = plan_denetim.dikkat_sayisi(l)
        with st.expander(f"{p['ad']} planının kontrolü: {n} zayıf yan" if n else f"{p['ad']} planının kontrolü", icon=":material/checklist:"):
            for iyi, m in sorted(l, key=lambda q: q[0]):
                st.markdown(f"{':material/check:' if iyi else ':orange[:material/warning:]'} {m}".replace("$", "\\$"))
            st.caption("Bu liste planın kazandıracağını göstermez; benzer bir liste geçmiş sınavı geçemedi (RAPOR_37). Zayıf yanları görmek içindir.")


def _islem_plani(a: dict, sembol: str) -> None:
    hisse, bugun = a["pazar"] in ("bist", "abd"), date.today()
    with st.container(border=True):
        st.markdown("##### İşlem planı :blue-badge[gözlem, al sinyali değil]")
        bl = _bilanco_gunu(sembol, str(bugun)) if hisse else None
        for n, (bas, satir) in enumerate(islem_plani.ekran(a, bl, bugun, hisse), 1):
            st.markdown(f"**{n}. {bas}**\n" + "\n".join(f"- {m}" for m in satir).replace("$", "\\$"))
        _plan_kontrolu(a, sembol, bl, bugun, hisse)
        dk = islem_plani.dikkat(a)
        if dk:
            st.markdown("**Dikkat fiyatları ne demek?**")
            st.dataframe(pd.DataFrame([{"Fiyat": f(v), "Ne demek?": m, "Uzaklık": y(v / a["fiyat"] - 1, 1, True)} for v, m in dk]), hide_index=True, alt="Dikkat edilecek fiyatlar ve anlamları")
        st.caption(f"Bu planların kazandırdığı kanıtlanmadı; izlemek ve öğrenmek için kullan. {TAVSIYE}")


def _seviye_tablosu(a: dict) -> pd.DataFrame:
    r = []
    for b in a["seviyeler"]["direnc"][::-1] + a["seviyeler"]["destek"]:
        d = b["deginde"]
        r.append({"Tür": "Direnç" if b["yon"] > 0 else "Destek", "Bölge": bolge(b), "Güç": b["guc"], "Uzaklık": y(b["uzaklik"], 1, True), "Denedi / döndü / geçti": f"{b['gelis']} / {b['tepki']} / {b['gecti']}",
                  "Döner": y(d["doner"]) if d else "–", "Kırar": y(d["kirar"]) if d else "–", "Neden önemli": pazar.uyarla(", ".join(b["neden"][:3]))})
    return pd.DataFrame(r)


def _deneme_satirlari() -> list[dict]:
    """Plan kuralında denenip eklenmeyen iki değişiklik (RAPOR_46)."""
    r = olasilik.plan_denemesi()
    if not r:
        return []
    o = lambda k: " / ".join(s(r[k][d]["ort"], 2) for d in ("gelistirme", "dogrulama", "son_sinav"))
    g = lambda k: "tuttu" if r["sonuc"][k]["plan_degisir"] else "karar verilemez" if "VERİLEMEZ" in r["sonuc"][k]["hukum"] else "tutmadı"
    return [{"Soru": "Zayıf direnci de orana katmak planı düzeltir mi?", "Sonuç": g("ara"), "Açıklama": f"1 lira riske {o('ara')} lira (bugünkü kural {o('mevcut')}); son yılda işlem az, plana eklenmedi"},
            {"Soru": "Stopu bölgenin dışına almak planı düzeltir mi?", "Sonuç": g("disi"), "Açıklama": f"1 lira riske {o('disi')} lira; bugünkü stoptan iyi değil"}]


def _erken_satiri() -> list[dict]:
    """Erken uyarının sınavı (RAPOR_50)."""
    r = olasilik.erken_sinavi()
    if not r:
        return []
    return [{"Soru": "Ana yön yukarıyken gelen erken uyarı işe yarıyor mu?", "Sonuç": "tuttu" if r["gecti"] else "tutmadı", "Açıklama": "uyarı günleri, ötekilere göre 20 günde " + " / ".join(s(100 * r["donem"][d]["fark"]) for d in ("gelistirme", "dogrulama", "son_sinav"))
             + " puan; ana yönün 60 günde gerçekten döndüğü uyarılar " + " / ".join(y(r["tarif"][d]["dondu"]) for d in ("gelistirme", "dogrulama", "son_sinav"))}]


def _tepki_satiri() -> list[dict]:
    """Düşen hissede tepki alımının sınavı (RAPOR_52)."""
    r = olasilik.tepki_sinavi()
    if not r:
        return []
    d3 = [r["donem"][d] for d in ("gelistirme", "dogrulama", "son_sinav")]
    return [{"Soru": "Düşen hissede tepki yükselişini alıp 10 gün tutmak kazandırır mı?", "Sonuç": "tuttu" if r["gecti"] else "tutmadı",
             "Açıklama": "masraf sonrası ortalama " + " / ".join(y(q["net"], 1, True) for q in d3) + "; kazanan payı " + " / ".join(y(q["kazanan"]) for q in d3)}]


def _kripto_sinavi() -> None:
    r = olasilik.kripto_sinavi()
    if not r:
        return
    d3 = ("gelistirme", "dogrulama", "son_sinav")
    st.markdown(f"**Kriptoda ne oldu?** {len(r['coin'])} coinde, 20 günde coinlerin ortalamasına göre (puan):")
    st.dataframe(pd.DataFrame([{"Okuma": "ana yön aşağı denenler", **{n: s(100 * r["uzak"][d]["ort"]) for n, d in zip(("2018-2023", "2024-2025", "Son bir yıl"), d3)}, "Sonuç": "tuttu" if r["uzak_gecti"] else "tutmadı"}]
                              + [{"Okuma": f"{q['ad']}: yukarı eksi aşağı", **{n: s(100 * q["donem"][d]["fark"]) for n, d in zip(("2018-2023", "2024-2025", "Son bir yıl"), d3)}, "Sonuç": "tuttu" if q["gecti"] else "tutmadı"} for q in r["soz"].values()]), hide_index=True, alt="Okumaların kriptodaki sınav sonuçları")
    st.caption("Alım planı da rastgele günden iyi çıkmadı. Ayrıntı: olcum/RAPOR_47_KRIPTO.md")


def _guven() -> None:
    r = olasilik.sonuc()
    if not r:
        st.caption("Ölçüm dosyası bulunamadı; bu yüzden hiçbir yüzde gösterilmiyor.")
        return
    g = lambda v: "tuttu" if v else "tutmadı"
    t3, t5 = r["t3"], r["t5"]
    al = [t3["donemler"][d]["AL"] for d in ("gelistirme", "dogrulama", "son_sinav")]
    st.dataframe(pd.DataFrame([
        {"Soru": "Alım kuralı rastgele girişten iyi mi?", "Sonuç": g(t3["al_gecti"]), "Açıklama": "1 lira riske ortalama " + " / ".join(s(q["ort"], 2) for q in al) + " lira (üç dönem)"},
        {"Soru": "UZAK DUR denen hisse geride kalıyor mu?", "Sonuç": g(t3["uzak_gecti"]), "Açıklama": "20 günde endekse göre " + " / ".join(y(t3["donemler"][d]["hafta"]["UZAK DUR"]["ort"], 1, True) for d in t3["donemler"])},
        {"Soru": "Önce hangi seviye görülür yüzdesi doğru mu?", "Sonuç": g(r["t4"]["gecti"]), "Açıklama": f"son dönemde ortalama sapma {s(100 * r['t4']['donemler']['son_sinav']['sapma'])} puan"},
        {"Soru": "Seviyede dönme / kırma yüzdesi doğru mu?", "Sonuç": g(t5["sonuc_gecti"]), "Açıklama": f"son dönemde ortalama sapma {s(100 * t5['donemler']['son_sinav']['son_sapma'])} puan"},
        {"Soru": "Güçlü seviye zayıftan belirgin daha çok tutuyor mu?", "Sonuç": g(t5["guclu_daha_cok_doner"]), "Açıklama": "fark " + " / ".join(s(100 * q) for q in t5["guclu_farki"]) + " puan; güç, tutma ihtimalini belirgin artırmadı"},
        *([{"Soru": "Seviyeler aynı uzaklıktaki rastgele çizgiden iyi mi?", "Sonuç": g(r["t8c"]["gecti"]), "Açıklama": "dönme payı " + " / ".join(f"{y(q['gercek'], 1)} (rastgele {y(q['sahte'], 1)})" for q in r["t8c"]["donemler"].values())}] if "t8c" in r else []),
        *_erken_satiri(), *_tepki_satiri(),
        *_deneme_satirlari(),
        {"Soru": "20 günlük olağan hareket alanı doğru mu?", "Sonuç": g(r["t6"]["gecti20"]), "Açıklama": f"fiyat {y(r['t6']['pay']['son_sinav']['z20'])} oranında alanın içinde kaldı (beklenen %68)"},
        {"Soru": "Bilanço ve ucuzluk puanı seçime katkı veriyor mu?", "Sonuç": g(r["t2"]["gecti"]), "Açıklama": "yalnız göreli güçten iyi değildi; kararda kullanılmıyor"},
    ]), hide_index=True, alt="Motorun geçmiş sınav sonuçları")
    from olcum import kurum_defteri
    kr = kurum_defteri.karne_oku()
    if kr and kr["kayit"]:
        st.caption(f"Canlı kayıt {pd.Timestamp(kr['ilk_gun']):%d.%m.%Y} gününden beri tutuluyor: alım kuralı {kr['gozlem']['n']} sonuç ({kr['gozlem']['hukum']}), uzak dur {kr['uzak']['n']} sonuç ({kr['uzak']['hukum']}). Karar için en az 30 sonuç ve 8 hafta gerekir.")
    kt = r["t4"]["donemler"]["son_sinav"]["kutular"][0]
    st.markdown("**Yazılan yüzde ile gerçekte olan** (son dönem, \"önce üst seviye görülür\" payı)")
    st.dataframe(pd.DataFrame([{"Yazılan": y(p_), "Gerçekte": y(g_), "Kaç kez": int(n_)} for n_, p_, g_ in kt]), hide_index=True, alt="Kalibrasyon tablosu: yazılan ve gerçekleşen paylar")
    st.caption("Sınav şartları sonuçtan önce yazıldı. Tutan sonuçlar da ancak canlı kayıtla kesinleşir. Ayrıntı: olcum/RAPOR_39_KURUM.md")


def _kaynaklar() -> None:
    kn = olasilik.kaynaklar()
    if not kn:
        st.caption("Ölçüm dosyası bulunamadı.")
        return
    d3 = ("gelistirme", "dogrulama", "son_sinav")
    fr = lambda v, d: 100 * (v["donem"][d]["gercek"] - v["donem"][d]["sahte"])
    st.markdown("Her çizgi türü, aynı uzaklığa **rastgele** konan çizgiyle karşılaştırıldı. Artı sayı, fiyatın oradan rastgele çizgiye göre kaç puan daha sık döndüğüdür.")
    st.dataframe(pd.DataFrame([{"Çizgi": v["ad"], "2018-2023": s(fr(v, d3[0])), "2024-2025": s(fr(v, d3[1])), "Son bir yıl": s(fr(v, d3[2])), "Sonuç": "tuttu" if v["gecti"] else "tutmadı"}
                               for v in sorted(kn.values(), key=lambda v: -min(fr(v, d) for d in d3))]), hide_index=True, alt="19 seviye kaynağının rastgele çizgiye göre farkı")
    st.caption(f"{sum(v['gecti'] for v in kn.values())} / {len(kn)} çizgi sınavı geçti. Geçmek için üç dönemde de en az 2 puan fark gerekiyordu. Çizgiler grafiği düzenli okumaya yarar; tek başına alım nedeni değildir. Ayrıntı: olcum/RAPOR_41_KAYNAKLAR.md")


def _yorum_sinavi() -> None:
    v = olasilik.yorum_sinavi()
    if not v:
        st.caption("Ölçüm dosyası bulunamadı.")
        return
    d3 = ("gelistirme", "dogrulama", "son_sinav")
    ad = {"yukari_hacimli": "X üstünde hacimli kapanış gelirse Y görülür", "yukari_hacimsiz": "Aynısı, hacim şartı olmadan", "asagi_kapanis": "X altında kapanırsa sonraki destek Y görülür"}
    st.markdown("**Koşullu cümleler:** şart gerçekleştikten sonra 20 günde hedef, iptalden önce görüldü mü? (parantezde rastgele bir günde aynı uzaklık)")
    st.dataframe(pd.DataFrame([{"Cümle": ad[k], "2018-2023": f"{y(q['donem'][d3[0]]['gercek'])} ({y(q['donem'][d3[0]]['kontrol'])})", "2024-2025": f"{y(q['donem'][d3[1]]['gercek'])} ({y(q['donem'][d3[1]]['kontrol'])})",
                                "Son bir yıl": f"{y(q['donem'][d3[2]]['gercek'])} ({y(q['donem'][d3[2]]['kontrol'])})", "Sonuç": "tuttu" if q["gecti"] else "tutmadı"} for k, q in v["yol"].items() if k in ad]), hide_index=True, alt="Koşullu cümlelerin geçmişte tutma payı")
    st.markdown("**Yön sözleri:** 'alıcıdan yana' denen hisseler, 'satıcıdan yana' denenlerden 20 günde kaç puan önde kaldı?")
    st.dataframe(pd.DataFrame([{"Söz": q["ad"], **{n: s(100 * q["donem"][d]["fark"]) for n, d in zip(("2018-2023", "2024-2025", "Son bir yıl"), d3)}, "Sonuç": "tuttu" if q["gecti"] else "tutmadı"} for q in v["soz"].values()]), hide_index=True, alt="Yön sözlerinin sonraki 20 günlük getiri farkı")
    st.caption("Fark daha çok 'satıcıdan yana' denen hisselerin geride kalmasından geliyor; 'alıcıdan yana' denenler endeksi belirgin geçmedi. Yani yorum en çok **neden uzak durulacağını** iyi söylüyor. Ayrıntı: olcum/RAPOR_42_YORUM_SINAVI.md")


def nesne(sembol: str, ham: pd.DataFrame, endeks: pd.DataFrame | None, evren: dict, sektor: tuple | None = None, oku_canli: bool = False, an_: pd.Timestamp | None = None, hesap: dict | None = None) -> dict:
    """Sayfadaki Teknik analizin nesnesi (aynı önbellek, aynı sermaye): Araçlar karar ve planı buradan okur."""
    return kisisel(_analiz(sembol, f"{ham.index[-1]:%Y-%m-%d}|{float(ham['Close'].iloc[-1]):.4f}|{endeks is not None}", sermaye(para_adi(sembol), hesap), ham, endeks, evren or {}, sektor, oku_canli, an_), hesap)


def pdf_metni(sembol: str, ham: pd.DataFrame, endeks: pd.DataFrame | None, evren: dict, sektor: tuple | None = None, oku_canli: bool = False, an_: pd.Timestamp | None = None, hesap: dict | None = None) -> dict:
    """PDF raporunun teknik bölümü: ekrandaki analizin aynısı, düz metin. {kisa: [...], ayrinti: [(başlık, metin)]}"""
    a = nesne(sembol, ham, endeks, evren, sektor, oku_canli, an_, hesap)
    pazar.ayarla(a)
    if not a["gecerli"]:
        return dict(kisa=[f"Analiz yapılamadı: {a['karar']['neden']}"], ayrinti=[])
    ks = [f"Karar: {a['karar']['etiket']}, {a['karar']['neden']}. {an_dili.ne_zaman(a)}, {f(a['fiyat'])}.", yorum.kisa(a), kutu.erken(a), kutu.sebep(a), kutu.trade(a), kutu.al_sat_aralik(a), *kutu.satirlar(a), ("" if olasilik.kural_gecti("al") else "Bu alım kuralı geçmişte kazandırmadı; plan izlemek içindir. ") + TAVSIYE]
    x = a["x"]
    return dict(seri=x, planlar=a["anlam"]["planlar"], destek=[(b["ust"],) for b in a["seviyeler"]["destek"]], direnc=[(b["alt"],) for b in a["seviyeler"]["direnc"]],
                kisa=[m.replace("**", "") for m in ks if m], ayrinti=[(q["baslik"], q["metin"]) for q in yorum.ayrinti(a)])


def teknik_ekrani(sembol: str, ham: pd.DataFrame, endeks: pd.DataFrame | None, evren: dict, esitle: tuple | None = None, canli=None, seans: bool = False, sektor: tuple | None = None, ilk5: dict | None = None, oku_canli: bool = False, an_: pd.Timestamp | None = None, hesap: dict | None = None, gecmis=None, elde=None, etken=None) -> None:
    """Teknik görünüm. ham: temettü düzeltmesiz günlük fiyat. esitle: (işlev, girdiler), para kutusu değişince çağrılır.
    canli: anlık fiyatı veren işlev; seans açıksa durum satırı dakikada bir kendisi yenilenir.
    oku_canli: gün bitmediyse bütün okuma şu anki fiyatla kurulur (son kapanışın kararı "kesin karar" olarak yanında durur); an_: o fiyatın saati.
    hesap: kullanıcının açık işlemleri ve kayıp freni (kisisel). gecmis: uzun kapanış geçmişini veren işlev (grafikteki 5 yıllık getiri).
    etken: fiyatını etkileyenleri veren işlev (kurum/etki.hesapla satırları).
    elde: portföydeki (adet, ortalama maliyet) ya da None veren işlev; "Elinde varsa" kutularını doldurur."""
    an = f"kurum_sermaye_{sembol}"
    fm = pozisyon.fren_metni(hesap and hesap["fren"])
    if fm:
        st.warning(fm, title="Kayıp freni", icon=":material/front_hand:")
    with st.spinner("Grafik okunuyor..."):
        a = _analiz(sembol, f"{ham.index[-1]:%Y-%m-%d}|{float(ham['Close'].iloc[-1]):.4f}|{endeks is not None}", sermaye(para_adi(sembol), hesap), ham, endeks, evren or {}, sektor, oku_canli, an_)
    a = kisisel(a, hesap)
    k, pz = a["karar"], pazar.ayarla(a)
    dun_ = None
    etkenler_, gunler_ = [], []
    if a["gecerli"]:
        try:                                                                    # yardımcı bölüm: takvim okunamazsa sayfa sürer
            gunler_ = _gunler(sembol, pz["kod"] in ("bist", "abd"))
        except Exception:
            pass
    if a["gecerli"] and etken:
        try:                                                                    # yardımcı bölüm: dış fiyat gelmezse sayfa sürer
            etkenler_ = etken() or []
        except Exception:
            pass
    if a["gecerli"]:
        try:                                                                    # yardımcı satır: hata verirse sayfa sürer
            dun_ = _dun(sembol, f"{a['tarih']:%Y-%m-%d}|{a['fiyat']:.6g}|{endeks is not None}", a, ham, endeks)
        except Exception:
            pass
    with st.container(border=True, key=f"kt_karar_{RENK[k['etiket']]}"):
        st.badge(k["etiket"], icon=SIMGE[k["etiket"]], color=RENK[k["etiket"]])
        st.markdown(f"#### {k['neden'][0].upper() + k['neden'][1:]}" if a["gecerli"] else "#### Analiz yapılamadı")
        if a["canli"]:
            st.markdown(anlik.kesin(a, dun_))
            if anlik.dun_plani(a, dun_):
                st.markdown(anlik.dun_plani(a, dun_).replace("$", "\\$"))
        st.markdown(yorum.oz(a).replace("$", "\\$"))
        if a["gecerli"] and kutu.erken(a):
            st.markdown(kutu.erken(a))
        if k["not"]:
            st.caption(k["not"])
        if a["gecerli"] and kutu.sebep(a):
            m_ = kutu.sebep(a).replace("$", "\\$")
            bol_ = m_.find(" Geçmişte ")
            st.markdown(m_ if bol_ < 0 else m_[:bol_])
            if bol_ > 0:                                                         # geçmiş sonuç küçük yazıyla ama hep yanında
                st.caption(m_[bol_:].strip())
        if a["gecerli"] and kutu.trade(a):
            st.markdown(kutu.trade(a).replace("$", "\\$"))
        if a["gecerli"] and kutu.al_sat_aralik(a):
            m_ = kutu.al_sat_aralik(a).replace("$", "\\$")
            bol_ = next((k for k in (m_.find(" Geçmişte "), m_.find(" Bu pazarda sınanmadı")) if k > 0), len(m_))
            st.markdown(m_[:bol_])
            if m_[bol_:]:                                                        # geçmiş sonuç küçük yazıyla ama hep yanında
                st.caption(m_[bol_:].strip())
        if a["gecerli"] and etkenler_:
            st.markdown(etki.ozet(etkenler_))
        if a["gecerli"] and gundem.yakin(gunler_, date.today()):
            st.markdown(gundem.yakin(gunler_, date.today()))
        if a["gecerli"]:
            st.caption(an_dili.ne_zaman(a) + (" (bugünkü açık mum okunmadı)" if a["veri"]["acik_mum"] else "") + f" · {f(a['fiyat'])} {pz['para']} · {TAVSIYE}")
    if a["veri"]["notlar"] + a["hatalar"]:
        st.warning("  \n".join(a["veri"]["notlar"] + a["hatalar"]))
    if not a["gecerli"]:
        return
    if endeks is None and pz["endeks"]:
        st.warning(f"{pz['endeks']} verisi alınamadı: endeksle kıyas ve göreli güç bu açılışta yok. Biraz sonra Yenile'ye bas.")
    if canli and seans:
        @st.fragment(run_every=60)
        def _anlik():
            c_ = canli()
            if anlik.eskidi(a, c_):                                             # fiyat değişti: bütün okuma yeni fiyatla kurulsun
                st.rerun()
            m_ = anlik.cumle(a, c_)
            if m_:
                st.info(m_, icon=":material/bolt:")
        _anlik()
    kt = saglama.kontrol(a, canli() if canli else None)
    for q in kt:
        if not q["tamam"]:
            st.warning(f"Tutarlılık kontrolü kaldı: {q['ad']}. {q['detay']}")
    for m in kiyas.farklar(a):
        st.info(m, icon=":material/info:")
    st.markdown("##### Senaryolar")
    with st.grid(3, min_column_width=235, gap=12):
        for i, (ad, m) in enumerate(kutu.senaryolar(a)):
            with st.container(border=True, key=f"kt_senaryo_{i}", height="stretch"):
                st.markdown(f"**{SENARYO_BAS.get(ad, ad)}**  \n{m}".replace("$", "\\$"))
    pl = kutu.plan_kartlari(a)
    sn = {p["kod"]: k_ for k_ in ("yakin", "cekilme", "kirilim") if (p := a["senaryo"].get(k_))}
    sec = None
    if len(pl) > 1:
        ad_ = {sn[p["kod"]]: p["ad"] for p, _ in pl if p["kod"] in sn}
        sec = st.segmented_control("Grafikte gösterilecek plan", ["motor", *ad_], format_func=lambda q: "Motorun seçimi" if q == "motor" else ad_[q], default="motor", key=f"kurum_plan_{sembol}")
        sec = None if sec == "motor" else sec
    if pl and not sec and not grafik._planli(a, None):                           # COST, ENERY 27.12.2026: Plan kutusunda plan vardı, grafik başka yolu çiziyordu
        sec = next((sn[p["kod"]] for p, _ in pl if p["kod"] in sn and grafik._planli(a, sn[p["kod"]])), None)
    st.iframe(grafik.html(a, 780, sec, gecmis() if gecmis else None), height=790, alt=f"{a['ad']} grafiği: mumlar, ortalamalar, destek ve dirençler, yapı kırılımları, RSI ve MACD")
    _sebep_kutusu(a)
    with st.container(border=True, key="kurum_kutu"):
        st.markdown("##### Plan")
        if not pl:
            st.markdown(kutu.plansiz(a).replace("$", "\\$"))
        for c, (p, m) in zip(st.columns(max(1, len(pl))), pl):
            with c:
                st.markdown("\n".join(f"- {q}" for q in m).replace("$", "\\$"))
                ek = f"1 {pz['para']} riske {s(p['ro'])} {pz['para']} kazanç yeri." + (f" En çok {adet(p['lot'])} {'lot' if pz['kod'] == 'bist' else 'adet'}; stopta kayıp yaklaşık {f(round(p['en_cok_kayip']))} {pz['para']}." if p["lot"] else "")
                st.caption(ek + pazar.uyarla(pozisyon.lot_eki(p)))
        if pz.get("alinmaz"):
            st.caption("Endeks doğrudan alınıp satılmaz; bu yerler yön okumak içindir, adet yazılmaz.")
        elif pl:
            para_kutusu.kutu(f"{'Borsaya' if pz['kod'] == 'bist' else 'Yatırıma'} ayırdığın toplam para ({pz['para']})", pz["para"], an, sonra=esitle, help=f"Bir kez yaz: bütün {pz['para']} varlıklarında ve Araçlar > Risk'te aynı sayı kullanılır. Günlükte kapanan işlemlerin sonucu kendiliğinden eklenir. " + pazar.uyarla("Lot sayısı, tek işlemde en çok %1 kayıp ve tek hisseye en çok %20 para kuralıyla hesaplanır. Açık işlemlerin toplam riski en çok %4, aynı sektörde en çok 2 işlem olur." if pz["kod"] != "kripto" else "Adet, tek işlemde en çok %1 kayıp ve tek coine en çok %20 para kuralıyla hesaplanır. Açık işlemlerin toplam riski en çok %4 olur."))
            if hesap is not None:
                st.caption(hesap["uyari"] or pozisyon.ozet(a))
        st.caption(("Şart günlük kapanışla tamamlanır, stop fiyat değince çalışır. Alındıysa en çok 20 işlem günü tutulur. " if pl else "") + ("" if olasilik.kural_gecti("al") else "Bu alım kuralı geçmişte kazandırmadı; izlemek içindir. ") + TAVSIYE)
    _kirilim_kutusu(a)
    if not pz.get("alinmaz"):
        _elinde(a, sembol, elde)
    _etki_kutusu(a, etkenler_)
    _gunler_kutusu(gunler_)
    st.markdown("##### Destek ve direnç")
    st.dataframe(_seviye_tablosu(a)[["Tür", "Bölge", "Uzaklık", "Güç", "Denedi / döndü / geçti"]], hide_index=True, alt="Destek ve direnç bölgeleri ve güçleri")
    _fazlasi(a, sembol, kt, dun_, ilk5, hisse=pz["kod"] in ("bist", "abd"))
    if a.get("cumle_hatasi"):
        st.warning(f"{len(a['cumle_hatasi'])} cümle ham fiyatla uyuşmadığı için gösterilmedi: " + "; ".join(dict.fromkeys(q["kural"] for q in a["cumle_hatasi"])) + ".", icon=":material/report:")


def _etki_kutusu(a: dict, l: list[dict]) -> None:
    """"Fiyatını ne etkiler?": şirketin işinden gelen etkenler, son bir aydaki halleri, hissede izlerinin görülüp görülmediği (kurum/etki.py)."""
    if not l:
        return
    pz = pazar.PAZAR[a["pazar"]]
    with st.container(border=True, key="kt_etki"):
        st.markdown("##### Fiyatını ne etkiler?")
        st.markdown("\n".join(f"- {m}" for m in etki.satirlar(l, (a.get("risk") or {}).get("beta"), pz["endeks"])).replace("$", "\\$"))
        st.caption(etki.NOT)


def _gunler(sembol: str, hisse: bool) -> list[dict]:
    """Hissenin önündeki günler; bilanço ve temettü günü kaynağın tahminidir."""
    b = date.today()
    return gundem.olaylar(sembol, b, _bilanco_gunu(sembol, str(b)) if hisse else None, _temettu_gunu(sembol, str(b)) if hisse else None)


def _gunler_kutusu(l: list[dict]) -> None:
    if not l:
        return
    with st.container(border=True, key="kt_gunler"):
        st.markdown("##### Önündeki günler")
        st.markdown("\n".join(f"- {m}" for m in gundem.satirlar(l, date.today())))
        st.caption(gundem.NOT)


def _sebep_kutusu(a: dict) -> None:
    """"Alım sebepleri": trende bakmayan sekiz işaretin grafikteki yeri ve günü; olmayanlar ne olursa gelir (29.12.2026, kullanıcı isteği)."""
    l = kutu.sebep_kutusu(a)
    if not l:
        return
    with st.container(border=True, key="kt_sebep"):
        st.markdown(f"##### Alım sebepleri ({sum(v for v, _ in l)}/{len(l)})")
        var, yok = ([m for v, m in l if v == q] for q in (True, False))
        if var:
            st.markdown("  \n".join(f":green[:material/check_circle:] {m}" for m in var).replace("$", "\\$"))
        if yok:
            st.markdown("  \n".join(f":gray[:material/radio_button_unchecked:] {m}" for m in yok).replace("$", "\\$"))
        st.caption(f"200 günlük ortalama bu listede şart değildir. {kutu.sebep_gecmisi(a)} {TAVSIYE}")


def _kirilim_kutusu(a: dict) -> None:
    """"Kırılım gerçek mi?": son yukarı kırılımın kapanışı, hacmi, kaçıncı günde olduğu ve bozulacağı fiyat; sonra sıradaki kırılım yeri."""
    m = kutu.kirilim(a)
    if not m:
        return
    with st.container(border=True, key="kt_kirilim"):
        st.markdown("##### Kırılım gerçek mi?")
        st.markdown("\n".join(f"- {q}" for q in m).replace("$", "\\$"))
        st.caption(f"{kutu.kirilim_notu(a)} {TAVSIYE}".strip())


def _elinde(a: dict, sembol: str, elde) -> None:
    """"Elinde varsa": çıkış, kâr ve ekleme yerleri; maliyet yazılırsa kendi kârı ve zararı. Yazılan sayılar yalnız bu oturumda durur, dosyaya yazılmaz."""
    pz = pazar.PAZAR[a["pazar"]]
    with st.container(border=True, key="kt_elinde"):
        st.markdown("##### Elinde varsa")
        st.markdown("\n".join(f"- {m}" for m in kutu.elinde(a)).replace("$", "\\$"))
        sakli = st.session_state.setdefault("_elde", {})
        if sembol not in sakli:
            try:
                sakli[sembol] = (elde() if elde else None) or (None, None)
            except Exception:                                                    # portföy okunamazsa bölüm boş kutularla sürer
                sakli[sembol] = (None, None)
        ad, ml = sakli[sembol]
        c1, c2 = st.columns(2)
        ml = c1.number_input(f"Kaça aldın? ({pz['para']})", min_value=0.0, value=ml, format="%.2f" if a["fiyat"] >= 1 else "%.6f", placeholder="isteğe bağlı", key=f"elde_m_{sembol}")
        ad = c2.number_input("Kaç adet?", min_value=0.0, value=ad, format="%g", placeholder="isteğe bağlı", key=f"elde_a_{sembol}")
        sakli[sembol] = (ad, ml)
        h = kutu.elde_hesabi(a, ml, ad)
        if h:
            st.markdown("\n".join(f"- {m}" for m in h).replace("$", "\\$"))
        st.caption(("Hesap masraf hariçtir; yazdığın sayılar kaydedilmez. " if h else "Aldığın fiyatı yazarsan kârını ve bu yerlerde ne olacağını hesaplar; yazdığın kaydedilmez. ") + TAVSIYE)


SENARYO_BAS = {"Yükselirse": ":green[:material/trending_up: Yükselirse]", "Düşerse": ":red[:material/trending_down: Düşerse]", "Arada kalırsa": ":gray[:material/trending_flat: Arada kalırsa]"}
FAZLA = ("Uzun vade", "Neden bu karar?", "Gösterge ayrıntısı", "Planın zayıf yanları", "Ne kadar güvenilir?")
SENARYO_BOLUM = {"Olumlu senaryo (kırılım)", "Olumsuz senaryo", "Yatay senaryo", "İşlem fırsatları (geri çekilme)", "Yakın geri çekilme planı", "Analistin nihai görüşü", "Kritik destek ve dirençler"}


def _fazlasi(a: dict, sembol: str, kt: list[dict], dun: dict | None, ilk5: dict | None, hisse: bool) -> None:
    """İlk sayfadan çıkan bölümler (26.12.2026, kullanıcı isteği: "sadeleştir, özü kalsın"): düğmeye basınca açılır, başta hiçbiri açık değildir. Sayfada zaten yazan plan, senaryo ve seviye burada yinelenmez."""
    pz = pazar.PAZAR[a["pazar"]]
    b = st.pills("Daha fazlası", [q for q in FAZLA if q != "Planın zayıf yanları" or a["anlam"]["planlar"]], key="kurum_fazla")
    if b == "Uzun vade":
        for m in uzun.satirlar(a):
            st.markdown(f"- {m}")
        for m in uzun.sira_metni(sembol, ilk5) if pz["kod"] == "bist" else []:
            st.markdown(m)
        st.caption("Evre ve 7 şart bir tanımdır, geçmişte sınanmadı; alım yeri vermez.")
    elif b == "Neden bu karar?":
        dn = kilit.dunden(a, dun)
        if dn:
            st.markdown(dn)
        im = {"+": ":green-badge[yukarı]", "-": ":red-badge[aşağı]", "=": ":gray-badge[nötr]", "!": ":blue-badge[karar]"}
        for n_, q_ in enumerate(anlatim.zincir(a), 1):
            st.markdown(f"{f'{n_}.' if q_['etki'] != '!' else '→'} **{q_['ad']}** {im[q_['etki']]} {q_['bulgu']}")
        st.caption("Kararı ana yön, göreli güç ve alım yerinin çalışması belirler; öteki adımlar açıklar.")
    elif b == "Gösterge ayrıntısı":
        for q in yorum.ayrinti(a):
            if q["baslik"] not in SENARYO_BOLUM:
                st.markdown(f"**{q['baslik']}**  \n{q['metin']}".replace("$", "\\$"))
        st.markdown(kutu.aralik(a))
    elif b == "Planın zayıf yanları":
        _plan_kontrolu(a, sembol, None, date.today(), hisse)
    elif b == "Ne kadar güvenilir?":
        if not pz["olculdu"]:
            st.caption("Buradaki sınavlar BIST hisselerinde yapıldı. " + ("Aynı yön sözleri ABD hisselerinde tutmadı (olcum/RAPOR_43_ABD.md)." if pz["kod"] == "abd" else "Aynı okumalar kriptoda tutmadı." if pz["kod"] == "kripto" else "Bu pazarda sınanmadı."))
        if pz["kod"] == "kripto":
            _kripto_sinavi()
        with st.expander("Bu motora ne kadar güvenebilirim?", icon=":material/fact_check:", expanded=True):
            _guven()
        with st.expander("Bu yorumlar geçmişte ne kadar tuttu?", icon=":material/fact_check:"):
            _yorum_sinavi()
        with st.expander("Hangi çizgiye ne kadar güvenilir? (Kaufman, ortalamalar, Bollinger...)", icon=":material/rule_settings:"):
            _kaynaklar()
        with st.expander(f"Veri tutarlılığı kontrolü: {sum(q['tamam'] for q in kt)} / {len(kt)} geçti", icon=":material/rule:"):
            for q in kt:
                st.markdown(f"{':material/check:' if q['tamam'] else ':material/error:'} {q['ad']}" + (f" ({q['detay']})" if q["detay"] else ""))


@st.cache_data(ttl=86400, show_spinner="Şirket bilgisi alınıyor...")
def _tek_temel(sembol: str) -> dict:
    from kurum.temel_veri import topla
    return topla(sembol)


def temel_ekrani(sembol: str, fiyat: float) -> None:
    a = temel.analiz(sembol, fiyat)
    if a is None and pazar.bul(sembol) == "abd":                                 # emsal listesinde olmayan ABD hissesi: kendi verisi o an alınır
        try:
            a = temel.analiz(sembol, fiyat, {"hisseler": {**temel.oku_abd()["hisseler"], sembol: _tek_temel(sembol)}})
        except Exception:
            a = None
    pz = pazar.PAZAR[pazar.bul(sembol)]
    if a is None:
        st.info("Bu hisse için temel veri yok. Temel analiz BIST 50 hisselerini ve ABD hisselerini kapsıyor."  if pz["kod"] == "bist" else "Bu hisse için temel veri alınamadı; fon ya da yeni hisse olabilir.")
        return
    with st.container(border=True):
        st.markdown(f"#### {'Mali sağlık: ' + a['saglik_ad'] if a['saglik_ad'] else 'Mali sağlık notu yok'}")
        st.markdown(temel_yorum.kisa(a))
        st.caption(f"Emsal: {a['emsal']} · veri {pd.Timestamp(a['cekim']):%d.%m.%Y} (Yahoo Finance) · {TAVSIYE}")
    with st.grid("auto", min_column_width=150):
        for g, ad in (("kalite", "Kârlılık"), ("borc", "Borç"), ("buyume", "Büyüme"), ("deger", "Ucuzluk")):
            st.metric(ad, f"{a['gruplar'][g]:.0f} / 100" if g in a["gruplar"] else "veri yok", border=True, help="Emsalleri arasındaki yeri: 50 ortası, 100 en iyisi.")
    st.markdown("##### Emsalleriyle karşılaştırma")
    st.dataframe(pd.DataFrame([{"Ölçü": r["ad"], "Şirket": temel_yorum.olcu(r["deger"], r["bicim"]), "Emsal ortası": temel_yorum.olcu(r["emsal"], r["bicim"]), "Emsaller arasındaki yeri": r["sira"]} for r in a["satirlar"] if r["deger"] is not None]),
                 hide_index=True, column_config={"Emsaller arasındaki yeri": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.0f", help="100 en iyi, 0 en kötü. Borç ve fiyat oranlarında düşük olan iyidir.")}, alt="Şirketin mali ölçüleri ve emsal ortası")
    if len(a["bant"]) >= 2:
        st.markdown("##### Benzer şirketler gibi fiyatlansaydı")
        st.dataframe(pd.DataFrame([{"Yöntem": b["ad"], f"Fiyat ({pz['para']})": temel_yorum._yak(b["fiyat"]), "Bugüne göre": y(b["fiyat"] / a["fiyat"] - 1, 0, True), "Dayanak": b["nasil"]} for b in a["bant"]]), hide_index=True, alt="Emsal çarpanlarına göre fiyatlar")
        st.caption("Hedef fiyat değildir. Sonuçlar birbirinden uzaksa hiçbirine güvenme.")
    if a["nakit"]:
        n = a["nakit"]
        with st.expander("Nakit akışı hesabı (varsayıma duyarlı)", icon=":material/calculate:"):
            t = pd.DataFrame(n["tablo"], index=[f"İskonto {y(r)}" for r in n["iskonto"]], columns=[f"Büyüme {y(g)}" for g in n["buyume"]])
            st.dataframe(t.map(temel_yorum._yak), alt="Nakit akışı duyarlılık tablosu")
            st.caption(f"Son {n['yil']} yılın ortalama serbest nakit marjı ({y(n['marj'], 1)}) kullanıldı. Oranlar enflasyondan arındırılmış varsayımlardır, ölçülmüş değildir.")
    st.markdown("##### Açıklama")
    for b in temel_yorum.bolumler(a):
        st.markdown(f"**{b['baslik']}**  \n{b['metin']}")
    st.caption("Temel analiz teknik kararı değiştirmez: bilanço ve ucuzluk puanının seçime katkısı geçmişte kanıtlanamadı. " + TAVSIYE)
