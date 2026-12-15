# RAPOR_32 — BIST 50 Tarayıcı (geçmiş veri)

Ölçüm: 2026-12-15 19:48 · `olcum/tarayici_testi.py` · ön kayıt PLAN.md madde 35 (commit d7d7c14). Evren: o yılın tarihsel likit-50'si (`evren_tarihce.csv`, 117 farklı hisse); bugünün BIST 50 listesi geçmişte kullanılmadı. Veri bedelsiz/bölünme düzeltilmiş kopya; maliyet her yönde %0,15 komisyon + 1 fiyat adımı (Decimal). XU100'e göre = net − XU100 (t+1 açılış → çıkış kapanışı). Rastgele seçim: aynı gün aynı evrenden rastgele hisse, aynı tutma süresi, 1000 tekrar.

## Sonuç: **GEÇMEDİ**

Geçme şartı (geliştirme VE doğrulama): işlem ≥ 30, ortalama net > 0, XU100'e göre > 0 ve rastgele seçimin %95 diliminden büyük. 2025–2026 yalnız bilgi (son sınav 13.12.2026'da açıldı; temiz sınav sayılmaz). Son karar canlı kayıtta (`tarayici_defteri.csv`, ≥ 30 sonuçlanan UYGUN); geçmiş test geçmediyse canlı sonuç tek başına kanıt sayılmaz.

## Dönem tablosu

| Dönem | İşlem | Açılmayan | Ort. net | XU100'e göre | %90 aralık (haftalık küme) | Rastgele ort. | Rastgele %95 | Rastgeleye göre yüzdelik | Kazanan | TP1 | Zarar kes | Şart |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Geliştirme 2018–2022 | 2139 | 66 | %−1,04 | %−1,18 | %−1,32 … %−1,03 | %−1,26 | %−1,13 | %82 | %34 | %31 | %58 | hayır |
| Doğrulama 2023–2024 | 954 | 13 | %−0,43 | %−0,47 | %−0,67 … %−0,26 | %−0,50 | %−0,32 | %64 | %36 | %30 | %60 | hayır |
| 2025 – 11.12.2026 (yalnız bilgi; daha önce açıldı) | 962 | 28 | %−0,31 | %−0,54 | %−0,72 … %−0,37 | %−0,59 | %−0,41 | %68 | %37 | %31 | %59 | hayır |

## Ne kadar sık?

| Dönem | İşlem günü | Günde UYGUN (ort.) | Uygun hisse olmayan gün | Günde BEKLE (ort.) | Piyasa kırmızı diye UYGUN olmayan | XU100 yıllık |
|---|---|---|---|---|---|---|
| Geliştirme 2018–2022 | 1274 | 2,23 | %40 | 15,6 | 1297 | %+36,3 |
| Doğrulama 2023–2024 | 499 | 2,48 | %27 | 15,2 | 214 | %+31,9 |
| 2025 – 11.12.2026 (yalnız bilgi; daha önce açıldı) | 488 | 2,69 | %39 | 13,7 | 365 | %+4,1 |

## Bilgi kırılımları (karar vermez)

| Dönem | Alt grup | İşlem | XU100'e göre |
|---|---|---|---|
| Geliştirme 2018–2022 | Her günün ilk 5 kartı | 1788 | %−1,17 |
| Geliştirme 2018–2022 | Kaynak: kisa | 2014 | %−1,13 |
| Geliştirme 2018–2022 | Kaynak: K1 | 58 | %−2,37 |
| Geliştirme 2018–2022 | Kaynak: K2 | 23 | %−2,21 |
| Geliştirme 2018–2022 | Kaynak: K3 | 40 | %−1,66 |
| Geliştirme 2018–2022 | Kaynak: K4 | 4 | %−0,22 |
| Geliştirme 2018–2022 | Piyasa: yesil | 1589 | %−1,22 |
| Geliştirme 2018–2022 | Piyasa: sari | 550 | %−1,09 |
| Doğrulama 2023–2024 | Her günün ilk 5 kartı | 809 | %−0,42 |
| Doğrulama 2023–2024 | Kaynak: kisa | 906 | %−0,42 |
| Doğrulama 2023–2024 | Kaynak: K1 | 23 | %−1,85 |
| Doğrulama 2023–2024 | Kaynak: K2 | 5 | %−0,07 |
| Doğrulama 2023–2024 | Kaynak: K3 | 18 | %−1,12 |
| Doğrulama 2023–2024 | Kaynak: K4 | 2 | %−1,14 |
| Doğrulama 2023–2024 | Piyasa: yesil | 501 | %−0,46 |
| Doğrulama 2023–2024 | Piyasa: sari | 453 | %−0,48 |
| 2025 – 11.12.2026 (yalnız bilgi; daha önce açıldı) | Her günün ilk 5 kartı | 730 | %−0,54 |
| 2025 – 11.12.2026 (yalnız bilgi; daha önce açıldı) | Kaynak: kisa | 929 | %−0,54 |
| 2025 – 11.12.2026 (yalnız bilgi; daha önce açıldı) | Kaynak: K1 | 15 | %+0,18 |
| 2025 – 11.12.2026 (yalnız bilgi; daha önce açıldı) | Kaynak: K2 | 2 | %−5,56 |
| 2025 – 11.12.2026 (yalnız bilgi; daha önce açıldı) | Kaynak: K3 | 13 | %−0,81 |
| 2025 – 11.12.2026 (yalnız bilgi; daha önce açıldı) | Kaynak: K4 | 3 | %+0,55 |
| 2025 – 11.12.2026 (yalnız bilgi; daha önce açıldı) | Piyasa: yesil | 573 | %−0,61 |
| 2025 – 11.12.2026 (yalnız bilgi; daha önce açıldı) | Piyasa: sari | 389 | %−0,44 |

## Elle kontrol

THYAO, sinyal 28.08.2026 (kaynak: kısa vade planı, piyasa yeşil): giriş 307,25 · zarar kes 303,50 · TP1 315,75 → R/Ö (315,75−307,25)/(307,25−303,50) = 8,50/3,75 = 2,27 ✓. İşlem t+1 = 31.08 açılışı 305,50 (+1 fiyat adımı 0,25, %0,15 komisyon → 306,2086). 31.08 en düşük 302,00 ≤ 303,50 → aynı gün zarar kes (TP1'e en yüksek 306,50 ile ulaşılmadı); satış 303,50 − 0,25, %0,15 komisyon → 302,7951. Net = 302,7951 / 306,2086 − 1 = %−1,1148 (kayıttaki −0,0111476 ile aynı). XU100 31.08 açılış 14.604,30 → kapanış 14.334,10 = %−1,850; XU100'e göre = %+0,735 (kayıttaki +0,0073538 ile aynı).

## Panelde

Kartlarda her durumda "Geçmiş testte kanıtlanmadı, emir değil adaydır." yazar (kanıtlı sayılmak için geçmiş test VE canlı kayıt gerekir). Altta "Yatırım tavsiyesi değildir."
