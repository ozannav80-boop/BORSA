"""Sitenin menüsü, telefon alt çubuğu ve ortak görünümü (26.12.2026, kullanıcı isteği: "ana menüyü daha okunaklı yap, özellikle telefon menüsünü").

Masaüstünde menü üstte, telefonda parmağın yetiştiği yerde altta durur. Sayfa listesi tek yerdedir: SAYFALAR.
"""
from __future__ import annotations

import streamlit as st

CSS = """
<style>
/* ---- okunaklılık: soluk griler açıldı, küçük yazılar büyüdü ---- */
:root{--y2:#B4BCCA;--kart2:#0F172A;--iyi:#34D399;--orta:#FBBF24;--zayif:#F87171;}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p{color:#B4BCCA!important;opacity:1!important;font-size:.86rem!important;line-height:1.5;}
.stApp [data-testid="stMarkdownContainer"] p, .stApp [data-testid="stMarkdownContainer"] li{line-height:1.6;}
.stApp [data-testid="stMarkdownContainer"] h5{font-size:1.08rem!important;margin-top:.6rem;}
/* üst menü: yazı büyük, seçili sayfa belirgin */
[data-testid="stTopNavLink"]{padding:8px 14px!important;border-radius:10px!important;}
[data-testid="stTopNavLink"] span{font-size:.97rem!important;font-weight:500;}
[data-testid="stTopNavLink"][aria-current="page"]{background:rgba(99,102,241,.22)!important;}
/* ---- telefon alt çubuğu ---- */
.st-key-alt_menu{display:none;}
@media (max-width:768px){
 .block-container, [data-testid="stMainBlockContainer"]{padding:.1rem .9rem 6.6rem!important;}
 [data-testid="stHeader"], [data-testid="stSidebar"]{display:none!important;}                     /* menü altta; üstteki gizli menü düğmesine gerek kalmadı */
 .st-key-tur_sec, .st-key-tur_sec [data-testid="stButtonGroup"], .st-key-tur_sec [role="radiogroup"], .st-key-gorunum, .st-key-gorunum [data-testid="stButtonGroup"], .st-key-gorunum [role="radiogroup"]{width:100%!important;}
 .st-key-ust_satir > div:has(.st-key-tur_sec):not(:has(.st-key-ara_satir)){flex:1 1 100%!important;width:100%!important;}
 .st-key-tur_sec button{flex:1 1 auto!important;padding:0 4px!important;min-width:0!important;}
 .st-key-gorunum button{flex:1 1 auto!important;min-height:44px!important;}
 .st-key-tur_sec button p{font-size:.88rem!important;}
 .st-key-alt_menu{display:flex!important;position:fixed;left:0;right:0;bottom:0;z-index:999990;width:100vw!important;max-width:100vw!important;background:#0B0F19;border-top:1px solid #263043;padding:6px 6px calc(6px + env(safe-area-inset-bottom));gap:2px!important;}
 .st-key-alt_menu > div{flex:1 1 0!important;min-width:0!important;width:auto!important;}
 .st-key-alt_menu [data-testid="stPageLink"]{width:100%!important;}
 .st-key-alt_menu [data-testid="stPageLink-NavLink"], .st-key-alt_menu [data-testid="stPopover"] button{display:flex!important;flex-direction:column!important;align-items:center!important;justify-content:center!important;gap:3px!important;width:100%!important;min-height:52px!important;padding:5px 2px!important;border:0!important;border-radius:12px!important;background:transparent!important;margin:0!important;}
 .st-key-alt_menu [data-testid="stPageLink-NavLink"] p, .st-key-alt_menu [data-testid="stPopover"] button p{font-size:.74rem!important;font-weight:500!important;line-height:1.1!important;color:#B4BCCA!important;white-space:nowrap;margin:0!important;}
 .st-key-alt_menu [data-testid="stIconMaterial"]{font-size:1.5rem!important;color:#B4BCCA!important;}
 .st-key-alt_menu [class*="st-key-alt_secili"] [data-testid="stPageLink-NavLink"]{background:rgba(99,102,241,.2)!important;}
 .st-key-alt_menu [class*="st-key-alt_secili"] [data-testid="stIconMaterial"], .st-key-alt_menu [class*="st-key-alt_secili"] p{color:#fff!important;}
 .st-key-alt_menu [data-testid="stPopover"] button > div, .st-key-alt_menu [data-testid="stPopover"] button > div > div, .st-key-alt_menu [data-testid="stPopover"] button span[data-has-shortcut]{display:flex!important;flex-direction:column!important;align-items:center!important;justify-content:center!important;gap:3px!important;margin:0!important;}
 .st-key-alt_menu [data-testid="stPopover"] button > div > div[aria-hidden="true"]{display:none!important;}
 .st-key-alt_menu [data-testid="stPopover"]{margin:-6px 0!important;}                              /* sayfa bağlantılarıyla aynı hizada */
 /* parmakla basılan her şey en az 40 px */
 .stApp [data-testid="stBaseButton-pills"], .stApp [data-testid="stBaseButton-pillsActive"], .stApp [data-testid="stBaseButton-segmented_control"], .stApp [data-testid="stBaseButton-segmented_controlActive"]{min-height:40px!important;}
 .stApp [data-testid="stMarkdownContainer"] p, .stApp [data-testid="stMarkdownContainer"] li{font-size:1rem;}
 h1{font-size:1.45rem!important;}
}
[data-testid="stPopoverBody"] [data-testid="stPageLink-NavLink"]{padding:9px 10px!important;align-items:flex-start!important;}
[data-testid="stPopoverBody"] [data-testid="stPageLink-NavLink"] p{white-space:normal!important;font-weight:400!important;font-size:.88rem!important;line-height:1.4!important;color:#B4BCCA!important;}
[data-testid="stPopoverBody"] [data-testid="stPageLink-NavLink"] p strong{font-weight:600;font-size:1rem;color:#F9FAFB;}
/* yana kayan tek satır: hızlı seçim ve türler */
.st-key-hizli_satir [role="radiogroup"], .st-key-hizli_satir [data-testid="stButtonGroup"] > div{scrollbar-width:none;}
@media (max-width:768px){
 .st-key-hizli_satir [role="radiogroup"], .st-key-hizli_satir [data-baseweb="button-group"]{flex-wrap:nowrap!important;overflow-x:auto!important;padding-bottom:4px;-webkit-mask-image:linear-gradient(90deg,#000 88%,transparent);mask-image:linear-gradient(90deg,#000 88%,transparent);}
 .st-key-hizli_satir button{flex:0 0 auto!important;}
}
/* ---- temel analiz parçaları ---- */
.bl-ust{background:linear-gradient(180deg,#131C31,#111827);border:1px solid var(--kenar);border-radius:16px;padding:18px 18px 14px;margin-bottom:4px;}
.bl-kenar-iyi{border-color:rgba(52,211,153,.45);} .bl-kenar-orta{border-color:rgba(251,191,36,.45);} .bl-kenar-zayif{border-color:rgba(248,113,113,.45);}
.bl-etiket{font-size:.82rem;color:var(--y2);font-weight:500;margin-bottom:4px;}
.bl-baslik{font-size:1.3rem;font-weight:700;letter-spacing:-.01em;color:var(--y1);line-height:1.3;}
.bl-baslik + .bl-metin{margin-top:6px;}
.bl-metin{font-size:.97rem;line-height:1.55;color:#DCE1EA;}
.bl-alt{font-size:.82rem;color:var(--y2);line-height:1.5;margin-top:10px;}
.bl-izgara{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:4px 0;}
.bl-izgara.uclu{grid-template-columns:repeat(3,minmax(0,1fr));}
.bl-kart{background:var(--kart);border:1px solid var(--kenar);border-radius:14px;padding:14px 16px;}
.bl-kart-ust{display:flex;justify-content:space-between;align-items:flex-start;gap:10px;}
.bl-soru{font-size:1rem;font-weight:600;color:var(--y1);line-height:1.35;}
.bl-sayi{font-family:'JetBrains Mono',monospace;font-variant-numeric:tabular-nums;font-size:1.5rem;font-weight:600;color:var(--y1);margin:6px 0 4px;}
.bl-rozet{flex:none;display:inline-flex;align-items:center;gap:5px;font-size:.8rem;font-weight:600;padding:3px 10px;border-radius:999px;border:1px solid;}
.bl-rozet.bl-iyi{color:var(--iyi);background:rgba(16,185,129,.12);border-color:rgba(16,185,129,.4);} .bl-rozet.bl-orta{color:var(--orta);background:rgba(245,158,11,.12);border-color:rgba(245,158,11,.4);}
.bl-rozet.bl-zayif{color:var(--zayif);background:rgba(239,68,68,.12);border-color:rgba(239,68,68,.4);} .bl-rozet.bl-yok{color:var(--y2);background:transparent;border-color:#374151;}
.bl-yazi-iyi{color:var(--iyi)!important;} .bl-yazi-zayif{color:var(--zayif)!important;} .bl-yazi-orta{color:var(--orta)!important;}
.bl-kucuk{font-size:.82rem;color:var(--y2);line-height:1.45;} .bl-yok-yazi{font-size:.8rem;color:#8B95A7;}
.bl-cubuk{display:inline-block;width:72px;height:8px;border-radius:8px;background:#263043;overflow:hidden;vertical-align:middle;margin-right:6px;} .bl-cubuk.tam{width:100%;margin:8px 0 0;}
.bl-cubuk i{display:block;height:100%;border-radius:8px;} .bl-cubuk i.bl-iyi{background:#10B981;} .bl-cubuk i.bl-orta{background:#F59E0B;} .bl-cubuk i.bl-zayif{background:#EF4444;} .bl-cubuk i.bl-yok{background:#374151;}
.bl-ustalar{display:grid;grid-template-columns:repeat(auto-fit,minmax(135px,1fr));gap:10px;margin:2px 0 6px;}
.bl-usta{background:var(--kart);border:1px solid var(--kenar);border-radius:12px;padding:12px 14px;} .bl-usta .bl-soru{font-size:.9rem;} .bl-usta-puan{font-family:'JetBrains Mono',monospace;color:var(--y2);font-size:.95rem;margin-top:4px;} .bl-usta-puan b{font-size:1.35rem;color:var(--y1);}
.bl-madde{display:grid;grid-template-columns:28px 1fr;gap:10px;padding:12px 0;border-top:1px solid var(--kenar);} .bl-madde:first-child{border-top:0;}
.bl-isaret{width:26px;height:26px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;font-weight:700;font-size:.85rem;} .bl-isaret.bl-iyi{background:rgba(16,185,129,.18);color:var(--iyi);} .bl-isaret.bl-zayif{background:rgba(239,68,68,.16);color:var(--zayif);} .bl-isaret.bl-yok{background:#1F2937;color:var(--y2);}
.bl-esik{color:var(--y2);font-size:.88rem;} .bl-neden{font-size:.88rem;color:var(--y2);line-height:1.5;margin-top:3px;}
.bl-not{background:#10182B;border:1px solid #26324A;border-radius:12px;padding:12px 14px;font-size:.93rem;line-height:1.55;color:#DCE1EA;margin:4px 0;}
.bl-liste{margin:6px 0 0;padding-left:18px;} .bl-liste li{margin:4px 0;line-height:1.5;}
.bl-neden{font-size:.86rem;color:var(--y2);font-weight:400;white-space:normal;line-height:1.35;}
.bl-puanlar{display:grid;grid-template-columns:repeat(2,minmax(0,200px));gap:10px;margin-bottom:14px;} .bl-pkutu{background:#0B1120;border:1px solid var(--kenar);border-radius:12px;padding:10px 14px;} .bl-psayi{font-family:'JetBrains Mono',monospace;color:var(--y2);font-size:1rem;} .bl-psayi b{font-size:1.7rem;color:var(--y1);}
.bl-oku{padding:13px 0;border-top:1px solid var(--kenar);} .bl-oku:first-child{border-top:0;} .bl-gor{font-size:1rem;line-height:1.6;color:var(--y1);margin:3px 0;}
.bl-olcu{display:grid;grid-template-columns:minmax(0,1.5fr) .7fr .7fr 1.1fr;gap:8px;align-items:center;padding:9px 0;border-top:1px solid var(--kenar);font-size:.93rem;color:#DCE1EA;} .bl-kart-ust + .bl-olcu{border-top:0;} .bl-olcu b{font-family:'JetBrains Mono',monospace;color:var(--y1);font-weight:600;text-align:right;} .bl-olcu > .bl-kucuk{text-align:right;} .bl-cubuk-h{white-space:nowrap;text-align:right;}
.bl-olcu-bas{border:0;padding:0 16px;font-size:.8rem;color:var(--y2);} .bl-olcu-bas b{font-family:inherit;font-weight:500;color:var(--y2);}
@media (min-width:769px){.bl-olcu-bas{max-width:calc(50% - 6px);}}
.bl-tablo{overflow-x:auto;border:1px solid var(--kenar);border-radius:12px;background:var(--kart);margin:4px 0 10px;-webkit-overflow-scrolling:touch;} .bl-tablo:focus-visible{outline:2px solid #6366F1;}
.bl-tablo table{border-collapse:collapse;width:100%;font-size:.92rem;} .bl-tablo th{color:var(--y2);font-weight:500;font-size:.83rem;text-align:right;padding:10px 12px;border-bottom:1px solid #2A3548;white-space:nowrap;} .bl-tablo td{padding:10px 12px;text-align:right;border-bottom:1px solid var(--kenar);white-space:nowrap;font-variant-numeric:tabular-nums;color:#E5E9F0;}
.bl-tablo tr:last-child td{border-bottom:0;} .bl-tablo th:first-child,.bl-tablo td:first-child{text-align:left;position:sticky;left:0;background:var(--kart);z-index:1;} .bl-tablo td:first-child{white-space:normal;min-width:128px;color:var(--y1);} .bl-tablo tr.vurgu td{background:#1B2440;} .bl-tablo .poz{color:var(--iyi)!important;} .bl-tablo .neg{color:var(--zayif)!important;}
@media (max-width:768px){.bl-izgara,.bl-izgara.uclu{grid-template-columns:1fr;gap:10px;} .bl-ustalar{grid-template-columns:repeat(2,minmax(0,1fr));} .bl-baslik{font-size:1.18rem;} .bl-tablo td,.bl-tablo th{padding:10px 8px;} .bl-tablo td:first-child{min-width:104px;} .bl-olcu{grid-template-columns:minmax(0,1.35fr) .75fr .75fr 1fr;gap:6px;} .bl-olcu .bl-cubuk{width:44px;}}
/* ---- ana sayfa ---- */
.an-serit{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:10px;margin:2px 0 6px;} .an-kutu{background:var(--kart);border:1px solid var(--kenar);border-radius:12px;padding:11px 13px;} .an-kutu .d{font-family:'JetBrains Mono',monospace;font-size:1.1rem;font-weight:600;color:var(--y1);margin:2px 0;white-space:nowrap;} .an-kutu .y{font-size:.86rem;font-weight:600;}
@media (max-width:1100px){.an-serit{grid-template-columns:repeat(3,minmax(0,1fr));}} @media (max-width:560px){.an-serit{grid-template-columns:repeat(2,minmax(0,1fr));}}
.an-liste{display:flex;flex-direction:column;} .an-satir{display:flex;justify-content:space-between;gap:10px;padding:9px 0;border-top:1px solid var(--kenar);font-size:.95rem;} .an-satir:first-child{border-top:0;} .an-satir span:last-child{font-family:'JetBrains Mono',monospace;font-weight:600;}
</style>
"""

