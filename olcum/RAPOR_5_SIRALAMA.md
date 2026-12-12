# Aşama 5 Raporu: Hisseler arası sıralama ve portföy düzeyi sonuç

Üretim: 2026-12-12 09:43. Evren: 31 BIST hissesi (yaklaşık BIST30). Kıyas: XU100 ve evrenin eşit ağırlıklı ortalaması.

**Kural:** Her ayın son işlem günü kapanışında beş işaret (12 aylık momentum, 6 aylık endekse göre güç, 200 gün ortalama eğimi, trend gücü (ADX), düşük oynaklık) için hisseler sıralanır; ortalama sıra bileşik puandır, ağırlıklar eşit ve optimize edilmedi. En güçlü 5 hisse ertesi gün açılışta alınır, bir ay tutulur. Maliyet (gidiş-dönüş %0,30) yalnızca değişen hisselere uygulanır. Kıyaslar maliyetsizdir (temkinli).

**Geçme şartı (önceden yazıldı):** geliştirme ve doğrulama dönemlerinin ikisinde de aylık ortalama fazla getiri hem XU100'e hem eşit ağırlıklı evrene karşı pozitif, doğrulamada yıllık getiri XU100'den yüksek.

**Uyarılar:** Hayatta kalan hisse yanlılığı var ve bu yanlılık en çok momentum sıralamasını iyi gösterir: evren bugünün büyük hisselerinden seçildi, yani geçmişte çok yükselip büyüyen hisseler (ör. ASTOR, KONTR) listede, batan ya da küçülenler yok. Gerçek sonuç buradakinden belirgin şekilde zayıf olabilir; bu yüzden canlı defter (olcum/gunluk_defter.py) asıl sınavdır. İşaretler, Aşama 2'nin geliştirme dönemindeki gösterge tablosuna bakılarak seçildi; bu yüzden geliştirme dönemi sonucu iyimserdir, asıl ölçü doğrulama dönemidir. Veri hatası şüpheli gün (±%10,5) içeren hisse-aylar her portföyden çıkarıldı.

## Özet

- **Sonuç: GEÇTİ.** Doğrulamada en güçlü 5 hisse yıllık %+42,4, XU100 %+15,9, eşit ağırlıklı evren %+17,4.
- Doğrulamada aylık ortalama fazla getiri: XU100'e göre %+1,81 (%90 aralık %+0,76 … %+2,86), eşit ağırlıklı evrene göre %+1,67 (%90 aralık %+0,51 … %+2,78).
- Aralık sıfırı içeriyorsa sonuç şanstan ayırt edilemez; doğrulama yalnızca 23 ay.
- Geçtiyse panel uzun vade kartında hissenin sıralamadaki yerini gösterir; geçmediyse yalnızca bilgi olarak Detay'da durur. Her durumda karar motor.karar()'dan gelir.

## Dönemlere göre (maliyet sonrası)

### Geliştirme (2018–2023)

| Portföy | Ay | Yıllık | Oynaklık | Sharpe | En büyük düşüş | Kazandıran ay |
|---|---|---|---|---|---|---|
| En güçlü 5 | 70 | %+83,3 | %41,2 | 2,02 | %-26,2 | %67 |
| En zayıf 5 (kıyas) | 70 | %+42,7 | %38,7 | 1,10 | %-33,0 | %59 |
| Eşit ağırlıklı evren | 70 | %+64,4 | %33,2 | 1,94 | %-18,5 | %61 |
| XU100 | 70 | %+43,7 | %31,8 | 1,38 | %-23,9 | %63 |

Aylık fazla getiri: XU100'e göre %+2,36 (%90 aralık %+1,08 … %+3,61, pozitif olma olasılığı %100); eşit ağırlığa göre %+1,16 (%90 aralık %-0,06 … %+2,36).

### Doğrulama (2024 – 10.12.2025)

| Portföy | Ay | Yıllık | Oynaklık | Sharpe | En büyük düşüş | Kazandıran ay |
|---|---|---|---|---|---|---|
| En güçlü 5 | 23 | %+42,4 | %21,5 | 1,97 | %-19,0 | %78 |
| En zayıf 5 (kıyas) | 23 | %+6,3 | %30,6 | 0,21 | %-31,3 | %48 |
| Eşit ağırlıklı evren | 23 | %+17,4 | %19,6 | 0,89 | %-16,2 | %52 |
| XU100 | 23 | %+15,9 | %18,0 | 0,88 | %-17,3 | %61 |

Aylık fazla getiri: XU100'e göre %+1,81 (%90 aralık %+0,76 … %+2,86, pozitif olma olasılığı %100); eşit ağırlığa göre %+1,67 (%90 aralık %+0,51 … %+2,78).

### Son 12 ay (görülmüş dönem)

| Portföy | Ay | Yıllık | Oynaklık | Sharpe | En büyük düşüş | Kazandıran ay |
|---|---|---|---|---|---|---|
| En güçlü 5 | 11 | %+39,9 | %37,4 | 1,07 | %-17,9 | %64 |
| En zayıf 5 (kıyas) | 11 | %-44,0 | %38,6 | -1,14 | %-48,4 | %36 |
| Eşit ağırlıklı evren | 11 | %-3,9 | %27,8 | -0,14 | %-24,0 | %45 |
| XU100 | 11 | %-3,0 | %35,1 | -0,09 | %-25,8 | %55 |

