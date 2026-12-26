"""Bilgisayarsız fiyat alarmı (alarm_bulut.py). Ağsız: sahte Telegram ve sahte fiyat."""
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest

import alarm_bulut as A

KOK = Path(__file__).resolve().parents[1]
AN = datetime(2026, 12, 28, 9, 0, tzinfo=timezone.utc)
SAHIP, ANAHTAR = "4242", "123456789:" + "A" * 35


def mum(deger, bas=AN - timedelta(minutes=15)):
    """[(en düşük, en yüksek)] -> 5 dakikalık mumlar; ilk üçü alarmdan öncedir."""
    i = pd.date_range(bas, periods=len(deger), freq="5min")
    return pd.DataFrame({"Low": [a for a, _ in deger], "High": [b for _, b in deger], "Close": [(a + b) / 2 for a, b in deger]}, index=i)


class Sahte:
    """Telegram'ın kullandığımız kısmı: sabit mesaj, gelen kutusu, onay."""
    def __init__(self):
        self.gelen, self.giden, self.mesaj, self.sabit, self.no, self.bozuk = [], [], {}, [], 100, None

    def yaz(self, metin, sohbet=SAHIP, an=AN, **ek):
        self.no += 1
        self.gelen.append(dict(update_id=self.no, message=dict(message_id=self.no, chat=dict(id=int(sohbet)), text=metin, date=int(an.timestamp()), **ek)))

    def __call__(self, y, anahtar, v):
        assert anahtar == ANAHTAR
        if y == self.bozuk:
            return False, "HTTP 500"
        if y == "getChat":
            m = max(self.sabit, default=None)
            return True, dict(id=1, **({"pinned_message": self.mesaj[m]} if m else {}))
        if y == "getUpdates":
            if "offset" in v:
                self.gelen = [q for q in self.gelen if q["update_id"] >= v["offset"]]
            return True, list(self.gelen)
        assert str(v["chat_id"]) == SAHIP
        if y == "sendMessage":
            self.no += 1
            self.mesaj[self.no] = dict(message_id=self.no, text=v["text"], **{"from": dict(is_bot=True)})
            self.giden.append(v["text"])
            return True, self.mesaj[self.no]
        if y == "pinChatMessage":
            self.sabit.append(v["message_id"])
        elif y == "unpinChatMessage":
            self.sabit.remove(v["message_id"])
        elif y == "editMessageText":
            assert self.mesaj[v["message_id"]]["text"] != v["text"], "Telegram aynı metni reddeder"
            self.mesaj[v["message_id"]]["text"] = v["text"]
        else:
            raise AssertionError(y)
        return True, True

    def liste(self):
        return A.liste_oku(self.mesaj[max(self.sabit)]["text"])


def tur(t, fiyat):
    t.giden.clear()
    return A.calis(A.Telegram(ANAHTAR, SAHIP, t), lambda s: fiyat.get(s))


DUZ = mum([(336, 338)] * 6)


def test_kur_bekle_haber_ver_listeden_dus():
    t = Sahte()
    t.yaz("THYAO 350")
    r = tur(t, {"THYAO.IS": DUZ})
    assert r == dict(mesaj=1, alarm=1, haber=0, verisiz=0) and "Kuruldu: THYAO 350 üstüne çıkarsa" in t.giden[-1] and not t.gelen
    assert [(a["sembol"], a["yon"], a["hedef"], a["an"]) for a in t.liste()] == [("THYAO.IS", 1, 350.0, AN)]
    assert tur(t, {"THYAO.IS": DUZ})["haber"] == 0 and not t.giden                       # değişen bir şey yoksa mesaj da yok
    assert tur(t, {"THYAO.IS": mum([(336, 338)] * 4 + [(340, 350)] + [(336, 338)])})["haber"] == 1      # değip geri dönse de yakalanır
    assert t.giden[-1].startswith("🔔 THYAO 350 üstüne çıktı") and "yatırım tavsiyesi değildir" in t.giden[-1] and t.liste() == []
    assert tur(t, {"THYAO.IS": mum([(350, 360)] * 6)})["haber"] == 0                     # aynı alarm ikinci kez gitmez


def test_kurulmadan_onceki_hareket_alarm_degildir():
    a = dict(sembol="X", yon=1, hedef=350.0, an=AN)
    assert A.degdi(a, mum([(340, 355)] * 3 + [(336, 338)] * 3)) is None and A.degdi(a, mum([(336, 338)] * 3 + [(340, 350)])) == 350
    b = dict(a, yon=-1, hedef=300.0)
    assert A.degdi(b, mum([(290, 310)] * 3 + [(301, 310)])) is None and A.degdi(b, mum([(336, 338)] * 3 + [(299, 310)])) == 299
    assert A.degdi(a, mum([(400, 410)] * 3)) is None                                     # kurulduktan sonra mum yok: borsa kapalı


def test_baskasinin_mesaji_okunmaz_cevaplanmaz():
    t = Sahte()
    t.yaz("THYAO 350", sohbet="999")
    assert tur(t, {"THYAO.IS": DUZ})["mesaj"] == 0 and not t.giden and not t.sabit and not t.gelen


