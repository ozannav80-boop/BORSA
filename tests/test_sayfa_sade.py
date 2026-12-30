"""29.12.2026, kullanıcı isteği: "her yerde aynı kelimeler var, sadeleştir". Hisse sayfası kullanıcının gördüğü gibi okunur: tekrar yok, uzun değil, bölümler birbirini yalanlamıyor (olcum/sayfa_tarama.py)."""
import pytest

from kurum import kutu
from olcum import sayfa_tarama as S
from test_kurum_tutarlilik import ENDEKS, coz, seri


@pytest.fixture(scope="module")
def sayfalar():
    out = []
    for t in ("yukselen", "dusen", "yatay", "oynak"):
        for k in (1, 2, 3, 4):
            d = seri(t, tohum=k)
            a = coz(d)
            out.append((a, S.sayfa("TEST.IS", d, ENDEKS, a)))
    return out


def test_sayfa_kisa_tekrarsiz_ve_celiskisiz(sayfalar):
    for a, m in sayfalar:
        assert S.denetle(a, m) == []
    assert sum(S.kelime("\n".join(m)) for _, m in sayfalar) / len(sayfalar) < 380      # 30.12.2026, kullanıcı: "kısalt, sıkıştır" (önce 480)


def test_ilk_sayfada_en_cok_iki_cerceve():
    """30.12.2026, kullanıcı: "fazla kutucuk koymadan". Çerçeveli kutu yalnız karar kartı ve Plan; öteki bölümler çerçevesiz ama hepsi sayfada."""
    from pathlib import Path
    e = (Path(__file__).resolve().parents[1] / "kurum" / "ekran.py").read_text(encoding="utf-8")
    g = e[e.index("def teknik_ekrani"):e.index("def _fazlasi")]
    assert g.count("border=True") == 2 and all(q in g for q in ("Senaryolar", "##### Plan", "Elinde varsa", "Destek ve direnç", "Alım sebepleri", "Kırılım gerçek mi?", "Fiyatını ne etkiler?", "Önündeki günler"))


def test_uyari_fiyati_alis_yerinin_ustundeyse_soylenir(sayfalar):
    """META 30.12.2026: "711,68 altı ilk uyarı" yazıyor, plan 692,65'ten alıyordu; ikisinin bağı söylenmiyordu."""
    from kurum import cumle
    from kurum.bicim import f
    n = 0
    for t in ("yukselen", "yatay", "oynak"):
        for k in range(1, 30):
            a = coz(seri(t, tohum=k))
            if not a["gecerli"]:
                continue
            m, v, d = dict(kutu.senaryolar(a)).get("Düşerse", ""), a["anlam"]["alis_altta"], a["anlam"]["kilit"]["alt"]
            assert ("planın alış yeri" in m) == (v is not None) and not a.get("cumle_hatasi")
            if v is not None:
                n += 1
                ayni = "(planın alış yeri)" in m
                bozuk = m.replace(f"{f(v)} (planın", f"{f(v * .9)} (planın") if ayni else m.replace(f"alış yeri {f(v)}", f"alış yeri {f(d['fiyat'] * 1.05)}")
                assert f(v) in m and v < d["fiyat"] and ("sıradaki yer planın alış yeri" if ayni else "alış yeri uyarının altında") in [q for q, _ in cumle.hatalar(bozuk, a)]
    assert n >= 1


def test_plan_sirasi_her_yerde_ayni():
    """TUPRS 30.12.2026: ana sayfa listesi 369 kırılımını, kart 342,75 geri çekilmesini yazıyordu. Başlamamış planda "Kârdaysan" ilk dirence bakar."""
    from kurum import liste, yakin
    n = iki = 0
    for t in ("yukselen", "yatay", "oynak"):
        for k in range(1, 40):
            a = coz(seri(t, tohum=k))
            tr = [p for p in a["anlam"]["trade"] if p["kod"] != "guclu"] if a["gecerli"] else []
            l = yakin.satirlar(dict(kararlar=[{**liste.satir(a), "sembol": "T.IS"}])) if a["gecerli"] else []
            assert bool(l) == bool(tr)
            if tr:
                n, iki = n + 1, iki + (len(tr) > 1)
                assert l[0]["tetik"] == tr[0]["tetik"] and ("planın satış" in " ".join(kutu.elinde(a))) == (tr[0]["hal"] in ("geldi", "bolgede", "sisti"))
                assert tr[0]["hal"] != "bolgede" or "yeni yer" not in kutu.baslik(a)
    assert n >= 10 and iki >= 2


