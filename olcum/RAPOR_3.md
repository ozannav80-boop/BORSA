# Aşama 3 Raporu: Tek tahmin motoru

Üretim: 2026-12-11 23:49. Evren: 41 hisse (yaklaşık BIST30 + 10 ABD), 2018'den bugüne günlük veri.

**Kurallar:** Karar gün sonu kapanışla verilir, işleme ertesi gün açılışta girilir. AL için stop ve hedef ATR ile en yakın destek/direncin birleşimidir; risk/ödül 1,5'in altındaysa karar BEKLE olur. Kısa vade 2 gün, uzun vade 20 gün tutulur (stop ya da hedef önce gelirse erken çıkılır). Gidiş-dönüş maliyet %0,30. SAT, açığa satış gibi ölçüldü (fiyat düştüyse doğru).

**Test:** Walk-forward (genişleyen pencere, yılda bir yeniden eğitim, eğitim ile test arasında vade kadar boşluk). Test yılları 2021–2025. Son 12 ay (11.12.2025 sonrası) hiç kullanılmadan son sınav olarak ayrıldı ve en sonda bir kez çalıştırıldı.

**Uyarı:** Hayatta kalan hisse yanlılığı var (bugünün büyük hisseleri). 2018–2023 BIST'te yüksek enflasyonla güçlü nominal yükseliş dönemiydi; "her gün al" kıyası bu yüzden yüksek.

## Özet

- **Kısa vade (1–2 gün):** seçilen yöntem **kural seti**. Son sınavda 119 AL sinyali, isabet %49, işlem başı %+0,26; aynı çıkış kurallarıyla her gün almak %-0,44. **Güvenilir değil: ekranda "bu vade için güvenilir sinyal yok" yazacak, karar BEKLE olacak.**
- **Uzun vade (yaklaşık 1 ay):** seçilen yöntem **kural seti**. Son sınavda 3090 AL sinyali, isabet %42, işlem başı %-0,45; aynı çıkış kurallarıyla her gün almak %-0,81. **Güvenilir değil: ekranda "bu vade için güvenilir sinyal yok" yazacak, karar BEKLE olacak.**

**Güvenilirlik ölçütü:** PLAN.md'deki üç şarta (son sınavda pozitif beklenen getiri, kıyası geçmek, makul kalibrasyon) "walk-forward'da da pozitif" şartı eklendi. Bu şart son sınav sonuçları görüldükten sonra eklendi; ölçütü sadece sıkılaştırır (tek başına 12 aylık şanslı bir dönemin sinyali güvenilir göstermesini engeller). Model ve eşikler son sınava göre DEĞİŞTİRİLMEDİ. Son sınav artık kullanılmış sayılır: yeni bir model denemesi, yeni ve görülmemiş veriyle (canlı tahmin defteri) ölçülmelidir.

## Kısa vade (1–2 gün)

### Walk-forward (her yıl test görmemiş veri)

| Yöntem | Yıl | AL n | AL isabet | AL beklenen | SAT n | SAT isabet | SAT beklenen | Her gün al |
|---|---|---|---|---|---|---|---|---|
| Kural | 2021 | 366 | %43 | %+0,14 | 95 | %37 | %-0,45 | %-0,26 |
| Kural | 2022 | 445 | %42 | %-0,09 | 131 | %37 | %-0,45 | %-0,15 |
| Kural | 2023 | 287 | %38 | %-0,52 | 44 | %27 | %-0,58 | %-0,34 |
| Kural | 2024 | 248 | %39 | %-0,38 | 178 | %37 | %-0,31 | %-0,29 |
| Kural | 2025 | 119 | %40 | %-0,22 | 231 | %44 | %-0,06 | %-0,36 |
| Lojistik | 2021 | 353 | %28 | %-0,81 | 166 | %19 | %-1,14 | %-0,26 |
| Lojistik | 2022 | 544 | %41 | %-0,12 | 190 | %36 | %-0,53 | %-0,15 |
| Lojistik | 2023 | 1099 | %40 | %-0,11 | 101 | %33 | %-0,51 | %-0,34 |
| Lojistik | 2024 | 175 | %41 | %-0,14 | 93 | %28 | %-0,80 | %-0,29 |
| Lojistik | 2025 | 467 | %36 | %-0,47 | 468 | %38 | %-0,29 | %-0,36 |

