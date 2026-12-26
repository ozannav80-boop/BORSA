"""Kişisel kayıtların TEK kapısı: portföy, takip, favoriler, işlem günlüğü, sanal/gerçek işlemler, analist çağrıları, trader ayarı.

Bütün okuma/yazma buradan geçer. İki çalışma biçimi:
  - "csv"        : bilgisayardaki panel (Streamlit Secrets'ta giriş ayarı yok). Eskisi gibi proje klasöründeki CSV/JSON
                   dosyaları; tek kullanıcı ("yerel").
  - "veritabani" : site. Google girişi (st.login) ve Supabase Postgres. Kullanıcı kimliği YALNIZCA st.user'dan
                   (Google'ın değişmez 'sub' numarası) alınır; ekrandan, adresten ya da başka bir yerden alınmaz.
                   Veritabanında satır düzeyinde güvenlik (RLS) her işlemde bağlantıya verilen kimliğe göre süzer:
                   kodda hata olsa bile başka kullanıcının satırı okunamaz, değiştirilemez, silinemez (kayit_semasi.sql).
  - "kapali"     : sitede giriş ayarlı ama veritabanı ayarı yok → kişisel kayıt tamamen kapalı (ortak CSV'ye ASLA
                   düşülmez).
Giriş yapmamış ziyaretçi analizleri görür; kişisel kayıt göremez, ekleyemez (GirisGerekli).
Veritabanına ulaşılamazsa KayitHatasi: ekran "kaydedilemedi / okunamadı" der, kaydedilmiş gibi göstermez.

Gizli bilgiler (bağlantı adresi, şifre, Google anahtarları) yalnızca Streamlit Secrets'ta durur:
  [auth]  ... (Google girişi)        [kayit] db_url = "postgresql://panel_app.<proje>:<şifre>@<havuz>:6543/postgres"
Hata mesajlarına bağlantı bilgisi yazılmaz. Kişisel veri st.cache_data'ya konmaz.
"""
import csv
import hashlib
import io
import json
import os
import shutil
import zipfile
from datetime import datetime
from pathlib import Path

import pandas as pd

KOK = Path(__file__).resolve().parent

# Kayıt türleri ve kolonları (ekranlardaki tablolarla aynı). json=True: tek satırlık ayar sözlüğü.
TURLER = {
    "portfoy": {"ad": "Portföy", "dosya": "portfoy.csv",
                "kolon": ["sembol", "adet", "maliyet", "hedef_pay", "para", "not"]},
    "takip": {"ad": "Takip (ay sonu işlemleri)", "dosya": "takip.csv",
              "kolon": ["tarih", "sembol", "islem", "adet", "fiyat", "masraf"]},
    "islem_gunlugu": {"ad": "İşlem günlüğü", "dosya": "islem_gunlugu.csv",
                      "kolon": ["tarih", "sembol", "yon", "giris", "stop", "hedef", "adet", "cikis_tarihi", "cikis",
                                "hata_etiketi", "not"]},
    "sanal_islemler": {"ad": "Sanal işlemler", "dosya": "sanal_islemler.csv",
                       "kolon": ["kayit", "sembol", "kod", "sinyal_tarih", "stop", "tp1", "tp2", "risk", "lot", "sermaye"]},
    "gercek_islemler": {"ad": "Gerçek işlemler", "dosya": "gercek_islemler.csv",
                        "kolon": ["tarih", "sembol", "alis", "adet", "zarar_kes", "satis_tarihi", "satis"]},
    "analist_cagrilari": {"ad": "Analist çağrıları", "dosya": "analist_cagrilari.csv",
                          "kolon": ["tarih", "sembol", "kanal", "giris", "zarar_kes", "hedef1", "hedef2"]},
    "favori": {"ad": "Favoriler", "dosya": "favoriler.csv", "kolon": ["sembol"]},
    "trader_ayar": {"ad": "Trader ayarı", "dosya": "trader_ayar.json", "json": True},
}
TABLOLAR = [t for t, z in TURLER.items() if not z.get("json")]
BAGLANTI_SURESI = 6          # saniye; ulaşılamazsa uzun beklemeden "kaydedilemedi"


class KayitHatasi(Exception):
    """Veritabanına / dosyaya ulaşılamadı. Mesaj kullanıcıya gösterilebilir (bağlantı bilgisi içermez)."""


