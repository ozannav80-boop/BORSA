# Rapor 10: Haftalık yapıya göre zarar kes

Üretim: 2026-12-12 11:36 · `python -m olcum.stop_testi` · 41 hisse, plan.py sinyalleri.

Aynı sinyal, aynı giriş, aynı hedef; yalnızca zarar kes değişir. A: destek − 1 ATR (mevcut). B: girişin altındaki en yakın teyitli haftalık dip − 0,5 ATR. C (bilgi): önceki haftanın düşüğü − 0,25 ATR. R = getiri / başlangıç riski (sabit riskle pozisyon alan birinin kazancı).

**Benimseme şartı (önceden yazıldı):** geliştirme ve doğrulamada B'nin ortalama R'si ve ortalama getirisi A'dan yüksek.

## Sonuç: **GEÇMEDİ: mevcut zarar kes kalır**

| Dönem | Zarar kes | İşlem | Ort. getiri | Ort. R | Ort. risk | Stop olan | Hedefe ulaşan | Gün | Endekse göre | En kötü %5 |
|---|---|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | A · destek − 1 ATR | 3589 | %+0,53 | +0,07 | %4,4 | %57 | %41 | 7 | %-0,04 | %-7,2 |
| Geliştirme (2018–2023) | B · haftalık dip | 3589 | %+1,33 | +0,05 | %13,2 | %36 | %56 | 12 | %+0,16 | %-13,6 |
| Geliştirme (2018–2023) | C · önceki hafta düşüğü | 3589 | %+0,64 | +0,02 | %5,2 | %57 | %41 | 8 | %+0,03 | %-8,9 |
| Doğrulama (2024 – 10.12.2025) | A · destek − 1 ATR | 1178 | %+0,31 | +0,07 | %4,1 | %58 | %41 | 7 | %-0,17 | %-6,4 |
| Doğrulama (2024 – 10.12.2025) | B · haftalık dip | 1178 | %+0,66 | +0,07 | %10,6 | %40 | %53 | 12 | %-0,26 | %-12,3 |
| Doğrulama (2024 – 10.12.2025) | C · önceki hafta düşüğü | 1178 | %+0,27 | -0,02 | %5,0 | %57 | %42 | 8 | %-0,21 | %-8,6 |
| Son 12 ay | A · destek − 1 ATR | 644 | %-0,55 | -0,08 | %4,5 | %64 | %36 | 6 | %-0,46 | %-7,8 |
| Son 12 ay | B · haftalık dip | 644 | %-0,75 | -0,10 | %9,7 | %49 | %44 | 11 | %-0,58 | %-14,2 |
| Son 12 ay | C · önceki hafta düşüğü | 644 | %-0,38 | -0,12 | %5,1 | %63 | %36 | 7 | %-0,40 | %-9,6 |

## Eşleştirilmiş fark (aynı sinyalde, %90 aralık)

| Dönem | B − A getiri | B − A R | C − A getiri | C − A R | B için haftalık dip bulunamayan (A kullanıldı) |
|---|---|---|---|---|---|
| Geliştirme (2018–2023) | %+0,79 (%+0,55 … %+1,03) | -0,02 (-0,06 … +0,02) | %+0,11 | -0,05 | %5 |
| Doğrulama (2024 – 10.12.2025) | %+0,35 (%+0,00 … %+0,71) | -0,01 (-0,07 … +0,05) | %-0,04 | -0,09 | %4 |
| Son 12 ay | %-0,21 (%-0,57 … %+0,16) | -0,02 (-0,08 … +0,04) | %+0,16 | -0,05 | %9 |

Not: daha geniş zarar kes, aynı sermaye riskiyle daha az adet demektir; bu yüzden asıl ölçü R'dir.

Yatırım tavsiyesi değildir.
