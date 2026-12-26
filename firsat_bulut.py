"""Fırsat alarmı: alım yerine gelen BIST 50 hisselerini senaryosuyla Telegram'a yazar. Bilgisayar kapalıyken GitHub'ın zamanlayıcısında çalışır (.github/workflows/firsat-alarmi.yml).

Yeni kural, fiyat ya da karar ÜRETMEZ: planlar Teknik'in planlarıdır (a["anlam"]["planlar"]), senaryolar hisse sayfasındaki üç cümledir (kurum/kutu.senaryolar). UZAK DUR denen hisseden haber gelmez.
Alım kuralı geçmiş sınavı GEÇEMEDİ (RAPOR_39, 44, 46): mesaj gözlemdir, AL demez; her mesajda yazar.

Üç olay: "yer"     gün içinde fiyat geri çekilme alım yerine geldi
         "kirilim" gün içinde fiyat kırılım fiyatının üstüne çıktı
         "geldi"   şart günlük kapanışla tamamlandı; giriş ertesi açılışta düşünülür
Gün içi haberde plan SON KAPANIŞIN planıdır (gün içinde oynamaz), senaryo şu anki fiyatla kurulur. Haber verilen hissede şart kapanışta gelmediyse akşam tek mesajla söylenir.
Durum dosyası yalnız hangi hissenin haber verildiğini tutar (piyasa bilgisi, kişisel değil).
"""
from __future__ import annotations

import json
import os
import sys
from datetime import date, datetime
from pathlib import Path

import alarm_bulut as AB
from kurum import an_dili, kutu, liste, yakin
from kurum.anlam import ORADA
from kurum.bicim import f

DURUM = Path(__file__).resolve().parent / "firsat_durum.json"                      # .gitignore; GitHub'da actions/cache saklar
ARA_GUN = 7                                                                        # aynı hissede aynı plan ve aynı olay bu kadar gün yeniden yazılmaz
EN_COK = 6                                                                         # bir günde en çok bu kadar hisse; kalanı tek satırda sayılır
EN_AZ_HISSE = 40                                                                   # bundan az hissenin verisi geldiyse o tur atlanır
BASLIK = {"yer": "alım yerine geldi", "kirilim": "kırılım fiyatını geçti", "geldi": "alım şartı kapanışla tamamlandı"}
UYARI = "Bu alım kuralı geçmiş sınavı geçemedi: bu bir gözlem, AL sinyali değil."


def olay(k: dict, mum: dict | None, c: dict, bugun: date) -> dict | None:
    """k: son kapanışın analizi, mum: bugünün bitmemiş mumu {High, Low, Close} ya da None (gün bitti), c: şu anki fiyatla analiz. En çok bir olay."""
    if not k["gecerli"] or not c["gecerli"] or k["karar"]["karar"] == "UZAK DUR" or c["karar"]["karar"] == "UZAK DUR":
        return None
    pl = k["anlam"]["planlar"]
    if mum is None:
        p = next((p for p in pl if p.get("calisti") or p.get("son_calisti")), None)
        return dict(tur="geldi", plan=p) if p and k["tarih"].date() == bugun else None      # tatilde ve hafta sonu eski kapanış yeniymiş gibi yazılmaz
    if not c["anlam"]["planlar"]:                                                   # şu anki fiyatla kazancı riskine değen yer kalmadı (BIMAS 25.12.2026: "alım yerine geldi" ile "alım yeri yok" aynı mesajdaydı)
        return None
    son, at = float(mum["Close"]), k["okuma"]["atr"]
    for p in sorted(pl, key=lambda q: abs(q["tetik"] / son - 1)):
        if son <= p["stop"] or p.get("calisti") or p.get("son_calisti"):              # şartı dünkü kapanışta tamamlanan plan dün akşam yazıldı
            continue
        if p["kod"] == "yukari":
            if son >= p["tetik"]:
                return dict(tur="kirilim", plan=p)
        elif float(mum["Low"]) <= p["tetik"] + ORADA * at and son <= p["giris_ust"]:      # değip hızla uzaklaşan fiyat artık alım yerinde değildir
            return dict(tur="yer", plan=p)
    return None


def _sade(m: str) -> str:
    return m.replace("**", "")


def mesaj(k: dict, c: dict, o: dict) -> str:
    """Telefonda okunacak düz metin."""
    p, t = o["plan"], o["tur"]
    q = next(z for z in yakin.planlar(k) if z["kod"] == p["kod"] and z["tetik"] == p["tetik"])
    bas = f"🎯 {k['sembol'].removesuffix('.IS')} {BASLIK[t]}"
    out = [bas, f"{f(c['fiyat'])} TL · {an_dili.ne_zaman(c)}", "", f"Plan ({p['ad'].lower()})"]
    if t == "geldi":
        out.append(f"Şart geldi. Giriş yalnız ertesi açılışta düşünülür; {f(q['ust'])} üstünde açılırsa girilmez.")
    else:
        out += [f"Beklenen şart: {yakin.sart({**q, 'orada': t == 'yer'})}", f"Şart gelirse ertesi açılışta en çok {f(q['ust'])}"]
    out.append(f"Stop {f(q['stop'])} · satış yarısı {f(q['h1'])}, kalanı {f(q['h2'])}")
    if t != "geldi" and c["karar"]["neden"] != yakin.YALNIZ_SART:
        out.append(f"Eksik: {c['karar']['neden']}")
    out += ["", "Senaryo"] + [f"• {ad}: {_sade(m)}" for ad, m in kutu.senaryolar(c)]
    return "\n".join(out + ["", *(["Gün bitmedi: şart ancak günlük kapanışla tamamlanır, şimdi alım değil."] if t != "geldi" else []), UYARI, yakin.TAVSIYE])


