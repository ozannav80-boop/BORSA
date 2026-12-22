# LOOP_STATE: 8 saatlik otonom tur

Başlangıç: 22.12.2026 08:40 · Bitiş: 22.12.2026 16:40

## Kurallar (kullanıcının sözü)
- Her turda tek küçük iş. Çalışan pandas/yfinance kodunu bozma, büyük refaktör yok, kripto ve forex eklenmez.
- Değişiklikten sonra en hızlı doğrulama; hiçbir test atlanmaz. Tur sonunda buraya kısa kayıt.
- Kota ya da uzunluk sınırı yaklaşırsa bu dosyayı yaz ve tek satırla dur.
- Çıktılar sade Türkçe, jargonsuz. Amaç: teknik analizi mümkün olan en iyi hale getirmek.
- Değişmeyenler: hiçbir özellik silinmez ya da gizlenmez; veri dosyalarına yalnız satır eklenir; GitHub'a gönderilmez; sonuç görüldükten sonra eşik gevşetilmez;
  seviye ağırlıkları sabit (PLAN.md 51).

## Yapılacaklar
- [x] Hattı tara: 2 BIST, 3 ABD hissesi, 3 altın/gümüş x 4 görünüm gerçek veriyle açıldı; çökme yok
- [x] A1 Yeni motor her pazarda çalışsın: fiyat adımı, para birimi, masraf pazara göre (`kurum/pazar.py`)
- [x] A2 Yorum ve ekran metinlerindeki "TL / lira / BIST 100 / BIST 50" sözleri pazara göre
- [x] A3 ABD hisselerinde Teknik ekranını aç (kıyas S&P 500); "bu kurallar BIST'te sınandı" uyarısı
- [x] A4 Ons ve gram altında, gümüşte Teknik ekranını aç (hacimsiz ve endekssiz çalışma)
- [x] A5 Altında eski koçun "[EKSIK VERİ] rejim hesaplanamadı" yazısı sade Türkçe olsun
- [x] A6 ABD hisselerinde Temel: en azından sade şirket özeti (emsalsiz)
- [x] B1 Araçlar, TRADER ve Bugün ekranlarını gerçek veriyle tara
- [x] B6 Bugün sayfası yalnız eski motorun kararını yazıyor; Teknik ile ayrışan hisseler görünsün
- [x] B7 Birincil senaryo çok uzak olabiliyor (ENERY %-17): yakın yer yoksa bunu söyle, en yakın gerçek yeri izle
- [x] B2 BIST 50'nin tamamında Özet ekranını aç, hata ve bozuk yazı ara
- [x] B8 İşlenmemiş bölünme (CVKMD) eski Özet bölümünde de düzelsin
- [x] B3 Grafiği farklı hisselerde gözle denetle (yeni dip, zirve, düşük fiyatlı, yüksek fiyatlı)
- [x] B4 Yorum cümlelerini ham veriden denetleyen betiği kalıcı teste çevir
- [x] B5 Telefon görünümü: Teknik, Temel, tablolar
- [x] C1 UZAK DUR ve yön sözleri ABD hisselerinde de tutuyor mu (önce şart, sonra ölçüm)
- [x] C2 Bilanço/temel yorumunu bütün BIST 50'de oku, çelişki ara
- [x] E1 Plan hesaplarını (giriş, stop, hedef, kazanç/risk, lot) ayrı bir hesapla denetle
- [x] E2 Haftalık/aylık okuma ve formasyonları ham veriden denetle
- [x] E3 Seans açıkken (10:00 sonrası) canlı mumu, açık mum uyarısını ve fiyat tazelenmesini gerçek ekranda dene
- [x] E4 Hisse sayfasının ilk açılış hızına bak
- [x] E5 Analist anlatımını hisse hisse oku, bozuk ya da tekrarlı cümleleri düzelt
- [x] E6 Ayrıntı bölümleri, soru-cevap ve gerekçe zincirini oku
- [x] E7 ABD ve altın metinlerini son değişikliklerden sonra yeniden oku
- [x] E8 Bugün sayfasını baştan sona oku
- [x] C3 Aylık ilk 5 ile UZAK DUR ayrışınca hangisi haklı: ön kayıtlı ölçüm
- [x] F1 Göreli güç, sektör ve piyasa genişliği rakamlarını ham veriden denetle
- [x] F2 Zirve, dip, dar bant, tavan/taban günlerinde yorum mantığını sına
- [x] G1 Bugünkü değişikliklerin kod incelemesi (hata avı)
- [x] H5 Akşam görevini kopyada uçtan uca dene (bu akşamki kayıtlar için)
- [x] H2 Olasılık ve TRADER ekranlarının metnini oku
- [x] D1 Son tam test, son tarama, özet

