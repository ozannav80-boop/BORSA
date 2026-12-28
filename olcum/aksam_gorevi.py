"""Akşam defterinin güvenilir çalıştırıcısı (Görev Zamanlayıcı bunu çağırır; kurulum: olcum/gorev_kur.ps1).

Neden: 15.12.2026 19:00'daki çalışma `^C` ile kesildi (görev sonucu 0xC000013A = Ctrl+C / konsol penceresi kapatıldı).
Görev eskiden cmd.exe ile masaüstünde bir konsol penceresi açıyordu; Python daha modülleri yüklerken (ilk 4 saniye)
pencere kapandı ya da Ctrl+C aldı ve o akşam hiçbir şey yazılmadı, kendiliğinden yeniden de denenmedi.

Şimdi:
  - pythonw.exe ile pencere açmadan çalışır (kapatılacak / Ctrl+C alacak konsol yok); çıktı olcum/gunluk_defter.log'a.
  - "Hedef akşam" = en son geçmiş iş günü 19:00'ı. O akşam başarıyla tamamlandıysa hemen çıkar (aynı akşam iki kez
    çalışmaz). Tamamlanmadıysa (yarıda kaldı, bilgisayar kapalıydı, internet yoktu) görev her saat ve oturum açılışında
    yeniden dener. Defterler zaten "aynı sembol + aynı veri günü bir kez" yazar; yarıda kalan çalışma tekrarlanınca
    eksikler tamamlanır, var olanlar ikinci kez yazılmaz. Kaçan ay sonu sıralama kaydı da tamamlanır
    (gunluk_defter.eksik_ay_sonlari).
  - Başarı: sembollerin en az %90'ı işlendi, sıralama hesaplandı ve BIST 50 tarayıcı adımı bitti.
  - Durum olcum/sonuclar/aksam_durum.json'a yazılır (yalnızca tarih/saat ve sayılar). Panel buna bakıp akşam defteri
    geride kaldıysa "son kayıt: tarih" uyarısı gösterir (aksam_uyarisi).
  - Başarılı çalışmadan sonra Telegram bildirim adımı (bildirim.py): olaylar bildirim_defteri.csv'ye yazılır, gerçek
    gönderim telegram_ayar.json'da açılmadıkça yapılmaz.
  - Otomatik gönderim (GitHub) varsayılan KAPALI. Açılırsa yalnızca GONDERILECEK listesindeki, kişisel veri içermeyen
    dosyalar gönderilir; yerelde gönderilmemiş başka commit varsa ya da depo geride ise hiç göndermez.

Kullanım:
  python -m olcum.aksam_gorevi                  hedef akşam tamamlanmadıysa çalıştır (görev bunu çağırır)
  python -m olcum.aksam_gorevi --zorla          tamamlanmış olsa da yeniden çalıştır (defterler yine çift yazmaz)
  python -m olcum.aksam_gorevi --durum          durum ve paneldeki uyarı
  python -m olcum.aksam_gorevi --gonder-dene    gönderilecek dosyaları ve engelleri göster (hiçbir şey göndermez)
  python -m olcum.aksam_gorevi --gonder         bir kez elle gönder
  python -m olcum.aksam_gorevi --otomatik-gonder ac|kapat
"""
import json
import os
import subprocess
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
LOG = KOK / "olcum" / "gunluk_defter.log"
DURUM = KOK / "olcum" / "sonuclar" / "aksam_durum.json"
KILIT = KOK / "olcum" / "aksam.kilit"
AYAR = KOK / "aksam_ayar.json"                 # yerel ayar (gitignore): {"otomatik_gonder": false}
SAAT = 19                                      # görev saati (BIST kapanışından sonra)
UYARI_PAYI = timedelta(hours=3)                # 19:00'dan sonra 3 saat yeniden deneme payı; sonra panel uyarır
KILIT_OMRU = timedelta(minutes=90)             # daha eski kilit, kesilmiş bir çalışmadan kalmıştır
BASARI_ORANI = 0.90
AG_BEKLE = 300                                 # bilgisayar yeni açıldıysa internet için en çok bu kadar saniye beklenir

