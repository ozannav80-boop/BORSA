"""Hisse sayfasını kullanıcının gördüğü gibi okur: tekrar, fazla söz, eksik bölüm ve bölümler arası çelişki arar (29.12.2026, kullanıcı isteği: "aynı kelimeler her yerde, tarama yap").

python -m olcum.sayfa_tarama            BIST 50, büyük ABD hisseleri, altın, emtia, kripto, döviz, endeks (güncel veri)
python -m olcum.sayfa_tarama --gecmis   ayrıca BIST 50'nin 6 geçmiş günü ve son günün seans içi hali
kurum_tarama tek tek cümleleri ham fiyatla sınar; bu dosya bütün sayfaya bakar.
"""
from __future__ import annotations

import collections
import re
import sys

from kurum import kutu, pazar
from kurum.bicim import f

EN_COK_KELIME = 490                                                              # sayfadaki sözler (tablo ve grafik hariç); 29.12.2026'da ortalama 680, 30.12.2026'da 359 idi
BASLIK = ("##### Senaryolar", "##### Plan", "##### Destek ve direnç")
BOL = re.compile(r"(?<=[.!?;:])\s+|\n+|\s{2,}")
OTEKI = ("AAPL", "NVDA", "MSFT", "AMZN", "TSLA", "JPM", "KO", "XOM", "GC=F", "SI=F", "BZ=F", "NG=F", "BTC-USD", "ETH-USD", "USDTRY=X", "EURUSD=X", "XU100.IS", "^GSPC")


def _ekran(anahtar: str) -> None:
    import streamlit as st

    from kurum import ekran as E
    from olcum import sayfa_tarama as S
    E._saatlik = lambda s: None
    E._bilanco_gunu = E._temettu_gunu = lambda *k: None
    h, e, a = S.VERI[anahtar]
    asil = E._analiz
    try:
        E._analiz = lambda *k, **kw: a                                            # liste.coz ile aynı nesne: göreli güç ve genişlik de içinde
        E.teknik_ekrani(anahtar, h, e, {})
    finally:
        E._analiz = asil
    st.session_state["_bitti"] = True


VERI: dict = {}


def sayfa(sembol: str, gunluk, endeks, a: dict) -> list[str]:
    """Ekrandaki sözler. Sayfanın kendi kodu çalışır; ayrı bir kopya yazılmaz."""
    from streamlit.testing.v1 import AppTest
    VERI[sembol] = (gunluk, endeks, a)
    at = AppTest.from_function(_ekran, args=(sembol,), default_timeout=120).run()
    if at.exception:
        raise RuntimeError(at.exception[0].value)
    out: list[str] = []

    def gez(b):
        for k in sorted(getattr(b, "children", {})):
            c = b.children[k]
            if hasattr(c, "children"):
                gez(c)
            elif c.type in ("markdown", "caption", "info", "warning", "error"):
                out.append(str(c.value))
    gez(at.main)
    return out


def kelime(m: str) -> int:
    return len([w for w in re.sub(r":[a-z-]+\[|:material/\w+:|[*#\]]", " ", m).split() if any(c.isalnum() for c in w)])


