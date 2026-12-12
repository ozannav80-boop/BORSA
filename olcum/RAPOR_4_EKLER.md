# Aşama 5 Raporu: Ek modüllerin evren genelinde ölçümü

Üretim: 2026-12-12 09:48. Evren: 41 hisse (31 BIST + 10 ABD). Dönemler: geliştirme 2018–2023, doğrulama 2024 – 10.12.2025. Son 12 ay kullanılmadı.

**Neden?** Panelde Aşama 3'ten sonra eklenen işlem planı, dış etkenler ve büyük oyuncu izi kararı etkiliyordu ama hiçbiri evren genelinde ölçülmemişti. Ayrıca Aşama 2 sonuçları yalnızca mutlak getiriyle, tek maliyet varsayımıyla ve aynı günlerde açılan işlemlerin birbirine bağlılığı düzeltilmeden raporlanmıştı.

**Kural:** Bu rapordaki 'kanıtlı' etiketi taşımayan modül panelde kararı değiştiremez, yalnızca bilgi olarak görünür. Sonuç `olcum/sonuclar/ekler.json` dosyasına yazılır.

## Özet

- **İşlem planı (alım bölgesi) kuralı:** kanıtlı değil. Doğrulamada 1178 işlem, işlem başı %+0,31, aynı süre rastgele tutmak %+0,27, endekse göre fazla %-0,17.
- **Dış etkenler (takip testi):** kanıtlı değil. Doğrulamada 614 sert etken haftası, isabet %48, bilgisiz tahmin %51.
- **Büyük oyuncu izi:** Sessiz toplama kanıtlı değil; Hacimli kırılım kanıtlı değil; Mal boşaltma kanıtlı değil; Silkeleme (stop avı) kanıtlı değil.
- **Kısa vade ve maliyet:** gidiş-dönüş %0,10 maliyette doğrulamada pozitif kalan 2 günlük kurulum: Başarısız aşağı kırılım (ayı tuzağı), Sıkışma sonrası kırılım, TD 9 alış (yorulan düşüş), Trendde geri çekilme, Negatif uyumsuzluk (dirençte), Pozitif uyumsuzluk (destekte). Çoklu test düzeltmesinden (BH, %10) geçen kurulum: yok.

## A. Aşama 2 kurulumları, yeniden (doğrulama dönemi, rejim filtresi yok)

Ortalama: maliyet (%0,30) sonrası işlem başı getiri. Aralık: aynı haftada açılan işlemler birlikte yeniden örneklenerek %90 güven aralığı. Endekse göre: işlem getirisinden aynı pencerede endeks getirisi düşülür (SAT için tersi). BH: 28 test birlikte düşünüldüğünde şans eseri olmadığı söylenebilir mi?

