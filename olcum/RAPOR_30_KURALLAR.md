# RAPOR 30 — Aşama 2: aday kurallar H1–H5

Tarih: 2026-12-13 23:05. Ön kayıt: PLAN.md madde 32 (commit `e86a3b8`, ölçümden önce). Evren: tarihsel likit-30 (63 hisse verisi). Maliyet: her yönde %0,15 + girişte ve çıkışta 1 fiyat adımı. Giriş t+1 açılış.
Deneme sayısı (DSR için, `deneme_kaydi.csv`): 147. Son sınav: **açıldı** (tek kez).

Sütunlar: işlem sayısı, isabet (net getirisi > 0 olan işlem oranı), beklenti R, işlem başı net getiri, XU100'e göre fazla getiri, rastgele girişin %95 dilimi ve kuralın o dağılımdaki yüzdeliği, ilk-5'i tutmaya göre, USD bazında net, fazla getiri dizisinin en büyük düşüşü*, en uzun kayıp serisi, q (BH), DSR (yalnız doğrulama).
*En büyük düşüş: işlemlerin XU100'e göre fazla getirileri çıkış sırasıyla TOPLANDIĞINDA (her işleme aynı tutar) zirveden en büyük geri gidiş, yüzde puan toplamı; bir portföyün düşüşü değildir, kurallar arası kıyas içindir.

## Geliştirme 2018–2022

| Kod | Kural | İşlem | İsabet | Beklenti R | Net | XU100'e göre | Rastgele %95 | Yüzdelik | İlk-5'e göre | USD | En büyük düşüş* | Kayıp serisi | q | DSR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| H1 | RSI(2) < 10, SMA200 üstü (ilk-5) | 261 | %61 | -0,07 | %-0,17 | %-0,20 | %+0,25 | %61 | %-0,76 | %-0,46 | %-92 | 6 | — | — |
| H1f | RSI(2) < 10, SMA200 üstü (ilk-5) + rejim filtresi | 99 | %68 | -0,03 | %-0,27 | %-0,22 | %+0,73 | %48 | %-0,83 | %-0,42 | %-59 | 5 | — | — |
| H2 | Sıkışma/NR7 sonrası 20 gün zirve kırılımı (ilk-5) | 75 | %45 | 0,10 | %+1,52 | %-0,35 | %+2,61 | %20 | %-1,14 | %+0,40 | %-71 | 10 | — | — |
| H2f | Sıkışma/NR7 sonrası 20 gün zirve kırılımı (ilk-5) + rejim filtresi | 37 | %38 | -0,15 | %-0,28 | %-0,88 | %+4,33 | %14 | %-2,68 | %-1,41 | %-60 | 6 | — | — |
| H3 | 52 hafta zirvesine %5 yakın + hacim 1,5× | 375 | %44 | 0,21 | %+3,25 | %+0,48 | %+0,28 | %98 | %-1,74 | %+1,20 | %-232 | 15 | — | — |
| H3f | 52 hafta zirvesine %5 yakın + hacim 1,5× + rejim filtresi | 263 | %43 | 0,16 | %+2,89 | %+0,81 | %+0,67 | %97 | %-1,38 | %+1,78 | %-138 | 12 | — | — |
| H5_holy_grail | Holy grail (güçlü trendde EMA20) | 27 | %30 | 0,35 | %+0,40 | %+1,64 | %+2,85 | %84 | %+2,20 | %-0,12 | %-28 | 6 | — | — |
| H5_spring | Wyckoff spring yaklaşığı (20 gün dibi altı dönüş) | 189 | %39 | 0,35 | %+1,58 | %+0,25 | %+1,41 | %46 | %-1,28 | %+0,55 | %-118 | 12 | — | — |
| H5_pocket_pivot | Pocket pivot | 227 | %45 | 0,19 | %+2,07 | %-0,54 | %+1,68 | %4 | %-1,73 | %+0,96 | %-207 | 13 | — | — |
| H5_vcp | VCP yaklaşığı (daralma sonrası hacimli kırılım) | 46 | %41 | 0,55 | %+6,94 | %+2,43 | %+3,48 | %86 | %+0,42 | %+4,66 | %-34 | 5 | — | — |
| H5_td9 | DeMark TD9 alış | 64 | %19 | 0,16 | %-2,12 | %-1,88 | %+1,37 | %2 | %-2,97 | %-2,66 | %-143 | 10 | — | — |
| H5_elder | Elder impulse yeşile dönüş | 290 | %45 | 0,26 | %+2,32 | %+0,04 | %+1,63 | %15 | %-1,87 | %+0,99 | %-191 | 12 | — | — |
| H5_weinstein2 | Weinstein evre 2'ye giriş | 29 | %62 | 0,69 | %+5,59 | %+0,18 | %+4,55 | %38 | %-5,30 | %+3,18 | %-27 | 3 | — | — |
| H5_altin_kesisim | 50/200 altın kesişim | 4 | %50 | -0,18 | %+0,02 | %+0,63 | %+10,19 | %53 | %-0,98 | %+1,94 | %-6 | 1 | — | — |