Toplam (2021–2025). t: ortalamanın sıfırdan farkının istatistiksel gücü (|t| > 2 anlamlı sayılır; aynı günlerde açılan işlemler birbirine bağlı olduğu için olduğundan güçlü görünür).

| Yöntem | Karar | n | İsabet | Ort. kazanç | Ort. kayıp | Beklenen | t |
|---|---|---|---|---|---|---|---|
| Kural | AL | 1465 | %41 | %3,0 | %-2,4 | %-0,18 | -2,0 |
| Kural | SAT | 679 | %39 | %2,2 | %-1,9 | %-0,29 | -2,9 |
| Kural | BEKLE | 47516 | %46 | %2,7 | %-2,6 | %-0,14 | -8,6 |
| Lojistik | AL | 2638 | %38 | %3,0 | %-2,3 | %-0,27 | -4,4 |
| Lojistik | SAT | 1018 | %33 | %2,1 | %-1,8 | %-0,55 | -7,3 |
| Lojistik | BEKLE | 46004 | %46 | %2,7 | %-2,5 | %-0,14 | -8,3 |

Seçim: **kural seti** (lojistik, AL beklenen getiride kuralı en az 0,05 puan geçmedikçe kural seçilir).

60 dakikalık onay (2024–2025, seçilen yöntemin AL sinyalleri): onaylı 239 işlem %-0,17, onaysız 124 işlem %-0,63. Kapı kullanılıyor.

### Son sınav (son 12 ay, bir kez)

| Karar | n | İsabet | Ort. kazanç | Ort. kayıp | Beklenen |
|---|---|---|---|---|---|
| AL | 119 | %49 | %2,7 | %-2,0 | %+0,26 |
| SAT | 405 | %45 | %3,0 | %-2,4 | %+0,07 |
| BEKLE | 9726 | %42 | %2,5 | %-2,6 | %-0,42 |

Kıyas: aynı çıkış kurallarıyla her gün almak %-0,44, her gün alıp vade sonunda satmak %-0,41 (işlem başı). Brier 0,2453 (taban 0,2449).

Güvenilirlik ölçütleri:

- ✔ Son sınavda en az 30 AL sinyali
- ✔ Son sınavda AL beklenen getirisi pozitif
- ✔ Son sınavda her gün almayı (aynı çıkışlarla) geçiyor
- ✘ Kalibrasyon makul (Brier, sabit olasılıktan kötü değil)
- ✘ Walk-forward (2021–2025) AL beklenen getirisi de pozitif

Not: Walk-forward'da AL günlerinin ortalaması (%-0,18), BEKLE günlerinin vade sonu ortalamasından (%-0,14) düşük. Yani kural, rastgele bir günde almaktan daha iyi gün seçmiyor.

**Karar:** Güvenilir değil. Bu vadede ekran BEKLE gösterecek ve nedenini yazacak.

## Uzun vade (yaklaşık 1 ay)

### Walk-forward (her yıl test görmemiş veri)