| Kurulum | Gün | n | Ortalama | %90 aralık | Endekse göre | %90 aralık | Maliyet %0,1 | Maliyet %0,2 | Maliyet %0,3 | BH |
|---|---|---|---|---|---|---|---|---|---|---|
| Pozitif uyumsuzluk (destekte) | 2 | 73 | %+0,23 | %-0,31 … %+0,84 | %-0,23 | %-0,65 … %+0,24 | %+0,43 | %+0,33 | %+0,23 | hayır |
| Sıkışma sonrası kırılım | 2 | 134 | %+0,13 | %-0,38 … %+0,60 | %-0,41 | %-0,83 … %-0,02 | %+0,33 | %+0,23 | %+0,13 | hayır |
| Başarısız aşağı kırılım (ayı tuzağı) | 2 | 1013 | %-0,00 | %-0,24 … %+0,24 | %-0,56 | %-0,71 … %-0,40 | %+0,20 | %+0,10 | %-0,00 | hayır |
| Negatif uyumsuzluk (dirençte) | 2 | 107 | %-0,05 | %-0,47 … %+0,37 | %-0,25 | %-0,67 … %+0,14 | %+0,15 | %+0,05 | %-0,05 | hayır |
| TD 9 alış (yorulan düşüş) | 2 | 222 | %-0,13 | %-0,43 … %+0,17 | %-0,41 | %-0,66 … %-0,16 | %+0,07 | %-0,03 | %-0,13 | hayır |
| Trendde geri çekilme | 2 | 704 | %-0,15 | %-0,45 … %+0,13 | %-0,46 | %-0,62 … %-0,30 | %+0,05 | %-0,05 | %-0,15 | hayır |
| Destekten dönüş | 2 | 679 | %-0,23 | %-0,49 … %+0,01 | %-0,48 | %-0,67 … %-0,31 | %-0,03 | %-0,13 | %-0,23 | hayır |
| Boşluk sonrası devam | 2 | 251 | %-0,26 | %-0,59 … %+0,06 | %-0,29 | %-0,59 … %-0,02 | %-0,06 | %-0,16 | %-0,26 | hayır |
| Tutunamayan boşluk | 2 | 348 | %-0,27 | %-0,60 … %+0,10 | %+0,05 | %-0,21 … %+0,29 | %-0,07 | %-0,17 | %-0,27 | hayır |
| Cep pivotu (hacimli yükseliş) | 2 | 1752 | %-0,28 | %-0,49 … %-0,06 | %-0,49 | %-0,62 … %-0,37 | %-0,08 | %-0,18 | %-0,28 | hayır |
| Başarısız yukarı kırılım (boğa tuzağı) | 2 | 1795 | %-0,36 | %-0,50 … %-0,20 | %-0,32 | %-0,44 … %-0,20 | %-0,16 | %-0,26 | %-0,36 | hayır |
| Dirençten ret | 2 | 944 | %-0,43 | %-0,69 … %-0,18 | %-0,24 | %-0,41 … %-0,07 | %-0,23 | %-0,33 | %-0,43 | hayır |
| Kısa vadeli aşırı satım dönüşü | 2 | 1189 | %-0,45 | %-0,74 … %-0,15 | %-0,45 | %-0,63 … %-0,28 | %-0,25 | %-0,35 | %-0,45 | hayır |
| Güçlü trendde EMA20 dokunuşu | 2 | 80 | %-0,70 | %-1,27 … %-0,05 | %-0,42 | %-0,87 … %+0,10 | %-0,50 | %-0,60 | %-0,70 | hayır |
| Pozitif uyumsuzluk (destekte) | 10 | 73 | %+0,72 | %-0,62 … %+2,04 | %+0,48 | %-0,61 … %+1,64 | %+0,92 | %+0,82 | %+0,72 | hayır |
| Sıkışma sonrası kırılım | 10 | 131 | %+0,62 | %-0,39 … %+1,64 | %-0,07 | %-0,83 … %+0,75 | %+0,82 | %+0,72 | %+0,62 | hayır |
| Cep pivotu (hacimli yükseliş) | 10 | 1723 | %+0,16 | %-0,30 … %+0,63 | %-0,16 | %-0,36 … %+0,05 | %+0,36 | %+0,26 | %+0,16 | hayır |
| Destekten dönüş | 10 | 661 | %+0,13 | %-0,33 … %+0,56 | %-0,25 | %-0,53 … %+0,03 | %+0,33 | %+0,23 | %+0,13 | hayır |
| TD 9 alış (yorulan düşüş) | 10 | 221 | %+0,10 | %-0,32 … %+0,53 | %-0,18 | %-0,49 … %+0,10 | %+0,30 | %+0,20 | %+0,10 | hayır |
| Başarısız aşağı kırılım (ayı tuzağı) | 10 | 1005 | %+0,08 | %-0,28 … %+0,42 | %-0,53 | %-0,74 … %-0,31 | %+0,28 | %+0,18 | %+0,08 | hayır |
| Kısa vadeli aşırı satım dönüşü | 10 | 1181 | %+0,04 | %-0,59 … %+0,75 | %-0,41 | %-0,67 … %-0,16 | %+0,24 | %+0,14 | %+0,04 | hayır |
| Trendde geri çekilme | 10 | 694 | %+0,02 | %-0,38 … %+0,42 | %-0,42 | %-0,72 … %-0,13 | %+0,22 | %+0,12 | %+0,02 | hayır |
| Boşluk sonrası devam | 10 | 249 | %-0,05 | %-0,57 … %+0,46 | %-0,14 | %-0,47 … %+0,19 | %+0,15 | %+0,05 | %-0,05 | hayır |
| Negatif uyumsuzluk (dirençte) | 10 | 106 | %-0,37 | %-1,30 … %+0,60 | %-0,33 | %-1,15 … %+0,55 | %-0,17 | %-0,27 | %-0,37 | hayır |
| Tutunamayan boşluk | 10 | 344 | %-0,50 | %-0,92 … %-0,05 | %+0,15 | %-0,24 … %+0,52 | %-0,30 | %-0,40 | %-0,50 | hayır |
| Başarısız yukarı kırılım (boğa tuzağı) | 10 | 1763 | %-0,53 | %-0,75 … %-0,30 | %-0,40 | %-0,55 … %-0,23 | %-0,33 | %-0,43 | %-0,53 | hayır |
| Dirençten ret | 10 | 923 | %-0,94 | %-1,49 … %-0,42 | %-0,16 | %-0,46 … %+0,13 | %-0,74 | %-0,84 | %-0,94 | hayır |
| Güçlü trendde EMA20 dokunuşu | 10 | 76 | %-1,07 | %-1,86 … %-0,19 | %-0,41 | %-0,87 … %+0,12 | %-0,87 | %-0,97 | %-1,07 | hayır |

