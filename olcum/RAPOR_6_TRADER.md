# Rapor 6: Trader analizi olaylarının geçmiş sonuçları

Üretim: 12.12.2026 · `python -m olcum.trader_testi` · evren: 31 BIST ve 10 ABD hissesinde 2018 – 10.12.2025 arasında.

Kural: olay t günü kapanışında bilinir, t+1 açılışında alınır, t+ufuk kapanışında satılır; maliyet sonrası (gidiş-dönüş %0,30). **Taban**: aynı dönemde herhangi bir günde aynı şekilde alıp tutmak. **Endekse göre**: aynı penceredeki XU100 / S&P 500 getirisi düşülmüş hâli. Son 12 ay (11.12.2025 sonrası) kullanılmadı.

Kanıt şartı önceden yazıldı: yukarı olaylarda iki dönemde de tabanı ve endeksi geçmek; aşağı olaylarda (uyarılar) iki dönemde de tabanın ve endeksin altında kalmak; geliştirmede en az 30, doğrulamada en az 10 olay; ana vade 10 gün.

## Özet (10 gün)

| Olay | Beklenen yön | n (gel. / doğ.) | Olay sonrası (gel. / doğ.) | Taban (gel. / doğ.) | Endekse göre (gel. / doğ.) | Doğrulama endekse göre %90 aralık | Kanıtlı | BH (q=%10) |
|---|---|---|---|---|---|---|---|---|
| Yatay bant yukarı kırılımı | yukarı | 2105 / 762 | %+1,40 / %+0,23 | %+1,29 / %+0,54 | %+0,03 / %-0,34 | %-0,71 … %+0,03 | hayır | hayır |
| Hacimli bant yukarı kırılımı | yukarı | 1003 / 319 | %+1,65 / %+0,10 | %+1,29 / %+0,54 | %-0,04 / %-0,64 | %-1,28 … %+0,01 | hayır | hayır |
| Yatay bant aşağı kırılımı | aşağı (uyarı) | 1670 / 625 | %+1,48 / %+0,82 | %+1,29 / %+0,54 | %+0,04 / %-0,61 | %-1,05 … %-0,19 | hayır | hayır |
| Düşüş yapısında yapı değişimi (yukarı) | yukarı | 402 / 158 | %+1,80 / %-0,32 | %+1,29 / %+0,54 | %-0,06 / %-0,75 | %-1,58 … %+0,10 | hayır | hayır |
| Yükseliş yapısında yapı değişimi (aşağı) | aşağı (uyarı) | 432 / 158 | %+1,91 / %+0,50 | %+1,29 / %+0,54 | %-0,14 / %-0,86 | %-1,58 … %-0,15 | hayır | hayır |
| Yükseliş yapısında yeni tepe kırılımı | yukarı | 693 / 201 | %+1,42 / %-0,04 | %+1,29 / %+0,54 | %+0,11 / %-0,62 | %-1,36 … %+0,08 | hayır | hayır |
| Düşüş yapısında yeni dip kırılımı | aşağı (uyarı) | 300 / 144 | %+0,99 / %+1,81 | %+1,29 / %+0,54 | %-0,13 / %-0,31 | %-1,17 … %+0,55 | hayır | hayır |
| Sıkışma sonrası yukarı kırılım | yukarı | 548 / 196 | %+1,17 / %-0,01 | %+1,29 / %+0,54 | %-0,20 / %-0,59 | %-1,34 … %+0,20 | hayır | hayır |
| Sıkışma sonrası aşağı kırılım | aşağı (uyarı) | 385 / 152 | %+0,43 / %+2,33 | %+1,29 / %+0,54 | %-0,50 / %+0,23 | %-0,57 … %+0,97 | hayır | hayır |
| Pozitif RSI uyumsuzluğu | yukarı | 182 / 82 | %+0,51 / %+0,78 | %+1,29 / %+0,54 | %-0,47 / %+0,77 | %-0,48 … %+2,07 | hayır | hayır |
| Negatif RSI uyumsuzluğu | aşağı (uyarı) | 422 / 122 | %+2,16 / %+0,83 | %+1,29 / %+0,54 | %+0,48 / %-0,25 | %-1,23 … %+0,76 | hayır | hayır |
| Başarısız aşağı kırılım (tuzak) | yukarı | 1132 / 401 | %+1,05 / %+0,78 | %+1,29 / %+0,54 | %-0,34 / %-0,30 | %-0,83 … %+0,25 | hayır | hayır |
| Başarısız yukarı kırılım (tuzak) | aşağı (uyarı) | 1203 / 436 | %+0,91 / %+0,32 | %+1,29 / %+0,54 | %-0,07 / %-0,10 | %-0,52 … %+0,34 | **evet** | hayır |
| Yukarı kırılım sonrası geri test | yukarı | 939 / 364 | %+0,96 / %+0,27 | %+1,29 / %+0,54 | %-0,21 / %+0,08 | %-0,48 … %+0,62 | hayır | hayır |
| Aşağı kırılım sonrası geri test | aşağı (uyarı) | 778 / 307 | %+0,94 / %+0,13 | %+1,29 / %+0,54 | %-0,34 / %-0,91 | %-1,48 … %-0,30 | **evet** | evet |
| Son dibin altına iğne, üstünde kapanış | yukarı | 751 / 254 | %+1,05 / %+0,74 | %+1,29 / %+0,54 | %+0,08 / %-0,17 | %-0,79 … %+0,54 | hayır | hayır |
| Son tepenin üstüne iğne, altında kapanış | aşağı (uyarı) | 1070 / 374 | %+1,22 / %+0,46 | %+1,29 / %+0,54 | %+0,08 / %-0,33 | %-0,90 … %+0,21 | hayır | hayır |

