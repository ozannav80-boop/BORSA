# DENETİM — karar kuralları, testleri ve ekranları (16.12.2026)

Bu dosya yalnızca okuma ile hazırlandı; uygulama kodu değiştirilmedi. Kaynaklar: kod, `olcum/RAPOR_*.md`,
`olcum/sonuclar/*.json`, `motor_ayar.json`. Bulunamayan bilgi "bulunamadı" diye yazıldı. Yatırım tavsiyesi değildir.

## 1. Uygulama nasıl çalışıyor

1. Veri: Yahoo Finance (`yfinance`). Panel `veri.py:30` ile hissenin tüm günlük geçmişini çeker; tarayıcı `tarayici.py:233`
   ile BIST 50'yi indirir; ölçümler `olcum/onbellek/*.parquet` kopyasını kullanır.
2. Akşam görevi (Windows, 19:00, `olcum/gunluk_defter.py` + `olcum/aksam_gorevi.py`): aylık sıralamayı (`siralama.py`),
   BIST 50 taramasını ve defterleri hesaplayıp `olcum/sonuclar/*.json` ve `*.csv` dosyalarına yazar.
3. Ölçüm betikleri (`olcum/*_testi.py`) her kuralı geçmişte sınar; sonucu `RAPOR_N.md` ve `olcum/sonuclar/*.json` olur.
4. Karar, panel açılınca o anda hesaplanır: işlem planı v2 (`islem_plani.py:514`) → dört durumlu dil (`karar_dili.py:99`).
   Yanında eski zincir de çalışır: `plan.py` → `anlatim.net_karar` → `motorla_uzlastir` (motor `motor.py:302`).
5. Panel `json` dosyalarındaki "geçti / geçmedi" bayrağını okuyup her kartın altına ölçüm cümlesini yazar.
6. Ekranlar (`yatirim_paneli.py:4559`): **Bugün** sayfası; **Hisse analizi** sayfasında Özet, Analiz, Olasılık, TRADER,
   Araçlar (Sıralama, Ay sonu, Takip, Canlı karne, Portföy, Tarayıcı, Risk, VİOP, Teknik ve temel, Verilerim, Diğer).

## 2. Karar üreten kurallar

"Ekran" sütunu kodda kartın çağrıldığı yeri gösterir. Satır numaraları 16.12.2026 tarihli koda göredir.