# Siteye gereken, kişisel veri içermeyen dosyalar. Portföy, takip, işlem ve diğer canlı defterler burada YOK.
GONDERILECEK = ("siralama_defteri.csv", "olcum/sonuclar/siralama.json", "olcum/sonuclar/aksam_durum.json",
                "olcum/sonuclar/tarama_ozeti.json", "olcum/sonuclar/al_listesi.json",
                "olcum/sonuclar/motor_kararlari.json", "olcum/sonuclar/kurum_liste.json",
                # Şirketler sayfası ve Temel (26.12.2026, kullanıcı onayı); alanlarını bilanco/denetim.py sınar
                "olcum/sonuclar/temel_evren.json", "olcum/sonuclar/temel_evren_abd.json", "olcum/sonuclar/temel_sektor.json",
                "olcum/sonuclar/temel_tablo.json", "olcum/sonuclar/tufe.json",
                "olcum/sonuclar/banka_oran.json", "olcum/sonuclar/holding_nad.json", "olcum/sonuclar/takvim.json",
                # Çeyrek başında değişir. Site listeleri buna göre denetler: gitmezse yeni giren hisse yüzünden bütün akşam listesi reddedilir (28.12.2026)
                "bist50.json")
# Bu adlar hiçbir koşulda gönderilmez (ikinci kilit; .gitignore'daki kişisel kayıtlar).
ASLA = ("portfoy", "takip", "favori", "islem_gunlugu", "sanal_islemler", "gercek_islemler", "analist_cagrilari",
        "trader_ayar", "tahmin_defteri", "secret", "token", ".env", "aksam_ayar", "telegram", "bildirim")
SIRALAMA_KOLON = {"veri_gunu", "sira", "sembol", "puan", "fiyat", "kayit"}
DURUM_ANAHTAR = {"slot", "son_basari", "veri_gunu", "ay_sonu", "son_deneme", "son_hata", "son_hata_zaman", "deneme",
                 "islenen", "toplam"}


def istanbul_simdi():
    return (datetime.now(timezone.utc) + timedelta(hours=3)).replace(tzinfo=None)


def _z(t):
    return f"{t:%Y-%m-%d %H:%M}"


def hedef_slot(simdi):
    """En son geçmiş iş günü (Pzt–Cum) 19:00'ı. Hafta sonu ve Pazartesi 19:00 öncesi → Cuma 19:00."""
    t = simdi.replace(hour=SAAT, minute=0, second=0, microsecond=0)
    if simdi < t:
        t -= timedelta(days=1)
    while t.weekday() >= 5:
        t -= timedelta(days=1)
    return t


def durum_oku(dosya=DURUM):
    try:
        return json.loads(Path(dosya).read_text(encoding="utf-8"))
    except Exception:
        return None


def durum_yaz(d, dosya=DURUM):
    dosya = Path(dosya)
    dosya.parent.mkdir(parents=True, exist_ok=True)
    d = {k: v for k, v in d.items() if k in DURUM_ANAHTAR}
    gecici = dosya.with_suffix(".tmp")
    gecici.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(gecici, dosya)


def tamamlandi_mi(durum, slot):
    return bool(durum and durum.get("slot") and durum["slot"] >= _z(slot))


def basari_mi(ozet):
    """(başarılı mı, neden)."""
    if not isinstance(ozet, dict):
        return False, "akşam defteri özet döndürmedi"
    toplam = ozet.get("toplam") or 0
    islenen = toplam - len(ozet.get("veri_yok") or [])
    if not toplam or islenen < BASARI_ORANI * toplam:
        return False, f"veri alınamadı: {islenen}/{toplam} sembol işlendi (internet / Yahoo?)"
    if not ozet.get("son_gun"):
        return False, "sıralama hesaplanamadı"
    if not ozet.get("tarayici"):
        return False, "BIST 50 tarayıcı adımı tamamlanmadı"
    return True, ""


def _tarih(s):
    try:
        return datetime.strptime(s, "%Y-%m-%d %H:%M")
    except Exception:
        return None


def aksam_uyarisi(simdi=None, durum=None, dosya=DURUM):
    """Panel için: akşam defteri geride kaldıysa tek satır uyarı, değilse None.
    Hedef akşamın 19:00'ından 3 saat sonra hâlâ başarılı çalışma yoksa uyarır. Durum dosyası hiç yoksa (ilk kurulum,
    dosya henüz siteye gönderilmedi) sessiz kalır."""
    simdi = simdi or istanbul_simdi()
    durum = durum if durum is not None else durum_oku(dosya)
    if not durum:
        return None
    beklenen = hedef_slot(simdi - UYARI_PAYI)
    if tamamlandi_mi(durum, beklenen):
        return None
    vg = durum.get("veri_gunu")
    sb = _tarih(durum.get("son_basari") or "")
    metin = "Akşam defteri güncel değil · son kayıt: " + (
        f"{date.fromisoformat(vg):%d.%m.%Y}" if vg else "yok") + (f" (çalışma {sb:%d.%m.%Y %H:%M})" if sb else "")
    hz = _tarih(durum.get("son_hata_zaman") or "")
    if durum.get("son_hata") and hz and (sb is None or hz > sb):
        metin += f". Son deneme {hz:%d.%m %H:%M}: {durum['son_hata']}"
    return metin + "."


