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
[data-testid="stTopNavLink"]{padding:8px 11px!important;border-radius:10px!important;}
[data-testid="stTopNavLink"] span{font-size:.97rem!important;font-weight:500;}
[data-testid="stTopNavLink"][aria-current="page"]{background:rgba(99,102,241,.22)!important;}
/* ---- kartlar: bütün sayfalarda aynı zemin ---- */
.st-key-bg_durum, .st-key-bg_motor, .st-key-bg_ilk5, .st-key-bg_al, .st-key-kurum_kutu, [class*="st-key-kt_"]{background:var(--kart)!important;border-color:var(--kenar)!important;border-radius:14px!important;}
[class*="st-key-kt_karar_"]{background:linear-gradient(180deg,#131C31,#111827)!important;padding:18px 20px!important;}
.st-key-kt_karar_green{border-color:rgba(52,211,153,.5)!important;} .st-key-kt_karar_blue{border-color:rgba(129,140,248,.5)!important;} .st-key-kt_karar_orange{border-color:rgba(251,191,36,.45)!important;} .st-key-kt_karar_red{border-color:rgba(248,113,113,.45)!important;}
[class*="st-key-kt_karar_"] h4{font-size:1.3rem!important;font-weight:700!important;padding:2px 0 0!important;}
/* ---- fiyat başlığı ---- */
.fb-ad{color:var(--y2);font-size:.95rem;} .fb-ad b{color:var(--y1);font-weight:600;margin-right:6px;}
.fb-satir{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin:2px 0 4px;}
.fb-fiyat{font-size:2.3rem;font-weight:700;letter-spacing:-.03em;font-variant-numeric:tabular-nums;color:var(--y1);line-height:1.15;} .fb-fiyat span{font-size:1.05rem;font-weight:500;letter-spacing:0;color:var(--y2);margin-left:6px;}
.fb-degisim{font-size:1rem;font-weight:600;font-variant-numeric:tabular-nums;padding:4px 10px;border-radius:8px;} .fb-degisim.art{color:var(--iyi);background:rgba(16,185,129,.14);} .fb-degisim.eks{color:var(--zayif);background:rgba(239,68,68,.14);} .fb-degisim.sfr{color:var(--y2);background:#1F2937;}
.fb-alt{color:var(--y2);font-size:.86rem;margin-bottom:10px;}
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
/* ---- ana sayfa (26.12.2026, kullanıcı isteği: "Fintables/Midas gibi sade, anlaşılabilir") ---- */
.st-key-ana_arama{max-width:760px;margin:0 auto;padding:6px 0 4px;}
.st-key-ana_arama h1{font-size:1.9rem!important;font-weight:700!important;letter-spacing:-.025em;text-align:center;padding:0!important;}
.st-key-ana_arama [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"] > p{text-align:center;color:var(--y2);margin:0 0 6px!important;} .st-key-ana_arama [data-testid="stHeading"]{margin-bottom:-6px;}
.st-key-ana_arama [data-testid="stTextInputRootElement"], .st-key-ana_arama [data-testid="stTextInputRootElement"] > div{min-height:52px;}
.st-key-ana_arama [data-testid="stTextInputRootElement"]{border-radius:14px!important;}
.st-key-ana_arama input{font-size:1.05rem!important;}
.st-key-ana_arama .st-key-yenile button{min-height:52px;border-radius:14px;}
.st-key-ana_arama .st-key-tur_sec{margin:0 auto;}
.st-key-hizli_satir [role="radiogroup"]{flex-wrap:nowrap!important;overflow-x:auto!important;scrollbar-width:none;padding-bottom:2px;-webkit-mask-image:linear-gradient(90deg,#000 92%,transparent);mask-image:linear-gradient(90deg,#000 92%,transparent);}
.st-key-hizli_satir button{flex:0 0 auto!important;}
.an-serit{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));border-top:1px solid var(--kenar);border-bottom:1px solid var(--kenar);margin:4px 0;} .an-kutu{padding:12px 16px;border-left:1px solid var(--kenar);} .an-kutu:first-child{border-left:0;padding-left:2px;}
.an-kutu .d{font-variant-numeric:tabular-nums;font-size:1.15rem;font-weight:600;color:var(--y1);margin:1px 0;white-space:nowrap;} .an-kutu .y{font-size:.86rem;font-weight:600;font-variant-numeric:tabular-nums;}
@media (max-width:1000px){.an-serit{grid-template-columns:repeat(3,minmax(0,1fr));} .an-kutu{padding:10px 12px;} .an-kutu:nth-child(3n+1){border-left:0;padding-left:2px;} .an-kutu:nth-child(n+4){border-top:1px solid var(--kenar);}}
.st-key-acilis_kutu, [class*="st-key-an_hareket_"], [class*="st-key-an_kart_"]{background:var(--kart)!important;border-color:var(--kenar)!important;border-radius:14px!important;}
.an-baslik{font-size:1rem;font-weight:600;color:var(--y1);margin-bottom:8px;} .an-baslik span, .an-dagilim-ad span{font-weight:400;font-size:.82rem;color:var(--y2);margin-left:4px;}
.an-hukum{font-size:1.08rem;font-weight:600;line-height:1.4;margin-bottom:4px;}
.an-dagilim-ad{font-size:.9rem;font-weight:500;color:var(--y1);margin:16px 0 8px;} .an-dagilim{display:flex;gap:3px;height:8px;} .an-dagilim i{border-radius:8px;}
.an-aciklama{display:flex;flex-wrap:wrap;gap:4px 16px;margin-top:8px;font-size:.86rem;color:var(--y2);} .an-aciklama b{color:var(--y1);} .an-aciklama i{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px;}
.an-k0{background:#10B981;} .an-k1{background:#818CF8;} .an-k2{background:#F59E0B;} .an-k3{background:#EF4444;} .an-k4{background:#4B5563;}
/* favoriler: her kutu düğme */
[class*="st-key-fv_"] button{background:var(--kart)!important;border:1px solid var(--kenar)!important;border-radius:12px!important;padding:10px 14px!important;min-height:78px;justify-content:flex-start!important;} [class*="st-key-fv_"] button:hover{border-color:#6366F1!important;}
[class*="st-key-fv_"] button > div, [class*="st-key-fv_"] button > div > span, [class*="st-key-fv_"] button [data-testid="stMarkdownContainer"]{width:100%!important;}
[class*="st-key-fv_"] button p{display:block!important;width:100%;text-align:left!important;font-size:1.05rem!important;font-variant-numeric:tabular-nums;line-height:1.4!important;} [class*="st-key-fv_"] button p > strong{display:block;font-size:.84rem;font-weight:500;color:var(--y2);} [class*="st-key-fv_"] button p > span{font-size:.86rem;font-weight:600;margin-left:4px;}
.st-key-varlik_ust > div:first-child{flex:1 1 260px!important;min-width:0!important;} .st-key-varlik_ust > div:has(.st-key-favori_dugme){flex:0 0 auto!important;width:auto!important;}
.st-key-favori_dugme button[kind="primary"] [data-testid="stIconMaterial"]{color:#FBBF24!important;font-variation-settings:'FILL' 1;}
/* sektör haritası: genişlik piyasa değeriyle, renk değişimle */
.st-key-sk_harita > div{min-width:0!important;} .st-key-sk_harita button{min-height:72px;border:0!important;border-radius:8px!important;padding:8px 10px!important;} .st-key-sk_harita button:hover{filter:brightness(1.18);} .st-key-sk_harita button:focus-visible{outline:2px solid #fff!important;}
.st-key-sk_harita button p{white-space:normal!important;font-size:1.02rem!important;font-weight:600;line-height:1.3!important;color:#fff!important;font-variant-numeric:tabular-nums;} .st-key-sk_harita button p strong{display:block;font-size:.82rem;font-weight:500;}
[class*="st-key-sk_a3_"] button{background:#0E7A53!important;} [class*="st-key-sk_a2_"] button{background:#11633F!important;} [class*="st-key-sk_a1_"] button{background:#164A37!important;} [class*="st-key-sk_s0_"] button{background:#2A3446!important;}
[class*="st-key-sk_e1_"] button{background:#5A2630!important;} [class*="st-key-sk_e2_"] button{background:#832A32!important;} [class*="st-key-sk_e3_"] button{background:#B02A2F!important;}
.st-key-sk_harita > div:has(> [class*="_1_"]), .st-key-sk_harita > [class*="_1_"]{flex:1 1 108px!important;} .st-key-sk_harita > div:has(> [class*="_2_"]), .st-key-sk_harita > [class*="_2_"]{flex:2 1 126px!important;} .st-key-sk_harita > div:has(> [class*="_3_"]), .st-key-sk_harita > [class*="_3_"]{flex:3 1 144px!important;} .st-key-sk_harita > div:has(> [class*="_4_"]), .st-key-sk_harita > [class*="_4_"]{flex:4 1 162px!important;} .st-key-sk_harita > div:has(> [class*="_5_"]), .st-key-sk_harita > [class*="_5_"]{flex:5 1 180px!important;} .st-key-sk_harita > div:has(> [class*="_6_"]), .st-key-sk_harita > [class*="_6_"]{flex:6 1 198px!important;}
.ks-onde{color:var(--iyi)!important;} .ks-tablo table{table-layout:fixed;} .ks-tablo td:first-child, .ks-tablo th:first-child{width:46%;} .ks-tablo td{white-space:normal!important;}
/* hareketli hisseler: satırın tamamı düğme */
[class*="st-key-an_ac_"] button{padding:9px 8px!important;margin:0 -8px;width:calc(100% + 16px)!important;min-height:42px;border-radius:8px!important;border:0!important;background:transparent!important;}
[class*="st-key-an_ac_sk_"] button{margin:0!important;width:100%!important;}
[class*="st-key-an_ac_"] button:hover{background:#1B2440!important;}
[class*="st-key-an_ac_"] button > div, [class*="st-key-an_ac_"] button > div > span, [class*="st-key-an_ac_"] button [data-testid="stMarkdownContainer"]{width:100%!important;flex:1 1 100%;}
[class*="st-key-an_ac_"] button p{display:flex;align-items:baseline;gap:10px;width:100%;font-variant-numeric:tabular-nums;font-size:.95rem!important;} [class*="st-key-an_ac_"] button p > strong{min-width:58px;text-align:left;} [class*="st-key-an_ac_"] button p > span:last-child{margin-left:auto;font-weight:600;}
/* kısa yollar: kartın her yeri basılır */
[class*="st-key-an_kart_"]{position:relative;padding:14px 16px!important;transition:border-color .15s;} [class*="st-key-an_kart_"]:hover{border-color:#6366F1!important;}
[class*="st-key-an_kart_"] [data-testid="stPageLink-NavLink"]{padding:0!important;margin:0 0 4px!important;background:transparent!important;gap:8px;} [class*="st-key-an_kart_"] [data-testid="stPageLink-NavLink"]::after{content:"";position:absolute;inset:0;z-index:1;border-radius:14px;}
[class*="st-key-an_kart_"] [data-testid="stElementContainer"]{position:static!important;}      /* yoksa yalnız başlık basılır, açıklama basılmaz */
[class*="st-key-an_kart_"] [data-testid="stIconMaterial"]{color:#A5B4FC!important;font-size:1.3rem!important;}
@media (max-width:768px){
 .st-key-ana_arama h1{font-size:1.45rem!important;}
 .st-key-ana_arama .st-key-yenile button{width:52px;padding:0!important;} .st-key-ana_arama .st-key-yenile button [data-testid="stMarkdownContainer"]{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);}
 .an-kutu .d{font-size:1rem;} .an-kutu{padding:9px 8px;}
}
</style>
"""

# (anahtar, tam ad, telefonda kısa ad, simge, adres, telefonda altta mı, ne işe yarar)
SAYFALAR = (
    ("ana", "Analiz", "Analiz", ":material/search:", None, True, "Hisse, altın, döviz ya da kripto ara; teknik ve temel analizini aç."),
    ("bugun", "Bugün", "Bugün", ":material/today:", "bugun", True, "Piyasanın durumu, BIST 50 kararları ve aylık ilk 5."),
    ("sirketler", "Şirketler", "Şirketler", ":material/leaderboard:", "sirketler", True, "Borsa İstanbul'daki şirketleri kârlılık, borç, büyüme ve fiyata göre sırala; sektörlere bak."),
    ("sektorler", "Sektörler", "Sektörler", ":material/grid_view:", "sektorler", False, "Bugün hangi sektör yükseldi, hangisi düştü? Renkli harita."),
    ("karsilastir", "Karşılaştır", "Kıyasla", ":material/compare_arrows:", "karsilastir", False, "İki hissenin getirisi, fiyatı, kârlılığı ve borcu yan yana."),
    ("ustalar", "Ustalar", "Ustalar", ":material/school:", "ustalar", True, "Buffett, Graham, Lynch ve ötekiler neye bakar; bilanço nasıl okunur?"),
    ("enflasyon", "Enflasyon", "Enflasyon", ":material/trending_up:", "enflasyon", False, "Paran enflasyonu, doları ve altını yendi mi?"),
    ("araclar", "Araçlarım", "Araçlarım", ":material/construction:", "araclarim", False, "Portföy, takip listesi, aylık sıralama, işlem günlüğü."))


def alt_menu(sayfa: dict, secili: str) -> None:
    """Telefonda ekranın altında duran menü. Masaüstünde gizlidir; orada üst menü vardır. sayfa: {anahtar: st.Page}"""
    with st.container(key="alt_menu", horizontal=True, wrap=False, gap="small"):
        for k, _, kisa, simge, _, altta, ne in SAYFALAR:
            if altta:
                with st.container(key=f"alt_{'secili' if k == secili else 'sayfa'}_{k}"):
                    st.page_link(sayfa[k], label=kisa, icon=simge, help=None, width="stretch")
        with st.container(key="alt_secili_menu" if secili in ("sektorler", "karsilastir", "enflasyon", "araclar") else "alt_sayfa_menu"):
            with st.popover("Menü", icon=":material/menu:", width="stretch"):
                for k, ad, _, simge, _, _, ne in SAYFALAR:
                    st.page_link(sayfa[k], label=f"**{ad}**  \n{ne}", icon=simge, width="stretch")