## Doğrulama 2023–2024

| Kod | Kural | İşlem | İsabet | Beklenti R | Net | XU100'e göre | Rastgele %95 | Yüzdelik | İlk-5'e göre | USD | En büyük düşüş* | Kayıp serisi | q | DSR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| H1 | RSI(2) < 10, SMA200 üstü (ilk-5) | 118 | %61 | 0,05 | %-0,13 | %+0,08 | %+0,12 | %94 | %-0,29 | %-0,50 | %-20 | 4 | 1,00 | 0,00 |
| H1f | RSI(2) < 10, SMA200 üstü (ilk-5) + rejim filtresi | 78 | %58 | 0,05 | %-0,26 | %+0,28 | %+0,28 | %95 | %+0,04 | %-0,67 | %-20 | 3 | 1,00 | 0,00 |
| H2 | Sıkışma/NR7 sonrası 20 gün zirve kırılımı (ilk-5) | 22 | %27 | 0,02 | %+0,79 | %+0,07 | %+2,41 | %63 | %-1,00 | %-1,34 | %-35 | 7 | 1,00 | 0,00 |
| H2f | Sıkışma/NR7 sonrası 20 gün zirve kırılımı (ilk-5) + rejim filtresi | 13 | %31 | 0,09 | %+1,46 | %+0,51 | %+3,82 | %69 | %+0,04 | %-0,60 | %-33 | 4 | 1,00 | 0,00 |
| H3 | 52 hafta zirvesine %5 yakın + hacim 1,5× | 146 | %45 | 0,13 | %+1,22 | %-0,33 | %+0,56 | %64 | %-0,56 | %-0,56 | %-148 | 11 | 1,00 | 0,00 |
| H3f | 52 hafta zirvesine %5 yakın + hacim 1,5× + rejim filtresi | 130 | %42 | 0,04 | %-0,20 | %-0,39 | %+0,86 | %56 | %-0,21 | %-1,65 | %-186 | 12 | 1,00 | 0,00 |
| H5_holy_grail | Holy grail (güçlü trendde EMA20) | 8 | %0 | -0,86 | %-3,72 | %-1,91 | %+1,28 | %6 | %-2,55 | %-3,83 | %-15 | 8 | 1,00 | — |
| H5_spring | Wyckoff spring yaklaşığı (20 gün dibi altı dönüş) | 83 | %30 | 0,04 | %-0,11 | %-1,02 | %+0,89 | %24 | %-1,27 | %-1,70 | %-113 | 8 | 1,00 | 0,00 |
| H5_pocket_pivot | Pocket pivot | 89 | %42 | 0,09 | %+1,97 | %+0,46 | %+1,03 | %83 | %+0,07 | %-0,20 | %-61 | 13 | 1,00 | 0,00 |
| H5_vcp | VCP yaklaşığı (daralma sonrası hacimli kırılım) | 11 | %36 | -0,08 | %-1,94 | %-4,31 | %+3,45 | %4 | %-4,68 | %-4,59 | %-55 | 5 | 1,00 | 0,00 |
| H5_td9 | DeMark TD9 alış | 23 | %13 | -0,64 | %-2,88 | %-1,76 | %+1,37 | %13 | %-1,45 | %-3,47 | %-45 | 16 | 1,00 | 0,00 |
| H5_elder | Elder impulse yeşile dönüş | 132 | %39 | 0,05 | %+0,68 | %-0,57 | %+0,75 | %40 | %-0,67 | %-1,47 | %-112 | 14 | 1,00 | 0,00 |
| H5_weinstein2 | Weinstein evre 2'ye giriş | 16 | %50 | 1,01 | %+9,95 | %+5,61 | %+3,16 | %99 | %+5,45 | %+5,44 | %-20 | 2 | 1,00 | 0,00 |
| H5_altin_kesisim | 50/200 altın kesişim | 0 | — | — | — | — | — | — | — | — | — | — | — | — |

