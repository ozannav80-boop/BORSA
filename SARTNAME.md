GÖREV: Hisse analiz motorunu 5/10'dan 10/10'a çıkar. Bu metni aynen SARTNAME.md olarak kaydet (varsa yerine geç, yapılmış işi silme). DURUM.md'de her maddeyi kanıtıyla izle. CLAUDE.md'nin başına yaz: "Her oturumda SARTNAME.md ve DURUM.md'yi oku, kaldığın yerden devam et." CLAUDE.md'deki "üzerine ekle" ve "tek adım yap, dur" kuralları bu iş için geçersiz. ARASTIRMA_TEKNIK_ANALIZ.md varsa oku.

ÇALIŞMA ŞEKLİ
- En az 1, gerekirse 2 saat kesintisiz çalış. Soru sormak için durma; makul olanı seç, DURUM.md'ye yaz, devam et. Yalnızca veri silme veya main'e gönderme gerekirse dur.
- Ayrı dalda çalış. Sıra: 1, 2, 3, 4, 5, 6, 7. Her maddeden sonra test, commit, DURUM.md.
- 15 dakikadan fazla takılırsan nedenini yaz, sıradakine geç, sonra dön.
- Süre doldurmak için yeni özellik ekleme. Limit dolmadan yarım kod bırakma: testleri geçir, commit et, dalı GitHub'a gönder.

1) KORUMA
- Kaydedilmemiş işi commit et; defter, portföy ve kişisel dosyaları proje dışına yedekle. Veri dosyalarına yalnızca satır ekle, asla silme.
- CLAUDE.md'ye ekle: "Kullanıcı adıyla onaylamadan hiçbir özellik silinemez, gizlenemez."

2) BOS / CHoCH (piyasa_yapisi.py, tek hesap)
- trader.yapi ve yapi_motoru.seriler'i birleştir. Hatalar: tür bugünkü yapıdan belirleniyor; aşağı kırılım izlenmiyor; kararsız yapıya CHoCH deniyor.
- BOS: yapı yönünde günlük kapanış kırılımı. CHoCH: yapıya ters ilk kapanış kırılımı. Kararsız yapıda "kırılım". İğne sayılmaz, tür kırılım günü sabitlenir.
- Haftalık ve günlük ayrı. Tarih, fiyat, hacim oranı, ATR gücü, geçerli mi, 3 günde geri döndü mü.
- Grafikte çizgi ve etiketle son 3 olay varsayılan görünümde.

3) TEK MOTOR (analiz_motoru.py)
analiz_et(...) tek Analiz nesnesi döndürür. Özet, Trader koçu, grafik, anlatım, PDF, Telegram yalnızca onu okur. Ekran kodu hesap yapmaz; eski motorların panelde karar için çağrılmasını engelleyen test yaz.
 a. Piyasa: BIST100 trendi, oynaklık, BIST 50'de 50/200 gün ortalaması üstündeki hisse yüzdesi ve 20 gün önceki hâli.
 b. Hisse gücü 0-100: aylık sıralama, XU100'e göre 1/3/6/12 ay, 52 hafta konumu, 200 gün eğimi. Parçalar görünsün, liste her ay yenilensin.
 c. Sektör: hisse sektörüne, sektör XU100'e göre 1 ve 3 ay. 3'ten az hisse varsa "yetersiz veri".
 d. Yapı: vade başına tek yön tanımı, son BOS/CHoCH, yapıyı bozacak fiyat.
 e. Seviyeler: en çok 2 destek, 2 direnç, nedenleriyle. Rol geçmiş kapanıştan: destek / direnç / yeni aşıldı, sınanmadı. Fiyatı içeren bölge otomatik destek olmaz. 1 ATR'den yakınlar birleşir, genişlik en çok 1,5 ATR. Kalite puanı yalnızca hangisinin gösterileceğini seçer.
 f. Hacim ve oynaklık: hacim / 20 gün ortalaması, çaba/sonuç, kapanışın gün içindeki yeri, ATR %, sıkışma. 20 günlük ortalamadan 2 ATR uzaksa "kovalama" uyarısı.
 g. Kurulum: geri çekilme / kırılım / geri test / sıkışma / başarısız kırılım / düşüşte tepki / yok. Her birinin giriş, onay, iptal, hedef kuralı ayrı.
 h. Risk: ana R/Ö ilk güçlü engele göre; atlanan direnç gizlenmez. Zarar kes en az 1 ATR. "En fazla şu fiyattan" sınırı. R/Ö masraf sonrasıdır (her yönde binde 1,5 komisyon + 1 fiyat adımı). Lot = sermaye x risk / (giriş - zarar kes). Günlük limit tek ayardan (şu an %10), taban riski yazılır.
 i. Uyarılar: başarısız yukarı kırılım, aşağı kırılım sonrası geri test, negatif OBV uyumsuzluğu.
 j. Benzer durumlar: sayı, 5/20 gün sonra XU100'e göre medyan, kazanma oranı, en kötü %10, rastgele günle fark. 30'dan azsa "örnek yetersiz".
 k. Bağlam: bilanço/temettü tarihi, son bilançodan 1/5/20 gün sonraki tepki, haber, sektör etkeni (TUPRS: rafineri marjı). Yoksa "veri yok".
