"""Tek anlam listesi (kurum/anlam.py) ve cümle denetçisi (kurum/cumle.py): aynı soruya iki cevap verilmez, tutmayan cümle ekrana çıkmaz."""
import re
from pathlib import Path

import pytest

from kurum import anlam, anlatim, cumle, denetim, islem_plani, liste, sorular, yorum
from kurum.bicim import f
from test_kurum_tutarlilik import coz, seri

KOK = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def analizler():
    return [coz(seri(t, tohum=n), guc=g) for t in ("yukselen", "dusen", "yatay", "oynak") for n in range(1, 7) for g in (20., 80.)]


@pytest.mark.parametrize("dosya", ["yorum.py", "anlatim.py", "sorular.py", "islem_plani.py"])
def test_metin_modulleri_kendi_kararini_kurmaz(dosya):
    """Ekleme kuralı: eşik ve anlam yalnız anlam.py'de. Burada kalırsan kararı anlam.py'ye taşı, metinde a["anlam"] oku."""
    m = (KOK / "kurum" / dosya).read_text(encoding="utf-8")
    m = re.sub(r"#.*", "", m)
    for yasak, neden in ((r"\d\s*\*\s*at\b|\*\s*a\[\"okuma\"\]\[\"atr\"\]", "oynaklık eşiği"), (r"basarisiz", "kırılımın hali"), (r"\[\"uzama\"\]\s*>", "ortalamadan uzaklık"), (r"\[\"stop\"\]\s*-\s*1e|<\s*p\[\"stop\"\]\s*-", "uyarı ile stopun sırası"),
                         (r"\[\"karar\"\]\s*[!=]=\s*\"UZAK DUR\"\s*(?:and|or)", "UZAK DUR'da plan kararı")):
        assert not re.search(yasak, m), f"{dosya}: {neden} anlam.py'de olmalı"


def test_denetci_anlam_listesini_kullanmaz():
    m = (KOK / "kurum" / "cumle.py").read_text(encoding="utf-8")
    assert "from kurum" not in m and 'a["anlam"]' not in m.split('"""', 2)[2]      # aynı hata iki yerde birden yapılmasın


def test_ilk_uyari_gercekten_ilk(analizler):
    for a in analizler:
        n = a["anlam"]
        v = [f_ for f_, r, _ in n["roller"] if r == "ilk_uyari"]
        ust = [f_ for f_, r, _ in n["roller"] if r == "kayip"] + [p["stop"] for p in n["planlar"] if p["kod"] != "yukari"]
        assert not v or all(v[0] >= u - 1e-9 for u in ust)
        assert n["durus"].startswith("uzak") == (a["karar"]["karar"] == "UZAK DUR") and not (n["durus"].startswith("uzak") and n["planlar"])


def test_butun_metinler_ham_fiyatla_uyumlu(analizler):
    say = 0
    for a in analizler:
        m = denetim.metinler(a)
        assert not a.get("cumle_hatasi"), a["cumle_hatasi"]
        say += sum(len(k.findall(c)) for z in m for c in cumle.BOL.split(z) for _, k, _ in cumle.KURAL)
    assert say > 300


def _f(v):
    return f"{v:.2f}".replace(".", ",")


