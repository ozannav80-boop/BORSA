"""Şirketler: bütün Borsa İstanbul'u temel ölçülere göre sıralama, sektörler ve usta listeleri. Kayıtlı dosyayı okur, ağa çıkmaz. Listede olmak alım sinyali değildir."""
from __future__ import annotations

import json
from typing import Callable

import pandas as pd
import streamlit as st

from bilanco import evren, karne as K, olcu, usta
from bilanco.tablo import SANAYI
from kurum.bicim import adet, s as s_, y

# ad -> (sıralama anahtarı, büyükten küçüğe mi, açıklama)
IYI_UCUZ = "İyi ve ucuz"
SIRA = {"En yüksek puan": ("puan", True, "Kârlılık, büyüme, borç, nakit, F-Skoru ve fiyatın ağırlıklı ortalaması."), "F-Skoru": ("f", True, "Piotroski'nin dokuz sorusu: şirket geçen yıldan daha mı iyi?"), "En çok kazanan": ("roe_gercek", True, "Ortakların parasına, enflasyon düşüldükten sonra en çok kazandıranlar."),
        "En hızlı büyüyen": ("satis_buyume", True, "Bu yıl satışı, enflasyonun üstünde en çok artanlar. Çok küçük tabandan ya da satın almadan gelen sıçramalar olabilir."), "En az borçlu": ("net_borc_favok", False, "Eksi sayı, borcundan çok nakdi olan demektir."),
        "En düşük F/K": ("fk", False, "Düşük F/K tek başına ucuzluk değildir: kâr bir kerelik ya da düşmek üzere olabilir."), IYI_UCUZ: ("puan", True, "Karnesi \"İyi şirket, fiyatı benzerlerinden ucuz\" olanlar, yanında BIST 50 hisselerinin son Teknik kararı. Yalnız gözlem listesidir. "), "Nakit makinesi": ("nakit_verimi", True, "100 liralık hisseye karşı kasada en çok serbest nakit kalanlar.")}
KOLON = (("puan", "Puan"), ("f", "F-Skoru"), ("roe_gercek", "Kârlılık"), ("satis_buyume", "Büyüme"), ("net_borc_favok", "Borç (yıl)"), ("fk", "F/K"), ("pddd", "PD/DD"))


@st.cache_data(ttl=43200, show_spinner="Şirketler hazırlanıyor...")
def _tablo(tarih: str) -> pd.DataFrame:
    h, t = K.bist(), K.toplu(tarih)
    d = pd.DataFrame([{"sembol": k, "kod": k.removesuffix(".IS"), "ad": o.get("ad"), "kol": o.get("kol") or evren.SEKTOR_TR.get(o.get("sektor"), "Diğer"), "tur": o["tur"], "piyasa": o.get("piyasa"), "hacim": o.get("hacim"), "fiyat": o.get("fiyat"),
                       **{z: o.get(z) for z in ("roe_gercek", "satis_buyume", "net_borc_favok", "fk", "pddd", "nakit_verimi", "favok_marj", "fd_favok", "net")}, "kalite": t[k]["kalite"], "puan": t[k]["puan"], "f": t[k]["f"], "ucuzluk": t[k]["ucuzluk"], "baslik": t[k]["baslik"], "renk": t[k]["renk"],
                       **{f"u_{u}": v for u, v in t[k]["ustalar"].items()}, "green": t[k]["green"]} for k, o in h.items()])
    d["kalite"] = 100 * d["kalite"].astype(float)
    return d