def denetle(a: dict, m: list[str]) -> list[str]:
    """Sayfanın sorunları (boş olmalı)."""
    t, out = "\n".join(m), []
    ekle = lambda k, s: out.append(s) if k else None
    ekle(t.count("Yatırım tavsiyesi değildir") != 1, f"uyarı {t.count('Yatırım tavsiyesi değildir')} kez yazıyor")
    if not a["gecerli"]:
        return out
    pazar.ayarla(a)
    ekle(kelime(t) > EN_COK_KELIME, f"sayfa uzun: {kelime(t)} kelime")
    say = collections.Counter(q for z in BOL.split(re.sub(r"\*\*|:[a-z-]+\[|\]|^- ", "", t)) if len((q := z.strip(" -.;:").lower()).split()) >= 5 and " riske " not in q and "stopta kayıp" not in q)      # iki planın oranı ya da kaybı aynı çıkabilir
    out += [f"aynı söz {n} kez: {q[:90]}" for q, n in say.items() if n > 1]
    ekle(re.search(r"\bNone\b|\bnan\b|\{|\}|  \.|\.\.(?!\.)|,,", t), "bozuk söz")
    out += [f"bölüm yok: {b}" for b in BASLIK if b not in t]
    ekle("cümle ham fiyatla uyuşmadığı" in t or a.get("cumle_hatasi"), f"ham fiyatla uyuşmayan cümle {a.get('cumle_hatasi')}")
    ekle("Tutarlılık kontrolü kaldı" in t, "tutarlılık kontrolü kaldı")
    # bölümler arası: aynı şey iki yerde yazıyorsa aynı olmalı
    n, k = a["anlam"], a["karar"]
    plan, uzak = [p for p, _ in kutu.plan_kartlari(a)], k["karar"] == "UZAK DUR"
    ekle(uzak and plan, "UZAK DUR ama plan yazıyor")
    ekle(bool(n["trade"]) == ("**Alım:** şu an yok" in t or "Bugün için plan yok" in t), "Plan kutusu ile planlar uyuşmuyor")
    tr = n["trade"]
    ekle(("**Trade planı" in t) != bool(tr), "kart ile Plan bölümü uyuşmuyor")
    # 29.12.2026, kullanıcı: "bu karar kartında büyük çelişkiler var" (BRSAN iki alış yeri, BIMAS 4 TL kazanca 10 TL risk): kartta TEK plan, fiyatları açık ve riske değer
    ekle(tr and "Kısa trade aralığı" in t, "kartta plandan başka ikinci bir alış yeri var")
    ekle(any((p["h1"] - p["giris"]) < .97 * (p["giris"] - p["stop"]) for p in tr), "ilk satışın kazancı stoptaki kayıptan küçük")
    ekle(any(p["h1"] <= a["fiyat"] for p in tr), "ilk satış yeri şimdiki fiyatın altında")
    ekle(tr and "yeni alım aranmaz" in t, "plan var ama 'yeni alım aranmaz' yazıyor")
    ekle(tr and tr[0]["hal"] == "geldi" and re.search(r"plandaki şart (beklenir|gelirse)", t), "şart geldi ama 'şart beklenir' yazıyor")
    ekle(tr and tr[0]["hal"] == "geldi" and "alım şartı geldi" not in k["neden"] and k["karar"] == "AL", "başlık şartın geldiğini söylemiyor")
    ekle(any(p["hal"] == "bolgede" for p in tr) and "kovalamak riskli" in t, "hem alış bölgesinde hem kovalama uyarısı")
    ekle(tr and "kazanç yeri dar" in k["neden"], "başlık yer dar diyor ama Plan yeni bir yer yazıyor")
    ekle(tr and "ilk direnç " in "".join(q for q in m if "Kârdaysan" in q and "ilk direnç" in q.split("Kârdaysan")[1].split("\n")[0]), "Kârdaysan plandan başka satış yeri yazıyor") if tr and tr[0]["hal"] in ("geldi", "bolgede", "sisti") else None
    # 30.12.2026 taraması (179 hisse): kart, liste, grafik ve uyarı fiyatı aynı planı anlatmalı
    al = re.search(r"\*\*Aşağıda ([\d.,]*\d)\*\*[^\n]*", t)
    p0 = next(iter(tr), None)
    ekle(p0 and p0["kod"] != "yukari" and p0["hal"] != "geldi" and al and n["kilit"]["alt"]["fiyat"] > p0["giris"] + 1e-9 and "planın alış yeri" not in al[0], "uyarı fiyatı alış yerinin üstünde ama söylenmiyor")
    b1 = n["ilk_direnc"]
    ekle(b1 and p0 and p0["hal"] in ("gec", "kirilim", "alti") and "Kârdaysan:** planın" in t, "plan başlamadı ama Kârdaysan ilk direnci atlıyor")
    q_ = n["aralik"]
    ekle(q_ and not q_["dar"] and q_["satis"]["alt"] - q_["alis"]["ust"] < q_["alis"]["ust"] - q_["alis"]["alt"] - 1e-9, "kısa trade aralığında kazanç riskten küçük")
    from kurum import ekran as E_, grafik, yakin
    sec = E_._cizilecek(a, {p["kod"]: k_ for k_ in ("yakin", "cekilme", "kirilim") if (p := a["senaryo"].get(k_))})
    y_ = grafik._yol(a, sec) if p0 else None
    ekle(p0 and not (y_ and grafik._planli(a, sec) and abs(y_["tetik"] - p0["tetik"]) < 1e-6 and abs(y_["stop"] - p0["stop"]) < 1e-6 and abs(y_["hedef"][0] - p0["h1"]) < 1e-6), "grafik kartın planını çizmiyor")
    ls = yakin.satirlar(dict(kararlar=[dict(sembol=a["sembol"], fiyat=a["fiyat"], etiket=k["etiket"], neden=k["neden"], planlar=yakin.planlar(a))]))
    ekle(ls and p0 and p0["kod"] != "guclu" and abs(ls[0]["tetik"] - p0["tetik"]) > 1e-9, "ana sayfa listesi başka bir plan yazıyor")
    from kurum import destek_donus
    gl = destek_donus.satirlar(dict(kararlar=[dict(sembol=a["sembol"], fiyat=a["fiyat"], etiket=k["etiket"], planlar=yakin.planlar(a), guclu=a.get("guclu"))]))
    ekle(gl and not any(abs(p["giris_ust"] - gl[0]["en_cok"]) < 1e-9 and abs(p["stop"] - gl[0]["stop"]) < 1e-9 and abs(p["h1"] - gl[0]["h1"]) < 1e-9 for p in tr), "ana sayfadaki güçlü destek satırı kartın planından farklı")
    ekle(p0 and p0["hal"] == "bolgede" and "yeni yer bekleniyor" in t, "başlık yeni yer bekliyor ama fiyat alış bölgesinde")
    if tr:
        ekle(not all(f(tr[0][z]) in "".join(q for q in m if q.startswith("**Trade planı")) for z in ("giris_ust", "stop", "h1", "h2")), "kart planın fiyatlarını yazmıyor")
    ekle(re.search(r"(kazanç yeri|kazancı).*(dar|yok)", k["neden"]) and any(p["yakin"] for p in plan) and "bu fiyattan" not in k["neden"], "başlık yer yok diyor, Plan var")
    for ad, kalip, deger in (("kırılım yeri", r"kırılım yeri ([\d.,]*\d)", n["kilit"]["ust"] and n["kilit"]["ust"]["fiyat"]), ("yukarı", r"\*\*Yukarıda ([\d.,]*\d)", n["kilit"]["ust"] and n["kilit"]["ust"]["fiyat"]),
                             ("aşağı", r"\*\*Aşağıda ([\d.,]*\d)", n["kilit"]["alt"] and n["kilit"]["alt"]["fiyat"]), ("zararı sınırla", r"Zararı sınırla:\*\* ([\d.,]*\d)", n["kilit"]["alt"] and n["kilit"]["alt"]["fiyat"]),
                             ("ilk direnç", r"ilk direnç ([\d.,]*\d)", n["ilk_direnc"] and n["ilk_direnc"]["alt"])):
        for v in re.findall(kalip, t):
            ekle(deger is None or v != f(deger), f"{ad}: {v} yazıyor, motorda {deger}")
    if n["sebep"]:
        ekle(set(re.findall(r"Alım sebe(?:pleri|bi yok) \(?(\d)/8", t)) - {str(n["sebep"]["n"])}, "sebep sayısı iki yerde farklı")
        ekle("böyle günlerde alınan" in t, "sebep geçmişi hangi günlere ait, belli değil")      # ölçüm yalnız dört ve üstü sebep için (RAPOR_55)
        kr, d = n["kirilim"], a["sebep"]
        y = re.search(r"Direnci hacimle kırdı:\*\* \S+(?: günü)? ([\d.,]*\d) üstüne", t)
        ekle(kr and y and kr["tarih"] == d["gun"]["kirilim"] and abs(kr["seviye"] - d["yer"]["kirilim"]) <= .5 * a["okuma"]["atr"] and a["fiyat"] > kr["seviye"] and y[1] != f(kr["seviye"]), "aynı kırılım iki fiyatla yazıyor")
        ekle(kr and kr["hal"] in ("yalanci", "bozuldu") and y and y[1] == f(kr["seviye"]), "kırılım hem sebep hem yalancı")
    ekle(n["guclu"] and a["guclu"]["sis"], "şişmiş hissede güçlü destek planı")
    ekle(len(re.findall(r"\*\*Alış\*\* ", t)) != len(n["trade"]), "Plan bölümünde eksik plan")
    q = n["aralik"]
    ekle(q and tr and any(p["kod"] != "yukari" and q["alis"]["alt"] - 1e-9 <= p["tetik"] <= q["alis"]["ust"] + 1e-9 for p in plan) and "Kısa trade aralığı" in t, "aynı destek hem planda hem aralıkta")
    return out


