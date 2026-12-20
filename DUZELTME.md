# DÜZELTME GÖREVİ (19.12.2026)

`analiz-motoru-10` dalında devam et. Yeni özellik ekleme, hiçbir şeyi silme, main'e birleştirme. SARTNAME.md ile çelişirse bu metin geçerli; SARTNAME.md'yi de güncelle, ilerlemeyi DURUM.md'ye yaz. Başka prompt veya rapor bu işin yerine geçmez.

## ÇALIŞMA ŞEKLİ (en az 2 saat, acele etme)

1. İlk 15-20 dakika kod yazma. `analiz_motoru.py`, `analiz_ekran.py`, `anlatim_motoru.py`, `piyasa_yapisi.py`, `yatirim_paneli.py` içindeki ilgili yerleri ve `tarayici.py`'yi oku. Her madde için hatanın kaynağını ve düzeltme yolunu DURUM.md'ye yaz.
2. Sıra: A, B, D kontrolü, C, F, E. A ve B bitmeden ekrana dokunma.
3. Her madde: önce hatayı yakalayan test (kaldığını göster), sonra düzeltme, sonra bütün testler, sonra commit.
4. A ve B bitince TUPRS, BIMAS, THYAO, GARAN, ASELS ve EREGL grafiklerini kendin aç ve bak: çizgiler gerçekten fiyatın döndüğü yerlerde mi? Göze saçma gelen seviye varsa kuralı düzelt, yalnız o hisse için istisna yazma.
5. Soru sormak için durma; makul olanı seç, DURUM.md'ye yaz. Yalnızca veri silme veya main'e gönderme gerekirse dur. 15 dakikadan fazla takılırsan sıradakine geç, sonra dön.
6. Bitti sandığında dur ve işi kırmaya çalış: kodu görmeyen ayrı bir alt ajana 12 analizi ve grafikleri ver, "burada saçma, çelişkili veya anlaşılmaz ne var?" diye sor. Bulduklarını düzelt, bir kez daha sor.
7. Süre kalırsa yeni özellik ekleme; E tablosunu yeniden çalıştır ve zayıf çıkan maddeyi iyileştir. Limit dolarsa testleri geçir, commit et, dalı gönder.

## A) SEVİYELER (en önemli)

Sorunlar: `GENISLIK_MAX_ATR=1.5` bölgeleri çok geniş yapıyor (TUPRS 347,75-366,50). `sec_seviyeler` desteği kaliteye göre seçiyor, uzaktakini gösteriyor (fiyat 347,50 iken 267,50-278,25). Beklenen fiyat R/Ö formülünden (`en_fazla`) geliyor, gerçek seviye değil.

1. Dar bölge: `BIRLESME_ATR=0.5`, `GENISLIK_MAX_ATR=0.6`. Her bölgenin tek bir "ana çizgisi" olsun (dönüşlerin medyanı). Ekranda önce ana çizgi, yanında küçük yazıyla dar aralık.
2. Gerçek dönüş şartı: tepe/dip ancak sonraki 5 günde ters yönde en az 1 ATR hareket olduysa seviye sayılır. Tepki oluşana kadar seviyeyi kullanma, geleceği görme.
3. Güçlü seviye: en az 2 gerçek dönüş VEYA haftalık tepe/dip. Son 120 gün önceliklidir; daha eskisi ancak haftalıksa kullanılır.
4. Seçim: en kaliteliyi değil, fiyata EN YAKIN güçlü seviyeyi seç. En çok 2 destek + 2 direnç.
5. Uzaklık sınırı: gösterilen hiçbir seviye fiyattan 3 ATR'den veya %10'dan uzak olamaz; hangisi daha yakınsa o sınır geçerli. Daha uzaktakiler yalnızca koçta "uzak seviye" diye geçsin, destek diye gösterilmesin.
6. Yakında güçlü seviye yoksa uydurma: "yakında belirgin destek yok" yaz. 50 ve 200 günlük ortalama bu sınırın içindeyse "hareketli destek/direnç" adıyla ayrı göster.
7. Her seviyede neden yazsın: "2 kez döndü: 13.11 ve 02.12". Tek dönüşlü seviye "zayıf ara direnç/destek" diye küçük yazıyla geçsin, ana seviye olmasın.

## B) ALIM YERİ