Okuma: aralık sıfırı içeriyorsa sonuç şanstan ayırt edilemez. 'Endekse göre' negatifken mutlak ortalama pozitifse, kazanç kurulumdan değil piyasanın genel yükselişinden gelmiştir.

## B. İşlem planı kuralı (plan.py)

Kural: en yakın güçlü desteğin 0,25 ATR üstüne limit alış, zarar kes desteğin 1 ATR altı, hedef en yakın direnç (ya da 2 × risk). Emir 10 gün geçerli, en çok 40 gün tutulur. Kıyas: aynı dönemde herhangi bir gün alıp kuralın ortalama süresi kadar tutmak.

| Dönem | İşlem | Kârlı | Hedefe ulaşan | Ort. gün | İşlem başı | %90 aralık | Rastgele (aynı süre) | Endekse göre |
|---|---|---|---|---|---|---|---|---|
| Geliştirme | 3648 | %42 | %41 | 7 | %+0,39 | %+0,08 … %+0,70 | %+0,73 | %-0,09 |
| Doğrulama | 1178 | %42 | %41 | 7 | %+0,31 | %-0,08 … %+0,74 | %+0,27 | %-0,17 |

Sonuç: **kanıtlı değil** (şart: iki dönemde de pozitif, rastgeleyi geçiyor ve doğrulamada endekse göre pozitif). Kanıtlı değilse panel planı 'koşullu plan' olarak gösterir, üst etikette AL yazmaz.

## C. Dış etkenler (etkenler.py)

Test: etken bir haftada sert hareket ettiğinde (oynaklığının 1 katından fazla), hisse SONRAKİ hafta geçmiş betanın söylediği yönde gitti mi? Beta her hafta yalnızca önceki 2 yılla hesaplanır. Bilgisiz tahmin: hissenin geçmişteki yükselen hafta oranı. Kanıt şartı: iki dönemde de isabet bilgisiz tahminden en az 2 puan yüksek.

| Dönem | Sert etken haftası | İsabet | Bilgisiz tahmin | Fark |
|---|---|---|---|---|
| Geliştirme | 3805 | %49,2 | %50,5 | -1,3 puan |
| Doğrulama | 614 | %47,7 | %50,8 | -3,1 puan |

Hisse–etken çiftleri (doğrulamada en az 5 örnek; tek tek örnek sayısı küçük, şansla iyi/kötü görünebilir):

