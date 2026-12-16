# Devam notu (16.12.2026)

## 16.12.2026 gece (3–4): trader disiplini katmanı (PLAN.md 39 ve 40)
- Kullanıcı "klasik gösterge yorumundan çıkıp çelişkisiz, risk odaklı karar motoru" isteğini iki kez verdi. 37/38'e karşı
  denetlendi; al/sat kuralı, tarayıcının UYGUN/BEKLE/UZAK sonucu, canlı defterler değişmedi. Yeni kurallar yalnız temkin,
  ölçülmedi. Sıradaki önerilen iş: rejim eşiği + piyasa ışığını eski kısa vade kartının işlemlerinde ölçmek (ön kayıtla).
- **39 (Özet):** `karar_dili` rejim_oku (kısa vade R/Ö eşiği yükselen 1,5; yatay/düşen/okunamadı 2,0; oynak giriş yok),
  piyasa_oku (BIST kısa vade, kırmızıda Uygun → Teyit, sarıda lot riski yarıya), htf_kod (haftalık yapı tek kaynak: yapı
  motoru), cikti (Durum → Piyasa ve yapı → Plan / şartlar → Neden işlem yok); `islem_plani.satis_nedeni` ("yön aşağı"
  yalnız eğilim aşağıyken); `risk/gunluk.koruma` (−2R gün / 3 ardışık zarar). Grafik, sağ kutu ve kartlar tek karardan.
- **40 (öteki ekranlar):** tarayıcı metni satis_nedeni ile; VİOP ekranı aynı rejim/fren/yapı kaynağıyla (önce haftalık
  yapı "okunamadı" yazıyordu); tarayıcı UYGUN hisseye `rejim` kodu yazar (yalnız bilgi), Bugün kartında Özet ile farkı
  adıyla yazar (`bugun.kart_notu`), Özet kutusu hisse taramada UYGUN ise "BIST 50 taraması bugün bu hisseyi … uygun
  saydı" satırı (`karar_dili.tarama_notu`); fiyat bandın içindeyse "%100 olasılık" yerine "Fiyat şu an bandın içinde."
- **Test:** `tests/test_trader_disiplini.py` (34). Tam takım 561 geçti, 14 atlandı (yerel Postgres kapalı). Ekranda: TUPRS,
  AKBNK (Özet + VİOP), AAPL, Bugün; 375 px'te taşma yok.

## 16.12.2026 gece (2): "kurumsal yapı + katı risk" isteğinin yeniden denetimi (PLAN.md 38)
- Kullanıcı 37'deki isteği yeniden verdi. Madde madde denetim: 1–7'nin hepsi 37A/37B'de vardı; iki eksik kapatıldı.
  Al/sat kuralı, `seriler()` (RAPOR_33), `motor.karar()`, tarayıcı, K1–K4, canlı defterler değişmedi. Yeni sinyal yok.
- **Arz bölgesi** (`yapi_motoru.arz_bolgesi`, ölçülmedi): son 20 günde son teyitli dibin altına ilk kapanış → [b−15, b]
  içindeki en yüksek tepe günü, bölge [max(açılış, kapanış), tepe], 0,25–1 ATR. Fiyat üstünde kapanınca gösterilmez.
  Yalnız Özet'in "Yapı:" satırında "arz bölgesi ölçülmedi" notuyla. TUPRS 16.12: 352,25 – 356,00 (fiyat 324,75).
- **Kasa riski** (`karar_dili.kasa_riski`): Özet kartındaki lot satırı artık Araçlar → Risk ile aynı hesap (masraf,
  fiyat adımı, %1 üst sınır): "13 lot (≈ 3.954,67 TL) · zarar keste −248,74 TL (kasanın %0,25'i) · TP1'de +497,64 TL ·
  masraf sonrası R/Ö 1 : 2,0". Risk seçimi "Bir işlemde kasadan en çok": Varsayılan (kısa %0,5, uzun %1) / %0,25 / %0,5 /
  %1. Masraf sonrası R/Ö < 1,5 → "Pas – düşük kalite". ABD'de USD yazar.
- Bulunan hata (düzeltildi, yeni kodda): `vade_karti` içinde `ks` adı kırılım seçeneğine aitti, risk ayarını eziyordu.
- **Test:** `tests/test_istek_denetimi.py` (10). Tam takım geçti (Postgres kapalı: 14 atlandı). Panelde bakıldı: TUPRS
  (arz bölgesi, lot %1 → 52, %0,25 → 13), AAPL (plan yok → lot satırı yok, arz bölgesi "Ölçülmedi (yalnız BIST…)").

## 16.12.2026 gece: "Bugün" açılış sayfası (telefon, borsa bilmeyen kullanıcı)
- **Site artık AAPL yerine Bugün ile açılır.** `st.navigation` iki sayfa: **Bugün** (varsayılan, `/`) ve **Hisse
  analizi** (`/analiz`, eski `main()`); telefonda menü soldaki "»" düğmesinde. Giriş noktası `uygulama()`. Sembol
  kutusu oturumda son bakılan hisseyle, yoksa boş gelir (boşsa "Bir hisse kodu yaz" der, veri indirmez).