## Aşama 6b: tuzak, geri test ve süpürme (10 gün, üç dönem)

Bu olaylar ilk ölçümdeki 'aşağı kırılımdan sonra geri dönüş' bulgusu görüldükten sonra tanımlandı; doğrulama dönemi bu fikir için temiz sayılmaz. Bu yüzden son 12 ayda da (11.12.2025 sonrası) aynı yönde tutmaları şartı ölçümden önce eklendi.

| Olay | Beklenen yön | Geliştirme (2018–2023) | Doğrulama (2024 – 10.12.2025) | Son 12 ay | Son 12 ayda tuttu | Kanıtlı |
|---|---|---|---|---|---|---|
| Başarısız aşağı kırılım (tuzak) | yukarı | n=1132 · %+1,05 (taban %+1,29) · endekse göre %-0,34 | n=401 · %+0,78 (taban %+0,54) · endekse göre %-0,30 | n=239 · %-1,26 (taban %-0,38) · endekse göre %-0,77 | hayır | hayır |
| Başarısız yukarı kırılım (tuzak) | aşağı (uyarı) | n=1203 · %+0,91 (taban %+1,29) · endekse göre %-0,07 | n=436 · %+0,32 (taban %+0,54) · endekse göre %-0,10 | n=208 · %-0,71 (taban %-0,38) · endekse göre %-0,23 | evet | **evet** |
| Yukarı kırılım sonrası geri test | yukarı | n=939 · %+0,96 (taban %+1,29) · endekse göre %-0,21 | n=364 · %+0,27 (taban %+0,54) · endekse göre %+0,08 | n=150 · %-1,32 (taban %-0,38) · endekse göre %-1,10 | hayır | hayır |
| Aşağı kırılım sonrası geri test | aşağı (uyarı) | n=778 · %+0,94 (taban %+1,29) · endekse göre %-0,34 | n=307 · %+0,13 (taban %+0,54) · endekse göre %-0,91 | n=149 · %-0,41 (taban %-0,38) · endekse göre %-0,55 | evet | **evet** |
| Son dibin altına iğne, üstünde kapanış | yukarı | n=751 · %+1,05 (taban %+1,29) · endekse göre %+0,08 | n=254 · %+0,74 (taban %+0,54) · endekse göre %-0,17 | n=143 · %-0,39 (taban %-0,38) · endekse göre %+0,24 | hayır | hayır |
| Son tepenin üstüne iğne, altında kapanış | aşağı (uyarı) | n=1070 · %+1,22 (taban %+1,29) · endekse göre %+0,08 | n=374 · %+0,46 (taban %+0,54) · endekse göre %-0,33 | n=166 · %-0,69 (taban %-0,38) · endekse göre %-0,45 | evet | hayır |

## Vadeye göre (doğrulama)

