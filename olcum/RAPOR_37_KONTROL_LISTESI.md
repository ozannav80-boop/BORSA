# RAPOR 37: Kontrol listesi (7 ışık) işe yarıyor mu? (21.12.2026)

**Sonuç: geçme şartını SAĞLAMADI.** AL/SAT üretmez, yalnız kontrol listesidir. `python -m olcum.kontrol_listesi_testi`

Kural sonuçtan önce yazıldı (dosyanın başında): 6-7 yeşil ışık kümesi iki dönemde de n >= 30, ortalama R > 0 ve rastgele günden
en az 0,10 R iyi olmalı. R = riske atılan 1 birime göre masraf sonrası sonuç. 46 hisse, 9.026 alım.

| yeşil ışık | 2018-2023 n | ort R | rastgele | 2024-2025 n | ort R | rastgele |
|---|---|---|---|---|---|---|
| 0-3 | 2400 | -0,079 | -0,089 | 1233 | -0,059 | -0,055 |
| 4-5 | 3017 | -0,013 | -0,090 | 984 | -0,030 | -0,018 |
| 6-7 | 1035 | +0,032 | -0,029 | 357 | +0,054 | +0,017 |

- Işık arttıkça ortalama sonuç iki dönemde de düzeliyor, ama rastgeleden farkı küçük (+0,06 R ve +0,04 R). Şansla da oluşabilir.
- Kârla biten alım oranı her kümede %53-56: yazı turaya yakın. Işık sayısı isabeti artırmıyor.
- Sınırlar: bugünkü BIST 50 listesi (hayatta kalan yanlılığı); ölçümde 46 hisse var, ULKER, VAKBN ve YKBNK bu koşuda yoktu;
  aynı günlerdeki alımlar birbirine bağlı. Son sınav dönemine (11.12.2025 sonrası) bakılmadı.

## Tam veriyle yineleme (21.12.2026, bilgisayarda, kurallar aynı)
49 hisse (ULKER, VAKBN, YKBNK eklendi), 9.726 alım. `olcum/sonuclar/kontrol_listesi.json` artık bu koşudur. **Yine GEÇMEDİ, sonuç daha zayıf.**

| yeşil ışık | 2018-2023 n | ort R | rastgele | 2024-2025 n | ort R | rastgele |
|---|---|---|---|---|---|---|
| 0-3 | 2638 | -0,080 | -0,089 | 1319 | -0,059 | -0,049 |
| 4-5 | 3210 | -0,012 | -0,089 | 1069 | -0,040 | -0,016 |
| 6-7 | 1099 | +0,020 | -0,034 | 391 | +0,026 | +0,021 |

- 2024-2025'te 6-7 ışığın rastgeleden farkı +0,04 R'den +0,005 R'ye indi: pratikte fark yok.
- Kural "sonuçtan önce yazıldı" deniyor, ama PLAN.md'de ve git geçmişinde ölçümden önceki bir kaydı yok; doğrulanamıyor.
- Ölçüm `tepki_motoru` planlarıyla yapıldı. Kart artık `seviye_haritasi` planlarını kullanıyor: ekrandaki 7. ışık (kazanç/risk) ölçülenle aynı değil.

Yatırım tavsiyesi değildir.