def test_tarayici_bozuk_sayfayi_yakalar(sayfalar):
    a, m = next((a, m) for a, m in sayfalar if a["anlam"]["kilit"]["alt"] and a["anlam"]["kilit"]["ust"] and a["anlam"]["sebep"])
    k = lambda *ek: " | ".join(S.denetle(a, [*m, *ek]))
    assert "aynı söz" in k("Bu cümle sayfada iki kez yazıyor.", "Bu cümle sayfada iki kez yazıyor.") and "uyarı 2 kez" in k("Yatırım tavsiyesi değildir") and "bozuk söz" in k("fiyat None")
    assert "aşağı:" in k("**Aşağıda 1,23** (%−1,0)") and "zararı sınırla:" in k("**Zararı sınırla:** 1,23 altında") and "sebep sayısı" in k("**Alım sebepleri 9/8:** x")
    assert "bölüm yok" in " ".join(S.denetle(a, [q for q in m if "Senaryolar" not in q]))


def test_dar_yer_sozu_hangi_yer_oldugunu_soyler():
    """BIMAS 29.12.2026: başlık "kazanç yeri riske göre dar", Plan "1 TL riske 2,7 TL kazanç yeri" diyordu; dar olan bugün gelen kırılımdı."""
    n = 0
    for t in ("yukselen", "oynak", "yatay"):
        for k in range(1, 40):
            a = coz(seri(t, tohum=k))
            if a["gecerli"] and "kazanç yeri riske göre dar" in a["karar"].get("eksik", [])[:1]:
                n += 1
                assert "bu fiyattan kazanç yeri dar" in a["karar"]["neden"] and a["karar"]["neden"].startswith(("kırılım var", "destekten dönüş var")), a["karar"]
    assert n >= 1


def test_bugun_olusan_yerin_sarti_gelmis_sanilmaz():
    """BIMAS 29.12.2026 (kullanıcı: "bugün zaten aynı hareketi yapmadı mı"): 408,25 dün dirençti, fiyat 391,50'den gelip 409'da kapandı. Yer o gün oluştu; Plan bunu söylemeli, alım şartı geldi denmemeli."""
    from kurum import cumle, yakin
    n = 0
    for t in ("yukselen", "yatay", "oynak"):
        for k in range(1, 30):
            a = coz(seri(t, tohum=k))
            for p in a["anlam"]["planlar"] if a["gecerli"] else []:
                b, m = a["x"].iloc[-1], kutu._plan(p, a)
                gibi = p["kod"] != "yukari" and b["Low"] <= p["tetik"] < b["Close"] and b["Close"] > b["Open"] and not (p.get("calisti") or p.get("son_calisti"))
                assert ("bu yer son gün oluştu" in m) == (p.get("yer_hali") == "yeni") and (p.get("yer_hali") != "yeni" or gibi and "yeniden inip" in m and "zaten burada" not in m)
                if p.get("yer_hali") == "yeni":
                    n += 1
                    assert "yeniden inip" in yakin.sart(next(q for q in yakin.planlar(a) if q["tetik"] == p["tetik"] and q["kod"] == p["kod"])) and not cumle.hatalar(m, a)
                    assert abs(a["dun_yer"] - p["tetik"]) > 1e-9 if p["kod"] == "cekilme" and a["dun_yer"] else True
                elif not any(q and q.get("yer_hali") == "yeni" for q in (a["senaryo"].get("cekilme"), a["senaryo"].get("yakin"))):
                    assert "yer son gün oluştu" in [q for q, _ in cumle.hatalar("Bu plan için bu yer son gün oluştu.", a)]
    assert n >= 2


def test_uyari_fiyati_senaryo_ve_elinde_varsa_aynidir(sayfalar):
    from kurum.bicim import f
    for a, _ in sayfalar:
        d = a["anlam"]["kilit"]["alt"]
        if d:
            assert f(d["fiyat"]) in kutu.elinde(a)[0] and f(d["fiyat"]) in dict(kutu.senaryolar(a))["Düşerse"]
