"""Araçlarım: hisse seçmeden de açılan kişisel araçlar. Araçların kendisi yatirim_paneli.py'dedir; aynı işlevler hisse sayfasındaki Araçlar sekmesinde de durur."""
from __future__ import annotations

from typing import Callable

import streamlit as st

# (ad, simge, ne işe yarar)
ARAC = (("Portföy", ":material/account_balance_wallet:", "Elindekiler, kâr zarar ve risk"), ("Takip", ":material/visibility:", "İzlediğin hisseler"), ("Sıralama", ":material/format_list_numbered:", "Aylık en güçlü hisseler"), ("Ay sonu", ":material/event_repeat:", "Aylık listeye göre ne satılır, ne alınır"),
        ("Tarayıcı", ":material/radar:", "BIST 50'nin teknik kararları"), ("İşlem günlüğü", ":material/edit_note:", "Yaptığın işlemler; kayıp freni ve adet hesabı bunu okur"), ("VİOP", ":material/balance:", "Şu an VİOP'ta fırsat var mı"), ("Analist karnesi", ":material/record_voice_over:", "İzlediğin analistlerin tutan ve tutmayan sözleri"),
        ("Canlı karne", ":material/fact_check:", "Motorun gerçek zamandaki başarısı"), ("Verilerim", ":material/folder_managed:", "Kayıtlarını indir, yükle, sil"))


def sayfa(isler: dict[str, Callable[[], None]], guvenli: Callable) -> None:
    st.markdown("# Araçlarım")
    istenen = st.query_params.get("arac")                                      # ana sayfadaki kısa yol: ?arac=VİOP
    if istenen in {a for a, _, _ in ARAC} and st.session_state.get("_arac_adres") != istenen:
        st.session_state["as_arac"] = istenen
    st.session_state["_arac_adres"] = istenen
    ad = st.pills("Araç", [a for a, _, _ in ARAC], default=None if "as_arac" in st.session_state else ARAC[0][0], key="as_arac", required=True, label_visibility="collapsed", format_func=lambda q: f"{next(i for a, i, _ in ARAC if a == q)} {q}") or ARAC[0][0]
    st.caption(next(n for a, _, n in ARAC if a == ad) + ". Risk hesabı ve tek hissenin VİOP hesabı hissenin sayfasında **Araçlar** sekmesindedir.")
    guvenli(isler[ad], ad)
    st.caption("Yatırım tavsiyesi değildir.")
