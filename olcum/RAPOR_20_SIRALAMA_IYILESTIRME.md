# RAPOR_20: Sıralamayı güçlendirme, üç aday

Üretim: 12.12.2026 16:01. Şartlar ölçümden önce yazıldı (PLAN.md Aşama 7 madde 20, commit 7edf7ad).

Adaylar: **20a** 12 aylık momentum yerine piyasadan arındırılmış (artık) momentum; **20b** son 5 iş gününde kanıtlı uyarı (aşağı kırılım sonrası geri test, başarısız yukarı kırılım) görülen hisseyi atlamak; **20c** elde olan hisseyi sırası 10 içinde kaldıkça tutmak. Giriş/çıkış ve maliyet RAPOR_17 ile aynı (gidiş-dönüş %0,30).

**Geçme şartı:** iki evrende ve üç dönemde aylık fark (aday − mevcut, maliyet sonrası) ≥ 0, doğrulamada iki evrende de en büyük düşüş kötü değil.

## BIST30 evreni (RAPOR_5)

| Kural | Dönem | Ay | Aylık ort. (maliyet sonrası) | Sharpe | En büyük düşüş | Aylık fark (%90 aralık) | Aylık devir |
|---|---|---|---|---|---|---|---|
| Mevcut sıralama | Geliştirme (2018–2023) | 70 | %+5,81 | 1,69 | %-26,2 |  | %38 |
|  | Doğrulama (2024 – 10.12.2025) | 23 | %+3,17 | 1,77 | %-19,0 |  |  |
|  | Son 12 ay | 11 | %+3,33 | 1,07 | %-17,9 |  |  |
| 20a Artık momentum | Geliştirme (2018–2023) | 70 | %+5,94 | 1,71 | %-26,0 | %+0,13 (%-0,52 … %+0,80) | %36 |
|  | Doğrulama (2024 – 10.12.2025) | 23 | %+3,50 | 1,85 | %-18,8 | %+0,33 (%-0,24 … %+0,93) |  |
|  | Son 12 ay | 11 | %+3,94 | 1,29 | %-13,4 | %+0,60 (%-0,11 … %+1,30) |  |
| 20b Kanıtlı uyarı filtresi | Geliştirme (2018–2023) | 70 | %+5,51 | 1,65 | %-26,8 | %-0,30 (%-0,76 … %+0,16) | %46 |
|  | Doğrulama (2024 – 10.12.2025) | 23 | %+2,69 | 1,49 | %-18,3 | %-0,48 (%-0,96 … %-0,02) |  |
|  | Son 12 ay | 11 | %+3,55 | 1,35 | %-13,2 | %+0,22 (%-1,30 … %+1,62) |  |
| 20c Tutma tamponu | Geliştirme (2018–2023) | 70 | %+5,83 | 1,68 | %-29,6 | %+0,02 (%-0,72 … %+0,76) | %14 |
|  | Doğrulama (2024 – 10.12.2025) | 23 | %+1,98 | 1,14 | %-21,1 | %-1,19 (%-2,20 … %-0,25) |  |
|  | Son 12 ay | 11 | %+3,22 | 1,07 | %-13,7 | %-0,11 (%-2,22 … %+2,23) |  |

Mevcut kuralla aynı hisseleri seçtiği ay oranı: 20a Artık momentum %39, 20b Kanıtlı uyarı filtresi %47, 20c Tutma tamponu %10

## Geniş evren, her ay en likit 100 (RAPOR_7)

| Kural | Dönem | Ay | Aylık ort. (maliyet sonrası) | Sharpe | En büyük düşüş | Aylık fark (%90 aralık) | Aylık devir |
|---|---|---|---|---|---|---|---|
| Mevcut sıralama | Geliştirme (2018–2023) | 70 | %+4,27 | 1,09 | %-52,8 |  | %57 |
|  | Doğrulama (2024 – 10.12.2025) | 23 | %+5,74 | 1,38 | %-28,2 |  |  |
|  | Son 12 ay | 11 | %+2,28 | 0,27 | %-74,3 |  |  |
| 20a Artık momentum | Geliştirme (2018–2023) | 70 | %+4,58 | 1,26 | %-33,4 | %+0,31 (%-0,74 … %+1,37) | %60 |
|  | Doğrulama (2024 – 10.12.2025) | 23 | %+2,75 | 0,69 | %-33,4 | %-2,99 (%-5,97 … %-0,14) |  |
|  | Son 12 ay | 11 | %+3,61 | 0,45 | %-71,2 | %+1,33 (%-0,82 … %+3,53) |  |
| 20b Kanıtlı uyarı filtresi | Geliştirme (2018–2023) | 70 | %+3,86 | 0,98 | %-60,6 | %-0,40 (%-1,12 … %+0,31) | %63 |
|  | Doğrulama (2024 – 10.12.2025) | 23 | %+5,39 | 1,33 | %-27,6 | %-0,35 (%-1,34 … %+0,47) |  |
|  | Son 12 ay | 11 | %+2,78 | 0,34 | %-71,8 | %+0,50 (%-1,54 … %+2,23) |  |
| 20c Tutma tamponu | Geliştirme (2018–2023) | 70 | %+3,84 | 1,09 | %-44,1 | %-0,42 (%-1,38 … %+0,54) | %38 |
|  | Doğrulama (2024 – 10.12.2025) | 23 | %+4,76 | 1,09 | %-27,6 | %-0,98 (%-3,65 … %+1,31) |  |
|  | Son 12 ay | 11 | %+0,95 | 0,11 | %-78,3 | %-1,33 (%-5,71 … %+2,51) |  |

Mevcut kuralla aynı hisseleri seçtiği ay oranı: 20a Artık momentum %18, 20b Kanıtlı uyarı filtresi %53, 20c Tutma tamponu %31

## Sonuç

- 20a Artık momentum: **GEÇMEDİ** (altı hücrede ortalama fark %-0,05)
- 20b Kanıtlı uyarı filtresi: **GEÇMEDİ** (altı hücrede ortalama fark %-0,14)
- 20c Tutma tamponu: **GEÇMEDİ** (altı hücrede ortalama fark %-0,67)

Hiçbir aday şartı geçmedi; sıralama değişmez.

Üç aday aynı soruda denendi (çoklu deneme); bu yüzden şart altı hücrenin hepsini ister. Evren A bugünün büyük hisseleridir (hayatta kalma yanlılığı); Evren B bunu azaltır ama sıfırlamaz. Yatırım tavsiyesi değildir.