class GirisGerekli(Exception):
    """Sitede giriş yapılmadan kişisel kayıt istendi."""


# ---------------------------------------------------------------- ortak yardımcılar
def _metin(v):
    if v is None:
        return ""
    try:
        if pd.isna(v):
            return ""
    except (TypeError, ValueError):
        pass
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    if isinstance(v, (pd.Timestamp, datetime)):
        return f"{v:%Y-%m-%d}" if (v.hour, v.minute, v.second) == (0, 0, 0) else f"{v:%Y-%m-%d %H:%M:%S}"
    return str(v).strip()


def satirlar_df(df, tur):
    """DataFrame → [{kolon: metin}] (türün kolonları, sırayla). Tamamen boş satırlar atılır."""
    kolon = TURLER[tur]["kolon"]
    out = []
    if df is None:
        return out
    for _, r in pd.DataFrame(df).iterrows():
        z = {k: _metin(r.get(k)) if k in r.index else "" for k in kolon}
        if any(z.values()):
            out.append(z)
    return out


def df_satirlar(satirlar, tur):
    kolon = TURLER[tur]["kolon"]
    return pd.DataFrame([{k: s.get(k, "") for k in kolon} for s in satirlar], columns=kolon, dtype="object")


def satir_ozeti(satir, tur):
    """Aynı kaydı tanımak için: kolon sırasıyla değerlerin özeti (sayılar '10' / '10.0' farkı gözetilmeden)."""
    def norm(v):
        v = _metin(v)
        try:
            f = float(v.replace(",", "."))
            return repr(round(f, 8))
        except ValueError:
            return v.upper() if v else ""
    deger = [norm(satir.get(k)) for k in TURLER[tur]["kolon"]]
    return hashlib.sha256(json.dumps(deger, ensure_ascii=False).encode()).hexdigest()


# ---------------------------------------------------------------- CSV deposu (bilgisayar)
class CsvDepo:
    """Proje klasöründeki dosyalar. Tek kullanıcı. Yazarken önce geçici dosya, sonra değiştirme (yarım dosya kalmaz)."""
    kullanici = "yerel"

    def __init__(self, kok=KOK):
        self.kok = Path(kok)

    def _yol(self, tur):
        return self.kok / TURLER[tur]["dosya"]

    def satirlar(self, tur):
        yol = self._yol(tur)
        if not yol.exists():
            return []
        try:
            with open(yol, encoding="utf-8-sig", newline="") as fh:
                return [{k: (v or "").strip() for k, v in r.items() if k is not None} for r in csv.DictReader(fh)]
        except Exception as ex:
            raise KayitHatasi(f"{yol.name} okunamadı (dosya bozuk ya da başka programda açık olabilir).") from ex

    def degistir(self, tur, satirlar):
        yol = self._yol(tur)
        try:
            if yol.exists():                   # önceki sürüm <ad>_yedek.csv (eski panel davranışı; gitignore)
                shutil.copy2(yol, yol.with_name(yol.stem + "_yedek" + yol.suffix))
            gecici = yol.with_suffix(".tmp")
            with open(gecici, "w", encoding="utf-8-sig", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=TURLER[tur]["kolon"], extrasaction="ignore")
                w.writeheader()
                w.writerows(satirlar)
            os.replace(gecici, yol)
        except Exception as ex:
            raise KayitHatasi(f"{yol.name} kaydedilemedi (dosya başka programda açık olabilir).") from ex

    def ayar(self, tur):
        yol = self._yol(tur)
        if not yol.exists():
            return None
        try:
            return json.loads(yol.read_text(encoding="utf-8"))
        except Exception as ex:
            raise KayitHatasi(f"{yol.name} okunamadı.") from ex

    def ayar_yaz(self, tur, deger):
        yol = self._yol(tur)
        try:
            gecici = yol.with_suffix(".tmp")
            gecici.write_text(json.dumps(deger, ensure_ascii=False), encoding="utf-8")
            os.replace(gecici, yol)
        except Exception as ex:
            raise KayitHatasi(f"{yol.name} kaydedilemedi.") from ex

    def ekle_yoksa(self, tur, satirlar):
        var = self.satirlar(tur)
        ozet = {satir_ozeti(s, tur) for s in var}
        yeni = []
        for s in satirlar:
            o = satir_ozeti(s, tur)
            if o not in ozet:
                ozet.add(o)
                yeni.append(s)
        if yeni:
            self.degistir(tur, var + yeni)
        return len(yeni)

    def hepsini_sil(self):
        """Bilgisayarda dosyalar silinmez: yedek/<zaman>/ klasörüne taşınır (gitignore)."""
        hedef = self.kok / "yedek" / f"silinen_{datetime.now():%Y%m%d_%H%M%S}"
        n = 0
        for tur in TURLER:
            yol = self._yol(tur)
            if yol.exists():
                hedef.mkdir(parents=True, exist_ok=True)
                os.replace(yol, hedef / yol.name)
                n += 1
        return n


