# DURUM — SARTNAME.md izleme

Dal: `analiz-motoru-10` (main'den, 18.12.2026). Her madde: durum · kanıt · not.

## Başlangıç
- Temel test: `python -m pytest -q` → hepsi geçti (16 atlandı), dal açılmadan önce.
- ARASTIRMA_TEKNIK_ANALIZ.md yok (ARASTIRMA_USTALAR.md var).

## 1) KORUMA — TAMAM
- Kaydedilmemiş iş (senaryo_defteri.csv +123 satır, .claude/launch.json) main'de commit edildi: `018907f`.
- Yedek proje dışına: `C:\Users\ozanalp\Documents\yatirim_paneli_yedek_20261218\` (tüm *.csv, *.json, rapor_*.md,
  olcum/sonuclar/*.json|csv). Bu yedek, karne [1] "veri kaybı 0" denetiminin karşılaştırma tabanıdır.
- CLAUDE.md: başa oturum kuralı + bu iş için iki kuralın geçersizliği; sona "Kullanıcı adıyla onaylamadan hiçbir özellik
  silinemez, gizlenemez." ve "yalnızca satır ekle".

## Kararlar (soru sormadan seçilenler)
- (boş)

## 2) BOS / CHoCH — TAMAM (kanıt: tests/test_piyasa_yapisi.py, 12 test)
- Yeni `piyasa_yapisi.py`: tek hesap. Tür kuralı `kirilim_turu()`; trader.yapi() kırılımı ve yapi_motoru (seriler, arz_bolgesi)
  türü artık buradan. Sinyal mantığı (RAPOR_33 ölçülen kural) değişmedi, yalnız etiket.
- Düzeltilen üç hata: tür kırılım günündeki yapıdan sabit; aşağı kırılım izleniyor; kararsız yapıda "KIRILIM".
- Ek düzeltme: yan yana eşit tepe/dip (aynı fiyat, ≤ n mum) tek pivot sayılıyor (eskiden yapı "yatay" çıkıyordu).
- Olay alanları: tarih, seviye, kapanış, hacim oranı, ATR gücü, geçerli mi, 3 günde (haftalıkta 3 haftada) geri döndü mü.
- Haftalık yalnız tamamlanmış haftalarla (son gün cuma değilse o hafta yok).
- 6 elle örnek: yükselişte BOS↑, yükselişte CHoCH↓, düşüşte CHoCH↑, düşüşte BOS↓, kararsızda KIRILIM, iğne sayılmaz.
- Gün gün ekleme: TUPRS/BIMAS/THYAO son 400 gün, her 7 günde kesilip tam veriyle karşılaştırıldı: geçmiş olay değişmiyor.
- Grafik: `tv_grafik` son 3 olayı (günlük+haftalık) kesik çizgi + ok + etiketle varsayılan çiziyor.
- Test değişikliği: tests/test_istek_denetimi.py eşit tepeli örnekte `in ("BOS","CHoCH")` yerine `== "KIRILIM"` (daha sıkı,
  şartname kuralı).

## 3) TEK MOTOR — TAMAM (kanıt: tests/test_tek_motor.py 11 test; AppTest ile TUPRS Özet açıldı)
- `analiz_motoru.py`: `analiz_et()` → tek `Analiz` nesnesi (a–k: piyasa, güç, sektör, yapı, seviyeler, hacim/oynaklık,
  kurulum, risk, uyarılar, benzer durumlar, bağlam; + derin: RSI/MACD yalnız bilgi).
- `analiz_ekran.py`: hesapsız sunum (ilk bakış, 6 bölümlü koç, grafik çizgileri, Telegram, PDF, kendi planını değerlendir).
- `anlatim_motoru.py`: en çok 8 cümle.
- Bağlananlar: Özet (en üstte ilk bakış + grafik + koç + kendi planı, eski içerik "Derin analiz" anahtarı altında),
  grafik (seviye çizgileri tarih ve dönüş sayısıyla, son 3 BOS/CHoCH), PDF (kurumsal_rapor başına "0. Analiz motoru"),
  Telegram (bildirim.mesaj'a "Analiz motoru" bölümü; gönderim hâlâ KAPALI).
- Güç listesi ay sonunda yenilenir (t'den önceki son ay sonu). Sektör: risk/sektor.py eşlemesi; 3'ten az hisse "yetersiz veri".
- Benzer durumlar: aynı günlük yapı + 200 gün ortalaması tarafı + 3 ay XU100'e göre işaret + kovalama durumu; yalnız t'ye
  kadarki veri (gelecek getirisi t'yi geçemez). Sonuç TUPRS/BIMAS'ta rastgele güne göre ≈ %0: avantaj görünmüyor.
- Bağlam: bilanço/temettü yalnız Yahoo info'dan; yoksa "veri yok". TUPRS rafineri marjı: veri yok.
- Canlı veri `olcum/onbellek_canli/` (18.12.2026'ya kadar, ayrı klasör; ölçüm önbelleğine dokunulmadı).
- Yeni motorun canlı defteri: `analiz_defteri.csv` (`python -m olcum.analiz_defteri`, yalnız ekler). 18.12.2026: 50 satır,
  25 BEKLE + 25 UZAK DUR, piyasa KIRMIZI olduğu için ŞARTLAR TAMAM yok.

## 4) KARAR — TAMAM (kanıt: test_tek_motor.py::test_karar_yasaklari, test_risk_elle_hesap)
- Hisse GÜÇLÜ (≥67) / ORTA / ZAYIF (<34) güç puanından. Giriş ŞARTLAR TAMAM / BEKLE / UZAK DUR.
- Yasaklar: piyasa KIRMIZI, ilk güçlü engele R/Ö < 1,5, destek sınanmamış, onay yok, kovalama, giriş > en fazla fiyat →
  ŞARTLAR TAMAM çıkamaz. BEKLE her zaman beklenen fiyatla.
- Güçlü + ŞARTLAR TAMAM değil → "Güçlü hisse, yanlış yer".
- İptal: kısa vade günlük kapanış (zarar kes), uzun vade haftalık kapanış (haftalık yapıyı bozan fiyat). Tek kaynak.
- Plan testi satırı: yeni kurulumlar henüz ölçülmedi; benzer eski türler RAPOR_28'de GEÇMEDİ (yazılıyor).
- Eşikler (67/34, 1,5, 1 ATR, 2 ATR, kalite 3) yeni ve HENÜZ ÖLÇÜLMEDİ.

## 5) ANLATIM VE EKRAN — KISMEN (kanıt: olcum/anlatim_tekrar.py; AppTest TUPRS)
- 8 cümle: ne oldu, anlamı, hisse gücü (en güçlü/zayıf parça + sektör), BOS/CHoCH, en önemli seviye ve nedeni, yukarı,
  aşağı, karşı argüman + ne beklenir. Terimler ilk geçtiğinde parantezle (ATR, R/Ö, BOS, CHoCH).
- Aynı cümle oranı (sayı ve kod çıkarılınca, 31 hisse, tüm çiftler): 31.03 %12,8 · 30.06 %10,3 · 30.09 %17,5 · 27.11 %10,7
  (ilk sürüm %34–39 idi; cümlelere hisseye özel nitel bilgi eklendi).
- İlk bakış sırası: iki karar, tek cümle, fiyat merdiveni, son BOS/CHoCH, iki senaryo, iptal; altında 6 bölümlü koç,
  "Kendi planını değerlendir", anlatım; kalanı "Derin analiz" anahtarı.
- Telefon (375 px) taşma denetimi: madde 7'de ekran görüntüsüyle.

## 6-7) Durum (18.12.2026, kullanım limiti doldu, oturum yarıda)
- 6: OZELLIKLER.json (21 özellik) + tests/test_ozellik_kaybi.py geçti; tablo KAYIP_OZELLIKLER.md. Gösterge anlatımı ekranda ama "Hesaplanamadı (TypeError)" veriyor: DÜZELTİLMEDİ.
- Ekran: TUPRS Özet/koç/telefon (375 px, yatay taşma 0), BIMAS Özet/koç ekran_goruntuleri/ içinde. BIMAS telefon görüntüsü ALINMADI.
- 12 analiz: olcum/sonuclar/analiz_12/. Kör sınav 2: 12/12 karar ve iptal doğru; anlaşılmayan noktalar (beklenen fiyatın iki anlamı, 67/34 eşiği görünmüyor, kısa iptal uzun iptalin altında vb.) KALDI.
- Karne (olcum/karne_analiz.py) arka planda yeniden koşuyordu; tamamlanan hisselerde fark 0, yasak 0. [7] gidip gelme oranı raporu sonuca bağlı: KONTROL EDİLMEDİ.
- Karne: 10/10 DEĞİL. Kanıtlı: [3], [6] (kısmi karne), [8] (%10-17,5). Kısmi: [1], [2], [4], [5], [9]. Bekleyen: [7], [10] (tam test sonrası).
- Kalan: karne sonucu, tam pytest, BIMAS telefon, kör sınav notlarının düzeltilmesi, gösterge anlatımı hatası.

## Karne turu sonucu (31 hisse x 250 gün = 7750 analiz, olcum/sonuclar/karne_analiz.json)
- [2] ekranlar arası fark 0. [4] yanlış rol 0, tarihsiz seviye 0. [5] gizli güçlü direnç 0, hesap farkı 0. [6] yasak ŞARTLAR TAMAM 0, fiyatsız BEKLE 0.
- [7] 0,1 ATR oynatmada karar değişen gün %0,71 (1550 günde 11). Gidip gelme: histerezisle %0,26 (20), histerezissiz %0,31 (24) -> histerezis düzeltmesi raporlandı.
- Karar dağılımı: BEKLE 5989, UZAK DUR 1753, ŞARTLAR TAMAM 8.

---

# GOREV_10 turu (19.12.2026)

GOREV_10.md geçerli, DUZELTME.md onun altında. Yama (`al_sinyali_ve_karne.patch`) 4 commit olarak uygulandı, dosyanın
kendisi commit edilmedi.

## Madde 2 ve 3: seviyeler ve alım yeri — kod TAMAM (kanıt: tests/test_seviye_kapi.py, 17 test; önce 17'si de kaldı)
- Seviye = fiyatın gerçekten döndüğü yer (sonraki 5 günde ters yönde en az 1 ATR). Bölge en çok 0,6 ATR geniş; en çok 2 destek
  ve 2 direnç; fiyattan en çok 3 ATR ya da %10 uzakta. Daha uzaktakiler yalnız "uzak seviyeler" satırında.
- Alım yeri iki kapıdan çıkar: geri çekilme ve kırılım. İkisi de uygun değilse "yok" denir, nedeni yazılır, fiyat uydurulmaz.
- Kazanç/zarar oranı artık masraf sonrası (her yönde binde 1,5 komisyon + 1 fiyat adımı).
- Histerezis (dünkü karara bakma) kaldırıldı: dünkü kararı bilen ekranla bilmeyen ekran farklı karar verebiliyordu.
- TUPRS kontrolü (18.12.2026, fiyat 347,50, ATR 12,52): direnç 358,00 ve 367,50; destek 324,50 ve 314,50; iki kapı da kapalı;
  BEKLE. Beklenen değerlerle farkların hepsi 1 ATR'nin altında.

### Değişen eski testler ve nedenleri
- tests/test_tek_motor.py `test_karar_yasaklari`: "BEKLE'de her zaman fiyat var" yerine "uygun alım yeri varsa fiyat var, yoksa
  ekranda, Telegram'da ve PDF'te açıkça 'yok' yazıyor" (GOREV_10 madde 3: fiyat uydurma yasağı).
- tests/test_tek_motor.py `test_risk_elle_hesap`: oran masraf sonrası formülle elle hesaplanıyor; brüt oran ayrı alanda ve o da
  denetleniyor; netin brütten küçük olması şart (daha sıkı).
- olcum/karne_analiz.py: aynı iki değişiklik. Ayrıca grafikte bölgenin iki kenarı değil tek ana çizgisi aranıyor (DUZELTME C9);
  uzaklık sınırını aşan ilk güçlü direnç "uzak seviyeler" satırında yazmıyorsa gizlenmiş sayılıyor; histerezissiz ikinci koşu
  kaldırıldı (histerezis yok); ±0,1 ATR denemesi endeksi de aynı güne kesiyor (yoksa "veri bayat" kararı çıkıyordu). Yeni
  sayaçlar: geniş seviye, uzak seviye, uzak alım, oranı düşük alım, üstte uzun iptal, çelişki kilidi.
- SARTNAME.md: yalnız "BEKLE'de fiyat yoksa yok der" ve net R/Ö satırları.

## Madde 4: karar, anlatım, ekran (DUZELTME C ve F) — kod TAMAM (kanıt: tests/test_ekranlar_ayni.py; önce 13'ü de kaldı)
- Tek liste `motor_liste.py`: Bugün sayfası, BIST 50 tarayıcısı ve hisse sayfası aynı motorun kararını gösteriyor. Akşam görevi
  `olcum/sonuclar/motor_kararlari.json` yazar (yalnız piyasa verisi; boş veri dünkü kaydı ezmez). Eski tarama "Eski tarama
  (ölçülmüş, geçmedi: gözlem)" başlığı altında duruyor, silinmedi.
- Ek bulgu: Bugün sayfasının piyasa ışığı ile motorunki 750 günün 287'sinde farklıydı. Motor artık Bugün'ün ışığını kullanıyor
  (kırmızı = BIST100 200 günlük ortalamasının altında; eskisinden sıkı). Sonuca göre seçilmedi, tek tanıma indirildi.
- Güç listesi canlıda yalnız BIST 50 (eskiden bir ekran 52, diğeri 50 hisse kullanıyordu). Sitede önbellek yoksa toplu indirme.
- Analiz sekmesi Özet'teki nesnenin aynısı; eski koç altta "eski motor" etiketiyle. PDF'in başında da aynı karar.
- Çelişki kilidi: fark varsa karar yerine "Veri çelişkisi" ve nedeni; kayıt olcum/sonuclar/celiski_kaydi.jsonl.
- Veri: kaynak, son veri tarihi, hata nedeni kartın altında; bayat veride "VERİ YETERSİZ".
- Bilanço tepkisi yalnız açıklanma gününden; panelde çekilen bilanço, temettü, haber ve dış etken motora ulaşıyor.
- "Güven %63" → "Teknik uyum puanı 63/100"; "Kalite puanı" → "Bilanço kalite skoru"; ikisinde de "kazanma olasılığı değildir".
- Değişen eski test: tests/test_aksam_gorevi.py (yeni dosya gönderim listesinde olduğu için örnek depoya o da eklendi; sıkılık aynı).
- Anlatım (karne 7): aşağı senaryo ile iptal tek cümlede; "BEKLE"de iki yönün kısa nedeni yazılıyor. Hisseler arası aynı cümle
  oranı %23–36'dan %7–14'e indi (sınır %20; `python -m olcum.anlatim_tekrar`). Cümleler en çok 109 kelime.
- 250 günlük karnenin yakaladığı iki motor hatası düzeltildi: (1) "geri test" artık kırılımdan SONRA alttan yaklaşma ister (30.09.2026'da
  seviyeyi o gün kıran hisselere de yazılıyordu); (2) alım bir kapıdan onaylanınca durumun adı o kapıdır (DOAS 05.08.2026).

## GOREV_10 madde 7, okuyucu 1. tur (19.12.2026)
- Kodu görmeyen ayrı okuyucu 12 analizi okudu: karar, neden, iptal fiyatı 12/12 doğru; ama 54 çelişki, 33 zor anlaşılan yer buldu. GEÇMEDİ.
- Düzeltildi (karar kuralı ve eşik değişmedi; yalnız metin, iki hesap ve denetim): direnç "dayanak" diye yazılıyordu; ay sonu ile bugünün
  getirileri tarihsiz yan yanaydı; aynı seviye iki sayıyla yazılıyordu (63,83 / 63,85); iki zarar kesin kime ait olduğu belli değildi;
  alım yerinin seviyesi merdivende yoktu; günlük limit kaybı giriş yerine bugünkü fiyattan hesaplanıyordu; kazanç/zarar oranının hangi
  fiyattan olduğu yanlış yazılıyordu (TCELL); "hacim uyumsuzluğu yok" ile "OBV uyumsuzluğu" yan yanaydı.
- Hepsini yakalayan test: tests/test_okuyucu.py (31 hisse, 4 tarih). Önce kaldı, sonra geçti.
- Değişen denetim: olcum/karne_analiz.py `yasak_mi`. Neden: 250 günlük karne TUPRS 05.06.2026'da 1 "yasak" saydı. Alım, sınanmış 229,00
  desteğine dayanıyordu; denetim ise fiyata en yakın (o gün aşılmış, alımın dayanmadığı) 235,20 seviyesine bakıyordu. Kural GOREV_10
  madde 3'teki gibi: en yakın güçlü VE sınanmış destek. Denetim bu desteği artık kendisi buluyor; uzaklık ve onay da denetleniyor.

## GOREV_10 madde 7, okuyucu 2. tur (19.12.2026)
- Yeni bir okuyucu: 12/12 doğru, çelişki 54'ten 4'e, zor 35. Sıfır olmadığı için GEÇMEDİ. 250 günlük karne aynı kodla: 7750 analiz, yasak 0.
- Düzeltildi: "hâlâ kırılım tarafında" yalnız fiyat arada hiç geri dönmediyse yazılır (ASELS); "altında kapanmadı" cümlesi bandın hangi
  ucu olduğunu yazar (ASELS, EREGL); güç cümlesi "kasım sonu sıralamasında" diye tarihli (KCHOL). Her biri testle (önce kaldı, sonra geçti).
- Zor yerlerden: kısaltmalar satırı, "ama" yalnız zıt iki şeyi bağlar, çok uzak yapı fiyatı notu, geri testin nedeni.
- Okuyucunun "veriden bakılmalı" dediği üç yer doğru çıktı (BIMAS 03.08 geniş gün; KCHOL 12.01'den beri 178,00 altı kapanış yok).

## GOREV_10 madde 7, okuyucu 3. tur (19.12.2026)
- Yeni okuyucu: 12/12 doğru, çelişki 1 (54 → 4 → 1). Üç denemede de sıfır olmadığı için madde GEÇMEDİ; nedeni: BIMAS 15.12'de 388,75
  direncinin üstünde kapanıp 16.12'de altına dönmüştü, motor "uyarı yok" diyordu. Motor yalnız son tepenin kırılmasına bakıyordu.
- Düzeltme: güçlü seviyede tutunamama artık uyarı ve zayıf nokta olarak yazılıyor. Karar kuralı DEĞİŞMEDİ: bu geniş tanım ölçülmediği
  için UZAK DUR üretmez, metin bunu açıkça söylüyor. İstenirse ayrı bir ölçümle (ön kayıtlı) denenebilir.
- Aynı turda: iptal fiyatının yeri yazılıyor, "denenmemiş" seviyeye "destek" denmiyor, gün içi kapanış yeri tek eşikten.
- Maddeye 4. okumayla geri dönülüyor.

## GOREV_10 karnesi, ilk yazım (19.12.2026, kod 4e54c62) — PUAN GERİ ÇEKİLDİ, aşağıdaki nota bakın
| # | Madde | Puan | Kanıt |
|---|---|---|---|
| 1 | Dar ve yakın seviye | 1 | 31 hisse × 250 gün, 7750 analiz: geniş 0, uzak 0 (karne_analiz.json, seviye_karnesi_yeni.json); 50 hissede de 0 |
| 2 | Gerçek seviye | 1 | Tarihsiz seviye 0; 6 grafikte gözle yanlış çizgi 0; TUPRS 358,00/367,50 ve 324,50/314,50 beklenene 1 ATR (12,52) içinde |
| 3 | Alım yeri | 1 | 1,5 ATR'den uzak 0, güçlü seviyeye dayanmayan 0; uygun yer yoksa "yok" (4346 gün) |
| 4 | Risk | 1 | BIMAS, EREGL, AEFES, TUPRS elle hesap = motor; 7750 analizde hesap farkı 0; net oranı 1,5 altı önerilen alım 0 |
| 5 | Çelişki yok | 1 | Ekranlar arası karar/fiyat farkı 0 (7750 analiz ve 50 hisse), çelişki kilidi 0 |
| 6 | Yasaklar | 1 | Yasak ŞARTLAR TAMAM 0; fiyatın üstünde uzun iptal 0; önbelleksiz sitede sahte "100 GÜÇLÜ" yok |
| 7 | Anlaşılırlık | 1 | 4. okumada geçti: 12/12 doğru, çelişki 0 (54 → 4 → 1 → 0); 3 yer "sınırda", aşağıda |
| 8 | Ekran | 1 | 375 px'te 6 ekranda taşma 0, hata 0; karar, alım yeri, zarar kes kaydırmadan görünüyor |
| 9 | Dürüstlük | 1 | Her kararın altında kanıt satırı; eski/yeni ölçüm aşağıda, kötü yanıyla |
| 10 | Sağlamlık | 1 | 739 test geçti, 14 atlandı, 0 kaldı (geleceği görme ve özellik kaybı testi dahil); yedekle 56 dosya aynı, 1'ine yalnız satır eklenmiş |

Ölçüm (7750 analiz), eski → yeni: geniş seviye 19463 → 0; uzak seviye 9385 → 0; çok uzak alım yeri 1876 → 0; dayanaksız alım yeri
61 → 0; fiyatın üstünde iptal 208 → 0; alım yerine 10 günde ulaşma %52,4 → %56,8; seviyeden dönme %39,3 → %39,7; rastgele fiyattan
dönme %39,3 → %39,4. SONUÇ: seviyeler rastgele bir fiyattan anlamlı biçimde iyi DEĞİL; kâr avantajı gösterilmedi.

Okuyucunun sınırda dediği yerler (çelişki saymadı, açık bırakıldı): BIMAS'ta eldeki hisse ile yeni alımın zarar kesi farklı (369,00 ve
363,75), nedeni yazmıyor; "sektör üç aydır önde" üç ayın toplamıdır, son ay geride olabilir (GARAN); EREGL'de alım yerine inilmesi günlük
yapıyı da bozar (metin bunu not ediyor). Öbür zor yerler: BOS/CHoCH ile "kırılım" farkı, 4–6. bölümlerin yoğunluğu.

Yapılmayan: main'e birleştirme (GOREV gereği); Telegram gönderimi kapalı; yeni iki alım kapısının kazancı ölçülmedi, bu yüzden gözlem.

### Puan neden geri çekildi (19.12.2026)
Karne yazıldıktan sonra kendi denetimimizde çelişki bulundu: TUPRS'ın PDF raporundaki anlatımı 360,25'teki direnci yazarken karar
cümlesi "yukarıda yakında güçlü direnç yok" diyordu. Okuyucuya verilen metinde PDF anlatımı yoktu, bu yüzden dört okumada da
görülmedi. Kök neden: karar cümlesi, alım kapısının neden YAZISINDA kelime arıyordu; yazı değişince eşleşme sessizce boşa düştü.
Düzeltme: kapılar nedeni kodla da veriyor (yok / denenmedi / uzak / hedefsiz / dar / hacimsiz), cümle koda bakıyor. Kararlar, fiyatlar
değişmedi. Yeni 3 test hatayı yakalıyor; okuyucu dosyalarına tek cümle ve PDF anlatımı da eklendi. Karne baştan koşuluyor.

### 5. okuma (PDF anlatımı dahil, kod 3099ae0): 12/12 doğru, kesin çelişki 0, sınırda 16
Sınırdakiler geçmiş sayılmadı, düzeltildi; karar, fiyat, eşik ve alım kuralı değişmedi, yalnız cümleler. En önemlisi gerçek yanlıştı:
ASELS 343,00 için "destek, aralıkta oradan döndü" deniyordu, oysa aralıktaki dönüş tepeydi (fiyat oradan düşmüş). Artık her senaryo
dönüşün yönünü yazıyor. Öbürleri: sektör farkı yüzde 1'den küçükse "başa baş"; yukarı senaryo kazanç yeri darsa söylüyor; alım yeri son
dibin altındaysa tek cümle ve PDF de uyarıyor; denenmemiş direnç merdivende yazıyor; aradaki hareketli direnç planda; iki zarar kesin
nedeni; karttaki güç notunun ayı; direnç uzaklığının bandın başına göre olduğu. Yakalayan 9 test eklendi (önce kaldıkları görüldü).
Kelime sınırı (110) artık güncel veriyle 50 hissede de test ediliyor. Değişen test: karar cümlesi testindeki "direncinden sonra yer dar"
kalıbı "üst uç üstünde yer dar" oldu; neden: fiyat bandın içindeyken bant çizgisi "yukarıda" sayılıyordu (OYAKC). Test gevşetilmedi.

## GOREV_10 KARNESİ, GEÇERLİ SONUÇ: 10/10 (19.12.2026, kod fcece5c; yukarıdaki ilk karnenin yerine geçer)
| # | Madde | Puan | Kanıt |
|---|---|---|---|
| 1 | Dar ve yakın seviye | 1 | 31 hisse × 250 gün = 7750 analiz: geniş 0, uzak 0; 50 hissede de 0 |
| 2 | Gerçek seviye | 1 | Tarihsiz seviye 0; 6 grafikte gözle yanlış çizgi 0 (bakış önceki turda; seviyeler o günden beri değişmedi); TUPRS 1 ATR (12,52) içinde |
| 3 | Alım yeri | 1 | 1,5 ATR'den uzak 0, dayanaksız 0; uygun yer yoksa "yok" (4346 analiz) |
| 4 | Risk | 1 | BIMAS, EREGL, AEFES, TUPRS elle hesap = motor; hesap farkı 0; net oranı 1,5 altı önerilen alım 0 |
| 5 | Çelişki yok | 1 | Ekranlar arası karar/fiyat farkı 0 (7750 analiz ve 50 hisse), kilit 0 |
| 6 | Yasaklar | 1 | Yasak ŞARTLAR TAMAM 0; fiyatın üstünde uzun iptal 0; önbelleksiz sitede sahte "100 GÜÇLÜ" yok |
| 7 | Anlaşılırlık | 1 | 6. okuma: karar, neden, iptal 12/12 doğru, çelişki 0, sınırda 6 (aşağıda). Turlar: 54 → 4 → 1 → 0 → 0 → 0 |
| 8 | Ekran | 1 | 375 px'te 6 ekranda taşma 0, hata 0; karar, alım yeri, zarar kes kaydırmadan görünüyor |
| 9 | Dürüstlük | 1 | Her kararın altında kanıt satırı; eski/yeni ölçüm ilk karnenin altında, son kodla birebir aynı çıktı |
| 10 | Sağlamlık | 1 | 751 test geçti, 14 atlandı (test PostgreSQL sunucusu yok), 0 kaldı; yedekle 56 dosya aynı, 1'ine yalnız satır eklenmiş |

6. okumada "sınırda" denen, çelişki sayılmayan 6 yer açık bırakıldı:
- BIMAS: 03.08'de iki seviyeden aynı gün dönüş. Veride doğru: en yüksek 390,14, en düşük 371,87.
- KCHOL: 178,00 altında kapanış yok ama 09.03'te 172,90'dan dönüş var. Veride doğru: iniş yalnız gün içinde, kapanış 181,03.
- KCHOL: GÜÇLÜ notu kasım sonuna ait, bugün endeksin biraz gerisinde. Kartta ayı yazıyor.
- ASELS: giriş payı 0,25 TL; plan neredeyse uygulanamaz, yalnız koç bölümü söylüyor.
- EREGL: alım yerine inilmesi günlük yapıyı da bozar; kart, tek cümle ve PDF uyarıyor.
- SASA: "iki direnç çok yakın" birbirine yakın demek; "yakında direnç yok" ise fiyata yakın demek.

Kalan sınır: 10/10 karnenin puanıdır, kazanç kanıtı değildir. Seviyelerden dönme %39,7, rastgele fiyattan %39,4; alım kapıları ölçülmedi.

## Karne 8 yeniden açıldı (19–20.12.2026): puan GERİ ÇEKİLDİ
Önceki "10/10" yanlıştı. Aynı dönüş günleri, 300 analizin 232'sinde hem şart listesinde hem fiyat merdiveninde yazıyordu; eski karne
yalnız kelime sayısına ve taşmaya bakıyordu. Düzeltmeden sonra okuyucu yeni tekrarlar buldu (güç/piyasa cümlesi, dar yer, hacim, "destek
yok", UZAK DUR uyarısı, ara direnç). Madde üç denemede geçmedi, GOREV'in söylediği gibi dönülüp sürdürüldü.

Ölçüt, son okumadan ÖNCE yazıldı: madde 8'in "aynı bilgi iki kez yazmaz" şartı, kör okuyucunun "yeni bilgi EKLEMEDEN yineliyor" dediği
bulgu 0 ise tutmuş sayılır. Bir fiyatın adını yeniden anıp yeni bilgi eklemek (oran, tarih, dönüş nedeni) tekrar sayılmaz.

---

# TEPKİ MOTORU turu (20.12.2026, Claude sohbetinden)

Kullanıcı isteği: teknik analiz zayıf; kısa vadeli alım sinyalleri ve tepki noktaları, iyi belirlenmiş alım yerleri; trader koçunun
gereksiz anlatımı sadeleşsin, fonksiyon silinmesin. Kullanıcı bu sadeleştirmeyi adıyla istedi (CLAUDE.md "gizleme" kuralı için onay).

## Teşhis (BIMAS 18.12.2026, fiyat 390,50, ATR 10,6)
- Kırılım kapısı en yakın direnci (393-395, 4 gün üst üste denendi) atlayıp %7 yukarıdaki 417,75'i alım yeri gösteriyordu: kapı,
  hedefi hemen üstteki 402'ye koyunca oran 1,5'in altında kalıyor, bir sonraki dirence geçiyordu.
- Geri çekilme kapısı yalnız dönüş seviyelerine bakıyordu. 376-381'de EMA20, SMA50, SMA200, 07.12 dibinden AVWAP, kırılan 378 tepesi ve
  hacim profilinin en yoğun bölgesi üst üste geliyor; motor bunları ayrı ayrı "zayıf/hareketli" yazıyor, alım yeri saymıyordu.
- Son 3 gün tepeler 393-395'te, dipler yükseliyor (379,50 -> 383,75 -> 389,50): tavana yapışma. Motor "onay yok" diyordu.

## Yapılan (karar kuralı DEĞİŞMEDİ; mevcut kart, kapılar, eşikler aynı)
- Yeni `tepki_motoru.py`: tepki bölgeleri (8 araç çakışması, 0,5 ATR), sıkışma/tavana yapışma, kısa vade iki plan (tepki alımı,
  tetik alımı); her birinde giriş, zarar kes (en az 1 ATR; tetikte en çok 1,5 ATR), iki hedef, net oran, ölçüm etiketi.
- `analiz_motoru.Analiz.kisa_vade` alanı (analiz_et sonunda; hata verirse boş kalır, eski analiz etkilenmez).
- `analiz_ekran` (dosya sonuna): `teknik_puan` (10 üzerinden, 5 alt puan, açık formül, "kazanma olasılığı değildir"), `koc_kisa`
  (5 satır), `kisa_vade_html` (puan + KISA VADE + TEPKİ YERLERİ + UZUN VADE + koç), `tepki_cizgileri` (grafik). Eskiler aynen duruyor.
- `yatirim_paneli.analiz_ilk_bakis`: kartın altına yeni kutu; grafiğe TEPKİ ve TETİK çizgileri; 6 bölümlü koç açılır bölmeye alındı
  (silinmedi). Silinen fonksiyon: 0 (ast karşılaştırması, 3 dosya).
- Ölçüm `olcum/tepki_testi.py` (ön kayıtlı, 31 hisse, 2018-2023 geliştirme / 2024-2025.12.10 doğrulama, son sınava bakılmadı,
  maliyet dahil, her olaya 10 rastgele günlük kontrol). Sonuç `olcum/sonuclar/tepki_testi.json` + `.csv`.
- Test: `tests/test_tepki_motoru.py` (7 test).

## Ölçüm sonucu: İKİ KURULUM DA GEÇMEDİ -> ekranda "gözlem", AL demiyor
| kurulum_süzgeç | gel. n | gel. ort R | gel. kontrol | doğ. n | doğ. ort R | doğ. kontrol | sonuç |
|---|---|---|---|---|---|---|---|
| tepki_hepsi | 1081 | -0.203 | -0.129 | 327 | -0.067 | -0.094 | geçmedi |
| tepki_uygun | 169 | -0.152 | -0.0 | 39 | 0.054 | -0.102 | geçmedi |
| tepki_trend | 151 | -0.156 | 0.01 | 29 | 0.143 | -0.121 | geçmedi |
| tepki_trend_piyasa | 137 | -0.188 | 0.024 | 19 | 0.065 | -0.115 | geçmedi |
| tetik_hepsi | 2493 | 0.056 | -0.017 | 843 | -0.02 | -0.012 | geçmedi |
| tetik_uygun | 1712 | 0.129 | 0.011 | 578 | -0.034 | 0.005 | geçmedi |
| tetik_trend | 1245 | 0.111 | 0.017 | 327 | -0.054 | 0.021 | geçmedi |
| tetik_trend_piyasa | 1133 | 0.11 | 0.02 | 278 | -0.057 | 0.025 | geçmedi |

Tetik (kırılım) geliştirmede kontrolden iyi (+0,12 R), doğrulamada kayboluyor. Tepki alımı geliştirmede kontrolden kötü.
RAPOR_28'deki "kırılımda alım geçmedi" bulgusuyla uyumlu. Seviyeler harita olarak (nerede izlenir, zarar kes nerede) kullanılabilir.

## Not (eş zamanlı çalışma)
Bu tur, Claude Code aynı anda DURUM/analiz_ekran/analiz_motoru üzerinde çalışırken yapıldı; değişiklikler en son sürümlerin ÜSTÜNE
eklendi (analiz_motoru: 1 alan + 5 satır; analiz_ekran: dosya sonuna 4 yeni fonksiyon; yatirim_paneli: analiz_ilk_bakis içinde 3 yer).

## Kalan / denetlenmedi
- Önbellek (olcum/onbellek) bulut ortamında yoktu: test_okuyucu, test_ekranlar_ayni ve önbellekli testler ATLANDI. Bilgisayarda
  `python -m pytest -q` çalıştırılmalı.
- Streamlit ekranı canlı açılıp bakılmadı (yalnız py_compile ve HTML metni). Telefon (375 px) görünümü bakılmadı.

## TEPKİ MOTORU 2. tur (20.12.2026): kısa/uzun vade ayrı sekme, senaryo ağacı
- Yeni `vade_ekran.py` (sunum) ve `uzun_vade.py` (Weinstein evresi, 7 maddelik Minervini trend şablonu, 52 haftalık konum, göreli güç,
  haftalık seviyeler, haftalık kapanışa göre 3 senaryo; uzak iptalde 30 haftalık ortalama pratik çıkış). Kaynak: ARASTIRMA_USTALAR.md.
- `tepki_motoru.senaryo_agaci`: YUKARI (tetik kırılırsa) / AŞAĞI (tepki yerine inerse) / ARADA (bekle) dalları; her dalda kapanış koşulu,
  eylem, giriş, zarar kes, iki hedef, oran, adet (%1 risk; borsa kırmızıyken yarım), alt dallar (hacimsiz kırılım, sahte kırılım,
  kovalama, bölgede kırmızı kapanış, bölge kırılırsa sıradaki yer) ve işlem yönetimi (1R'de zarar kesi girişe çek, hedef1'de yarısını sat,
  kalanı 2 günlük dibin altında iz süren zarar kes, 10 günde çık). Turtle/Minervini çıkış mantığı; kurallar yine "gözlem" (ölçüm geçmedi).
- `yatirim_paneli.analiz_ilk_bakis`: grafiğin altında iki sekme: "Kısa vade (1-10 gün): senaryolar" (puan + senaryo ağacı) ve
  "Uzun vade (haftalar-aylar)". 1. turda kartın altına konan kutu kaldırıldı (fonksiyonu `analiz_ekran.kisa_vade_html` duruyor).
- Kanıt: tests/test_tepki_motoru.py 12 test geçti; Streamlit AppTest ile BIMAS sayfası hatasız açıldı, iki sekme ve içerik görüldü.
  Silinen fonksiyon 0. Telefon görünümü bakılmadı.

- 3. tur (20.12.2026, 12:20): Kullanıcı "fonksiyon silme" diye uyardı. Neden: 2. turda 6 bölümlü koç kapalı açılır bölmeye alınmıştı ve
  1. turda kartın altına konan kutu (5 satırlık koç dahil) kaldırılmıştı; fonksiyon silinmemişti ama ekranda görünmüyordu. Düzeltme:
  "Trader koçu" başlığı ve 6 bölüm yeniden açık; 5 satırlık koç Kısa vade sekmesinde. Yeni test `test_ozellikler_ekranda_duruyor`:
  hisse sayfası analiz_karti, grafik, tepki çizgileri, ayrıntı kartı, 6 bölümlü koç, kendi planı, puan, kısa ve uzun vade çağrılarını
  içermezse KALIR. Ayrıca: kartın altına kart ile kısa vade seviyelerinin farkını söyleyen not; fiyatlar fiyat adımına yuvarlı (399,98 → 400,00;
  testli); evre kuralı düzeltildi (yatay ortalamada nereden geldiğine bakar; BIMAS 3. evre + "trend şablonu güçlü ama ortalama yataylaştı" notu);
  Kısa vade sekmesine BIST100 satırı.

- 4. tur (20.12.2026, 12:35) kendi kendini sınama: 52 hissenin hepsinde kısa/uzun vade hatasız üretildi; zarar kes < 1 ATR 0, fiyat adımı
  dışı fiyat 0, hedef ≤ giriş 0, tepki fiyatın üstünde / tetik altında 0, %8'den uzak alım 0, "hesaplanamadı" 0, evre-şablon çelişkisi 0.
  43/52 hissede en az bir kısa vade planı, 29'unda oranı yeterli plan; 9'unda plan yok (yakında güçlü seviye yok). Ekran metni ortalama
  568 kelime (en çok 791): sıfır bilgili okur için UZUN.
  3. ön kayıtlı süzgeç "guclu_hisse" (RS63 ilk %30) ölçüldü: GEÇMEDİ. Tepki alımı güçlü hissede doğrulamada +0,19 R (trendle +0,32 R, n=23)
  ama geliştirmede eksi; tetik güçlü hissede geliştirmede +0,13 R, doğrulamada −0,11 R. Kurallar "gözlem" kalıyor.

- 5. tur (20.12.2026, 12:45): Kullanıcı: "kelimeleri sil, net söyle, YouTube analisti gibi". Kısa vade sekmesinin üstünde artık 6-8 satırlık
  analist özeti (`vade_ekran.analist_html`): fiyat + puan + görünüm, 🟢 destek, 🔴 direnç, ✅ AL şartı (hedef, stop), ❌ bozulma, ⏸ arada bekle,
  🛑 elindeyse çık. Uzun vade sekmesinde 5 satırlık özet (`uzun_analist_html`). Eski ayrıntı (puan dökümü, senaryo ağacı, 5 satırlık koç,
  tepki yerleri, evre, trend şablonu) SİLİNMEDİ: her sekmede "Ayrıntı" açılır bölmesinde. Grafik ve 6 bölümlü koç aynen açık.
  Kartın altındaki not tek satıra indi.
- Canlı defter: `olcum/kisa_vade_defteri.py` (append-only `kisa_vade_defteri.csv`, karne `olcum/sonuclar/kisa_vade_karnesi.json`);
  akşam görevine (`olcum/gunluk_defter.main` sonunda, try içinde) bağlandı. İlk kayıt: 18.12.2026, 59 plan. En az 30 sonuç olmadan karar yok.
- 6. tur (20.12.2026, 12:50): TRADER > Analist karnesi'ne "Uygulama o gün" sütunu ve "Analist ve uygulama karşılaştırması" tablosu
  (`tepki_motoru.analist_karsilastir`: analistin giriş fiyatı, o güne kadarki veriyle uygulamanın tepki/tetik/destek/direnç seviyesiyle
  aynı yerde mi). Analistin kazandığı ama uygulamada seviye olmayan çağrılar, uygulamanın kaçırdığı seviye türünü gösterecek. Eski tablo ve
  kanal karnesi aynen duruyor. AppTest örnek çağrılarla hatasız.
- 7. tur (20.12.2026, 13:00) tutarlılık: sohbetteki analist yorumu ile uygulama aynı kuralla konuşsun diye: (1) geniş tepki kümesinde
  en çok aracın sığdığı 0,5 ATR'lik pencere bölge olur (BIMAS 371–378,75 → 375–378,75); (2) tepki alımı en kalabalık güçlü bölgeden;
  (3) hedef yalnız gerçek seviye (dönüş/eski tepe/≥2 araç; yalnız Fibonacci hedef olmaz); (4) kısmi çıkış oranı (yarısı hedef1, yarısı
  hedef2): ≥1,5 uygun ✅, 1,0–1,5 zayıf ⚠️ (yarım lot), <1,0 değmez ⛔; (5) analist özeti sayfanın en üstünde (çelişki kilidi yoksa).
  Ölçüm yeniden koşuldu (kural değişti, yeniden ölçüm veri madenciliği riskini artırır, not edildi): hâlâ GEÇMEDİ. tetik_uygun
  geliştirme +0,19 R (kontrol +0,04), doğrulama +0,08 R (kontrol +0,07): doğrulamada fark yok.
- 8. tur (20.12.2026, 13:10) grafik sadeliği (kullanıcı isteği, YouTube analisti grafiğiyle karşılaştırma sonrası): hisse sayfası grafiği
  varsayılan olarak SADE: en çok 4 etiket (ALIM BÖLGESİ bandı, TETİK, 2 DİRENÇ; 0,35 ATR'den yakın çizgiler tek etikette birleşir),
  ortalamalar + Bollinger (`tv_grafik(bollinger=True)`, varsayılan False: başka ekran değişmedi), yalnız en son BOS/CHoCH. Stop, hedef, iptal
  yorumda (analist özeti). "Grafikte tüm çizgiler" anahtarı eski görünümü AYNEN gösterir (son 3 BOS/CHoCH, dönüş günleri, iptal; silinmedi).
  Not: SARTNAME 2'deki "son 3 BOS/CHoCH varsayılan görünümde" şartı kullanıcı isteğiyle sade görünümde 1'e indi; tam görünüm anahtarda.
  Analist özetine 📈 momentum satırı (RSI, MACD histogramı ve yönü, Bollinger; yalnız yorum, karara girmez).
  Test: `test_sade_grafik_en_cok_4_etiket_ve_cakismaz`. AppTest iki görünümde hatasız. Grafiğin kendisi (JS) bulutta çizilemedi, gözle bakılmadı.

## 21.12.2026 — TradingView formülleri ve Codex-1 grafiği (Claude, kullanıcı isteği)
- Gösterge denetimi (50 hisse, Pine tanımlarıyla): SMA 20/50/200, RSI 14, MACD zaten aynıydı. Bollinger yanlıştı (OYAKC 18,45
  yerine 33,40); `gostergeler.bollinger` artık tek kaynak: her pencere ayrı, bölen 20. ATR bilerek değişmedi (20/14 günlük basit
  ortalama; ölçülmüş stop kuralları buna bağlı, TradingView'in RMA'sından en çok fiyatın %1,1'i kadar farklı).
- `tepki_motoru`: üst üste binen bantlar birleşir (`_ayrik`), yön yuvarlanmış sınıra göre, hedef1 ≤ hedef2. Defter etiketi v2.
  Ana karar kuralı (`analiz_motoru.karar`) DEĞİŞMEDİ; tepki/tetik hâlâ yalnız gözlem.
- `vade_ekran.grafik_sade`: en yakın direnç zayıf da olsa çizilir.
- Codex-1'den alınanlar: trader_grafik(.html), grafik_analizi, kisa_vade_grafik, trader_ozet/teknik/teyit, klasik_okuma,
  islem_kalitesi, analist, acilis_riski, tv_* (Lightweight Charts, lisansıyla). Hisse sayfasının en üstünde, güncel veriyle.
  Eski grafik, analist özeti ve diğer bütün bölümler altında duruyor. Codex klasörleri değiştirilmedi.
- Uyarı: seviye keşif sınamasında (45 hisse, ~2 yıl) destek/direnç rastgele seviyeden iyi çıkmadı (%46,6'ya karşı %51,9).
- Testler: tests/test_trader_grafik.py (yeni); test_eskiyle_ayni.py'de yalnız Bollinger karşılaştırması TradingView tanımına çevrildi.
- Aynı gün ek: `analist_grafik.py` + hisse sayfasında kapalı "Analist görünümü" bölümü. Ham fiyat (temettü düzeltmesiz), SMA 20/50/100/200,
  Kaufman 21 (0.666/0.0645), Bollinger, RSI, MACD; kullanıcının gönderdiği TradingView ekranıyla TUPRS 21.12 değerleri aynı.
  Yalnız çizim: karar, seviye ve defter temettü düzeltmeli fiyatla hesaplanmaya devam eder (SMA200 309,19 yerine 305,25 görünür).
- Aynı gün ek 2: analist özetine "Ortalamalar" satırı (`analist_grafik.yorum`): Kaufman 21, 50/100/200 günlük; yalnız bilgi, karara girmez.
- Aynı gün ek 3: `analist_yorum.py` + hisse sayfasında otomatik "Analist yorumu" (anlatım + plan tablosu, BIST hisseleri). Oranlar masraf sonrası,
  zarar kes `tepki_motoru._zk`. Güçlü destek yoksa plan yazılmaz (21.12: 50 hissenin 26'sı plansız). Yalnız yorum: karara ve deftere girmez, avantajı ölçülmedi.
- Aynı gün ek 4: "Analist yorumu"na haftalık/günlük yön, güç sırası, sektör, üç senaryo (yukarı/geri çekilme/aşağı), oran 1,5 için en yüksek giriş ve
  grafik dışı bilgi satırı eklendi. Hepsi motorun hazır hesaplarından; karar kuralı aynı.
- Aynı gün ek 5: Kaufman 21 ölçüldü (PLAN.md 45, ön kayıt bc322cb, RAPOR_36): GEÇMEDİ. Destek planları yeniden ölçülmedi, RAPOR_26/27/28/34
  zaten geçmemişti. "Analist yorumu"na bu sonuçları yazan "Kanıt" satırı eklendi; karar kuralı aynı.
- Aynı gün ek 6: analist planı canlı defteri (`olcum/analist_defteri.py`, `analist_plan_defteri.csv`, PLAN.md 46, ön kayıt 265085a). Akşam görevi yazar;
  karne "Analist yorumu" kutusunda. HATA DÜZELTİLDİ: kısa vade defteri 18.12'de kalmış arşivi okuyordu, akşam görevi arşivi yenilemiyordu; artık iki
  defter de o akşam indirilen taze veriyle çalışır, taze veri yoksa hiç yazmaz. `olcum/onbellek_canli` hâlâ 18.12.2026'da (elle yenilenir).
- Aynı gün ek 7: `olcum/analist_sayim.py` (kaba sayım, ön kayıtlı test değil): 615 planın %26'sı önce hedefe, %63'ü önce zarar kese; rastgele %30 / %60.
  "Kanıt" satırı bunu `olcum/sonuclar/analist_sayim.json`'dan okur.
- Aynı gün ek 8 (Claude, sohbet): hisse sayfasının EN ÜSTÜNE "20 saniyede" kartı (`yirmi_saniye.py`, `yatirim_paneli.yirmi_saniye_karti`): en çok 75 kelimelik
  anlatım, "Sesli dinle", senaryo oklu grafik, üç plan kutusu (giriş, stop, iki satış yeri, adet), haftalık cümle, 7 ışık + 3 uyarı (`kontrol_listesi.py`).
  Seviyeler `a.kisa_vade` ve `uzun_vade`den; `a.karar` DEĞİŞMEDİ, hiçbir bölüm silinmedi. UZAK DUR kararında alım planı yazmaz.
- Kontrol listesi ölçüldü (ön kayıtlı, RAPOR_37): GEÇMEDİ. 6-7 ışık iki dönemde de hafif artıda ama rastgeleden farkı 0,10 R'nin altında. Ekranda yazıyor.
- Test: tests/test_yirmi_saniye.py. Bulutta yalnız ilgili testler koştu; tam `python -m pytest -q` bilgisayarda çalıştırılmadı.
- Aynı gün ek 9 (Claude, sohbet; kullanıcı itirazı: "324'e nasıl çekilsin", "ara/ana, güç ve teknikler görünsün"): yeni `seviye_haritasi.py`. 14 teknik tek
  listede, her seviye ANA/ARA + 4 güç sınıfı + teknikleriyle. 20 saniye kartının planları artık buradan: geri çekilme en çok 1,25 ATR, hedefler en çok 3 ve 4 ATR.
  Kart: seviye tablosu, bütün ortalamalar + Bollinger grafikte, "Göstergeler ne diyor" (RSI, MACD, Bollinger, hacim). `a.karar`, `tepki_motoru` ve eski bölümler AYNI;
  kart ile eski bölümlerin sayıları farklı olabilir, kartta yazıyor. Ölçüm: RAPOR_38, GEÇMEDİ (oranı uygun planlar umut verici, kanıt değil).
- Aynı gün ek 10 (Claude Code, bilgisayarda denetim; ek 9 ile aynı anda çalışıldı, onun değişiklikleri korundu): kartta testi geçmemiş planlar "ALIM PLANI"
  diye yazılıyordu, "GÖZLEM" oldu; eldeki hissenin çıkışı ile yeni girişin stopu farklıysa nedeni yazıyor; 1.000 TL üstü fiyatın noktasını bozan hata
  düzeldi. 3 yeni test. RAPOR_37 49 hisseyle yinelendi: yine GEÇMEDİ, daha zayıf (6-7 ışık 2024-2025'te rastgeleden yalnız +0,005 R iyi).
  Kart canlı veriyle TUPRS'ta gözle görüldü; 375 px'te taşma 0. `a.karar` DEĞİŞMEDİ.
- Tam test (21.12.2026 23:15, ek 9 ve ek 10 birlikte, bilgisayarda): 816 geçti, 14 atlandı, 0 kaldı. Defterlerde silinen satır 0. Commit edilmedi.

---

# KURUM motoru (21-22.12.2026 gecesi, bitti)
Kullanıcı sıfırdan, tek kararlı teknik + temel motor istedi. Kod `kurum/`, madde madde durum `KURUM_SARTNAME.md`, sonuçlar `olcum/RAPOR_39_KURUM.md`.
Ön kayıtlar: `e6ff790`, `82f0e00`, `7426ee5`, `08000e4`. Eski motorlar, sekmeler ve "20 saniyede" kartı AYNEN duruyor; `a.karar` DEĞİŞMEDİ.
- 22.12.2026 kullanıcı isteği "özet ve teknik beraber gözüksün": Teknik ayrı düğme değil; "Özet + Teknik" sayfasında üstte Teknik, altta önceki Özet.
  İki "toplam para" kutusu birbirine bağlı. Ayrışırlarsa Teknik esas alınır diye yazar. Temel ayrı görünüm olarak kaldı.
- Hisse sayfasında iki yeni görünüm: "Teknik" (tek karar, kısa yorum, grafik, senaryolar, 16 bölüm) ve "Temel" (BIST 50; emsal karşılaştırması).
- Alım kuralı GEÇMEDİ: ekranda AL yazmaz, GÖZLEM yazar. UZAK DUR uyarısı geçti ama farkı küçük. Eşikleri oynatıp yeniden ölçme.
- Canlı defter: `kurum_defteri.csv` + `olcum/kurum_defteri.py`; `analist_defteri.aksam` çağırır, temel veriyi de 6 günde bir yeniler. İlk satırı ilk akşam görevi yazar.
- Panelde ayrıca: başlıkta veri bugüne ait değilse tarih yazar; uyarı kutusundaki simgeler yazı olarak görünüyordu, düzeldi.
- Sınır: Yahoo son kapanışı gece boş verebiliyor; Teknik ekranı bunu söyler ve bir önceki güne göre okur.
- Kendi puanı 73 / 100 (gerekçeleri raporda). Sıradaki iş yeni gösterge değil, canlı defterin dolmasını beklemek.
- 22.12.2026 şartname denetimi: 252 / 255 madde (tablo `KURUM_SARTNAME.md`). Eklenenler: flama, üçüncü hedef, günlük %10 sınır ve tavan/taban kilidi, sığ hisse uyarısı,
  "Sorular ve kısa cevaplar" (`kurum/sorular.py`), işlem yapmama nedenleri, grafikte Kanal ve Likidite katmanları, VWAP bandı, değer alanı.
- 22.12.2026 (RAPOR_42): okuma denetimi. Seviye sayımı artık yönüyle (`seviye._dokunus`), "kaç gündür 50 günlük" ekrandaki ortalamayla, BOS uyum puanından çıktı (katman ve açıklama duruyor),
  uzak/dar fiyatlar yorumda söyleniyor (`motor._yollar`). Yorum cümleleri sınandı (`olcum/yorum_testi.py`): ana yön, kısa yön, momentum sözü geçti; koşullu cümleler geçmedi. Kendi puanı 77 / 100.
- 22.12.2026 (RAPOR_41): şartname ikinci kez okundu, altı eksik tamamlandı; `kurum/anlatim.py` (1 dakikalık anlatım + 13 adımlık karar zinciri), grafikte "Analist" düğmesi,
  sektör endeksi (Banka, Sınai), günlük-saatlik veri karşılaştırması, bir yıldan eski seviyeler. Göstergeler TradingView ekranıyla aynı (otomatik test, `tests/veri/`).
  19 seviye kaynağı tek tek sınandı: HİÇBİRİ geçmedi (Kaufman dahil); seviye ağırlıkları sabit, yeniden oynatma. Kendi puanı 76 / 100.
- 22.12.2026 kullanıcı isteği (RAPOR_40): seviye motoru v2 (`teknik.SURUM = 2`; ara dönüş + hacim yığılması), grafik TradingView Lightweight Charts altyapısında
  (`kurum/grafik.html`; Sade / Hepsi açık / Katmanlar, hiçbir katman silinmedi), tek birincil senaryo (`motor._yollar`), kontrol listesi (`kurum/saglama.py`),
  anlık veri (`veri.canli_gun`, `veri.canli_ekle`; seansta fiyat dakikada bir yenilenir). Ölçüm: seviyeler rastgele çizgiden iyi değil; yüzdeler grafikten kalktı.
  Canlı defter sürümü "kurum-v2". RAPOR_39 v1 seviyeleriyle ölçüldü (`kurum_testi.v1`).
- Ek ölçüm (PLAN.md 49, `olcum/kurum_ek.py`): benzer gün ihtimali GEÇMEDİ, ekranda yok. Haftalık mum ve 10/40 gün tutma AL kuralını düzeltmedi.

# Otonom tur (22.12.2026, 08:40–15:55, bitti, 51 tur): ayrıntısı LOOP_STATE.md'de
- Kapsam: `kurum/` artık ABD hisseleri, altın ve gümüşte de çalışır (`kurum/pazar.py`); Bugün sayfasında BIST 50 Teknik listesi (`kurum/liste.py`). ABD sınavı: RAPOR_43, hiçbiri geçmedi → GÖZLEM.
- Veri: `veri.canli_gun` açılıştan önce son işlem gününü kaybetmiyor, önceki kapanış `chartPreviousClose`; `veri.bolunme_duzelt` kaynağa işlenmemiş bölünmeyi düzeltir; `olcum/analist_defteri._eksik_gun` akşam kaydını eksik günde kurtarır.
- Temel: büyüme "son çeyrek" (yıllık değil); serbest nakit akışı çeyreklik tablodan (`temel_veri.serbest_nakit`), Yahoo özet alanı kullanılmaz; çelişen kâr/satış rakamı uyarılır.
- Yorum: kısa ve uzun yorum aynı fiyatı ve aynı yeri söyler; hacim yönü tek kaynaktan (`yorum.hacim_soz`); formasyonlarda öncesinde trend, toplam eğim ve "hedef zaten görüldü" denetimi.
- Yeni kalıcı testler: test_yorum_dogrulugu, test_plan_hesabi, test_kurum_temel_yorum, test_kurum_pazar.
- Hacim: Yahoo'nun BIST günlük hacmi 2^30'da taşıyor (SASA, CANTE, HEKTS, ISCTR); `veri.hacim_duzelt` saatlik toplamla geri koyar. Eski ölçümler bu dört hissede bozuk hacimle yapıldı, yeniden koşulmadı.
- Sermaye artırımı yarım işlenen 10 hisse (`veri.kaynak_duzelt`), taban/tavan yakınlığı (`kurum/anlik.py`), çöken hissede "veri yetersiz", destek kaybı bölgenin alt kenarında.
- Göreli güç listede, defterde ve sayfada aynı hesap (temettüsü düzeltilmiş). Bugün listesi ile hisse sayfası aynı kararı verir; farklı çıkarsa hata vardır.
- Son durum: 968 test geçti, 14 atlandı; 1.339 ve 1.668 analizlik iki taramada sorun 0. Karar kuralı, eşik ve seviye ağırlığı DEĞİŞMEDİ; GitHub'a gönderilmedi.
- Sıradaki: `kurum_defteri.csv` ilk kez 22.12.2026 akşamı yazılacak; ertesi sabah 50 satır var mı bak.

## 22.12.2026 · Yakın geri çekilme planı (kullanıcı isteği)
- Asıl geri çekilme planı uzaktayken yakındaki ara desteğe ayrı plan: `teknik.gecerli_yakin`, `motor._yakin_plan` → `senaryo["yakin"]`, `yollar["yakin"]`. Kart, grafik seçeneği, kısa yorum, anlatım ve "Yakındaki desteğe çekilirse" cümlesi aynı fiyatları yazar.
- Yalnız BIST'te, ana yön yukarı ve karar BEKLE iken çıkar. Karar kuralı, canlı defter, asıl planlar ve birincil senaryo değişmedi (50 hissede eski çıktı birebir aynı).
- Ölçüm GEÇMEDİ (RAPOR_44, PLAN.md 54); kartta ve metinde yazıyor. TUPRS: giriş 342,75, stop 330,75, satış 363 ve 391,50.

## 22.12.2026 · Elle çizim ile motor karşılaştırması (18.12 kapanışı, motora bakmadan)
- SISE, EREGL, TCELL: yön ve "yeni alım yok" sonucu 3/3 aynı. 18 seviyemden 14'ü motorda 0,25 ATR içinde; birebir örtüşme 11/18, rastgele konan bant da yaklaşık %55 örtüşüyor, yani örtüşme kanıt değildir.
- Motorun kaçırdığı: son 1–2 haftada oluşan taban (TCELL 79–80, EREGL 29,40–29,90). Tepe/dip onayı beklediği için geç görüyor. Henüz değiştirilmedi.
- Bilinen plan eksikleri: kart stopu "kapanış" diyor, sınav gün içi değmeyle ölçtü; ilk satıştan sonrası, 20 gün sınırı ve bilanço uyarısı kartta yok. Kullanıcıya soruldu.
- Yorum: tutmayan kırılımın yönü artık yazıyor ("30,16 altına sarkma tutmadı").

## 22.12.2026 · Yeni taban ve İşlem planı kartı (kullanıcı onayıyla)
- Yeni taban: `teknik.yeni_taban` → `a["yeni_taban"]`; grafikte "Yeni taban" katmanı (kesikli kutu), kısa yorum, anlatım ve "Kritik destek ve dirençler". Ölçüm TUTMADI (RAPOR_45); karar ve planlar buna dayanmaz.
- İşlem planı kartı: `kurum/islem_plani.py` (kökteki eski `islem_plani.py` ayrı motordur, dokunulmadı). Adımlar: şimdi, alım şartı, stop, satış, süre, bilanço; altında dikkat fiyatlarının anlamı. Yeni fiyat ya da kural üretmez.
- Stop dili sınavla aynı oldu: plan stopunda "fiyat değerse çık". Desteğin kaybı ve ana görüşün değişmesi hâlâ günlük kapanışla.
- Bilanço günü Yahoo tahminidir; kartta "KAP'tan doğrula" yazar. Test: `tests/test_kurum_islem_plani.py`, `tests/test_yeni_taban.py`.

## 22.12.2026 · Analistin 10 grafiğiyle kıyas (öğle fiyatı aynı verildi)
- 9 BIST hissesinde okunan 87 gösterge değerinin 87'si tuttu. Ons altında fark %0,1–0,7: analist spot fiyat, motor vadeli fiyat (GC=F) kullanıyor.
- 12 yatay seviyenin 12'si motorun bir bölgesine 0,25 ATR içinde; rastgele fiyat da yaklaşık %67 tutar. ASELS eğik çizgi: analist 366,3, motor 371.
- Düzeltildi: fiyat yeniden geçtiği halde "tutmadı, fiyat geri döndü" yazıyordu (PGSUS); 282 analizin kısa yorumunda 35 cümlenin 8'i yanlıştı, artık 0.

## 22.12.2026 · BIST 50 elle okuması (50 yorum, 50 kart, 50 grafik; 21.12 kapanışı)
- Gösterge, sinyal, kart, seviye: ham fiyattan ayrı hesapla 50/50 tuttu (CVKMD farkı kıyas hesabının bölünmeyi düzeltmemesindendi). Sinyal: 40 UZAK DUR, 10 BEKLE.
- Metinde düzeltilenler (282 analizde sayı → 0): "görüşüm X üstünde değişir" ama sinyal değişmiyor (71; artık "yumuşar" ve 200 günlük ortalama yazar, `gecersizlik["doner"]`),
  üstte direnç varken "kayıtlı direnç yok" (5), sert gün kısa yorumda yok (4), yakın destek varken "yok" (3), 2,5 kat ve üstü hacim söylenmiyor (3), %10 düşen günde "sıkışıyor" (2).
- "Arasında sıkışık" cümlesi üç farklı söyleyişle yazılıyor. Test: `test_elli_hisse_okumasinda_bulunan_celiskiler`. Karar kuralı, plan ve eşikler DEĞİŞMEDİ.

## 22.12.2026 · Planlar ile yorumların çakıştırılması (188 plan, 282 analiz)
- Giriş, stop, satış yeri ve 1,5 oran şartı DEĞİŞMEDİ (sınanan kural). Düzeltilenler: lot artık izin verilen en geç girişe göre (%1 kayıp sözü; önce 69 planda %1,25'i aşıyordu),
  en geç giriş kazanç/risk 1'in altına inecek kadar yukarı çıkmaz (28), ilk satışı girişe çok yakın planlar "ilk satışta kazanç dar" yazar (39), stopun ya da destek kaybının altındaki fiyata "ilk uyarı" denmez (16+),
  UZAK DUR'da yorum alım yeri vermez (14), kazancı riskine değen plan yokken "kırılımı bekle" denmez (22). Test: `test_plan_ile_yorum_celismez`.
- Açık soru: planların 77/188'inde stop bir destek ya da direnç bölgesinin içinde (fiyat değip dönebilir). Kartta yazıyor; stopun yerini değiştirmek yeni ön kayıt ve ölçüm ister.

## 22.12.2026 · Çelişkilerin kökten çözümü: tek anlam listesi, cümle denetçisi, akşam taraması (kullanıcı onayıyla)
- `kurum/anlam.py` → `a["anlam"]`: ilk uyarı, stop, destek kaybı, yakın destek, görüş, duruş, planlar, sert gün, satışın hali yalnız burada kararlaştırılır; metin modülleri buradan okur.
- `kurum/cumle.py`: iddiaları ham fiyatla ayrıca hesaplar; tutmayan cümle ekrana çıkmaz, `a["cumle_hatasi"]` listesine yazılır. `anlam.py`'yi bilerek kullanmaz.
- `kurum/denetim.py`: akşam görevi 50 hissenin bütün metinlerini denetler, sonucu `kurum_liste.json` "denetim" alanına yazar; Bugün sayfası gösterir. Denetim çökerse liste ve defter yine yazılır.
- Ekleme kuralı CLAUDE.md'de; `tests/test_anlam.py` metin modülünde ayrı eşik kurulmasını engeller.
- Bu işte bulunup düzeltilenler: ara desteğin altındaki sıradaki destek atlanıyordu (ASELS, MGROS), UZAK DUR'da olmayan planın stopuna bağlı uzak uyarı (GUBRF), sert düşüşte "satışın hızı kesilmiş" (ASTOR; 40 cümlenin 19'u), kendi fiyatını "kırdı" (CCOLA).
- Analistin 16 kapanış grafiği: kapanış 24/24, gösterge 152/152, seviye 13/15 (rastgele %71). Karar kuralı, planların giriş, stop, hedef ve oranı DEĞİŞMEDİ.
- KURUM canlı defteri ilk kez yazıldı: 50 satır (40 UZAK DUR, 10 BEKLE).

## 22.12.2026 · Dört piyasa denetimi (BIST 70, ABD 61 hisse, altın/gümüş, kripto; kullanıcı isteği)
- Yöntem: göstergeler, plan, lot, yön, tetik ve seviyelerin yeri/sayımı motorun kodu kullanılmadan ham mumdan yeniden hesaplandı (4.000'den çok analiz, fark 0; denetçiye bilerek sokulan 16 hatanın 16'sı yakalandı).
  Alım tetikleri 20.850 hisse-gününde ham mumla sınandı, hatalı 0. Elle çizim: 47 seviyenin 40'ı 0,25 ATR içinde (rastgele fiyat %73, yani kanıt değildir); yön 8'de 6 aynı, 2'sinde motor "kararsız".
- Veri: Yahoo'nun gümüş, bakır ve platin günlük tablosu ölü kontrattan geliyor (düz mumlar; gümüşte ATR 1,66 yerine 2,33). `veri.vadeli_kur` son iki yılı saatlikten kurar. Altın, petrol ve doğalgaz sağlam, dokunulmadı.
- Teknik motorunun metinleri: sıradaki destek atlanıyordu, "ilk direnç" ara direnci saymıyordu, giriş ile destek kenarı bir kademe farklıydı, risk fiyatı kartta ve sorularda iki ayrı sayıydı, momentum aşağıyken "satışın hızı kesilmiş",
  aşağı kırılımda "dönüp tutundu", göstergeler ayrışırken "çelişki yok" yazıyordu. Eşik ile hedef arasındaki direnç artık yorumda ve grafik cümlesinde geçiyor. Planın dayandığı bölge "en yakın 5" dışında kalsa da listede.
- "Destek kaybı" ve ona bağlı görüş fiyatı: stopun hemen altında başka destek varsa bölgenin alt kenarı (eskiden stop). Üçüncü hedef 1.209 analizin 4'ünde değişti. Dokunuş sayımı ekrandaki bölgeyle yapılıyor.
- Lot: kayma ve komisyonlu alış maliyetine göre (ortalama %0,4 azaldı; 1 lira altı hissede %1 sözü %1,02 oluyordu). Karar ve nedeni 1.209 analizde DEĞİŞMEDİ.
- Plan fiyatları: aynı kırıntı yuvarlamayı bir kademe kaydırıyordu (AKBNK tepesi 62,80 iken 62,75). 1.209 analizde 1.291 fiyat tam bir kademe düzeldi (daha büyük fark 0); yeni fiyatların 1.270'i gerçek bir tepe ya da dip, eskilerin 329'u.
  Oran 1,5 sınırında olan 6 planın 'uygun' durumu değişti. Stop ve hedef formülü aynı. Defterin 22.12 satırları eski yuvarlamayla yazıldı, dokunulmadı.
- Eski motor (kripto yalnız burada): son haftalık dibi kırılmış varlığa "yükseliş yapısı" yazıyordu (117 varlığın 23'ü, 10 kriptonun 8'i); sinyal kuralı aynı, söz düzeldi. Kırılım seçeneğinde aradaki güçlü direnç yazıyor.
  1 doların altındaki fiyat 4 hane (XRP oranı 4,0 değil 2,2). "1 : 4,0 → zayıf" ve "%41 < %41" cümleleri düzeldi.
- Sayı kırıntısı: kaynak aynı kapanışı 75,80 ya da 75,80000305 verince tam o fiyattaki eski dönüş bir ekranda destek, ötekinde direnç oluyordu (CCOLA: 72,40 / 74,55). `veri_motoru.kirintisiz` girişte temizler;
  Bugün listesi yenilendi, 50 hissede hisse analiziyle fark 0.
- Bilinen sınır, değiştirilmedi: tek başına duran yeni tepe/dip (BTC 9.12, 51.000) puanı düşük kaldığı için haritada görünmeyebilir. Geçerli planların çok azında (yaklaşık 5.000 analizde 6) giriş aralığı tek kademe kalıyor.
- Test: `tests/test_dort_piyasa.py`, `test_seviye_listesi_ile_metin_ayni`. Tam paket: 1.008 geçti, 14 atlandı, 0 kaldı. Commit edilmedi.

## 22.12.2026 · Kripto yeni Teknik ekranında (kullanıcı isteği)
- Kapsam: dolar karşılığı coinler (`-USD`, `-USDT`); listedeki beş coin ve elle yazılan kodlar (ör. DOGE-USD). Eski Özet altta aynen duruyor. Karar yalnız GÖZLEM ya da BEKLE: kurallar kriptoda SINANMADI.
- `kurum/pazar.py` "kripto": gün 03.00'te (00:00 UTC) kapanır, hafta pazar biter (`piyasa_yapisi.haftalik_veri` 7/24 seriyi kendisi tanır), ay takvimle biter, adet kesirli, fiyat 45.712 / 0,7497 / 0,04741 biçiminde.
  Metinde "bir yıl" yerine "250 gün", "ertesi açılış" yerine "yeni günün başı (03.00)". Endeks kıyası, bilanço ve ölçülmüş yüzde yok.
- Veri: Yahoo'nun saatlik kripto hacminin yarısı sıfır, bu yüzden hacim profili günlük mumlardan. SHIB, PEPE, BONK, FLOKI gibi coinlerde kaynak fiyatı yuvarlıyor; motor "veri yetersiz" der.
- Açık mum artık kendi gününe çizilir (`veri["acik_gun"]`); canlı fiyatın saati her pazarda Türkiye saatidir. Eski Özet'te çok küçük fiyat sıfıra yuvarlanıp sayfayı düşürüyordu, düzeldi.
- Kontrol: 650 kripto analizinde bağımsız hesapla fark 0, 1.500 coin-gününde hatalı tetik 0; kripto dışı 570 analizde metin ve grafik birebir aynı. Test: `tests/test_kurum_kripto.py`. Tam paket: 1.038 geçti, 14 atlandı, 0 kaldı. Commit edilmedi.
- Seviye bölgeleri ve grafiğe giden veri (mum, ortalama, bölge, BOS/CHoCH, trend çizgisi, ok) ayrı bir kodla sıfırdan kuruldu: 630 analizin 628'i birebir aynı. XOM: iki bölgenin puanı tam eşit, seçim keyfî; CANTE 2021: çizimde üç hane yuvarlama.

## 22.12.2026 · Tek ana karar, uzun vade bölümü ve üç sınav (kullanıcı onayı: "hepsini sen yap")
- Hisse sayfasında tek karar Teknik'tir. Eski Özet silinmedi: "Eski Özet" kapalı bölümünde, açılınca hesaplanır. Dövizde ve endekste tek içerik olduğu için açık kalır. TUPRS sayfası yaklaşık 4.600 kelimeden 2.400'e indi.
- `kurum/uzun.py`: evre, 7 şart, bir yıllık konum ve aylık ilk 5 sırası Teknik'in altında açıkta. Teknik ile aynı fiyat ölçeği; alım yeri vermez. Eski uzun vade kartı temettü düzeltmeli fiyat kullandığı için farklı seviye yazıyordu.
  Aylık ilk 5'in kanıtı KISMİDİR (2023–2024'te endeksi geçemedi, RAPOR_30); ekranda yazar.
- Sınavlar (ön kayıt `66f8518`): zayıf direnci orana katmak KARAR VERİLEMEZ, stopu bölge dışına almak GEÇMEDİ (RAPOR_46), kriptoda okumalar TUTMADI (RAPOR_47). Plan, stop, hedef, oran ve karar kuralı DEĞİŞMEDİ.
  Alım kuralı geçmiş veride bir daha denenmez; sıradaki kanıt `kurum_defteri.csv`.
- Yeni sınav satırları "Bu motora ne kadar güvenebilirim?" tablosunda; kripto ekranında "Kriptoda ne oldu?".
- Test: `tests/test_kurum_uzun.py`, `tests/test_plan_deneme.py`. Tam paket: 1.049 geçti, 14 atlandı, 0 kaldı. GitHub'a gönderilmedi.

## 22.12.2026 gece · Sağlamlık turu (kullanıcı isteği: "devam et, mükemmelleştir")
- Canlı kayıt provası: geçmişte 100 akşam, 24 hisse, 2.400 satır canlandırıldı; karne ayrı hesapla aynı, aynı gün iki kez yazılmıyor. Yeni kodla akşam görevi kopyada 50 satır yazdı, denetim 1.095 iddiada sorun 0.
  Provada UZAK DUR denenler öteki hisselerden geride kalmadı (fark −0,04 puan, 24 büyük hisse, 22 hafta). Resmî sınav değildir ama canlı defterde bakılacak ilk şey budur.
- Bağımsız kaynak: BIST 50'nin 14.350 hisse-gününde Yahoo kapanışı İş Yatırım'dan 7 kez ayrıştı (%0,05); en yüksek/en düşükteki 169 farkın 163'ünde Yahoo haklı (saatlik veri hakem). Kripto Binance ile 250 günde %1'i aşan kapanış farkı 0.
  Kıyas bir kez elle yapıldı; uygulamaya ikinci kaynak bağlanmadı.
- Kararlılık: kapanış ±0,1 ATR oynatılınca karar %0,32 değişiyor (2.184 deneme). İzlenen fiyat ise sakin günlerin %9–12'sinde bir günlük oynamadan fazla kayıyor; kural değiştirilmedi, nedeni ekranda yazılıyor.
- `kurum/kilit.py`: kartın başında iki kilit fiyat (yorum ve grafikle aynı sayı) ve "Düne göre" satırı. Değişimin nedeni `anlam.kilit_neden`: geçildi / araya girdi / yaklaştı / duruyor / kalmadı. Yeni fiyat ya da karar üretmez.
- Bozuk veri: 32 durumda çökme yok. Üçü sessiz geçiyordu, artık söyleniyor: 12 günden uzun boşluk, 5+ gün hiç oynamayan fiyat (10+ günde "veri yetersiz"), eski endeks (kıyas yapılmaz).
- Düzeltilen metinler: sınırın altındaki oran "1,5" değil "1,48" yazar (`bicim.oran`); oranı yetmeyen geri çekilme alım yeri gibi anlatılmaz; kuruşluk hissede hedef eşikle aynı kademeye düşmez.
- Test: `tests/test_kurum_kilit.py`. Tam paket: 1.057 geçti, 14 atlandı, 0 kaldı. GitHub'a gönderilmedi.

## 23.12.2026 · Ana dal ve Teknik listesinin gönderimi (kullanıcı onayı: "Ana dala al ve gönder", "Listeyi de gönder")
- `analiz-motoru-10` ana dala alındı ve GitHub'a gönderildi; çalışma klasörü artık `main` dalında. Akşam görevi yalnız `main` dalındayken gönderir, bekleyen kod commit'i varsa durur.
- `kurum_liste.json` (Bugün sayfasındaki Teknik listesi) `GONDERILECEK`'e eklendi; yoksa sitede eski günde kalıyordu. `kurum.liste.denetle` yalnız beklenen alanlara ve BIST 50 hisselerine izin verir, fazlası varsa gönderim durur.
- Test: `tests/test_aksam_gorevi.py::test_teknik_listesi_yalniz_piyasa_verisiyle_gider`.

## 23.12.2026 akşam · YKBNK ve ASELS elle kontrol (kullanıcı isteği)
- Göstergeler, bölgeler ve kapanış elle hesapla aynı. Üç cümle yanıltıcıydı; karar, plan, seviye ve puan değişmedi (570 analizde kıyaslandı):
- `seviye._dokunus`: fiyat bölgeyi kapanışla geçip kopmadan öbür yandan yoklarsa artık yeni deneme sayılır (YKBNK 32,96–33,44'te 27.11–04.12 dönüşü "belirgin satış yemedi" diye geçiyordu). Deneme sayıları bu yüzden arttı; grafikte bölge son gelişten başladığı için başlangıç günü kayabilir.
- `kilit.py`: "fiyat orayı geçmedi" yerine "kapanış orayı geçmedi" (YKBNK gün içinde 32,36 gördü, eski yer 32,26).
- `yorum.ayrinti`: aylık/haftalık "büyük resim" ana yönle tersse ikisinin farklı ortalamalara baktığı yazılır (ASELS); kuralı `cumle.py`'de.

## 23.12.2026 akşam · Analistin 8 grafiğiyle kıyas (ISCTR, TUPRS, PETKM, ASELS, BIMAS, CCOLA, MIATK, TOASO)
- Okunabilen 91 değerin (kapanış, ortalamalar, Bollinger, Kaufman, RSI, MACD) 91'i aynı. Fark hesapta değil, cümle kuran koddaydı. Karar, plan ve seviye kuralı değişmedi.
- `anlam.BUYUK_HACIM` tek eşik (2,0); `gucler.hacim` de bunu okur. ISCTR'de %8,7'lik yükselişin 2,1 kat hacmi söylenmiyor, "hacim destek vermiyor" deniyordu.
- `anlam.bant_yeri`: banda 0,1 ATR'den yakın kapanış "dışında" değil "banda dayandı" (ISCTR 12,21 / 12,21).
- `anlam.ara_direncler`: eşik ile hedef arasındaki dirençlerin hepsi kart, yorum, anlatım ve grafikte aynı listeden yazılır (BIMAS 414,50–419,75 ve MIATK 25,24 gizli kalıyordu).
- `anlam.hesap_hedefi`: direnç olmayan satış yeri "uzaklık hesabıdır" diye yazılır (BIMAS 430,25). Hedef kuralı aynı.
- Test: `tests/test_analist_kiyas.py`; her yeni cümlenin kuralı `cumle.py`'de.

## 23.12.2026 gece · Önceki motor ekrandan kalktı, grafiğin altına kısa plan (kullanıcı isteği: "eski motor ... sil onun kısımlarını sadece yeni motor kalsın")
- Ekrandan kaldırılan: hisse sayfasında "Eski Özet" (21 parça, listesi OZELLIKLER.json `kaldirilan`), "Analiz" sekmesi; Bugün sayfasında önceki motorun AL listesi, kararları ve taraması; tarayıcıda önceki motorun kararları; PDF'te önceki motorun kararı ve seviyeleri.
- Duran: önceki motorun dosyaları (akşam canlı defterleri kullanıyor, satır silinmedi), dövizde ve endekste önceki Özet (yeni motor kapsamıyor), TRADER, Olasılık ve Araçlar. Haberler yeni sayfaya taşındı. CLAUDE.md'deki "Korunan modüller" maddesi bu isteğe göre güncellenmedi; ekran parçaları geri EKLENMEZ.
- `kurum/kutu.py`: grafiğin hemen altında "Kısa plan" (söz, alım, stop, satım, destek, direnç). Yeni fiyat üretmez; her satırı `cumle.py` sınar.
- 50 hisse elle okundu, bölge ve planlar ayrı kodla kuruldu: 459 analizde plan, karar ve bugünkü bütün bölgeler aynı. Kutudaki 666 sayı tek tek bozuldu, 662'si yakalandı (4'ü başka bir gerçek bölgeye denk geldi).
- Bulunan ve düzeltilen: son 5 günün yeni dibi "destek" değil "yeni dip, henüz sınanmadı" yazar (`seviye.yeni_uc`; DOAS, AEFES, MAVI, ULKER, TTKOM); tam eşikteki tek çizgi ondalık artığıyla görünüp kaybolmuyor (`teknik._bolgele`); %6'dan ya da 2 günlük oynamadan uzak alım yeri "uzak" diye yazılır.
- Test: `tests/test_kurum_kutu.py`, `test_ozellik_kaybi.py` (eski parçalar geri gelirse kalır).

## 23.12.2026 gece · Görüşün iki basamağı (kullanıcı sorusu: ASELS'te 366 mı 373 mü; onayı: "İki basamağı ekle")
- `motor._kalkar`: "uzak dur" uyarısının kalktığı kapanış (200 günlük ortalama, yarının kapanışı da ortalamaya girerek) ayrı yazılır; görüş fiyatı direnç bölgesinin üst kenarı olarak kalır. ASELS 366,75 ve 373.
- Kutu, kısa yorum, anlatım, plan kartı, sorular ve ayrıntı aynı sözü `yorum.kalkar_soz`'dan alır; kuralı `cumle._uzak_kalkar`. Karar, plan ve seviye değişmedi.
- Sınama: yazılan fiyatta uyarı sürüyor, bir kademe üstünde kalkıyor (yarının mumu eklenerek, 50 hissede bugün ve geçmişte).

## 23.12.2026 gece · Kısa plan kutusu dört piyasada, Bugün sayfasındaki eski cümle (kullanıcı onayı: "İkisini de yap")
- ABD, altın, gümüş, emtia ve kriptoda 600 analiz ayrı kodla kuruldu: kutudaki fiyatlarda fark yok. Düzelen üç söz: kriptoda "yeni günün başında (03.00) en çok", hacmi güvenilmeyen pazarda "hacimli" yazılmaz, etiketi GÖZLEM olan pazarda uyarının adı "aşağı yön uyarısı".
- Bugün sayfası: kaldırılan taramaya atıf yapan cümleler ("tarama hiçbir hisseyi uygun saymaz") piyasa durumunu anlatır hale getirildi; ışığın hesabı aynı.
- Test: `tests/test_kurum_kutu.py::test_kutu_dort_piyasada_dogru_dille_konusur`.

## 23.12.2026 gece · Açılış ekranı ve geniş sınama (kullanıcı isteği: "direk altın emtia hisse kripto seçenekleri, yanda arama çubuğu"; "yeni motoru bir çok hisse, altında test et")
- Site artık arama çubuğuyla açılır (sayfa adı Analiz); Bugün ikinci sayfadır, içeriği aynı. Üstte türler (Hisse, Altın, Emtia, Kripto, Döviz, Endeks), yanında arama, altında hızlı seçenekler.
- `arama.py`: kod, şirket adı ya da varlık adı ("tüpraş", "iş bankası", "gram altın", "bitcoin") sembole çevrilir; ağdan veri istemez. Tek kaynak arama kutusudur (`sembol_girdi`).
- Petrol, doğalgaz, bakır ve platin yeni motora bağlandı (önce eski motorla açılıyordu); kontrat geçişi notu ekranda.
- Geniş sınama: 558 varlık (423 BIST, 97 ABD, 32 kripto, emtia ve gram), 3.300+ analiz, çökme yok. 1.101 kutu ayrı kodla kuruldu; iki farkın ikisi de eşit puanlı bölge seçimi.
- Düzelen: kuruşluk hissede "uyarı kalkar" ve kuruşluk coinde "uzaklık hesabı" cümlesini denetçi yanlışlıkla atıyordu; çok uyarılı günde anlatım 200 kelimeyi aşmıyor.

## 23.12.2026 gece · Döviz ve endeks de yeni motorda (kullanıcı: "sadece yeni motor kalsın", "devam et")
- `pazar.PAZAR`: `kur` (TL), `parite` (dolar), `endeks`, `dxy`. Döviz dört ondalık; endeks doğrudan alınmaz, adet yazılmaz, birim puan. Artık hiçbir varlık önceki Özet'i açmıyor (yalnız dolar dışı kripto pariteleri hariç).
- `enstruman._seans`: S&P 500, Nasdaq ve DAX mumu kendi borsasının kapanışında kesinleşir; önce İstanbul 18.30'da kapanmış sayılıyordu.
- Sınama: 434 döviz/endeks kutusu ayrı kodla (tek fark eşit puanlı bölge), 574 geçmiş analizde tutmayan cümle yok; gün içi satırı 204 varlıkta 8.493 canlı fiyatla; bütün sekmeler 7 varlıkta gerçek ekranda.
- Açık konu (kullanıcı kararı): Olasılık ve TRADER sekmeleri kendi stopunu yazıyor (THYAO 305,00; Teknik 325,50).
- Test: `tests/test_kurum_doviz.py`.

## 24.12.2026 · Olasılık ve TRADER sekmeleri kaldırıldı (kullanıcı onayı: "İkisini de kaldır")
- Hisse sayfasında üç sekme var: Özet + Teknik, Temel, Araçlar. Eski oturumda Olasılık ya da TRADER seçili kalmışsa Özet açılır. `olasilik_ekran.py`, `trader_ekran.trader_ekrani`, `trader_kurulum.py`, sınavları ve akşam kayıtları duruyor; geri eklenmez.
- TRADER'ın içindeki kişisel formlar (analist çağrıları, gerçek işlemler, varsa sanal işlemler) Araçlar > Analist karnesi'nde (`trader_ekran.kayit_ekrani`); alım ya da stop önermez. "O gün uygulama ne diyordu" kıyası önceki motordan yeni motora geçti (`kurum/kiyas.analist_cagrisi`).
- Açık konu (kullanıcı kararı): Araçlar > Risk'teki "kısa vade planını doldur", Araçlar > VİOP planı ve Araçlar > Tarayıcı'nın eski taraması hâlâ önceki motorun planını yazıyor. 10-11.12 önbelleğinde Risk düğmesi 47 hissenin 15'inde alım planı dolduruyor; bunların 10'unda Teknik UZAK DUR diyor.
- Test: `tests/test_kayit_ekrani.py`, `test_ekranlar_ayni.py`.


## 24.12.2026 · BIST 50 baştan sona denetim (kullanıcı isteği)
50 hisse 24.12 kapanışıyla okundu: 40 UZAK DUR, 10 BEKLE, şartı oluşan alım yok. Yorumların tamamı gözle okundu, 50 grafik çizildi. Bulunan ve kökten düzelen altı hata (hepsi söz ya da gösterim; 650 geçmiş analizde karar, plan ve seviye farkı 0):
1. **Momentum (`gucler.py`):** yön yalnız üç günlük değişime bakıyordu. ECILC %10 yükseldiği gün "satıcı hızlanıyor" yazıyordu. Son gün yönü belirgin tersine döndüyse artık "artıyordu ama son gün zayıfladı" denir.
2. **"Dibinde / çok yakın" (`anlam.py`, `_dibinde`):** yalnız ATR'ye bakıyordu; ASTOR'da %5 uzaktaki direnç "dibinde" sayılıyordu. Artık fiyatın %3'üyle de sınırlı.
3. **Dar alan (`anlam.py`, `_dar_cikis`):** GLRMK alanın tepesini aşmışken "sıkışıyor" yazıyordu; artık "dar alanının üstünde kapattı".
4. **"Civarına inip" (`anlam.py`, `ORADA`):** TOASO zaten 290,75'teyken "290,75 civarına inip" yazıyordu; artık "fiyat zaten burada".
5. **Tek fiyat:** "407,25 aralığındaki" yerine "seviyesindeki".
6. **Direnç = fiyat (`seviye.py`):** fiyata kuruş altı farkla yapışık çizgi yuvarlanınca aynı yer hem destek hem direnç oluyordu (HEKTS 06.01.2026: 3,19). Fiyatın kendisi artık direnç sayılmaz.
Yeni sözlerin denetim kuralları `cumle.py`'de, testleri `test_anlam.py` ve `test_kurum_matematik.py`'de.
**Kontroller:** kapanışlar 43 hissede İş Yatırım'la, 7'sinde saatlik veriyle uyumlu; kutu ve seviyeler ayrı yazılmış hesapla 50/50 aynı; canlı defterin 150 satırı yeniden üretilince birebir aynı; 50 hissenin Özet ve Temel ekranı gerçek uygulamada hatasız; 2.000 geçmiş analizde sorun 0.
**Canlı kaydın ilk iki günü motorun lehine değil:** 22.12'den 24.12'ye UZAK DUR %+2,4, BEKLE %+0,3, BIST 100 %+1,5. İki gün hüküm vermez, saklanmaz.

## 24.12.2026 · Araçlar tek motora bağlandı, bilanço hesabı kökten düzeldi (kullanıcı isteği: "kökten çöz, biraz daha tara")
**Araçlar artık Teknik'i okur (`kurum_nesne`, `_teknik_karari`), kendi planını kurmaz:**
- **VİOP:** önceki motorun açığa satış planı kalktı (THYAO'da Teknik alım yeri beklerken 352,50'den SHORT yazıyordu). Karar ve plan Teknik'ten; UZAK DUR'da sözleşme hesabı yok. Teminat, kaldıraç, koruma hesabı duruyor.
- **Risk:** düğme Teknik'in planını doldurur; UZAK DUR'da plan yok.
- **Tarayıcı:** eski 1-5 günlük tarama kalktı; düğme aynı 50 hisseyi yeni motorla yeniden okur (`kurum.liste.hesapla`, dosyaya yazmaz). `tarayici.py` akşam defteri için duruyor.
- **Teknik göstergeler:** destek/direnç tablosu ve grafikteki çizgiler Teknik'ten. **Canlı karne:** Teknik motorunun karnesi eklendi (yoktu); bozuk Türkçe küçük harfler düzeldi.
**Bilanço (Temel ekranı ve "Teknik ve temel" aracı):**
- **FAVÖK kaynağı yanlıştı.** Yahoo'nun hazır `ebitda` alanı BIST'te 29 hissede tablolardan ciddi sapıyordu (TCELL marjı %17, şirketin açıkladığı 2024: %41,9). Artık faaliyet kârı + amortisman, tablolardan (`temel_veri.favok_hesapla`). Şirketlerin açıkladığıyla sağlama: TCELL 42,4/41,9 · BIMAS 6,2/6,0 · PGSUS 23,7/24,1. ABD'de sonuç Yahoo ile aynı. Borç, nakit ve firma değeri de tablodan. Eski değerler `_ozet` ekiyle duruyor. Mali sağlık notu değişen: BIMAS, EKGYO, MAVI, SISE, ULKER.
- **Para birimi:** THYAO, ENKAI (dolar) ve TAVHL (avro) tabloları TL fiyatla kıyaslanıyordu ("nakit akışı değeri 3,55 TL, %-99"). Araçta da artık hesaplanmıyor, nedeni yazılıyor (`hisse_analiz.para_uyusmaz`); rakiplerde de aynı.
- **Net borç/FAVÖK** yazılan borçla aynı tanımdan (THYAO 0,1x yazıyordu, doğrusu 3,4x).
**Geniş taramada (561 varlık, iki turda 4.472 analiz) bulunup düzelen metinler:** MACD geç döndüğü için %4 yükselen günde "satıcı artıyor" (BARMA; artık fiyatın sert ters günü de sayılır); aynı fiyattan başlayan iki direnç "asıl/ara" diye ayrılıyordu (GSRAY); yeni zirvenin altındaki yer "zayıf destek" yazıyordu (TOASO 30.01.2026; artık "yeni zirve, henüz sınanmadı").
**Kontroller:** karar, plan ve seviye 650 geçmiş BIST analizinde değişmedi; kutu fiyatları 1.103 analizde ayrı hesapla kıyaslandı: ayrışan RAYSG ve VERTU'da iki bölgenin puanı tam eşit, PAPIL'de fiyatın kendisi direnç sayılmadığı için, fiyat hatası yok. Testler `tests/test_araclar_tek_motor.py`, `test_anlam.py`.
**Önceki notun düzeltmesi:** "yılın zirvesi destek yazılabilir" kusuru da burada kapandı. Yatırım tavsiyesi değildir.

## 24.12.2026 gece · Kurum kıyası, plan kontrolü, eski motorun son kalıntıları (kullanıcı isteği)
- **Kurum kıyası (RAPOR_48):** Fiba ile kapanış 60/60, 5–100 günlük ortalamalar aynı. 200 günlükte kurum temettüyü düşüyor; iki hesap ayrı yön gösterirse ekranda yazıyor (bugün ALARK).
- **`kurum/plan_denetim.py` (yeni):** her planın zayıf yanları sayıyla: yoldaki ilk engele göre oran, dar stop, gereken hacim, adet/günlük işlem, kötü gün kaybı, bilanço ve temettü günü. Karar, puan, fiyat üretmez. Kısa plan kutusu da "yolda önce X direnci var" der.
- **Eski motor:** kapsanan varlıklarda artık arka planda da hesaplanmıyor (`mk`, `karar_verisi`); `tahmin_defteri.csv`'ye ekrandan satır yazılmıyor, akşam görevi kendi defterlerini sürdürüyor. PDF'in grafiği ve çizgileri Teknik'ten. Canlı karnede önceki motorların kayıtları kapalı bölümde. Bugün sayfasının üst cümlesi eski taramanın hükmü yerine borsanın durumunu yazıyor.
- **Arama:** tür Kripto'dayken XOM, JPM, THYAO yazınca aynı kısaltmalı küçük coin açılıyordu; bilinen hisse artık hisse açar.
- **Kontroller:** 1.131 test geçti, 14 atlandı; 50 hissenin ekranı, 6 başka varlık, PDF, telefon görünümü ve akşam kaydının provası hatasız. Karar, plan, seviye 650 geçmiş analizde aynı.
- 24.12'deki bütün işler 25.12.2026'da kullanıcı onayıyla `main` dalına gönderildi. Yatırım tavsiyesi değildir.

## 25.12.2026 · Gün içinde canlı okuma (kullanıcı isteği: "dünkü kapanış verilerine göre konuşuyor, o anki canlı verilere baksın ya da 15 dk geç Yahoo'ya")
- **Neden:** motor gün bitmeden bugünkü mumu atıyordu; canlı fiyat yalnız tek satırdaydı. Artık gün açıkken karar satırı, yorum, seviyeler, kısa plan, grafik, Araçlar ve PDF son gelen fiyatla kurulur. BIST'te Yahoo yaklaşık 15 dk geriden gelir; fiyatın saati yazar.
- **Seçim:** fiyatın altında "Yorum hangi fiyata göre?" (Şu anki fiyat / Son kapanış). Yalnız gün açıkken çıkar, ilki varsayılandır. Açık sayfa fiyat değiştiyse 5 dakikada bir kendini yeniler (`anlik.eskidi`).
- **Kapanış kuralı duruyor:** son kapanışın kararı "Kesin karar" diye üstte yazar. Gün içinde AL çıkmaz, şart oluşsa da BEKLE denir. Akşam defteri, ölçümler ve kayıtlı liste hep kapanışla çalışır (`motor.analiz(canli=False)` varsayılan); gün içi liste dosyaya yazılamaz (`liste.denetle` reddeder).
- **Hacim:** yarım günün hacmi, son 20 günde aynı saate kadar işlem gören paya bölünüp gün sonuna taşınır (`veri_motoru.gun_sonu_hacmi`), metinde "gün sonu tahmini" yazar. Pay %15'in altındaysa "saat henüz erken" denir. 25 Aralık 13.00'te 50 hissede tahmin / gerçek ortancası 1,05, hisselerin %80'inde 0,71–1,49: kaba bir tahmindir.
- **Dil:** `kurum/an_dili.py` gün bitmeden "kapattı / son gün / son kapanış" dedirtmez. Yeni bir kapanış sözü yazan karşılığını oraya ekler.
- **Gün sınırı:** motor BIST gününü 18.10 yerine 18.30'a kadar açık sayar; 18.12'de gelen gecikmeli fiyat kapanış sanılıyordu.
- **Bugün sayfası:** kayıtlı liste son kapanıştır. Seans saatlerinde "BIST 50'yi şimdi tara" düğmesi çıkar, o anki fiyatla okur (yaklaşık yarım dakika).
- **Sınama:** 60 varlıkta 355 geçmiş gün içi an: ham fiyatla uyuşmayan cümle 0, kapanış sözü 0, AL 0; 6 anda gün içi karar son kapanıştakinden farklıydı. `kurum_tarama --gecmis` 650 analiz, sorun 0. Tam paket 1.147 geçti, 14 atlandı, 0 kaldı.
- **Bakılamayan:** BIST kapalıyken yapıldı; BIST'in gün içi hali geçmiş saatlik veriyle canlandırıldı, gerçek canlı veriyle yalnız Bitcoin denendi. İlk seansta bir hisseyle bakılmalı. Gün içi okumanın kazandırdığı sınanmadı.
- Test: `tests/test_canli_okuma.py`. Kullanıcı onayıyla `main` dalına gönderildi. Yatırım tavsiyesi değildir.

## 25.12.2026 · Şarta en yakın hisseler: Bugün sayfası ve Telegram (kullanıcı isteği)
- **`kurum/yakin.py` (yeni):** tablo ve Telegram mesajı aynı satırları okur. Planlar Teknik'in planlarıdır; UZAK DUR ve uzak plan giremez. `kurum_liste.json`'a `planlar` alanı eklendi, herkese açık denetim adet/para gibi alanı geçirmez.
- **Telegram:** `bildirim.tablo_adimi` akşam görevinden sonra günde bir mesaj yollar (`--tablo`, `--tablo-gonder`, `--tablo-gonderim ac|kapat`). Önceki motorun olay bildirimleri ayrı anahtarda ve KAPALI. **Gönderim henüz başlamadı: `telegram_anahtar.txt` yok, kullanıcı oluşturacak.**
- Testler `tests/test_yakin.py`; tam paket 1.153 geçti, 14 atlandı. Kullanıcı onayıyla `main`'e gönderildi. Yatırım tavsiyesi değildir.

## 25.12.2026 · 50 hissenin tek tek ölçümü ve ilk sayfanın kısaltılması (kullanıcı isteği: "tek tek ölç biç, puanla, hataları bul yap; aynı şeyi anlatan çok cümle var, kısalt")
- **Karne (`olcum/hisse_puani.py`, RAPOR_49):** her hisseye 100 üzerinden okuma puanı (hesap, veri, metin, harita, göstergelerin uyumu). Ortalama 91. Kazanç ölçmez, uygulama okumaz. Yön sözü 5 yılda 2.143 denemenin %51'inde tuttu: tek tek hissede yazı turadan ayırt edilemez.
- **Düzelen altı hata (karar, plan, seviye 650 analizde birebir aynı):**
  1. Arada destek yokken çok uzaktaki eski seviye "sıradaki yer" yazıyordu (MAVI 14,86, %40 aşağıda; ULKER, DOAS, TCELL); grafiğin 20 günlük oku da oraya gidiyordu. `kilit.sirada` tek söz: "altında yakın destek yok, kayıtlı ilk yer ...".
  2. "Gözden geçirme yeri orasıdır" hangi fiyat belli değildi, uzaktaki desteği gösteriyordu (ULKER). Fiyat artık açık yazılır.
  3. Grafikte "direnci direnci var".
  4. Başlık "alım yeri henüz çalışmadı", kısa plan "alım yeri yok" diyordu (BIMAS). Plan yoksa neden sözü değişir; deftere de böyle yazılır.
  5. "Para bu hisseyi tercih etmiş / para başka yerde" kalktı: yalnız getiri farkıdır, para akışını göstermez.
  6. `olcum/kurum_tarama.py` göreli gücü temettüsüz fiyatla hesaplıyordu (TOASO: tarama UZAK DUR, uygulama BEKLE).
- **İlk sayfa:** kart + analist + kısa plan ortalama 275 kelimeden 130'a indi. Kart = durum ve iki fiyat, analist = neden, kısa plan = ne yapılır. Uzun anlatım "Ayrıntılı analiz"in başında; hiçbir bölüm silinmedi. İşlem planında kutuyu tekrarlayan satırlar düştü (`islem_plani.ekran`, `kutu.ekran`); PDF ve denetim tam metni okur.
- **Test:** `tests/test_ilk_sayfa.py`; `test_kurum_kilit` kartta `yorum.kisa` yerine `yorum.oz` arar. Tam paket 1.161 geçti, 14 atlandı. Commit edilmedi. Yatırım tavsiyesi değildir.

## 25.12.2026 · Çelişen trend cümlesi (kullanıcı isteği: "Cümleyi düzelt")
- **Hata:** Bitcoin'de aynı paragraf hem "trend gücü düşük" hem "Trend güçlü" diyordu. ADX hareketin gücünü ölçer, yönünü söylemez; güçlü hareket ana yönün tersineyken iki söz ayrışıyordu.
- **Düzeltme:** trend gücünün sözü artık tek yerden, `rejim.belirle` → `trend_guc`. O durumda "ana yön aşağı ama son haftalarda yukarı hamleler ağır basıyor" ve "Trend karışık" yazar. Güç gerçekten azsa "trend güçlü değil" der. Rejim kodu, karar, plan ve seviye kuralı değişmedi.
- **Denetim:** iki yeni sözün kuralı `cumle.py`'de, testi `test_anlam.py`'de. `kurum_tarama --gecmis` 650 analiz, sorun 0; test paketinde kalan yok; Bitcoin'in 100 geçmiş gününde çelişki 0. Commit edilmedi. Yatırım tavsiyesi değildir.

## 25.12.2026 · Karta 20 günlük olağan aralık satırı (kullanıcı onayı: "Evet, ekle")
- `kutu.aralik`: kartın üçüncü maddesi. Sınavı geçen tek aralık (PLAN 47 T6) ve bunun üstünde kalan satış yerleri (TUPRS 391,50; GARAN 151,50 ve 155). Karar, plan ve seviye değişmedi.
- Sınav 20 gün SONRAKİ kapanışı ölçtü, aradaki günleri değil; metin öyle yazar. Yalnız BIST'te çıkar, öteki pazarlarda sınanmadı.
- Denetçi aralığı kapanışlardan ayrıca hesaplar (`cumle._aralik`). 50 hissede doğru, 650 analizde sorun 0. Tam paket 1.163 geçti, 14 atlandı. Commit edilmedi. Yatırım tavsiyesi değildir.

## 25.12.2026 · Erken uyarı ve üç metin kusuru (kullanıcı isteği: "geliştirilmesi gereken yerleri planla, bul ve düzelt")
- **Bulunan asıl açık:** motor düşüşü geç söylüyordu (Bitcoin: kısa yön 22 Ekim'de 81.312'de döndü, ana yön aşağı 4 Aralık'ta 45.358'de geldi). Ön kayıt `461e0c2` (PLAN.md 59), sonuç RAPOR_50: ana yön yukarıyken kısa yönün aşağı dönmesi BIST'te üç dönemde de uyarı olarak GEÇTİ (öteki günlerden −1,32 / −1,54 / −2,24 puan). Uyarıların %62–78'inde ana yön 60 günde dönmedi.
- **Kartta yeni satır (`kutu.erken`, `anlam._erken`):** yalnız BIST'te ve UZAK DUR değilken. Karar, plan, stop, hedef DEĞİŞMEDİ. Kripto ve ABD'de çıkmaz: kısa yön orada tutmamıştı. ATR iz çizgisi (Supertrend) zayıf geçti, eklenmedi.
- **Metin:** (1) UZAK DUR'da ayrıntı giriş, stop ve kazanç hesabını alım planı gibi yazıyordu (42 hisse ve varlığın hepsi); başına "alım planı değil" ve nedeni geldi. (2) "İşlem yapmamak için neden" satırı asıl nedeni (ana yön aşağı) söylemiyordu. (3) BOS açıklamasındaki "trend yönünde" ana yönle karışıyordu (ASELS); "günlük yapının yönünde" oldu. (4) Uyarı varken "zirvesinden %37 geride dinleniyor" yazıyordu (TKFEN); artık "kısa ortalamalarının altında; son 60 günün zirvesinden %37 aşağıda".
- **Kontrol edilip hata çıkmayan:** 25.12 hacimlerinin düşük olması (THYAO 0,2 kat) gerçek; günlük, saatlik ve anlık kaynak uyuşuyor.
- **Kontroller:** `kurum_tarama --gecmis` 650 analiz, sorun 0. Tam paket 1.170 geçti, 14 atlandı. Test: `tests/test_erken_uyari.py`. Ön kayıt dışında commit edilmedi. Yatırım tavsiyesi değildir.

## 26.12.2026 · Teknik'teki adet açık işlemleri görür, kayıp freni hisse sayfasında (kullanıcı onayı: "İkisini de yap")
- **Adet (`kurum/pozisyon.py`, yeni):** İşlem günlüğündeki açık işlemlerin stoptaki toplam kaybı paranın %4'ünü, aynı sektördeki işlem sayısı 2'yi, aynı varlığa giren para %20'yi aşamaz; aşacaksa adet küçülür ya da yazılmaz, nedeni yanında yazar.
  Başka para birimindeki işlem toplama girmez, stopu yazılmamış işlem "riski hesaba katılamadı" diye söylenir. Plan kartı, işlem planı, ayrıntı ve PDF aynı adedi okur. Karar, giriş, stop, hedef ve oran DEĞİŞMEZ.
- **Kayıp freni:** eski Özet'le birlikte ekrandan düşmüştü. Günlükte o gün −2R ya da üst üste 3 zarar varsa sayfanın başında uyarı çıkar: o gün adet yazılmaz, sonraki işlemde risk yarıya iner (`risk/gunluk.fren`, `KORUMA_KURAL`'ın sözü).
  `koruma()` olduğu gibi durur; o, son 3 işlem zararsa her gün "yeni işlem yok" der. Kurallar ölçülmedi, yalnız kaybı sınırlar.
- **Bulunan hata:** günlükteki 05.12.2026 tarihi 12 Mayıs okunuyor, "10,5" gibi virgüllü fiyat hiç okunmuyordu; fren ve Araçlar > Risk bu işlemleri sessizce atlıyordu. `risk/gunluk.oku` düzeldi.
- **Kişisel veri:** herkese ortak analiz önbelleğine girmez, her oturum kendi kopyasına uygular. Akşam görevi, defterler ve ölçümler kullanmaz.
- **Açık fark:** Araçlar > Risk kayıp frenini uygulamaz ve varsayılan riski %0,5'tir (Teknik %1); ayrıca sermaye düşüş freni yalnız oradadır.
- Yeni adet cümlelerinin kuralı `cumle.py`'de. Test: `tests/test_pozisyon.py`. Gerçek ekranda örnek günlükle ayrı kopyada denendi (THYAO, ASELS, GARAN, SISE, TUPRS, Bitcoin; telefon görünümü). `kurum_tarama --gecmis` 650 analiz, sorun 0. Tam paket 1.182 geçti, 14 atlandı, 0 kaldı. Kullanıcı onayıyla `main`'e gönderildi. Yatırım tavsiyesi değildir.

## 26.12.2026 · "Kaç lot" hesabı tek kaynakta (kullanıcı isteği: "tüm bunları düzelt, tam tarama yap, her şeyi iki kez kontrol et, kökten çöz")
- **Kök neden:** adet hesabı ve kullanıcının parası ekran ekran ayrı kuruluyordu; testler her parçayı tek başına sınıyor, ekranların birbirini tutup tutmadığına bakmıyordu.
- **Tek kaynak:** sınırlar `risk/boyut.sinirla` (işlemde %1, toplam %4, sektörde 2 işlem, tek varlığa %20, kayıp ve düşüş freni), günlük özeti `risk/gunluk.hesap`, para `para_kutusu.py`. Teknik, Araçlar > Risk ve VİOP bunları okur; yeni bir ekran kendi sınırını kurmaz.
- **Düzelen hatalar:**
  1. Adedi yazılmamış açık işlem Araçlar > Risk'i hataya düşürüyordu; artık hesap sürer, "riski hesaba katılamadı" yazar. Stopu yazılmamış işlem de sessizce atlanmıyor.
  2. Dolar riski ve dolar kârı TL'ye ekleniyordu; para birimleri ayrıldı. Dolarlı varlıkta form "TL" yazmaz.
  3. Aynı plana iki adet: varsayılan risk %1 oldu, "planı doldur" planın izin verdiği en yüksek alış fiyatını yazar, %20 sınırı Risk aracında da var.
  4. Kayıp freni Risk aracında ve VİOP'ta, düşüş freni (%10/%15) ve kapanan işlemlerin sonucu Teknik'te de var.
  5. Para kutusu her hissede ayrıydı ve sekme değişince 100.000'e dönüyordu; artık para birimi başına tek sayı.
  6. Teknik'in uygun bulduğu plana Risk ve VİOP "Pas" diyordu (yalnız ilk satışa bakıyorlardı); Teknik gibi iki satışın ortalaması okunur (`yari=True`).
  7. Takip: "10,5" okunmuyor, satır kaydederken siliniyordu; 05.12.2026 12 Mayıs oluyordu. Aynı okuma Analist karnesi formlarında da düzeldi.
  8. Girişi yazılmamış kapanmış işlem sermayeyi boş sayıya çeviriyordu; çıkış tarihi yazılmamış zarar freni sessizce atlatıyordu (artık söylenir).
- **Değişmeyen:** karar, plan fiyatları, seviyeler, akşam görevi, defterler. Günlük boşken Teknik'teki adet de aynı.
- **Kontrol:** 50 hissenin 650 analizinde 9 günlük durumuyla 4.248 plan: Teknik, Risk aracı ve ayrı yazılmış üçüncü hesap aynı, fark 0. Kişisel ekranlar bozuk ve eksik kayıtla 129 kez açıldı, çökme yok. Tam paket 1.219 geçti, 14 atlandı, 0 kaldı. Gerçek ekran örnek günlükle ayrı kopyada denendi (TUPRS, ASELS, Bitcoin; Risk, VİOP, telefon).
- **Bilinen kalan:** `koruma()` (yalnız dolar dışı kripto paritelerindeki eski Özet) üst üste 3 zararda her gün "yeni işlem yok" der, `fren()` sonraki gün yarıya iner. VİOP ekranı sayıları İngilizce ondalıkla yazar (5,204.29). Seans içi okuma BIST'te gerçek seansta denenmedi.
- Test: `tests/test_risk_tek_kaynak.py`. Göndermeden önce tam paket yeniden koştu: 1.270 geçti, 14 atlandı, 0 kaldı. Kullanıcı onayıyla `main`'e gönderildi. Yatırım tavsiyesi değildir.

## 26.12.2026 · Temel analiz motoru, usta yatırımcılar ve telefon menüsü (kullanıcı isteği: "asıl kısım temel analiz ... Buffett'ın taktikleri ... raporu uygulamaya ekle ... ana menüyü, özellikle telefon menüsünü geliştir")
- **Yeni klasör `bilanco/`:** `enflasyon` (TCMB'nin TÜFE tablosu), `tablo` (İş Yatırım'daki KAP tabloları: 10 yıl, 20 çeyrek), `olcu` (bütün oranlar tek yerde), `karne` (altı soru, okuma, dikkat), `usta` (Buffett, Graham, Lynch, Smith, Greenblatt, Piotroski, Fisher, banka soruları), `gecmis`, `deger`, `evren` (607 BIST şirketi), `abd` (80 ABD şirketi), `ekran` (yedi bölüm), `tazele` (akşam). AL/SAT üretmez, teknik kararı değiştirmez.
- **Satın alma gücü kuralı (en kritik yer, `tablo._guc`):** TMS 29 uygulayan şirkette kaynak, geçen yılın ara dönem kârını bir yıl sonraki raporun, geçen yılın TAMAMINI ise son yayımlanan raporun parasıyla tutar. Kanıt: 2025 yıl sonu nakdi = Eylül 2026 raporunun dönem başı nakdi (6 şirkette 1,000), 2024 sonu ile oran 1,243 = enflasyon. Önce yanlış kurulmuştu; BIMAS'ın 2025 büyümesi %6 yerine %32 çıkıyordu. Hangi şirketin TMS 29 uyguladığı kendi rakamından anlaşılır (39 dövizli şirket böyle bulundu).
- **Sağlama:** BIMAS'ta F/K 13,58, PD/DD 2,13, net borç 26,2 milyar, satış %8, faaliyet kârı %61, net kâr %79: Fintables'ın açık sayfasıyla aynı. FD/FAVÖK 8,41 (onlarda 8,38; biz azınlık payını da ekliyoruz).
- **Kıyas yalnız aynı borsada:** benzerleri = aynı iş kolundaki en az 3 şirket, yoksa sektör, o da olmazsa bütün borsa. ABD ayrı dosyada.
- **Menü (`arayuz.py`):** masaüstünde üstte altı sayfa, telefonda altta sabit çubuk (Analiz, Bugün, Şirketler, Ustalar, Menü). Açılışta piyasa şeridi, kısa yollar, günün hareketlileri. Yeni sayfalar `sayfalar/`: Şirketler (sıralama, sektörler, usta listeleri), Usta yatırımcılar (metni `ARASTIRMA_TEMEL_USTALAR.md`'den okur), Enflasyon hesabı, Araçlarım (hisse seçmeden portföy, takip...). Hiçbir özellik kaldırılmadı; hisse sayfasındaki Araçlar aynen duruyor.
- **Eski Temel ekranı:** içeriği yeni bölümlere taşındı (listesi OZELLIKLER.json `temel_not`); `kurum/ekran.temel_ekrani` kaynak yanıt vermezse açılır. En büyük 100 şirketin ham tablosu yedekte (`temel_tablo.json`).
- **Hız:** Temel sekmesi kayıtlı tabloyla hemen açılır; 10 yıllık tablo arka planda gelince ekran kendini tamamlar (`ekran.tablo_iste`). Ölçülen: kaynak yavaşken karne 9 sn, tamamlanma 22 sn.
- **Akşam:** `olcum/analist_defteri.aksam` sonunda `bilanco.tazele`: TÜFE ve fiyatlar her akşam, tablolar akşamda 120 şirket (borsa yaklaşık bir haftada döner), ABD haftada bir. Kaynak yoğun istekte yavaşlıyor (istek başına 8 sn'ye kadar); 5 işçiden fazlası kullanılmasın.
- **Bilinen sınırlar:** 14 leasing/faktoring/fon şirketinin tablosu kaynakta yok; 2021 ve öncesi enflasyon muhasebesinden önce olduğu için özkaynakları küçük görünür; dövizli şirkette büyümeye kur karışır (Dolar görünümü var); usta listelerinin BIST'te kazandırdığı ÖLÇÜLMEDİ, ekranda yazıyor.
- **Site için:** yeni veri dosyaları (`tufe.json`, `temel_*.json`) `GONDERILECEK` listesine EKLENMEDİ (kullanıcı kararı); eklenmezse sitedeki şirket listesi son commit tarihinde kalır.
- **Test:** `tests/test_bilanco.py`, `tests/test_arayuz.py`; menü testi (`test_arama.py`) yeni menüye göre yazıldı. Tam paket 1.249 geçti, 14 atlandı, 0 kaldı (son düzenlemeden etkilenen testler ayrıca yeniden koştu). Telefon (375 px) ve masaüstünde gözle bakıldı. Commit edilmedi. Yatırım tavsiyesi değildir.

## 26.12.2026 · Özet sadeleşti, Temel'e puan ve F-Skoru geldi, 80 hisselik sınav (kullanıcı isteği: "bilanço kısmını kaldır, olabildiğince kısalt, özü, senaryolar ve plan kalsın ... motor puan versin, F-Skoru da olsun ... BIST 50 ve ABD'yi tek tek karşılaştır, bul, düzelt")
- **Özet + Teknik:** kart → Senaryolar → grafik → Plan → Destek ve direnç → "Daha fazlası" düğmeleri. Bilanço günü, analist anlatısı, soru-cevap ve plan tekrarları çıktı. Metin ortalama 65 kelime (en çok 111; önceden yaklaşık 2.400). Grafikteki "Birincil senaryo" metni Sade görünümde gizli, Analist ve Hepsi açık'ta duruyor. PDF değişmedi.
- **Temel puan (`karne.temel_puan`, 100 üzerinden):** sanayi: Kârlılık 25, Büyüme 15, Borç 15, Nakit 15, F-Skoru 15, Fiyat 15; banka ve sigortanın ağırlıkları ayrı. "İyi / orta / zayıf" sözü de aynı hesabın fiyatsız hâlinden çıkar (65 ve 40). Ağırlık ve sınırlar bizim seçimimiz; yüksek puanın KAZANDIRDIĞI ÖLÇÜLMEDİ. Şirketler sayfasında Puan ve F-Skoru sütunu ve sıralaması var.
- **Sınav (50 BIST + 30 ABD), motorun kodu kullanılmadan:** 25.12 kapanışı 50/50 İş Yatırım'la aynı; ortalamalar, RSI, ATR, ana yön, 33 plan (giriş, stop, hedef, oran, lot, fiyat adımı) aynı. CVKMD'de tek fark benim betiğimin bölünmeyi düzeltmemesiydi. Ham mumdan ayrıca bulunan 234 seviyenin 205'i motorda da var (rastgele fiyatta 124). 80 grafik ayrıca çizilip gözle bakıldı. BIST'te canlı tablodan 13 ölçü (satış, kâr, FAVÖK, borç, büyüme, F/K, PD/DD, F-Skoru...) aynı. Puanlarda 450 sınama, 0 hata. ABD'de yıllık net kâr SEC bildirimleriyle 119/120 (tek fark JNJ 2022; bizim rakam Yahoo'nun).
- **Bulunan ve düzeltilen veri hataları:**
  1. Tablosunu dolar/avroyla tutan şirketlerde (THYAO, EREGL, PGSUS, TAVHL, ENKAI, BRSAN...) kaynak yıl sonu rakamını enflasyonla çarpıyor (2025: 1,243; 2024: 1,309 kat). `tablo._sahte_enflasyonu_geri_al`.
  2. KRDMD: kaynak yalnız D grubunun payını yazıyor (%68,4); şirketin tamamına çevrildi (`PAY_GRUBU`).
  3. Bankada özkaynağa azınlık payı da giriyordu (ISCTR 551,6 yerine 458,2 milyar).
  4. KCHOL ve SAHOL'da finans kolunun geliri satışa girmiyordu (`3CAC`).
  5. ABD'de Yahoo bir çeyreği eksik verince "son 12 ay" yerine eski yıl kullanılıyordu (AMZN, BA, NVDA); hazır son 12 ay tablosu okunuyor. Netflix'in FAVÖK'ü içerik gideri yüzünden iki katıydı.
- **Bulunan ve düzeltilen anlatım hataları:** "pahalı/ucuz" derken yanındaki ölçünün tersini söylemesi (ASELS, THYAO); zarar eden şirkete "kârı gerçek" diye yeşil; "0,0 yıl", "%+0"; Plan "alım yok" derken grafikte "stop" ve "hedef" yazması (BIMAS ve 7 hisse).
- **Bilinen kalan:** EKGYO, GUBRF, TOASO, TCELL'in geçmiş yılları Yahoo'dakinden farklı; neden olarak şirketin yılı yeniden yayımlaması düşünülüyor, KAP'tan doğrulanmadı. AVGO, ORCL, COST aralıkta yeni çeyrek açıkladı ama Yahoo'nun tablosunda henüz yok; ekranda not çıkar. Geçmiş kapanışların 4.150 gününden 472'si İş Yatırım'dakinden farklı (11 hisse): hepsi temettü gününden önce, oran temettüyle aynı; İş Yatırım temettüyü geriye doğru düşüyor, biz düşmüyoruz (hata değil). ABD bankalarında kredi karşılığı verisi yok.
- **Test:** `tests/test_bilanco.py` (+8), `tests/test_ilk_sayfa.py` (+2). Tam paket 1.255 geçti, 14 atlandı. Commit edildi, siteye gönderilmedi. Yatırım tavsiyesi değildir.

## 26.12.2026 · ABD bilançoları SEC'ten (kullanıcı isteği: "tüm verileri secden çeksene")
- **Yeni `bilanco/sec.py`:** 80 ABD şirketinin 76'sında mali tablo artık SEC'e verilen resmî 10-K ve 10-Q bildirimlerinden; çoğunda 11 yıl (önceden 4). Son 12 ay = son tam yıl + bu yılın başından bugüne − geçen yılın aynı dönemi, üçü de aynı etiketten; eksikse uydurulmaz. SEC'te fiyat YOKTUR: fiyat, piyasa değeri, sektör Yahoo'da kaldı.
- **Yahoo'nun kalan işi:** SEC'te etiketlenmeyen ya da yarım kalan satırlar (en çok brüt kâr, nakit, kısa vadeli borç); hangileri olduğu Temel > Notlar'da yazar. C, NEE, DUK, SO'nun son çeyreği SEC'in açık verisinde yok: tabloları Yahoo'dan. Yabancı şirketler (TSM) ve BRK-B de Yahoo'dan. SEC yanıt vermezse Yahoo açılır, kaynağı ekranda yazar.
- **Kazanılan:** NVDA, AVGO, ORCL, COST, CRM, LOW, TGT, DE en yeni çeyrekle; oranları Yahoo'nun güncel özetiyle aynı (30 büyük şirkette net kâr 30/30, PD/DD 30/30). Visa ve Philip Morris'in satışı düzeldi (Yahoo'nun tablosu indirim ve vergiyi düşmeden yazıyor).
- **Düzelen eski hata:** ABD bankalarında "son çeyrekte" diye yıllık büyüme yazılıyordu.
- **Bilinen fark:** faaliyet kârı artık bildirildiği hâliyle; bir kerelik gider ve satış kazancı içindedir (JNJ, PFE, LLY, GILD düşük, BA yüksek). ADBE ve NKE'nin aralıkta açıklanan çeyreği SEC'in açık verisine henüz düşmemiş; not çıkar.
- **Erişim:** sembol–numara listesi (www.sec.gov) otomatik istemciye kapalı (403), aşılmadı; 80 numara `sec.CIK`'te, SEC'in kendi kaydındaki sembolle doğrulandı. Listede olmayan hissede numara Yahoo'nun bildirim bağlantısından alınır ve SEC'te doğrulanmadan kullanılmaz (PLTR, COIN denendi).
- **Test:** `tests/test_bilanco.py` (+8). Tam paket 1.263 geçti, 14 atlandı. Commit edildi, siteye gönderilmedi. Yatırım tavsiyesi değildir.

## 26.12.2026 · Birleşik sınav: iyi şirket + ucuz fiyat + teknik alım yeri, ABD (kullanıcı onayı: "Sınava başla")
- **Sonuç: GEÇMEDİ** (RAPOR_51, PLAN.md 60, ön kayıt `a556a56`). "İyi şirket, fiyatı benzerlerinden ucuz" seçimi altı ay tutulunca, en büyük 300 ABD şirketinin ortalamasına göre aylık −0,15 / −0,15 / +0,40 puan (2012–2016, 2017–2021, 2022–2026). Yıllık %13,2; S&P 500 %14,3.
- **Teknik katmıyor:** ana yön süzgeci −0,07 / −0,10 / +0,22; alım yerini beklemek +0,17 / +0,22 / −0,16. Kural seçimlerin %25'inde çalıştı ve ortalama %4,1 daha pahalıya aldırdı.
- **Ekran:** Şirketler > "İyi ve ucuz" gözlem listesi (BIST 50'de yanında Teknik kararı), üstünde sınavın hükmü; Temel > "Puan nasıl hesaplandı?" aynı hükmü yazar (`karne.sinav_notu`, `sonuclar/birlesik.json`'dan). Karar, plan ve defter değişmedi.
- **Altyapı:** `olcum/birlesik_veri.py` (1.759 ABD şirketi, SEC veriliş günleri, fiyatlar; 538 MB önbellek, depoya girmez), `olcum/birlesik_testi.py`, `sec.kur(..., bilinen=)` o gün bilinmeyen bildirimi okumaz. Test: `tests/test_birlesik.py`.
- **Sırada olabilecek:** BIST'te aynı sınav, bilançoların açıklandığı günler toplanırsa. Eşik oynatıp ABD'de yeniden denemek YOK. Commit edildi, siteye gönderilmedi. Yatırım tavsiyesi değildir.

## 26.12.2026 · Şirketler sayfasının verisi her akşam siteye gider (kullanıcı onayı: "Evet, ekle")
- `aksam_gorevi.GONDERILECEK`'e beş dosya eklendi: `temel_evren`, `temel_evren_abd`, `temel_sektor`, `temel_tablo`, `tufe` (.json). Eklenmese sitedeki şirket listesi son elle gönderimde donardı.
- **Denetim (`bilanco/denetim.py`, yeni):** yalnız bilinen alanlar ve borsa sembolleri geçer; adet, maliyet gibi bir alan, yabancı sembol ya da yarım dosya varsa o akşam HİÇBİR dosya gönderilmez, nedeni günlüğe yazar. `olcu.py`'ye yeni ölçü eklenirse adı oraya da yazılır (test yakalar).
- **Boyut:** beş dosya sıkışık yaklaşık 0,5 MB; depo her akşam en çok bu kadar büyür. `temel_sektor` akşam yenilenmez, yalnız `python -m bilanco.evren --sektor` ile değişir.
- **Kontrol:** 607 şirketin kaydı ve 610 ham tablo yeniden üretilip denetimden geçti, sorun 0; yerel sahte depoyla gönderim sınandı. Tam paket 1.271 geçti, 14 atlandı, 0 kaldı. Gerçek akşam gönderimi henüz görülmedi. Yatırım tavsiyesi değildir.

## 26.12.2026 · Ana sayfa sadeleşti (kullanıcı isteği: "ana menüyü güzelleştir, Fintables/Midas gibi sade, anlaşılabilir olsun")
- **Yeni sıra:** büyük arama kutusu, altında türler ve tek satır hızlı seçim; çerçevesiz piyasa şeridi; yan yana üç kutu (Borsanın durumu, En çok yükselenler, En çok düşenler); "Ne yapmak istersin?" kartları. Hisse açılınca arama çubuğu eski yerinde ve düzeninde.
- **Tekrar kalktı:** hareketli hisseler hem listede hem altındaki düğmelerde yazıyordu; şimdi satırın kendisi düğme. BIST 50 kararları renkli çubukla da görünür (`sayfalar/ana.durum_karti`). Kısa yol kartlarının her yeri basılır.
- **Hız:** fiyat isteyen parçalar en son çizilir; menü fiyatları beklemez. Hiçbir sayfa, düğme ya da özellik kaldırılmadı; karar, plan ve defter kodu değişmedi.
- **Test:** `tests/test_arayuz.py` (+1), `tests/test_bugun.py` durum kartını yeni yerinde okur. Tam paket altı parçada çalıştı, kalan yok. 27.12.2026 siteye gönderildi (kullanıcı onayı). Yatırım tavsiyesi değildir.

## 27.12.2026 · Vadeye göre getiri, Favorilerim, Karşılaştır, Sektörler ve bilgisayarsız fiyat alarmı (kullanıcı isteği)
- **Getiri (`kurum/getiri.py`, tek hesap; grafik ile Karşılaştır aynı sayıyı yazar):** Teknik grafiğin altında 1 hafta, 1/3/6 ay, yılbaşı, 1/3/5 yıl. Basınca grafik o döneme gelir ve başlangıç kapanışını yazar. Geçmişi yetmeyen vade yazılmaz; temettü ve enflasyon hariç.
- **Favorilerim (`sayfalar/favori.py`):** varlık sayfasında yıldız, ana sayfada fiyat kutuları. Kayıt `kayitlar.py`'den geçer (`favoriler.csv`, depoya girmez). Sitede çalışması için `kayit_semasi.sql` Supabase'de BİR KEZ yeniden çalıştırılmalı (yeni tür "favori"; eski kayıtlar durur, yerel Postgres'te sınandı).
- **Karşılaştır (`sayfalar/karsilastir.py`):** aynı borsadan iki hisse; getiri çizgisi, vade tablosu ve `evren.OLCU` ölçüleri. ✓ o ölçüde iyi olan; öneri değildir. Banka ile sanayide yalnız ortak ölçüler.
- **Sektörler (`sayfalar/sektor.py`):** iş kolu başına günlük değişim, önceki günkü piyasa değeriyle ağırlıklı. Üçten az şirketli kol ve %25'ten büyük değişim (işlenmemiş bölünme) dışarıda.
- **Fiyat alarmı (`alarm_bulut.py`, `.github/workflows/fiyat-alarmi.yml`):** bilgisayar kapalıyken GitHub zamanlayıcısında çalışır; alarm Telegram'dan yazılır, liste botun sabit mesajında durur. Günlük herkese açık olduğu için betik kişisel hiçbir şey yazmaz. **Henüz canlı değil:** kod 27.12.2026 gönderildi (kullanıcı onayı); `ALARM_KURULUM.md`'deki adımlar kullanıcıda; GitHub'ın bilgisayarından Yahoo fiyatının geldiği gerçek ortamda görülmedi.
- **Test:** `tests/test_alarm.py` ve `tests/test_yeni_sayfalar.py` yeni. Tam paket 1.308 geçti, 14 atlandı; atlanan veritabanı testleri yerel sunucu açılıp ayrıca çalıştırıldı, geçti. Yatırım tavsiyesi değildir.

## 27.12.2026 · Fırsat alarmı: alım yerine gelen BIST 50 hisseleri, senaryosuyla (kullanıcı isteği)
- **`firsat_bulut.py` + `.github/workflows/firsat-alarmi.yml`:** hafta içi seansta yarım saatte bir, kapanışta iki kez; bilgisayar kapalıyken GitHub'da çalışır, fiyat alarmıyla aynı Telegram kurulumunu kullanır.
- **Yeni kural yok:** plan son kapanışın Teknik planı, senaryo `kutu.senaryolar`, şu anki fiyatla. Üç olay: alım yerine geldi, kırılım fiyatını geçti, şart kapanışla tamamlandı. UZAK DUR'da ve şu anki fiyatla planı kalmayan hissede haber yok (BIMAS 25.12: "alım yerine geldi" ile "alım yeri yok" aynı mesajdaydı, testi var).
- **AL demez:** alım kuralı sınavı geçmedi (RAPOR_39, 44, 46); her mesajda yazar. Haber verilen hissede şart kapanışta gelmezse akşam tek mesajla söylenir.
- **Sıklık:** son 40 işlem gününde 70 haber, günde ortalama 1,75, en çok 6 (günlük mumdan yaklaşık sayım; kazanç ölçümü değildir). Günde en çok 6 hisse, aynı haber 7 gün yinelenmez.
- `kurum/liste.hesapla` ikiye ayrıldı (`topla`, `coz`); sonucu aynı.
- **Test:** `tests/test_firsat.py`. Tam paket 1318 geçti, 14 atlandı. Yahoo yoğunken `test_site_aramayla_acilir_ve_hizli` bir kez süreden kaldı (30 sn); tek başına ve yeniden çalıştırınca geçti. Gerçek GitHub çalışması henüz görülmedi. Yatırım tavsiyesi değildir.

## 27.12.2026 · Site gönderimden sonra eski dosyalarla çalışıyordu; fiyat listesi 30 saniye takılıyordu (kullanıcının gördüğü hata)
- **Hata:** sitede "teknik_ekrani() got an unexpected keyword argument 'hesap'". Sunucu ana dosyayı yeniliyor, `kurum/`, `bilanco/`, `sayfalar/` gibi modüllerin eski halini bellekte tutuyordu (bellekteki `kurum/ekran.py` 2f64cd6'dan, 26.12, eskiydi).
- **Çözüm:** `yatirim_paneli.py` her açılışta program dosyalarının damgasına bakar (2 ms); değiştiyse eski modülleri ve önbelleği bırakır. Eski sürüm çalışırken dosyalar değiştirilip dosya izleyicisi kapalı sınandı: hata oluştu, düzeltmeyle yeniden başlatmadan geçti; ikinci değişiklikte de.
- **Yahoo toplu fiyat listesi** arada bir 30 saniye askıda kalıp düşüyordu (14 denemede 2). `evren.inatci`: 4 saniyede gelmeyen istek yeniden gönderilir. 30 gerçek denemede hata 0, en uzunu 5,4 sn.
- **Test:** `test_arayuz.py` (+1), `test_yeni_sayfalar.py` (+1). Tam paket 1320 geçti, 14 atlandı. Yatırım tavsiyesi değildir.

## 27.12.2026 · Bütün ekranlar ve düğmeler gerçek veriyle gezildi (kullanıcı sorusu: "fonksiyonlarda hata var mı")
- **Gezi (ayrı kopyada):** 16 açılışta 134 ekran (hisse, ABD, altın, kripto, döviz, endeks, petrol; Özet, Temel'in yedi bölümü, 12 araç) ve THYAO araçlarındaki 10 düğme. Çöken ya da "üretilemedi" diyen yok. Statik tarama temiz.
- **Düzeltilen 1:** vadeli kontrat değişirken üstteki fiyat yeni vadeden, grafik eski vadedendi (Brent 87,94 / 90,80; doğalgaz 3,13 / 3,44). `veri.vade_farki` ile açıkça yazıyor; motor değişmedi.
- **Düzeltilen 2:** Araçlar > Teknik ve temel'de bankaya "[KRİTİK] serbest nakit akışı negatif" ve alacak artışı uyarısı çıkıyordu; finans şirketinde sanayi ölçüleri yazılmaz (`hisse_analiz.bayraklar(finans=)`).
- **Test:** `tests/test_veri.py` (+2). Tam paket 1322 geçti, 14 atlandı. Yatırım tavsiyesi değildir.

## 27.12.2026 · VİOP bilmeyen için VİOP ekranı (kullanıcı isteği: "ben VİOP'tan anlamıyorum ... BİM VİOP'ta bunu öngörüyorum, bu mantıklı diye yazsın")
- **Sade kart (hisse > Araçlar > VİOP, en üstte):** Teknik'in planı aynı sayıda pay için hisse ve VİOP olarak yan yana; başlıkta sonuç ("hisse daha mantıklı", "para yetmiyor", "gözlem: sığıyor"), altında nedeni ve sırası. Plan yoksa Teknik'in senaryoları ve 1 sözleşmenin ne demek olduğu. Kesin kazanç dili yok, AL yazmaz.
- **Liste (Araçlarım > VİOP):** BIST 50'de yakın planı olan hisselerin VİOP karşılığı, gereken en az para. 25.12.2026 kapanışında 5 plan (ISCTR, GARAN, TOASO, THYAO, TUPRS), 100.000 TL ile hiçbiri VİOP'a uymuyor.
- **Gerçek vadeli fiyat (`risk/viop_bulten.py`):** Borsa İstanbul'un günlük VİOP bülteni (gün sonu; canlı değil). Vade, sözleşme büyüklüğü ve işlem miktarı da oradan. Okunamazsa eski teorik fiyata döner ve bunu yazar.
- **Hesap (`risk/viop_kiyas.py`, `risk/viop.viop_risk_hesabi` genişledi):** yeni fiyat ya da karar üretmez. Vade farkının erimesi kayba eklenir, adet kötü duruma göre çıkar.
- **Düzelen yanlışlar:** (1) 4 gün sonra biten sözleşmeyle 20 iş günlük plan hesaplanıyordu; (2) vadeli fiyat faizden tahmindi; (3) açık işlem, sektör ve düşüş freni VİOP'ta okunmuyordu; (4) tek sözleşmede de "yarısını sat" deniyordu; (5) VİOP parası ayrı kutudaydı, artık Teknik ve Risk'teki kutuyla aynı; (6) sayılar İngilizce biçimdeydi.
- **Kural kaynağı:** Borsa İstanbul VİOP Prosedürü Ek B (100 pay, ayın son iş günü, fiziki teslimat). **Teminat oranı (%15) varsayımdır:** Takasbank ve aracı kurum belirler, otomatik okunamadı, kullanıcı girer.
- **Yapılmayan:** kısa pozisyon (düşüş kuralı RAPOR_28'de tutmadı). VİOP'ta kazandırdığı ÖLÇÜLMEDİ; alım kuralının kendisi sınavı geçmedi (RAPOR_39, 44, 46).
- **Test:** `tests/test_viop.py` (17). Tam paket 1.339 geçti, 14 atlandı. 27.12.2026 siteye gönderildi (kullanıcı onayı). Sitede bülten okundu, liste ve THYAO ekranı açıldı (27.12.2026). Yatırım tavsiyesi değildir.

## 27.12.2026 · VİOP sekmesi tek cevap verir: fırsat var mı? (kullanıcı isteği: "viop sekmesine bakıcam fırsat var diyecek"; deneme defteri İSTENMEDİ, ekleme)
- **Araçlarım > VİOP'un en üstünde** dört cevaptan biri: FIRSAT VAR (gözlem), KAPANIŞI BEKLE, fırsat yok ama beklenenler var, fırsat yok (nedeniyle). Fırsatta sözleşme kodu, adet, giriş sınırı, hedef, stop, teminat ve en çok kayıp yazar. Hisse sayfasındaki VİOP kartının başlığı da aynı cevaptır.
- **Yeni kural yok (`viop_kiyas.firsat`):** Teknik'in şartı son kapanışta gelmişse ve plan VİOP'a uyuyorsa (para yetiyor, beklemenin bedeli kazancı yemiyor, sözleşme işlem görüyor, fren kapalı). Gün içinde "var" denmez. AL değildir: kural sınavı geçmedi, aynı kutuda yazar.
- Liste artık açık işlemleri ve kayıp frenini de okur (`_viop_sinir`, kartla ortak); "BIST 50'yi şimdi tara" düğmesi burada da var. Bülten ile liste ayrı gündense hissenin bülten günündeki kapanışı kullanılır.
- **Sıklık (kazanç ölçümü DEĞİL):** 09.07–23.12.2026 arasından 40 gün, VİOP'u olan BIST 50 hisseleri; şart 6 kez geldi. Bugünkü %3 vade farkıyla FIRSAT VAR 100.000 TL'de 0, 1.000.000 TL'de 1 kez çıkardı; fark %1 olsaydı 1 ve 5. Yani cevap çoğu gün "yok"tur; sık çıksın diye eşik oynatma.
- **Test:** `tests/test_viop.py` (20). 27.12.2026 siteye gönderildi (kullanıcı onayı). Yatırım tavsiyesi değildir.

## 27.12.2026 · Arayüz elden geçti, "Yatay gidenler" listesi (kullanıcı isteği: "geliştirmeye devam et, arayüzü de güzelleştir, tara, eksik neler var")
- **Bütün sayfalar gezildi (bilgisayar ve telefon).** Hiçbir özellik silinmedi; karar, plan ve ölçüm kodu değişmedi.
- **Görünüm:** menüde sekiz sayfa da sığıyor ("1 more" altında Araçlarım gizleniyordu; Usta yatırımcılar > Ustalar, Enflasyon hesabı > Enflasyon). Fiyat başlığı sadeleşti. Karar kartının çerçevesi karara göre renkli, senaryolar yan yana üç kart. Yazı tipi her yerde Inter (tema: `.streamlit/config.toml`). Hızlı seçim tek satır. Kart biçimi `kt_` önekli anahtarla verilir (`arayuz.CSS`).
- **Ana sayfa:** dördüncü kutu "Şarta en yakınlar" (Bugün'deki satırların aynısı) ve "VİOP'ta fırsat var mı?" kısa yolu (`araclarim?arac=VİOP`; öteki araçlar da adresle açılır).
- **Düzelen hatalar:** Araçlarım > Tarayıcı'daki "Aç" hiçbir şey yapmıyordu; kısa yol kartlarının yalnız başlığı basılıyordu; Şirketler ve Sektörler tablolarında sayılar İngilizceydi (665.2 > 665,2); Bugün tablosunda satış sütunu kesiliyordu.
- **Hisse > Araçlar:** önce o hisseye ait olanlar (Risk, VİOP, Teknik ve temel); açılışta Sıralama yerine Risk gelir.
- **Yatay gidenler (Tarayıcı, `kurum/yatay.py`):** 30, 45 ya da 60 günde iki sınır arasında en az üç kez uçtan uca giden BIST 50 hisseleri; yer, genişlik ve Teknik kararı. Listeye yeni alan `bant` (akşam yazılır, `liste.denetle` tanır). Karar üretmez, kazandırdığı ÖLÇÜLMEDİ, ekranda yazar (RAPOR_40).
- **Test:** `tests/test_yatay.py` yeni. 27.12.2026 siteye gönderildi (kullanıcı onayı). Yatırım tavsiyesi değildir.

## 27.12.2026 · Banka ve holding ölçüleri, KAP duyuruları, sektöre dokununca şirketler (kullanıcı isteği: "3 ve 4'ü ekle, sektöre dokununca şirketleri ve artışını göstersin")
- **Sektör:** harita kutusuna ya da Şirketler > Sektörler satırına dokununca pencere açılır: şirketler, son günkü artış, dokununca hisse sayfası. Eskiden liste haritanın en altına yazılıyordu, basan fark etmiyordu.
- **Banka (`bilanco/banka_oran.py`):** sermaye yeterliliği, takipteki kredi ve karşılığı; kaynak Türkiye Bankalar Birliği (üç aylık, ilk veri haziran 2026, 12 banka; ALBRK katılım bankası, yok). "Sermayesi yeterli mi?" ve "Kredileri sağlam mı?" soruları artık bunlarla cevaplanır; banka puanının iki parçası da bunları okur, yani **banka puanları değişti**. Ustalar'a iki soru eklendi.
- **Holding (`bilanco/holding.py`):** Temel > Fiyatı'nda elindeki varlıkların değeri. SAHOL şirketin kendi aylık tablosundan (hesabımız %63 iskonto, şirketin 30.11 tablosu %62). KCHOL yalnız borsadaki payları (oranlar sunum ve rapordan, `KOC` elle güncellenir). Öteki holdinglerin resmî pay belgesi okunmadı, hesap yazılmaz. Gayrimenkulde net varlık oranı ve stok/ekspertiz uyarısı.
- **Olaylar (`bilanco/olay.py`):** Temel'de yeni bölüm; geri alım, yeni iş, borçlanma, sermaye artırımı, birleşme, dava. KAP sitesi otomatik okumaya kapalı olduğu için haber başlığından okunur, aslı kap.org.tr. Sermaye ve temettü kaydı İş Yatırım'dan. Puana ve karara KATILMAZ, etkisi ölçülmedi. MKK'nın resmî servisi için kullanıcının üye olup anahtar alması gerekir.
- **Akşam:** iki kaynak haftada bir sorulur (`tazele.aksam`); `banka_oran.json` ve `holding_nad.json` gönderim listesinde ve denetimde. Yeni kütüphane: `xlrd` (Bankalar Birliği eski Excel biçimi kullanıyor).
- **Test:** `tests/test_banka_holding_olay.py` (18). 27.12.2026 siteye gönderildi (kullanıcı onayı). Yatırım tavsiyesi değildir.

## 27.12.2026 · "Elinde varsa" geri geldi, kart tepki yükselişini ve trade planını söylüyor (kullanıcı isteği)
- **Elinde varsa (Plan'ın altında, `kutu.elinde`):** zararı sınırlama yeri, kârdaysa bakılacak ilk direnç, ekleme sözü. 26.12 sadeleşmesinde ekrandan düşmüştü. Kullanıcı kaça ve kaç adet aldığını yazarsa kârı ve bu yerlerdeki sonucu hesaplanır; portföyde kayıt varsa kendiliğinden dolar, yazılan kaydedilmez.
- **Kartta trade satırı (`kutu.trade`, anlamı `anlam._tepki`):** plan varsa şart fiyatı; ana yön aşağıysa "Tepki yükselişi var / yok", önündeki direnç, hangi fiyatın altında biteceği. 25.12 kapanışında ASELS, ECILC, GLRMK'da var.
- **Ölçüm T20 (RAPOR_52, ön kayıt `91a22b8`): GEÇMEDİ.** Tepkinin ilk günü alıp 10 gün tutmak −0,14 / −1,06 / −2,46; kazanan %45 / %41 / %41; hacim şartı da düzeltmedi. Bu yüzden satır "alım yeri değil, izleme bilgisidir" der. Karar, plan, defter değişmedi; başka tepki tanımı bu veride denenmez.
- **Yeni denetçi kuralları (`cumle.py`):** tepki, ilk direnç, zararı sınırla. Eski bir yanlışı da yakaladı: üstte direnç varken "Üstte kayıtlı direnç yok; kırılım planı kurulamaz" yazıyordu (ENERY), düzeldi.
- **Kısa trade aralığı (kartta, `kutu.al_sat_aralik`, `anlam._aralik`):** kullanıcının tanımı "CCOLA'yı 74,50'den alıp 77,50'den satmak": ilk destek alış tarafı, ilk direnç satış tarafı, en iyi hâlde masraf sonrası getiri, fiyatın aralıktaki yeri, bozulduğu fiyat. CCOLA'da 74,50–75,80 ve 76,40–77,40. UZAK DUR'da da yazar. Yeni ölçüm yapılmadı: destekten alım zaten ölçülmüştü (`tepki_testi.json`: isabet %43 / %63, 1 lira riske −0,27 / −0,09; RAPOR_34, 40), kartta bu yazar. Planın alım yeri aynı destekse yinelenmez.
- **Test:** `tests/test_tepki_trade.py` (14). Tam paket 1.387 geçti, 14 atlandı; `kurum_tarama --gecmis` 650 analiz, sorun 0. 27.12.2026 kullanıcı onayıyla `main`e gönderildi. Yatırım tavsiyesi değildir.

## 27.12.2026 · "Kırılım gerçek mi?" kutusu (kullanıcı isteği)
- **Hisse sayfasında, Plan ile Elinde varsa arasında (`ekran._kirilim_kutusu`, `kutu.kirilim`):** son 10 iş günündeki yukarı kırılımın hali (henüz belli değil, şimdilik tuttu, şüpheli, yalancı çıktı, artık geçersiz, gün bitmedi), kırıldığı günün hacmi, hangi fiyatın altında bozulacağı ve sıradaki kırılım yeri (kilit fiyatın kendisi).
- **Anlamı `anlam._kirilim`:** deneme süresi 5 gün, RAPOR_6'daki ölçümle aynı. Gün içindeki fiyat kapanış sayılmaz. Karar, plan ve defter değişmedi.
- **Altındaki oranlar RAPOR_6'dan okunur (`olasilik.kirilim_sinavi`):** 10 kırılımdan yaklaşık 5'i 5 günde geri döndü, 1,5 kat hacimlilerde 4'ü (üç dönemde de). Yeni ölçüm yapılmadı. Hacimli kırılımı almak da endeksi geçmedi. Yalnız hisselerde yazar; altın ve dövizde hacim aranmaz.
- **Yeni denetçi kuralları (`cumle.py`):** kırılımın hali, günü, hacmi ve sıradaki yer ham kapanışlardan ayrıca sınanır.
- 25.12 kapanışında yalancı çıkan 4 hisse (biri BIMAS 397, biri AKSEN 64,15), belli olmayan 7 (biri ISCTR 11,49), tutan THYAO 327, şüpheli AKBNK 58,10.
- **Test:** `tests/test_kirilim.py` (22). `kurum_tarama --gecmis` 650 analiz, sorun 0. 27.12.2026 kullanıcı onayıyla `main`e gönderildi. Yatırım tavsiyesi değildir.

## 27.12.2026 · Tarama: BIST, ABD, altın, kripto, döviz ve VİOP; bulunan yanlışlar düzeldi (kullanıcı isteği)
- **Tarandı:** 183 varlık (BIST 104, 4'ünün geçmişi yetmedi; ABD 56, emtia, kripto, döviz, endeks) ve VİOP'taki 47 hisse sözleşmesi. Metin, grafik ve plan birbirine karşı denetlendi; 18 grafik ham fiyattan ayrıca çizilip planla gözle kıyaslandı. Yeni ölçüm yapılmadı, karar ve plan kuralı değişmedi.
- **Düzelen yanlışlar:** (1) altın sayfasındaki VİOP aracı "yalnızca BIST hisseleri" diyordu; bültende gram altın, ons altın, ons gümüş, dolar ve BIST 30 var. (2) Ana sayfada gram altının değişimi iki ayrı günün kuruyla hesaplanıyordu (%+0,90; doğrusu %+1,17, `ana._gram`). (3) 5 günde geri dönen kırılım kutuda "yalancı", grafikte işaretsizdi (`grafik._bozuk`). (4) Plan varken grafik başka yolu çiziyordu (COST, DIS, ENERY). (5) %11 uzaktaki plan "trade planı var" diye yazıyordu; artık "Trade planı uzak". (6) Masrafa değmeyen aralık trade aralığı diye yazıyordu; en iyi hâlde net %2 altıysa "dar, trade'e değmez" (`anlam.DAR_KAR`). (7) Altın ve petrol sayfasında konuyla ilgisiz Yahoo haberi çıkıyordu (`HABER_KONU`).
- **Hız:** BIST 50 güç sırası her hisse sayfasında baştan hesaplanıyordu (yaklaşık 1,2 sn); anahtar artık yalnız veriye bağlı (`ekran._evren_anahtari`).
- **Yeni:** kısa trade aralığı ABD, altın, emtia ve kriptoda da yazar ("bu pazarda sınanmadı"); Tarayıcı'da "Alış tarafındakiler" (`kurum/kisa_trade.py`, liste dosyasında `aralik` alanı); VİOP sekmesinde BIST 50 dışındaki 7 hisse (TKFEN'in yakın planı görünmüyordu) ve altın, gümüş, dolar, BIST 30 tablosu (`viop_kiyas.diger`, `viop_bulten.DIGER`); altın sayfasında VİOP kartı. Motor bu varlıklarda sınanmadığı için orada "fırsat var" denmez, en çok "şart geldi (gözlem)".
- **VİOP sonucu (25.12 kapanışı):** hiçbir sözleşmede fırsat yok. 1 milyon TL ile bile yalnız TUPRS ve TKFEN "şart bekleniyor".
- **Test:** `tests/test_kisa_trade.py` (yeni), `test_viop.py`, `test_tepki_trade.py`. Tam paket 1.424 geçti, 14 atlandı; `kurum_tarama --gecmis` 650 analiz, sorun 0. 27.12.2026 kullanıcı onayıyla `main`e gönderildi. Yatırım tavsiyesi değildir.

## 27.12.2026 · Temel puan BIST'in geçmişinde sınandı: GEÇMEDİ (RAPOR_53, kullanıcı isteği: "10/10 analiz")
- **Neden:** şartnamenin on maddesi yazılımı ölçüyor ve kapalı; en büyük boşluk temel puanın BIST'te hiç sınanmamış olmasıydı. Açıklanma günleri toplanmadan sınandı: bilanço yasal son günden SONRA bilinir sayıldı. Ön kayıt `33a6cdb` (PLAN.md 62), sonuçtan önce.
- **Sonuç:** en yüksek puanlı beşte bir, 100 hissenin ortalamasına göre aylık −0,77 / +0,22 / +0,67 puan; BIST 100'e göre +0,55 / −0,60 / −0,50. "İyi şirket, ucuz fiyat" −0,51 / +0,24 / −0,30. Ana yönü aşağı olanı almamak katkı vermedi. Ağırlık, süre ve evren OYNATILMAZ.
- **Yöntem kontrolü:** enflasyonla yeniden yazılmış kâr o günkü raporun parasına geri çevrildi (`temel_bist_testi.kes`); BIMAS 2025/9 11,253 milyar = o gün açıklanan. 1.282 örneğin %93 kadarı %1 içinde. Portföy kodu kullanılmadan ayrı hesap aynı işaretleri verdi.
- **Ekranda:** Şirketler > En yüksek puan ve İyi ve ucuz listelerinde, hisse sayfasındaki karnede "BIST'in geçmişinde sınandı, geçmedi" yazar (`karne.bist_notu`, kayıtlı sonuçtan). Puan ve karar değişmedi.
- **Düzelen:** geçmiş F/K hesabı 2024'te uzatılan bilanço sürelerini bilmiyordu (SPK 10 ve 6 hafta ek süre); artık `gecmis.bilinir` kullanılır.
- **Dayanıklılık:** 14 zor varlık (yeni halka arz, banka, sigorta, holding, GYO, dolar bazlı şirket, ABD, kripto, gümüş, kur, endeks) üç bölümüyle açıldı, hata yok.
- **Test:** `tests/test_temel_bist.py`. Tam paket 1.432 geçti, 14 atlandı; `kurum_tarama --gecmis` 650 analiz, sorun 0. 27.12.2026 kullanıcı onayıyla `main`e gönderildi. Yatırım tavsiyesi değildir.

## 28.12.2026 · Gün içi okuma ilk kez gerçek seansla sınandı (kullanıcı isteği: "geliştirmeye devam")
- **Nasıl:** 28 Aralık seansının gerçek 5 dakikalık fiyatlarıyla BIST 50, günün beş saatinde (10.20, 11.30, 13.00, 15.30, 17.40) açılmış gibi okundu ve kapanışla karşılaştırıldı. 250 okumada hata, yanlış cümle ve kapanış dili yok; kararın kapanıştan farklı olduğu yalnız iki okuma var (10.20 PGSUS, 13.00 ASELS). Tekrar oynatmadır: açık seansta canlı sayfaya bakılmadı.
- **Düzelen 1, gün sonu hacim tahmini şişiyordu:** Yahoo, BIST'in ilk saatlik mumunun (10.00-10.30) hacmini hep 0 veriyor. Son 39 gün x 50 hissede saat 13.00 tahmini gerçeğin ortanca 1,51 katıydı, şimdi 1,00 (`veri_motoru._ilk_mum_eksigi`). %25 yakınlıktaki tahmin oranı 13.00'te %21'den %74'e çıktı. Gün içinde zayıf hacim "güçlü" görünebiliyordu; kapanış kararı ve defterler etkilenmemişti.
- **Düzelen 2, akşam görevi:** bilgisayar 19.20'de açıldı, internet daha yoktu; görev iki kez `NoneType` hatasıyla çöktü. Artık internet için en çok 5 dakika bekler (`aksam_gorevi.ag_bekle`), gelmezse nedeni "internet yok" diye yazar.
- **Yeni 1, "Dün akşamki plan" satırı (hisse kartı, yalnız seansta):** gün içinde plan fiyatı oynuyor (ISCTR 13,90 / 14,05 / 13,90). Satır dün akşamki fiyatı sabit tutar: geçildi mi, geçilip altına mı döndü, oraya indi mi, stopun altında mı (`anlam.plan_hali`, `anlam.dun_plani`, `anlik.dun_plani`; `cumle.py`'de yedi kural). Kart zaten aynı fiyatı "bekleniyor" diye yazıyorsa satır çıkmaz.
- **Yeni 2, "Şarta en yakınlar" canlı:** ana sayfa ve Bugün sayfası seansta dünkü fiyatı gösteriyordu; artık bugünkü fiyat ve planın hali yazar (`yakin.bugunku`, `yakin.durum`). VİOP sekmesi cevabın eski kapanışla verildiğini söyler ve tarama düğmesine yönlendirir.
- **Karar, eşik, plan hesabı değişmedi.** Defter eklenmedi.
- **Test:** `test_canli_okuma.py`, `test_yakin.py`, `test_aksam_gorevi.py`. Tam paket 1.439 geçti, 14 atlandı; `kurum_tarama --gecmis` 650 analiz, sorun 0. 20.00 akşam görevi yeni kodla tamamlandı (veri günü 28.12). 28.12.2026 kullanıcı onayıyla `main`e gönderildi (akşam defterlerinin yeni satırları hariç, onlar yerelde). Yatırım tavsiyesi değildir.

## 28.12.2026 · Bir saatlik tur: kısa trade aralığı sınandı (RAPOR_54, GEÇMEDİ), BIST 50 listesi kendini yeniliyor (kullanıcı isteği)
- **Kısa trade aralığı (T24, PLAN.md 63, ön kayıt `801f4c0`):** karttaki "ilk destekten al, ilk dirençte sat" ilk kez aynen ölçüldü. Dört pazarda da GEÇMEDİ. BIST işlem başına net %−0,91 / −0,61 / −1,05 (22.633 işlem, kazanan %42–46), ABD −0,13 / −0,08 / −0,18,
  altın-petrol-doğalgaz −0,57 / −0,26 / −0,70, kripto −1,00 / −0,54 / −0,95. Kartın eski "10 denemenin 4–6'sı" sözü eski motorun benzer kuralındandı; artık bu ölçümden okunur (`olasilik.aralik_sinavi`, `kutu.aralik_gecmisi`). Gümüş, gram ve dövizde "sınanmadı" kalır. Aralık silinmedi.
- **BIST 50 listesi:** süresi 31.12.2026'da doluyor, yalnız elle yenileniyordu. Akşam görevi çeyrek başında Borsa İstanbul'dan alır (`tarayici.liste_tazele`); dosya eski döneme aitse, 50 hisse değilse ya da eskisiyle 35'ten az ortaksa eldeki liste değişmez. `bist50.json` gönderilenlere eklendi:
  gitmezse site, yeni giren hisse yüzünden bütün akşam listesini reddederdi.
- **Endeksten çıkan hisse:** açık kayıtları karnede kalır (`analist_defteri.eski_uyeler`); yoksa zayıflayıp çıkan hisseler silinir, karne iyi görünürdü. Yeni kayıt almaz, listeye girmez.
- **Söz düzeltmeleri:** pazartesi ve tatil sonrası "Dün akşamki plan" yerine "25.12 kapanışındaki plan"; iki yakın plan varsa kart ikisini de yazar ve grafikte hangisinin çizili olduğunu söyler (AMZN, AVGO, GM; `cumle.py`: "bekleyen plan").
- **Açık piyasada deneme:** ABD seansı açıkken 56 hisse ile altın, petrol, kripto ve döviz (72 varlık) canlı fiyatla okundu, sorun yok. ABD'de gün sonu hacim tahmini doğru (ortanca 0,96). 15 varlığın üç bölümü (45 ekran) hatasız.
- **Karar, eşik ve plan hesabı değişmedi.**
- **Test:** `test_aralik_olcumu.py` (yeni), `test_tarayici.py`, `test_analist_defteri.py`, `test_aksam_gorevi.py`, `test_tepki_trade.py`. Tam paket 1.449 geçti, 14 atlandı; `kurum_tarama --gecmis` 650 analiz, sorun 0. 28.12.2026 kullanıcı onayıyla `main`e gönderildi (akşam defterlerinin yeni satırları hariç, onlar yerelde). Yatırım tavsiyesi değildir.

## 28.12.2026 · Özet'te "Fiyatını ne etkiler?" (kullanıcı isteği: "tüpraş petrol, thy petrol, tralt altın")
- **Ne:** kartta tek satır ("Fiyatını etkileyenler: ..."), altta kutu: etken, neden, son 1 aydaki değişimi, şirketin lehine mi aleyhine mi, son iki yılda hissede izi görünüyor mu. `kurum/etki.py` (harita + hesap), `ekran._etki_kutusu`, `yatirim_paneli.fiyat_etkenleri`.
- **Kapsam:** BIST 50 + VİOP'taki 7 hisse elle yazıldı (şirket raporu ve aracı kurum notlarından doğrulandı), BIST'in kalanı iş kolundan (624 hissenin 519'u), büyük ABD hisseleri. İş kolu bilinmiyorsa kutu çıkmaz, etken uydurulmaz.
- **Ölçü:** hissenin endeksten ayrılan haftalık getirisi ile etkenin ilişkisi, 104 hafta. THYAO-petrol −0,40, PGSUS-petrol −0,42, TRALT-altın +0,32, GUBRF-altın +0,42, TUPRS-rafineri marjı +0,45. EREGL ile ABD çelik fiyatı gibi 31 çiftte iz yok; ekranda "belirgin izi görünmüyor" yazar.
- **Rafineri marjı:** dizel vadelisi (HO=F) x 42 − Brent. Tüpraş'ın açıkladığı marj değildir, göstergesidir.
- **Sınır:** faiz, ihale, konut talebi, elektrik fiyatı gibi etkenlerin sayısı yok, yalnız adı ve nedeni yazar. Kakao fiyatı (CC=F) Yahoo'dan gelmiyor. Karara, puana ve plana katılmaz (RAPOR_4: dış etkenler yönü önceden haber vermedi).
- **Düzelen:** eski `etkenler.py` TAVHL ve CLEBI'ye "yakıt en büyük gider" diyordu; havalimanı işletirler, uçak işletmezler.
- **Test:** `tests/test_etki.py`. Tam paket 1.455 geçti, 14 atlandı. 28.12.2026 kullanıcı onayıyla `main`e gönderildi (akşam defterlerinin yeni satırları hariç, onlar yerelde). Yatırım tavsiyesi değildir.

## 28.12.2026 · Takvim, bilanço beklentisi, sade portföy özeti, politika faizi (kullanıcı isteği: "eksiklikleri ekle")
- **Takvim (`bilanco/takvim.py`, `kurum/gundem.py`):** Merkez Bankası ve Fed karar günleri resmî sayfalarından, enflasyon günü TÜİK'in ulusal veri takviminden, resmî tatiller kanundan. TÜİK 2027 listesini daha yayımlamadı: gün kuralla bulunur (ayın 3'ü, tatilse sonraki iş günü)
  ve "tahminî" yazar. Dinî bayram ve arife yok (tarihi doğrulanmadan yazılmaz). Ana sayfada tek satır, hisse kartında yalnız 7 gün içindekiler, altta "Önündeki günler" kutusu. Bilanço ve temettü günü Yahoo'nun tahmini.
- **Yenileme:** akşam görevi (`bilanco/tazele.py`), dosya `olcum/sonuclar/takvim.json`; gönderilenlere ve denetime eklendi. Kaynak yanıt vermezse ya da tablo kısalırsa eldeki durur.
- **Bilanço beklentisi:** Temel > Bilanço'nun altında "Kâr beklentiyi karşıladı mı?" tablosu ve sıradaki beklenti (önceden yalnız Notlar'da tek cümleydi, o da duruyor). ISCTR'de Yahoo'nun üç çeyreği toplamı kendi mali tablomuzla aynı (1,62 TL).
- **Portföy:** risk hesabı zaten vardı ama teknikti; üstüne "Kısaca" kutusu geldi: tek hisse ve sektör yığılması, birlikte oynayanlar, kötü günde ve borsa %10 düşerse kayıp (`risk/portfoy_ozet.py`). Eski bölümler duruyor.
- **Etken notu:** Merkez Bankası faizinin bugünkü hali ve sıradaki karar günü yazar (`etki.faiz_soz`).
- **Yapılamadı:** elektrik fiyatı. EPİAŞ verisi 2024'ten beri kullanıcı adı ve şifre istiyor; hesabı kullanıcının açması gerekir.
- **Karar, plan ve puan değişmedi.**
- **Özet'te bilançonun yalnız günü yazar:** kullanıcının 26.12.2026 kararı (ilk sayfada bilanço yok) korunur; beklenti sonucu Temel'dedir. İki test yalnız "Bilanço günü" sözüne izin verecek kadar daraltıldı.
- **Test:** `tests/test_gundem.py`, `test_aksam_gorevi.py`, `test_ilk_sayfa.py`, `test_ozellik_kaybi.py`. Tam paket 1.464 geçti, 14 atlandı. 28.12.2026 kullanıcı onayıyla `main`e gönderildi (akşam defterlerinin yeni satırları hariç, onlar yerelde). Yatırım tavsiyesi değildir.

## 29.12.2026 · Alım sebepleri trendden bağımsız sayılıyor, açılış önce bugünü söylüyor (kullanıcı isteği: "sadece yükselirken mi alacağız", "BIST çok arttı, piyasa kırmızı diyor")
- **Neden:** BIST 100 o gün %+3,92 yükseldi; ana sayfa yalnız 200 günlük ortalamaya bakıp "Piyasa kırmızı" yazıyordu, 50 hissenin 39'u yalnız ana yön yüzünden UZAK DUR'daydı ve kart bunun dışında bir şey söylemiyordu.
- **Alım sebepleri (`kurum/sebep.py`, anlamı `anlam._sebep`):** 200 günlük ortalamayı şart koşmayan sekiz sebep: destekten dönüş, hacimli kırılım, güçlü alıcı günü, kısa yönün dönmesi, satış yorgunluğu, yükselen dip, endeksten güçlü olma, borsanın güçlü günü. En az dördü
  bir aradaysa, içlerinden biri fiyatın kendi olayıysa ve fiyat kovalanmıyorsa "fırsat gözlemi". Kartta tek satır (`kutu.sebep`), grafiğin altında kutu (`kutu.sebep_kutusu`): sebebin günü ve fiyatı, olmayanın ne olursa geleceği. Yalnız BIST hisselerinde (endekste ve başka pazarda yok).
- **Listeler:** ana sayfada "Fırsat gözlemi" kutusu, Bugün sayfasında ve taramada tablo; liste dosyasında `sebep` alanı.
- **Ölçüm (RAPOR_55, ön kayıt `975616d`, `on-kayit-64` dalında): GEÇMEDİ.** Endekse göre 10 günde −1,00 / −0,82 / −0,89; ana yönü aşağı hissede −2,16 / −0,29 / −2,28. Bu yüzden AL yazmaz, UZAK DUR kalkmaz; kart sonucu yanında yazar. Eşik ve sebep listesi oynatılmaz.
- **Piyasa yazısı (`bugun.canli_gorunum`):** önce günün hareketi, sonra uzun vadeli yön: "Borsa bugün sert yükseldi (%+3,92). Uzun vadeli yönü hâlâ aşağı." İkisi ters ise renk turuncu. "Piyasa kırmızı / sarı / yeşil" sözleri kalktı. Düşüş döneminde gelen 63 sert günün geçmişi yanında yazar.
- **Yeni denetçi kuralları (`cumle.py`):** dokuz kural; sebep sayısı ve her sebebin fiyatı, günü, hacmi ham mumlardan sınanır.
- **Karar, eşik, plan ve defter değişmedi.**
- **Test:** `tests/test_sebep.py` (yeni). `test_bugun.py` yeni sözlere göre; `test_ekranlar_ayni.py`'de iki test kayıtlı verinin gününe sabitlendi (veri 18.12.2026'da bitiyor, takvim ilerleyince "güncel değil" diye kalıyordu). Tam paket (1.488 test) hatasız, sekiz parçada koştu; `kurum_tarama --gecmis` 650 analiz, sorun 0. 20.00 akşam görevi yeni kodla tamamlandı. 29.12.2026 kullanıcı onayıyla `main`e gönderildi (akşam defterlerinin yeni satırları hariç, onlar yerelde). Yatırım tavsiyesi değildir.

## 29.12.2026 · Özet + Teknik sayfası sadeleşti, bütün sayfa taranıyor (kullanıcı isteği: "her yerde aynı kelimeler var, teknik analizi etkilemeden sadeleştir, tarama yap")
- **Sonuç:** altı hissede sayfa ortalaması 680 kelimeden 510'un altına indi. "Yatırım tavsiyesi değildir" 6 yerine 1 kez (kartta; uygulamanın altındaki genel uyarı ayrıca durur).
- **Kural, her bilgi tek yerde:** sebeplerin geçmiş sayıları yalnız kendi kutusunda, kartta tek söz; görüşün değiştiği fiyat yalnız "Düşerse"de; genel takvim günleri yalnız "Önündeki günler" kutusunda (kartta yalnız hissenin bilanço ve temettü günü); eksik sebepler tek satırda. Kısa trade
  aralığının işlem başına sayıları Tarayıcı'daki listede ve RAPOR_54'te. Hiçbir bölüm kaldırılmadı.
- **Teknik analiz değişmedi:** 50 hisse x 6 gün (300 analiz) önce ve sonra karşılaştırıldı; karar, plan, seviye, stop, hedef, adet ve sebep sayısı birebir aynı. Yalnız 3 analizde nedenin SÖZÜ değişti.
- **Düzelen yanlış ve çelişkiler:** (1) BIMAS, TUPRS: başlık "kazanç yeri riske göre dar", Plan "1 TL riske 2,7 TL kazanç yeri" diyordu; dar olan bugün gelen kırılımdı, artık öyle yazar. (2) BIMAS: aynı kırılım bir kutuda 399,25, ötekinde 399,75 idi. (3) Sebep kutusu geçmiş sonucu dört sebep yokken de
  "böyle günlerde" diye yazıyordu. (4) ASELS: "kovalamak riskli" artık "bugünkü fiyattan" der, kırılım planıyla çelişmez. (5) Takvimde aynı açıklama iki kez yazılıyordu.
- **Yeni tarayıcı (`olcum/sayfa_tarama.py`, `--gecmis`):** sayfayı kullanıcının gördüğü gibi açar; tekrar, uzunluk (en çok 600 kelime), eksik bölüm ve bölümler arası fiyat, sayı, karar çelişkisi arar. BIST 50, 18 ABD hissesi, altın, emtia, kripto, döviz, endeks; geçmiş 6 gün ve seans içi hali: 417 sayfa, sorun 0.
- **Test:** `tests/test_sayfa_sade.py` (yeni); değişen sözler için `test_sebep.py`, `test_tepki_trade.py`, `test_kirilim.py`, `test_gundem.py`, `test_etki.py`. Tam paket hatasız; `kurum_tarama --gecmis` 650 analiz, sorun 0. 29.12.2026 kullanıcı onayıyla `main`e gönderildi (akşam defterlerinin yeni satırları hariç, onlar yerelde). Yatırım tavsiyesi değildir.

## 29.12.2026 · Bugün oluşan alım yeri "şart gelmiş" gibi görünmüyor (kullanıcı sorusu: "BIMAS bugün zaten aynı hareketi yapmadı mı, alım demesi gerekmez mi")
- **Cevap:** hayır. 408,25 dün dirençti (403,50–408,25); fiyat 391,50'den gelip kırdı ve 409'da kapandı. Yer ancak o kapanışla destek oldu; şart hep DÜNKÜ yere göre aranır (`karar.tetik`), yoksa her yükselen gün kendi desteğini üretip "alım" derdi. O gün gelen şart kırılımdı
  (399,25), ama 409'dan alınca kazanç/risk 0,2: ilk satış yeri 403,57 zaten geçilmişti. Bu yüzden BEKLE.
- **Düzelen yazı:** plan "408,25 seviyesine (fiyat zaten burada) değip o gün yükselerek" diyordu ve o günkü mum bunu sağlıyor görünüyordu; aynı gün 6 hissede vardı. Artık "408,25 civarına yeniden inip" ve "bu yer son gün oluştu, o günkü yükseliş şart sayılmaz" yazar (kart, liste, Telegram tablosu, PDF).
- **Anlamı `anlam.yer_hali`** (yeni / eksik), denetçi kuralı "yer son gün oluştu". Karar, plan ve fiyatlar 300 analizde birebir aynı.
- **Test:** `tests/test_sayfa_sade.py`. Tam paket hatasız. 29.12.2026 kullanıcı onayıyla `main`e gönderildi (akşam defterlerinin yeni satırları hariç, onlar yerelde). Yatırım tavsiyesi değildir.

## 29.12.2026 · "Bugünün alım yerleri": güçlü destek, stop ve satış yeriyle (kullanıcı isteği: "hiçbir gün alım yazmıyor", "güçlü desteğe gelmiş oradan dönecek, stop-loss olacak, şişenin desteği çalışmaz")
- **Neden hiç alım görünmüyordu:** kuralın bütün şartları 13.07'den beri 21 kez geldi (12 hisse), ama kural sınavı geçmediği için "GÖZLEM" yazıyordu. Biten 19'un 6'sı kazandı, ortalama %−1,3; o sürede BIST 100 %−18,6.
- **Yeni plan (`kurum/destek_donus.py`):** fiyatın altındaki ilk GÜÇLÜ destek, gün içi stop, iki satış yeri, masraf sonrası en az 1,5 kazanç/risk; 200 günlük ortalamanın %40 üstündeki ya da 60 günde endeksten 30 puan fazla yükselen hisse "şişmiş" sayılır, girmez. Ana yöne bakmaz.
- **Ölçüm (RAPOR_56, ön kayıt `cb3d6e1`, `on-kayit-65` dalında): GEÇMEDİ.** Dönüş görülünce almak +1,07 / +0,71 / −1,92; destekte emirle beklemek 0,00 / −0,46 / −1,40. İkisi de her dönemde endeksin gerisinde. "Şişenin desteği çalışmaz" kanıtlanmadı. AL yazmaz.
- **Ekranda:** ana sayfada "Bugünün alım yerleri" (önce şartı gelen plan, sonra güçlü desteğindekiler; en çok alış, stop, satış), Bugün sayfasında ve taramada "Güçlü desteğindekiler" tablosu, kartta tek satır. Aynı desteğe motorun planı varsa yinelenmez; aynı destek için "Kısa trade aralığı" yerine bu yazar.
- **29.12 kapanışı:** şartı gelen BRSAN; güçlü desteğine yakın ISCTR 13,90, TOASO 292,50, BIMAS 399,75, PGSUS 163,50; şişmiş ENERY.
- **Karar, plan ve fiyatlar 300 analizde birebir aynı.** Yeni denetçi kuralı "güçlü destek planı"; `sayfa_tarama`ya dört çelişki kuralı eklendi.
- **Test:** `tests/test_destek_donus.py` (yeni). Tam paket hatasız; `kurum_tarama --gecmis` 650 analiz ve `sayfa_tarama --gecmis` 417 sayfa, sorun 0. 29.12.2026 kullanıcı onayıyla `main`e gönderildi (akşam defterlerinin yeni satırları hariç, onlar yerelde). Yatırım tavsiyesi değildir.

## 29.12.2026 · Site, bağlı biri varken ana dosyanın eski halini gösteriyordu (gönderim `c2769ac` sonrası bulundu)
- **Belirti:** hisse kartı yeniydi ama ana sayfadaki "Bugünün alım yerleri" ve Bugün sayfasındaki tablo çıkmadı. Streamlit ana dosyanın derlenmiş halini, siteye bağlı tek kişi bile kaldıkça bellekte tutuyor; 27.12 çözümü yalnız yardımcı dosyaları yeniliyordu.
- **Çözüm (`yatirim_paneli._ana_dosyayi_tazele`):** program değişince derlenmiş hali boşaltılır ve sayfa bir kez baştan çalışır. İki sekmeli deneme sunucusunda (dosya izleyici kapalı) sınandı. Bu çözüm de ana dosyada olduğu için ilk kez etkin olması Reboot ister; sonraki gönderimlerde gerekmez.
- **Test:** `tests/test_arayuz.py`. 30.12.2026 kullanıcı onayıyla `main`e gönderildi (akşam defterlerinin yeni satırları hariç, onlar yerelde).

## 29.12.2026 · Plan trade için yeniden düzenlendi (kullanıcı isteği: "teknikler doğru ama planlamada sıkıntı var, trade için uygun hale getir, fırsatı söyle")
- **Eksik olan:** plan yalnız şartı yazıyordu; fiyat alış bölgesinde mi, şimdi alınırsa ne olur, stop desteğin içinde mi, elindekini nerede kesersin yazmıyordu (kullanıcı BIMAS'ı 408'den almıştı).
- **Plan bölümü (`anlam._trade`, `kutu.trade_kartlari`):** her planda hal (şart geldi / alış bölgesinde, onay bekliyor / geç / kırılım bekleniyor), alış aralığı, stop ve iki satış yeri yüzdeleriyle, onay, "Şimdi alınırsa" masraf dahil kazanç/risk, dikkat (yoldaki direnç, stopun desteğin içinde
  kalması ve desteğin altı). Motorun planı yoksa güçlü destek planı aynı biçimde yazılır.
- **Elinde varsa (`kutu.elde_hesabi`):** aldığın fiyata göre üç kesme yeri (kapanış uyarısı, plan stopu, desteğin altı), satış yerleri, yüzde ve TL; aldığın fiyattan kazanç/risk; planın en çok fiyatının üstünde aldıysan söyler.
- **Ana sayfa:** "Bugünün alım yerleri" adı "Trade fırsatları" oldu; önce şartı gelen, sonra alış bölgesindekiler (kazanç/riski yüksek olan önde), sonra güçlü desteğine yakınlar. Seansta anlık fiyatla bakar. Bugün sayfasındaki tabloya "Durum" ve "1 TL riske" eklendi. Altındaki not iki planın geçmişini ayrı yazar.
- **Değişmeyen:** seviye, stop, hedef, karar ve eşikler (300 analizde birebir aynı). Kurallar sınavı geçmediği için AL yazılmaz.
- **Düzelen:** kaynak birkaç hisseyi boş verince liste eksik yazılıyordu (48 hisse); gelmeyenler bir kez daha istenir (`liste.topla`).
- **Test:** `tests/test_trade_plani.py` (yeni); denetçiye dört kural, `sayfa_tarama`ya iki çelişki kuralı. Tam paket hatasız; `kurum_tarama --gecmis` 650, `sayfa_tarama --gecmis` 417 sayfa, sorun 0. 30.12.2026 kullanıcı onayıyla `main`e gönderildi (akşam defterlerinin yeni satırları hariç, onlar yerelde). Yatırım tavsiyesi değildir.

## 29.12.2026 · Kartta tek plan, çelişkiler tarandı (kullanıcı: "plan kaçmış, fiyat kaçmış, 4 TL için mi risk alıyoruz, kartta büyük çelişkiler var")
- **Tarama (50 hisse x 12 gün, 600 analiz), düzelmeden önce:** kaçmış fiyata "şartı bekleniyor" 94, planın yanında ikinci alış yeri 65, ilk satışı riske değmeyen plan 64 (motor 51, güçlü destek 13), plan varken "yeni alım aranmaz" ya da "ekleme yapma" 20, satış yeri şimdiki fiyatın altında 9, şart gelmişken "şart beklenir" 5,
  hem alış bölgesinde hem kovalama uyarısı 3.
- **Plan kuralı değişti (`risk.ILK_MIN`):** ilk satışın kazancı en az stoptaki kayıp kadar olmalı. BIMAS'ta 399,75 al, 404 sat, stop 389,50 gibi planlar artık yazılmaz. Geçmişte bu elemeden geçen motor planları üç dönemde de daha iyiydi (−0,2 / +0,7 / −1,8; elenenler −0,7 / −0,1 / −2,9), ama hâlâ kazandırmıyor;
  sonradan bakılmış tariftir, sınav değildir. 300 analizde 34 plan elendi; ikisinin yerine motorun "yakın geri çekilme" planı geldi. Karar ve seviyeler aynı.
- **Kart:** tek satır plan, fiyatları açık: "Trade planı, alım şartı geldi: ertesi açılışta en çok 727,50 · stop 692,50 · satış 758 / 780." Plan varken "Kısa trade aralığı" ve ayrı "Güçlü destek planı" satırı yazmaz (aralık Tarayıcı'da duruyor). Haller: alım şartı geldi / alış bölgesinde / fiyat kaçtı / fiyat çok uzaklaştı / kırılım bekleniyor.
- **Aynı planı gösterenler:** kart, Plan bölümü, grafik, "Arada kalırsa", "Elinde varsa" (Kârdaysan artık planın satış yerleri), ana sayfa listesi. Uzaktaki plan bugünün planı sayılmaz (ENERY), grafikte de çizilmez.
- **Başlıklar:** "Alım yeri çalıştı ama kural kanıtlanmadı" yerine "Alım şartı geldi, ama bu kural geçmişte kazandırmadı"; "bu fiyattan kazanç yeri dar" yerine, yeni plan varken "kırılım için geç, yeni yer bekleniyor".
- **Tarayıcı (`olcum/sayfa_tarama.py`):** on yeni çelişki kuralı; 417 sayfa, sorun 0. `kurum_tarama --gecmis` 650, sorun 0. Tam paket hatasız. Canlı defter kuralı değişmedi. 30.12.2026 kullanıcı onayıyla `main`e gönderildi (akşam defterlerinin yeni satırları hariç, onlar yerelde). Yatırım tavsiyesi değildir.

## 30.12.2026 · 179 hisse tek tek denetlendi, ilk sayfa kısaldı (kullanıcı: "alım kartlarını, planları, grafiği tek tek test et", "fazla kutucuk koymadan sıkıştır")
- **Tarama:** 99 BIST 100 + 80 büyük ABD hissesi (uygulamanın kendi listesi; S&P 500 üyeliği ayrıca doğrulanmadı). AGHOL verisi gelmedi. Kart, Plan, grafik ve ana sayfa listesi ham mumlarla karşılaştırıldı.
- **Düzelen çelişkiler:** (1) Kısa trade aralığında kazanç riskten küçüktü, 30 hisse (TSLA 1,35 kazanca 8,82 risk): artık "riske değmez" (`anlam._aralik`). (2) Başlamamış planda "Kârdaysan" ilk direnci atlıyordu, 30 hisse (`anlam.satis_yeri`). (3) Uyarı fiyatı planın alış
  yerinin üstündeydi ve söylenmiyordu, 12 hisse (META; `anlam.alis_altta`). (4) Ana sayfa listesi ile kart başka plan ya da fiyat yazıyordu (TUPRS, XOM, LMT; TOASO 293,75 / 296,75): sıra tek yerde (`anlam.sira`), güçlü destek satırı kartın planını okur (`destek_donus.satirlar`).
  (5) Başlık planı yalanlıyordu (BIMAS): başlık planın halinden (`anlam.baslik`, `kutu.baslik`), öteki şartlar "Eksik" satırında. (6) Güçlü destek planı grafikte yoktu (GLYHO): `grafik._guclu_yol`.
- **Değişmeyen:** karar, seviye ve plan fiyatları 179 hissede birebir aynı; yalnız XOM ve LMT'de iki planın sırası değişti. Eşik ve ölçüm oynatılmadı, kurallar hâlâ sınavı geçmiş değil.
- **İlk sayfa:** çerçeveli kutu ikiye indi (karar kartı, Plan). Bölümlerin hepsi duruyor, çerçevesiz ve iki sütun; telefonda alt alta. Ortalama 359 kelimeden 297'ye. Karttan yalnız aşağıda zaten yazanlar çıktı: sebeplerin adları ve "Fiyatını etkileyenler" satırı.
- **Tarayıcı (`olcum/sayfa_tarama.py`):** yukarıdaki çelişkiler için yeni kurallar, sayfa sınırı 600'den 490 kelimeye. `cumle.py`'ye yeni sözlerin kuralları eklendi.
- **Test:** 1.499 geçti, 14 atlandı; `kurum_tarama --gecmis` 650 analiz, sorun 0; `sayfa_tarama --gecmis` 401 sayfada çelişki 0 (Yahoo bazı hisseleri vermediği için 417 değil). 30.12.2026 kullanıcı onayıyla `main`e gönderildi (akşam defterlerinin yeni satırları hariç, onlar yerelde). Yatırım tavsiyesi değildir.

## 30.12.2026 · Stopu geçilen plan fırsat görünmüyor, BIST 100'ün günlük değişimi düzeldi (gönderimden sonra sitede görüldü)
- **BRSAN:** fiyat 666, stop 692,50 iken ana sayfa "alım şartı geldi" diyordu; şartı gelen plana bugünkü fiyatla bakılmıyordu. Artık stopa değen, en çok alışın üstünde açılan ya da ilk satışa değen plan "Trade fırsatları"ndan çıkar, durumu yazar (`anlam.geldi_hali`, `yakin.BITTI`). Güçlü destek listesi de seansta bugünkü fiyatla bakılır (`destek_donus.bugunku`).
- **BIST 100:** Yahoo'nun önceki kapanış alanı BIST endekslerinde bir gün geriden geliyordu (%+0,36 yerine %+4,29). Endekslerde önceki kapanış günlük tablodan okunur (`veri._onceki_kapanis`); hisselerde alan doğru, değişmedi.
- **Test:** 1.501 geçti, 14 atlandı. 30.12.2026 kullanıcı onayıyla `main`e gönderildi. Yatırım tavsiyesi değildir.

## 30.12.2026 · Teknik analiz baştan sona denetlendi: BIST 100'ün 100'ü ve S&P 500'ün 503 hissesi (kullanıcı: "önce teknik analiz sapasağlam olsun, plan sonra")
- **Yöntem:** göstergeler, seviyeler, dokunuş sayıları, trend çizgileri, yapı kırılımları, haftalık mum, hacim profili, VWAP, kanal ve göreli güç uygulamanın kodu kullanılmadan ham fiyattan yeniden hesaplandı; 603 grafik çizilip gözle bakıldı. FDXF, HONA, VYLR'nin geçmişi kısa, uygulama analiz yapmıyor (doğru).
- **Doğru çıkan:** 20 gösterge 600 hissede farksız. Haftalık mum, hacim profili, VWAP, kanal, endekse göre güç farksız. 5.137 seviyenin 5.062'sinde dokunuş sayısı aynı, kalanında küçük fark var. Yapı kırılımında 6 fark çıktı; açılan üçünde uygulama haklıydı.
- **Düzelen kusurlar:** (1) Fiyatın geçtiği RSI uyumsuzluğu hâlâ yazıyordu, 14 hisse (`gucler.uyumsuzluk`). (2) Düşüşün yarısını geri alan V tepkisi "düşüş bayrağı" sayılıyordu, 45'ten 23'e indi (`formasyon.GERI_ALMA`). (3) Omuz baş omuzda boyun iki ara dönüşten geçen eğik çizgi oldu. (4) Fiyattan uzak ya da iğnelerin
  deldiği trend çizgileri: çizilen her çizgi 5 ATR içinde, sağlam olmayan kesik (`kurum/cizgi.py`). (5) 25 hissede belirgin tepe ya da dip haritada yoktu; zayıf bölge olarak eklenir, listedekini düşürmez (`seviye.belirgin`). (6) Fiyat bir bölgenin içindeyken aynı bölge destek ve direnç diye ikiye bölünüyor; artık tablo altında
  söylenir (`kutu.icinde`). (7) PTC gibi fiyatı sabitlenmiş ABD hissesinde uyarı. (8) AKSEN: sebep cümlesi tutunulamayan seviyeyi yazıyordu.
- **Değişmeyen:** karar ve plan fiyatları 600 hissede birebir aynı. Seviye motoru (`teknik.py`), eşikler ve ölçümler oynatılmadı.
- **Plan aşamasına kalan (motor değişikliği; önce ön kayıt ve ölçüm):** (a) fiyat bölgenin içindeyken plan o bölgenin yarısını destek sayıyor; (b) trend çizgisi seviye puanında en yüksek ağırlığı (1,5) alıyor ama RAPOR_41'de rastgele çizgiden iyi çıkmadı.
- **Test:** `tests/test_teknik_denetim.py` (yeni); `test_anlam.py`'de bir test kendi sahte bölgesine yalıtıldı. `kurum_tarama --gecmis` 650 analiz, sorun 0. Tam paket 1.510 geçti, 14 atlandı (açılış süresi testi tek başına). 30.12.2026 kullanıcı onayıyla `main`e gönderildi (akşam defterlerinin yeni satırları hariç). Yatırım tavsiyesi değildir.

## 30.12.2026 gece · Kartta analist gibi "Kısaca" satırı (kullanıcı: "bizim motoru da analiste benzetsene")
- **Eklenen:** karar kartında tek satır (`kutu.kisaca`): önce tek kapı ("369 hacimle geçilmeden alım yok; geçerse bakacağım yer 391,50"), sonra "Elimde olsa 349,75 altındaki kapanışta yeniden düşünürdüm". İki plan varsa ikisi de söylenir (TOASO). Fiyatlar `a["anlam"]`'dan; denetim kuralları `cumle.py`'de ("kısaca ..."), testler `tests/test_kisaca.py`.
- **Bilerek benzetilmeyen:** alım kuralı. Kanalın 37 işlemlik küçük sınavı rastgele günden belirgin iyi çıkmadı. Karar, seviye, plan fiyatları ve eşikler aynı.
- **Düzelen eski kusur:** üstte direnç varken "üstte kayıtlı engel kalmaz" yazılıp satır siliniyordu (OYAKC 14.07.2023, `anlam._kilit`).
- **Kısalan söz (sayfa sınırı 490 kelime):** Plan'daki "Şimdi alınırsa" satırından "fiyat kaçtı, ... altına inmesi beklenir" tekrarı kalktı (planın adının yanında yazıyor); "Bu günlerde fiyat boşlukla" yerine "Fiyat boşlukla".
- **Test:** 119 test dosyası geçti (sonuncusu dondurulmuş kopyada; aynı anda başka bir oturum `kurum/` içinde çalışıyordu). `kurum_tarama --gecmis` 637 analiz, sorun 0 (OYAKC'yi Yahoo vermedi). `sayfa_tarama --gecmis` 401 sayfa, sorun 0, en uzun 489 kelime. Kullanıcı onayıyla `main`e gönderildi (akşam defterleri ve öteki oturumun notu hariç). Yatırım tavsiyesi değildir.