| Hisse | Etken | Gel. n | Gel. isabet | Doğ. n | Doğ. isabet | Doğ. bilgisiz |
|---|---|---|---|---|---|---|
| AKBNK | BIST Banka | 72 | %40 | 16 | %56 | %52 |
| AKBNK | BIST 100 | 88 | %50 | 15 | %40 | %51 |
| ALARK | BIST 100 | 88 | %61 | 16 | %56 | %50 |
| ARCLK | Euro/TL | 0 | — | 11 | %45 | %49 |
| ARCLK | BIST 100 | 88 | %58 | 16 | %38 | %50 |
| ASELS | BIST 100 | 87 | %51 | 16 | %56 | %53 |
| ASTOR | BIST 100 | 0 | — | 10 | %30 | %51 |
| BIMAS | BIST 100 | 87 | %53 | 15 | %33 | %51 |
| DOAS | Euro/TL | 20 | %30 | 5 | %80 | %51 |
| DOAS | BIST 100 | 87 | %63 | 16 | %44 | %50 |
| EKGYO | BIST 100 | 83 | %59 | 16 | %56 | %52 |
| ENKAI | BIST 100 | 88 | %53 | 16 | %38 | %52 |
| EREGL | BIST 100 | 88 | %51 | 16 | %69 | %50 |
| EREGL | Dolar/TL | 0 | — | 8 | %75 | %51 |
| FROTO | Euro/TL | 0 | — | 12 | %58 | %50 |
| FROTO | BIST 100 | 88 | %51 | 16 | %31 | %49 |
| GARAN | BIST Banka | 71 | %42 | 16 | %56 | %53 |
| GARAN | BIST 100 | 87 | %49 | 16 | %38 | %52 |
| GUBRF | BIST 100 | 87 | %52 | 16 | %56 | %52 |
| HEKTS | BIST 100 | 86 | %57 | 14 | %36 | %48 |
| ISCTR | BIST Banka | 72 | %46 | 16 | %50 | %53 |
| ISCTR | BIST 100 | 87 | %54 | 16 | %25 | %52 |
| KCHOL | BIST 100 | 88 | %59 | 16 | %31 | %52 |
| KONTR | BIST 100 | 22 | %50 | 16 | %56 | %48 |
| KRDMD | BIST 100 | 87 | %48 | 16 | %38 | %51 |
| MGROS | BIST 100 | 88 | %55 | 16 | %31 | %52 |
| OYAKC | BIST 100 | 85 | %47 | 16 | %56 | %50 |
| PETKM | BIST 100 | 88 | %58 | 16 | %50 | %50 |
| PGSUS | BIST 100 | 88 | %61 | 16 | %56 | %50 |
| SAHOL | BIST 100 | 88 | %57 | 16 | %25 | %51 |
| SASA | BIST 100 | 88 | %53 | 16 | %50 | %49 |
| SISE | BIST 100 | 86 | %57 | 16 | %50 | %49 |
| TAVHL | BIST 100 | 88 | %64 | 16 | %69 | %52 |
| TCELL | BIST 100 | 88 | %47 | 16 | %38 | %51 |
| THYAO | BIST 100 | 87 | %55 | 15 | %40 | %51 |
| TOASO | BIST 100 | 88 | %57 | 16 | %37 | %50 |
| TUPRS | BIST 100 | 87 | %53 | 16 | %50 | %51 |
| YKBNK | BIST Banka | 71 | %48 | 16 | %63 | %51 |
| YKBNK | BIST 100 | 87 | %53 | 16 | %44 | %51 |

## D. Büyük oyuncu izi (piyasa_yapici.py)

Olay günü kapanışında bilinir, ertesi gün açılışta alınır, 5/10/20 gün sonra kapanışta satılır (maliyet sonrası). Kıyas: aynı dönemde herhangi bir gün. Mal boşaltma olumsuz bir olaydır; orada 'fark'ın negatif olması beklenir.

