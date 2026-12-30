"""Ana sayfanın arama kutusunun altındaki bölümü: piyasa şeridi, borsanın durumu, yükselen ve düşenler, kısa yollar. Veri gelmezse ilgili parça hiç görünmez."""
from __future__ import annotations

import html
from typing import Callable

import streamlit as st

from bilanco import enflasyon as E
from bilanco.ekran import yaz
from kurum.bicim import s, y

SERIT = (("BIST 100", "XU100.IS", 0), ("Dolar", "USDTRY=X", 2), ("Euro", "EURTRY=X", 2), ("Gram altın", "GRAM-ALTIN", 0), ("Bitcoin ($)", "BTC-USD", 0))


def _tr(v: float, n: int) -> str:
    return f"{v:,.{n}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def _gram(canli: Callable, gunluk: Callable, ons: str) -> tuple[float, float] | None:
    """Gram fiyatı: her onsun yanında AYNI günün doları (veri.sentetik_gram gibi). Kur hafta sonu bir gün ileride olabilir; iki kapanış ayrı ayrı alınırsa değişim yanlış çıkar
    (27.12.2026: ana sayfa %+0,90, gram altın sayfası %+1,17 yazıyordu)."""
    c, gk = canli(ons), gunluk("USDTRY=X")
    k = gk["Close"].dropna() if gk is not None else []
    if not c or not c.get("onceki") or not len(k):
        return None
    gunler, ck = [t.date() for t in k.index], canli("USDTRY=X")
    bugun = [float(v) for t, v in zip(gunler, k) if t <= c["gun"]]
    once = [float(v) for t, v in zip(gunler, k) if t < c["gun"]]
    if not once:
        return None
    return c["Close"] * (ck["Close"] if ck and ck["gun"] == c["gun"] else bugun[-1]) / 31.1035, c["onceki"] * once[-1] / 31.1035


def _al(canli: Callable, gunluk: Callable, sembol: str) -> tuple[float, float] | None:
    """(şimdi, önceki kapanış). Anlık fiyat yoksa (kurda hafta sonu) günlük tablonun son iki kapanışı."""
    if sembol in ("GRAM-ALTIN", "GRAM-GUMUS"):
        return _gram(canli, gunluk, "GC=F" if sembol == "GRAM-ALTIN" else "SI=F")
    c = canli(sembol)
    if c and c.get("onceki"):
        return c["Close"], c["onceki"]
    h = gunluk(sembol)
    k = h["Close"].dropna() if h is not None else []
    return (float(k.iloc[-1]), float(k.iloc[-2])) if len(k) >= 2 else None


def serit(canli: Callable, onyukle: Callable, gunluk: Callable) -> bool:
    """Piyasa şeridi. Hiç anlık fiyat gelmezse (bağlantı yok) çizilmez."""
    onyukle([(canli, k) for k in ("XU100.IS", "USDTRY=X", "EURTRY=X", "GC=F", "BTC-USD")])
    if not any(canli(k) for k in ("XU100.IS", "EURTRY=X", "BTC-USD")):
        return False
    kut = []
    for ad, k, n in SERIT:
        try:
            v = _al(canli, gunluk, k)
        except Exception:
            v = None
        if v:
            d = v[0] / v[1] - 1
            kut.append(f"<div class='an-kutu'><div class='bl-kucuk'>{ad}</div><div class='d'>{_tr(v[0], n)}</div><div class='y {'bl-yazi-iyi' if d > 0 else 'bl-yazi-zayif' if d < 0 else ''}'>{y(d, 2, True)}</div></div>")
    if not kut:
        return False
    kut.append(f"<div class='an-kutu'><div class='bl-kucuk'>Yıllık enflasyon</div><div class='d'>{y(E.yillik(), 1)}</div><div class='bl-kucuk'>{E.ay_adi(E.son_ay())}</div></div>")
    yaz(f"<div class='an-serit'>{''.join(kut)}</div>")
    return True


@st.cache_data(ttl=900, show_spinner=False)
def _kotasyon() -> dict:
    from bilanco.evren import kotasyon
    return kotasyon()