- **Kaydırmadan (375×812'de):** (1) piyasa ışığı tek cümle ("Piyasa kırmızı, yeni kısa vade alımı için uygun
  değil.") + anlamı (BIST100, 50/200 günlük); (2) BIST 50 taraması: "50 hisseden …'i uygun, …'i beklemede", en çok 3
  uygun hisse (dokununca analiz açılır), yoksa "Bugün uygun hisse yok, beklemek de bir karardır."; not "Geçmiş testte
  kanıtlanmadı, emir değil adaydır."; (3) aylık ilk-5 (dokununca analiz), Kesin/Önizleme rozeti, sonraki değişim
  tarihi, not "Testi geçti ama sonucu yıllara göre değişiyor.". Altında: hisse arama, verinin tarihi, giriş, tavsiye notu.
- **Hız:** sayfa ağdan veri indirmez. Akşam görevi taramadan hemen sonra (`tarayici.aksam_calis`)
  `olcum/sonuclar/tarama_ozeti.json` yazar (`bugun.py`): veri günü, yazılma anı, ışık + BIST100/50/200 günlük, sayılar,
  en çok 3 uygun hissenin giriş/zarar kes/hedef/R-Ö. Neden/koşul metni yok. `bugun.denetle` alan adlarını, türleri ve
  sembolleri (bist50.json) denetler; geçmeyen dosya yazılmaz ve okunmaz. Yazılamazsa tarayıcı adımı başarısız sayılır,
  görev sonraki saatte yeniden dener. Elle: `python -m bugun --yaz` (önbellekli tarama, yalnız özeti yazar, defterlere
  dokunmaz); 16.12 özeti böyle yazıldı, akşam log'uyla aynı (0 uygun, 7 beklemede, ışık kırmızı).
- **Gönderim:** dosya `GONDERILECEK`'te; `kisisel_veri_denetimi` onu `bugun.denetle` ile denetler. `.tmp` gitignore'da.
- **Eski kayıt:** veri günü beklenen günden (akşam görevinin hedef akşamı, 19:00 + 1 saat pay; hafta sonu Cuma; görev
  daha yeni bir günü yazdıysa o gün) eskiyse en üstte "Kayıt eski: son tarama GG.AA.YYYY kapanışına ait, … bekleniyordu"
  (+ görevin son hatası). Görev o akşamı aynı veri günüyle tamamladıysa (resmî tatil) eski sayılmaz. Dosya yoksa
  "Piyasa durumu bilinmiyor: günlük tarama kaydı henüz yok." İlk-5 önizlemesi eskiyse kendi kutusunda tarih yazar.
- **Sadeleştirme (bilgi kaybı yok):** Ay sonu ekranı kesin/önizleme cümlesini `bugun.ilk5_cumlesi`'nden alır (Bugün ile
  aynı); tarayıcıda kırmızı ışığın açıklaması ayrı satır yerine "uygun yok" kutusunda (TRADER'da ışık üç kez
  söyleniyordu); Sıralama aracının artık ekranda olmayan "Bu ayın portföyü" kartına atfı Bugün'e çevrildi; uyarı/bilgi
  kutularından `:material/` simgesi kaldırıldı (tema yazı tipi kuralı simgeyi "history", "schedule" gibi metin gösteriyordu).
- **Test:** `tests/test_bugun.py` (20 test, parametrelerle 34): izinli alanlar, bozuk özeti yakalama, dosya yok/bozuk,
  akşam adımının yazması, gönderim + kişisel veri denetimi, kırmızı/sarı cümle, eskilik (görev bitmeden, hafta sonu,
  tatil, görev yeni günü yazıp özet eski kalmışsa), ilk-5 kesin/önizleme/eski, AppTest: kırmızı + uygun yok, dosya yok,
  eski kayıt, 4 uygundan 3'ü, site Bugün ile açılır (ikinci açılış < 5 sn). `test_aksam_gorevi`'ndeki gönderim testi
  yeni dosyayı da gönderir. Tam takım: 527 geçti, 14 atlandı (yerel test Postgres'i kapalı).
- **Telefonda bakıldı (375×812, ekran görüntüsü):** bugünkü kayıt (kırmızı, uygun yok), dosya yok, eski kayıt, sarı + 4
  uygundan 3'ü. Arama → THYAO analizi; ilk-5'te TUPRS'a dokunma → analizi; menüden geri dönüş; konsolda hata yok.
- Değişmedi: al/sat kuralları, tarayıcı ve K1–K4 şartları, sıralama, `motor.karar()`. Yeni sinyal yok.
- **Dikkat:** yerelde gönderilmemiş kod commit'leri var (56604d6 Google girişi + Supabase'den beri); otomatik akşam
  gönderimi bu yüzden bekliyor. Kod gönderilince site Bugün ile açılır; 56604d6 sitede `SITE_KURULUM.md` ayarlarını ister
  (yoksa kişisel bölümler kapalı kalır, Bugün sayfası etkilenmez).

## 16.12.2026: karar katmanı ve yapı motoru (PLAN.md 37, olcum/RAPOR_33_YAPI.md)
- **A. Karar katmanı (commit 270a1b4, ölçülmedi; al/sat eşikleri değişmedi):**
  - `enstruman.py`: BIST spot / VİOP / ABD hissesi / emtia / döviz / kripto / endeks profilleri (saat dilimi, seans,
    kapanış saati, açığa satış: yok / VİOP / serbest, likidite eşiği). `veri.varlik_turu` buna bağlandı.
  - **Plan artık son KAPANMIŞ mumla kurulur** (eskiden gün içi yarım mum plana girip bütün gün önbellekte kalıyordu).
    Kutunun üstünde "Plan: GG.AA.YYYY kapanışı X · canlı Y (saat, gün kapanmadı)" + seans.
  - `gecerlilik.py`: canlı fiyat zarar kesi / TP1'i geçtiyse ya da veri 5 günden eskiyse "Senaryo Geçersiz"; giriş
    şartı gün içinde oluştu ama kapanış yoksa "beklemede"; R/Ö 1,5 altına düştüyse "kovalanmaz".
  - `karar_dili.py`: dört durum (İşlem Koşulu Uygun / Teyit Bekleniyor / Uzak Dur / Senaryo Geçersiz) + yön ve yapı,
    giriş şartı, geçersizlik/zarar kes, TP1, TP2, R/Ö ve kural notu. R/Ö < 1,5 → "Pas – düşük kalite".
  - Spot grafikte VİOP yönü yok: hisse kartı "açığa satış" derse Özet'te "Uzak Dur" + "Araçlar → VİOP'ta değerlendirilir"
    (`islem_plani.spot_gorunumu`; ham kart değişmez). VİOP ekranı kendi kartını, sözleşme sayısını, teminatı, kasa
    riskini ve masraf sonrası R/Ö'yü gösterir (`risk/viop.viop_risk_hesabi`). Risk formunda TP2 ve kalite.