## Kayıtlar

### Tur 0 (08:40)
- Yapılan iş: Bu dosya oluşturuldu.
- Test/hata durumu: Son tam test 920 geçti, 14 atlandı (08:35, ce4649f).
- Sonraki 1 adım: BIST, küresel hisse ve altın ekranlarını gerçek veriyle açıp hataları listelemek.
- Durum: CONTINUE

### Tur 1 (08:42)
- Yapılan iş: Motor pazara duyarlı oldu (kurum/pazar.py): fiyat adımı, masraf, açık mum saati.
- Test/hata durumu: 86 ilgili test geçti; 50 BIST hissesinin çıktısı birebir aynı (parmak izi).
- Sonraki 1 adım: A2: metinlerdeki TL, lira, BIST 100, BIST 50 sözleri pazara göre.
- Durum: CONTINUE

### Tur 2 (08:45)
- Yapılan iş: Metinler pazara göre uyarlanıyor (para birimi, endeks, altında 'fiyat' sözü, hacimsiz cümleler); BIST'te ölçülen yüzdeler başka pazarda yazılmıyor.
- Test/hata durumu: 118 kurum testi geçti; BIST çıktısı birebir aynı.
- Sonraki 1 adım: A3+A4: Teknik ekranını ABD hisselerinde ve altın/gümüşte aç.
- Durum: CONTINUE

### Tur 3 (08:46)
- Yapılan iş: Teknik ekranı ABD hisselerinde (kıyas S&P 500) ve altın/gümüşte açıldı; yanlış saatlik uyarı giderildi; oranı dar senaryo grafikte 'oran dar' diye yazıyor.
- Test/hata durumu: 7 varlık gerçek veriyle açıldı, çökme yok; 89 test geçti; AAPL gözle görüldü.
- Sonraki 1 adım: A5: altında eski koçun '[EKSIK VERİ] rejim hesaplanamadı' yazısını sadeleştir.
- Durum: CONTINUE

### Tur 4 (08:47)
- Yapılan iş: Eski koçtaki '[EKSIK VERİ]' işaretleri ekrana sade Türkçe çıkıyor; motor ve testler değişmedi.
- Test/hata durumu: Ons altın ve AAPL Analiz ekranı temiz; ilgili testler geçti.
- Sonraki 1 adım: A6: ABD hisselerinde Temel görünümüne sade şirket özeti.
- Durum: CONTINUE

### Tur 5 (08:53)
- Yapılan iş: ABD hisselerinde Temel açıldı: 80 büyük ABD şirketiyle emsal kıyası; listede olmayan hisse o an çekiliyor; altında neden olmadığı yazıyor.
- Test/hata durumu: Tam test 930 geçti, 14 atlandı; BIST çıktısı birebir aynı.
- Sonraki 1 adım: B1: Araçlar (11 alt ekran), TRADER ve Bugün ekranlarını gerçek veriyle tara.
- Durum: CONTINUE

### Tur 6 (08:54)
- Yapılan iş: Araçlar (11 ekran, kapalı bölümler dahil), TRADER ve Bugün gerçek veriyle tarandı.
- Test/hata durumu: 17 ekranda çökme, boş sayı ya da bozuk yazı yok. Tutarsızlık bulundu: Bugün ile Teknik kararı ayrışıyor.
- Sonraki 1 adım: B6: Bugün listesine yeni motorun kararını ekle.
- Durum: CONTINUE

### Tur 7 (08:56)
- Yapılan iş: Bugün sayfasına yeni motorun BIST 50 listesi eklendi (kurum/liste.py, akşam görevi yazar); eski liste altında duruyor; 'temkinli olan esas' ile 'Teknik esas' çelişkisi giderildi.
- Test/hata durumu: 131 ilgili test geçti; Bugün sayfası temiz.
- Sonraki 1 adım: B7: uzak birincil senaryo.
- Durum: CONTINUE

