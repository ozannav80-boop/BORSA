# RAPOR_19: Sıranın kendisi hisse başına karar olarak kullanılabilir mi?

Üretim: 12.12.2026 15:33 · PLAN.md Aşama 7 madde 19 · ön kayıt commit 48c4de8

**Soru.** Aylık sıralama (RAPOR_5) yalnızca 'ilk 5 portföyü' olarak ölçüldü. Panelin ana ekranı her BIST hissesi için 'sıralamada kaçıncı, hangi grupta' diyecekse, sıranın her seviyede bilgi taşıması gerekir.

**Yöntem.** Her ay sonunda 31 hisse bileşik puana göre sıralanıp altı gruba ayrıldı. Her grubun sonraki ayki eşit ağırlıklı getirisi − XU100 (açılıştan açılışa, maliyetsiz). Spearman: her ay sıra ile sonraki ay getirisi arasındaki sıra korelasyonu; negatif = iyi sıradaki hisse daha çok kazanıyor.

**Geçme şartı (önceden yazıldı):** üç dönemde de ilk grup > 0, ilk grup > son grup ve Spearman ortalaması < 0.

## Sonuç: GEÇTİ (zayıf: bir dönemde fark aralığı sıfırı içeriyor)

Aylık ortalama, XU100'e göre fazla getiri (maliyetsiz):

| Dönem | Ay | Sıra 1–5 | Sıra 6–10 | Sıra 11–15 | Sıra 16–20 | Sıra 21–25 | Sıra 26+ | İlk − son | Spearman |
|---|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 71 | %+2,47 | %+2,10 | %+0,96 | %+1,74 | %-0,09 | %+0,07 | %+2,42 | -0,068 |
| Doğrulama (2024 – 10.12.2025) | 23 | %+1,93 | %+0,04 | %-0,52 | %+0,77 | %-0,59 | %-0,63 | %+2,56 | -0,104 |
| Son 12 ay | 11 | %+3,23 | %-1,00 | %+0,30 | %-0,44 | %+0,75 | %-3,68 | %+6,91 | -0,151 |

%90 aralıklar (aya göre kümelenmiş bootstrap):

| Dönem | İlk − son farkı | Spearman | Spearman'ın negatif olduğu ay oranı |
|---|---|---|---|
| Geliştirme (2018–2023) | %+0,58 … %+4,19 | -0,121 … -0,015 | %58 |
| Doğrulama (2024 – 10.12.2025) | %-0,11 … %+5,18 | -0,199 … -0,006 | %65 |
| Son 12 ay | %+3,90 … %+10,12 | -0,245 … -0,061 | %82 |

## Okuma

- Bu ölçüm maliyetsizdir; portföy kuralının maliyet sonrası sonucu RAPOR_5'tedir.
- Evren bugünün büyük BIST hisseleri: hayatta kalma yanlılığı vardır (RAPOR_7 geniş evren kontrolü).
- Sıra bir aylık görelidir: 'endeksten iyi gitme olasılığı daha yüksek' demektir, 'fiyat yükselecek' demek değildir.
- Yatırım tavsiyesi değildir.