# ---------------------------------------------------------------- Postgres deposu (site)
class PgDepo:
    """Supabase Postgres. Her işlem tek bir işlem bloğu (transaction): önce kimlik bağlantıya verilir
    (set_config('app.kullanici', ..., true)), RLS de yalnızca o kimliğin satırlarını gösterir/değiştirir."""

    def __init__(self, db_url, kullanici, baglan=None):
        if not kullanici or len(str(kullanici)) < 4:
            raise GirisGerekli()
        self._url = db_url
        self.kullanici = str(kullanici)
        self._baglan = baglan

    def __repr__(self):                       # bağlantı adresi hiçbir zaman yazdırılmaz
        return "PgDepo(***)"

    def _islem(self, fn):
        import psycopg
        try:
            if self._baglan:
                baglanti = self._baglan()
            else:
                baglanti = psycopg.connect(self._url, connect_timeout=BAGLANTI_SURESI, prepare_threshold=None, autocommit=True,
                                           application_name="yatirim_paneli")
            with baglanti as c:
                with c.transaction():
                    with c.cursor() as cur:
                        cur.execute("select set_config('app.kullanici', %s, true)", (self.kullanici,))
                        return fn(cur)
        except (GirisGerekli, KayitHatasi):
            raise
        except Exception as ex:               # psycopg mesajı bağlantı bilgisi içerebilir: kullanıcıya gösterilmez
            raise KayitHatasi("Veritabanına ulaşılamadı.") from ex

    def satirlar(self, tur):
        def f(cur):
            cur.execute("select veri from panel.kayit where kullanici = %s and tur = %s order by sira",
                        (self.kullanici, tur))
            return [dict(r[0]) for r in cur.fetchall()]
        return self._islem(f)

    def _yaz(self, cur, tur, satirlar):
        cur.execute("delete from panel.kayit where kullanici = %s and tur = %s", (self.kullanici, tur))
        if satirlar:
            from psycopg.types.json import Jsonb
            cur.executemany(
                "insert into panel.kayit (kullanici, tur, sira, satir_ozet, veri) values (%s, %s, %s, %s, %s)",
                [(self.kullanici, tur, i, satir_ozeti(s, tur), Jsonb(s)) for i, s in enumerate(satirlar)])

    def degistir(self, tur, satirlar):
        return self._islem(lambda cur: self._yaz(cur, tur, satirlar))

    def ayar(self, tur):
        def f(cur):
            cur.execute("select veri from panel.kayit where kullanici = %s and tur = %s and sira = 0",
                        (self.kullanici, tur))
            r = cur.fetchone()
            return dict(r[0]) if r else None
        return self._islem(f)

    def ayar_yaz(self, tur, deger):
        def f(cur):
            from psycopg.types.json import Jsonb
            cur.execute("delete from panel.kayit where kullanici = %s and tur = %s", (self.kullanici, tur))
            cur.execute("insert into panel.kayit (kullanici, tur, sira, satir_ozet, veri) values (%s, %s, 0, '', %s)",
                        (self.kullanici, tur, Jsonb(deger)))
        return self._islem(f)

    def ekle_yoksa(self, tur, satirlar):
        def f(cur):
            # aynı kullanıcının aynı türde eşzamanlı aktarımı birbirini ezmesin
            cur.execute("select pg_advisory_xact_lock(hashtext(%s))", (self.kullanici + "|" + tur,))
            cur.execute("select veri, satir_ozet from panel.kayit where kullanici = %s and tur = %s order by sira",
                        (self.kullanici, tur))
            var = cur.fetchall()
            ozet = {o for _, o in var}
            yeni = []
            for s in satirlar:
                o = satir_ozeti(s, tur)
                if o not in ozet:
                    ozet.add(o)
                    yeni.append(s)
            if yeni:
                self._yaz(cur, tur, [dict(v) for v, _ in var] + yeni)
            return len(yeni)
        return self._islem(f)

    def hepsini_sil(self):
        def f(cur):
            cur.execute("delete from panel.kayit where kullanici = %s", (self.kullanici,))
            return cur.rowcount
        return self._islem(f)


