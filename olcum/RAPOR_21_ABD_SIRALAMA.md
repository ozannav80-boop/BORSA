# RAPOR_21: Sıralama kuralı ABD'de (S&P 100)

Üretim: 12.12.2026 16:01. Şartlar ölçümden önce yazıldı (PLAN.md Aşama 7 madde 21, commit 7edf7ad).

Evren: S&P 100'ün bugünkü üyelerinden verisi olan 101 hisse. Kural BIST'tekiyle aynı (beş işaret, ilk 5, aylık), endeks ^GSPC. Maliyet gidiş-dönüş %0,30, yalnızca değişen hisseye.

**Geçme şartı:** üç dönemde de aylık fazla getiri hem ^GSPC'ye hem eşit ağırlıklı evrene göre > 0, doğrulamada yıllık getiri ^GSPC'den yüksek.

## Sonuç: GEÇMEDİ

| Dönem | Ay | İlk 5 yıllık | ^GSPC yıllık | Eşit ağırlık yıllık | Aylık fazla, ^GSPC'ye (%90) | Aylık fazla, eşit ağırlığa (%90) | İlk 5 en büyük düşüş | ^GSPC en büyük düşüş |
|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 72 | %+9,7 | %+9,5 | %+14,1 | %+0,00 (%-0,67 … %+0,70) | %-0,34 (%-1,05 … %+0,41) | %-24,8 | %-24,5 |
| Doğrulama (2024 – 10.12.2025) | 23 | %+25,4 | %+19,9 | %+19,7 | %+0,47 (%-1,05 … %+2,01) | %+0,48 (%-0,94 … %+1,97) | %-8,6 | %-7,3 |
| Son 12 ay | 11 | %+4,4 | %+7,8 | %+14,1 | %-0,26 (%-2,68 … %+2,13) | %-0,72 (%-2,44 … %+1,03) | %-8,5 | %-5,2 |

## Okuma

- Evren bugünün S&P 100'ü: geçmişte büyüyüp endekse girenler var, düşüp çıkanlar yok. Bu en çok momentum kuralını iyi gösterir; eşit ağırlık kıyası aynı yanlılığı taşıdığı için asıl ölçü o sütundur.
- Yatırım tavsiyesi değildir.
