# Rapor 46: zayıf direnci orana katmak, stopu bölgenin dışına almak

Üretim: 22.12.2026 · betik `python -m olcum.plan_deneme_testi` · ön kayıt `66f8518` (PLAN.md 56–57). Yatırım tavsiyesi değildir.

**İkisi de plana eklenmedi.** Zayıf direnç denemesinde son yılda işlem sayısı yetmedi (24, şart 30); stop denemesi bugünkü kuraldan iyi çıkmadı.

İşlem sayısı · 1 lira riske ortalama sonuç (parantezde aynı hissede rastgele gün):

| Kural | 2018–2023 | 2024–2025 | Son bir yıl | Hüküm |
|---|---|---|---|---|
| Bugünkü kural | 390 · −0,04 (+0,09) | 123 · −0,05 (+0,07) | 81 · −0,34 (+0,07) | RAPOR_40 ile aynı |
| Zayıf direnç orana katılır (T14) | 105 · +0,03 (+0,10) | 35 · +0,39 (0,00) | 24 · −0,29 (−0,11) | karar verilemez (işlem az) |
| Stop bölgenin dışında (T15) | 308 · −0,06 (+0,09) | 90 · −0,06 (+0,05) | 61 · −0,35 (+0,07) | geçmedi |

**Ne demek**
- Zayıf direnci saymak planların dörtte üçünü eliyor. 2024–2025'te iyi görünüyor, ama 2018–2023'te rastgele günden kötü ve son yılda yine eksi. Sayı yetseydi de şartı geçmezdi.
- Stopu bölgenin dışına almak ortalamayı değiştirmedi. Yalnız stopu değişen işlemlerde sonuç üç dönemde −0,01 / +0,77 / −0,20 (eski stopla −0,09 / +0,83 / +0,03, 58 / 8 / 12 işlem): bir dönemde iyi, ikisinde kötü.
- Alım kuralının sorunu hedefin ya da stopun yeri değil; tetik rastgele günden iyi değil.

**Ekranda:** plan, stop, hedef ve oran değişmedi. Zayıf direnç bugünkü gibi yazıyla söylenir. Bu, kuralın geçmiş veride son denemesiydi; bundan sonrası canlı defterin işidir.
Sağlama: bugünkü kural aynı betikte RAPOR_40'ın 390 / 123 / 81 işlemini ve sonucunu verdi; 24 işlem elle hesapla aynı çıktı. Sınır: aynı dönemler daha önce defalarca kullanıldı.
