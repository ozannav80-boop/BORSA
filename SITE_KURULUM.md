# Sitede giriş ve kişisel kayıt kurulumu (bir kez)

Bu dosyada hiçbir şifre ya da anahtar yok, olmamalı. Bütün gizli değerler yalnızca **Streamlit Secrets** kutusuna
yazılır. Sohbete, koda, commit'e, ekran görüntüsüne yazılmaz.

Sıra: **A) Supabase** (veritabanı) → **B) Google** (giriş) → **C) Streamlit Secrets** → **D) Deneme**.
Ayarlar bitene kadar sitede kişisel bölümler "kapalı" yazar; analizler açık kalır. Bilgisayardaki panel hiç
etkilenmez: eskisi gibi CSV dosyalarıyla çalışır.

---

## A) Supabase: veritabanı

1. https://supabase.com → sağ üstte **Start your project** (ya da **Sign in**) → GitHub veya e-postayla gir.
2. **New project**:
   - *Organization*: kendi adın (Free plan).
   - *Project name*: `borsa-panel` (istediğin ad).
   - *Database Password*: **Generate a password**'e bas. Bu ana (postgres) şifre; uygulama kullanmayacak. Bir yere
     yazman gerekmez.
   - *Region*: **Central EU (Frankfurt)** (Türkiye'ye en yakın).
   - **Create new project** → 1–2 dakika bekle.
3. Panel için ayrı, yetkisi kısıtlı bir kullanıcı aç:
   - Sol menü → **SQL Editor** → **+ New query** (boş sorgu).
   - Şu satırı yaz; `KENDI_SIFREN` yerine kendin uydurduğun uzun bir şifre koy (harf + rakam, 20+ karakter,
     `'` `@` `:` `/` olmasın):
     ```sql
     create role panel_app login password 'KENDI_SIFREN';
     ```
   - Sağ altta **Run**. "Success. No rows returned" görmelisin.
   - Sonra **o sorgunun yazısını sil** (şifre SQL Editor geçmişinde kalmasın): sorgu kutusunu temizle; sol listede
     kaydedilmiş bir sorgu olarak durduysa sağ tıkla → **Delete**.
4. Tabloyu ve kuralları kur:
   - **+ New query** → bu depodaki `kayit_semasi.sql` dosyasının **tamamını** yapıştır → **Run**.
     (Şifre içermez; tekrar çalıştırmak zararsız.)
   - Kontrol: sol menü → **Table Editor** → üstte şema seçici **panel** → `kayit` tablosu görünür, üstünde
     "RLS enabled" yazar.
5. Bağlantı adresini al:
   - Üstteki **Connect** düğmesi → **Connection String** sekmesi → **Transaction pooler** bölümü
     (port **6543** olan; Streamlit sunucuları IPv6'ya bağlanamadığı için "Direct connection" değil).
   - Adres şuna benzer: `postgresql://postgres.<proje-kodu>:[YOUR-PASSWORD]@aws-0-eu-central-1.pooler.supabase.com:6543/postgres`
   - Bunu Secrets'a yazarken **iki yeri değiştir** (C bölümünde):
     - baştaki `postgres.` → `panel_app.` (kullanıcı adı `panel_app.<proje-kodu>` olur),
     - `[YOUR-PASSWORD]` → 3. adımdaki kendi şifren (köşeli parantezler dahil silinir).

**Ücretsiz plan sınırları** (resmî sayfalar, 15.12.2026): proje başına 500 MB veritabanı, en fazla 2 etkin proje,
5 GB/ay çıkış trafiği, 50.000 aylık kullanıcı. **Otomatik yedek yok.** Veritabanı **7 gün** az kullanılırsa proje
**duraklatılır**; yaklaşık 1 hafta önce e-posta gelir. Duraklayınca veri silinmez: Supabase panelinde projeye girip
**Resume project**'e basarsın (1 yıla kadar tek tık). O sürede site "Veritabanına ulaşılamadı · kaydedilemedi" yazar,
yanlışlıkla kaydedilmiş gibi göstermez. Akşam defteri veritabanına dokunmaz; projeyi uyanık tutmaz.
Yedek: sitede **Araçlar → Verilerim → Verilerimi indir (ZIP)**.

---

## B) Google: "Google ile giriş yap"

1. https://console.cloud.google.com → Google hesabınla gir.
2. Üst çubukta proje seçici (sol üstte proje adı / "Select a project") → **New project** → *Project name*:
   `borsa-panel` → **Create** → oluşunca aynı seçiciden bu projeyi seç.
3. Sol üst ☰ menü → **APIs & Services** → **OAuth consent screen** (Google Auth Platform açılır) → **Get started**:
   - *App name*: `Yatırım Paneli`; *User support email*: listeden kendi adresin → **Next**.
   - *Audience*: **External** → **Next**.
   - *Contact information*: kendi adresin → **Next** → koşulları işaretle → **Continue** → **Create**.
4. Kimler girebilsin:
   - Sol menü → **Audience**.
   - Yalnızca sen ve birkaç kişi: **Test users** → **+ Add users** → Gmail adreslerini ekle → **Save**
     (Testing durumunda yalnızca bu listedekiler girebilir, en fazla 100 kişi).
   - Herkes girebilsin: **Publish app** → **Confirm**. Uygulama yalnızca ad/e-posta/profil istediği için Google
     incelemesi gerekmez.
5. Giriş anahtarı (istemci):
   - Sol menü → **Clients** → **+ Create client**.
   - *Application type*: **Web application**; *Name*: `streamlit`.
   - **Authorized redirect URIs** → **+ Add URI** → sitenin adresi + `/oauth2callback`, örneğin
     `https://SITENIN-ADI.streamlit.app/oauth2callback` (sitenin adres çubuğundaki adresi kullan, sonda `/` yok).
   - **Create**. Açılan pencerede **Client ID** ve **Client secret** görünür. İkisini **doğrudan** C bölümündeki
     Secrets kutusuna kopyala. Google sırrı yalnızca bu pencerede gösterir; kaçırırsan aynı istemcinin sayfasında
     **Add secret** ile yenisini alırsın.

---

## C) Streamlit Secrets

1. Çerez sırrını bilgisayarında üret (ekrana basılan metni yalnızca Secrets'a yapıştıracaksın):
   ```powershell
   python -c "import secrets; print(secrets.token_urlsafe(32))"
   ```
2. https://share.streamlit.io → uygulamanın satırında **⋮** → **Settings** → **Secrets**.
3. Kutuya şunu yapıştır ve `<...>` yerlerini köşeli ayraçlar dahil kendi değerlerinle değiştir (tırnaklar kalsın):
   ```toml
   [auth]
   redirect_uri = "https://<sitenin-adi>.streamlit.app/oauth2callback"
   cookie_secret = "<1. adımda üretilen metin>"
   client_id = "<Google Client ID>"
   client_secret = "<Google Client secret>"
   server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"

   [kayit]
   db_url = "postgresql://panel_app.<proje-kodu>:<A.3 şifren>@<Supabase Connect ekranındaki sunucu>:6543/postgres"
   ```
4. **Save**. Uygulama kendiliğinden yeniden başlar (olmazsa **⋮ → Reboot app**).

Bilgisayarında `.streamlit/secrets.toml` **oluşturma**: dosya yoksa panel CSV ile çalışır (istenen bu). Dosya
gitignore'da, yine de gerek yok.

---

## D) Deneme (2 dakika)

1. Siteyi gizli pencerede aç: sağ üstte "Giriş yap" görünür; **Araçlar → Portföy** "giriş yap" der, tablo yoktur.
2. **Giriş yap** → Google hesabını seç → siteye döner; üstte adın ve "kayıtların yalnızca sana görünür" yazar.
3. **Araçlar → Verilerim → CSV'lerimi aktar**: bilgisayarındaki `portfoy.csv`, `takip.csv`, `islem_gunlugu.csv`,
   `sanal_islemler.csv`, `gercek_islemler.csv`, `analist_cagrilari.csv`, `trader_ayar.json` dosyalarını seç →
   **Seçilenleri aktar**. Her dosya için "N yeni kayıt eklendi" yazar. Bir daha aktarırsan "0 yeni kayıt" der
   (aynı satır iki kez eklenmez).
4. Başka bir Google hesabıyla (ya da başka tarayıcıda) gir: senin kayıtların görünmez.
5. **Verilerimi indir (ZIP)** ile bir yedek al.

Sorun olursa: site "Veritabanına ulaşılamadı" diyorsa Supabase projesi duraklamış ya da `db_url` yanlış
(kullanıcı adı `panel_app.<proje-kodu>`, port 6543). Giriş sonrası Google "redirect_uri_mismatch" diyorsa B.5'teki
adres ile Secrets'taki `redirect_uri` harfi harfine aynı olmalı.
