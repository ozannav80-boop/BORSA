# Aşama 2 Raporu: Teknik kurulumlar, rejim ve güven puanı

Üretim: 2026-12-11 23:44. Veri: yfinance günlük (auto_adjust). Evren: 41 hisse (yaklaşık BIST30 + 10 büyük ABD hissesi), endeksler XU100 ve S&P 500.

**Kurallar:** Sinyal gün sonu kapanışla bilinir, işleme ertesi gün açılışta girilir. Stop ve hedef gün içi yüksek/düşükle kontrol edilir; ikisi aynı gün görülürse stop sayılır. Gidiş-dönüş maliyet %0,30. Risk/ödül her kurulumda 1,5. Veri hatası şüpheli günler (BIST'te ±%10,5'u aşan hareket) içeren işlemler sayılmadı.

**Dönemler:** Geliştirme 2018–2023 (seçimler burada yapıldı), doğrulama 2024 – 10.12.2025 (test görmemiş veri). Son 12 ay (11.12.2025 sonrası) bu raporda hiç kullanılmadı; Aşama 3'ün son sınavı için saklandı.

**Uyarı:** Evren bugünün büyük hisselerinden seçildi (hayatta kalan hisse yanlılığı). Sonuçlar gerçekte olduğundan biraz iyi görünebilir.

## Özet

- 14 kurulum test edildi. **Kısa vadede (2 gün) kanıtlı:** yok.
- **Uzun vadede (10 gün) kanıtlı:** Sıkışma sonrası kırılım, Pozitif uyumsuzluk (destekte), Cep pivotu (hacimli yükseliş).
- "Kanıtlı" = uygun rejimde geliştirme döneminde en az 30 işlemde ve doğrulama döneminde en az 10 işlemde maliyet sonrası ortalama getirisi pozitif. Diğerleri motora girmez.
- "Kanıtlı" ayrıca aynı dönemde rastgele girişi (aynı stop/hedef yapısıyla) de yenmeli.
- Karşılaştırma (doğrulama, işlem başı): her gün al-2 gün tut %-0,27, rastgele giriş 2 gün %-0,26, 10 gün %+0,16.
- Kısa vade güven eşiği: yok (kanıtlı kurulum yok).
- Uzun vade güven eşiği: **55** (altındaki sinyaller BEKLE olur).
- **Önemli:** 1–2 günlük işlemlerde, %0,30 gidiş-dönüş maliyetinden sonra test edilen hiçbir kurulum doğrulama döneminde kazandırmadı. Ortalama 2 günlük fiyat hareketi maliyeti karşılamaya yetmiyor. Bu yüzden kısa vade kararı kurulumlara dayanamaz; Aşama 3 motoru bunu ayrıca ölçer.

## Kurulumlar: Kısa vade (2 gün)

Uygun rejim içinde. İsabet = maliyet sonrası kârla kapanan işlem oranı. Hedef önce = hedefe stoptan önce ulaşma oranı.

| Kurulum | Uygun rejim | Gel. n | Gel. isabet | Gel. beklenen | Doğ. n | Doğ. isabet | Hedef önce | Ort. kazanç | Ort. kayıp | Doğ. beklenen | Kanıtlı |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Başarısız yukarı kırılım (boğa tuzağı) (SAT) | Aşırı oynak | 365 | %47 | %+0,31 | 73 | %49 | %15 | %2,2 | %-2,2 | %-0,03 | hayır |
| Cep pivotu (hacimli yükseliş) | Yatay | 974 | %48 | %+0,11 | 435 | %46 | %6 | %2,1 | %-2,2 | %-0,16 | hayır |
| Pozitif uyumsuzluk (destekte) | Yükselen trend | 85 | %59 | %+0,56 | 26 | %50 | %4 | %2,1 | %-2,4 | %-0,17 | hayır |
| Dirençten ret (SAT) | Düşen trend | 356 | %49 | %+0,12 | 174 | %51 | %3 | %2,3 | %-3,0 | %-0,26 | hayır |
| Boşluk sonrası devam | Yükselen trend, Yatay | 714 | %47 | %+0,06 | 186 | %43 | %22 | %1,8 | %-1,9 | %-0,29 | hayır |
| Negatif uyumsuzluk (dirençte) (SAT) | Düşen trend | 23 | %39 | %+0,08 | 7 | %57 | %0 | %1,9 | %-3,3 | %-0,30 | hayır |
| Sıkışma sonrası kırılım | Yatay | 94 | %51 | %+0,30 | 38 | %42 | %0 | %2,0 | %-2,3 | %-0,49 | hayır |
| Tutunamayan boşluk (SAT) | Aşırı oynak | 156 | %47 | %+0,25 | 58 | %33 | %9 | %2,3 | %-2,9 | %-1,20 | hayır |
| Trendde geri çekilme | yok | 0 | — | — | 0 | — | — | — | — | — | hayır |
| Kısa vadeli aşırı satım dönüşü | yok | 0 | — | — | 0 | — | — | — | — | — | hayır |
| Destekten dönüş | yok | 0 | — | — | 0 | — | — | — | — | — | hayır |
| Başarısız aşağı kırılım (ayı tuzağı) | yok | 0 | — | — | 0 | — | — | — | — | — | hayır |
| Güçlü trendde EMA20 dokunuşu | yok | 0 | — | — | 0 | — | — | — | — | — | hayır |
| TD 9 alış (yorulan düşüş) | yok | 0 | — | — | 0 | — | — | — | — | — | hayır |