def test_komutlar():
    f = {"THYAO.IS": DUZ, "GC=F": mum([(4000, 4000)] * 6), "USDTRY=X": mum([(50, 50)] * 6), "SILVR.IS": mum([(20, 20)] * 6)}
    fy = lambda s: A.mumlar(s, f.get)
    l, c = A.isle("gram altın 7.000", AN, [], fy)
    assert l[0]["sembol"] == "GRAM-ALTIN" and l[0]["hedef"] == 7000 and l[0]["yon"] == 1 and "6.430,14" in c
    l, c = A.isle("alarm THYAO 300,50 tl", AN, l, fy)
    assert l[1]["hedef"] == 300.5 and l[1]["yon"] == -1 and "altına inerse" in c
    assert A.isle("THYAO 300,5", AN, l, fy)[0] == l and "zaten kurulu" in A.isle("THYAO 300,5", AN, l, fy)[1]
    assert "1. " in A.isle("Liste", AN, l, fy)[1] and "2. THYAO" in A.isle("liste", AN, l, fy)[1]
    assert A.isle("sil 1", AN, l, fy)[0] == l[1:] and A.isle("SİL hepsi", AN, l, fy)[0] == [] and A.isle("sil 9", AN, l, fy)[0] == l and A.isle("sil", AN, l, fy)[0] == l
    assert A.isle("SILVR 25", AN, l, fy)[0][-1]["sembol"] == "SILVR.IS"                   # "sil" ile başlayan hisse silme komutu değildir
    for m in ("", "/start", "selam nasılsın", "THYAO", "THYAO 0", "THYAO 337", "YOKBU 12", "350", "😀"):
        assert A.isle(m, AN, l, fy)[0] == l and A.isle(m, AN, l, fy)[1], m
    assert "çok uzak" in A.isle("THYAO 3500", AN, [], fy)[1]
    dolu = [dict(sembol="THYAO.IS", yon=1, hedef=400.0 + i, an=AN) for i in range(A.EN_COK)]
    assert A.isle("THYAO 350", AN, dolu, fy)[0] == dolu


@pytest.mark.parametrize("m,simdi,b", [("350", 337, 350), ("350,50", 337, 350.5), ("1.234,50", 1200, 1234.5), ("1,234.50", 1200, 1234.5), ("6.500", 6000, 6500), ("1.250", 1.17, 1.25), ("45.000", 49000, 45000), ("0,00001", 9e-6, 1e-5), ("1.2.3", 5, None), ("abc", 5, None), ("0", 5, None)])
def test_fiyat_okuma(m, simdi, b):
    assert A.oku_fiyat(m, simdi) == b


def test_liste_yazilip_aynen_okunur_bozuk_liste_silinmez():
    l = [dict(sembol=s, yon=y, hedef=h, an=AN) for s, y, h in (("THYAO.IS", 1, 1350.5), ("GRAM-ALTIN", -1, 6000.0), ("EURUSD=X", 1, 1.25), ("SHIB-USD", -1, 7.2e-6), ("BTC-USD", 1, 100000.0))]
    assert A.liste_oku(A.liste_yaz(l)) == l and A.liste_oku(A.liste_yaz([])) == []
    with pytest.raises(A.Hata):
        A.liste_oku(A.liste_yaz(l).replace("≥", ">"))
    assert len(A.liste_yaz([dict(sembol="GRAM-GUMUS", yon=1, hedef=123456.78, an=AN)] * A.EN_COK)) < 4096      # Telegram mesaj sınırı


def test_araya_sabitlenen_mesaj_listeyi_kaybettirmez():
    t = Sahte()
    t.yaz("THYAO 350")
    tur(t, {"THYAO.IS": DUZ})
    t.no += 1
    t.mesaj[t.no] = dict(message_id=t.no, text="not", **{"from": dict(is_bot=False)})
    t.sabit.append(t.no)
    assert tur(t, {"THYAO.IS": DUZ})["alarm"] == 1 and len(t.sabit) == 1


def test_kayit_basarisizsa_mesaj_onaylanmaz_ve_fiyat_gelmezse_alarm_durur():
    t = Sahte()
    t.yaz("THYAO 350")
    t.bozuk = "pinChatMessage"
    with pytest.raises(A.Hata):
        tur(t, {"THYAO.IS": DUZ})
    assert len(t.gelen) == 1                                                             # sonraki turda yeniden okunur
    t.bozuk = None
    tur(t, {"THYAO.IS": DUZ})
    assert tur(t, {}) == dict(mesaj=0, alarm=1, haber=0, verisiz=1) and len(t.liste()) == 1


def test_gunluge_kisisel_bilgi_yazilmaz(monkeypatch, capsys):
    t = Sahte()
    t.yaz("THYAO 350")
    monkeypatch.setenv("TELEGRAM_ANAHTAR", ANAHTAR)
    monkeypatch.setenv("TELEGRAM_SOHBET", SAHIP)
    asil = A.Telegram
    monkeypatch.setattr(A, "Telegram", lambda a, s: asil(a, s, t))
    monkeypatch.setattr(A, "_yahoo", lambda s: DUZ)
    assert A.main() == 0
    t.yaz("THYAO 360")
    t.bozuk = "getChat"
    assert A.main() == 1
    c = capsys.readouterr()
    assert not re.search(r"THYAO|350|360|4242|123456789|AAAA", c.out + c.err) and "HTTP 500" in c.out
    monkeypatch.delenv("TELEGRAM_ANAHTAR")
    assert A.main() == 0 and "kurulmamis" in capsys.readouterr().out


def test_is_akisi_gizli_bilgi_icermez_ve_yalniz_okur():
    m = (KOK / ".github" / "workflows" / "fiyat-alarmi.yml").read_text(encoding="utf-8")
    assert "contents: read" in m and "write" not in m and "secrets.TELEGRAM_ANAHTAR" in m and 'cron: "3-58/5 * * * *"' in m
    assert "pull_request" not in m and not re.search(r"\d{6,}:[A-Za-z0-9_-]{30,}", m)