| Yöntem | Yıl | AL n | AL isabet | AL beklenen | SAT n | SAT isabet | SAT beklenen | Her gün al |
|---|---|---|---|---|---|---|---|---|
| Kural | 2021 | 3772 | %50 | %+1,68 | 640 | %30 | %-1,73 | %+1,93 |
| Kural | 2022 | 4567 | %62 | %+5,78 | 998 | %50 | %+0,97 | %+4,82 |
| Kural | 2023 | 4139 | %49 | %+1,89 | 471 | %20 | %-3,60 | %+2,57 |
| Kural | 2024 | 4055 | %51 | %+1,80 | 1136 | %41 | %-0,41 | %+1,51 |
| Kural | 2025 | 2618 | %43 | %-0,25 | 2080 | %33 | %-2,41 | %+0,49 |
| Lojistik | 2021 | 1425 | %41 | %-0,16 | 487 | %42 | %-0,97 | %+1,93 |
| Lojistik | 2022 | 70 | %30 | %-0,89 | 3270 | %26 | %-3,89 | %+4,82 |
| Lojistik | 2023 | 4240 | %50 | %+3,10 | 470 | %43 | %-0,78 | %+2,57 |
| Lojistik | 2024 | 1174 | %50 | %+2,96 | 151 | %23 | %-2,85 | %+1,51 |
| Lojistik | 2025 | 96 | %54 | %+2,76 | 598 | %44 | %-0,58 | %+0,49 |

Toplam (2021–2025). t: ortalamanın sıfırdan farkının istatistiksel gücü (|t| > 2 anlamlı sayılır; aynı günlerde açılan işlemler birbirine bağlı olduğu için olduğundan güçlü görünür).

| Yöntem | Karar | n | İsabet | Ort. kazanç | Ort. kayıp | Beklenen | t |
|---|---|---|---|---|---|---|---|
| Kural | AL | 19151 | %52 | %11,4 | %-7,2 | %+2,47 | 30,0 |
| Kural | SAT | 5325 | %36 | %7,8 | %-6,6 | %-1,37 | -12,0 |
| Kural | BEKLE | 20859 | %57 | %11,3 | %-7,1 | %+3,45 | 37,9 |
| Lojistik | AL | 7005 | %48 | %13,0 | %-7,4 | %+2,37 | 16,2 |
| Lojistik | SAT | 4976 | %31 | %7,1 | %-7,4 | %-2,88 | -24,1 |
| Lojistik | BEKLE | 33354 | %58 | %10,7 | %-7,2 | %+3,10 | 44,7 |

Seçim: **kural seti** (lojistik, AL beklenen getiride kuralı en az 0,05 puan geçmedikçe kural seçilir).

### Son sınav (son 12 ay, bir kez)

| Karar | n | İsabet | Ort. kazanç | Ort. kayıp | Beklenen |
|---|---|---|---|---|---|
| AL | 3090 | %42 | %8,5 | %-6,8 | %-0,45 |
| SAT | 1582 | %49 | %11,2 | %-8,1 | %+1,35 |
| BEKLE | 4840 | %49 | %8,6 | %-8,4 | %-0,03 |

Kıyas: aynı çıkış kurallarıyla her gün almak %-0,81, her gün alıp vade sonunda satmak %-0,26 (işlem başı). Brier 0,2574 (taban 0,2587).

Güvenilirlik ölçütleri:

- ✔ Son sınavda en az 30 AL sinyali
- ✘ Son sınavda AL beklenen getirisi pozitif
- ✔ Son sınavda her gün almayı (aynı çıkışlarla) geçiyor
- ✔ Kalibrasyon makul (Brier, sabit olasılıktan kötü değil)
- ✔ Walk-forward (2021–2025) AL beklenen getirisi de pozitif

Not: Walk-forward'da AL günlerinin ortalaması (%+2,47), BEKLE günlerinin vade sonu ortalamasından (%+3,45) düşük. Yani kural, rastgele bir günde almaktan daha iyi gün seçmiyor.

**Karar:** Güvenilir değil. Bu vadede ekran BEKLE gösterecek ve nedenini yazacak.

## Notlar

- Canlı kullanılan model, aynı seçim kuralıyla bütün veriyle (son sınav dahil) yeniden eğitildi. Raporlanan sonuçlar bu son eğitimden önceki modellere aittir.
- Temel analiz filtresi (kritik bilanço bayrağı varsa uzun vade AL → BEKLE) geçmiş bilanço verisi olmadığı için test edilemedi.
- Eşikler motor_ayar.json'da sabittir; paneldeki ayarlar motorun kararını değiştirmez.

Yatırım tavsiyesi değildir. Geçmiş sonuçlar geleceği garanti etmez.