| # | Kural | Ne yapıyor | Dosya:satır | Test edildi mi | Test sonucu | Ekran |
|---|---|---|---|---|---|---|
| 1 | Aylık güç sıralaması (ilk 5) | 5 işaretin (12 ay momentum, 6 ay endekse göre güç, 200 gün eğimi, ADX, düşük oynaklık) yüzdelik ortalaması; ilk 5 hisse bir ay tutulur | `siralama.py:35`, akşam: `olcum/gunluk_defter.py:390` | Evet (RAPOR_5, 7, 19, 21, 22, 30) | GEÇTİ (RAPOR_5, 7, 22). Hisse başına karar olarak GEÇTİ ama zayıf (RAPOR_19). ABD'de GEÇMEDİ (RAPOR_21). Tarihsel likit-30 evreninde doğrulama 2023–24 aylık fark %−0,00 (RAPOR_30) | Bugün (ilk 5), Araçlar → Sıralama / Ay sonu, Özet notu (`kanit.py:121`), TRADER güç puanı |
| 2 | Motor, kısa vade (1–2 gün) | Sabit kural: 200 gün üstü, haftalık yukarı, RSI>50, ADX>25, hacim>1, endeks uygun → AL; tersi → SAT | `motor.py:101`, `motor.py:244` | Evet (RAPOR_3) | Güvenilir değil (`motor_ayar.json` guvenilir=false). Kod sinyali her zaman BEKLE yapar (`motor.py:275`) | Doğrudan kartı (`ui_motor_karti`) yalnız çağrılmayan `karar_sekmesi` içinde. Dolaylı: Analiz (motorla uzlaştırma), PDF rapor (`yatirim_paneli.py:3209`), VİOP, defter |
| 3 | Motor, uzun vade (~1 ay) | 200 gün üstü, 50>200, eğim>0, 12 ay momentum>0, 6 ay güç>0, zirveye %25'ten yakın → AL; tersi → SAT | `motor.py:101` | Evet (RAPOR_3) | Güvenilir değil; sinyal hep BEKLE | 2 ile aynı |
| 4 | Motor ek kapıları | R/Ö<1,5 ise sinyal yok; 60 dk VWAP altı kapanışta kısa AL yok; temel kritik bayrakta uzun AL yok | `motor.py:265`, `:268`, `:271` | Kısmen | VWAP kapısı RAPOR_3'te "faydalı görünüyor, son sınavda ayrıca doğrulanacak" dendi; o doğrulama bulunamadı. Temel filtre: kodda "test edilemedi" yazıyor | 2 ile aynı |
| 5 | Motorun "kanıtlı kurulum" özelliği | Uzun vadede sıkışma kırılımı, pozitif uyumsuzluk, cep pivotu (pocket pivot) varsa özellik 1 | `motor.py:95`, `kurulumlar.py:202` | Evet (RAPOR_2) | RAPOR_2'de 3 kurulum EVET. Pocket pivot RAPOR_30'da başka tanımla GEÇMEDİ. Kurulum dosyası (`kurulum_istatistik.json`) güncellenmemiş | Motor kapalı olduğu için ekranda etkisi bulunamadı |
| 6 | Eski işlem planı (destek + 0,25 ATR alım, 1 ATR stop) | Alım bölgesi, stop, hedef | `plan.py:45`, `plan.py:73` | Evet (RAPOR_4 B) | Kanıtlı değil (`ekler.json` plan=false) | Analiz (koşullu plan), Özet yedek bölgeler |
| 7 | Haftalık dip stopu | Stopu haftalık dibin 0,5 ATR altına koyar | `plan.py:56` | Evet (RAPOR_10) | GEÇMEDİ, mevcut stop kalır | Kartı (`yatirim_paneli.py:5848`) yalnız çağrılmayan `karar_sekmesi` içinde; ekranda yeri bulunamadı |
| 8 | Net etiket (eski zincir) | Plandan AL / LİMİT EMİRLE AL / BEKLE / UZAK DUR üretir | `anlatim.py:217` | Ayrıca test edilmedi (dayandığı plan RAPOR_4'te kanıtsız) | — | Doğrudan gösterilmez; 9'dan geçer |
| 9 | Motorla uzlaştırma | Motor AL demiyorsa ve plan kanıtsızsa AL → BEKLE ("koşullu plan"); motor SAT ise SAT | `anlatim.py:321` | Bu bir kapı; getiri testi yok | Bugünkü ayarla AL hiçbir zaman geçmez | Analiz, Özet çıkarımı |
| 10 | Dış etken düzeltmesi | Etken olumsuzsa alımı BEKLE'ye çeker (yalnız kanıtlıysa) | `anlatim.py:279`, `etkenler.py` | Evet (RAPOR_4 C) | Kanıtlı değil (`ekler.json` etken=false); yalnız not | Özet notları, Analiz |
| 11 | Mal boşaltma (dağıtım) izi | Alımı BEKLE'ye çeker (yalnız kanıtlıysa) | `anlatim.py:309`, `piyasa_yapici.py:164` | Evet (RAPOR_4) | Kanıtlı değil (`ekler.json` piyasa_yapici=null); yalnız not | Özet notları, Analiz |
| 12 | Trader kararı (İŞLEM VAR / ONAY BEKLE / İŞLEM YOK) | Net etiket, trendler, R/Ö ve bölgeye göre | `ozet.py:193` | Test bulunamadı | — (İŞLEM VAR, kanıtlı AL ister; bugün oluşamaz) | Analiz "1 · TRADER KARARI", Özet çıkarımı |
| 13 | Özet çıkarımı | "Alım yapılabilir / Onay bekle / İşlem yok" başlığı | `ozet.py:140` | Test bulunamadı | — | Özet (sonra 14 ve 16 tarafından üzerine yazılır, bkz. bölüm 3) |
| 14 | Grafik okuma v1 | Grafikten alım/satış yeri | `ozet.py:466` | Evet (RAPOR_24) | GEÇMEDİ | Analiz okuma kartı, canlı karne |
| 15 | Grafik okuma v2 | Güçlü seviye + tutunma onayı | `ozet.py:689` | Evet (RAPOR_25) | GEÇMEDİ (ekrana geçmedi) | — |
| 16 | Grafik okuma v3 | Kırılım ve sert mum filtresi, güçlü destek | `ozet.py:867` | Evet (RAPOR_26) | GEÇMEDİ | Özet haritası (`okuma_karti_v3`) |
| 17 | Dört durumlu plan kartı | 1 şimdi alınabilir, 2 şu olursa al, 3 kırılımda al, uzak dur | `plan_karti.py:25`, `:39`, `:81`, `:106` | Evet (RAPOR_27) | Üç durum da GEÇMEDİ | Özet (yalnız işlem planı v2 kurulamazsa, `yatirim_paneli.py:6100`) |
| 18 | İşlem planı v2: kısa vade | Şimdi al / şu olursa al / kırılımda al / açığa satış / uzak dur | `islem_plani.py:514` | Evet (RAPOR_28) | Dört durum da GEÇMEDİ | Özet vade kartları, Tarayıcı, VİOP |
| 19 | İşlem planı v2: uzun vade | Şimdi al / şu olursa al / kırılımda al / uzak dur | `islem_plani.py:514` | Evet (RAPOR_28) | Üç durum da GEÇMEDİ | Özet vade kartları |
| 20 | Kısa / uzun yön | Kısa: 5/10/20 gün ortalama + son 3 gün tepe-dip. Uzun: 50/200 gün | `islem_plani.py:307`, `:326` | Ayrıca test bulunamadı | — | Özet, karar kutusu |
| 21 | Dört durumlu karar dili | 18–19'u "İşlem Koşulu Uygun / Teyit Bekleniyor / Uzak Dur / Senaryo Geçersiz"e çevirir. `simdi_al` → İşlem Koşulu Uygun | `karar_dili.py:99` | Kendisi test edilmedi | Dayandığı plan RAPOR_28'de GEÇMEDİ | Özet sağ üst kutu ve kartlar (`yatirim_paneli.py:6206`), VİOP (`:3903`) |
| 22 | Rejime göre R/Ö eşiği | Yükselen trendde 1,5, diğerlerinde 2,0; aşırı oynakta yeni kısa giriş yok | `karar_dili.py:44`, `rejim.py:19` | Eşik kuralı test bulunamadı | Rejim okumaları RAPOR_15'te GEÇMEDİ; RAPOR_16'da rejime göre fark gösterilemedi | Özet karar kutusu, VİOP |
| 23 | BIST100 piyasa ışığı | Yeşil / sarı (yarım boyut) / kırmızı (yeni alım yok) | `trader_kurulum.py:58` | Kısmen (K1–K4 ile "filtre açık" denemesi, RAPOR_TRADER) | KARAR VERİLEMEZ (işlem < 30). Işığın kendi testi bulunamadı. RAPOR_30'daki H4 filtresi farklı tanım (dolar bazında 200 gün) | Özet karar kutusu, Tarayıcı, TRADER, Bugün |
| 24 | Kayıp freni | Üst üste 3 zarar ya da günde −2R → o gün yeni işlem yok | `risk/gunluk.py:109` | Test bulunamadı | — | Özet karar kutusu, VİOP |
| 25 | Senaryo geçerliliği | Gün içinde stop/TP1 görüldüyse, R/Ö eşik altındaysa ya da veri bayatsa "Senaryo Geçersiz" | `gecerlilik.py:49` | Getiri testi bulunamadı | — | Özet karar kutusu |
| 26 | TRADER kurulumları K1–K4 | Geri çekilme, sıkışma kırılımı, kırılan direnç testi, sahte kırılım | `trader_kurulum.py:164` | Evet (RAPOR_TRADER) | KARAR VERİLEMEZ (işlem < 30) | TRADER, Tarayıcı (aday kaynağı) |
| 27 | TRADER kart başlığı | Yalnız testi geçen kurulum "ŞİMDİ AL" olur; diğerleri "yalnız harita" | `trader_kurulum.py:467` | Kapı | Bugün hiçbir kurulum geçmediği için "ŞİMDİ AL" çıkmaz | TRADER |
| 28 | Güç puanı | Sıra, haftalık uyum, hacim, endekse göre güç, R/Ö → 0–100 | `trader_kurulum.py:222` | Test bulunamadı | — | TRADER (sıralama) |
| 29 | BIST 50 tarayıcı | 18 (şimdi al) ve 26'dan en iyi R/Ö ≥ 1,5 adayı seçer; piyasa ışığına göre UYGUN GÖRÜNÜYOR / BEKLE / UZAK DUR | `tarayici.py:328` | Evet (RAPOR_32) | GEÇMEDİ | TRADER, Araçlar → Tarayıcı, Bugün (`tarama_ozeti.json`) |
| 30 | Yapı motoru | Haftalık yapı + günlük kırılım + talep bölgesine ilk dönüş | `yapi_motoru.py:76`, `:250` | Evet (RAPOR_33) | KARAR VERİLEMEZ (1 işlem) | Özet karar kutusu "Yapı" satırı; haftalık yapı etiketi |
| 31 | Olasılık modeli | 10 günde +1R olasılığı; eşik altı ya da kötü piyasada "İŞLEM YOK" | `olasilik/canli.py:66` | Evet (RAPOR_31) | Olasılık GEÇMEDİ; 5 gün fiyat aralığı GEÇMEDİ; 5 ve 10 gün endekse göre aralık GEÇTİ | Olasılık |
| 32 | H1–H5 aday kuralları | RSI(2), NR7 kırılımı, 52 hafta zirvesi, holy grail, spring, pocket pivot, VCP, TD9, Elder, Weinstein, altın kesişim | `olcum/h_kurallar.py`, ekranda `olasilik_ekran.py:107` | Evet (RAPOR_30) | GEÇMEDİ ya da KARAR VERİLEMEZ; hiçbiri geçmedi | Olasılık (HARİTA etiketi) |
| 33 | Trader olayları | Kırılım, tuzak, geri test, süpürme, BOS/CHoCH, uyumsuzluk | `trader.py:1279`, `:1226` | Evet (RAPOR_6) | Yalnız başarısız yukarı kırılım (tuzak) ve aşağı kırılım sonrası geri test GEÇTİ; diğerleri değil | Özet notları (yalnız geçen ikisi), Analiz |
| 34 | Görünüm etiketi ve senaryo "tercih" | Puan → Olumlu / Nötr / Olumsuz; yukarı / aşağı tercih | `trader.py:978`, `:990` | Evet (RAPOR_8) | GEÇMEDİ (yön rengi verilmiyor) | Analiz |
| 35 | Formasyonlar | Çift tepe/dip vb. | `trader.py:772` | Evet (RAPOR_9) | Hiçbiri geçmedi | Analiz (tarif) |
| 36 | Hacim ve rejim okumaları | Değer alanı, birikim/dağıtım, OBV, Keltner, rejim girişi | `trader.py:665`, `:134` | Evet (RAPOR_15) | Yalnız Keltner sıkışması bitti + EMA20 üstü (K1) GEÇTİ; diğer 9 okuma GEÇMEDİ | Analiz |
| 37 | Çapalı VWAP | Son dip/tepeden ortalama maliyet | `trader.py:110`, `:655` | Evet (RAPOR_14) | GEÇMEDİ | Analiz |
| 38 | Kurumsal rapor hipotezleri | Tepe/dip kabulü, boğa/ayı FVG dolması ve diğerleri | `kurumsal_rapor.py` | Evet (RAPOR_11, 13) | GEÇMEDİ; yalnız ayı FVG dolması GEÇTİ | Kurumsal rapor yalnız çağrılmayan `karar_sekmesi` içinde (`yatirim_paneli.py:6607`); ekranda yeri bulunamadı |
| 39 | Sıralamada erken satış | Uyarı gelince ilk 5'ten erken çıkış | `yatirim_paneli.py:4272` (gösterim) | Evet (RAPOR_12) | GEÇMEDİ | Araçlar → Sıralama |
| 40 | Sıralama iyileştirmeleri ve portföy kuralları | Artık momentum, uyarı filtresi, tutma tamponu, oynaklık yönetimi, trend şablonu, Turtle, sektör rotasyonu | `kanit.py:212` (yalnız not) | Evet (RAPOR_17, 18, 20, 23) | Hepsi GEÇMEDİ | Sıralama notu |
| 41 | Harita senaryoları | Seviye haritasından senaryo cümleleri | `harita.py:105` | Test bulunamadı | — | Yalnız çağrılmayan `karar_sekmesi` içinde; ekranda yeri bulunamadı |

## 3. Aynı kararı farklı yerlerde ayrı ayrı hesaplayan kodlar

**"Bu hisse şimdi alınır mı?" kararı (10 ayrı yer):**
`anlatim.net_karar` (`anlatim.py:217`), `ozet.trader_karari` (`ozet.py:193`), `ozet.cikarim` (`ozet.py:140`),
`plan_karti.durum1/2/3` (`plan_karti.py:25–87`), `islem_plani.plan_hesapla` (`islem_plani.py:514`),
`karar_dili.karar` (`karar_dili.py:99`), `tarayici.hisse_tara` (`tarayici.py:328`),
`trader_kurulum.baslik_etiketi` (`trader_kurulum.py:467`), `yapi_motoru.oku` (`yapi_motoru.py:250`),
`olasilik/canli.kart` (`olasilik/canli.py:66`).
Özet ekranı bunlardan üçünü sırayla hesaplayıp birbirinin üzerine yazıyor: önce çıkarım (`yatirim_paneli.py:6083`),
sonra plan kartı (`:6084–6087`), sonra işlem planı v2 (`:6097–6099`).

**Trend / yön (9 yer, farklı tanımlar):**
`anlatim.trend_durumu` (`anlatim.py:35`, 50/200 gün), `ozet.kisa_trend` (`ozet.py:31`, 20 gün + eğim),
`ozet.trend_etiketi` (`ozet.py:681`), `ozet.uzun_vade_v3` (`ozet.py:792`), `islem_plani.kisa_yon` (`islem_plani.py:307`),
`islem_plani.uzun_yon` (`islem_plani.py:326`), `rejim.rejim_serisi` (`rejim.py:19`), motorun UST200/DIZILIS
özellikleri (`motor.py:84–85`), `yatirim_paneli.haftalik_trend` (`yatirim_paneli.py:554`).

**Haftalık yapı (5 yer):**
`islem_plani.haftalik_yapi` (`islem_plani.py:343`), `yapi_motoru.haftalik_yapi_serisi` (`yapi_motoru.py:44`),
`zaman_dilimi.haftalik_yon_serisi` (`zaman_dilimi.py:19`), `trader_kurulum.haftalik_uyum` (`trader_kurulum.py:212`),
`trader.haftalik` (`trader.py:910`). `karar_dili.htf_kod` (`karar_dili.py:50`) ekranda tek etikete çeviriyor,
ama hesaplar ayrı kalıyor.

**Piyasa / endeks durumu (3 farklı tanım):**
`trader_kurulum.piyasa_serisi` (`trader_kurulum.py:58`, TL, 50/200 gün), motorun endeks rejimi (`motor.py:89`,
`rejim.py:19`), olasılık modelinin XU_REJIM'i (`olasilik/canli.py:104`, `olasilik/ozellik.py:15`; dolar bazında 200 gün).
`tarayici.piyasa` (`tarayici.py:291`) ilkini sarar.

**Risk/ödül hesabı (7 yer, iki farklı eşik):**
`motor.stop_hedef` (`motor.py:155`), `plan.py:97`, `islem_plani._rr` (`islem_plani.py:429`),
`plan_karti._rr` (`plan_karti.py:19`), `trader_kurulum._rr` (`trader_kurulum.py:160`), `gecerlilik.rr` (`gecerlilik.py:31`),
`tarayici.risk_odul` (`tarayici.py:98`).
En düşük R/Ö eşiği bazı yerlerde 1,5 (`motor.py:23`, `gecerlilik.py:16`, `tarayici.py:36`, `ozet.py:770`, `anlatim.py:241`),
bazılarında 2,0 (`islem_plani.py:28`, `plan_karti.py:7`, `trader_kurulum.py:19`, `yapi_motoru.py:24`).

**Destek / direnç seviyeleri (10+ yer):**
`seviyeler.seviyeler` (`seviyeler.py:135`), `islem_plani.seviye_adaylari` / `ortak_harita` (`islem_plani.py:79`, `:224`),
`ozet.yakin_seviyeler` / `okuma_seviyeleri` / `okuma_seviyeleri_v2` (`ozet.py:315`, `:386`, `:586`),
`trader_kurulum.harita` (`trader_kurulum.py:140`), `harita.adaylar` (`harita.py:33`), `motor._seviye_listesi` (`motor.py:329`),
`yapi_motoru.arz_bolgesi` (`yapi_motoru.py:189`), `yatirim_paneli.en_guclu_seviyeler` / `keskin_seviyeler` / `kirilim_tara`
(`yatirim_paneli.py:514`, `:3749`, `:127`).

**Diğer tekrarlar:**
- Kırılım: `islem_plani.kirilim` (`islem_plani.py:193`) ve `ozet.kirilim_v3` (`ozet.py:812`).
- Önceki destekler: `islem_plani.onceki_destekler` (`islem_plani.py:207`) ve `ozet.onceki_destekler` (`ozet.py:826`).
- Sert gün: `islem_plani.sert_gun` / `sert_durum` (`islem_plani.py:265`, `:286`) ve `ozet.sert_satis_mumu` (`ozet.py:774`).
- Momentum: `ozet.momentum` (`ozet.py:430`), `ozet.momentum_hacim_v3` (`ozet.py:843`), `trader.momentum` (`trader.py:513`).
- Uyumsuzluk: `yatirim_paneli.uyumsuzluk` / `uyumsuzluk_listesi` (`yatirim_paneli.py:112`, `:526`), `trader.uyumsuzluk`
  (`trader.py:480`), `kurulumlar._uyumsuzluk` (`kurulumlar.py:105`).
- Fibonacci: `yatirim_paneli.fibonacci` (`yatirim_paneli.py:68`) ve `trader.fibonacci` (`trader.py:887`).
- Hacim profili: `islem_plani.hacim_poc` (`islem_plani.py:137`), `ozet._hacim_profili` (`ozet.py:551`),
  `trader.hacim_profili` (`trader.py:629`).
- Haftalık mum: `ozet.haftalik` (`ozet.py:543`) ve `trader.haftalik` (`trader.py:910`).
- Fiyat adımı: `plan.fiyat_adimi` (`plan.py:27`), `tarayici.fiyat_adimi` (`tarayici.py:79`), `olcum/maliyet.fiyat_adimi`
  (`olcum/maliyet.py:19`).
- Lot hesabı: `islem_plani.lot` (`islem_plani.py:713`), `plan_karti.lot` (`plan_karti.py:179`),
  `trader_kurulum.lot_hesapla` (`trader_kurulum.py:310`), `anlatim.adet_hesabi` (`anlatim.py:386`),
  `karar_dili.kasa_riski` (`karar_dili.py:275`), `risk/boyut.pozisyon` (`risk/boyut.py:31`).
- "Elinde varsa" cümlesi: `islem_plani.elinde_varsa` (`islem_plani.py:778`), `plan_karti.elinde_varsa` (`plan_karti.py:165`),
  `anlatim.net_karar` (`anlatim.py:233`).
- Stop / hedef simülasyonu: `plan._simule` (`plan.py:122`), `trader_kurulum.islem_yonet` (`trader_kurulum.py:244`),
  `tarayici.islem_sonucu` (`tarayici.py:490`), `senaryo._islem` (`senaryo.py:71`).

## Not: yeni CLAUDE.md kuralıyla karşılaştırma

CLAUDE.md: "Testi geçmeyen kural AL/SAT üretemez, yalnızca gözlem olarak gösterilir." Bugün şu etiketler testi geçmeyen
kurallardan geliyor:
- "İşlem Koşulu Uygun": `karar_dili.py:166`. Kaynağı `simdi_al`, RAPOR_28'de GEÇMEDİ. Yanında ölçüm notu yazıyor.
- "UYGUN GÖRÜNÜYOR": `tarayici.py:48`, Bugün sayfasındaki uygun listesi. Kaynağı RAPOR_32'de GEÇMEDİ. Kartta "kanıtlanmadı" notu var.

Kod değiştirilmedi; bu yalnızca tespittir.

## 4. BIMAS ekranı (16.12.2026) — madde madde inceleme (17.12.2026)

Yöntem: Ekran, 16.12 kapanışına kadarki Yahoo verisiyle, panelin kullandığı fonksiyonlarla Streamlit'siz yeniden
üretildi. Sonuç ekranla aynı çıktı: Uzak Dur, "Destek kırıldı", 391,50, 378,00, 1 : 2,5. Aynı kontroller sıralama
listesindeki 31 BIST hissesinin hepsinde 16.12 için çalıştırıldı. Yeniden üretme ve tarama betikleri proje dışında, geçici
klasörde duruyor. Uygulama kodu değiştirilmedi.

BIMAS 16.12 verileri:

| Ölçü | Değer |
|---|---|
| Kapanış | 382,75 (15.12: 393,25; günlük −%2,7) |
| ATR | 10,65 |
| Aylık sıra | 2 / 31 |
| Rejim | yatay |
| Piyasa ışığı | kırmızı |

Aşağıda önem sırasıyla: önce kararı değiştiren hatalar, sonra yanlış yönlendiren metinler.

### 1 (en önemli) · b) "Destek kırıldı" aslında dirençten dönüş: HATA. Haklısınız.

- **Ne oldu:** 392,37–394,49 bölgesi şu parçalardan oluşuyor:
  - 17.06 tepesi ve 19.06 haftalık tepesi
  - 15.12'nin kendi yükseği
  - 01.09 dibi

  Fiyat son 40 günün yalnız 2'sinde 392,37 üstünde kapanmış. 15.12'de kapanış (393,25) bir günlüğüne bu bölgenin içine
  girdi. Kod fiyatı içeren bölgeyi "ilk destek" saydı. 16.12'de kapanış bölgenin altına inince "destek kırıldı" dedi.
  Grafikte olan şey bir kırılım denemesinin dirençten geri dönmesi.
- **Kök neden:**
  - `islem_plani.py:180`: fiyatı içeren bölge her zaman destek listesinin başına konuyor (`ici + ...`).
  - `islem_plani.py:193–204` (`kirilim`): yalnız bir gün önceki kapanışın bölgenin alt kenarında ya da üstünde olmasını
    istiyor (`c[-2-k] >= alt`). Bölgenin daha önce destek mi direnç mi olduğuna bakmıyor.
- **Sonucu:**
  - İki vadede de "Uzak Dur" çıkıyor.
  - Bölge "kırılan destek, artık direnç" olarak haritaya ekleniyor.
  - Kısa vade ham kartı açığa satışa düşüyor (`islem_plani.py:560`: `kir` varsa eğilim yukarı olsa da açığa satış
    adayı seçilir).
- **Diğer hisseler (16.12):**
  - 31 hissenin 27'sinde "destek kırıldı" var.
  - Bunların 6'sında kırılan "destek" önceki 40 günün yarısından çoğunda fiyatın üstündeydi, yani daha çok dirençti:
    BIMAS (%3), THYAO (%0), ASELS (%18), ALARK (%38), TOASO (%3), PGSUS (%0). Parantezdekiler, önceki 40 günde fiyatın
    bölgenin alt kenarında ya da üstünde kapandığı günlerin oranı.
- **Öneri:** Kırılım için bölgenin önceden destek olduğunu şart koşmak. Örnek şartlar:
  - Son N günün çoğunda kapanışın bölgenin üstünde olması.
  - Bölgenin dip/destek kaynaklı olması.

  Aksi durumda olay "dirençten dönüş / başarısız kırılım" diye adlandırılmalı. Bu, RAPOR_6'da geçen "başarısız yukarı
  kırılım" uyarısına çok yakın. Kural değişikliği olduğu için önce PLAN.md'ye ön kayıt, sonra ölçüm gerekir.

### 2 · a) Sıra 2/31 ama "Uzak Dur": kısmen haklısınız.

- **Çelişki değil:** İki ayrı kural var.
  - Aylık güç sıralaması: ay sonunda alınıp bir ay tutulur. Testte geçti.
  - Kısa/uzun vade planı: 1–5 gün ya da haftalar için ayrı bir giriş kuralı. RAPOR_28'de geçmedi.

  "İlk 5'te" olup bugün yeni giriş şartı olmaması kendi başına hata değil. "ilk 5 alınır" cümlesinin birebir aynısını
  kodda bulamadım. Ekrandaki cümle `kanit.py:170`'teki sıralama cümlesi olabilir.
- **Gerçek hata:** Bu durum için yazılmış uyarı spot hisselerde hiç görünmüyor. Uyarının metni: "Hisse aylık güç
  listesinde ilk 5'te; kanıtlı kural tutmayı söylüyor, açığa satış bu kurala ters ve ölçülmedi."
  - Uyarı fonksiyonu `islem_plani.py:816` ham kartın "açığa satış" olmasını bekliyor.
  - Üç çağrı yeri de kartı spot görünüme çevrildikten sonra veriyor: `yatirim_paneli.py:6265`, `yatirim_paneli.py:6383`,
    `islem_plani.py:1000`. Spot görünüme çeviren yer `yatirim_paneli.py:6167`; orada açığa satış "Uzak Dur" olur.
  - `islem_plani.py:1000`'de sıra bilgisi de verilmiyor (`analist_anlatimi` çağrısında `sira` yok, `yatirim_paneli.py:6171`).
- **Diğer hisseler (16.12):** İlk 5'in 5'i de (KCHOL, BIMAS, THYAO, TUPRS, ASELS) "Uzak Dur". BIMAS, THYAO, TUPRS ve
  ASELS'te ham kart açığa satış, yani uyarı çıkması gerekirdi ama hiçbirinde çıkmıyor.
- **Öneri:**
  - Uyarıyı ham kartla (`ip["kisa_ham"]`) çağırmak.
  - CLAUDE.md'ye uygun olarak testi geçen aylık sıralamayı karar kutusunun üstünde göstermek. Geçmeyen kısa/uzun vade
    durumunu "gözlem" diye işaretlemek.

### 3 · d) Kırılım girişi 391,50, hemen üstünde 392,25–394,75 direnci: HATA. Haklısınız.

- **Ne oldu:** "Kırılımda al" alt seçeneği şöyle kuruluyor:
  - Giriş, ilk güçlü direncin (385,33–391,51) üst kenarı.
  - Bir sonraki güçlü bölge (392,37–394,74) yalnız 0,86 TL (0,08 ATR) yukarıda. İki bölge tek bölge sayılmıyor, çünkü
    birleşince 0,6 ATR genişlik sınırını aşıyor (`islem_plani.py:156`).
  - TP1 hesabı girişe 1,5 ATR'den yakın engelleri atlıyor (`islem_plani.py:412`). Bu yüzden TP1 415,42 oldu: arada
    392–395 ve 400–403 olmak üzere iki güçlü direnç var.
  - Gösterilen R/Ö 1 : 1,5 de bu yüzden iyimser.
- **Kök neden:**
  - `islem_plani.py:403–427` (`_hedefler`): yakın engeli "hedef" saymamak için atlıyor ama "engel" olarak da dikkate almıyor.
  - `islem_plani.py:455–467` (`kirilim_adayi`): girişi yalnız ilk bölgenin üstüne koyuyor.
- **Diğer hisseler (16.12):**
  - Uzun vade kırılım seçeneğinde, girişle TP1 arasında güçlü direnç olan hisse: 31'in 29'u.
  - Girişin 0,5 ATR üstünde güçlü direnç olan hisse: 17.
  - Kısa vade "tepki alımı" adayında TP1 yolunda güçlü direnç olan hisse: 21.
- **Öneri:**
  - Kırılım girişini, 0,5 ATR içindeki ardışık güçlü bölgelerin en üstüne koymak.
  - Hedefe giden yolda güçlü direnç varsa R/Ö'yü ilk engele göre hesaplamak ya da planı "yolda engel var" diye işaretlemek.

### 4 · e) 378,00 çıkışı fiyata %1,2 uzak: hata değil ama tasarım sorunu. Kısmen haklısınız.

- **Ne oldu:** 378,00, "elinde varsa" satırındaki çıkış seviyesi. İlk güçlü destek 378,10–379,50 aşağı yuvarlanınca bu
  sayı çıkıyor. Bölge gerçek bir seviye: 30.11 ve 22.04 tepeleri, yani eski dirençten desteğe dönen bir yer. Ama
  "güçlü" sayılmasının nedeni 16.12'nin kendi düşüğünün (379,50) bölgeye eklenmesi; iki kaynak türü olunca bölge güçlü
  sayılıyor (`islem_plani.py:172`). Uzaklık 0,44 ATR, yani olağan bir günlük oynamanın yarısından az.
- **Kök neden:**
  - `islem_plani.py:778–796` (`elinde_varsa`): her iki vade için de en yakın güçlü desteği kullanıyor. En az bir uzaklık
    şartı yok. Oysa yeni alımda uzun vade stopu en az 1,5 ATR.
  - Ortak harita kısa vade kaynaklarını (önceki gün yükseği/düşüğü, günlük pivot) uzun vadeye de katıyor
    (`islem_plani.py:38`, `kisa_ek=True`). Bu yüzden "uzun vadeli tutuyorsan … 378,00 altında haftalık kapanışta sat" çıkıyor.
- **Diğer hisseler (16.12):**
  - 31 hissenin hepsinde uzun vadeli tutanın çıkışı 1 ATR'den yakın (medyan 0,39 ATR, %1,2).
  - SAHOL, SISE, PETKM, DOAS, SASA ve GUBRF'te çıkış fiyatın neredeyse üstünde (0–0,05 ATR), çünkü fiyat bölgenin içinde.
- **Öneri:**
  - Uzun vade çıkışında yalnız uzun vade kaynaklarını kullanmak (haftalık, 50/200 gün, tepe/dip).
  - En az bir uzaklık şartı koymak (ör. ≥ 1,5 ATR, yeni alım stopuyla aynı).
  - Fiyatı içeren bölgeyi çıkış seviyesi saymamak.

  Bu satır ölçülmedi. Ekranda zaten "ölçülmedi" yazıyor.

### 5 · c) "Satış tarafı ağır basıyor" ile "Kısa vade: Yukarı" aynı anda: HATA. Haklısınız.

- **Ne oldu:** "Kısa vade: Yukarı", `kisa_yon`'dan geliyor (`islem_plani.py:307`). O kurala göre kapanış 5/10/20 günlük
  ortalamaların üstünde ve son 3 günde yükselen tepe-dip var. "Satış tarafı ağır basıyor" ise 1. maddedeki yanlış
  "destek kırıldı" yüzünden çıkıyor:
  - `islem_plani.py:560`: kırılım varsa eğilim yukarı olsa da açığa satış seçiliyor.
  - `islem_plani.py:690`: cümle oluşuyor.

  İki etiket farklı şeyi ölçüyor ama aynı kutuda birbirini yalanlıyor.
- **Diğer hisseler (16.12):** 5 hisse: BIMAS, THYAO, TOASO, OYAKC, KONTR.
- **Öneri:**
  - Önce 1. maddeyi düzeltmek.
  - Eğilim yukarıyken açığa satış adayını seçmemek, ya da cümleyi "kısa vadeli eğilim yukarı ama dirençten döndü" gibi
    olanı anlatan bir metinle değiştirmek.

### 6 · f) 1 : 2,5 "zayıf" sayılıyor: metin hatası. Haklısınız.

- **Ne oldu:** Kısa vade "fırsat senaryosu" cümlesinin sonu her durumda "→ alım için yeterince iyi değil" diye bitiyor
  (`islem_plani.py:949`; R/Ö'ye bakmıyor). Asıl neden R/Ö değil, 1. maddedeki kırılım; o varken alım hiç aranmıyor
  (`islem_plani.py:533`, `alim_serbest = not kir`).
- **Eşik:** Kısa ve uzun vade planında en düşük R/Ö 2,0 (`islem_plani.py:28`; `karar_dili.py:44`'te yatay rejimde de 2,0).
  Tarayıcı, senaryo geçerliliği ve motor 1,5 kullanıyor (bölüm 3'teki liste). 2,5 iki eşiği de geçiyor.
- **Gerekçe:** 2,0, PLAN.md madde 28–29'da ön kayıtla konmuş sabit bir sayı (PLAN.md satır 777, 835). Veriyle
  seçildiğine dair bir kayıt bulunamadı. RAPOR_28'e göre R/Ö ≥ 2 planlansa da TP1 stoptan önce yalnız işlemlerin
  %20–59'unda geliyor.
- **Ayrıca:** Bu 2,5 de iyimser. TP1 399, iki güçlü direncin arkasında (3. madde). İlk dirence göre hesaplanırsa R/Ö
  yaklaşık 1 : 0,2. Yani "alım için iyi değil" sonucu doğru, ama yazılan gerekçe yanlış.
- **Diğer hisseler (16.12):** "Yeterince iyi değil" yazılıp R/Ö ≥ 2 olan hisse: 31'in 19'u.
- **Öneri:** Cümleyi gerçek nedene göre yazmak ("destek kırıldığı için alım aranmıyor", "bant henüz gelmedi" vb.). R/Ö
  yalnız eşiğin altındaysa "zayıf" demek.

### Ek bulgu · "Tekrar bakılacak yer" üç farklı sayı

Aynı ekranda üç ayrı "tekrar bakılacak yer" var: kısa vade kartında 391,50, uzun vade kartında 394,25 ve 394,34,
senaryoda 394,50. Kısa vadenin sayısı ilk direncin üstünden geliyor (`islem_plani.py:704`, `spot_gorunumu`). Diğerleri
"kırılan" bölgenin üstünden geliyor (`islem_plani.py:569`, `islem_plani.py:954`). Öneri: tek kaynaktan tek sayı.

### Son 10 iş günü (03.12 – 16.12.2026, 31 hisse, 310 hisse-gün)

Aynı kontroller her gün için o güne kadarki veriyle çalıştırıldı. Sorunlar tek güne özgü değil:

| Sorun | Hisse-gün | Hisse |
|---|---|---|
| b) "Destek kırıldı" | 196 / 310 | 31 |
| b) Kırılan "destek" önceki 40 günde çoğunlukla fiyatın üstündeydi (daha çok direnç) | 36 | 10 |
| a) İlk 5'te iken açığa satış uyarısı kayboluyor | 29 | 5 |
| c) "Satış ağır basıyor" + kısa eğilim yukarı | 11 | 8 |
| d) Kırılım/tepki planında hedef yolunda güçlü direnç | 274 | — |
| e) Uzun vadeli tutanın çıkışı 1 ATR'den yakın (medyan 0,35 ATR) | 304 | 31 |
| f) "Yeterince iyi değil" ama R/Ö ≥ 2 | 153 | 31 |