def test_denetci_bilinen_hatalari_yakalar(analizler):
    """22.12.2026'da okuyarak bulunan yanlışların her biri artık kendiliğinden yakalanır."""
    a = next(a for a in analizler if a["karar"]["karar"] == "UZAK DUR" and a["okuma"]["ana"] < 0 and a["seviyeler"]["destek"] and a["fiyat"] - a["seviyeler"]["destek"][0]["ust"] <= a["okuma"]["atr"])
    f, at, s200, c = a["fiyat"], a["okuma"]["atr"], a["okuma"]["ort"]["S200"], a["x"]["Close"]
    ters = "yükseldi" if c.iloc[-1] < c.iloc[-2] else "düştü"
    kotu = ["Altta yakın destek yok; ilk belirgin yer 1.", f"Yeni alım için erken; görüşüm {_f((f + s200) / 2)} üstünde kapanışla değişir.", "Peşinden koşmam; 10 civarına gelirse bakarım.",
            "Daha rahat alım yeri 10 civarı, stop 9.", f"Son gün %{_f(abs(100 * (c.iloc[-1] / c.iloc[-2] - 1)))} {ters}.", f"{_f(f * 1.05)} altında kapanışta risk artar, sonraki destek {_f(f * .9)}.",
            f"{_f(f * .9)} üstünde hacimli kapanış gelirse bakılacak yer {_f(f * 1.1)}.", "Son gün hacim olağanın 9,9 katıydı.", "Şimdilik kırılım onayını beklemek daha mantıklı."]
    for m in kotu:
        assert cumle.hatalar(m, a), m
    if len(a["seviyeler"]["direnc"]) > 1:
        assert cumle.hatalar(f"{_f(a['seviyeler']['direnc'][0]['ust'])} üstünde kayıtlı bir direnç yok; orası geçilirse önü açık.", a)
    b = {**a, "okuma": {**a["okuma"], "atr": abs(c.iloc[-1] - c.iloc[-2]) / 2}}
    assert cumle.hatalar("ASTOR 8 gündür dar bir alanda sıkışıyor; yönü belli değil.", b)
    e = dict(a["yapi"]["gunluk"]["olaylar"][-1], seviye=f * .97, yon=1, basarisiz=True)
    d = {**a, "yapi": {**a["yapi"], "gunluk": {**a["yapi"]["gunluk"], "son": e}}}
    assert cumle.hatalar(f"{_f(f * .97)} üstüne çıkış tutmadı, fiyat geri döndü.", d)


def test_tutmayan_cumle_ekrana_cikmaz(analizler):
    a = dict(next(a for a in analizler if a["seviyeler"]["destek"] and a["fiyat"] - a["seviyeler"]["destek"][0]["ust"] <= a["okuma"]["atr"]))
    a.pop("cumle_hatasi", None)
    sar = cumle.dogrula(lambda a: "Hisse sakin. Altta yakın destek yok; önü boş. Beklerim.")
    assert sar(a) == "Hisse sakin. Beklerim." and a["cumle_hatasi"][0]["kural"] == "altta yakın destek yok"


def test_aksam_denetimi_listeye_yazilir(analizler, tmp_path, monkeypatch):
    d = liste.yaz([{**a, "sembol": f"T{i}.IS"} for i, a in enumerate(analizler[:4])], tmp_path / "l.json")
    assert d["denetim"]["hisse"] == 4 and d["denetim"]["iddia"] > 20 and liste.oku(tmp_path / "l.json")["denetim"] == d["denetim"]
    assert denetim.metin(dict(hisse=50, iddia=600, sorun=[]))[0] and "kazandıracağını değil" in denetim.metin(dict(hisse=50, iddia=600, sorun=[]))[1]
    t, m = denetim.metin(dict(hisse=50, iddia=600, sorun=[dict(sembol="GUBRF.IS", ne="x")]))
    assert not t and "GUBRF" in m
    monkeypatch.setattr(denetim, "tara", lambda *_: 1 / 0)
    d = liste.yaz(analizler[:2], tmp_path / "m.json")                              # denetim çökse de liste yazılır, "sorun yok" denmez
    assert len(d["kararlar"]) == 2 and denetim.metin(d["denetim"])[0] is False and denetim.metin(None) is None