### Tur 8 (08:59)
- Yapılan iş: Asıl plan 2,5 günlük olağan hareketten uzaksa en yakın gerçek seviye izleniyor; uzak yer yalnız not (ENERY %-17 yerine %+4,8).
- Test/hata durumu: 102 test geçti; 1.339 analizlik taramada sorun 0.
- Sonraki 1 adım: B2: BIST 50'nin tamamında Özet ve Temel ekranını gerçek veriyle aç.
- Durum: CONTINUE

### Tur 9 (09:05)
- Yapılan iş: 50 hissenin Özet ve Temel ekranı gerçek veriyle açıldı. CVKMD'de kaynağa işlenmemiş bölünme bulundu; Teknik motor artık eski fiyatları orana göre düzeltiyor.
- Test/hata durumu: 100 ekranda çökme yok; 82 test geçti; taramada sorun 0.
- Sonraki 1 adım: B8: aynı düzeltmeyi hisse sayfasının ana verisine uygula.
- Durum: CONTINUE

### Tur 10 (09:06)
- Yapılan iş: İşlenmemiş bölünme düzeltmesi hisse sayfasının ana verisinde de çalışıyor (eski Özet dahil).
- Test/hata durumu: 52 test geçti; CVKMD ve TUPRS ekranı temiz.
- Sonraki 1 adım: B3: grafiği uç durumlarda gözle denetle.
- Durum: CONTINUE

