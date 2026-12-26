"""Usta yatırımcılar: araştırma raporunun ekrandaki hali. Metin tek yerdedir: ARASTIRMA_TEMEL_USTALAR.md."""
from __future__ import annotations

import re
from pathlib import Path

import streamlit as st

RAPOR = Path(__file__).resolve().parent.parent / "ARASTIRMA_TEMEL_USTALAR.md"
USTA = ("Warren Buffett", "Benjamin Graham", "Peter Lynch", "Terry Smith", "Joel Greenblatt", "Joseph Piotroski", "Philip Fisher")
BOLUM = {"Kısaca": "Kısaca", "Ustalar": None, "Bilanço okuma": "Bilanço nasıl okunur?", "Türkiye'de dikkat": "Türkiye'de dikkat edilecekler", "İşe yarıyor mu?": "Bu yöntemler gerçekten işe yarıyor mu?", "Sözlük": "Sözlük"}


def bolumler(metin: str | None = None) -> dict[str, str]:
    """{başlık: gövde}, raporun '## ' başlıklarına göre."""
    p = re.split(r"^## (.+)$", metin if metin is not None else RAPOR.read_text(encoding="utf-8"), flags=re.M)
    return {p[n].strip(): p[n + 1].strip() for n in range(1, len(p) - 1, 2)}


def sayfa(sirket_ac=None) -> None:
    b = bolumler()
    st.markdown("# Usta yatırımcılar neye bakar?")
    st.caption("Uzun vadeli yatırımın tanınmış isimleri bir şirketi nasıl inceler, bilanço nasıl okunur? Kaynaklarıyla, sade Türkçe.")
    sec = st.pills("Bölüm", list(BOLUM), default="Kısaca", key="us_bolum", required=True, label_visibility="collapsed") or "Kısaca"
    if sec == "Ustalar":
        ad = st.pills("Usta", USTA, default=USTA[0], key="us_ad", required=True, label_visibility="collapsed") or USTA[0]
        with st.container(border=True):
            st.markdown(f"### {ad}\n\n{b[ad]}")
    else:
        with st.container(border=True):
            st.markdown(b[BOLUM[sec]])
    with st.container(border=True):
        st.markdown("**Bu soruları bir şirkete sor.** Hissenin sayfasında **Temel** sekmesini, orada **Ustalar** bölümünü aç; bütün sorular şirketin kendi rakamlarıyla cevaplanmış gelir.")
        if sirket_ac:
            with st.container(horizontal=True, gap="small"):
                for k in ("BIMAS", "TUPRS", "ASELS", "GARAN", "AAPL"):
                    if st.button(k, key=f"us_{k}"):
                        sirket_ac(k)
    st.caption("Yatırım tavsiyesi değildir. Bu listelerin Borsa İstanbul'da kazandırdığı ölçülmedi.")
