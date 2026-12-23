"""Yorumdaki sayılar ham mumdan, motorun fonksiyonları kullanılmadan yeniden hesaplanır (RAPOR_42'deki denetimin kalıcı hali). Ağsız: önbellek verisi."""
import re

import numpy as np
import pandas as pd
import pytest

import analiz_motoru as AM
from kurum import anlatim, canli, motor, sorular, yorum

HISSE = ("TUPRS", "KCHOL", "AEFES", "ASELS", "THYAO", "GARAN", "BIMAS", "SASA", "EREGL", "DOAS", "MGROS", "PETKM")


def _s(m):
    return float(m.replace(".", "").replace(",", ".").replace("−", "-").replace("+", ""))


@pytest.fixture(scope="module")
def analizler():
    ev = {s: d for s in AM.bist50() if (d := AM.onbellek_yukle(s)) is not None}
    e = AM.onbellek_yukle("XU100.IS")
    if len(ev) < 20 or e is None:
        pytest.skip("önbellek yok")
    out = []
    for t in (e.index[-1], e.index[-75]):
        v = {s: x[x.index <= t] for s, x in ev.items()}
        ee = e[e.index <= t]
        g, gen = canli.guc_puanlari(v, ee), canli.genislik(v)
        for s in HISSE:
            x = v.get(s + ".IS")
            if x is None or len(x) < 400 or x.index[-1] != t:
                continue
            a = motor.analiz(x, ee, None, {"guc": g.get(s + ".IS")}, s + ".IS", genislik=gen, simdi=t.to_pydatetime().replace(hour=20, tzinfo=None))
            if a["gecerli"] and a["tarih"] == t and not a["veri"]["notlar"]:
                m = " ".join([yorum.kisa(a), *anlatim.anlat(a), *(q["metin"] for q in yorum.ayrinti(a)), *(c for _, c in sorular.cevaplar(a))])
                out.append((s, x, ee, a, m))
    assert len(out) >= 15
    return out


def test_sayilar_ham_mumla_ayni(analizler):
    n = dict.fromkeys(("gun", "seri", "s200", "endeks", "hacim", "sira"), 0)
    for s, x, e, a, m in analizler:
        c = x["Close"]
        r = c.iloc[-1] / c.iloc[-2] - 1
        q = re.search(r"%([\d,]+) (artıda|ekside)", m)
        if q:
            n["gun"] += 1
            assert abs(_s(q[1]) / 100 - abs(r)) < .0006 and (q[2] == "artıda") == (r > 0), (s, q[0], r)
        o50, o200 = c.rolling(50).mean(), c.rolling(200).mean()
        for q in re.finditer(r"(\d+) gündür 50 günlük ortalama(?:sı)?nın (üstünde|altında)", m):
            n["seri"] += 1
            u = c > o50 if q[2] == "üstünde" else c < o50
            assert int((u[::-1].cumprod()).sum()) == int(q[1]), (s, q[0])
        for q in re.finditer(r"200 günlük ortalama(?:sı)?nın (?:\([\d.,]+\) )?%([\d,]+) (üstünde|altında)", m):
            n["s200"] += 1
            u = c.iloc[-1] / o200.iloc[-1] - 1
            assert abs(_s(q[1]) / 100 - abs(u)) < .0061 and (q[2] == "üstünde") == (u > 0), (s, q[0], u)
        ee = e["Close"].reindex(c.index, method="ffill")
        f = c.iloc[-1] / c.iloc[-61] - ee.iloc[-1] / ee.iloc[-61]
        for q in re.finditer(r"aydır endeksten %([\d,]+) (daha iyi|geride)", m):
            n["endeks"] += 1
            assert abs(_s(q[1]) / 100 - abs(f)) < .006 and (q[2] == "daha iyi") == (f > 0), (s, q[0], f)
        q = re.search(r"hacim 20 günlük ortalamanın ([\d,]+) katı", m)
        if q:
            n["hacim"] += 1
            assert abs(_s(q[1]) - x["Volume"].iloc[-1] / x["Volume"].iloc[-21:-1].mean()) < .06, (s, q[0])
        ust = sum(c.iloc[-1] >= c.rolling(k).mean().iloc[-1] for k in (20, 50, 100, 200))
        n["sira"] += 1
        assert ("Bütün ortalamaların üstünde" not in m or ust == 4) and ("ortalamaların hepsi tepesinde" not in m or ust == 0), (s, ust)
    assert all(v >= 3 for v in n.values()), n