def durum_karti(g: dict | None, d: dict | None, sira: tuple, tarih: str) -> None:
    """Borsanın genel durumu ve BIST 50 kararlarının dağılımı. g: bugun.gorunum, d: kurum.liste.oku."""
    h = "<div class='an-baslik'>Borsanın durumu</div>"
    if g:
        renk = {"red": "zayif", "orange": "orta", "green": "iyi"}.get(g["renk"], "yok")
        h += f"<div class='an-hukum bl-yazi-{renk}'>{html.escape(g['cumle'])}</div>"
        if g["var"]:
            h += f"<div class='bl-kucuk'>{html.escape(g['anlam'].split(' Hisse kararları')[0])}</div>"
    if d:
        say = [(e, sum(z["etiket"] == e for z in d["kararlar"])) for e in sira]
        say = [(e, n) for e, n in say if n]
        sinif = {e: f"an-k{i}" for i, e in enumerate(sira)}
        h += f"<div class='an-dagilim-ad'>BIST 50 Teknik kararları <span>{tarih} kapanışı</span></div>"
        h += "<div class='an-dagilim' aria-hidden='true'>" + "".join(f"<i class='{sinif[e]}' style='flex:{n}'></i>" for e, n in say) + "</div>"
        h += "<div class='an-aciklama'>" + "".join(f"<span><i class='{sinif[e]}'></i><b>{n}</b> {e}</span>" for e, n in say) + "</div>"
    yaz(h)


def _satir(k: str, v: dict) -> str:
    """Hareketli hisse satırı: kod, fiyat, değişim. Satırın tamamı düğmedir."""
    d = v["degisim"]
    return f"**{k}** :gray[{_tr(v['fiyat'], 2)}] :{'green' if d > 0 else 'red' if d < 0 else 'gray'}[{y(d / 100, 2, True)}]"


def hareketli(ac: Callable[[str], None], yerler: list) -> None:
    """BIST 50'de günün en çok yükselen ve düşenleri; yerler: iki kutu. Hisseye dokununca analizi açılır."""
    from arama import b50
    try:
        k = {q[:-3]: v for q, v in _kotasyon().items() if q[:-3] in b50() and v.get("degisim") is not None}
    except Exception:
        return
    if len(k) < 20:
        return
    sr = sorted(k, key=lambda q: -k[q]["degisim"])
    for yer, kod, ad, l in zip(yerler, ("yuk", "dus"), ("En çok yükselenler", "En çok düşenler"), (sr[:5], sr[::-1][:5])):
        with yer.container(border=True, key=f"an_hareket_{kod}", gap=None, height="stretch"):
            yaz(f"<div class='an-baslik'>{ad} <span>BIST 50</span></div>")
            for q in l:
                if st.button(_satir(q, k[q]), key=f"an_ac_{kod}_{q}", type="tertiary", width="stretch"):
                    ac(q)


def yakinlar(d: dict | None, ac: Callable[[str], None], oku: Callable | None = None) -> None:
    """Dördüncü kutu: alım şartına en yakın hisseler (kurum/yakin.satirlar, Bugün sayfasıyla aynı satırlar). İzleme listesidir. oku: anlık fiyat; verilirse planın bugünkü hali yazılır."""
    from kurum import yakin
    from kurum.bicim import f
    l = yakin.satirlar(d)[:5]
    l = yakin.bugunku(l, d["tarih"], oku) if oku and l else l
    yaz("<div class='an-baslik'>Şarta en yakınlar <span>izleme listesi</span></div>")
    if not l:
        st.caption("Yakınında alım şartı olan hisse yok. Beklemek de bir karardır.")
    for q in l:
        if st.button(f"**{q['kod']}** :gray[{f(q['fiyat'])}] " + f":{'red' if q.get('hal') in ('stop', 'bozuldu') else 'blue' if q['geldi'] or q.get('hal') in yakin.HAL else 'gray'}[{yakin.durum(q)}]", key=f"an_ac_yakin_{q['kod']}", type="tertiary", width="stretch", help=q["sart"]):
            ac(q["kod"])
    if l:
        if yakin.saat_notu(l, d["tarih"]):
            st.caption(yakin.saat_notu(l, d["tarih"]))
        st.caption("Bu alım kuralı geçmiş sınavı geçemedi; alım listesi değildir.")


def firsatlar(d: dict | None, ac: Callable[[str], None], tarih: str) -> None:
    """"Fırsat gözlemi": trende bakmadan en az dört alım sebebi bir arada olan hisseler (kurum/sebep.satirlar; hisse kartındaki sayının aynısı). Alım listesi değildir."""
    from kurum import sebep
    from kurum.bicim import f
    if not sebep.var_mi(d):
        return
    l = sebep.satirlar(d)
    yaz(f"<div class='an-baslik'>Fırsat gözlemi <span>{tarih} kapanışı</span></div>")
    if not l:
        st.caption(f"Bugün hiçbir hissede {sebep.FIRSAT} alım sebebi bir araya gelmedi.")
        return
    for q in l[:5]:
        if st.button(f"**{q['kod']}** :gray[{f(q['fiyat'])}] :blue[{q['n']}/{len(sebep.KOD)} sebep]", key=f"an_ac_firsat_{q['kod']}", type="tertiary", width="stretch", help=", ".join(q["var"])):
            ac(q["kod"])
    st.caption((f"Toplam {len(l)} hisse; hepsi Bugün sayfasında. " if len(l) > 5 else "") + "Trendden bağımsız sebeplere bakar. Geçmişte endeksi geçmedi: izleme listesidir, alım listesi değildir.")


