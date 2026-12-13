# Rapor 26: Grafik okuması v3 (kırılım ve sert mum filtresi, güçlü destek), geçmiş veride

Üretim: 13.12.2026 · `python -m olcum.grafik_okuma_v3_testi` · evren: 31 BIST ve 10 ABD hissesi, 2018 – bugün · okuma günü 90.051; v3 alım 3.908, kırılım 36.607, sert satış mumu 4.185 gün.

Kural: okuma her gün yalnızca o günün kapanışına kadarki veriyle (`ozet.grafik_okuma_v3`). v2 seviyelerine yuvarlak sayılar eklendi; alım yeri ilk **güçlü** bölge (puan ≥ 6); son 3 günde ilk destek kapanışla kırıldıysa ve geri alınmadıysa ya da bugün / dün sert satış mumu varsa alım yok; alım için onay (üç şarttan ikisi) ve risk/ödül ≥ 1,5. Ertesi gün açılışta alındı; zarar kes / satış yeri / en geç 10 gün; maliyet gidiş-dönüş %0,30. v1 ve v2 rakamları RAPOR_24 / RAPOR_25 JSON'larından (aynı evren, dönem ve kurallar). Şartlar ölçümden önce PLAN.md madde 27'ye yazıldı (commit fb1ee5e). Aralıklar haftaya göre kümelenmiş bootstrap (%90).

## v3: güçlü destekte + onay + risk/ödül ≥ 1,5, kırılım ve sert mum yok (olay)

| Dönem | İşlem (hisse) | Ortalama getiri | Endekse göre | Endekse göre %90 aralık | Satış yerine zarar kesten önce | Satış yeri / zarar kes / süre |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 2480 (40) | %+0,35 | %-0,30 | %-0,45 … %-0,15 | %46 | %40 / %46 / %14 |
| Doğrulama (2024 – 10.12.2025) | 978 (41) | %+0,09 | %-0,29 | %-0,54 … %-0,04 | %44 | %38 / %48 / %14 |
| Son 12 ay | 412 (41) | %-0,72 | %-1,03 | %-1,46 … %-0,61 | %37 | %33 / %56 / %11 |

## v3: aynı, risk/ödül şartı yok (kontrol)

| Dönem | İşlem (hisse) | Ortalama getiri | Endekse göre | Endekse göre %90 aralık | Satış yerine zarar kesten önce | Satış yeri / zarar kes / süre |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 3958 (40) | %+0,23 | %-0,39 | %-0,51 … %-0,28 | %50 | %44 / %45 / %11 |
| Doğrulama (2024 – 10.12.2025) | 1655 (41) | %-0,03 | %-0,31 | %-0,52 … %-0,11 | %48 | %43 / %47 / %10 |
| Son 12 ay | 707 (41) | %-0,45 | %-0,73 | %-1,11 … %-0,36 | %44 | %41 / %52 / %7 |

## v3: güçlü alım yeri ve satış yeri olan bütün günler (taban, rastgele gün)

| Dönem | İşlem (hisse) | Ortalama getiri | Endekse göre | Endekse göre %90 aralık | Satış yerine zarar kesten önce | Satış yeri / zarar kes / süre |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 47185 (40) | %+0,32 | %-0,26 | %-0,33 … %-0,20 | %56 | %44 / %35 / %21 |
| Doğrulama (2024 – 10.12.2025) | 16724 (41) | %-0,02 | %-0,37 | %-0,47 … %-0,28 | %53 | %43 / %39 / %18 |
| Son 12 ay | 8217 (41) | %-0,63 | %-0,55 | %-0,77 … %-0,33 | %46 | %38 / %45 / %17 |

## Olay, yalnızca trend alımı (bilgi)

| Dönem | İşlem (hisse) | Ortalama getiri | Endekse göre | Endekse göre %90 aralık | Satış yerine zarar kesten önce | Satış yeri / zarar kes / süre |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 1381 (40) | %+0,35 | %-0,26 | %-0,48 … %-0,04 | %45 | %37 / %45 / %17 |
| Doğrulama (2024 – 10.12.2025) | 453 (41) | %+0,14 | %-0,23 | %-0,59 … %+0,13 | %42 | %36 / %49 / %15 |
| Son 12 ay | 239 (37) | %-0,73 | %-1,24 | %-1,68 … %-0,79 | %36 | %31 / %56 / %12 |

## Olay, yalnızca tepki alımı (bilgi)

| Dönem | İşlem (hisse) | Ortalama getiri | Endekse göre | Endekse göre %90 aralık | Satış yerine zarar kesten önce | Satış yeri / zarar kes / süre |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 1099 (40) | %+0,36 | %-0,35 | %-0,57 … %-0,12 | %48 | %43 / %46 / %11 |
| Doğrulama (2024 – 10.12.2025) | 525 (40) | %+0,05 | %-0,33 | %-0,69 … %+0,01 | %46 | %39 / %47 / %14 |
| Son 12 ay | 173 (31) | %-0,70 | %-0,74 | %-1,40 … %-0,13 | %39 | %35 / %55 / %9 |

## Karşılaştırma: endekse göre, işlem başı

| Dönem | v3 olay | Rastgele gün (taban) | v1 | v2 |
|---|---|---|---|---|
| Geliştirme (2018–2023) | %-0,30 | %-0,26 | %-0,41 | %-0,32 |
| Doğrulama (2024 – 10.12.2025) | %-0,29 | %-0,37 | %-0,40 | %-0,40 |
| Son 12 ay | %-1,03 | %-0,55 | %-0,70 | %-0,62 |

## Bilgi: uyarı günlerinden sonra 10 gün (t+1 açılış → t+10 kapanış, endekse göre, maliyetsiz)

| Dönem | Bütün günler: n · endekse göre | Kırılım günleri | Sert satış mumu günleri |
|---|---|---|---|
| Geliştirme (2018–2023) | 58780 · %+0,32 | 23113 · %+0,30 | 2718 · %+0,51 |
| Doğrulama (2024 – 10.12.2025) | 19876 · %-0,03 | 8206 · %-0,11 | 875 · %-0,05 |
| Son 12 ay | 9922 · %-0,13 | 4518 · %+0,07 | 502 · %+0,23 |

## Sonuç

Şart (üç dönemde de n yeterli, ortalama > 0, endekse göre > 0, rastgele günden, v1'den ve v2'den iyi): **GEÇMEDİ**.

Ortalama getiri (maliyet sonrası): Geliştirme (2018–2023) %+0,35 · Doğrulama (2024 – 10.12.2025) %+0,09 · Son 12 ay %-0,72. %0,2 maliyetle: %+0,45 · %+0,19 · %-0,62.

Geçmezse kart v3'ü yalnızca harita olarak gösterir ("alım düşünülebilir" denmez); kırılım ve sert mum uyarıları alım demediği için gösterilir. Canlı karne v1'i ölçmeye devam eder. motor.karar() değişmez. Ters bulgu kural yapılmaz.

Not: grafik okuması üçüncü kez ölçüldü (RAPOR_24, 25, 26). v3 kullanıcının tek bir vakasından (TUPRS 11.12.2026) doğdu; son 12 ay bu yüzden şarttır. Evren bugün BIST30'da olan hisseler (hayatta kalma yanlılığı). Yatırım tavsiyesi değildir.