| Olay | Gün | Dönem | n | Ortalama | Herhangi gün | Fark | Endekse göre | %90 aralık |
|---|---|---|---|---|---|---|---|---|
| Sessiz toplama | 5 | Geliştirme | 345 | %+0,54 | %+0,38 | %+0,17 | %-0,20 | %-0,16 … %+1,21 |
| Sessiz toplama | 5 | Doğrulama | 81 | %-1,08 | %+0,06 | %-1,13 | %-1,53 | %-1,87 … %-0,24 |
| Sessiz toplama | 10 | Geliştirme | 340 | %+1,70 | %+1,29 | %+0,41 | %+0,21 | %+0,86 … %+2,55 |
| Sessiz toplama | 10 | Doğrulama | 81 | %-1,13 | %+0,54 | %-1,67 | %-2,04 | %-2,30 … %+0,04 |
| Sessiz toplama | 20 | Geliştirme | 333 | %+3,46 | %+3,15 | %+0,30 | %+0,59 | %+2,07 … %+4,84 |
| Sessiz toplama | 20 | Doğrulama | 81 | %-0,45 | %+1,51 | %-1,96 | %-2,69 | %-2,35 … %+1,34 |
| Hacimli kırılım | 5 | Geliştirme | 739 | %+1,43 | %+0,38 | %+1,05 | %+0,07 | %+0,80 … %+2,04 |
| Hacimli kırılım | 5 | Doğrulama | 176 | %+0,34 | %+0,06 | %+0,28 | %-0,37 | %-0,43 … %+1,12 |
| Hacimli kırılım | 10 | Geliştirme | 733 | %+2,34 | %+1,29 | %+1,04 | %+0,13 | %+1,38 … %+3,29 |
| Hacimli kırılım | 10 | Doğrulama | 176 | %+0,01 | %+0,54 | %-0,54 | %-0,56 | %-1,07 … %+1,22 |
| Hacimli kırılım | 20 | Geliştirme | 722 | %+5,46 | %+3,15 | %+2,31 | %+0,70 | %+4,15 … %+6,73 |
| Hacimli kırılım | 20 | Doğrulama | 176 | %+0,46 | %+1,51 | %-1,05 | %-1,03 | %-1,18 … %+2,35 |
| Mal boşaltma | 5 | Geliştirme | 513 | %+0,19 | %+0,38 | %-0,19 | %-0,17 | %-0,39 … %+0,78 |
| Mal boşaltma | 5 | Doğrulama | 152 | %-0,64 | %+0,06 | %-0,70 | %-0,76 | %-1,50 … %+0,33 |
| Mal boşaltma | 10 | Geliştirme | 508 | %+1,35 | %+1,29 | %+0,06 | %+0,14 | %+0,47 … %+2,26 |
| Mal boşaltma | 10 | Doğrulama | 152 | %+0,45 | %+0,54 | %-0,09 | %-0,48 | %-0,65 … %+1,59 |
| Mal boşaltma | 20 | Geliştirme | 494 | %+3,30 | %+3,15 | %+0,15 | %+0,95 | %+1,98 … %+4,62 |
| Mal boşaltma | 20 | Doğrulama | 152 | %-0,06 | %+1,51 | %-1,57 | %-1,46 | %-1,79 … %+1,77 |
| Silkeleme (stop avı) | 5 | Geliştirme | 311 | %-0,13 | %+0,38 | %-0,51 | %-0,46 | %-0,72 … %+0,41 |
| Silkeleme (stop avı) | 5 | Doğrulama | 86 | %-0,44 | %+0,06 | %-0,50 | %-1,03 | %-1,32 … %+0,49 |
| Silkeleme (stop avı) | 10 | Geliştirme | 311 | %+0,35 | %+1,29 | %-0,94 | %-0,80 | %-0,65 … %+1,24 |
| Silkeleme (stop avı) | 10 | Doğrulama | 86 | %+0,22 | %+0,54 | %-0,32 | %-1,22 | %-0,82 … %+1,17 |
| Silkeleme (stop avı) | 20 | Geliştirme | 302 | %+1,04 | %+3,15 | %-2,12 | %-0,68 | %-0,62 … %+2,64 |
| Silkeleme (stop avı) | 20 | Doğrulama | 86 | %+0,76 | %+1,51 | %-0,75 | %-2,26 | %-1,20 … %+2,49 |

Kanıt: Sessiz toplama: kanıtlı değil; Hacimli kırılım: kanıtlı değil; Mal boşaltma: kanıtlı değil; Silkeleme (stop avı): kanıtlı değil (10 günlük ufuk, iki dönemde de beklenen yönde ve doğrulamada endekse göre de).

Yatırım tavsiyesi değildir. Geçmiş sonuçlar geleceği garanti etmez.