"""VİOP'un sade ekranı: "bu planı hisseyle mi VİOP'la mı?" kartı, kısa tanıtım ve bugünkü planların listesi. Hesap ve cümleler risk/viop_kiyas.py'dedir."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Callable

import pandas as pd
import streamlit as st

import para_kutusu
from kurum import pazar, yakin
from kurum.bicim import adet, f
from risk import viop_bulten
from risk import viop_kiyas as V

NEDIR = """
- **VİOP nedir?** Hisseyi bugün almak yerine "ileri tarihte şu fiyattan alırım" sözleşmesi yaparsın. Paranın tamamını değil, **teminat** denen küçük bir bölümünü yatırırsın.
- **1 sözleşme = 100 pay.** Yarım sözleşme olmaz. Küçük parayla riski ayarlamak bu yüzden zordur.
- **Neden cazip görünür?** 40.000 TL'lik hisseyi yaklaşık 6.000 TL ile taşırsın. Hisse %5 çıkarsa 2.000 TL kazanırsın; bu, yatırdığın paranın %33'üdür.
- **Neden tehlikeli?** Hisse %5 düşerse aynı 2.000 TL gider. Hissede bekleyebilirsin; VİOP'ta teminat eriyince ek para istenir, yatırmazsan pozisyon zararla kapatılır.
- **Süresi vardır.** Her sözleşme ayın son iş günü biter. Vadeli fiyat genelde hisseden pahalıdır ve bu fark gün geçtikçe erir: hisse yerinde sayarsa bile para kaybedersin.
- **Düşüşten kazanmak** da VİOP'ta mümkündür (kısa pozisyon). Denediğimiz düşüş kuralı geçmiş sınavda tutmadığı için uygulama kısa pozisyon yazmaz.
"""


def bugun() -> date:
    return (datetime.now(timezone.utc) + timedelta(hours=3)).date()


@st.cache_data(ttl=1800, show_spinner=False, max_entries=4)
def _bulten(gun: date) -> dict:
    d = viop_bulten.son(gun)
    if d is None:
        raise ValueError("bülten yok")                                           # hata önbelleğe girmez, sonraki açılışta yeniden denenir
    return d


def bulten() -> dict | None:
    """Borsa İstanbul'un son VİOP bülteni; alınamazsa None (ekran hesapla bulunan fiyata döner)."""
    try:
        return _bulten(bugun())
    except Exception:
        return None


def nedir() -> None:
    with st.expander("VİOP nedir? Bir dakikada", icon=":material/school:"):
        st.markdown(NEDIR)


def kart(kod: str, fiyat: float, h: dict | None, sart: str = "", neden: str = "", tanit: str = "", senaryo: list[tuple[str, str]] = (), geldi: bool = False, canli: bool = False) -> None:
    """Sayfanın en üstü. h: viop_kiyas.hesap çıktısı; plan yoksa None. senaryo: Teknik'in "ne olursa ne olur" satırları (kutu.senaryolar)."""
    k, et, nd = V.firsat(h, geldi, canli)
    kutu, bas = {"var": st.success, "yok": st.warning}.get(k, st.info), et if h is None else f"{et}: {nd}"
    if h is None:
        kutu(f"{neden} VİOP'ta da alım planı yok; kaldıraç, olmayan bir planı iyi yapmaz." + (f"\n\n{tanit}" if tanit else ""), title=bas, icon=":material/pause_circle:")
        if senaryo:
            st.markdown("**Bundan sonra ne olabilir?** (Teknik'in senaryoları, hisse fiyatıyla)\n\n" + "\n".join(f"- **{b}:** {m}" for b, m in senaryo))
        return
    kutu(V.ongoru(kod, fiyat, h, sart), title=bas, icon=":material/balance:")
    for m in V.engeller(h):
        st.markdown(f":material/priority_high: {m}")
    st.markdown(f"**Aynı {adet(h['adet'])} pay: hisse alsan, VİOP'ta {h['n']} sözleşme alsan**")
    st.table(pd.DataFrame(V.tablo(h), columns=["", "Hisse", "VİOP"]).set_index(""), alt="Aynı planın hisse ve VİOP karşılığı")      # st.dataframe telefonda VİOP sütununu ekran dışında bırakıyordu
    st.caption(("" if h["sigar"] else "Paran yetmediği için sayılar 1 sözleşme içindir. ") + V.TABLO_NOTU)
    st.markdown("**Bu tablo ne diyor?**\n\n" + "\n".join(f"- {m}" for m in V.neden(h)))
    st.markdown("**VİOP'ta yapacaksan sırası**\n\n" + "\n".join(f"{i}. {m}" for i, m in enumerate(V.adimlar(h), 1)))
    st.caption(f"{V.KANITSIZ} {V.TAVSIYE}")


