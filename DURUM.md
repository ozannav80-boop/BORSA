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