RSI, MACD, formasyonlar, Fibonacci, mum formasyonları, harmonikler, stokastik yalnızca "Derin analiz"de bilgi. Yeni eşiklere "henüz ölçülmedi" yaz.

4) KARAR
- Hisse: GÜÇLÜ / ORTA / ZAYIF. Giriş: ŞARTLAR TAMAM / BEKLE / UZAK DUR.
- Güçlü hisse + kötü giriş = "Güçlü hisse, yanlış yer".
- Piyasa kırmızı, ilk engele masraf sonrası (net) R/Ö 1,5 altı veya destek sınanmamışsa ŞARTLAR TAMAM çıkamaz. BEKLE ise uygun alım yerinin fiyatı yazılır; uygun alım yeri yoksa "yok" denir ve nedeni yazılır, fiyat uydurulmaz (GOREV_10).
- İptal: kısa vade günlük, uzun vade haftalık kapanış. Her yerde aynı.
- Plan türü testi geçmediyse kararın altında tek satırla yaz.

5) ANLATIM VE EKRAN
- En çok 8 cümle: ne oldu, anlamı, hisse gücü, BOS/CHoCH, en önemli seviye ve nedeni, yukarı senaryo, aşağı senaryo, karşı argüman ve ne beklenir. Her cümlede bu hisseye özel sayı veya olay. Kopya cümle ve kanıtsız iddia yasak. Terimler ilk geçtiğinde açıklanır.
- İlk bakışta: iki karar, tek cümle özet, fiyat merdiveni, son BOS/CHoCH, iki senaryo, iptal. Altında 6 bölümlü Trader koçu, sonra "Kendi planını değerlendir", kalanı "Derin analiz". Aynı bilgi iki kez yazılmaz. 375 px telefonda taşma olmaz.

6) KAYBOLANLARI GERİ GETİR
- Kaynak: eski/yatirim_paneli_asama3.py (b4bcc54'te 76 fonksiyon silindi) ve 1a0b823 öncesi sürüm. Hepsini tabloya dök, bugün karşılığı olmayanı geri getir.
- Mutlaka: Minervini, Wyckoff, VCP, Elder, kademeli plan, kendi planını değerlendir, stop avı, benzer geçmiş, kalite notu, analist konuşması, trader_karti, kurumsal rapor, büyük oyuncu izi, gösterge anlatımı, kanıt şeridi.
- Hiçbiri kendi AL/SAT kararını üretmesin.
- OZELLIKLER.json + tests/test_ozellik_kaybi.py: sayfaları AppTest ile aç, her özelliği ekranda ara, eksikse test kalsın.

7) 10/10 KARNESİ: her madde 1 puan, kanıtsız puan yok
[1] Kayıp özellik 0, veri kaybı 0.
[2] 31 hisse x son 250 gün: ekranlar arası yön, seviye, zarar kes, hedef, R/Ö, karar farkı 0.
[3] BOS/CHoCH: elle hazırlanmış 6 örnek doğru; veri gün gün eklenince geçmiş olay değişmiyor.
[4] Her seviyenin grafikte tarihi ve nedeni var; yanlış rol 0.
[5] Gizlenen güçlü direnç 0; R/Ö, lot ve fiyat adımı elle hesapla aynı.
[6] Yasak durumda çıkan ŞARTLAR TAMAM 0; BEKLE'lerin hepsinde ya uygun alım yerinin fiyatı ya da açıkça "yok" yazıyor (GOREV_10).
[7] Fiyat 0,1 ATR oynayınca karar değişen gün oranı raporlanmış; gereksiz gidip gelmeler düzeltilmiş.
[8] Sayılar çıkarılınca iki hisse arasında aynı cümle oranı %20'nin altında.
[9] Kör sınav: 12 farklı gerçek analizi (TUPRS 18.12.2026 ve BIMAS 16.12.2026 dahil) kodu görmeyen ayrı alt ajan okur; kararı, nedenini ve iptal fiyatını 12'sinde de doğru söyler.
[10] Geleceği görme testi ve bütün eski testler geçiyor, test gevşetilmemiş, 2025-2026 verisiyle ayar yapılmamış, yeni motorun ayrı canlı defteri başlamış.
Eksik maddeyi düzelt, karneyi baştan çalıştır. 10/10 olmadan "bitti" deme; geçmeyen maddeyi geçmiş gösterme.

TESLİM: karne ve kanıtları, kayıp özellik tablosu, 12 analizin tam metni, TUPRS ve BIMAS ekran görüntüleri (Özet, grafik, koç, telefon), test çıktısı, biten ve kalan maddeler, GitHub'daki dalın adı.