def bist50_hatirlatma(bugun=None, dosya=KOK / "bist50.json"):
    """BIST 50 listesinin geçerlilik süresi dolduysa tek satır hatırlatma (Ocak başında yenilenir)."""
    bugun = bugun or istanbul_simdi().date()
    try:
        son = date.fromisoformat(json.loads(Path(dosya).read_text(encoding="utf-8"))["gecerlilik_son"])
    except Exception:
        return None
    if bugun <= son:
        return None
    return (f"BIST 50 listesinin süresi {son:%d.%m.%Y}'de doldu; yeni çeyreğin listesini indir: "
            "python -m tarayici --liste")


# ---------------------------------------------------------------- kilit
def kilit_al(dosya=KILIT, simdi=None):
    """Aynı anda iki çalışma olmasın. Dönüş: True alındı, False başka çalışma sürüyor."""
    dosya = Path(dosya)
    simdi = simdi or istanbul_simdi()
    for _ in range(2):
        try:
            fd = os.open(dosya, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, f"{os.getpid()} {_z(simdi)}".encode())
            os.close(fd)
            return True
        except FileExistsError:
            try:
                bas = _tarih(dosya.read_text().split(" ", 1)[1].strip())
            except Exception:
                bas = None
            if bas is not None and simdi - bas < KILIT_OMRU:
                return False
            try:
                dosya.unlink()          # kesilmiş eski çalışmadan kalan kilit
            except FileNotFoundError:
                pass
    return False


def kilit_birak(dosya=KILIT):
    try:
        Path(dosya).unlink()
    except FileNotFoundError:
        pass