Rejimden bağımsız (filtresiz) doğrulama sonucu, kıyas için:

| Kurulum | n | İsabet | Beklenen |
|---|---|---|---|
| Trendde geri çekilme | 704 | %45 | %-0,15 |
| Kısa vadeli aşırı satım dönüşü | 1189 | %44 | %-0,45 |
| Sıkışma sonrası kırılım | 134 | %46 | %+0,13 |
| Destekten dönüş | 679 | %44 | %-0,23 |
| Dirençten ret | 944 | %44 | %-0,43 |
| Başarısız aşağı kırılım (ayı tuzağı) | 1013 | %46 | %-0,00 |
| Başarısız yukarı kırılım (boğa tuzağı) | 1795 | %37 | %-0,36 |
| Boşluk sonrası devam | 251 | %44 | %-0,26 |
| Tutunamayan boşluk | 348 | %43 | %-0,27 |
| Pozitif uyumsuzluk (destekte) | 73 | %55 | %+0,23 |
| Negatif uyumsuzluk (dirençte) | 107 | %51 | %-0,05 |
| Güçlü trendde EMA20 dokunuşu | 80 | %32 | %-0,70 |
| Cep pivotu (hacimli yükseliş) | 1752 | %44 | %-0,28 |
| TD 9 alış (yorulan düşüş) | 222 | %40 | %-0,13 |

## Kurulumlar: Uzun vade (10 gün)

Uygun rejim içinde. İsabet = maliyet sonrası kârla kapanan işlem oranı. Hedef önce = hedefe stoptan önce ulaşma oranı.

| Kurulum | Uygun rejim | Gel. n | Gel. isabet | Gel. beklenen | Doğ. n | Doğ. isabet | Hedef önce | Ort. kazanç | Ort. kayıp | Doğ. beklenen | Kanıtlı |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Pozitif uyumsuzluk (destekte) | Yükselen trend, Yatay, Aşırı oynak | 156 | %58 | %+1,00 | 50 | %50 | %24 | %7,1 | %-4,2 | %+1,44 | **EVET** |
| Sıkışma sonrası kırılım | Yükselen trend, Düşen trend, Yatay | 513 | %55 | %+1,23 | 130 | %56 | %15 | %5,3 | %-5,4 | %+0,62 | **EVET** |
| TD 9 alış (yorulan düşüş) | Düşen trend, Aşırı oynak | 258 | %45 | %+0,46 | 73 | %40 | %41 | %3,7 | %-1,7 | %+0,44 | hayır |
| Cep pivotu (hacimli yükseliş) | Yükselen trend, Düşen trend, Yatay | 5378 | %53 | %+0,81 | 1674 | %49 | %37 | %4,9 | %-4,4 | %+0,22 | **EVET** |
| Destekten dönüş | Yükselen trend, Düşen trend, Yatay, Aşırı oynak | 2010 | %50 | %+0,61 | 661 | %48 | %30 | %4,9 | %-4,3 | %+0,13 | hayır |
| Başarısız aşağı kırılım (ayı tuzağı) | Yükselen trend, Düşen trend, Aşırı oynak | 2217 | %44 | %+0,13 | 683 | %48 | %43 | %3,6 | %-3,1 | %+0,10 | hayır |
| Kısa vadeli aşırı satım dönüşü | Yükselen trend, Yatay, Aşırı oynak | 3655 | %48 | %+0,46 | 1181 | %46 | %33 | %5,5 | %-4,7 | %+0,04 | hayır |
| Trendde geri çekilme | Yükselen trend | 2389 | %49 | %+0,31 | 694 | %47 | %36 | %4,2 | %-3,7 | %+0,02 | hayır |
| Boşluk sonrası devam | Yükselen trend, Düşen trend, Yatay, Aşırı oynak | 926 | %52 | %+0,45 | 249 | %48 | %44 | %3,2 | %-3,1 | %-0,05 | hayır |
| Başarısız yukarı kırılım (boğa tuzağı) (SAT) | Aşırı oynak | 352 | %43 | %+0,14 | 73 | %38 | %22 | %4,8 | %-3,6 | %-0,35 | hayır |
| Güçlü trendde EMA20 dokunuşu | Yükselen trend | 219 | %44 | %+0,05 | 47 | %30 | %34 | %2,0 | %-2,2 | %-0,93 | hayır |
| Dirençten ret (SAT) | yok | 0 | — | — | 0 | — | — | — | — | — | hayır |
| Tutunamayan boşluk (SAT) | yok | 0 | — | — | 0 | — | — | — | — | — | hayır |
| Negatif uyumsuzluk (dirençte) (SAT) | yok | 0 | — | — | 0 | — | — | — | — | — | hayır |

