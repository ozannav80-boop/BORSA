# Rapor 11: Kurumsal rapordaki iki hipotezin ölçümü

Üretim: 12.12.2026 · `python -m olcum.hipotez_testi` · evren: 31 BIST ve 10 ABD hissesi, 2018 – bugün.

Kural: olay t günü kapanışında bilinir, t+1 açılışında alınır, vade sonunda kapanıştan satılır; maliyet sonrası (gidiş-dönüş %0,30). **Taban**: aynı dönemde herhangi bir günde aynı şekilde alıp tutmak. **Endekse göre**: aynı penceredeki XU100 / S&P 500 getirisi düşülmüş hâli. Geçme şartları ölçümden önce PLAN.md Aşama 7 madde 11'e yazıldı. Fikirler Aralık 2026 THYAO verisinden doğduğu için son 12 ay da şarttır.

## H1 · Sıkışma sonrası güçlü kırılım (10 gün)

Olay: 5 gün önce Bollinger genişliği 120 günün en dar %15'inde; bugün kapanış önceki 20 günün tepesinin üstünde, gün yükseğine yakın (≥ %99,5) ve hacim 20 günlük ortalamanın ≥ 1,5 katı. Kontrol: aynı hacimli 20 gün tepesi kırılımı, sıkışma ve gün yükseğinde kapanış şartı olmadan.

| Dönem | n | Olay sonrası | Taban | Endekse göre | Endekse göre %90 aralık | Kârda biten | Kontrol: n · getiri · endekse göre | 5 günde seviye altına dönüş (olay / kontrol) |
|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 139 (40 hisse) | %+2,32 | %+1,29 | %+0,37 | %-0,88 … %+1,62 | %59 | 2000 · %+2,24 · %-0,06 | %33 / %42 |
| Doğrulama (2024 – 10.12.2025) | 42 (26 hisse) | %-1,66 | %+0,54 | %-1,03 | %-2,88 … %+0,84 | %45 | 466 · %+0,29 · %-0,59 | %33 / %38 |
| Son 12 ay | 15 (13 hisse) | %+1,01 | %-0,38 | %+0,08 | %-3,34 … %+2,94 | %60 | 196 · %+0,04 · %-1,78 | %60 / %49 |

Vadeye göre (olay sonrası getiri / endekse göre):

| Dönem | 5 gün | 10 gün | 20 gün |
|---|---|---|---|
| Geliştirme (2018–2023) | %+1,09 / %-0,04 | %+2,32 / %+0,37 | %+4,23 / %-0,05 |
| Doğrulama (2024 – 10.12.2025) | %-0,08 / %-1,04 | %-1,66 / %-1,03 | %-1,12 / %-1,15 |
| Son 12 ay | %-1,34 / %-1,72 | %+1,01 / %+0,08 | %+1,83 / %-0,82 |

Şart (a) getiri: **tutmadı** · şart (b) daha az geri dönüş: **tuttu** → H1 **GEÇMEDİ**.

## H2 · Düşen endekste göreli güç (20 gün)

Olay: hissenin 63 günlük getirisi endeksinkinden en az 25 puan fazla ve endeks 200 günlük ortalamasının altında; durumun ilk günü. Kıyas: endeks 200 günlük ortalamanın altındayken bütün hisse-günlerin endekse göre getirisi.

| Dönem | n | Olay sonrası | Endekse göre | Kıyas (endeks düşükken) | Endekse göre %90 aralık | Kârda biten | Yükselen endekste aynı giriş: n · endekse göre |
|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 141 (32 hisse) | %+3,51 | %+0,31 | %+0,37 | %-1,10 … %+1,80 | %60 | 507 · %+1,53 (kıyas %+0,66) |
| Doğrulama (2024 – 10.12.2025) | 28 (9 hisse) | %+6,53 | %+1,20 | %-0,13 | %-2,21 … %+5,01 | %68 | 130 · %-1,30 (kıyas %-0,20) |
| Son 12 ay | 14 (9 hisse) | %-7,60 | %-1,77 | %-0,12 | %-4,79 … %+0,80 | %14 | 65 · %-0,67 (kıyas %-0,48) |

H2 **GEÇMEDİ**.

## Sonuç

Geçen hipotez kurumsal raporda 'testte tuttu' etiketiyle gösterilir; geçmeyen 'ölçüldü, tutmadı' diye yazılır. Hiçbiri motor.karar()'ı değiştirmez.

Not: evren bugün BIST30'da olan hisselerden oluşur (hayatta kalma yanlılığı). Aynı haftadaki olaylar birbirine bağlı olduğu için aralıklar haftaya göre kümelenmiş bootstrap ile hesaplandı. Yatırım tavsiyesi değildir.