1. Alım yeri yalnızca gerçek bir destek bandı veya kırılım seviyesi olabilir. R/Ö formülünden çıkan fiyat "alım yeri" diye gösterilmesin; yalnızca "en fazla şu fiyattan" sınırıdır.
2. Geri çekilme alımı fiyattan en çok 1,5 ATR aşağıda olabilir, bandı en çok 0,5 ATR geniş olur. Daha uzaksa alım fiyatı verme: "yakında alım yeri yok" yaz.
3. İki kapı göster: "Geri çekilme: A-B, orada yeşil kapanış" ve "Kırılım: X üstünde günlük kapanış, hacim en az 1,2 kat". Uygun olmayan kapıya nedenini yaz.
4. `min(adaylar)` ile en düşük fiyatı seçmeyi kaldır.
5. Zarar kes, alım bandının altındaki yapıya göre ve en az 1 ATR. İlk güçlü dirence göre R/Ö 1,5 altındaysa o kapı "uygun değil".
6. Kırılım kapısı: en yakın güçlü direnci otomatik alım yeri yapma. Dirençleri aşağıdan yukarı dene; üst ucundan bir sonraki güçlü dirence kadar net R/Ö en az 1,5 olan İLK direnç kırılım kapısıdır. Uzaklık sınırı içinde böyle bir direnç yoksa "yakında uygun kırılım yeri yok" yaz ve nedenini söyle ("360'ın hemen üstünde 364,50 direnci var").
7. Her iki kapı da uygun değilse bunu açıkça yaz: "Şu an ne aşağıda ne yukarıda uygun alım yeri var." Boşluğu doldurmak için fiyat uydurma.
8. R/Ö masraf sonrası net hesaplansın (`olcum/maliyet.py` oranları). 1,5 şartı net R/Ö'ye uygulanır.

## C) DİĞER HATALAR

