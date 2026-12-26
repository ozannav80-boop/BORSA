"""KURUM motorunun iki ekranı: Teknik ve Temel. Yalnız motorun nesnesini gösterir; karar, fiyat ya da yüzde üretmez."""
from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from kurum import pazar
from kurum import an_dili, anlatim, anlik, canli as CN, grafik, islem_plani, kilit, kiyas, kutu, motor, olasilik, plan_denetim, pozisyon, saglama, sorular, temel, temel_yorum, uzun, yorum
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


@st.cache_data(ttl=3600, show_spinner=False)
def _evren_ozeti(gun: str, _evren: dict, _endeks: pd.DataFrame) -> tuple[dict, dict | None]:
    return CN.guc_puanlari(_evren, _endeks) if _endeks is not None and len(_endeks) else {}, CN.genislik(_evren)


@st.cache_data(ttl=900, max_entries=60, show_spinner=False)
def _analiz(sembol: str, gun: str, sermaye: float, _ham, _endeks, _evren, _sektor=None, canli: bool = False, an: pd.Timestamp | None = None) -> dict:
    try:
        sa = _saatlik(sembol)
    except Exception:                                                          # saatlik veri isteğe bağlı: yoksa o dilim boş kalır
        sa = None
    guc, gen = _evren_ozeti(f"{gun}|{_endeks is not None}", _evren, _endeks) if _evren else ({}, None)
    return motor.analiz(_ham, _endeks, sa, {"guc": guc.get(sembol)}, sembol, sektor_kapanis=CN.sektor_kapanis(sembol, _evren), sektor_endeks=_sektor, genislik=gen, sermaye=sermaye, bist=pazar.bul(sembol) == "bist", canli=canli, an=an)


def kisisel(a: dict, hesap: dict | None) -> dict:
    """Adetleri kullanıcının açık işlemlerine ve kayıp frenine göre küçültür. _analiz önbelleği herkese ortaktır ve her çağrıda kopya verir: kişisel veri oraya girmez.
    hesap: {acik, fren, uyari, coz} ya da None (kişisel kayıt okunmadı)."""
    return a if hesap is None else pozisyon.uygula(a, hesap["acik"], hesap["fren"], hesap["coz"])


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
        *_erken_satiri(),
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
    return kisisel(_analiz(sembol, f"{ham.index[-1]:%Y-%m-%d}|{float(ham['Close'].iloc[-1]):.4f}|{endeks is not None}", float(st.session_state.get(f"kurum_sermaye_{sembol}", 100_000)), ham, endeks, evren or {}, sektor, oku_canli, an_), hesap)


def pdf_metni(sembol: str, ham: pd.DataFrame, endeks: pd.DataFrame | None, evren: dict, sektor: tuple | None = None, oku_canli: bool = False, an_: pd.Timestamp | None = None, hesap: dict | None = None) -> dict:
    """PDF raporunun teknik bölümü: ekrandaki analizin aynısı, düz metin. {kisa: [...], ayrinti: [(başlık, metin)]}"""
    a = nesne(sembol, ham, endeks, evren, sektor, oku_canli, an_, hesap)
    pazar.ayarla(a)
    if not a["gecerli"]:
        return dict(kisa=[f"Analiz yapılamadı: {a['karar']['neden']}"], ayrinti=[])
    ks = [f"Karar: {a['karar']['etiket']}, {a['karar']['neden']}. {an_dili.ne_zaman(a)}, {f(a['fiyat'])}.", yorum.kisa(a), kutu.erken(a), *kutu.satirlar(a), ("" if olasilik.kural_gecti("al") else "Bu alım kuralı geçmişte kazandırmadı; plan izlemek içindir. ") + TAVSIYE]
    x = a["x"]
    return dict(seri=x, planlar=a["anlam"]["planlar"], destek=[(b["ust"],) for b in a["seviyeler"]["destek"]], direnc=[(b["alt"],) for b in a["seviyeler"]["direnc"]],
                kisa=[m.replace("**", "") for m in ks if m], ayrinti=[(q["baslik"], q["metin"]) for q in yorum.ayrinti(a)])