def _is(arg) -> tuple[str, int, list[str], str]:
    s, h, e, g, gen, ek = arg
    from kurum import motor
    try:
        a = motor.analiz(h, e, None, {"guc": g}, s, genislik=gen, bist=pazar.bul(s) == "bist", **ek)
        m = sayfa(s, h, e, a)
        return s, kelime("\n".join(m)), denetle(a, m), a["karar"]["etiket"]
    except Exception as x:
        return s, 0, [f"sayfa açılmadı: {type(x).__name__}: {str(x)[:150]}"], "-"


def main() -> list:
    from concurrent.futures import ProcessPoolExecutor

    import yfinance as yf

    from kurum import liste
    from olcum import sayfa_tarama as S                                        # AppTest alt süreçte __main__'i değiştirir; işlev modül adıyla gönderilir
    t = liste.topla()
    al = lambda s: yf.Ticker(s).history(period="5y", auto_adjust=False).dropna(subset=["Close"])
    L = [(s, h, t["endeks"], t["guc"].get(s), t["genislik"], {}) for s, h in t["fiyat"].items()]
    sp = al("^GSPC")
    L += [(s, al(s), sp if pazar.bul(s) == "abd" else None, None, None, {}) for s in OTEKI]
    if "--gecmis" in sys.argv:
        import pandas as pd
        for s, h in t["fiyat"].items():
            gun = lambda i, saat: h.index[i].tz_localize(None) + pd.Timedelta(hours=saat)
            L += [(s, h.iloc[:-k], t["endeks"], t["guc"].get(s), t["genislik"], dict(simdi=gun(-k - 1, 21).to_pydatetime())) for k in (3, 8, 21, 60, 120, 250) if len(h) > k + 320]
            L.append((s, h, t["endeks"], t["guc"].get(s), t["genislik"], dict(simdi=gun(-1, 14.5).to_pydatetime(), canli=True, an=gun(-1, 14.25).tz_localize("Europe/Istanbul"))))
    with ProcessPoolExecutor(10) as ex:
        R = list(ex.map(S._is, L, chunksize=2))
    n = [k for _, k, _, _ in R if k]
    print("Kararlar:", dict(collections.Counter(e for *_, e in R)))
    print(f"{len(R)} sayfa, ortalama {sum(n) / max(1, len(n)):.0f}, en çok {max(n, default=0)} kelime; sorunlu {sum(bool(q) for _, _, q, _ in R)}")
    for s, k, q, e in R:
        for z in q:
            print(f"  {s} ({e}, {k}): {z}")
    return R


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