def test_deneme_sayisi_kendi_yonunden(analizler):
    """'Alttan N kez denendi' yalnız alttan gelişleri sayar."""
    say = 0
    for s, x, _, a, _ in analizler:
        g = a["x"].tail(251)
        h, l, c = (g[k].to_numpy(float) for k in ("High", "Low", "Close"))
        for b in a["seviyeler"]["direnc"] + a["seviyeler"]["destek"]:
            deg = (l <= b["ust"]) & (h >= b["alt"])
            sayac, taraf = {1: 0, -1: 0}, 0                                      # taraf: süren ziyaret nereden başladı (0: ziyaret yok)
            for i in range(1, len(g)):
                nerede = 1 if c[i - 1] < b["alt"] else -1 if c[i - 1] > b["ust"] else 0
                if not deg[i]:
                    taraf = 0
                elif not deg[i - 1] or (taraf and nerede == -taraf):             # yeni geliş ya da kapanışla geçip öbür yandan yoklama
                    taraf = nerede or 1
                    sayac[taraf] += 1
            assert abs(b["gelis"] - sayac[b["yon"]]) <= 1, (s, b["alt"], b["ust"], b["gelis"], sayac)
            assert b["tepki"] + b["gecti"] <= b["gelis"]
            say += 1
    assert say > 80


def test_yakin_konusur(analizler):
    """Yorum ya yakındaki bir yeri söyler ya da uzak olduğunu açıkça yazar."""
    for s, _, _, a, m in analizler:
        b, at = a["birincil"], a["okuma"]["atr"]
        if b and abs(b["tetik"] - a["fiyat"]) > 2.5 * at:
            assert "uzak" in m or "yakın bir destek yok" in m or "yakın destek yok" in m, s
    assert isinstance(analizler[0][1], pd.DataFrame)


def test_kisa_ve_uzun_yorum_ayni_seyi_soyler(analizler):
    """AKBNK 18.12.2026: kısa yorum 'görüşüm 67,20 üstünde değişir', uzun anlatım 'fikrimi değiştirecek yer 61,30' diyordu."""
    n = dict(gorus=0, yer=0)
    for s, _, _, a, _ in analizler:
        k, u = yorum.kisa(a), " ".join(anlatim.anlat(a))
        g = re.search(r"görüşüm ([\d.,]+) üstünde", k)
        for z in re.findall(r"(?:Fikrimi (?:değiştirecek|yumuşatacak) yer|Ana görüşüm ise) ([\d.]+(?:,\d+)?)", u):
            n["gorus"] += 1
            assert g is None or g[1] == z, (s, g[1], z)
        if "direncinin dibinde" in k or "arasında sıkışık" in k or "Hemen altında" in k or "iki yana da yeri az" in k:
            n["yer"] += 1
            assert "desteğe çok yakın" not in u, s
        assert not ("Daha rahat alım yeri" in k and "kazanç yeri dar" in u), s
    assert n["gorus"] >= 3 and n["yer"] >= 3, n