## Son sınav 2025–2026

| Kod | Kural | İşlem | İsabet | Beklenti R | Net | XU100'e göre | Rastgele %95 | Yüzdelik | İlk-5'e göre | USD | En büyük düşüş* | Kayıp serisi | q | DSR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| H1 | RSI(2) < 10, SMA200 üstü (ilk-5) | 94 | %67 | 0,17 | %-0,01 | %-0,27 | %+0,89 | %33 | %-0,84 | %-0,20 | %-54 | 3 | — | — |
| H1f | RSI(2) < 10, SMA200 üstü (ilk-5) + rejim filtresi | 38 | %58 | 0,14 | %+0,40 | %-0,10 | %+1,82 | %42 | %-1,19 | %+0,16 | %-24 | 4 | — | — |
| H2 | Sıkışma/NR7 sonrası 20 gün zirve kırılımı (ilk-5) | 26 | %69 | 0,57 | %+8,03 | %+7,08 | %+5,68 | %99 | %+4,22 | %+6,68 | %-11 | 3 | — | — |
| H2f | Sıkışma/NR7 sonrası 20 gün zirve kırılımı (ilk-5) + rejim filtresi | 19 | %63 | 0,66 | %+9,25 | %+8,06 | %+7,65 | %97 | %+5,68 | %+7,93 | %-15 | 5 | — | — |
| H3 | 52 hafta zirvesine %5 yakın + hacim 1,5× | 112 | %41 | 0,17 | %+1,04 | %+0,78 | %+1,23 | %89 | %-0,62 | %-0,05 | %-89 | 16 | — | — |
| H3f | 52 hafta zirvesine %5 yakın + hacim 1,5× + rejim filtresi | 83 | %45 | 0,24 | %+1,40 | %+1,13 | %+1,27 | %93 | %-0,60 | %+0,42 | %-88 | 11 | — | — |
| H5_holy_grail | Holy grail (güçlü trendde EMA20) | 13 | %31 | -0,19 | %+1,62 | %+2,88 | %+4,49 | %87 | %-0,21 | %+1,10 | %-17 | 5 | — | — |
| H5_spring | Wyckoff spring yaklaşığı (20 gün dibi altı dönüş) | 65 | %25 | 0,02 | %-0,30 | %-0,22 | %+2,60 | %25 | %-1,48 | %-1,02 | %-53 | 14 | — | — |
| H5_pocket_pivot | Pocket pivot | 85 | %42 | 0,29 | %+2,13 | %+2,09 | %+3,02 | %80 | %+0,43 | %+1,13 | %-49 | 10 | — | — |
| H5_vcp | VCP yaklaşığı (daralma sonrası hacimli kırılım) | 19 | %53 | 0,44 | %+2,44 | %+2,59 | %+5,43 | %72 | %-0,28 | %+1,33 | %-36 | 3 | — | — |
| H5_td9 | DeMark TD9 alış | 23 | %26 | 0,12 | %+1,26 | %-0,12 | %+3,55 | %36 | %-1,16 | %+0,69 | %-40 | 7 | — | — |
| H5_elder | Elder impulse yeşile dönüş | 115 | %42 | 0,24 | %+1,95 | %+1,98 | %+2,92 | %82 | %+0,03 | %+0,98 | %-49 | 13 | — | — |
| H5_weinstein2 | Weinstein evre 2'ye giriş | 14 | %29 | -0,01 | %-0,94 | %+1,95 | %+5,20 | %68 | %+0,60 | %-1,72 | %-32 | 5 | — | — |
| H5_altin_kesisim | 50/200 altın kesişim | 2 | %50 | 0,92 | %+2,76 | %+0,23 | %+12,77 | %50 | %-0,46 | %+1,98 | %-1 | 1 | — | — |

## Karar