Aylık fazla getiri: XU100'e göre %+3,13 (%90 aralık %-0,40 … %+6,10, pozitif olma olasılığı %93); eşit ağırlığa göre %+3,38 (%90 aralık %+0,89 … %+5,62).

## Maliyet duyarlılığı (aylık ortalama, XU100'e göre fazla getiri)

Kurumların komisyonu farklı olduğu için sonucu kendi maliyetinize göre okuyun.

| Dönem | Gidiş-dönüş %0,1 | Gidiş-dönüş %0,2 | Gidiş-dönüş %0,3 |
|---|---|---|---|
| Geliştirme (2018–2023) | %+2,43 | %+2,39 | %+2,36 |
| Doğrulama (2024 – 10.12.2025) | %+1,89 | %+1,85 | %+1,81 |
| Son 12 ay (görülmüş dönem) | %+3,20 | %+3,16 | %+3,13 |

## İşaretler tek başına (bilgi; seçim bileşik puanla yapılır)

Her işaretin tek başına seçtiği en güçlü 5 hissenin XU100'e göre aylık ortalama fazla getirisi.

| İşaret | Geliştirme (2018–2023) | Doğrulama (2024 – 10.12.2025) | Son 12 ay (görülmüş dönem) |
|---|---|---|---|
| 12 aylık momentum | %+3,08 | %+0,25 | %+1,41 |
| 6 aylık endekse göre güç | %+1,95 | %+1,89 | %+2,79 |
| 200 gün ortalama eğimi | %+2,63 | %+0,59 | %+1,77 |
| trend gücü (ADX) | %+1,73 | %+0,45 | %+2,81 |
| düşük oynaklık | %+0,63 | %+0,12 | %+0,86 |

## Yıllara göre (maliyet sonrası, yıllık toplam)

| Yıl | En güçlü 5 | XU100 | Eşit ağırlık | Fark (XU100'e göre) |
|---|---|---|---|---|
| 2018 | %+3,3 | %-13,3 | %-6,5 | %+16,6 |
| 2019 | %+57,4 | %+14,8 | %+32,6 | %+42,6 |
| 2020 | %+104,0 | %+52,6 | %+77,6 | %+51,4 |
| 2021 | %+54,7 | %+35,6 | %+67,5 | %+19,1 |
| 2022 | %+378,6 | %+148,2 | %+193,7 | %+230,4 |
| 2023 | %+39,6 | %+61,9 | %+68,0 | %-22,3 |
| 2024 | %+30,0 | %+16,5 | %+20,2 | %+13,5 |
| 2025 | %+88,0 | %+37,1 | %+31,6 | %+50,9 |
| 2026 | %+9,6 | %-19,2 | %-17,1 | %+28,8 |

Yıllar nominal TL'dir; enflasyon dönemlerinde hepsi şişer, önemli olan farktır.

## Portföy düzeyi: uzun vade kanıtlı kurulumları (5.6)

Aşama 2'de uzun vadede kanıtlı çıkan kurulumların (uygun rejimde AL) en fazla 5 eşzamanlı pozisyonla uygulanması. Her pozisyon sermayenin %20'si; yer yoksa sinyal atlanır. İşlem başı ortalamadan farklı olarak burada gerçek hayattaki sermaye sınırı görülür.

| Dönem | Ay | Yıllık | Oynaklık | Sharpe | En büyük düşüş | Kazandıran ay | İşlem |
|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 71 | %+30,4 | %25,3 | 1,20 | %-20,3 | %63 | 1214 |
| Doğrulama (2024 – 10.12.2025) | 23 | %+22,1 | %22,9 | 0,97 | %-17,3 | %52 | 377 |

## Bugünkü sıralama (11.12.2026, önbellekteki son veri)

| Sıra | Hisse | Puan |
|---|---|---|
| 1 | KCHOL | 82 |
| 2 | THYAO | 80 |
| 3 | BIMAS | 75 |
| 4 | TUPRS | 72 |
| 5 | ASELS | 70 |
| 6 | GARAN | 70 |
| 7 | KRDMD | 67 |
| 8 | ENKAI | 63 |
| 9 | SAHOL | 62 |
| 10 | ISCTR | 61 |
| 11 | YKBNK | 59 |
| 12 | AKBNK | 58 |
| 13 | TCELL | 56 |
| 14 | ALARK | 55 |
| 15 | EREGL | 54 |
| 16 | PGSUS | 52 |
| 17 | PETKM | 52 |
| 18 | TAVHL | 51 |
| 19 | SISE | 50 |
| 20 | MGROS | 50 |
| 21 | EKGYO | 48 |
| 22 | TOASO | 46 |
| 23 | OYAKC | 45 |
| 24 | DOAS | 42 |
| 25 | ASTOR | 39 |
| 26 | ARCLK | 37 |
| 27 | GUBRF | 28 |
| 28 | FROTO | 27 |
| 29 | SASA | 23 |
| 30 | HEKTS | 15 |
| 31 | KONTR | 14 |

Son ay seçimi (sinyal 30.11.2026): KCHOL, TUPRS, THYAO, BIMAS, GARAN

Yatırım tavsiyesi değildir. Geçmiş sonuçlar geleceği garanti etmez.