1. `guc_listesi`: evren boşsa tek hisse 100 puan ve GÜÇLÜ alıyor. 20'den az hisse varsa "VERİ YOK"; `karar()` bunu ORTA'ya çevirmesin. `onbellek_canli` git'te yok, sitede evren hep boş: BIST 50 verisini sitede toplu indir, önbelleğe al.
2. `analiz_ekrani` hâlâ `ozet.trader_raporu` kullanıyor. Analiz sekmesi aynı Analiz nesnesini göstersin; eski koç "Derin analiz"de "eski motor" etiketiyle kalsın.
3. `anlatim_motoru._yukari`: "X üstünde günlük kapanış olursa önce Y, sonra Z" yaz. X ilk güçlü direncin ÜST ucu. Senaryo yön anlatır, alım yeri demek değildir; alım yeri yalnızca B bölümündeki kapılardır. R/Ö cümlesi risk bölümüne gitsin.
4. `iptal_uzun` her zaman fiyatın altında olsun (43 hissede 26'sı üstünde çıkıyor). Haftalık yapı düşüşteyse "uzun vade yapısı bozuk, X üstünde haftalık kapanış düzeltir" yaz. Kısa iptal uzun iptalden aşağıda olamaz. %15'ten uzaksa "plan için çok uzak".
5. "kirilim" kurulumu koşulsuz engel yüzünden hiç ŞARTLAR TAMAM alamıyor: hacimli kırılımda engeli uyarıya çevir. Kırmızı piyasa ve R/Ö 1,5 kuralını gevşetme. Her kartta "6 şarttan kaçı tamam" listesi: piyasa, güç, yapı, seviye, hacim/onay, R/Ö.
6. Anlatım en çok 110 kelime, cümle başına en çok 2 sayı. İlk cümlede günlük yüzde değişim ve bugün aşılan/kaybedilen seviye. Karşı argüman o hisseye özel zayıflık olsun.
7. `baglam()`: `mostRecentQuarter` açıklanma tarihi değildir, tepkiyi ondan ölçme. Panelde çekilen bilanço/temettü/haber motora gerçekten ulaşsın.
8. "Gösterge anlatımı" TypeError veriyor, düzelt; test "Hesaplanamadı" yazısını da yakalasın.
9. Grafikte her seviye tek ince çizgi olsun; üst üste binen BOS/CHoCH etiketlerini ayır.

## D) TUPRS KONTROLÜ (zorunlu)

Fiyat 347,50 (18.12.2026) için beklenen sonuç yaklaşık şu. Sayıları koda yazma, kurallar kendisi bulsun; 1 ATR'den fazla sapma varsa nedenini açıkla.

- Direnç 358 (356-360) ve 367 (364,50-369)
- Destek 324,50 ve 313
- 347,75 yalnızca "zayıf ara direnç"
- 267-278 hiçbir yerde destek diye görünmez
- Geri çekilme kapısı uygun değil: 324,50 fiyattan 1,5 ATR'den uzak
- Kırılım kapısı da uygun değil: 360'ın hemen üstünde 364,50-369, onun üstünde 373-376 direnci var (net R/Ö yaklaşık 0,2)
- Sonuç: BEKLE, "şu an ne aşağıda ne yukarıda uygun alım yeri var"

Hedeflenen anlatım kalitesi (biçim örneğidir; metni ve sayıları koda yazma):

> TUPRS bugün %5,86 yükseldi ve 50 günlük ortalamasının (345) üstüne çıktı. Hisse endeksten güçlü, ama borsanın geneli zayıf. Sorun yukarıda: 356 ile 376 arasında üst üste üç direnç var. 360 üstünde kapanış yükselişi güçlendirir, ama alım için yer hâlâ dar. Geri çekilirse ilk sağlam destek 324,50; fiyat buradan kasım ve aralıkta döndü. 345 altına dönerse bugünkü yükseliş zayıflar. Karar BEKLE: şu an ne aşağıda ne yukarıda uygun alım yeri var.

Aynı kontrolü BIMAS, THYAO, GARAN, ASELS ve EREGL için de yap. Her seviyenin döndüğü tarihleri grafikte göster.

## E) KABUL: eski/yeni tablo olarak ver

1. 31 hisse x 250 gün: 0,6 ATR'den geniş bölge 0; uzaklık sınırını aşan seviye 0; 1,5 ATR'den uzak geri çekilme alımı 0; gerçek desteğe veya uygun kırılım kapısına dayanmayan alım yeri 0.
2. Ulaşılabilirlik: verilen alım yerine sonraki 10 iş gününde fiyatın gelme oranı, eski ve yeni.
3. Dönüş: seviyeye değince 5 günde 1 ATR dönme oranı, aynı uzaklıktaki rastgele seviyeyle yan yana. Kötü çıkarsa gizleme, sayıyı tutturmak için eşik ayarlama.
4. 50 hissede: fiyatın üstünde iptal 0; yukarı senaryosu olmayan 0; net R/Ö 1,5 altındayken önerilen alım yeri 0; Bugün, tarayıcı, Özet ve Analiz arasında karar farkı 0.
5. Önbellek klasörlerini geçici taşıyıp siteyi taklit et; TUPRS açılsın, sahte "100 GÜÇLÜ" çıkmasın. Sonra klasörleri yerine koy.
6. Bütün testler geçsin, test gevşetme. Eski genişlik kuralını bekleyen test değişirse nedenini yaz.

## F) DİĞER EKRANLAR VE VERİ

1. `tarayici.py` "UYGUN GÖRÜNÜYOR" etiketi RAPOR_32'de geçmeyen kurala dayanıyor. Bugün sayfası ve BIST 50 tarayıcısı hissenin kararını `analiz_motoru`'ndan okusun; eski tarama sonucu yalnızca "ölçülmüş, geçmedi: gözlem" diye ayrıntıda kalsın.
2. Aynı gün aynı hisse için Bugün, tarayıcı, Özet ve Analiz ekranlarında karar farkı 0 olsun; testini yaz.
3. ŞARTLAR TAMAM'ın hemen altında, aynı büyüklükte yazıyla kanıt durumu dursun: "ölçülmedi", "testi geçmedi" veya "testi geçti". Yeşil renk yalnızca "testi geçti" ise kullanılsın.
4. `veri.py` hataları sessizce None'a çeviriyor. Ekranda kaynak, son veri tarihi ve hata nedeni görünsün. Veri eksik veya bayatsa karar üretme, "veri yetersiz" yaz.
5. Güven ve kalite puanları kazanma olasılığı gibi okunmasın: "teknik uyum puanı" adını kullan.
6. Canlı çelişki kilidi: ekrana basmadan önce ekranların fiyat seviyelerini karşılaştır. Fark varsa karar gösterme, "veri çelişkisi" yaz ve nedenini kaydet.
7. `yatirim_paneli.py`'yi bu işte parçalara bölme; önce davranış düzelsin.

## TESLİM

Tablo, yeniden üretilmiş 12 analizin tam metni, TUPRS, BIMAS ve THYAO grafik ekran görüntüleri, test çıktısı. Dalı GitHub'a gönder. Sağlanmayan maddeyi açıkça yaz.