def _liste(d: pd.DataFrame, ac: Callable[[str], None], anahtar: str, ek: tuple[str, str] | None = None) -> None:
    """Tıklanınca şirketin sayfasını açan tablo."""
    k = [("kod", "Şirket")] + ([ek] if ek else []) + [c for c in KOLON if not ek or c[0] != ek[0]] + [("kol", "İş kolu"), ("piyasa", "Piyasa değeri")]
    g = d[[a for a, _ in k]].copy()
    for a in ("roe_gercek", "satis_buyume"):
        g[a] = 100 * g[a].astype(float)
    g["piyasa"] = g["piyasa"].astype(float) / 1e9
    g.columns = [b for _, b in k]
    yz = st.column_config.NumberColumn
    tr = lambda n, ek="", on="": lambda v: "–" if pd.isna(v) else on + f"{0.0 if round(v, n) == 0 else v:,.{n}f}".replace(",", "_").replace(".", ",").replace("_", ".").replace("-", "−") + ek      # sıralama sayıyla sürer, yalnız yazılışı Türkçe
    bic = {"Son gün": lambda v: "–" if pd.isna(v) else y(v / 100, 2, True), "F-Skoru": tr(0), "Kârlılık": tr(0, on="%"), "Büyüme": tr(0, on="%"), "Borç (yıl)": tr(1), "F/K": tr(1), "PD/DD": tr(1), "Piyasa değeri": tr(1, " mr"), "Nakit verimi (%)": tr(1)}
    if "Son gün" in g.columns:
        g["Son gün"] = g["Son gün"].astype(float)
    stil = g.style.format({a: b for a, b in bic.items() if a in g.columns})
    if "Son gün" in g.columns:
        stil = stil.map(lambda v: f"color:{'#34D399' if v > 0 else '#F87171' if v < 0 else '#B4BCCA'}", subset=["Son gün"])
    o = st.dataframe(stil, placeholder="–", hide_index=True, on_select="rerun", selection_mode="single-cell", key=f"sl_{anahtar}", height=min(38 + 35 * len(g), 640), alt="Şirket listesi",
                     column_config={"Şirket": st.column_config.TextColumn(pinned=True, width=78), "Puan": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.0f", width=92, help="Temel puan, 100 üzerinden"), "F-Skoru": yz(help="9 üzerinden; bankada ve sigortada yok"), "Kârlılık": yz(help="Gerçek özkaynak kârlılığı (enflasyon düşülmüş)"), "Büyüme": yz(help="Bu yılın satışı, geçen yılın aynı dönemine göre; enflasyon düşülmüş"),
                                    "Borç (yıl)": yz(help="Net borç ÷ FAVÖK. Eksi: borcundan çok nakdi var"), "F/K": yz(), "PD/DD": yz(), "Piyasa değeri": yz(help="Milyar TL")})
    s = o.selection.cells                                                         # satırın herhangi bir hücresi: telefonda küçük kutuya basmak gerekmez
    if s:
        ac(d.iloc[s[0][0]]["kod"])


def sayfa(ac: Callable[[str], None]) -> None:
    st.markdown("# Şirketler")
    tarih = evren.oku()["cekim"]
    if not tarih:
        st.info("Şirket listesi henüz hazırlanmadı. Bilgisayarda: python -m bilanco.evren")
        return
    d = _tablo(f"{tarih}|{evren.surum(evren.DOSYA)}")
    st.caption(f"Borsa İstanbul'dan {len(d)} şirket, {pd.Timestamp(tarih):%d.%m.%Y} tarihli bilanço ve fiyatlarla. Bir satıra dokununca şirketin sayfası açılır.")
    g = st.pills("Görünüm", ["Sıralama", "Sektörler", "Usta listeleri"], default="Sıralama", key="si_gor", required=True, label_visibility="collapsed")
    if g == "Sektörler":
        _sektorler(d, ac)
    elif g == "Usta listeleri":
        _ustalar(d, ac)
    else:
        _sirala(d, ac)
    st.caption("Listede üstte olmak alım sinyali değildir. Puan sıralaması Borsa İstanbul'da sınandı, geçmedi; öteki sıralamalar ölçülmedi. Yatırım tavsiyesi değildir.")


def _teknik() -> dict[str, str]:
    """BIST 50'nin akşam yazılan Teknik kararı. Bu listede şart değildir, yalnız yan yana görünsün diye."""
    from kurum import liste
    try:
        return {q["sembol"]: q["etiket"] for q in json.loads(liste.DOSYA.read_text(encoding="utf-8"))["kararlar"]}
    except (OSError, ValueError, KeyError):
        return {}


def _suz(d: pd.DataFrame, anahtar: str) -> pd.DataFrame:
    with st.container(horizontal=True, vertical_alignment="bottom", gap="small"):
        kol = st.selectbox("İş kolu", ["Hepsi"] + sorted(d["kol"].dropna().unique(), key=str), key=f"{anahtar}_kol")
        b = st.selectbox("Büyüklük", ["En büyük 100", "En büyük 250", "Hepsi"], key=f"{anahtar}_buy", help="Küçük şirketlerin rakamları oynak, hisseleri sığ olur.")
    if b != "Hepsi":
        d = d.nlargest(int(b.split()[-1]), "piyasa")
    return d if kol == "Hepsi" else d[d["kol"] == kol]


def _sirala(d: pd.DataFrame, ac) -> None:
    ad = st.pills("Neye göre?", list(SIRA), default="En yüksek puan", key="si_sira", required=True) or "En yüksek puan"
    k, buyuk, ne = SIRA[ad]
    st.caption(ne + (K.sinav_notu() if ad == IYI_UCUZ else f" {K.bist_notu()}" if ad == "En yüksek puan" else ""))
    d = _suz(d, "si")
    if ad == IYI_UCUZ:
        d = d[d["baslik"] == K.IYI_UCUZ]
    z = d[d[k].notna()].sort_values([k, "piyasa"], ascending=[not buyuk, False])
    if k == "net_borc_favok":
        z = z[z["tur"] == SANAYI]
    if z.empty:
        st.info("Bu süzgeçte şirket yok; süzgeci genişlet.")
        return
    ek = None
    if ad == IYI_UCUZ:
        tk = _teknik()
        z, ek = z.assign(tk=z["sembol"].map(tk)), ("tk", "Teknik")
    if k == "nakit_verimi":
        z, ek = z.assign(nv=(100 * z[k].astype(float)).round(1)), ("nv", "Nakit verimi (%)")
    _liste(z.head(100), ac, "sira", ek)