### Tur 11 (09:08)
- Yapılan iş: Grafik 6 uç durumda gözle denetlendi (1,30 TL'lik hisse, zirve, dip, bölünmüş hisse, ABD, altın); ekrandan taşan ok, 'belli değil' yazısı ve altındaki hacim şartı düzeldi.
- Test/hata durumu: 92 test geçti; konsol hatası yok.
- Sonraki 1 adım: B4: yorum cümlelerini ham fiyattan denetleyen kalıcı test.
- Durum: CONTINUE

### Tur 12 (09:08)
- Yapılan iş: Yorumdaki sayıları ham mumdan yeniden hesaplayan kalıcı test (tests/test_yorum_dogrulugu.py).
- Test/hata durumu: 3 test geçti (7 sn, ağsız).
- Sonraki 1 adım: B5: telefon görünümünü gözle denetle.
- Durum: CONTINUE

### Tur 13 (09:09)
- Yapılan iş: Bugün, Teknik ve tablolar 390 px telefon genişliğinde gözle denetlendi.
- Test/hata durumu: Yana taşma 0, okunaklı; değişiklik gerekmedi.
- Sonraki 1 adım: C1: UZAK DUR ve yön sözlerini ABD hisselerinde ölç (önce şart).
- Durum: CONTINUE

### Tur 14 (09:12)
- Yapılan iş: UZAK DUR ve yön sözleri 101 ABD hissesinde sınandı (ön kayıtlı, RAPOR_43): hiçbiri geçmedi; ABD ekranı artık 'sınandı ve tutmadı' diyor.
- Test/hata durumu: Ölçüm 104 saniye sürdü; ilgili testler geçti.
- Sonraki 1 adım: C2: Temel yorumunu bütün BIST 50'de oku, çelişki ara.
- Durum: CONTINUE

### Tur 15 (09:16)
- Yapılan iş: Temel yorumu 130 şirkette okundu. Büyüme rakamı 'bir yılda' diye yazılıyordu, oysa son çeyreğe ait; düzeldi. Zarar eden şirkette 'kâr arttı', borcu hem 'rahat' hem 'en zayıf yanı' denmesi gibi çelişkilerin nedeni artık yazıyor. EKGYO ve MGROS'ta kaynağın birbirini tutmayan kâr rakamı kullanılmıyor.
- Test/hata durumu: Bütün testler: 940 geçti, 14 atlandı; 1.339 analizlik taramada sorun 0.
- Sonraki 1 adım: E1: plan hesaplarını ayrı bir hesapla denetle.
- Durum: CONTINUE

### Tur 16 (09:18)
- Yapılan iş: Plan hesabı (fiyat adımı, stop, hedef, masraf, lot, kazanç/risk) motorun dışında yeniden kuruldu: 744 planın hepsi tuttu. 'Bu fiyatın üstünde açılırsa kovalama' sınırı 7 planda ilk hedefin üstündeydi; artık yolun yarısını geçemez.
- Test/hata durumu: Yeni kalıcı test tests/test_plan_hesabi.py; ilgili testler geçti.
- Sonraki 1 adım: E2: haftalık/aylık okuma ve formasyonları ham veriden denetle.
- Durum: CONTINUE

### Tur 17 (09:23)
- Yapılan iş: Haftalık, aylık ve günlük yön 535 kez ayrı hesapla karşılaştırıldı, hepsi aynı. Formasyonlar gözle denetlendi: eğimli kanala 'yatay' denmesi, öncesinde trend olmayan omuz baş omuz ve hedefi çoktan görülmüş formasyonun haber gibi yazılması düzeldi.
- Test/hata durumu: Bütün testler: 942 geçti, 14 atlandı.
- Sonraki 1 adım: E4: hisse sayfasının ilk açılış hızı (borsa açılınca E3).
- Durum: CONTINUE

### Tur 18 (09:28)
- Yapılan iş: Hisse sayfasının ağ istekleri artık aynı anda başlıyor; ilk açılış yaklaşık 17 saniyeden 10-11 saniyeye indi (kalanı Yahoo'nun cevap süresi).
- Test/hata durumu: Bütün testler: 942 geçti, 14 atlandı; KCHOL, NVDA, CVKMD ekranları temiz.
- Sonraki 1 adım: E5: analist anlatımını hisse hisse oku; 10:15 sonrası E3 (seans içi).
- Durum: CONTINUE

### Tur 19 (09:33)
- Yapılan iş: Analist anlatımı hisse hisse okundu. Kısa ve uzun yorumun farklı 'görüşüm değişir' fiyatı söylemesi, birinin 'direncin dibinde' ötekinin 'desteğe yakın' demesi ve düşen hisseye 'bu yükselişe güvenmem' yazması düzeldi.
- Test/hata durumu: Yeni uyum testi; bütün testler 943 geçti, 14 atlandı; taramada sorun 0.
- Sonraki 1 adım: E6: ayrıntı bölümleri, soru-cevap ve gerekçe zincirini oku.
- Durum: CONTINUE

### Tur 20 (09:41)
- Yapılan iş: 16 bölümlük ayrıntı, 12 soru-cevap ve gerekçe zinciri baştan sona okundu; beş çelişki düzeldi: hacmin yönü her yerde aynı, 'risk' ve 'görüş' aynı desteğin aynı fiyatını söylüyor, 'alçalıyor/kararsız' ayrışması bitti, tepki vermeyen 'güçlü' destek için uyarı var, zorlanacağı yer önce yakındakini söylüyor.
- Test/hata durumu: Yeni çelişki testi; bütün testler 944 geçti, 14 atlandı; taramada sorun 0.
- Sonraki 1 adım: E7: ABD ve altın metinlerini yeniden oku; 10:15 sonrası E3.
- Durum: CONTINUE

### Tur 21 (09:46)
- Yapılan iş: ABD ve altın metinleri yeniden okundu: gümüşte %37 uzaktaki direnç 'ilk işaret' olmaktan çıktı, en yakın engel söyleniyor; endeksten geri kalan hisseye 'güçlü duruyor' denmiyor; trendin eğimi ile günlük güç ayrı adlandırıldı; '1 kez denendi' cümlesi düzeldi.
- Test/hata durumu: Bütün testler 944 geçti, 14 atlandı; taramada sorun 0.
- Sonraki 1 adım: E8: Bugün sayfasını baştan sona oku; 10:15 sonrası E3.
- Durum: CONTINUE

### Tur 22 (09:48)
- Yapılan iş: Bugün sayfası baştan sona okundu. 'Aylık ilk 5' listesinde olup Teknik'te UZAK DUR denen hisseler (KCHOL, KRDMD) için iki kutunun neden ayrıştığı yazıyor.
- Test/hata durumu: Bütün testler 945 geçti, 14 atlandı.
- Sonraki 1 adım: C3: aylık listede ana yönü aşağı olan hisse geride mi kalıyor, ölç (önce şart).
- Durum: CONTINUE

### Tur 23 (09:48)
- Yapılan iş: Aylık liste ile trend ayrışması sorusu daha önce ölçülmüş (RAPOR_17, trend süzgeci sonucu iyileştirmedi); yeniden ölçülmedi, Bugün sayfasındaki not bu sonuca bağlandı.
- Test/hata durumu: İlgili testler geçti.
- Sonraki 1 adım: E3: seans açıkken canlı veriyi gerçek ekranda dene (10:15 sonrası).
- Durum: CONTINUE

### Tur 24 (09:51)
- Yapılan iş: Önemli hata bulundu: borsa açılmadan önceki saatlerde son işlem günü kayboluyor, hisse sayfası bir gün eski kapanışa (18.12) dönüyordu. Son gün artık 5 günlük dakikalık veriden tamamlanıyor. Grafiğin Analist ve Hepsi açık halleri dört hissede gözle denetlendi.
- Test/hata durumu: Yeni test; bütün testler geçti; TUPRS yeniden 21.12 kapanışını gösteriyor.
- Sonraki 1 adım: E3: seans açılınca canlı halini dene.
- Durum: CONTINUE

### Tur 25 (09:56)
- Yapılan iş: Yahoo sabahları son işlem gününü siliyor ve 'önceki kapanış'ı yeni güne çeviriyor: 50 hissenin 23'ünde gün eksik kalıyor, günlük değişim %0 görünecekti, canlı defter de o gün için yazılamayacaktı. Artık o günün kendi dakikaları ve doğru önceki kapanış kullanılıyor.
- Test/hata durumu: Akşam kaydı geçici dosyayla denendi: 50/50 hisse, 50 satır. Bütün testler geçti.
- Sonraki 1 adım: E3: seans açılınca canlı halini dene (10:15).
- Durum: CONTINUE

### Tur 26 (09:58)
- Yapılan iş: TUPRS sayfası (Teknik ve Özet) baştan sona okundu; 'en yakın ara destek' ve 'günlük düşüşün içinde' ifadeleri öteki cümlelerle çelişmeyecek biçimde düzeldi.
- Test/hata durumu: İlgili testler geçti.
- Sonraki 1 adım: E3: seans açılınca canlı halini dene (10:15).
- Durum: CONTINUE

### Tur 27 (10:04)
- Yapılan iş: Temel veride önemli hata: Yahoo'nun özet serbest nakit rakamı 15 şirkette ters işaretliydi (FROTO'da −36 yazıyordu, son dört çeyrek +43 milyar). Artık çeyreklik tablodan hesaplanıyor. Satış rakamı kendi tablosunu tutmayan şirkette (KRDMD) uyarı çıkıyor.
- Test/hata durumu: Bütün testler geçti; F/K, PD/DD ve piyasa değeri bağımsız hesapla tuttu.
- Sonraki 1 adım: E3: seans verisi gelince canlı halini dene.
- Durum: CONTINUE

### Tur 28 (10:07)
- Yapılan iş: Temel ekranı gözle denetlendi: imkânsız beklenen F/K (FROTO 0,3; GUBRF 774) ve F/K (YKBNK 527) artık kullanılmıyor, bölünmeden kalan analist hedefi gösterilmiyor; KRDMD'deki yanlış 'kâr düşecek' uyarısı kalktı.
- Test/hata durumu: Bütün testler 950 geçti, 14 atlandı.
- Sonraki 1 adım: E3: seans verisi gelince canlı halini dene.
- Durum: CONTINUE

### Tur 29 (10:07)
- Yapılan iş: 50 temel yorumu tek tek okundu; zarar eden 9 şirkette kısa yorum artık ilk uyarı olarak zararı söylüyor (SASA'da söylenmiyordu).
- Test/hata durumu: 31 ilgili test geçti.
- Sonraki 1 adım: E3: seans verisi gelince canlı halini dene.
- Durum: CONTINUE

### Tur 30 (10:21)
- Yapılan iş: Seans açıkken gerçek ekranda denendi ve ciddi bir hata bulundu: Yahoo günlük tabloda 21.12'yi atlayıp 22.12'yi doğrudan 18.12'nin arkasına koyuyordu; TUPRS kararı iki gün eski kapanışa göre GÖZLEM çıkıyordu (doğrusu BEKLE). Kayıp gün artık dakikalık veriden dolduruluyor; akşam defterleri, tarayıcı, TRADER ve Olasılık da aynı düzeltmeyi kullanıyor.
- Test/hata durumu: 3 yeni test; bütün testler 953 geçti, 14 atlandı.
- Sonraki 1 adım: Canlı ekranda dakikalık tazelenmeyi ve grafiği gözle denetle.
- Durum: CONTINUE

### Tur 31 (10:24)
- Yapılan iş: Canlı ekranda fiyatın dakikada bir tazelendiği görüldü; grafikte 'iptal' fiyatı kırılım planında artık 'koşul geldikten sonra iptal' diye yazıyor (fiyat zaten altındayken yanıltıyordu).
- Test/hata durumu: İlgili testler geçti, konsol hatası yok.
- Sonraki 1 adım: Seans açıkken bütün ekranları tara.
- Durum: CONTINUE

### Tur 32 (10:28)
- Yapılan iş: Seans açıkken Bugün, TRADER ve 11 araç ekranı tarandı, hepsi temiz. Kayıp günü doldurma hızlandı (50 hissede 16 sn → 7-11 sn), geçmiş gün bir kez çekiliyor.
- Test/hata durumu: Bütün testler geçti.
- Sonraki 1 adım: F1: göreli güç ve piyasa genişliği cümlelerini ham veriden denetle.
- Durum: CONTINUE

### Tur 33 (10:31)
- Yapılan iş: Temettü günü düşüşü artık satış sayılmıyor: günün yorumunda payı yazıyor, endeksle kıyas temettü eklenerek yapılıyor (TCELL'in üç aylık farkı −%2,4'ten +%1,9'a döndü). Seviyeler ekrandaki fiyattan, karar kuralı aynı.
- Test/hata durumu: Yeni test; bütün testler geçti.
- Sonraki 1 adım: F2 devam: zirve, tavan/taban ve az geçmişli hisseler.
- Durum: CONTINUE

### Tur 34 (10:40)
- Yapılan iş: 417 BIST hissesi bugün ve geçmiş günlerde motordan geçirildi (5 binden fazla analiz), çökme yok. Uç vakalar düzeldi: kuruşluk hissede üst üste binen bölgeler, fiyatın kat kat uzağındaki 'dirençler', haftalarca taban yapıp çöken hissede anlamsız stop ve hedef (artık 'veri yetersiz' deyip nedenini yazıyor).
- Test/hata durumu: 3 yeni test; bütün testler geçti; taramada sorun 0.
- Sonraki 1 adım: F1: göreli güç ve genişlik rakamlarını ham veriden denetle.
- Durum: CONTINUE

### Tur 35 (10:43)
- Yapılan iş: Göreli güç, sektör farkı ve piyasa genişliği ham fiyattan yeniden hesaplandı, birebir tuttu. Kendi değişikliklerim gözden geçirildi: düzeltme adımı hata verirse sayfa artık çökmüyor, eski tabloyla sürüyor; hafta sonu akşamı gereksiz istek atılmıyor.
- Test/hata durumu: Bozuk düzeltme bilerek denendi, sayfa açıldı; bütün testler geçti.
- Sonraki 1 adım: G1: bugünkü değişikliklerin bağımsız kod incelemesi.
- Durum: CONTINUE

### Tur 36 (10:46)
- Yapılan iş: Endeks verisi gelmezse Teknik bölümü tümden kayboluyordu; artık çalışıyor ve eksik olanı söylüyor. BIST 50 dışındaki hissede hesaplanmamış göreli güç 'güçlü değil' diye yazılmıyor.
- Test/hata durumu: Arızalar bilerek denendi; bütün testler 957 geçti; taramada sorun 0.
- Sonraki 1 adım: H5: akşam görevini projenin kopyasında uçtan uca dene.
- Durum: CONTINUE

### Tur 37 (10:50)
- Yapılan iş: Akşam görevi projenin kopyasında uçtan uca çalıştırıldı (git, Telegram ve gönderim ayarları olmadan): yeni motorun defterine 50 kayıt yazdı, bütün defterlerde yalnız satır eklendi. Kopya silindi.
- Test/hata durumu: Çalışma 'basarili' döndü, 2 dk 37 sn sürdü; satır silinmesi 0.
- Sonraki 1 adım: H2: Olasılık ve TRADER ekranlarını oku.
- Durum: CONTINUE

### Tur 38 (10:52)
- Yapılan iş: Olasılık ekranında fiyatlar artık borsada emir verilebilen adıma yuvarlı (302,29 değil 302,25); TRADER sekmesindeki listenin önceki motora ait olduğu yazıyor.
- Test/hata durumu: Bütün testler 957 geçti, 14 atlandı.
- Sonraki 1 adım: I3: Bugün listesi ile hisse sayfası aynı kararı veriyor mu.
- Durum: CONTINUE

### Tur 39 (10:58)
- Yapılan iş: Bugün listesi ile hisse sayfası 50 hissede karşılaştırıldı. TOASO'da farklı karar çıkıyordu: göreli güç listede ham, sayfada temettüsü düzeltilmiş fiyatla hesaplanıyordu. Liste ve bu akşam ilk kez yazılacak canlı defter sınavlardaki hesaba (düzeltilmiş) bağlandı.
- Test/hata durumu: 50/50 aynı karar; yeni test; bütün testler geçti.
- Sonraki 1 adım: D1 öncesi: bellek ve DURUM güncelle, öğle ve öğleden sonra canlı ekranı yeniden denetle.
- Durum: CONTINUE

### Tur 40 (11:01)
- Yapılan iş: Seans içinde seviyesini geçen hisselerde (DOAS, ULKER) canlı cümle okundu; artık 'gün böyle kapanırsa sonraki destek' ya da 'altında yakın destek yok' da diyor. Yahoo veri tuzakları belleğe yazıldı.
- Test/hata durumu: Yeni test; bütün testler geçti.
- Sonraki 1 adım: Öğleden sonra canlı ekranı yeniden denetle, sonra D1.
- Durum: CONTINUE

### Tur 41 (11:06)
- Yapılan iş: Canlı ekran seans içinde yeniden denetlendi. DOAS ve ULKER fiyat desteğin içindeyken 'destek kaybedildi' diyordu; aşağı yönlü koşulların %11'inde aynı kusur vardı (831'de 94). Destek kaybı artık bölgenin alt kenarının altında (94 → 0). Bugün listesi yenilendi.
- Test/hata durumu: Yeni test; bütün testler 960 geçti, 14 atlandı; 1.339 analizlik taramada sorun 0.
- Sonraki 1 adım: Öğleden sonra canlı ekranı bir kez daha denetle, sonra D1.
- Durum: CONTINUE

### Tur 42 (11:22)
- Yapılan iş: Plan stop ve hedefleri bölgelerle karşılaştırıldı (498 plan). Geri çekilme planı da artık yoldaki zayıf dirençleri söylüyor (%75'inde vardı, yazmıyordu); stop bir desteğin içinde kalıyorsa (%29) yorumda belirtiliyor. Stopun yeri ölçülmüş kural olduğu için değişmedi.
- Test/hata durumu: Yeni test; bütün testler 961 geçti, 14 atlandı; 1.339 analizlik taramada sorun 0.
- Sonraki 1 adım: Öğleden sonra canlı ekranı bir kez daha denetle, sonra D1.
- Durum: CONTINUE

### Tur 43 (11:49)
- Yapılan iş: Fiyat adımı tablosu 417 hissenin 20 bin gerçek fiyatıyla sınandı: %99,8 uyuyor (uymayanlar bölünmesi düzeltilmiş hisseler). Canlı cümle artık fiyat günlük taban ya da tavana yaklaşınca söylüyor (BTCIM %8,6 düşükken söylemiyordu).
- Test/hata durumu: Yeni test; bütün testler 962 geçti, 14 atlandı; THYAO ve KRDMD ekranı temiz.
- Sonraki 1 adım: Öğleden sonra canlı ekranı bir kez daha denetle, sonra D1.
- Durum: CONTINUE

### Tur 44 (12:18)
- Yapılan iş: 80 ABD şirketinin Temel yorumu okundu: 'beklentinin %0 üstünde' yazısı, küçük özkaynaktan gelen şişkin kârlılık (CL, MA, AAPL) ve finansman kolu olan şirketlerin borcu (F, GM, DE, CAT) artık açıklanıyor.
- Test/hata durumu: Yeni test; bütün testler 963 geçti, 14 atlandı.
- Sonraki 1 adım: Öğleden sonra canlı ekranı bir kez daha denetle, sonra D1.
- Durum: CONTINUE

### Tur 45 (12:54)
- Yapılan iş: Öğle denetimi: Yahoo eksik günü geri koydu; sabah doldurulan gün 50 hissede dört fiyatta da resmîyle birebir çıktı. Yeni bulgu: Yahoo'nun günlük hacmi 1,07 milyarda taşıp sıfırlanıyor, SASA'da 250 günün 219'u bozuktu (CANTE, HEKTS, ISCTR'de de birkaç gün); saatlik toplamla düzeltiliyor. Seans içi cümlede 'ilk yer' ile 'sonraki destek' artık aynı yeri söylüyor.
- Test/hata durumu: 2 yeni/güncel test; bütün testler geçti; defter denemesi 50/50.
- Sonraki 1 adım: D1: 16:00 civarında son tam test, son tarama, özet; o zamana kadar her turda bir küçük denetim.
- Durum: CONTINUE

### Tur 46 (13:21)
- Yapılan iş: Günlük fiyatlar bir yıl boyunca saatlikle karşılaştırıldı (12.550 gün): neredeyse hepsi uyuyor. 10 hissede (BIST 50'den CANTE) sermaye artırımı kaynağa yarım işlenmiş, sahte %16–35 düşüş görünüyordu; saatlik veriye bakılarak düzeltiliyor. İki kaynakta da olan düşüşlere dokunulmuyor.
- Test/hata durumu: 1 yeni test; bütün testler 965 geçti, 14 atlandı; taramada sorun 0; defter denemesi 50/50.
- Sonraki 1 adım: D1: 16:00 civarında son tam test, son tarama, özet; o zamana kadar her turda bir küçük denetim.
- Durum: CONTINUE

### Tur 47 (13:47)
- Yapılan iş: Altın, gümüş, kur ve 80 ABD hissesinin verisi denetlendi: gram altın bağımsız hesapla 252 günde aynı (gümüşte en büyük fark %0,04), ABD'de 20.000 günde kayıp gün yok, kapanışlar saatlikle uyuyor. Düzeltme gerekmedi, kod değişmedi.
- Test/hata durumu: Veri ve tepki motoru testleri geçti; tam test tur 46'da temizdi (965).
- Sonraki 1 adım: D1: 16:00 civarında son tam test, son tarama, özet; o zamana kadar her turda bir küçük denetim.
- Durum: CONTINUE

### Tur 48 (14:20)
- Yapılan iş: Sayfa telefon ve bilgisayar boyutunda gözle denetlendi (CANTE), yana taşma yok. Karar UZAK DUR iken plan kartında yeşil 'oran uygun' rozeti duruyordu, artık gri ve 'karar UZAK DUR' diyor; ilk hedefin kendisi 'yolda zayıf direnç' diye ikinci kez yazılmıyor.
- Test/hata durumu: Yeni test; bütün testler 966 geçti, 14 atlandı; 1.339 analizlik taramada sorun 0.
- Sonraki 1 adım: D1: 16:00 civarında son tam test, son tarama, özet; o zamana kadar her turda bir küçük denetim.
- Durum: CONTINUE

### Tur 49 (14:56)
- Yapılan iş: Alım yeri çalışan (GÖZLEM) ve zirvedeki hisselerin metni okundu; dört çelişki düzeldi: şart geldiği halde 'şart gelmeden işlem yok', aynı alıma iki ayrı risk yüzdesi, zirvedeki hisseye 'güç toplamış değil' ile 'direncin dibinde / yakın direnç yok', aynı fiyatın art arda iki kez söylenmesi.
- Test/hata durumu: Yeni test; bütün testler 967 geçti, 14 atlandı; 1.339 analizlik taramada sorun 0.
- Sonraki 1 adım: D1: 16:00 civarında son tam test, son tarama, özet; o zamana kadar her turda bir küçük denetim.
- Durum: CONTINUE

### Tur 50 (15:19)
- Yapılan iş: Grafiğin üstündeki senaryo cümlesi bütün senaryo türlerinde okundu; 'üstünde değilse gelirse' ve 'yükselerek kapanış gelirse' gibi bozuk cümleler düzeldi, yukarı yönlü ikincil koşulda hedef yoksa 'altta destek yok' yazmıyor. Dört grafikte gözle doğrulandı.
- Test/hata durumu: Yeni test; bütün testler 968 geçti, 14 atlandı.
- Sonraki 1 adım: D1: son tam test, son tarama, DURUM ve bellek güncelle, özet, DONE.
- Durum: CONTINUE

### Tur 51 (15:52)
- Yapılan iş: Son denetim: tam test, iki geniş tarama, 23 ekran, Bugün listesi ile hisse sayfası uyumu ve akşam kaydı denemesi. DURUM.md ve bellek güncellendi.
- Test/hata durumu: Bütün testler 968 geçti, 14 atlandı; 1.339 ve 1.668 analizde sorun 0; 23 ekran temiz; 18/18 hisse aynı karar; deneme kaydı 50/50; defterlerde silinen satır 0.
- Sonraki 1 adım: Yok. Yarın sabah kurum_defteri.csv'de 50 satır var mı bakılacak.
- Durum: DONE