def teknik_ekrani(sembol: str, ham: pd.DataFrame, endeks: pd.DataFrame | None, evren: dict, esitle: tuple | None = None, canli=None, seans: bool = False, sektor: tuple | None = None, ilk5: dict | None = None, oku_canli: bool = False, an_: pd.Timestamp | None = None, hesap: dict | None = None) -> None:
    """Teknik görünüm. ham: temettü düzeltmesiz günlük fiyat. esitle: (işlev, girdiler), para kutusu değişince çağrılır.
    canli: anlık fiyatı veren işlev; seans açıksa durum satırı dakikada bir kendisi yenilenir.
    oku_canli: gün bitmediyse bütün okuma şu anki fiyatla kurulur (son kapanışın kararı "kesin karar" olarak yanında durur); an_: o fiyatın saati.
    hesap: kullanıcının açık işlemleri ve kayıp freni (kisisel)."""
    an = f"kurum_sermaye_{sembol}"
    fm = pozisyon.fren_metni(hesap and hesap["fren"])
    if fm:
        st.warning(fm, title="Kayıp freni", icon=":material/front_hand:")
    with st.spinner("Grafik okunuyor..."):
        a = _analiz(sembol, f"{ham.index[-1]:%Y-%m-%d}|{float(ham['Close'].iloc[-1]):.4f}|{endeks is not None}", float(st.session_state.get(an, 100_000)), ham, endeks, evren or {}, sektor, oku_canli, an_)
    a = kisisel(a, hesap)
    k, pz = a["karar"], pazar.ayarla(a)
    with st.container(border=True):
        st.badge(k["etiket"], icon=SIMGE[k["etiket"]], color=RENK[k["etiket"]])
        st.markdown(f"#### {k['neden'][0].upper() + k['neden'][1:]}" if a["gecerli"] else "#### Analiz yapılamadı")
        kl, dun_ = kilit.satirlar(a), None
        if kl:
            try:
                dun_ = _dun(sembol, f"{a['tarih']:%Y-%m-%d}|{a['fiyat']:.6g}|{endeks is not None}", a, ham, endeks)
                dn_ = kilit.dunden(a, dun_)
            except Exception:                                                  # yardımcı satır: hata verirse sayfa sürer
                dn_ = ""
            if a["canli"]:
                st.markdown(anlik.kesin(a, dun_))
            st.markdown("\n".join(f"- {m}" for m in [*kl, kutu.erken(a), kutu.aralik(a)] if m))      # ilk görülen: iki fiyat; açıklaması altındaki paragrafta
        st.markdown(yorum.oz(a).replace("$", "\\$"))
        if kl and dn_:
            st.markdown(dn_)
        if k["not"]:
            st.caption(k["not"])
        if a["gecerli"]:
            st.caption(an_dili.ne_zaman(a) + (" (bugünkü açık mum okunmadı)" if a["veri"]["acik_mum"] else "") + f" · {f(a['fiyat'])} {pz['para']} · {TAVSIYE}")
    if pz["kod"] == "kripto":
        st.caption("Kripto 7/24 işlem görür: günlük mum her gün Türkiye saatiyle 03.00'te kapanır, hafta pazar biter. Fiyat ve hacim Yahoo'nun borsalar ortalamasıdır; senin borsandaki fiyat biraz farklı olabilir.")
    if a["veri"]["notlar"] + a["hatalar"]:
        st.warning("  \n".join(a["veri"]["notlar"] + a["hatalar"]))
    if not a["gecerli"]:
        return
    if pz.get("alinmaz"):
        st.caption("Endeks doğrudan alınıp satılmaz; aşağıdaki yerler yön okumak içindir, bu yüzden adet yazılmaz.")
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
    with st.expander("Analist anlatıyor: neden?", icon=":material/record_voice_over:", expanded=True):
        st.markdown(" ".join(anlatim.oz(a)).replace("$", "\\$"))
    sn = a["senaryo"]
    pl = {k_: sn[k_] for k_ in ("yakin", "cekilme", "kirilim") if sn.get(k_)}
    sec = None
    if pl:
        sec = st.segmented_control("Grafikte gösterilecek plan", ["motor", *pl], format_func=lambda q: "Motorun seçimi" if q == "motor" else pl[q]["ad"], default="motor", key=f"kurum_plan_{sembol}")
        sec = None if sec == "motor" else sec
    st.iframe(grafik.html(a, 700, sec), height=710, alt=f"{a['ad']} grafiği: mumlar, ortalamalar, destek ve dirençler, yapı kırılımları, RSI ve MACD")
    with st.container(border=True, key="kurum_kutu"):
        st.markdown("##### :material/record_voice_over: Kısa plan")
        st.markdown("\n\n".join(m for m in kutu.ekran(a) if m).replace("$", "\\$"))      # denetçiden geçmeyen satır boş gelir
        st.caption((f"{a['tarih']:%d.%m.%Y} kapanışına göre. " if not a["canli"] else f"{an_dili.ne_zaman(a)} ile yazıldı; şartlar yine günlük kapanışla tamamlanır. ") + ("" if olasilik.kural_gecti("al") else "Bu alım kuralı geçmişte kazandırmadı; plan izlemek içindir. ") + TAVSIYE)
    st.caption("Ok tahmin değil, koşuldur: fiyat o seviyeyi günlük kapanışla geçerse bakılacak yer. Gri alan hissenin olağan hareket alanıdır. Bütün eski çizimler Katmanlar düğmesinde.")
    _islem_plani(a, sembol)
    if pl:
        st.markdown("##### Alım ve satım yerleri")
        for c, p in zip(st.columns(len(pl)), pl.values()):
            with c:
                _plan_karti(p, a["birincil"]["olasilik"] if p.get("calisti") and a["birincil"] else None, k["karar"] == "UZAK DUR")
        if not olasilik.kural_gecti("al"):
            st.caption(":material/info: Bu yerler grafiğe göre hesaplandı, kazandırdığı kanıtlanmadı: geçmişte bu kuralla yapılan alımlar rastgele alımdan iyi çıkmadı. Gözlem ve öğrenme için kullan.")
        if not pz.get("alinmaz"):
            st.session_state.setdefault(an, 100_000)
            st.number_input(f"{'Kriptoya' if pz['kod'] == 'kripto' else 'Dövize' if pz.get('ondalik') else 'Borsaya'} ayırdığın toplam para ({pz['para']})", min_value=1_000, step=5_000, key=an, on_change=esitle and esitle[0], args=esitle and esitle[1], help=pazar.uyarla("Lot sayısı, tek işlemde en çok %1 kayıp ve tek hisseye en çok %20 para kuralıyla hesaplanır. Açık işlemlerin toplam riski en çok %4, aynı sektörde en çok 2 işlem olur.") if pz["kod"] != "kripto" else "Adet, tek işlemde en çok %1 kayıp ve tek coine en çok %20 para kuralıyla hesaplanır. Açık işlemlerin toplam riski en çok %4 olur.")
            if hesap is not None:
                st.caption(hesap["uyari"] or pozisyon.ozet(a))
    st.markdown("##### Destekler ve dirençler")
    st.dataframe(_seviye_tablosu(a), hide_index=True, alt="Destek ve direnç bölgeleri, güçleri ve geçmiş dönme payları")
    st.caption(pazar.uyarla("Denedi / döndü / geçti: son bir yılda fiyat dirence **alttan**, desteğe **üstten** kaç kez geldi; kaçında en az bir günlük olağan hareket kadar geri döndü, kaçında öbür yana geçti."))
    if olasilik.sonuc() and not olasilik.guc_ise_yarar():
        st.caption("Güç, seviyede kaç işaretin buluştuğunu söyler. Ölçümde güçlü seviye zayıftan ancak " + " / ".join(s(100 * q) for q in olasilik.sonuc()["t5"]["guclu_farki"]) + " puan daha çok döndü; güçlü yazması tutacağı anlamına gelmez.")
    if olasilik.sonuc() and not olasilik.seviye_rastgeleden_iyi():
        st.caption("**Döner / Kırar nasıl hesaplandı?** Geçmişte bu güçteki bölgelere değen fiyatın 10 gün içinde en az 1 günlük olağan hareket kadar geri dönme ya da bölgeyi kapanışla geçme payı. "
                   "Aynı uzaklığa rastgele konan çizgilerde de pay aynı çıktı; bu yüzden yüzde o seviyeye özgü bir üstünlük değildir ve grafikte yazılmaz.")
    st.markdown("##### Ne olursa ne yaparım?")
    ay = {q["baslik"]: q for q in yorum.ayrinti(a)}
    dort = [("Olumlu senaryo (kırılım)", "Direnci kırarsa"), ("İşlem fırsatları (geri çekilme)", "Çalışan alım yeri" if (sn["cekilme"] or {}).get("calisti") else "Desteğe çekilirse"), ("Yakın geri çekilme planı", "Yakındaki desteğe çekilirse"), ("Olumsuz senaryo", "Desteği kaybederse"), ("Yatay senaryo", "Arada kalırsa")]
    with st.grid("auto", min_column_width=300) as g:
        for b, ad in dort:
            if b in ay:
                with st.container(border=True):
                    st.markdown(f"**{ad}**")
                    st.markdown(ay[b]["metin"])
                    if ay[b]["kanit"]:
                        st.caption(ay[b]["kanit"])
    uz = uzun.satirlar(a)
    sr = uzun.sira_metni(sembol, ilk5) if pz["kod"] == "bist" else []
    if uz or sr:
        st.markdown("##### Uzun vade" + (" ve aylık sıralama" if sr else ""))
        with st.grid("auto", min_column_width=300) as g:
            if uz:
                with st.container(border=True):
                    st.markdown("**Uzun vade (haftalar, aylar)**")
                    st.markdown(" ".join(uz))
                    st.caption("Evre ve 7 şart bir tanımdır, geçmişte sınanmadı. Alım yeri vermez; yeni alım kararı yukarıdaki Teknik'tedir.")
                    with st.expander("7 şart tek tek"):
                        for ad_, ok_ in uzun.oku(a)["sart"]:
                            st.markdown(f"{':material/check:' if ok_ else ':material/close:'} {pazar.uyarla(ad_)}")
            if sr:
                with st.container(border=True):
                    st.markdown("**Aylık ilk 5 sıralaması**")
                    for m_ in sr:
                        st.markdown(m_)
    with st.expander("Sorular ve kısa cevaplar", icon=":material/help:", expanded=True):
        for q_, c_ in sorular.cevaplar(a):
            st.markdown(f"**{q_}** {c_}")
    with st.expander("Motor bu karara nasıl geldi? (13 adım)", icon=":material/account_tree:"):
        im = {"+": ":green-badge[yukarı]", "-": ":red-badge[aşağı]", "=": ":gray-badge[nötr]", "!": ":blue-badge[karar]"}
        for n_, q_ in enumerate(anlatim.zincir(a), 1):
            st.markdown(f"{f'{n_}.' if q_['etki'] != '!' else '→'} **{q_['ad']}** {im[q_['etki']]} {q_['bulgu']}")
        st.caption("Kararı ana yön, göreli güç ve alım yerinin çalışması belirler; öteki adımlar açıklar, puan toplanıp karar üretilmez.")
    with st.expander("Ayrıntılı analiz", icon=":material/article:"):
        st.markdown("**Analistin uzun anlatımı**")
        for p_ in anlatim.anlat(a):
            st.markdown(p_.replace("$", "\\$"))
        for q in ay.values():
            if q["baslik"] not in dict(dort):
                st.markdown(f"**{q['baslik']}**  \n{q['metin']}")
                if q["kanit"]:
                    st.caption(q["kanit"])
    if a.get("cumle_hatasi"):
        st.warning(f"{len(a['cumle_hatasi'])} cümle ham fiyatla uyuşmadığı için gösterilmedi: " + "; ".join(dict.fromkeys(q["kural"] for q in a["cumle_hatasi"])) + ".", icon=":material/report:")
    with st.expander(f"Veri tutarlılığı kontrolü: {sum(q['tamam'] for q in kt)} / {len(kt)} geçti", icon=":material/rule:"):
        for q in kt:
            st.markdown(f"{':material/check:' if q['tamam'] else ':material/error:'} {q['ad']}" + (f" ({q['detay']})" if q["detay"] else ""))
    if not pz["olculdu"]:
        st.caption("Aşağıdaki üç bölümdeki sınavlar BIST hisselerinde yapıldı. " + ("Aynı yön sözleri ABD hisselerinde tutmadı (olcum/RAPOR_43_ABD.md)." if pz["kod"] == "abd" else "Aynı okumalar kriptoda tutmadı." if pz["kod"] == "kripto" else "Bu pazarda sınanmadı."))
    if pz["kod"] == "kripto":
        _kripto_sinavi()
    with st.expander("Bu yorumlar geçmişte ne kadar tuttu?", icon=":material/fact_check:"):
        _yorum_sinavi()
    with st.expander("Hangi çizgiye ne kadar güvenilir? (Kaufman, ortalamalar, Bollinger...)", icon=":material/rule_settings:"):
        _kaynaklar()
    with st.expander("Bu motora ne kadar güvenebilirim?", icon=":material/fact_check:"):
        _guven()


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