# (anahtar, tam ad, telefonda kısa ad, simge, adres, telefonda altta mı, ne işe yarar)
SAYFALAR = (
    ("ana", "Analiz", "Analiz", ":material/search:", None, True, "Hisse, altın, döviz ya da kripto ara; teknik ve temel analizini aç."),
    ("bugun", "Bugün", "Bugün", ":material/today:", "bugun", True, "Piyasanın durumu, BIST 50 kararları ve aylık ilk 5."),
    ("sirketler", "Şirketler", "Şirketler", ":material/leaderboard:", "sirketler", True, "Borsa İstanbul'daki şirketleri kârlılık, borç, büyüme ve fiyata göre sırala; sektörlere bak."),
    ("ustalar", "Usta yatırımcılar", "Ustalar", ":material/school:", "ustalar", True, "Buffett, Graham, Lynch ve ötekiler neye bakar; bilanço nasıl okunur?"),
    ("enflasyon", "Enflasyon hesabı", "Enflasyon", ":material/trending_up:", "enflasyon", False, "Paran enflasyonu, doları ve altını yendi mi?"),
    ("araclar", "Araçlarım", "Araçlarım", ":material/construction:", "araclarim", False, "Portföy, takip listesi, aylık sıralama, işlem günlüğü."))


def alt_menu(sayfa: dict, secili: str) -> None:
    """Telefonda ekranın altında duran menü. Masaüstünde gizlidir; orada üst menü vardır. sayfa: {anahtar: st.Page}"""
    with st.container(key="alt_menu", horizontal=True, wrap=False, gap="small"):
        for k, _, kisa, simge, _, altta, ne in SAYFALAR:
            if altta:
                with st.container(key=f"alt_{'secili' if k == secili else 'sayfa'}_{k}"):
                    st.page_link(sayfa[k], label=kisa, icon=simge, help=None, width="stretch")
        with st.container(key="alt_secili_menu" if secili in ("enflasyon", "araclar") else "alt_sayfa_menu"):
            with st.popover("Menü", icon=":material/menu:", width="stretch"):
                for k, ad, _, simge, _, _, ne in SAYFALAR:
                    st.page_link(sayfa[k], label=f"**{ad}**  \n{ne}", icon=simge, width="stretch")
