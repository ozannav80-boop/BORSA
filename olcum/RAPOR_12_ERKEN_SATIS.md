# Rapor 12: Sıralama hissesinde uyarı gelince erken satış

Üretim: 12.12.2026 · `python -m olcum.erken_satis_testi`.

**Soru:** Aylık sıralamadan seçilen hisse, tutulduğu ay içinde kanıtlı iki zayıflık uyarısından birini (aşağı kırılım sonrası geri test, başarısız yukarı kırılım) verirse ertesi gün açılışta satmak sonucu iyileştiriyor mu, en büyük düşüşü azaltıyor mu?

**Kural:** seçim ve giriş RAPOR_5 ile aynı. Uyarı t kapanışında bilinir, t+1 açılışta satılır; satıştan sonra para ay sonuna kadar nakitte, getirisi 0 (temkinli: BIST'te faiz yüksek, bu erken satışın aleyhine). Maliyet pozisyon başına: taşınmayan girişte ve çıkışta tek yön %0,15; erken satılan hisse ertesi ay yeniden seçilirse yeniden giriş maliyeti ödenir. Karşılaştırılan 'tut' portföyü aynı maliyet modeliyle hesaplandı (RAPOR_5'in portföy düzeyindeki maliyet yaklaşımından biraz farklıdır, bu yüzden 'tut' rakamları RAPOR_5 ile birebir aynı değildir).

**Geçme şartı (ölçümden önce PLAN.md Aşama 7 madde 12'ye yazıldı, ayrı commit):** her iki evrende de (1) üç dönemde aylık ortalama fark ≥ 0; (2) geliştirme ve doğrulamada en büyük düşüş daha küçük ve en kötü %5 pozisyon-ay daha iyi; son 12 ayda en büyük düşüş daha kötü değil.

## Sonuç: **GEÇMEDİ**

### BIST30 evreni (RAPOR_5)

Şart 1 (getiri): **tutmadı** · şart 2 (risk, gel./doğ.): **tuttu** · son 12 ayda düşüş: **tuttu**

| Dönem | Ay / pozisyon | Erken satış | Yıllık (tut / erken) | Aylık fark erken − tut (%90 aralık) | En büyük düşüş (tut / erken) | En kötü %5 pozisyon-ay (tut / erken) | Sharpe (tut / erken, bilgi) | Satılanın ay sonuna kadar kalan getirisi · pozitif |
|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 70 / 336 | 187 (%56) | %+83,3 / %+64,5 | %-1,14 (%-2,00 … %-0,34) | %-26,2 / %-18,5 | %-20,6 / %-17,7 | 2,02 / 1,86 | %+1,88 · %55 |
| Doğrulama (2024 – 10.12.2025) | 23 / 115 | 65 (%57) | %+42,3 / %+27,4 | %-1,03 (%-2,07 … %-0,07) | %-19,0 / %-15,1 | %-14,8 / %-11,2 | 1,97 / 1,76 | %+1,72 · %51 |
| Son 12 ay | 11 / 55 | 32 (%58) | %+39,9 / %+61,7 | %+1,09 (%-0,12 … %+2,19) | %-17,9 / %-10,6 | %-19,0 / %-13,9 | 1,07 / 1,99 | %-2,09 · %44 |

Uyarılar ayrı ayrı ve satıştan sonra endekse geçiş (bilgi, şart değil; aylık ortalama fark erken − tut):

| Dönem | Yalnız aşağı geri test (satış) | Yalnız başarısız yukarı kırılım (satış) | İkisi, para endekse geçerse |
|---|---|---|---|
| Geliştirme (2018–2023) | %-0,40 (79) | %-0,76 (134) | %-0,70 |
| Doğrulama (2024 – 10.12.2025) | %-0,39 (29) | %-0,80 (48) | %-0,50 |
| Son 12 ay | %+0,69 (15) | %+0,35 (21) | %-0,62 |

### Geniş evren, her ay en likit 100 (RAPOR_7)

Şart 1 (getiri): **tutmadı** · şart 2 (risk, gel./doğ.): **tuttu** · son 12 ayda düşüş: **tuttu**

| Dönem | Ay / pozisyon | Erken satış | Yıllık (tut / erken) | Aylık fark erken − tut (%90 aralık) | En büyük düşüş (tut / erken) | En kötü %5 pozisyon-ay (tut / erken) | Sharpe (tut / erken, bilgi) | Satılanın ay sonuna kadar kalan getirisi · pozitif |
|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 70 / 317 | 163 (%51) | %+49,9 / %+42,6 | %-0,67 (%-1,61 … %+0,25) | %-52,8 / %-41,7 | %-31,4 / %-25,4 | 1,06 / 1,07 | %+1,47 · %52 |
| Doğrulama (2024 – 10.12.2025) | 23 / 111 | 56 (%50) | %+76,3 / %+61,9 | %-0,84 (%-2,11 … %+0,39) | %-28,2 / %-24,7 | %-38,7 / %-38,1 | 1,52 / 1,31 | %+1,61 · %52 |
| Son 12 ay | 11 / 55 | 22 (%40) | %-25,8 / %-29,7 | %-0,75 (%-2,52 … %+0,83) | %-74,3 / %-72,8 | %-81,2 / %-81,2 | -0,25 / -0,29 | %+1,97 · %50 |

Uyarılar ayrı ayrı ve satıştan sonra endekse geçiş (bilgi, şart değil; aylık ortalama fark erken − tut):

| Dönem | Yalnız aşağı geri test (satış) | Yalnız başarısız yukarı kırılım (satış) | İkisi, para endekse geçerse |
|---|---|---|---|
| Geliştirme (2018–2023) | %-0,20 (75) | %-0,57 (107) | %+0,02 |
| Doğrulama (2024 – 10.12.2025) | %-0,60 (29) | %-0,37 (37) | %-0,42 |
| Son 12 ay | %+0,31 (10) | %-1,17 (16) | %-1,33 |

## Okuma

- 'Satılanın kalan getirisi' pozitifse erken satılan hisse ay sonuna kadar satış fiyatının üstüne çıkmış demektir (erken satış o pozisyonda zarar ettirmiş).
- Uyarılar Aşama 6b'de bu dönemlerde ve BIST30 + ABD evreninde ölçüldü; (A) evreni bu yüzden uyarı için bağımsız değildir. (B) evreni o ölçümde olmayan hisseleri de içerir.
- Geniş evrende kote olmaktan çıkmış hisselerin verisi yok (hayatta kalma yanlılığı azaldı, sıfırlanmadı).

Yatırım tavsiyesi değildir. Geçmiş sonuçlar geleceği garanti etmez.