| Kod | Kural | Karar |
|---|---|---|
| H1 | RSI(2) < 10, SMA200 üstü (ilk-5) | GEÇMEDİ |
| H1f | RSI(2) < 10, SMA200 üstü (ilk-5) + rejim filtresi | GEÇMEDİ |
| H2 | Sıkışma/NR7 sonrası 20 gün zirve kırılımı (ilk-5) | KARAR VERİLEMEZ |
| H2f | Sıkışma/NR7 sonrası 20 gün zirve kırılımı (ilk-5) + rejim filtresi | KARAR VERİLEMEZ |
| H3 | 52 hafta zirvesine %5 yakın + hacim 1,5× | GEÇMEDİ |
| H3f | 52 hafta zirvesine %5 yakın + hacim 1,5× + rejim filtresi | GEÇMEDİ |
| H5_holy_grail | Holy grail (güçlü trendde EMA20) | KARAR VERİLEMEZ |
| H5_spring | Wyckoff spring yaklaşığı (20 gün dibi altı dönüş) | GEÇMEDİ |
| H5_pocket_pivot | Pocket pivot | GEÇMEDİ |
| H5_vcp | VCP yaklaşığı (daralma sonrası hacimli kırılım) | KARAR VERİLEMEZ |
| H5_td9 | DeMark TD9 alış | KARAR VERİLEMEZ |
| H5_elder | Elder impulse yeşile dönüş | GEÇMEDİ |
| H5_weinstein2 | Weinstein evre 2'ye giriş | KARAR VERİLEMEZ |
| H5_altin_kesisim | 50/200 altın kesişim | KARAR VERİLEMEZ |

## H4 rejim filtresi (XU100 dolar bazında 200 gün ortalaması üstü)

| Kural | Dönem | İşlem (filtresiz → filtreli) | Fazla getiri farkı (filtreli − filtresiz) | En büyük düşüş |
|---|---|---|---|---|
| H1 | Geliştirme 2018–2022 | 261 → 99 | %-0,02 | %-92 → %-59 |
| H1 | Doğrulama 2023–2024 | 118 → 78 | %+0,20 | %-20 → %-20 |
| H1 | Son sınav 2025–2026 | 94 → 38 | %+0,17 | %-54 → %-24 |
| H2 | Geliştirme 2018–2022 | 75 → 37 | %-0,53 | %-71 → %-60 |
| H2 | Doğrulama 2023–2024 | 22 → 13 | %+0,44 | %-35 → %-33 |
| H2 | Son sınav 2025–2026 | 26 → 19 | %+0,98 | %-11 → %-15 |
| H3 | Geliştirme 2018–2022 | 375 → 263 | %+0,33 | %-232 → %-138 |
| H3 | Doğrulama 2023–2024 | 146 → 130 | %-0,06 | %-148 → %-186 |
| H3 | Son sınav 2025–2026 | 112 → 83 | %+0,36 | %-89 → %-88 |

H4 faydalı mı (doğrulama ve son sınavda üç kuralın en az ikisinde hem getiri hem düşüş daha iyi): **EVET** (doğrulamada 2/3)

## Kıyas: momentum ilk-5'i tutmak ve XU100

| Evren | Dönem | İlk-5 yıllık (maliyet sonrası) | XU100 yıllık | Aylık fark |
|---|---|---|---|---|
| tarihsel likit-30 | Geliştirme 2018–2022 | %+55,6 | %+33,0 | %+1,08 |
| tarihsel likit-30 | Doğrulama 2023–2024 | %+37,4 | %+40,9 | %-0,00 |
| tarihsel likit-30 | Son sınav 2025–2026 | %+45,6 | %+5,7 | %+2,72 |
| bugünkü 31 (eski, iyimser) | Geliştirme 2018–2022 | %+91,3 | %+33,0 | %+2,99 |
| bugünkü 31 (eski, iyimser) | Doğrulama 2023–2024 | %+35,6 | %+40,9 | %-0,05 |
| bugünkü 31 (eski, iyimser) | Son sınav 2025–2026 | %+47,4 | %+5,7 | %+2,84 |

Not: hayatta kalma yanlılığı tarihsel evrenle azaldı ama sıfırlanmadı (borsadan çıkmış hisseler veride yok): sonuçlar iyimser olabilir. Ters çıkan bulgular kurala çevrilmez.