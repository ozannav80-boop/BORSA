# Rapor 13: Kurumsal rapordaki kalan üç hipotez

Üretim: 12.12.2026 · `python -m olcum.hipotez2_testi` · evren: 31 BIST ve 10 ABD hissesi, 2018 – bugün.

Kural: olay t kapanışında bilinir, t+1 açılışta alınır, 10 gün sonra kapanıştan satılır; maliyet sonrası (gidiş-dönüş %0,30). **Taban**: aynı dönemde herhangi bir günde aynı şekilde alıp tutmak. **Endekse göre**: aynı penceredeki XU100 / S&P 500 getirisi düşülmüş hâli. Geçme şartları ölçümden önce PLAN.md Aşama 7 madde 13'e yazıldı (ayrı commit); son 12 ay da şarttır. Aralıklar haftaya göre kümelenmiş bootstrap (%90).

## H3 · Eşit tepe/dip likiditesinde 'kabul' (10 gün)

Olay: son 250 günde aralarındaki fark ≤ 0,25 ATR olan en az iki teyitli tepenin (dibin) ilk kez aşılıp kapanışın öteye yapılması. Kontrol: tek (eşit olmayan) tepe/dip için aynı olay.

| Dönem / olay | n (hisse) | Olay sonrası | Taban | Endekse göre | Endekse göre %90 aralık | Kârda biten | Kontrol (tek tepe/dip) endekse göre |
|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) · eşit tepe kabulü | 1086 (40) | %+0,91 | %+1,29 | %-0,32 | %-0,67 … %+0,04 | %53 | %+0,31 |
| Geliştirme (2018–2023) · eşit dip kabulü (uyarı) | 845 (40) | %+0,19 | %+1,29 | %-0,53 | %-0,99 … %-0,01 | %50 | %-0,02 |
| Doğrulama (2024 – 10.12.2025) · eşit tepe kabulü | 458 (41) | %-0,06 | %+0,54 | %-0,57 | %-1,14 … %+0,02 | %51 | %-0,32 |
| Doğrulama (2024 – 10.12.2025) · eşit dip kabulü (uyarı) | 494 (40) | %+0,96 | %+0,54 | %-0,48 | %-1,05 … %+0,05 | %54 | %-0,23 |
| Son 12 ay · eşit tepe kabulü | 226 (39) | %-0,34 | %-0,38 | %-0,85 | %-1,56 … %-0,19 | %46 | %-0,63 |
| Son 12 ay · eşit dip kabulü (uyarı) | 232 (38) | %+0,28 | %-0,38 | %+0,64 | %-0,53 … %+1,75 | %50 | %-0,30 |

Tepe kabulü **GEÇMEDİ** · dip kabulü (uyarı) **GEÇMEDİ**.

## H4 · FVG (fiyat boşluğu) dolması (10 gün)

Boğa FVG: bugünün düşüğü iki gün önceki yüksekten en az 0,25 ATR yukarıda. Dolma: sonraki 20 günde fiyatın iki gün önceki yükseğe inmesi; olay dolma günü. Ayı FVG tersi.

| Dönem | Boğa FVG | 5 günde dolan | 10 günde | 20 günde | Ayı FVG | 5 günde dolan | 10 günde | 20 günde |
|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 6323 | %35 | %47 | %58 | 4225 | %48 | %62 | %73 |
| Doğrulama (2024 – 10.12.2025) | 1955 | %36 | %51 | %63 | 1486 | %46 | %59 | %70 |
| Son 12 ay | 894 | %39 | %53 | %66 | 814 | %44 | %56 | %68 |

| Dönem / olay | n (hisse) | Olay sonrası | Taban | Endekse göre | Endekse göre %90 aralık | Kârda biten |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) · boğa FVG doldu | 3253 (41) | %+1,11 | %+1,29 | %-0,01 | %-0,23 … %+0,20 | %53 |
| Geliştirme (2018–2023) · ayı FVG doldu (uyarı) | 2748 (41) | %+1,24 | %+1,29 | %-0,12 | %-0,36 … %+0,12 | %54 |
| Doğrulama (2024 – 10.12.2025) · boğa FVG doldu | 1084 (41) | %+0,70 | %+0,54 | %-0,10 | %-0,42 … %+0,24 | %53 |
| Doğrulama (2024 – 10.12.2025) · ayı FVG doldu (uyarı) | 987 (41) | %+0,42 | %+0,54 | %-0,25 | %-0,61 … %+0,16 | %51 |
| Son 12 ay · boğa FVG doldu | 565 (41) | %-1,13 | %-0,38 | %-0,69 | %-1,31 … %-0,07 | %42 |
| Son 12 ay · ayı FVG doldu (uyarı) | 519 (41) | %-1,17 | %-0,38 | %-0,98 | %-1,64 … %-0,33 | %43 |

Boğa FVG dolması **GEÇMEDİ** · ayı FVG dolması **GEÇTİ**.

## H5 · Kırılımdan sonra geri test girişi ve kovalama (R)

Yukarı bant kırılımında stop = kırılan üst sınır − 1 ATR, hedef = ölçülen hedef, en fazla 20 gün. Kovalama: ertesi gün açılış. Geri test: 10 gün içinde üst sınır + 0,25 ATR'ye limit emir. R = maliyet sonrası kâr / başlangıç riski.

| Dönem | Kırılım | Kovalama: işlem · R · kârda | Geri test: işlem (dolma) · R · kârda | Sinyal başı R (kovalama / geri test) | Aynı olaylarda geri test − kovalama (%90 aralık) |
|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 2056 | 2047 · +0,18 · %55 | 1655 (%80) · +0,16 · %45 | +0,18 / +0,13 | +0,08 (+0,04 … +0,12) |
| Doğrulama (2024 – 10.12.2025) | 762 | 758 · +0,01 · %49 | 629 (%83) · -0,04 · %39 | +0,01 / -0,03 | +0,08 (+0,04 … +0,12) |
| Son 12 ay | 307 | 305 · -0,18 · %40 | 260 (%85) · -0,25 · %30 | -0,17 / -0,21 | +0,06 (-0,01 … +0,13) |

H5 **GEÇMEDİ**.

## Ölçülmeyenler

Wyckoff fazı ve Elliott sayımı: mekanik tanımları serbest parametre çok olduğu için veriye uydurmadan yazılamıyor; kurumsal raporda 'ölçülemez' olarak kalır.

## Sonuç

Geçen hipotez kurumsal raporda 'testte tuttu' etiketiyle, geçmeyen 'ölçüldü, tutmadı' diye yazılır. Hiçbiri motor.karar()'ı değiştirmez.

Not: evren bugün BIST30'da olan hisselerden oluşur (hayatta kalma yanlılığı). Yatırım tavsiyesi değildir.