# ---------------------------------------------------------------- çalıştır
def ag_bekle(sure=AG_BEKLE, ara=10, dene=None, uyu=time.sleep):
    """Fiyat kaynağına ulaşılana kadar en çok `sure` saniye bekler. Bilgisayar yeni açıldığında görev internetten önce başlıyordu
    (28.12.2026 19.20: bütün fiyatlar boş geldi, iki deneme de çöktü). Dönüş: bağlantı var mı."""
    def _dene():
        import socket
        try:
            socket.create_connection(("query1.finance.yahoo.com", 443), timeout=5).close()
            return True
        except OSError:
            return False
    for i in range(int(sure // ara) + 1):
        if (dene or _dene)():
            return True
        if i < int(sure // ara):
            uyu(ara)
    return False


def _defter_main():
    if not ag_bekle():
        raise ConnectionError("internet yok, fiyat kaynağına ulaşılamadı")
    import tarayici
    m = tarayici.liste_tazele(istanbul_simdi().date())            # çeyrek başında yeni BIST 50; taramadan önce ki bütün adımlar aynı listeyi okusun
    if m:
        print(m)
    from olcum import gunluk_defter
    return gunluk_defter.main()


def _bildirim(ozet, yazdir=print):
    """Telegram bildirim adımı (bildirim.py). Taraması olmayan özette (testler) hiçbir şey yapmaz. Gerçek gönderim
    telegram_ayar.json'da açılmadıkça yapılmaz; olaylar yine bildirim_defteri.csv'ye yazılır."""
    if not isinstance(ozet, dict) or not ozet.get("tarama"):
        return None
    import bildirim
    try:                                      # "Şarta en yakın hisseler" tablosu (kurum/yakin.py); olay adımından bağımsız
        bildirim.tablo_adimi(ozet.get("son_gun"), yazdir)
    except Exception as ex:
        yazdir(f"Telegram tablosu atlandı ({type(ex).__name__}).")
    return bildirim.aksam_adimi(ozet["tarama"], yazdir=yazdir)


def calistir(simdi=None, zorla=False, defter_main=_defter_main, durum_dosya=DURUM, kilit=KILIT, gonder_fn=None,
             otomatik=None, yazdir=print, bildirim_fn=_bildirim):
    """Dönüş: 'zaten' | 'kilitli' | 'basarili' | 'hata'."""
    simdi = simdi or istanbul_simdi()
    slot = hedef_slot(simdi)
    durum = durum_oku(durum_dosya) or {}
    if not zorla and tamamlandi_mi(durum, slot):
        return "zaten"
    if not kilit_al(kilit, simdi):
        yazdir("Başka bir akşam defteri çalışması sürüyor; çıkılıyor.")
        return "kilitli"
    try:
        yazdir(f"===== {_z(istanbul_simdi())} akşam defteri (hedef akşam {slot:%d.%m.%Y %H:%M}"
               + (", zorla" if zorla else "") + f", deneme {int(durum.get('deneme') or 0) + 1})")
        durum["son_deneme"] = _z(istanbul_simdi())
        ozet, neden = None, ""
        try:
            ozet = defter_main()
            ok, neden = basari_mi(ozet)
        except Exception as ex:
            ok, neden = False, str(ex) if isinstance(ex, ConnectionError) and "internet yok" in str(ex) else f"{type(ex).__name__}: {ex}"[:200]
        except BaseException as ex:         # Ctrl+C / kapatma: kayda geçir; görev sonraki saatte yeniden dener
            durum.update(son_hata=f"kesildi ({type(ex).__name__})", son_hata_zaman=_z(istanbul_simdi()),
                         deneme=int(durum.get("deneme") or 0) + 1)
            durum_yaz(durum, durum_dosya)
            raise
        if ok:
            durum.update(slot=_z(slot), son_basari=_z(istanbul_simdi()), veri_gunu=ozet["son_gun"],
                         ay_sonu=[g for g, _ in ozet.get("ay_sonu") or []] or durum.get("ay_sonu"),
                         islenen=ozet["toplam"] - len(ozet["veri_yok"]), toplam=ozet["toplam"],
                         son_hata=None, son_hata_zaman=None, deneme=0)
            durum_yaz(durum, durum_dosya)
            yazdir(f"Akşam defteri tamamlandı: veri günü {ozet['son_gun']}.")
        else:
            durum.update(son_hata=neden, son_hata_zaman=_z(istanbul_simdi()), deneme=int(durum.get("deneme") or 0) + 1)
            durum_yaz(durum, durum_dosya)
            yazdir(f"Akşam defteri TAMAMLANMADI: {neden}. Görev bir saat sonra yeniden dener.")
            return "hata"
        try:     # bildirim hatası akşam defterini başarısız saymaz; hata metni yazılmaz (anahtar sızmasın)
            bildirim_fn(ozet, yazdir)
        except Exception as ex:
            yazdir(f"Bildirim adımı atlandı ({type(ex).__name__}).")
        h = bist50_hatirlatma(simdi.date())
        if h:
            yazdir("Hatırlatma: " + h)
        if otomatik is None:
            otomatik = otomatik_gonder_acik()
        if otomatik:
            g_ok, mesaj = (gonder_fn or gonder)(mesaj=f"Akşam defteri {date.fromisoformat(ozet['son_gun']):%d.%m.%Y} (otomatik)")
            yazdir(("Gönderildi: " if g_ok else "Gönderilmedi: ") + mesaj)
        return "basarili"
    finally:
        kilit_birak(kilit)


# ---------------------------------------------------------------- GitHub'a gönderme
def otomatik_gonder_acik(dosya=AYAR):
    try:
        return bool(json.loads(Path(dosya).read_text(encoding="utf-8")).get("otomatik_gonder"))
    except Exception:
        return False


def otomatik_gonder_ayarla(acik, dosya=AYAR):
    Path(dosya).write_text(json.dumps({"otomatik_gonder": bool(acik)}, indent=1), encoding="utf-8")


def _git(args, kok=KOK, zaman=120):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
    r = subprocess.run(["git", *args], cwd=kok, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=zaman, env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return r.returncode, (r.stdout or "").rstrip(), (r.stderr or "").strip()   # baştaki boşluk porcelain'de anlamlı


def kisisel_veri_denetimi(kok=KOK, dosyalar=GONDERILECEK):
    """Gönderilecek dosyalarda kişisel veri olmadığını denetler. Dönüş: sorun listesi (boşsa temiz)."""
    import csv
    sorun = []
    for d in dosyalar:
        if any(a in d.lower() for a in ASLA):
            sorun.append(f"{d}: yasak ad")
    f = Path(kok) / "siralama_defteri.csv"
    if f.exists():
        with open(f, encoding="utf-8-sig", newline="") as fh:
            kolon = set(next(csv.reader(fh), []))
        if not kolon <= SIRALAMA_KOLON:
            sorun.append(f"siralama_defteri.csv: beklenmeyen kolon {sorted(kolon - SIRALAMA_KOLON)}")
    f = Path(kok) / "olcum" / "sonuclar" / "aksam_durum.json"
    if f.exists():
        try:
            fazla = set(json.loads(f.read_text(encoding="utf-8"))) - DURUM_ANAHTAR
        except Exception:
            fazla = {"okunamadı"}
        if fazla:
            sorun.append(f"aksam_durum.json: beklenmeyen alan {sorted(fazla)}")
    f = Path(kok) / "olcum" / "sonuclar" / "tarama_ozeti.json"
    if f.exists():                       # Bugün sayfasının özeti: yalnız tarih, ışık, sayılar ve BIST 50 hisseleri
        import bugun
        try:
            oz = json.loads(f.read_text(encoding="utf-8"))
            ic = bugun.denetle(oz)
        except Exception:
            ic = ["okunamadı"]
        sorun += [f"tarama_ozeti.json: {s}" for s in ic]
    f = Path(kok) / "olcum" / "sonuclar" / "al_listesi.json"
    if f.exists():                       # AL listesi: yalnız piyasa verisi ve BIST 50 hisseleri
        import al_sinyali
        try:
            ic = al_sinyali.denetle(json.loads(f.read_text(encoding="utf-8")))
        except Exception:
            ic = ["okunamadı"]
        sorun += [f"al_listesi.json: {s}" for s in ic]
    f = Path(kok) / "olcum" / "sonuclar" / "motor_kararlari.json"
    if f.exists():                       # BIST 50 kararları: yalnız piyasa verisi ve BIST 50 hisseleri
        import motor_liste
        try:
            ic = motor_liste.denetle(json.loads(f.read_text(encoding="utf-8")))
        except Exception:
            ic = ["okunamadı"]
        sorun += [f"motor_kararlari.json: {s}" for s in ic]
    f = Path(kok) / "olcum" / "sonuclar" / "kurum_liste.json"
    if f.exists():                       # Bugün sayfasındaki Teknik listesi: yalnız piyasa verisi ve BIST 50 hisseleri
        from kurum import liste
        try:
            ic = liste.denetle(json.loads(f.read_text(encoding="utf-8")))
        except Exception:
            ic = ["okunamadı"]
        sorun += [f"kurum_liste.json: {s}" for s in ic]
    f = Path(kok) / "bist50.json"
    if f.exists():
        import tarayici
        try:
            ic = tarayici.liste_denetle(json.loads(f.read_text(encoding="utf-8")))
        except Exception:
            ic = ["okunamadı"]
        sorun += [f"bist50.json: {s}" for s in ic]
    from bilanco import denetim              # Şirketler sayfası: yalnız bilanço, fiyat, sektör ve TÜFE
    for ad in denetim.DOSYALAR:
        f = Path(kok) / "olcum" / "sonuclar" / ad
        if f.exists():
            sorun += [f"{ad}: {s}" for s in denetim.dosya_denetle(f)]
    return sorun


def gonder(kok=KOK, dosyalar=GONDERILECEK, mesaj="Akşam defteri (otomatik)", git=None, dene=False, uzak="origin",
           dal="main"):
    """Yalnızca `dosyalar`ı commit edip gönderir. Dönüş: (gönderildi mi, açıklama).
    Göndermez: dal main değilse, uzak depo alınamazsa, yerelde gönderilmemiş başka commit varsa ya da depo geride ise,
    kişisel veri denetimi geçmezse, commit'e listede olmayan dosya girerse. dene=True: yalnızca denetler."""
    git = git or (lambda a: _git(a, kok))
    k, cikti, _ = git(["rev-parse", "--abbrev-ref", "HEAD"])
    if k or cikti != dal:
        return False, f"dal '{cikti}', {dal} değil"
    sorun = kisisel_veri_denetimi(kok, dosyalar)
    if sorun:
        return False, "kişisel veri denetimi: " + "; ".join(sorun)
    k, _, hata = git(["fetch", "--quiet", uzak, dal])
    if k:
        return False, f"uzak depo alınamadı ({hata[:120]})"
    k, cikti, _ = git(["rev-list", "--left-right", "--count", f"{uzak}/{dal}...HEAD"])
    try:
        geride, ileride = (int(x) for x in cikti.split())
    except Exception:
        return False, f"commit sayısı okunamadı ({cikti})"
    if ileride:
        # yalnızca daha önce gönderilemeyen kendi defter commit'lerimiz bekliyorsa onlar da gider; kod commit'i asla
        k, cikti, _ = git(["log", "--format=", "--name-only", f"{uzak}/{dal}..HEAD"])
        bekleyen = {x for x in cikti.splitlines() if x.strip()}
        if k or not bekleyen or bekleyen - set(dosyalar):
            return False, (f"yerelde gönderilmemiş {ileride} commit var; önce onları kendin gönder "
                           "(otomatik gönderim kod göndermez)")
    if geride:
        return False, f"yerel depo {geride} commit geride; önce git pull"
    var = [d for d in dosyalar if (Path(kok) / d).exists()]
    k, degisen, _ = git(["status", "--porcelain", "--", *var])
    if not degisen and not ileride:
        return False, "gönderilecek değişiklik yok"
    if dene:
        return True, "gönderilecek: " + (", ".join(sorted({x[3:] for x in degisen.splitlines()})) or
                                          f"bekleyen {ileride} defter commit'i")
    giren = set()
    if degisen:
        k, _, hata = git(["add", "--", *var])
        if k:
            return False, f"git add hatası ({hata[:120]})"
        k, _, hata = git(["commit", "--quiet", "--only", "-m", mesaj, "--", *var])
        if k:
            return False, f"commit hatası ({hata[:120]})"
        k, cikti, _ = git(["diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD"])
        giren = set(cikti.splitlines())
        if k or not giren or giren - set(dosyalar):
            git(["reset", "--soft", "HEAD~1"])
            return False, f"commit'e listede olmayan dosya girdi, geri alındı: {sorted(giren - set(dosyalar))}"
    k, _, hata = git(["push", "--quiet", uzak, f"HEAD:refs/heads/{dal}"])
    if k:
        return False, f"commit yerelde kaldı, gönderilemedi ({hata[:160]}); sonraki başarılı çalışmada yeniden denenir"
    return True, ", ".join(sorted(giren)) or "bekleyen defter commit'leri"


# ---------------------------------------------------------------- komut satırı
class _Ikili:
    """Çıktıyı log'a satır satır yazar; konsol varsa (elle çalıştırma) oraya da."""

    def __init__(self, *akislar):
        self.akislar = [a for a in akislar if a is not None]

    def write(self, x):
        for a in self.akislar:
            try:
                a.write(x)
            except Exception:
                pass
        return len(x)

    def flush(self):
        for a in self.akislar:
            try:
                a.flush()
            except Exception:
                pass

    def isatty(self):
        return False


def _log_ac():
    LOG.parent.mkdir(parents=True, exist_ok=True)
    fh = open(LOG, "a", encoding="utf-8", buffering=1)
    konsol = sys.stdout                 # pythonw'da None
    sys.stdout = sys.stderr = _Ikili(fh, konsol)
    return fh


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if "--durum" in argv:
        d = durum_oku()
        print(json.dumps(d, ensure_ascii=False, indent=1) if d else "Durum dosyası yok.")
        print("Hedef akşam:", f"{hedef_slot(istanbul_simdi()):%d.%m.%Y %H:%M}")
        print("Panel uyarısı:", aksam_uyarisi() or "yok")
        print("Otomatik gönderim:", "AÇIK" if otomatik_gonder_acik() else "kapalı")
        print("Gönderim denemesi:", gonder(dene=True)[1])
        return
    if "--otomatik-gonder" in argv:
        i = argv.index("--otomatik-gonder")
        acik = (argv[i + 1:i + 2] or [""])[0].lower() in ("ac", "aç", "acik", "on", "1")
        otomatik_gonder_ayarla(acik)
        print("Otomatik gönderim:", "AÇIK" if acik else "kapalı")
        return
    if "--gonder-dene" in argv or "--gonder" in argv:
        ok, mesaj = gonder(dene="--gonder-dene" in argv,
                           mesaj=f"Akşam defteri {istanbul_simdi():%d.%m.%Y} (elle gönderildi)")
        print(("Tamam: " if ok else "Olmadı: ") + mesaj)
        return
    fh = _log_ac()
    try:
        calistir(zorla="--zorla" in argv)
    finally:
        fh.flush()


if __name__ == "__main__":
    os.environ.setdefault("PYTHONUTF8", "1")
    main()
