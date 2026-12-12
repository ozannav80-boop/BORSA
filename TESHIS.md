# Teşhis: analizler neden tutmuyor, teknikte nerede hata yapıyoruz? (12.12.2026)

Kısa cevap: **hata hesapta değil, sorulan soruda.** Panel bir hissenin kendi grafiğine bakıp "önümüzdeki birkaç günde
yükselir mi?" diye soruyor. Bu soru 2018–2026 BIST ve ABD verisinde 18 ayrı raporda ölçüldü; cevap neredeyse her seferinde
"yazı-tura kadar". Tutan tek soru farklı: **"bu ay hangi hisseler diğerlerinden güçlü?"**

## 1. Elendi: veri hatası değil

- 31 BIST hissesinde 2018'den beri 68.061 gün tarandı: açılış/yüksek/düşük/kapanış tutarsızlığı **0**.
- %10,5'ten büyük günlük hareket 103 gün; örnekler 15.02.2023 (deprem sonrası toparlanma, bütün bankalar ve
  holdingler aynı gün) ve 12.03.2020 (salgın çöküşü). Gerçek olaylar; ölçümler bunları zaten "şüpheli gün" filtresiyle ayırıyor.
- Fiyatlar bölünme ve temettüye göre düzeltilmiş (`auto_adjust=True`), giriş her zaman ertesi gün açılışta: geleceği
  görme hatası testlerle kontrol ediliyor (`tests/`).

## 2. Elendi: "canlıda tutmadı" henüz söylenemez

Canlı tahmin defterinde 72 kayıt var, hepsi bugün (12.12.2026) yazıldı, hiçbirinin vadesi dolmadı. Canlı sonuç ilk kez
Ocak 2027'de gelecek. Yani "tutmuyor" hissi geçmiş testlerden ve panelin ekranda gösterdiği okumalardan geliyor.

## 3. Asıl hata: panel yanlış soruya cevap veriyor

| Panelin söylediği | Ölçüm | Sonuç |
|---|---|---|
| İstatistik motoru AL/SAT (1–2 gün ve ~1 ay) | RAPOR_3 | Son sınavda uzun vade AL isabeti %42, işlem başı %−0,45; kısa vade %49. Motorun kendi ayarında her sinyal sınıfının maliyet sonrası beklentisi eksi (`motor_ayar.json`). Bu yüzden hep BEKLE diyor. |
| **Net karar** (alım bölgesi, zarar kes, hedef) | RAPOR_4 | Endekse göre %−0,09 (geliştirme) / %−0,17 (doğrulama). **Kanıtsız, ama ekranda büyük harfle en üstte.** |
| Trader görünümü, formasyonlar | RAPOR_8, 9 | Tutmadı |
| Değer alanı, birikim/dağıtım, OBV, Keltner, rejim | RAPOR_15 | 10 okumadan 9'u tutmadı |
| VWAP, FVG, sıkışma, likidite | RAPOR_11, 13, 14 | Tutmadı (ayı FVG zayıf) |
| Ustaların kuralları (Minervini, Turtle, oynaklık yönetimi) | RAPOR_17, 18 | Tutmadı |
| **Aylık sıralama** (5 işaret, ilk 5 hisse, ay sonu değişir) | RAPOR_5, 7, 19 | **Tuttu**: doğrulamada maliyet sonrası XU100'ün aylık %1,81 üstü; sıra 1–5 ile 26+ arasındaki fark üç dönemde de pozitif |
| Aşağı kırılım sonrası geri test, başarısız yukarı kırılım | RAPOR_6 | Tuttu (uzak durma uyarısı olarak) |

Bunun nedeni bizim kodumuza özgü değil. Akademik çalışmalar (Park & Irwin ve sonrası; ARASTIRMA_USTALAR.md) aynı şeyi
buluyor: tek bir hissenin kısa vadeli yönünü kendi grafiğinden tahmin eden kurallar, modern piyasada maliyetten sonra
kazandırmıyor. Kalıcı olarak tutan teknik bulgu **göreli güç / momentum**: son 6–12 ayda diğerlerinden güçlü giden hisseler
sonraki ay da ortalamada güçlü gidiyor. Bu bir hisse için "yükselecek" demez; "bu grupta olmak, endeksi geçme ihtimalini
artırıyor" der.

Yani panelin ekranı şöyle okunuyordu: en üstte kanıtsız bir "Net karar", altında kanıtsız grafik okumaları; tutan tek kural
Araçlar sekmesinin içinde. Kullanıcı doğal olarak üstteki kararı izledi ve o tutmadı.

## 4. Çözüm ve sınaması

1. **Sorunun değişmesi:** Karar sekmesinin en üstüne "Bu ayın portföyü" kartı: bu ayın ilk 5'i, bakılan hissenin sırası ve
   grubu, sonraki değişim günü. Panelin ana cevabı bu.
2. **Bunun hisse başına da geçerli olduğunun sınanması (RAPOR_19, ön kayıt 48c4de8):** sıra 1–5'ten 26+'ya altı grup.
   Sonuç **GEÇTİ, zayıf**: ilk grup üç dönemde de endeksin üstünde (%+2,47 / %+1,93 / %+3,23 aylık, maliyetsiz), son
   grup altında ya da yakınında; ama ara gruplar düzenli sıralanmıyor ve doğrulamada farkın %90 aralığı sıfırı az farkla
   içeriyor. Dürüst okuma: **ilk 5 belirgin biçimde iyi, son 5–6 belirgin biçimde zayıf; ortası endeks gibi.**
3. **Başarının şans ya da evren etkisi olup olmadığı (RAPOR_22):** aynı 31 hisseden her ay rastgele 5 seçen 5000
   portföye karşı sıralama üç dönemde de en iyi %1–2'lik dilimde (yüzdelik %99,6 / %98,6 / %99,3). Başarı seçimden geliyor.
4. **Güçlendirme denemeleri (RAPOR_20, 21, 23):** artık momentum, uyarı filtresi, tutma tamponu kuralı iyileştirmedi;
   aynı kural ABD hisselerinde ve ABD sektör ETF'lerinde tutmadı. Kural olduğu gibi kaldı; ABD için kanıtlı alım kuralı yok.
5. **Eski "Net karar"ın adının değişmesi:** "Grafik planı (testte tutmadı)". Sayıları duruyor ama karar gibi görünmüyor.
   `motor.karar()` değişmedi.

## 5. Bundan sonra "tutuyor mu" nasıl anlaşılacak

- Sıralama defteri her ayın son iş günü ilk 5'i yazıyor (`olcum/gunluk_defter.py`, Windows görevi her akşam). Önceden yazılan
  ölçüt: en az 12 canlı ay, ortalama fark > 0 ve endeksi geçtiği ay oranı > %50.
- Yeni bir teknik okuma panele ancak `teknik-olcum` yolundan geçerek girer.
- Ölçülemeyenler (geçmiş bilanço, haber, 60 dakikalık uzun veri) ölçülmüş gibi gösterilmez.

Yatırım tavsiyesi değildir.