def _sektorler(d: pd.DataFrame, ac) -> None:
    st.caption("Her iş kolundaki ortadaki şirketin durumu. Yeşil büyüme, sektörün enflasyonun üstünde büyüdüğünü gösterir. Bir satıra dokununca o iş kolunun şirketleri açılır.")
    s = []
    for k, z in d.groupby("kol"):
        if len(z) >= 3:
            m = {a: olcu.medyan([None if pd.isna(v) else float(v) for v in z[a]]) for a in ("satis_buyume", "roe_gercek", "favok_marj", "fk", "pddd")}
            s.append((k, len(z), z["piyasa"].sum(), m))
    s.sort(key=lambda q: -q[2])
    yz = lambda v: "–" if pd.isna(v) else y(v, 0, True)
    kt = lambda v: "–" if pd.isna(v) else s_(v)
    g = pd.DataFrame([{"İş kolu": k, "Büyüme": m["satis_buyume"], "Kârlılık": m["roe_gercek"], "F/K": m["fk"], "PD/DD": m["pddd"], "FAVÖK marjı": m["favok_marj"], "Şirket": n, "Toplam değer": p / 1e9} for k, n, p, m in s])
    g = g.astype({q: float for q in g.columns if q not in ("İş kolu", "Şirket")})
    rk = lambda v: f"color:{'#34D399' if v > .005 else '#F87171' if v < -.005 else '#B4BCCA'}"
    o = st.dataframe(g.style.map(rk, subset=["Büyüme", "Kârlılık"]).format({"Büyüme": yz, "Kârlılık": yz, "F/K": kt, "PD/DD": kt, "FAVÖK marjı": lambda v: "–" if pd.isna(v) else y(v), "Toplam değer": lambda v: f"{adet(round(v))} mr"}),
                     placeholder="–", hide_index=True, on_select=_kol_dokundu, selection_mode="single-cell", key="si_kol_tablo", height=min(38 + 35 * len(g), 640), alt="İş kollarının ortancaları; bir satıra dokununca şirketleri açılır",
                     column_config={"İş kolu": st.column_config.TextColumn(pinned=True)})
    h = o.selection.cells
    if h and st.session_state.pop("si_kol_ac", False):                             # yalnız dokunulduğu an: seçim tabloda kalır, pencere her yenilemede yeniden açılmaz
        k = s[h[0][0]][0]
        st.dialog(k, width="large", icon=":material/grid_view:")(_kol_penceresi)(d[d["kol"] == k], ac)


def _kol_dokundu() -> None:
    st.session_state["si_kol_ac"] = True


def _kol_penceresi(z: pd.DataFrame, ac: Callable[[str], None]) -> None:
    st.caption(f"{len(z)} şirket, temel puana göre sıralı. Bir satıra dokununca şirketin sayfası açılır.")
    z, ek = z.sort_values("puan", ascending=False), None
    try:                                                                          # günlük değişim anlık listeden; gelmezse tablo onsuz açılır
        from sayfalar.ana import _kotasyon
        k = _kotasyon()
        z, ek = z.assign(gun=[(k.get(q) or {}).get("degisim") for q in z["sembol"]]), ("gun", "Son gün")
    except Exception:
        pass
    _liste(z, ac, "kol", ek)


def _ustalar(d: pd.DataFrame, ac) -> None:
    kod = {v["kisa"]: k for k, v in usta.USTALAR.items()}
    ad = st.pills("Usta", list(kod), default="Buffett", key="si_usta", required=True, label_visibility="collapsed") or "Buffett"
    u = usta.USTALAR[kod[ad]]
    st.markdown(f"**{u['ad']}:** {u['fikir']}")
    d = _suz(d, "su") if kod[ad] != "banka" else d
    if kod[ad] == "greenblatt":
        z = d[d["green"].notna()].sort_values("green").head(30)
        z = z.assign(uy=z["green"].astype(int))
        _liste(z, ac, "usta", ("uy", "Sıra")) if len(z) else st.info("Bu süzgeçte şirket yok.")
        return
    c = f"u_{kod[ad]}"
    if c not in d:
        st.info("Bu süzgeçte şirket yok.")
        return
    z = d[d[c].map(lambda v: isinstance(v, (tuple, list)) and v[1] >= 5)]
    z = z.assign(oran=z[c].map(lambda v: v[0] / v[1]), uy=z[c].map(lambda v: f"{v[0]} / {v[1]}")).sort_values(["oran", "piyasa"], ascending=[False, False]).head(50)
    st.caption("Uyum: ustanın cevaplanabilen sorularından kaçı olumlu. Fiyat geçmişi isteyen sorular burada sayılmaz; hisse sayfasındaki sayı biraz farklı olabilir.")
    _liste(z, ac, "usta", ("uy", "Uyum")) if len(z) else st.info("Bu süzgeçte şirket yok.")