Rejimden bağımsız (filtresiz) doğrulama sonucu, kıyas için:

| Kurulum | n | İsabet | Beklenen |
|---|---|---|---|
| Trendde geri çekilme | 694 | %47 | %+0,02 |
| Kısa vadeli aşırı satım dönüşü | 1181 | %46 | %+0,04 |
| Sıkışma sonrası kırılım | 131 | %56 | %+0,62 |
| Destekten dönüş | 661 | %48 | %+0,13 |
| Dirençten ret | 923 | %38 | %-0,94 |
| Başarısız aşağı kırılım (ayı tuzağı) | 1005 | %48 | %+0,08 |
| Başarısız yukarı kırılım (boğa tuzağı) | 1763 | %33 | %-0,53 |
| Boşluk sonrası devam | 249 | %48 | %-0,05 |
| Tutunamayan boşluk | 344 | %40 | %-0,50 |
| Pozitif uyumsuzluk (destekte) | 73 | %48 | %+0,72 |
| Negatif uyumsuzluk (dirençte) | 106 | %48 | %-0,37 |
| Güçlü trendde EMA20 dokunuşu | 76 | %33 | %-1,07 |
| Cep pivotu (hacimli yükseliş) | 1723 | %49 | %+0,16 |
| TD 9 alış (yorulan düşüş) | 221 | %42 | %+0,10 |

## Rejime göre kırılım (geliştirme, 2 gün, beklenen getiri / işlem sayısı)

| Kurulum | Yükselen trend | Düşen trend | Yatay | Aşırı oynak |
|---|---|---|---|---|
| Trendde geri çekilme | %-0,30 (2420) | — (0) | — (0) | — (0) |
| Kısa vadeli aşırı satım dönüşü | %-0,28 (3053) | — (0) | %-0,37 (188) | %-0,00 (573) |
| Sıkışma sonrası kırılım | %-0,17 (348) | %-0,38 (75) | %+0,30 (94) | %-1,78 (3) |
| Destekten dönüş | %-0,25 (1171) | %-0,16 (346) | %-0,06 (308) | %-0,29 (214) |
| Dirençten ret | %-0,50 (1630) | %+0,12 (356) | %-0,44 (347) | %-0,86 (365) |
| Başarısız aşağı kırılım (ayı tuzağı) | %-0,44 (1118) | %-0,18 (555) | %-0,34 (495) | %-0,43 (586) |
| Başarısız yukarı kırılım (boğa tuzağı) | %-0,37 (3462) | %-0,52 (539) | %-0,51 (885) | %+0,31 (365) |
| Boşluk sonrası devam | %+0,04 (550) | %-0,07 (115) | %+0,13 (164) | %-0,03 (104) |
| Tutunamayan boşluk | %-0,50 (509) | %-0,11 (156) | %-0,26 (127) | %+0,25 (156) |
| Pozitif uyumsuzluk (destekte) | %+0,56 (85) | %-0,11 (61) | %-0,69 (37) | %-1,29 (35) |
| Negatif uyumsuzluk (dirençte) | %-0,05 (261) | %+0,08 (23) | %-0,13 (53) | %-0,01 (48) |
| Güçlü trendde EMA20 dokunuşu | %-0,49 (222) | %+0,56 (12) | %-1,08 (42) | %-2,89 (61) |
| Cep pivotu (hacimli yükseliş) | %-0,06 (3907) | %-0,17 (532) | %+0,11 (974) | %-0,84 (308) |
| TD 9 alış (yorulan düşüş) | %-0,65 (232) | %-0,11 (130) | %-0,48 (119) | %-0,41 (139) |