def cevap(s: list[dict]) -> None:
    """Sekmenin en üstü: fırsat var mı, yok mu? s: viop_kiyas.satirlar."""
    grup = {k: [q for q in s if q["firsat"][0] == k] for k in V.SIRA}
    for q in grup["var"]:
        st.success(f"{V.emir(q['h'])}\n\n{V.KANITSIZ}", title=f"FIRSAT VAR (gözlem): {q['kod']}", icon=":material/notifications_active:")
    for q in grup["kapanis"]:
        st.info(f"Şart şu an tamam ama gün bitmedi; kapanışta bozulabilir. Akşam yeniden bak. Kesinleşirse: {V.emir(q['h'])}", title=f"KAPANIŞI BEKLE: {q['kod']}", icon=":material/schedule:")
    if grup["var"] or grup["kapanis"]:
        return
    if grup["bekle"]:
        m = "\n".join(f"- **{q['kod']}** {f(q['fiyat'])}: {yakin.sart(q['plan'])}" for q in grup["bekle"])
        st.info(f"Planı VİOP'a uyan ama şartı henüz gelmeyen hisseler:\n\n{m}", title="Şu an VİOP'ta fırsat yok, beklenenler var", icon=":material/hourglass_top:")
        return
    say: dict[str, list[str]] = {}
    for q in s:
        say.setdefault(q["firsat"][2], []).append(q["kod"])
    st.warning("\n".join(f"- {', '.join(v)}: {k}." for k, v in say.items()) if s else "VİOP sözleşmesi olan hiçbir hissede yakın bir alım planı yok. Beklemek de bir karardır.", title="Şu an VİOP'ta fırsat yok", icon=":material/block:")


def liste(oku: Callable[[], dict | None], ac: Callable[[str], None], para: Callable[[], float], tara: Callable[[], None] = lambda: None, kapanis=None, sinir=None) -> None:
    """Araçlarım > VİOP: "şu an VİOP'ta fırsat var mı?" oku: BIST 50 listesi (akşamın ya da düğmeyle o anki). para: adetlerin dayandığı para. tara: güncelleme düğmesi."""
    from kurum import liste as _kl
    st.markdown("#### VİOP'ta fırsat var mı?")
    yer = st.container()
    c1, c2 = st.columns(2)
    para_kutusu.kutu("Yatırıma ayırdığın toplam para (TL)", "TL", "viopl_para", yer=c1)
    tem = c2.number_input("Teminat oranı (%)", 3.0, 100.0, 100 * V.TEMINAT, step=1.0, key="viopl_tem", help="Aracı kurumunun istediği oran; hisseye ve kuruma göre değişir.") / 100
    tara()
    l, b, S = oku(), bulten(), para()
    pazar.ayarla("bist")
    if not l or not b:
        yer.info("BIST 50 listesi ya da Borsa İstanbul'un VİOP bülteni şu an okunamadı; fırsat olup olmadığı bilinmiyor. Biraz sonra yeniden dene.")
        return
    if S <= 0:
        yer.warning("Günlükteki kapanan zararlar kutuya yazdığın paradan büyük. Kutuya zararlardan önceki paranı yaz.")
        return
    s = V.satirlar(l, b, bugun(), S, tem, kapanis=kapanis, sinir=sinir)
    with yer:
        cevap(s)
        disarida = sorted(set(b["pay"]) - {z["sembol"].removesuffix(".IS") for z in l["kararlar"]})
        st.caption(f"Hisseler: {_kl.zaman(l)}. Vadeli fiyat: Borsa İstanbul, {b['tarih']:%d.%m.%Y} gün sonu." + (f" Taranmayanlar (BIST 50 dışı): {', '.join(disarida)}; bunlara hisse sayfasından bak." if disarida else ""))
    if s:
        st.markdown("**Yakın planı olan hisseler**")
        st.dataframe(pd.DataFrame([{"Hisse": q["kod"], "Fırsat": {"var": "VAR (gözlem)", "kapanis": "Kapanışı bekle", "bekle": "Şart bekleniyor", "yok": "Yok"}[q["firsat"][0]], "Neden": q["firsat"][2], "Giriş": f(q["h"]["giris"]),
                                    "Hedefler": f"{f(q['h']['h1'])} / {f(q['h']['h2'])}", "Stop": f(q["h"]["stop"]), "1 sözleşme teminatı": V.tl(q["h"]["viop"]["bagli"] / q["h"]["n"]),
                                    "1 sözleşmede kayıp": V.tl(-q["h"]["viop"]["kayip_gec"] / q["h"]["n"]), "Gereken en az para": V.tl(q["h"]["enaz"], 1000), "Şart": yakin.sart(q["plan"])} for q in s]),
                     hide_index=True, width="stretch", alt="Yakın planı olan hisselerin VİOP karşılığı")
        st.caption("Gereken en az para: tek sözleşmenin kaybı paranın %1'ini geçmesin diye. Ayrıntı için hisseye bas.")
        with st.container(horizontal=True):
            for q in s:
                if st.button(q["kod"], key=f"viopl_{q['kod']}", icon=":material/open_in_new:"):
                    ac(q["kod"])
    nedir()
    st.caption(V.KANITSIZ)