def trade_firsatlari(d: dict | None, ac: Callable[[str], None], tarih: str, oku: Callable | None = None) -> None:
    """"Trade fırsatları": önce şartı gelen, sonra fiyatı alış bölgesinde olan planlar, sonra güçlü desteğine inen şişmemiş hisseler (kurum/yakin, kurum/destek_donus; hisse sayfasındaki Plan ile aynı sayılar).
    oku: anlık fiyat; verilirse alış bölgesi bugünkü fiyatla yeniden bakılır. AL demez: geçmiş sonucu altta yazar."""
    from kurum import destek_donus as D, yakin
    from kurum.bicim import f, s as say
    if not D.var_mi(d):
        return
    hep = yakin.satirlar(d)
    hep = yakin.bugunku(hep, d["tarih"], oku) if oku and hep else hep
    pl = sorted((q for q in hep if (q["geldi"] or q["bolgede"]) and q.get("hal") not in yakin.BITTI), key=lambda q: (not q["geldi"], -(q["oran"] or 0)))
    var = {q["kod"] for q in hep if q["geldi"] or q["bolgede"]}                  # planı bugün biten hisse öteki listeden geri girmesin
    gl = D.bugunku(D.satirlar(d), d["tarih"], oku) if oku else D.satirlar(d)
    l = [(q, "alım şartı geldi" if q["geldi"] else "alış bölgesinde", q["ust"]) for q in pl] + [(q, f"{f(q['giris'])} desteğinden döndü" if q["hal"] == "dondu" else f"{f(q['giris'])} desteğine yakın", q["en_cok"]) for q in gl if q["kod"] not in var]
    yaz(f"<div class='an-baslik'>Trade fırsatları <span>{tarih} kapanışı, gözlem</span></div>")
    if not l:
        st.caption("Bugün şartı gelen, alış bölgesinde olan ya da güçlü desteğine inen hisse yok.")
    for q, ne, ust in l[:6]:
        if st.button(f"**{q['kod']}** :gray[{f(q['fiyat'])}] :{'green' if q in pl else 'blue'}[{ne}]", key=f"an_ac_trade_{q['kod']}", type="tertiary", width="stretch"):
            ac(q["kod"])
        st.caption(f"En çok {f(ust)} · stop {f(q['stop'])} · satış {f(q['h1'])} / {f(q['h2'])}" + (f" · 1 TL riske {say(q['oran'])} TL" if q.get("oran") else ""))
    st.caption("Şartı gelmeyende önce dönüş (yükselişle kapanış) beklenir. " + D.trade_gecmisi())


def kisayollar(sayfa: dict) -> None:
    """Öteki sayfalara geçiş; kartın her yeri basılır."""
    st.markdown("##### Ne yapmak istersin?")
    with st.grid(4, min_column_width=200, gap=12):
        for k, ad, ne in (("sirketler", "Sağlam şirket ara", "Borsayı kârlılık, borç ve büyümeye göre sırala"), ("karsilastir", "İki hisseyi karşılaştır", "Getiri, fiyat, kârlılık ve borç yan yana"), ("sektorler", "Hangi sektör yükseldi?", "Bugünün sektör haritası"), ("ustalar", "Buffett neye bakar?", "Usta yatırımcıların soruları, bilanço okuma"), ("enflasyon", "Param eridi mi?", "Enflasyonu hisse, dolar ve altınla kıyasla"),
                          ("bugun", "Bugünün kararları", "BIST 50'nin teknik durumu, aylık ilk 5"), ("araclar", "Portföyüm ve takip", "Elindekiler, izlediklerin, işlem günlüğün")):
            with st.container(border=True, key=f"an_kart_{k}", gap=None, height="stretch"):
                st.page_link(sayfa[k], label=f"**{ad}**", icon=next(i for a, _, _, i, *_ in _sayfalar() if a == k), width="stretch")
                st.caption(ne)
        with st.container(border=True, key="an_kart_viop", gap=None, height="stretch"):
            st.page_link(sayfa["araclar"], label="**VİOP'ta fırsat var mı?**", icon=":material/balance:", width="stretch", query_params={"arac": "VİOP"})
            st.caption("Hisse mi, vadeli mi daha mantıklı")


def _sayfalar():
    from arayuz import SAYFALAR
    return SAYFALAR


__all__ = ["serit", "durum_karti", "hareketli", "yakinlar", "firsatlar", "trade_firsatlari", "kisayollar", "s"]