## Güven puanı: kısa vade (2 gün)

Bu vadede kanıtlı kurulum olmadığı için güven puanı hesaplanmadı.

## Güven puanı: uzun vade (10 gün)

Güven = yarısı 6 bağımsız işaretin uyumu (rejim, haftalık yön, seviye, hacim, endeks, göreceli güç), yarısı kurulumun geliştirme dönemindeki isabeti. Eşik, geliştirme döneminde sinyallerin en az %15'ini tutarak beklenen getiriyi en yüksek yapan değer.

| Güven ≥ | Gel. n | Gel. isabet | Gel. beklenen | Doğ. n | Doğ. isabet | Doğ. beklenen |
|---|---|---|---|---|---|---|
| 30 | 6439 | %53 | %+0,79 | 1927 | %49 | %+0,22 |
| 35 | 6439 | %53 | %+0,79 | 1927 | %49 | %+0,22 |
| 40 | 6406 | %53 | %+0,80 | 1924 | %49 | %+0,22 |
| 45 | 6372 | %53 | %+0,80 | 1914 | %49 | %+0,20 |
| 50 | 6169 | %53 | %+0,83 | 1860 | %50 | %+0,27 |
| 55 | 5243 | %53 | %+0,86 | 1556 | %50 | %+0,28 |
| 60 | 5176 | %53 | %+0,84 | 1532 | %50 | %+0,25 |
| 65 | 3007 | %53 | %+0,85 | 815 | %50 | %+0,34 |
| 70 | 2968 | %53 | %+0,85 | 810 | %50 | %+0,35 |
| 75 | 600 | %47 | %+0,21 | 169 | %50 | %+0,25 |
| 80 | 57 | %54 | %+1,26 | 14 | %64 | %+1,39 |

Doğrulamada tüm kanıtlı sinyaller: 1927 işlem, isabet %49, beklenen %+0,22. Güven ≥ 55: 1556 işlem, isabet %50, beklenen %+0,28.

İşaret sayısına göre (doğrulama):

| Aynı yönde işaret | n | İsabet | Beklenen |
|---|---|---|---|
| 1 | 13 | %54 | %+2,16 |
| 2 | 85 | %35 | %-1,04 |
| 3 | 322 | %49 | %+0,31 |
| 4 | 697 | %50 | %+0,14 |
| 5 | 643 | %50 | %+0,38 |
| 6 | 167 | %50 | %+0,22 |

### Filtrelerin etkisi: uzun vade (10 gün), kanıtlı AL sinyalleri

**Geliştirme:**

| Durum | n | İsabet | Beklenen |
|---|---|---|---|
| Haftalık yön aşağı | 534 | %54 | %+0,73 |
| Haftalık yön aşağı değil | 5881 | %53 | %+0,78 |
| Endeks düşen/aşırı oynak | 910 | %48 | %+0,21 |
| Endeks diğer | 5530 | %54 | %+0,89 |
| 60 dk onaylı (VWAP üstü kapanış) | 0 | — | — |
| 60 dk onaysız | 0 | — | — |

**Doğrulama:**

| Durum | n | İsabet | Beklenen |
|---|---|---|---|
| Haftalık yön aşağı | 252 | %51 | %+0,52 |
| Haftalık yön aşağı değil | 1675 | %49 | %+0,17 |
| Endeks düşen/aşırı oynak | 158 | %47 | %+0,49 |
| Endeks diğer | 1769 | %49 | %+0,19 |
| 60 dk onaylı (VWAP üstü kapanış) | 1444 | %50 | %+0,31 |
| 60 dk onaysız | 426 | %44 | %-0,34 |

60 dakikalık veri sadece son ~2 yıl için var; o satırlar sadece bu dönemi kapsar.

### Sonuç: uzun vade (10 gün)