| Olay | 5 gün | 10 gün | 20 gün |
|---|---|---|---|
| Yatay bant yukarı kırılımı | %+0,03 (taban %+0,06) | %+0,23 (taban %+0,54) | %+1,27 (taban %+1,51) |
| Hacimli bant yukarı kırılımı | %+0,37 (taban %+0,06) | %+0,10 (taban %+0,54) | %+1,26 (taban %+1,51) |
| Yatay bant aşağı kırılımı | %+0,17 (taban %+0,06) | %+0,82 (taban %+0,54) | %+1,43 (taban %+1,51) |
| Düşüş yapısında yapı değişimi (yukarı) | %-0,59 (taban %+0,06) | %-0,32 (taban %+0,54) | %+0,92 (taban %+1,51) |
| Yükseliş yapısında yapı değişimi (aşağı) | %+0,66 (taban %+0,06) | %+0,50 (taban %+0,54) | %+1,24 (taban %+1,51) |
| Yükseliş yapısında yeni tepe kırılımı | %-0,01 (taban %+0,06) | %-0,04 (taban %+0,54) | %+0,83 (taban %+1,51) |
| Düşüş yapısında yeni dip kırılımı | %+1,02 (taban %+0,06) | %+1,81 (taban %+0,54) | %+2,87 (taban %+1,51) |
| Sıkışma sonrası yukarı kırılım | %+0,35 (taban %+0,06) | %-0,01 (taban %+0,54) | %+0,52 (taban %+1,51) |
| Sıkışma sonrası aşağı kırılım | %+0,96 (taban %+0,06) | %+2,33 (taban %+0,54) | %+1,78 (taban %+1,51) |
| Pozitif RSI uyumsuzluğu | %-0,37 (taban %+0,06) | %+0,78 (taban %+0,54) | %+3,00 (taban %+1,51) |
| Negatif RSI uyumsuzluğu | %+1,01 (taban %+0,06) | %+0,83 (taban %+0,54) | %+2,28 (taban %+1,51) |
| Başarısız aşağı kırılım (tuzak) | %+0,48 (taban %+0,06) | %+0,78 (taban %+0,54) | %+3,06 (taban %+1,51) |
| Başarısız yukarı kırılım (tuzak) | %-0,34 (taban %+0,06) | %+0,32 (taban %+0,54) | %+1,24 (taban %+1,51) |
| Yukarı kırılım sonrası geri test | %-0,26 (taban %+0,06) | %+0,27 (taban %+0,54) | %+1,59 (taban %+1,51) |
| Aşağı kırılım sonrası geri test | %+0,14 (taban %+0,06) | %+0,13 (taban %+0,54) | %+0,71 (taban %+1,51) |
| Son dibin altına iğne, üstünde kapanış | %+0,13 (taban %+0,06) | %+0,74 (taban %+0,54) | %+1,77 (taban %+1,51) |
| Son tepenin üstüne iğne, altında kapanış | %-0,41 (taban %+0,06) | %+0,46 (taban %+0,54) | %+1,59 (taban %+1,51) |

## Yatay bant kırılımları: ölçülen hedef ve başarısız kırılım

Ölçülen hedef = kırılım seviyesi ± bant yüksekliği. 'Geri döndü' = ilk 5 gün içinde bir kapanış yeniden bandın içinde.

| Olay | Geliştirme: 20 günde hedefe ulaşma / 5 günde geri dönme | Doğrulama: 20 günde hedefe ulaşma / 5 günde geri dönme |
|---|---|---|
| Yatay bant yukarı kırılımı | %65 / %48 | %60 / %52 |
| Hacimli bant yukarı kırılımı | %71 / %43 | %63 / %42 |
| Yatay bant aşağı kırılımı | %45 / %62 | %46 / %56 |

## Sonuç

Kanıt şartını geçen olaylar: Başarısız yukarı kırılım (tuzak), Aşağı kırılım sonrası geri test. Kanıtlı olmayan olaylar panelde yalnızca tarif olarak gösterilir ve yanında 'tek başına güvenilir bir sinyal sayılmaz' notu yazar. Hiçbiri motor.karar()'ı değiştirmez.

Not: evren bugün BIST30'da olan hisselerden oluşur (hayatta kalma yanlılığı); sonuçlar iyimser olabilir. Yatırım tavsiyesi değildir.