# ---------------------------------------------------------------- çalışma biçimi ve kimlik (Streamlit)
def _secrets():
    """Streamlit Secrets (yoksa boş). Bilgisayarda secrets.toml yoksa {}."""
    try:
        import streamlit as st
        return st.secrets.to_dict() if hasattr(st.secrets, "to_dict") else dict(st.secrets)
    except Exception:
        return {}


def bulutta(kok=None):
    """Streamlit Community Cloud'da mı (uygulama /mount/src/ altında çalışır). Orada CSV'ye asla düşülmez: disk ortak."""
    yol = Path(kok) if kok else KOK.resolve()
    return yol.as_posix().startswith("/mount/src/")


def mod(secrets=None, kok=None):
    """csv: bilgisayardaki panel (eskisi gibi dosyalar). veritabani: sitede giriş + kalıcı kayıt.
    kapali: sitede giriş ya da veritabanı ayarı eksik; kişisel kayıt hiç açılmaz (ortak diske yazılmasın)."""
    s = _secrets() if secrets is None else secrets
    if not s.get("auth"):
        return "kapali" if bulutta(kok) else "csv"
    return "veritabani" if (s.get("kayit") or {}).get("db_url") else "kapali"


def giris_var_mi():
    try:
        import streamlit as st
        return bool(st.user.is_logged_in)
    except Exception:
        return False


def kullanici_kimligi():
    """Yalnızca girişten: Google kimliği (iss + sub). Giriş yoksa None. E-posta ya da ad kimlik olarak kullanılmaz."""
    try:
        import streamlit as st
        if not st.user.is_logged_in:
            return None
        sub = st.user.get("sub")
        iss = st.user.get("iss") or "?"
        if not sub:
            return None
        return "g:" + hashlib.sha256(f"{iss}|{sub}".encode()).hexdigest()[:40]
    except Exception:
        return None


# ---------------------------------------------------------------- Telegram içinden açılış (Mini App, menü düğmesi)
# Botun menü düğmesi siteyi "?kaynak=telegram" ile açar. Telegram'ın uygulama içi tarayıcısında Google girişi çalışmaz
# (Google: OAuth isteği gömülü tarayıcıya yönlendirilmez; Streamlit: gömülü uygulamada giriş desteklenmez). Bu yüzden
# orada giriş düğmesi yerine siteyi normal tarayıcıda açma bağlantısı gösterilir. Kimlik ve kayıt kuralları DEĞİŞMEZ:
# bu yalnızca ekrandaki yönlendirmedir, hiçbir kayda erişim vermez.
TELEGRAM_PARAM = ("kaynak", "telegram")
TELEGRAM_NOTU = "Kişisel kayıtlar için siteyi tarayıcıda aç"
TELEGRAM_NEDEN = "Telegram içinde Google ile giriş çalışmaz."


def telegramdan_mi(params):
    """Adres parametrelerinde kaynak=telegram var mı (büyük/küçük harf fark etmez)."""
    try:
        v = params.get(TELEGRAM_PARAM[0])
    except Exception:
        return False
    if isinstance(v, (list, tuple)):
        v = v[0] if v else None
    return str(v or "").strip().lower() == TELEGRAM_PARAM[1]


def site_adresi(secrets=None, url=None):
    """Sitenin tarayıcıda açılacak adresi (parametresiz, https). Önce Secrets'taki redirect_uri'den
    (".../oauth2callback" kısmı atılır), yoksa sayfanın kendi adresinden. Bulunamazsa None."""
    from urllib.parse import urlsplit, urlunsplit
    s = _secrets() if secrets is None else secrets
    aday = [((s or {}).get("auth") or {}).get("redirect_uri"), url]
    for a in aday:
        if not a:
            continue
        p = urlsplit(str(a).strip())
        if p.scheme != "https" or not p.netloc:
            continue
        yol = p.path
        if yol.endswith("/oauth2callback"):
            yol = yol[: -len("/oauth2callback")]
        return urlunsplit(("https", p.netloc, yol.rstrip("/") + "/", "", ""))
    return None