"Destek kırıldı" 3 iş günü boyunca geçerli kalıyor (`islem_plani.py:26`, `KIRILIM_GUN = 3`). Bu yüzden aynı kırılım
art arda günlerde tekrar sayılıyor. Günlük sayı 8 ile 27 hisse arasında.

## 5. Düzeltme notu · b) "destek kırıldı" (17.12.2026, PLAN.md 42, dal `worktree-kirilim-direnc-donusu`)

- **Ne değişti:** Kırılan bölge artık ancak fiyat önceden üstünde tutunduysa "destek" sayılıyor (son 10 kapanışta
  bölge dışındaki en yeni kapanış üstte ve en az 2 kapanış üstte). Değilse ekranda "Dirençten dönüş (fiyat X–Y
  bölgesinin üstünde tutunamadı)" yazıyor. Tek kaynak `ozet.kirilim_turu`; `islem_plani` de onu kullanıyor.
- **Ne değişmedi:** Alım kuralı aynı: bölgenin üstünde günlük kapanış olmadan yeni alım yok. 8 hissede 80 hisse-günde
  karar farkı 0 (kırılım, durum, alım). VİOP açığa satış koşulu (`islem_plani.py` `yon aşağı ya da kir`) bu adımda
  değişmedi; dirençten dönüşte de açığa satış seçilebiliyor (c maddesi ayrı karar ister).
- **Önce/sonra (03–16.12, 8 hisse, 46 kırılımlı hisse-gün):** kısa vade 26'sı dirençten dönüş, 18'i destek; uzun vade
  15 / 20; grafik okuması 27 / 10. 16.12'de BIMAS, THYAO, ASELS, ALARK, TOASO, PGSUS'ta "destek kırıldı" yerine
  "dirençten dönüş". TUPRS 11.12 gerçek destek kırılımı olarak kaldı.
- **Canlı defter:** sürüm v2.1 → v2.2. Eski `islem_plani_defteri.csv` dokunulmadı; yeni kayıtlar sürüm kolonlu
  `islem_plani_defteri_surumlu.csv`'ye yazılıyor.
- **Kalan:** kart metninde aynı ifade iki kez geçiyor ("Dirençten dönüş (…); Dirençten dönüş (kısa vadeli eğilim …)");
  eskiden de "Destek kırıldı" iki kezdi. Grafik okuması ve işlem planı farklı bölge sınırları buluyor (BIMAS:
  386,19–394,34 ve 392,25–394,50), bu yüzden türleri bazı günlerde ayrışıyor.

Yatırım tavsiyesi değildir.