- **B. Yapı motoru (ön kayıt ffba9f1, sonuç KARAR VERİLEMEZ):** `yapi_motoru.py` (haftalık HH-HL/LH-LL/yatay, günlük
  BOS/CHoCH, talep bölgesi, ilk dönüş, mum, hacim 1,2×, yapısal zarar kes, TP1/TP2 üstteki tepeler). 9 yılda likit-50'de
  1 işlem. Özet'te kısa vade kararını **eski kart verir**; yapı kartın altında "Yapı:" satırı, notu "harita, karar değil".
  ABD/emtia/VİOP'ta "ölçülmedi". Şartlar gevşetilmez.
- **Varsayımlar:** likidite eşiği BIST 20 milyon TL, ABD 5 milyon USD (20 günlük medyan tutar); VİOP komisyonu %0,03,
  çarpan 100, teminat kullanımı en çok kasanın yarısı; VİOP fiyatı spot veriden (teorik vadeli fiyat); tatiller
  `beklenen_son_kapanis`'ta yok (yalnız hafta sonu); işlem zaman dilimi günlük, üst zaman dilimi haftalık (60 dk veri ~2 yıl).
- **Test:** `tests/test_karar_katmani.py` (24), `tests/test_yapi_motoru.py` (6: geleceği görmeme, elle örnek, nedenler).
  Tam takım: 483 geçti, 14 atlandı (yerel test Postgres'i kapalı). Elle: panelde TUPRS → Özet sağ kutu; Araçlar → VİOP;
  risk formunda 50/48/51/56 → "Pas – düşük kalite".
- Dokunulmadı: `motor.karar()`, aylık ilk-5, canlı defterler, tarayıcı/K1–K4 kuralları, kişisel kayıt dosyaları.


## 15.12.2026 gece (2): sitede kişiye özel, kalıcı kayıt (Google girişi + Supabase)
- **Neden:** site herkese açıktı; portföy/takip/işlem kayıtları sunucunun ortak CSV'lerine yazılıyordu (herkes
  herkesinkini görüyordu, yeniden başlatmada siliniyordu).