def test_bolumler_birbirini_yalanlamaz(analizler):
    """22.12.2026 okumasında bulunan çelişkiler: hacim iki yerde iki yön, 'risk' ve 'görüş' için iki ayrı fiyat, bir yerde 'alçalıyor' ötekinde 'kararsız'."""
    n = dict(hacim=0, risk=0)
    for s, x, _, a, _ in analizler:
        b = {q["baslik"]: q["metin"] for q in yorum.ayrinti(a)}
        k, u, c, z = yorum.kisa(a), " ".join(anlatim.anlat(a)), dict(sorular.cevaplar(a)), {q["ad"]: q["bulgu"] for q in anlatim.zincir(a)}
        hm = b.get("Hacim değerlendirmesi", "")
        if z["Hacim"] == "satıcıdan yana":
            n["hacim"] += 1
            assert ("satıcıdan yana" in hm or "satış daha istekli" in hm) and "yön söylemiyor" not in hm, s
        if z["Hacim"] == "alıcıdan yana":
            n["hacim"] += 1
            assert ("alıcıdan yana" in hm or "arkasında alıcı var" in hm) and "yön söylemiyor" not in hm, s
        if z["Hacim"] == "iki tarafa yakın":
            assert "yön söylemiyor" in hm, s
        d = x["Close"].diff().tail(20)
        r = x["Volume"].tail(20)[d > 0].mean() / x["Volume"].tail(20)[d < 0].mean()
        for m in (k, u):
            assert not re.search(r"acim (de |ise )?satış günlerinde daha yüksek", m) or r < .87, (s, r)
            assert not re.search(r"acim (de |ise )?alış günlerinde daha yüksek", m) or r > 1.15, (s, r)
        q = re.search(r"([\d.]+(?:,\d+)?) altında kapanışta risk artar", k)
        if q:
            n["risk"] += 1
            assert c["Risk hangi fiyatta artar?"].startswith(q[1] + " altında"), (s, q[1])
        if "tepe ve dipler alçalıyor" in b["Piyasa yapısı"] or "tepe ve dipler yükseliyor" in b["Piyasa yapısı"]:
            assert "günlük kararsız" not in z["Ana piyasa yapısı"], s
    assert n["hacim"] >= 5 and n["risk"] >= 3, n


def test_calisan_alim_yeri_ve_zirve_metni():
    """22.12.2026 okuması: şart geldiği halde 'şart gelmeden işlem yok'; aynı alıma iki ayrı risk; zirvedeki hisseye 'güç toplamış değil' ve 'direncin dibinde' + 'yakın direnç yok'."""
    e = AM.onbellek_yukle("XU100.IS")
    n = dict(al=0, zirve=0)
    for s, g in (("KCHOL.IS", "2026-10-20"), ("BIMAS.IS", "2026-12-15"), ("ENERY.IS", "2026-10-23"), ("ENERY.IS", "2026-12-10"), ("ENERY.IS", "2026-12-02")):
        x = AM.onbellek_yukle(s)
        if e is None or x is None or pd.Timestamp(g) not in x.index:
            pytest.skip("önbellek yok")
        x = x[x.index <= g]
        a = motor.analiz(x, e[e.index <= g], None, {"guc": 90}, s, simdi=pd.Timestamp(g + " 20:00").to_pydatetime())
        k, u = yorum.kisa(a), " ".join(anlatim.anlat(a))
        if a["karar"]["karar"] == "AL":
            n["al"] += 1
            p = a["senaryo"]["cekilme"]
            assert "Şart gelmeden" not in u and "Şart geldi" in u, s
            assert abs(_s(re.search(r"stopuna %([\d,]+) risk", u)[1]) / 100 - (1 - p["stop"] / a["fiyat"])) < .0006, s
        if x["Close"].iloc[-1] >= .99 * x["High"].tail(250).max():
            n["zirve"] += "zirvesinde" in k
            assert "güç toplamış değil" not in k and not ("direncinin dibinde" in k and "yakın bir direnç yok" in k), s
    assert n["al"] >= 2 and n["zirve"], n


def test_bollinger_disinda_kapanis_soylenir(analizler):
    """22.12.2026 denetimi: 21 kez bandın dışında kapanış vardı, yorum hiçbirinde söylemiyordu. Bant ham kapanıştan yeniden hesaplanır."""
    n = 0
    for s, x, _, a, _ in analizler:
        c = x["Close"].to_numpy(float)[-20:]
        u, l, t = c.mean() + 2 * c.std(), c.mean() - 2 * c.std(), " ".join(anlatim.anlat(a))
        p = .1 * a["okuma"]["atr"]                                              # bandın ucundaki kapanışa "dışında" denmez (ISCTR 23.12.2026: ikisi de 12,21)
        assert ("Bollinger üst bandının" in t) == (c[-1] > u + p) and ("Bollinger alt bandının" in t) == (c[-1] < l - p), s
        for f, bek in ((u + .5 * p, "üst"), (l - .5 * p, "alt")):
            assert f"Bollinger {bek} bandına" in yorum.bollinger_soz({**a, "fiyat": f}) and "dışında" not in yorum.bollinger_soz({**a, "fiyat": f})
        for f, bek in ((u + 2 * p, "üst"), (l - 2 * p, "alt")):                      # örnekte dışarıda kapanış yoksa da cümle sınansın
            n += 1
            assert f"Bollinger {bek} bandının" in yorum.bollinger_soz({**a, "fiyat": f})
    assert n