def depo(secrets=None):
    """Bu oturumun deposu. Sitede giriş yoksa GirisGerekli, veritabanı ayarı yoksa KayitHatasi."""
    s = _secrets() if secrets is None else secrets
    m = mod(s)
    if m == "csv":
        return CsvDepo()
    if m == "kapali":
        raise KayitHatasi("Sitede kişisel kayıt için veritabanı ayarlanmamış.")
    kim = kullanici_kimligi()
    if not kim:
        raise GirisGerekli()
    return PgDepo(s["kayit"]["db_url"], kim)


def yetkili():
    """Kişisel kayıtlar bu oturumda kullanılabilir mi (bilgisayarda hep evet; sitede giriş + veritabanı)."""
    try:
        depo()
        return True
    except (GirisGerekli, KayitHatasi):
        return False


# ---------------------------------------------------------------- ekranların kullandığı işlevler
def oku(tur, d=None):
    """Türün kayıtları (metin kolonlu DataFrame). Hata: KayitHatasi / GirisGerekli."""
    d = d or depo()
    return df_satirlar(d.satirlar(tur), tur)


def yaz(tur, df, d=None):
    """Türün bütün kayıtlarını verilen tabloyla değiştirir. Dönüş: kaydedilen satır sayısı."""
    d = d or depo()
    s = satirlar_df(df, tur)
    d.degistir(tur, s)
    return len(s)


def ayar_oku(tur, varsayilan=None, d=None):
    d = d or depo()
    v = d.ayar(tur)
    return dict(varsayilan or {}) if v is None else v


def ayar_yaz(tur, deger, d=None):
    (d or depo()).ayar_yaz(tur, dict(deger))


def ice_aktar(tur, df, d=None):
    """CSV'den hesaba aktarma: zaten olan satırlar (aynı değerler) ikinci kez eklenmez. Dönüş: eklenen satır sayısı."""
    d = d or depo()
    if TURLER[tur].get("json"):
        if d.ayar(tur) is None:
            d.ayar_yaz(tur, dict(df))
            return 1
        return 0
    return d.ekle_yoksa(tur, satirlar_df(df, tur))


def tur_bul(dosya_adi):
    """Yüklenen dosyanın türü (portfoy.csv → 'portfoy'). Bilinmiyorsa None."""
    ad = Path(str(dosya_adi)).name.lower()
    for tur, z in TURLER.items():
        if ad == z["dosya"]:
            return tur
    return None


def dosya_oku(dosya_adi, veri):
    """Yüklenen dosya baytları → (tür, DataFrame ya da ayar sözlüğü). Tanınmazsa ValueError."""
    tur = tur_bul(dosya_adi)
    if tur is None:
        raise ValueError(f"{Path(str(dosya_adi)).name}: tanınmayan dosya adı "
                         f"({', '.join(z['dosya'] for z in TURLER.values())} olmalı).")
    if TURLER[tur].get("json"):
        return tur, json.loads(veri.decode("utf-8-sig"))
    df = pd.read_csv(io.BytesIO(veri), dtype=str, encoding="utf-8-sig", keep_default_na=False)
    eksik = [k for k in TURLER[tur]["kolon"] if k not in df.columns]
    if len(eksik) == len(TURLER[tur]["kolon"]):
        raise ValueError(f"{TURLER[tur]['dosya']}: kolonlar tanınmadı.")
    return tur, df


def disa_aktar(d=None):
    """Bütün kişisel kayıtlar tek ZIP (her tür kendi CSV/JSON dosyası adıyla; boş türler başlıkla). Dönüş: bayt."""
    d = d or depo()
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as z:
        for tur, t in TURLER.items():
            if t.get("json"):
                z.writestr(t["dosya"], json.dumps(d.ayar(tur) or {}, ensure_ascii=False, indent=1))
            else:
                s = io.StringIO()
                df_satirlar(d.satirlar(tur), tur).to_csv(s, index=False)
                z.writestr(t["dosya"], "﻿" + s.getvalue())
    return tampon.getvalue()


def hepsini_sil(d=None):
    return (d or depo()).hepsini_sil()
