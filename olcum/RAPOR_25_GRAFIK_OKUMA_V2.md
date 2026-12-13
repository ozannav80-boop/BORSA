# Rapor 25: Grafik okuması v2 (güçlü seviye + tutunma onayı), geçmiş veride

Üretim: 13.12.2026 · `python -m olcum.grafik_okuma_v2_testi` · evren: 31 BIST ve 10 ABD hissesi. 2018 – bugün · okuma günü 90.051; v2 onaylı alım 12.676. v2 alım yerinde 52.344. v1 alım düşünülebilir 11.225 gün.

Kural: her gün okuma yalnızca o günün kapanışına kadarki veriyle yapıldı (`ozet.grafik_okuma_v2`; v1 için `ozet.grafik_okuma`). Ertesi gün açılışta alındı; zarar kes ya da satış yeri önce gelirse oradan, gelmezse 10. işlem günü kapanışından çıkıldı (aynı gün ikisi → zarar kes). Maliyet gidiş-dönüş %0,30. Endekse göre: aynı penceredeki XU100 / S&P 500 düşülmüş. v2 seviyeleri: güç puanıyla elenmiş tepe/dip, ortalamalar, trend çizgisi, haftalık tepe/dip, doğru roldeki Bollinger; satış yeri en az 1 ATR yukarıda; zarar kes gerçek dibin 0,4 ATR altı, en az 1 ATR. Onay: yeşil mum, alt iğne ≥ %40, hacim ≥ 1,2× ortalamadan en az ikisi. Şartlar ölçümden önce PLAN.md madde 26'ya yazıldı (commit 18c9727). Aralıklar haftaya göre kümelenmiş bootstrap (%90).

## v2: alım yerinde + onay (olay)

| Dönem | İşlem (hisse) | Ortalama getiri | Endekse göre | Endekse göre %90 aralık | Satış yerine zarar kesten önce | Satış yeri / zarar kes / süre |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 8078 (40) | %+0,15 | %-0,32 | %-0,42 … %-0,23 | %48 | %42 / %46 / %11 |
| Doğrulama (2024 – 10.12.2025) | 2953 (41) | %-0,07 | %-0,40 | %-0,56 … %-0,25 | %47 | %43 / %47 / %10 |
| Son 12 ay | 1462 (41) | %-0,60 | %-0,62 | %-0,93 … %-0,32 | %43 | %38 / %52 / %10 |

## v2: alım yerinde, onay şartı yok (kontrol)

| Dönem | İşlem (hisse) | Ortalama getiri | Endekse göre | Endekse göre %90 aralık | Satış yerine zarar kesten önce | Satış yeri / zarar kes / süre |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 31278 (40) | %+0,16 | %-0,30 | %-0,37 … %-0,24 | %47 | %41 / %47 / %12 |
| Doğrulama (2024 – 10.12.2025) | 11728 (41) | %-0,06 | %-0,43 | %-0,54 … %-0,33 | %46 | %42 / %48 / %10 |
| Son 12 ay | 6058 (41) | %-0,75 | %-0,57 | %-0,81 … %-0,34 | %39 | %35 / %56 / %9 |

## v2: alım ve satış yeri olan bütün günler (taban, rastgele gün)

| Dönem | İşlem (hisse) | Ortalama getiri | Endekse göre | Endekse göre %90 aralık | Satış yerine zarar kesten önce | Satış yeri / zarar kes / süre |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 50879 (40) | %+0,31 | %-0,28 | %-0,35 … %-0,22 | %52 | %43 / %40 / %17 |
| Doğrulama (2024 – 10.12.2025) | 17710 (41) | %-0,04 | %-0,41 | %-0,51 … %-0,32 | %50 | %43 / %43 / %14 |
| Son 12 ay | 8862 (41) | %-0,79 | %-0,65 | %-0,86 … %-0,44 | %42 | %37 / %50 / %13 |

## v1: "alım düşünülebilir" (RAPOR_24 tanımı)