def test_tutmayan_kirilimin_yonu_soylenir():
    """'Geri döndü' yalnız fiyat gerçekten geri dönmüşse yazılır; yeniden geçtiyse o söylenir (PGSUS 21.12.2026)."""
    from kurum import anlam, yorum
    from test_kurum_tutarlilik import coz, seri
    a = coz(seri("oynak", tohum=1))
    for yon in (1, -1):
        for geri in (True, False):
            sv = a["fiyat"] * (1 + .02 * yon * (1 if geri else -1))
            a["yapi"]["gunluk"]["son"] = dict(a["yapi"]["gunluk"]["olaylar"][-1], yon=yon, seviye=sv, basarisiz=True, gecerli=False, gun_once=3)
            a["anlam"] = anlam.kur(a)
            m, u = " ".join(yorum._carpici(a)), " ".join(q["metin"] for q in yorum.ayrinti(a))
            assert (("üstüne çıkış tutmadı" if yon > 0 else "altına sarkma tutmadı") in m) == geri and ("geri döndü" in m) == geri
            assert (("yeniden üstünde" if yon > 0 else "yeniden altında") in m) == (not geri) and ("ilk denemede tutmadı" in u) == (not geri)


def test_elli_hisse_okumasinda_bulunan_celiskiler():
    """22.12.2026 BIST 50 elle okuması: yakın destek varken 'yok', üstte direnç varken 'yok', sinyal değişmeyecekken 'görüşüm değişir', sert günde 'sıkışıyor'."""
    from kurum import islem_plani as P
    from test_kurum_tutarlilik import coz, seri
    n = dict(gorus=0, sert=0, hacim=0)
    for tur in ("yukselen", "dusen", "yatay", "oynak"):
        for t in range(1, 9):
            a = coz(seri(tur, tohum=t))
            k, u, f_, at, sv, ge = yorum.kisa(a), " ".join(anlatim.anlat(a)), a["fiyat"], a["okuma"]["atr"], a["seviyeler"], a["gecersizlik"]
            if any(f_ - z["ust"] <= 2.5 * at for z in sv["destek"]):
                assert "Altta yakın destek yok" not in k and "yakın bir destek yok" not in u
            assert not ("kayıtlı bir direnç yok" in k and len(sv["direnc"]) > 1)
            if ge and ge["yon"] > 0 and a["okuma"]["ana"] < 0:
                n["gorus"] += 1
                doner = ge["fiyat"] >= a["okuma"]["ort"]["S200"] - 1e-9
                assert ge["doner"] == doner and (f"kapanışla {'değişir' if doner else 'yumuşar'}" in k or "görüşüm" not in k)
                assert ("ana görüşü değiştirir" in str(P.adimlar(a))) == doner
            x = coz(seri(tur, tohum=t).assign(Volume=lambda q: q["Volume"].where(q.index != q.index[-1], q["Volume"] * 6)))
            if (x["okuma"]["hacim"] or 0) >= 2.5:
                n["hacim"] += 1
                assert "katı" in " ".join(anlatim.anlat(x))
            if a["anlam"]["gun"]:
                n["sert"] += 1
                assert "Son gün" in yorum.kisa(a) and "sıkışıyor" not in yorum.kisa(a)
    assert n["gorus"] >= 3 and n["hacim"] >= 10, n


def test_ortalamanin_yani_yuvarlanmadan_bulunur(analizler):
    """LIDFA: fiyat 0,9521, Kaufman 0,9549; ekranda ikisi de 0,95 olunca 'bütün ortalamaların üstünde' yazıyordu."""
    a = analizler[0][3]
    b = {**a, "fiyat": .9521, "okuma": {**a["okuma"], "ort": {**a["okuma"]["ort"], "S20": .9327, "S50": .7518, "S100": .5916, "S200": .5126, "K21": .9549}}}
    m = anlatim.merdiven(b)
    assert [q[0] for q in m["ust"]] == ["Kaufman"] and m["alt"][0][0] == "20 günlük"