- **Tek kapı `kayitlar.py`:** kişisel türler `portfoy, takip, islem_gunlugu, sanal_islemler, gercek_islemler,
  analist_cagrilari, trader_ayar` (kodda başka kişisel kayıt bulunmadı; `tahmin_defteri.csv` piyasa defteri ama sitede
  artık yazılmıyor: ziyaretçilerin baktığı hisseler birikmesin, akşam defteri bilgisayarda yazar). Piyasa defterleri ortak.
  - Bilgisayarda (Secrets'ta `[auth]` yok) → `CsvDepo`: eskisi gibi proje klasöründeki dosyalar, önceki sürüm `_yedek`.
  - Sitede `[auth]` + `[kayit] db_url` → `PgDepo`: Supabase Postgres, tablo `panel.kayit`, rol `panel_app` (süper
    kullanıcı değil), RLS + FORCE RLS; her işlemde `app.kullanici` = girişten gelen kimlik.
  - Sitede ayar eksikse (ya da `/mount/src/` altında ve Secrets boşsa) → **kapalı**: kişisel bölümler açılmaz, ortak
    diske asla yazılmaz.
  - Kimlik yalnızca `st.user` (Google `iss` + `sub` → sha256); ekrandan, adresten, oturum durumundan alınmaz.
  - Kişisel veri `st.cache_data`'ya girmez: portföy fiyatları artık hisse hisse önbelleklenir (`_a3_fiyat_tek`).
  - Hata: okunamazsa tablo gösterilmez ("okunamadı"); yazılamazsa "Kaydedilemedi … Değişiklik saklanmadı", başarı
    mesajı yok. Hata mesajında adres/şifre yok.
- **Ekran:** üstte "Giriş yap" / "Çıkış" (yalnızca sitede). Girişsiz: analizler açık; Portföy, Takip, İşlem günlüğü,
  Verilerim "giriş yap" der; TRADER'da "Sanal al" kapalı; risk/olasılık açık işlemleri hesaba katmaz (not düşer).
  **Araçlar → Verilerim** (eski "Yedekleme"nin yerine): ZIP indir (7 türün hepsi), CSV/JSON/ZIP aktar (aynı satır
  ikinci kez eklenmez), "SİL" yazarak sil (bilgisayarda dosyalar `yedek/silinen_<zaman>/`'a taşınır).
- **Kurulum:** `SITE_KURULUM.md` (Supabase → Google → Streamlit Secrets → deneme, tıklanacak yerlerle). Şema
  `kayit_semasi.sql` (şifre içermez; `panel_app` rolünü kullanıcı SQL Editor'de kendi şifresiyle açar).
  `requirements.txt`: Authlib, psycopg[binary]. Secrets yalnızca Streamlit Cloud'da; `.streamlit/secrets.toml` gitignore.
- **Supabase Free (resmî sayfa, 15.12.2026):** 500 MB, 2 proje, 5 GB çıkış, otomatik yedek yok, **7 gün az
  kullanımda duraklar** (≈1 hafta önce e-posta; "Resume project" ile döner, 1 yıla kadar). Akşam defteri DB'ye
  dokunmaz. Yedek = Verilerimi indir.
- **Testler:** `tests/test_kayitlar.py` (gerçek Postgres 17 + RLS: iki kullanıcı birbirini göremez/değiştiremez/
  silemez, ham SQL ile RLS aşma denemesi reddedilir, aktarımda çift kayıt yok, yeniden başlatma, bağlantı hatası, ZIP,
  bulutta ayarsız → kapalı), `tests/test_kisisel_ekran.py` (AppTest: girişsiz kayıt yok, iki kullanıcı, kaydet →
  yeni oturum, kayıt anında bağlantı kopması → "Kaydedilemedi", silme onayı, depoda gizli bilgi taraması).
  Yerel test Postgres'i: `C:\Users\ozanalp\.panel_test_pg` (port 55432, yalnız 127.0.0.1). Açmak:
  `bin\pg_ctl -D veri -l log.txt start`, kapatmak: `bin\pg_ctl -D veri stop`. Kapalıysa bu testler atlanır (skip).
- **Dikkat:** bu iş commit edilip gönderilmeden akşam defterinin otomatik gönderimi "yerelde gönderilmemiş kod
  commit'i var" diyerek gönderim yapmaz (tasarım gereği). Kod gönderilince kendiliğinden düzelir.
- Al/sat kuralları değişmedi.

## 15.12.2026 gece: ay sonu listesi sitede "kesin" + güvenilir akşam defteri
- **^C'nin nedeni:** görev sonucu 0xC000013A (STATUS_CONTROL_C_EXIT = Ctrl+C ya da konsol penceresi kapatıldı). Görev
  `cmd.exe` ile masaüstünde konsol penceresi açıyordu; log'da başlıktan hemen sonra `^C` var ve Python'un ilk satırı
  (14.12'de 4. saniyede gelen streamlit uyarısı) hiç yazılmamış → pencere ilk ~4 saniyede kapandı / Ctrl+C aldı. Görev
  yeniden denemiyordu; o akşam elle çalıştırıldı (çıktısı log'da yok). Pencereyi kimin kapattığı log'dan anlaşılmıyor.
- **Şimdi:** Görev Zamanlayıcı `pythonw.exe -X utf8 -m olcum.aksam_gorevi` çalıştırır (pencere yok → kapatılamaz).
  Tetikleme: her gün 19:00'dan itibaren saatte bir + oturum açılınca (5 dk sonra) + kaçırılanlar açılışta.
  `olcum/aksam_gorevi.py` "hedef akşam" (son iş günü 19:00) tamamlandıysa hemen çıkar, değilse çalışır. Başarı: ≥ %90
  sembol + sıralama + tarayıcı adımı. Yarıda kalan / internetsiz çalışma sonraki saatte tekrarlanır; defterler zaten
  "sembol + veri günü bir kez" yazdığı için çift kayıt olmaz. Kilit (`olcum/aksam.kilit`) ikinci kopyayı durdurur.
  Kurulum/yeniden kurulum: `powershell -ExecutionPolicy Bypass -File olcum\gorev_kur.ps1` (eski görev tanımı oturum
  scratchpad'ine yedeklendi). Elle: `olcum\gunluk_defter.cmd` ya da `python -m olcum.aksam_gorevi [--zorla|--durum]`.
- **Kaçan ay sonu:** `gunluk_defter.eksik_ay_sonlari` — 31.12 akşamı çalışmazsa (ya da 31.12 mumu geç gelirse) sonraki
  çalışmada 31.12 listesi yalnız 31.12'ye kadarki veriyle, aynı kuralla yazılır (test: 04.01.2027'de yazılan liste 31.12
  akşamı yazılanla birebir aynı). Aralık 2026 öncesi doldurulmaz. Kaçan günlerin günlük defter kayıtları (tahmin, senaryo,
  işlem planı, tarayıcı) sonradan **üretilmez** (canlı kayıt sonradan yazılmaz); yalnızca kaçan akşamın kendisi tamamlanır.
- **siralama_defteri.csv depoda:** .gitignore'dan çıkarıldı. Yalnızca `veri_gunu, sira, sembol, puan, fiyat, kayit`
  (piyasa verisi + yazılma anı; tek yazan `siralama_deftere_yaz`). Dosya henüz yok; ilk kez 31.12.2026 akşamı oluşur.
  Portföy, takip, işlem, sanal/gerçek işlem, analist, tahmin defteri ve ayarlar gizli kalır (test bunu denetler).
- **Panel:** en üstte akşam defteri geride kaldıysa (hedef akşamdan 3 saat sonra hâlâ başarı yoksa) "Akşam defteri güncel
  değil · son kayıt: GG.AA.YYYY" + son hata; durum `olcum/sonuclar/aksam_durum.json` (yalnız tarih ve sayılar). BIST 50
  listesinin süresi dolunca (01.01.2027'den sonra) altına "python -m tarayici --liste" hatırlatması. Ay sonu ekranı
  "bugün"ü İstanbul saatiyle alır (site sunucusu UTC).
- **GitHub'a gönderim: AÇIK** (kullanıcı onayıyla 15.12.2026; ilk gönderim 66ef5fe; ayar `aksam_ayar.json`, gitignore).
  Başarılı akşamdan sonra yalnızca `siralama_defteri.csv`, `olcum/sonuclar/siralama.json`,
  `olcum/sonuclar/aksam_durum.json` commit edilip gönderilir; yerelde gönderilmemiş kod commit'i varsa ya da depo geride
  ise hiç göndermez (log'da "Gönderilmedi: ..."), kişisel veri denetimi geçmezse göndermez. **Kod commit'lerini elle
  gönder.** Kapatmak: `python -m olcum.aksam_gorevi --otomatik-gonder kapat`; denemek: `--gonder-dene`.
- Testler: `tests/test_aksam_gorevi.py` (31.12 akşamı, 01.01, 04.01.2027 akşamı ve 29.01'de liste kesin; panelin Ay sonu
  ekranı AppTest ile "kesin" diyor; uyarı; kilit; çift çalışmama; yerel sahte uzak depoyla gönderim).
- **Takvim:** 31.12.2026 akşamı `siralama_defteri.csv` oluştu mu ve site "kesin" diyor mu bak. **Ocak 2027 başı:**
  BIST 50 listesini yenile (`python -m tarayici --liste`), sonra commit + gönder.

## 15.12.2026: Risk hesabı (PLAN.md 36)
- **Ne:** "Kaç lot almalıyım?" Sermaye, risk (%0,25 / %0,5 / %1), giriş, zarar kes, hedef → lot, pozisyon tutarı, zarar
  keste / hedefte TL, masraf sonrası R/Ö, "kötü gün" (%10 düşüş) kaybı, uyarılar. Tahmin yapmaz; ölçüm/geçme şartı yok.
- **Hesap:** `risk/boyut.risk_hesabi()` (Decimal; maliyet tarayıcı/RAPOR_32 ile aynı: %0,15 komisyon + 1 fiyat adımı).
  Kurallar mevcut risk modülünden: işlem başı en çok %1, açık işlemlerin toplamı %4, aynı sektörde 2, düşüş freni
  (açık işlemler `islem_gunlugu.csv`'den). Eski `pozisyon()` ve Olasılık ekranı değişmedi. Testler `tests/test_risk_hesabi.py`.
- **Ekran:** tarayıcı kartında "Risk hesapla" (fiyatları doldurup pencere açar), tarayıcının altında "Risk hesabı: kaç lot
  almalıyım?" (boş pencere), Araçlar → Risk (o anki hissenin kısa vade planını doldurma düğmesiyle). Araçlar → Diğer'deki
  eski float "Pozisyon hesabı (elle)" kaldırıldı. Sermaye yalnız oturumda tutulur.
- **Not:** `risk/` gibi yardımcı modüller değişince çalışan Streamlit sunucusu eski sürümü tutar; paneli yeniden başlat.

## 15.12.2026: BIST 50 Tarayıcı (PLAN.md 35, olcum/RAPOR_32_TARAYICI.md)
- **TRADER sekmesinin en üstünde** büyük "BIST 50'yi tara" düğmesi + ilerleme çubuğu; Araçlar → Tarayıcı aynı bileşeni
  gösterir (eski plan.py + motor tarayıcısı kaldırıldı). Ekran `yatirim_paneli.bist50_tarayici`, hesap `tarayici.py`
  (Streamlit'siz). Kartta "Analizi aç" üstteki sembolü değiştirip Özet'e geçer (`_analize_git`; bu yüzden `tur_sec`,
  `sembol_girdi`, `gorunum` widget'larının varsayılanı `main()` başında Session State'te).
- **Liste:** `bist50.json`, Borsa İstanbul'un resmî bileşen dosyasından (`hisse_endeks_ds.csv`, XU050; dosya tarihi
  16.12.2026, geçerlilik sonu 31.12.2026). **Ocak 2027'de yenile:** `python -m tarayici --liste`. Süresi geçince ekran
  "liste eski olabilir" der. `olcum/evren.py` (31 hisse) değişmedi.
- **Kural (yeni sinyal yok):** UYGUN = kısa vade "şimdi al" ya da bugün tetiklenen K1–K4, zarar kes var, R/Ö ≥ 1,5
  (Decimal), piyasa ışığı yeşil/sarı. BEKLE = piyasa kırmızı diye bekleyen ya da kısa vade "şu olursa al / kırılımda al".
  Gerisi UZAK DUR (açığa satış dahil). Sıra R/Ö'ye göre, en fazla 5 kart.
- **Canlı defter:** akşam defteri her iş günü `tarayici_defteri.csv`'ye yazar (gitignore), 5 iş günü dolan UYGUN'ları
  puanlar → `olcum/sonuclar/tarayici_canli.json`; Canlı karne bölüm 6. Son karar ≥ 30 sonuçlanan UYGUN ile.
- 15.12 (piyasa kırmızı, BIST100 10.897 < 200 günlük 13.225): 0 uygun, 14 beklemede (THYAO, PGSUS, OYAKC piyasa yüzünden).
- **Not:** 15.12 19:00 akşam defteri `^C` ile kesilmişti (log); elle yeniden çalıştırıldı.
- **Geçmiş ölçüm (RAPOR_32): GEÇMEDİ.** Tarihsel likit-50, maliyet sonrası: geliştirme 2.139 işlem, XU100'e göre
  %−1,18; doğrulama 954 işlem, XU100'e göre %−0,47 (rastgele seçimin %95 dilimi %−0,32; ayrışmıyor). Ortalama net iki
  dönemde de eksi. Şartlar değiştirilmedi. Tarayıcı ekranda kalır ama "kanıtlanmadı" notuyla; canlı defter yalnız bilgi.
- Elle kontrol: THYAO 28.08.2026 işlemi adım adım yeniden hesaplandı, kayıtla aynı (rapor sonunda).
- Ölçümü yeniden çalıştırmak: `python -m olcum.tarayici_testi` (~45 dk, 14 işçi; `--hizli` 6 hisse).

# Devam notu (14.12.2026)

## 14.12.2026: veri ve geleceği görme denetimi (PLAN.md 34, olcum/RAPOR_DENETIM.md)
- Geleceği görme yok. Hatalar: hayatta kalma yanlılığı (31 hisse bugünün listesi), 44 düzeltilmemiş bedelsiz/bölünme günü,
  eski altyapıda fiyat adımı yoktu (`olcum/altyapi.py`'ye `adim=` eklendi, varsayılan kapalı).
- Aylık ilk-5: eski şartla hâlâ geçiyor (doğrulama aylık %+1,35; eskiden %+1,80), 2023–2024 doğrulamasıyla geçmiyor.
- Ayrıca 13–14.12: olasılık motoru ve son sınav (PLAN 31–33, RAPOR_20261214); son sınav bir kez açıldı.
- CLAUDE.md projede yok.


Yeni oturumda bu dosyayı okuyup oradan devam et. Bütün işler kayıtlı (son ölçüm RAPOR_28, PLAN.md 29).

## 13.12.2026 akşam: TRADER sekmesi (PLAN.md 30, RAPOR_TRADER)
- Üst menüde **TRADER** (`trader_ekran.py`; hesaplar `trader_kurulum.py`): piyasa ışığı (XU100 / 50 ve 200 günlük),
  bugün tetiklenen K1–K4 kartları (giriş, zarar kes, TP1, TP2, R/Ö, lot, güç puanı, kanıt rozeti), yarın izle, analist
  anlatımı + grafik, sanal işlemler (`sanal_islemler.csv`, ölçümle aynı `islem_yonet`), karne (sanal + elle gerçek
  işlemler, `gercek_islemler.csv`), analist karnesi (`analist_cagrilari.csv`, kanal bazında). Kayıtlar gitignore'da.
- Ölçüm (ön kayıt 7c8c292): dördü de **KARAR VERİLEMEZ**; kurulumlar çok seyrek (31 hissede yılda ~12–20), çıkan az işlem
  endeksin gerisinde. Rozetler sarı; hiçbiri "ŞİMDİ AL" değil. Testler `tests/test_trader_kurulum.py` (TUPRS vakası dahil).
- Sonraki adım: canlıda sanal işlemlerle 30 işlem birikince karne bakılır; tanım değişikliği ancak yeni ön kayıtla.
- Panel denemesi için `.claude/launch.json`'a `panel-trader` (port 8512) eklendi (8510 başka bir panelde açıktı).

## 13.12.2026 öğleden sonra: işlem planı motoru v2 (PLAN.md 29, RAPOR_28)
- `islem_plani.py`: kısa vade (1–5 gün) ve uzun vade (haftalar–aylar) ayrı plan, kart ve analist anlatımı. Özet ekranında
  iki kart yan yana; canlı defter `islem_defteri.py` → `islem_plani_defteri.csv` (akşam defteri, Canlı karne bölüm 5).
- RAPOR_28: yedi durumun hiçbiri geçmedi; kartlar "ölçüldü, tutmadı – yalnızca harita" etiketiyle gösteriliyor.
  Testte tutan tek alım kuralı hâlâ aylık sıralama.

## Bu oturumda yapılanlar
- **Teşhis (TESHIS.md, RAPOR_19):** veri sağlam. Testte tutan tek alım kuralı **aylık sıralama**: her ay sonu
  31 BIST hissesinden ilk 5 alınır. Ayrıca rastgele seçime karşı sağlam (RAPOR_22, yüzdelik dilim %99).
- **Tutmayanlar:**
  - RAPOR_20: sıralamayı güçlendirme denemeleri.
  - RAPOR_21: ABD sıralaması.
  - RAPOR_23: ABD sektör rotasyonu.
  - Grafik planı, yön okumaları ve istatistik motoru (RAPOR_3, RAPOR_4).
- **Arayüz baştan:**
  - Üstte tek satır: tür, sembol, yenile.
  - Fiyatın altında **Özet / Analiz / Araçlar** sekmeleri.
  - **Özet:** grafik, tek karar kartı (İşlem yok / Onay bekle / Alım yapılabilir), kısa ve uzun trend, alım bölgesi, satış
    bölgesi, zarar kes, notlar (ör. TUPRS–Brent petrol bağı), flaş haberler.
  - **Analiz:** trader koçu kalıbında 6 bölüm: karar, gürültü temizliği, sade görünüm, koşullu plan, iptal ve tuzak,
    araştırma notu.
  - **Araçlar:** sıralama, canlı karne, portföy, tarayıcı, VİOP, teknik ve temel, diğer.
- **Bölgeler:** fiyata en yakın gerçek tepe/dip ve ortalamalardan hesaplanıyor (`ozet.yakin_plan`). Eski plan TUPRS'ta
  %13 aşağıyı gösteriyordu. Test edilmiş `plan.py` ve `motor.karar()` değişmedi.
- **Kod yerleri:**
  - `ozet.py`: trend, bölgeler, notlar, trader kararı ve raporu.
  - `tests/test_ozet.py`: bunların testleri.
  - `yatirim_paneli.py`: `ozet_ekrani`, `analiz_ekrani`, `karar_verisi`.

## 12.12.2026 akşam: grafik okuması (nerede alınır, nerede satılır)
- Kullanıcı videodaki trader gibi "alım yeri / satış yeri" okuması istedi. `ozet.grafik_okuma()` eklendi:
  - Seviyeler grafikte çizili çizgilerden gelir: 20/50/100/200 ortalamalar (renk adıyla), Bollinger bantları, tepe/dipler, kırılmamış trend çizgisi.
  - Alım yeri = fiyatın hemen altındaki ilk bölge; satış yeri = hemen üstündeki ilk engel; kırılırsa sıradaki hedef; zarar kes.
  - Ortalama durumu, RSI/MACD momentumu, üç senaryo (Yukarı / Kırılım / Aşağı) ve tek satırlık "ne yapmalı".
- Özet ekranında "Grafik okuması" kartı; grafikte ALIM, SATIŞ, KIRILIRSA HEDEF, ZARAR KES çizgileri. `kv["yp"]` artık bu plandan gelir.
- Bu okuma ölçülmedi: yön tahmini değil, seviye haritası. 1 günlük yön tahmini testte tutmadı (TESHIS.md); kullanıcıya açıkça söylendi.
- 8501 ve 8510 panelleri yeni kodla yeniden başlatıldı.

## Yapılacaklar
1. ~~Kullanıcı geri bildirimi~~ yapıldı (13.12.2026): SASA, ASELS, GARAN, THYAO, AAPL, EUPWR gerçek veriyle kontrol edildi.
   - Seviyeler fiyata gerçekçi uzaklıkta (alım yeri %0–4 altında, satış yeri %0–8 üstünde, zarar kes ~1 ATR). SASA'daki
     2,4 → 1,29 düşüşü gerçek (veri hatası değil).
   - Düzeltilenler (yalnızca ekran; `grafik_okuma()` seviyeleri değişmedi, canlı senaryo karnesi bozulmasın diye):
     üst kart artık grafik okumasıyla aynı konum cümlesini söylüyor (önce "alım bölgesine çok yakın" ↔ "yeni alım için
     geç" çelişkisi vardı, `ozet.KONUM_CUMLE`); RSI/MACD cümlesi yerine "Güç: …" (`ozet.momentum_kisa`); tekrarlanan
     uyarılar ve uzun yüzde satırı tek kısa satır oldu (`senaryo.ozet_satiri`, ayrıntı Canlı karne'de); grafikte birbirine
     0,25 ATR'den yakın etiketlerden önemsiz olan çizilmiyor (`cizgi_ele`); "GARAN" gibi `.IS`'siz BIST kodu açılıyor
     (`bist_sembolu` + bilinmeyen kodda .IS ile yeniden deneme); bilanço notunda "-5,4 milyar", "%42,9".
   - **Gözlem (değiştirilmedi, ölçmeden kural yapılmaz):** seviyeler sık olduğu için çoğu hissede satış yeri 0,5 ATR
     içinde kalıyor ve kart "yeni alım için geç, kazanç/risk zayıf" diyor; Bollinger bandı fiyat bandın dışındayken ters
     rolde (alt bant direnç, üst bant destek) seviye olarak seçilebiliyor. Değiştirmek için önce PLAN.md'ye yazılmalı;
     canlı karne aynı fonksiyonu ölçtüğü için değişiklik yeni tanımla ayrı sayılmalı.
2. ~~Ay sonu değişim ekranı~~ yapıldı (13.12.2026): Araçlar → **Ay sonu**. `degisim.degisim_plani`:
   - Nakit + (isteğe bağlı) Takip'teki hisseler; testteki kural gibi listede kalana dokunulmaz, çıkan satılır,
     boşalan yerlere eşit para; "eşit ağırlığa getir" anahtarı isteğe bağlı. Masraf tek yön %0,15 (değiştirilebilir).
   - `degisim.gecerli_liste`: ay sonu kaydı `siralama_defteri.csv`'de varsa liste **kesin**, yoksa siralama.json'daki
     son liste **önizleme** ("şimdi işlem yapma"). 31.12.2026 akşamından sonra kendiliğinden kesine döner.
3. ~~Takip ekranı~~ yapıldı (13.12.2026): Araçlar → **Takip**. İşlemler `takip.csv`'ye (gitignore'da) yazılır;
   değer, kâr/zarar (masraf dahil), aynı parayı aynı günlerde XU100'e yatırma kıyası, kuralın listesiyle fark.
   Testler: `tests/test_degisim.py`. 31.12 sonrası gerçek ilk işlemlerle bir kez daha bak.
4. **Takvim kontrolleri:**
   - **15.12.2026:** akşam defterinin 14.12 akşamı kendiliğinden çalışıp çalışmadığına bak.
   - **31.12.2026:** ilk canlı sıralama ayının deftere yazıldığını kontrol et.
5. ~~Eski panel~~ (yapıldı).
7. ~~Senaryo karnesi~~ kuruldu (12.12.2026, PLAN.md 24, şart commit c3227fe'de önce yazıldı):
   - `senaryo.py` + `senaryo_defteri.csv`; akşam defteri her iş günü 41 sembolün okumasını yazar ve puanlar.
   - Karne: Özet'teki okuma kartının altında tek satır ve Araçlar → Canlı karne bölüm 4.
   - İlk kayıt 11.12.2026 verisi: 41 okuma, 4'ünde "alım düşünülebilir". 30 alım işlemi dolunca karar verilir;
     tutmazsa kart uyarı gösterir (kod hazır).
   - `trend_cizgileri` ve `swing_noktalari` `seviyeler.py`'ye taşındı (akşam defteri streamlit'siz kullanabilsin diye).
   - ~~Geçmiş veride ölçüm~~ yapıldı (12.12.2026 gece, PLAN.md 25, şart commit 0ed545f): **GEÇMEDİ** (RAPOR_24).
     "Alım düşünülebilir" günlerinde endekse göre işlem başı %−0,41 / %−0,40 / %−0,70; rastgele günden (taban) farksız,
     momentum şartı bir şey eklemiyor. Kartta alım cümlesinin altında "geçmiş veride ölçüldü ve tutmadı" uyarısı ve
     geçmiş sonuç satırı var. Canlı karne yine sürüyor. Seviyeler harita olarak kalır; kullanıcıya "tek başına alım
     sinyali değil" diye anlatıldı.
   - Not: senaryo isabetinde "yukarı" gün içi yüksekle, "aşağı" kapanışla sayıldığı için yukarı oranı rastgele beklenenden
     hep yüksek çıkar (tanımdan). Canlı karnedeki B satırını isabet gibi yorumlama.
8. ~~Grafik okuması v2~~ ölçüldü (13.12.2026, PLAN.md 26, ön kayıt 18c9727): **GEÇMEDİ** (RAPOR_25). Güç puanlı seviyeler,
   satış yeri ≥ 1 ATR, doğru roldeki Bollinger, haftalık seviye ve tutunma onayıyla da alım günleri endekse göre
   %−0,3 / %−0,4 / %−0,6; rastgele günden farksız. `ozet.grafik_okuma_v2` kodda ve testli (`tests/test_grafik_okuma_v2.py`,
   gerçek hisse vakaları VAKALAR listesinde); ekranda v1 kalıyor, Canlı karne'de v2 sonucu tek satır.
   Sonuç: bu evrende tek hissenin kendi grafiğinden "nereden alınır" okuması, nasıl kurulursa kurulsun, rastgele alım
   gününden ayrışmıyor (RAPOR_4, 24, 25). Seviyeler harita; tutan tek alım kuralı aylık sıralama.
9. ~~Grafik okuması v3~~ ölçüldü (13.12.2026, PLAN.md 27, ön kayıt fb1ee5e): **GEÇMEDİ** (RAPOR_26). Kullanıcının TUPRS
   vakasından (11.12.2026) doğan kırılım / sert mum filtresi, güçlü destek, yuvarlak sayı, risk/ödül ≥ 1,5 ile alım günleri
   endekse göre %−0,30 / %−0,29 / %−1,03. Kırılım ve sert mum uyarıları sonraki düşüşü öngörmüyor. Özet ekranı artık
   v3'ü harita olarak gösteriyor (güçlü destek, ilk durak, ilk direnç, satış, zarar kes, risk/ödül, uzun vade "yukarı ama
   bozuluyor" etiketi, momentum + hacim cümlesi, ≥ %3 günlerde haber / emtia notu, sade grafik + "Grafikte ayrıntı"
   düğmesi). TUPRS vakası `tests/test_grafik_okuma_v3.py` (veri `tests/veri/TUPRS_IS_20261211.csv`). Canlı karne v1.
10. ~~Dört durumlu plan kartı~~ ölçüldü (13.12.2026, PLAN.md 28, ön kayıt 5a2c392): **üç alım durumu da GEÇMEDİ**
   (RAPOR_27). Kullanıcının kuralıyla Özet'in üst kartı artık her hissede ŞİMDİ ALINABİLİR / ŞU OLURSA AL / KIRILIMDA AL /
   UZAK DUR'dan birini somut sayılarla gösteriyor (`plan_karti.py`): giriş, zarar kes, TP1/TP2, R/Ö ≥ 2, 10 günde banda
   gelme olasılığı, lot (hesap girilirse, %1 risk), fikrimi değiştirecek şey, elinde varsa, aylık sıra ve "geçmişte
   ölçüldü, endeksi geçmedi" satırı. TUPRS: ŞU OLURSA AL, bant 310,50–314,50, stop 308,50, TP1 333, R/Ö 3,1
   (`tests/test_plan_karti.py`).
11. ~~İşlem planı motoru v2~~ ölçüldü (13.12.2026, PLAN.md 29, ön kayıt 73ba8e9): **iki vadede de bütün durumlar
   GEÇMEDİ** (RAPOR_28). `islem_plani.py`: kısa vade (1–5 gün) ve uzun vade (haftalar–aylar) ayrı, çelişkisiz kart
   (ŞİMDİ ALINABİLİR / ŞU OLURSA AL / KIRILIMDA AL / UZAK DUR / AÇIĞA SATIŞ FIRSATI), analist anlatımı (senaryolar).
   - Özet ekranı artık bunu gösteriyor (`yatirim_paneli.py`: `islem_plani_onbellek`, `ozet_v2_ust`, `vade_karti`,
     `analist_bolumu`); grafikte "Kısa vade / Uzun vade" seçimiyle yalnızca o vadenin bandı, zarar kes, TP1, TP2.
     Kartların altında "ölçüldü, tutmadı – yalnızca harita" (JSON'dan, `olcum_cumlesi`).
   - Canlı defter: `islem_defteri.py` → `islem_plani_defteri.csv` (akşam defteri yazar ve puanlar), Canlı karne bölüm 5.
   - Rakamlar (endekse göre): kısa vade alımlar %−0,3 ile %−0,8 arası, açığa satış %−0,12 / %−0,08 / %−0,02; uzun vade
     şimdi al %+1,01 / %−1,27 / %−3,53, şu olursa al %+0,67 / %−0,54 / %−0,92 (yalnız 2018–2023'te tuttu).
   - TUPRS (11.12.2026, `tests/test_islem_plani.py`): kısa vade AÇIĞA SATIŞ FIRSATI 319,75–323,25, zarar kes 327, TP1
     302,75, R/Ö 2,3; uzun vade ŞU OLURSA AL 301,50–305, zarar kes 287, TP1 345,25, R/Ö 2,2. Kullanıcının beklediği TP1
     ~333 yalnız 20 günlük ortalama (tek kaynak, güçlü değil), kural bu yüzden 345'i seçiyor.
6. **İsteğe bağlı:** `karar_sekmesi` artık ekranda kullanılmıyor; ileride kaldırılabilir.

## Kurallar (değişmez)
- **Yeni ölçüm:**
  - Önce geçme şartı PLAN.md'ye yazılır ve ayrı commit edilir, sonra ölçülür.
  - Ters bulgu kural yapılmaz.
  - `motor.karar()` değişmez.
- Ölçümler için izin sorma ("izin isteme").
- Ayı FVG canlı olay defterine **eklenmez** ("Şimdilik hayır").
- **Arayüz:** Midas/Robinhood gibi sade olmalı. Gösterge tek tek anlatılmaz; tek net çıkarım yazılır. Seviyeler fiyata
  gerçekçi uzaklıkta olmalı.
- Yatırım tavsiyesi değildir.