| Dönem | İşlem (hisse) | Ortalama getiri | Endekse göre | Endekse göre %90 aralık | Satış yerine zarar kesten önce | Satış yeri / zarar kes / süre |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 5811 (40) | %-0,05 | %-0,41 | %-0,50 … %-0,32 | %54 | %53 / %45 / %3 |
| Doğrulama (2024 – 10.12.2025) | 1987 (41) | %-0,19 | %-0,40 | %-0,53 … %-0,26 | %53 | %52 / %46 / %2 |
| Son 12 ay | 846 (41) | %-0,55 | %-0,70 | %-0,89 … %-0,51 | %46 | %45 / %54 / %1 |

## Olay, yalnızca trend alımı (bilgi)

| Dönem | İşlem (hisse) | Ortalama getiri | Endekse göre | Endekse göre %90 aralık | Satış yerine zarar kesten önce | Satış yeri / zarar kes / süre |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 4405 (40) | %+0,10 | %-0,36 | %-0,49 … %-0,24 | %47 | %41 / %46 / %13 |
| Doğrulama (2024 – 10.12.2025) | 1354 (41) | %-0,10 | %-0,45 | %-0,66 … %-0,25 | %45 | %40 / %49 / %11 |
| Son 12 ay | 734 (37) | %-0,50 | %-0,85 | %-1,17 … %-0,49 | %42 | %38 / %51 / %11 |

## Olay, yalnızca tepki alımı (bilgi)

| Dönem | İşlem (hisse) | Ortalama getiri | Endekse göre | Endekse göre %90 aralık | Satış yerine zarar kesten önce | Satış yeri / zarar kes / süre |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 3673 (40) | %+0,21 | %-0,28 | %-0,42 … %-0,14 | %49 | %44 / %47 / %9 |
| Doğrulama (2024 – 10.12.2025) | 1599 (40) | %-0,05 | %-0,35 | %-0,56 … %-0,15 | %49 | %44 / %46 / %10 |
| Son 12 ay | 728 (36) | %-0,70 | %-0,39 | %-0,77 … %-0,06 | %43 | %39 / %52 / %9 |

## Pazara göre (olay)

| Dönem | BIST: n · ortalama · endekse göre | ABD: n · ortalama · endekse göre |
|---|---|---|
| Geliştirme (2018–2023) | 5922 · %+0,24 · %-0,37 | 2156 · %-0,08 · %-0,19 |
| Doğrulama (2024 – 10.12.2025) | 2268 · %-0,10 · %-0,38 | 685 · %+0,03 · %-0,44 |
| Son 12 ay | 1145 · %-0,68 · %-0,69 | 317 · %-0,31 · %-0,36 |

## Sonuç

Şart (üç dönemde de n yeterli, ortalama > 0, endekse göre > 0, rastgele günden ve v1'den iyi): **GEÇMEDİ**.

Dönem dönem endekse göre: Geliştirme (2018–2023): v2 %-0,32, rastgele gün %-0,28, v1 %-0,41 · Doğrulama (2024 – 10.12.2025): v2 %-0,40, rastgele gün %-0,41, v1 %-0,40 · Son 12 ay: v2 %-0,62, rastgele gün %-0,65, v1 %-0,70.

Ortalama getiri (maliyet sonrası): Geliştirme (2018–2023) %+0,15 · Doğrulama (2024 – 10.12.2025) %-0,07 · Son 12 ay %-0,60. %0,2 maliyetle: %+0,25 · %+0,03 · %-0,50.

Geçmezse v2 ekrana geçmez; v1 ve 'geçmişte tutmadı' uyarısı kalır. motor.karar() değişmez. Ters bulgu kural yapılmaz.

Not: evren bugün BIST30'da olan hisselerden oluşur (hayatta kalma yanlılığı). v2 tasarımı 13.12.2026'da güncel grafiklere (SASA, ASELS, GARAN, THYAO, AAPL) bakılarak yapıldı; son 12 ay bu yüzden şarttır. Yatırım tavsiyesi değildir.