def aksam_mesaji(kodlar: list[str]) -> str:
    return f"Bugün haber verdiğim {', '.join(kodlar)} için şart kapanışta gelmedi: alım yok, beklemeye devam.\n{yakin.TAVSIYE}"


def durum_oku(yol: Path = DURUM) -> dict:
    try:
        d = json.loads(Path(yol).read_text(encoding="utf-8"))
        return d if isinstance(d.get("haber"), dict) else {"haber": {}}
    except (OSError, ValueError, AttributeError):
        return {"haber": {}}


def sec(bulunan: list[tuple[dict, dict, dict]], d: dict, bugun: date) -> tuple[list[tuple[dict, dict, dict]], int]:
    """(gidecekler, sınıra takılan adet). Şartı gelen önce, sonra yalnız fiyatı beklenen, sonra başka eksiği de olan."""
    gun = {k: date.fromisoformat(v) for k, v in d["haber"].items()}
    yeni = [q for q in bulunan if (bugun - gun.get(_anahtar(q[0], q[2]), date.min)).days >= ARA_GUN]
    yeni.sort(key=lambda q: (q[2]["tur"] != "geldi", q[1]["karar"]["neden"] != yakin.YALNIZ_SART, abs(q[2]["plan"]["uzaklik"]), q[0]["sembol"]))
    hak = max(0, EN_COK - len({k.split("|")[0] for k, v in gun.items() if v == bugun}))
    gelen = [q for q in yeni if q[2]["tur"] == "geldi"]                             # şartı tamamlanan sınıra takılmaz: günün asıl haberi odur
    kalan = [q for q in yeni if q[2]["tur"] != "geldi"]
    return gelen + kalan[:hak], len(kalan[hak:])


def _anahtar(k: dict, o: dict) -> str:
    return f"{k['sembol']}|{o['plan']['kod']}|{o['tur']}"


def tur(t: dict, d: dict, gonder, bugun: date) -> dict:
    """Tek tur. t: liste.topla(True). Mesaj gitmeden kayda geçmez. Dönüş: sayılar."""
    bulunan, gunler = [], []
    for s, h in t["fiyat"].items():
        k = liste.coz(t, s)
        gunler += [k["tarih"].date()] if k["gecerli"] else []
        acik = s in t["anlar"]
        c = liste.coz(t, s, True) if acik else k
        o = olay(k, h.iloc[-1] if acik else None, c, bugun)
        if o:
            bulunan.append((k, c, o))
    gidecek, fazla = sec(bulunan, d, bugun)
    n = 0
    for k, c, o in gidecek:
        gonder(mesaj(k, c, o))
        d["haber"][_anahtar(k, o)] = str(bugun)
        n += 1
    if fazla and d.get("fazla") != str(bugun):
        gonder(f"Bugün {fazla} hisse daha alım yerine yakın. Hepsi uygulamada: Bugün sayfası.\n{yakin.TAVSIYE}")
        d["fazla"] = str(bugun)
    if not t["anlar"] and gunler and max(gunler) == bugun and d.get("aksam") != str(bugun):      # motorun son KAPANMIŞ günü bugün: seans bitti
        geldi = {k["sembol"] for k, _, o in bulunan if o["tur"] == "geldi"}
        bos = sorted({a.split("|")[0] for a, v in d["haber"].items() if v == str(bugun) and not a.endswith("|geldi")} - geldi)
        if bos:
            gonder(aksam_mesaji([s.removesuffix(".IS") for s in bos]))
        d["aksam"] = str(bugun)
    d["haber"] = {a: v for a, v in d["haber"].items() if (bugun - date.fromisoformat(v)).days <= 30}
    return dict(hisse=len(t["fiyat"]), bulunan=len(bulunan), giden=n)


def main() -> int:
    a, s = os.environ.get("TELEGRAM_ANAHTAR", "").strip(), os.environ.get("TELEGRAM_SOHBET", "").strip()
    dene = "--dene" in sys.argv                                                    # bilgisayarda: göndermeden ekrana yazar, kayda geçmez
    if not dene and (not a or not s):
        print("Alarm kurulmamis: TELEGRAM_ANAHTAR ve TELEGRAM_SOHBET yok (ALARM_KURULUM.md).")
        return 0
    d = durum_oku()
    try:
        t = liste.topla(True)
        if len(t["fiyat"]) < EN_AZ_HISSE:
            print("Veri eksik geldi, tur atlandi:", len(t["fiyat"]))
            return 1
        gonder = (lambda m: print(m, "\n" + "-" * 40)) if dene else AB.Telegram(a, s).gonder
        r = tur(t, d, gonder, datetime.now(AB.TR).date())
    except AB.Hata as ex:
        print("Hata:", ex)
        return 1
    except Exception as ex:                                                        # günlük herkese açık: ayrıntı yazılmaz
        print("Hata:", type(ex).__name__)
        return 1
    finally:
        if not dene:
            DURUM.write_text(json.dumps(d), encoding="utf-8")                      # yarıda kesilse de giden mesaj ikinci kez gitmesin
    print(f"Tamam. {r['hisse']} hisse, {r['bulunan']} olay, {r['giden']} mesaj.")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