def test_analist_kiyasinda_bulunanlar(analizler):
    """22.12.2026 kapanışı: sert düşüşte 'satışın hızı kesilmiş' (ASTOR), kendi fiyatını 'kırdı' (CCOLA), UZAK DUR'da olmayan planın stopuna bağlı uzak uyarı (GUBRF)."""
    from kurum.bicim import f
    n = 0
    for a in analizler:
        k, u, asg = yorum.kisa(a), " ".join(anlatim.anlat(a)), a["senaryo"]["asagi"]
        assert not ("satışın hızı kesilmiş" in k and ("Güç satıcıda ve artıyor" in u or a["anlam"]["gun"] < 0))
        assert not re.search(rf"(?<![\d.,]){re.escape(f(a['fiyat']))} seviyesini", k)
        if a["karar"]["karar"] == "UZAK DUR" and asg:
            n += 1
            assert asg["kayip"] == asg["bolge"]["alt"]
        an = a["anlik"]
        assert an is None or a["fiyat"] - an["stop"] >= .55 * a["okuma"]["atr"]                       # yakın uyarı riski küçük göstermez
    assert n >= 5
    a = {**analizler[0], "momentum": {**analizler[0]["momentum"], "oy": -.6, "degisim": "hızlanıyor", "egim3": -.1}}
    c0 = a["x"]["Close"]
    a = {**a, "x": a["x"].assign(Close=c0.where(c0.index != c0.index[-1], c0.iloc[-2]))}                  # son gün yatay
    assert anlam._satis(a, 0.0) == "suruyor" and anlam._satis(a, -.1) == "sertlesti" and anlam._satis({**a, "momentum": {**a["momentum"], "egim3": .1}}, 0.0) == "yavas"
    dusen = {**a, "momentum": {**a["momentum"], "egim3": .1}, "x": a["x"].assign(Close=a["x"]["Close"].where(c0.index != c0.index[-1], c0.iloc[-2] - .6 * a["okuma"]["atr"]))}
    assert anlam._satis(dusen, 0.0) == "suruyor"                                    # belirgin düşen günde "satışın hızı kesilmiş" denmez (FROTO 22.12.2026)


def test_seviye_listesi_ile_metin_ayni(analizler):
    """22.12.2026 dört piyasa denetimi: sıradaki destek atlanmaz, 'ilk direnç' listedeki ilktir, giriş ile destek kenarı aynı sayıdır, uyarı fiyatları birbirini yalanlamaz."""
    from kurum import islem_plani, sorular
    n = dict(sonraki=0, ara=0, giris=0, uyari=0)
    for a in analizler:
        dr, ds, asg, an = a["seviyeler"]["direnc"], a["seviyeler"]["destek"], a["senaryo"]["asagi"], a["anlik"]
        if asg and asg["sonraki"]:
            n["sonraki"] += 1
            assert asg["sonraki"] is next(b for b in ds if b["ust"] < asg["kayip"] - 1e-9)
        for q in (a["birincil"], a["ikincil"]):
            if q and q["yon"] < 0 and q["hedef"]:
                assert not [b for b in ds if q["hedef"][0] + 1e-9 < b["ust"] < q["tetik"] - 1e-9]
        sr = dict(sorular.cevaplar(a))
        hep = " ".join([yorum.kisa(a), *anlatim.anlat(a), *sr.values(), *(m for _, l in islem_plani.adimlar(a) for m in l)])
        if an and an["ara"]:
            n["ara"] += 1
            assert "ilk dirence %" not in hep.lower() and an["ara"] is dr[0] and an["hedef"] > dr[0]["alt"]
        p = a["senaryo"]["cekilme"]
        if p and not p.get("calisti"):
            n["giris"] += 1
            assert any(abs(p["tetik"] - b["ust"]) < 1e-9 for b in ds)
        ag = a["anlam"]["asagi"]
        if ag and asg and ag["rol"] == "ilk_uyari":
            n["uyari"] += 1
            assert f(ag["fiyat"]) in sr["Risk hangi fiyatta artar?"]
        assert not (a["kanit"]["arti"] and a["kanit"]["eksi"] and "Belirgin bir çelişki yok" in hep)
    assert n["sonraki"] >= 5 and n["ara"] >= 3 and n["giris"] >= 5, n


def test_ana_sayfada_ekrana_dusen_ifade_yok():
    """Streamlit ana dosyada tek başına duran 'x if k else y' ifadesini kod kutusu olarak ekrana basar (22.12.2026 Bugün sayfası)."""
    import ast
    agac = ast.parse((KOK / "yatirim_paneli.py").read_text(encoding="utf-8-sig"))
    kotu = [d.lineno for d in ast.walk(agac) if isinstance(d, ast.Expr) and isinstance(d.value, (ast.IfExp, ast.BoolOp, ast.Name, ast.Tuple))]
    assert not kotu, f"yatirim_paneli.py satır {kotu}: if/else olarak yaz"
