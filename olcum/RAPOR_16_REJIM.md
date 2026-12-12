# RAPOR_16: Rejime göre bölünmüş ölçüm

Üretim: 12.12.2026 · 31 BIST ve 10 ABD hissesi. Şartlar ölçümden önce yazıldı (PLAN.md Aşama 7 madde 16, commit a5ab654).
Olay t kapanışında bilinir, t+1 açılışta alınır, t+10 kapanışta satılır; gidiş-dönüş %0,30 maliyet; endekse göre fazla getiri. Rejim olay günü kapanışında, yalnızca o güne kadarki veriyle belirlenir.

## Aşağı kırılım sonrası geri test (uyarı, beklenen yön: aşağı)

Bölünmemiş toplam (trader ölçümüyle aynı olmalı): −%0,34 (n 778) / −%0,91 (n 307) / −%0,55 (n 149)

### Hisse rejimi (kurumsal rapor)

| Grup | Geliştirme (2018–2023) | Doğrulama (2024 – 10.12.2025) | Son 12 ay | Sonuç |
|---|---|---|---|---|
| Trend | +%0,27 (n 160; diğer −%0,50) | −%0,13 (n 71; diğer −%1,14) | −%0,80 (n 45; diğer −%0,44) | fark gösterilemedi · BH hayır |
| Dar bant | −%0,32 (n 251; diğer −%0,35) | −%0,49 (n 98; diğer −%1,10) | −%0,60 (n 45; diğer −%0,52) | fark gösterilemedi · BH hayır |
| Yatay / geçiş | −%0,89 (n 241; diğer −%0,10) | −%1,64 (n 119; diğer −%0,44) | +%0,14 (n 49; diğer −%0,88) | fark gösterilemedi · BH evet |
| Yüksek volatilite | −%0,11 (n 126; diğer −%0,39) | −%1,35 (n 19; diğer −%0,88) | −%2,51 (n 10; diğer −%0,41) | fark gösterilemedi · BH evet |

### Piyasa rejimi (endeks SMA50 / SMA200)

| Grup | Geliştirme (2018–2023) | Doğrulama (2024 – 10.12.2025) | Son 12 ay | Sonuç |
|---|---|---|---|---|
| Piyasa yükselişte | −%0,44 (n 308; diğer −%0,27) | −%1,55 (n 147; diğer −%0,31) | −%0,55 (n 75; diğer −%0,55) | daha güçlü · BH evet |
| Piyasa düşüşte | +%0,41 (n 212; diğer −%0,63) | −%0,75 (n 76; diğer −%0,96) | −%0,45 (n 37; diğer −%0,58) | fark gösterilemedi · BH hayır |
| Piyasa karışık | −%0,84 (n 258; diğer −%0,09) | +%0,09 (n 84; diğer −%1,28) | −%0,64 (n 37; diğer −%0,51) | fark gösterilemedi · BH hayır |

## Başarısız yukarı kırılım (uyarı, beklenen yön: aşağı)

Bölünmemiş toplam (trader ölçümüyle aynı olmalı): −%0,07 (n 1203) / −%0,10 (n 436) / −%0,23 (n 208)

### Hisse rejimi (kurumsal rapor)

| Grup | Geliştirme (2018–2023) | Doğrulama (2024 – 10.12.2025) | Son 12 ay | Sonuç |
|---|---|---|---|---|
| Trend | +%0,01 (n 295; diğer −%0,10) | +%0,88 (n 114; diğer −%0,44) | −%0,89 (n 53; diğer −%0,01) | fark gösterilemedi · BH hayır |
| Dar bant | −%0,10 (n 452; diğer −%0,06) | −%0,46 (n 172; diğer +%0,14) | +%0,15 (n 80; diğer −%0,48) | fark gösterilemedi · BH hayır |
| Yatay / geçiş | +%0,04 (n 336; diğer −%0,12) | −%0,12 (n 141; diğer −%0,09) | +%0,79 (n 63; diğer −%0,68) | fark gösterilemedi · BH hayır |
| Yüksek volatilite | −%0,50 (n 120; diğer −%0,03) | −%5,14 (n 9; diğer +%0,01) | −%5,29 (n 12; diğer +%0,08) | yetersiz örnek · BH evet |

### Piyasa rejimi (endeks SMA50 / SMA200)

| Grup | Geliştirme (2018–2023) | Doğrulama (2024 – 10.12.2025) | Son 12 ay | Sonuç |
|---|---|---|---|---|
| Piyasa yükselişte | +%0,10 (n 786; diğer −%0,39) | +%0,02 (n 302; diğer −%0,35) | −%0,04 (n 138; diğer −%0,62) | fark gösterilemedi · BH hayır |
| Piyasa düşüşte | +%0,01 (n 176; diğer −%0,09) | +%0,02 (n 47; diğer −%0,11) | +%0,52 (n 19; diğer −%0,31) | bu rejimde tutmuyor · zayıf · BH hayır |
| Piyasa karışık | −%0,69 (n 241; diğer +%0,08) | −%0,55 (n 87; diğer +%0,02) | −%1,04 (n 51; diğer +%0,03) | daha güçlü · zayıf · BH hayır |

## Aylık sıralama, ay sonundaki piyasa rejimine göre (küçük örnek, bilgi amaçlı)

Aylık fazla getiri = maliyet sonrası portföy − XU100. Toplam: +%2,36 (70 ay) / +%1,81 (23 ay) / +%3,13 (11 ay)

| Rejim | Geliştirme (2018–2023) | Doğrulama (2024 – 10.12.2025) | Son 12 ay | Sonuç |
|---|---|---|---|---|
| Piyasa yükselişte | +%3,72 (36 ay; diğer +%0,91) | +%2,04 (13 ay; diğer +%1,51) | +%5,09 (5 ay; diğer +%1,49) | daha iyi |
| Piyasa düşüşte | +%0,64 (14 ay; diğer +%2,78) | +%3,00 (5 ay; diğer +%1,47) | +%4,72 (2 ay; diğer +%2,77) | yetersiz örnek |
| Piyasa karışık | +%1,10 (20 ay; diğer +%2,86) | +%0,01 (5 ay; diğer +%2,31) | −%0,12 (4 ay; diğer +%4,98) | fark gösterilemedi |

## Sonuç

Hiçbir kural değişmez: uyarılar her rejimde gösterilir, sıralama her rejimde aynı uygulanır. 'Daha güçlü' ya da 'tutmuyor' çıkan bir grup panelde ilgili uyarının yanına not olarak yazılır; rejim filtresi ancak ayrı walk-forward ve canlı defterle denenebilir. Ters ya da beklenmeyen bulgu sonradan kurala çevrilmez.

Not: evren bugün BIST30'da olan hisselerden oluşur (hayatta kalma yanlılığı). Yatırım tavsiyesi değildir.