- Güven eşiği doğrulamada isabeti belirgin artırmıyor (0,8 puan). Beklenen getiri %+0,22 → %+0,28. PLAN.md'deki "belirgin şekilde yüksek" ölçütü **sağlanmadı**. Elle ağırlıklandırılmış güven yerine Aşama 3'te kalibre edilmiş olasılık kullanılmalı.
- 60 dakikalık onay (günü VWAP üstünde kapatma): onaylı 1444 işlem beklenen %+0,31, onaysız 426 işlem %-0,34. Onay faydalı görünüyor: AL sinyalinde kapı olarak kullanılacak (son sınavda ayrıca doğrulanacak).

## Göstergelerin tek başına öngörü gücü (geliştirme, 5 dilim)

Her gösterge 5 eşit dilime ayrıldı; her dilim için ertesi gün açılışta alıp 2 ve 20 gün sonra satmanın maliyet sonrası ortalaması.

| Gösterge | 1. dilim (düşük) | 2 | 3 | 4 | 5. dilim (yüksek) |
|---|---|---|---|---|---|
| RSI2 | %-0,15 / %+2,5 | %-0,19 / %+2,8 | %-0,19 / %+3,0 | %-0,10 / %+3,3 | %-0,08 / %+4,1 |
| RSI | %-0,14 / %+2,6 | %-0,27 / %+1,9 | %-0,16 / %+2,6 | %-0,14 / %+3,4 | %+0,00 / %+5,2 |
| EMA20_UZAK | %-0,16 / %+2,5 | %-0,23 / %+2,1 | %-0,20 / %+2,5 | %-0,11 / %+3,7 | %-0,01 / %+4,9 |
| ADX | %-0,35 / %+1,6 | %-0,20 / %+2,6 | %-0,07 / %+3,1 | %-0,08 / %+3,5 | %-0,01 / %+5,0 |
| HACIM_ORAN | %-0,11 / %+3,3 | %-0,14 / %+2,7 | %-0,10 / %+3,0 | %-0,14 / %+3,1 | %-0,23 / %+3,5 |
| RS20 | %-0,13 / %+3,3 | %-0,17 / %+2,8 | %-0,14 / %+2,7 | %-0,14 / %+2,6 | %-0,14 / %+4,2 |
| RS126 | %-0,14 / %+3,3 | %-0,27 / %+1,3 | %-0,13 / %+2,8 | %-0,12 / %+3,5 | %-0,09 / %+4,4 |
| EGIM200 | %-0,25 / %+1,7 | %-0,21 / %+1,9 | %-0,17 / %+2,1 | %-0,07 / %+4,3 | %-0,04 / %+5,3 |
| ZIRVE52_UZAK | %-0,08 / %+3,5 | %-0,21 / %+2,7 | %-0,24 / %+2,9 | %-0,10 / %+3,1 | %-0,11 / %+3,1 |
| MOM_12_1 | %-0,26 / %+1,8 | %-0,23 / %+1,2 | %-0,19 / %+2,2 | %-0,03 / %+4,7 | %-0,02 / %+5,5 |
| ATR_SIRA | %-0,22 / %+2,7 | %-0,09 / %+3,8 | %-0,19 / %+3,1 | %-0,09 / %+3,1 | %-0,15 / %+2,6 |

Haftalık yön:

| Haftalık yön | Gün | 2 gün | 20 gün |
|---|---|---|---|
| -1 | 9094 | %-0,20 | %+2,1 |
| 0 | 21162 | %-0,15 | %+3,0 |
| 1 | 27850 | %-0,13 | %+3,4 |

Rejim:

| Rejim | Gün | 2 gün | 20 gün |
|---|---|---|---|
| Yükselen trend | 32294 | %-0,14 | %+3,4 |
| Düşen trend | 8903 | %-0,28 | %+1,2 |
| Yatay | 9349 | %-0,03 | %+4,2 |
| Aşırı oynak | 7405 | %-0,16 | %+2,6 |

## Karşılaştırma ölçütleri

| Dönem | Her gün al, 2 gün | Rastgele, 2 gün | Her gün al, 10 gün | Rastgele, 10 gün |
|---|---|---|---|---|
| gelistirme | %-0,16 | %-0,18 | %+1,29 | %+0,54 |
| dogrulama | %-0,27 | %-0,26 | %+0,53 | %+0,16 |

Yatırım tavsiyesi değildir. Geçmiş sonuçlar geleceği garanti etmez.
