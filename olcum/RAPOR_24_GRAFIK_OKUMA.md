# Rapor 24: Grafik okuması alım kurulumu (Özet kartı), geçmiş veride

Üretim: 12.12.2026 · `python -m olcum.grafik_okuma_testi` · evren: 31 BIST ve 10 ABD hissesi. 2018 – bugün · okuma yapılan gün: 90.051. bunların 11.225 gününde kart "alım düşünülebilir" dedi.

Kural: her gün okuma yalnızca o günün kapanışına kadarki veriyle yapıldı (`ozet.grafik_okuma`, panelin aynısı). Ertesi gün açılışta alındı; zarar kes (alım yerinin 0,5 ATR altı) ya da satış yeri önce gelirse oradan, gelmezse 10. işlem günü kapanışından çıkıldı; aynı gün ikisi birden görülürse zarar kes sayıldı. Maliyet gidiş-dönüş %0,30. **Endekse göre**: aynı penceredeki XU100 / S&P 500 getirisi düşülmüş hâli. **Taban**: alım ve satış yeri olan bütün günlerde aynı kuralla alınsaydı. Geçme şartları ölçümden önce PLAN.md madde 25'e yazıldı (commit 0ed545f). Aralıklar haftaya göre kümelenmiş bootstrap (%90).

## Alım düşünülebilir (olay)

| Dönem | İşlem (hisse) | Ortalama getiri | Endekse göre | Endekse göre %90 aralık | Kârda biten | Satış yeri / zarar kes / süre |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 5811 (40) | %-0,05 | %-0,41 | %-0,50 … %-0,32 | %51 | %53 / %45 / %3 |
| Doğrulama (2024 – 10.12.2025) | 1987 (41) | %-0,19 | %-0,40 | %-0,53 … %-0,26 | %51 | %52 / %46 / %2 |
| Son 12 ay | 846 (41) | %-0,55 | %-0,70 | %-0,89 … %-0,51 | %41 | %45 / %54 / %1 |

## Fiyat alım yerinde, momentum şartı yok (kontrol)

| Dönem | İşlem (hisse) | Ortalama getiri | Endekse göre | Endekse göre %90 aralık | Kârda biten | Satış yeri / zarar kes / süre |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 20603 (40) | %-0,05 | %-0,37 | %-0,44 … %-0,30 | %50 | %51 / %46 / %3 |
| Doğrulama (2024 – 10.12.2025) | 7352 (41) | %-0,23 | %-0,43 | %-0,55 … %-0,32 | %49 | %51 / %48 / %2 |
| Son 12 ay | 3641 (41) | %-0,63 | %-0,56 | %-0,72 … %-0,42 | %40 | %43 / %56 / %1 |

## Alım ve satış yeri olan bütün günler (taban)

| Dönem | İşlem (hisse) | Ortalama getiri | Endekse göre | Endekse göre %90 aralık | Kârda biten | Satış yeri / zarar kes / süre |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 55065 (40) | %-0,12 | %-0,44 | %-0,50 … %-0,39 | %50 | %67 / %30 / %3 |
| Doğrulama (2024 – 10.12.2025) | 19029 (41) | %-0,26 | %-0,43 | %-0,51 … %-0,34 | %50 | %68 / %30 / %2 |
| Son 12 ay | 9394 (41) | %-0,56 | %-0,51 | %-0,64 … %-0,37 | %45 | %61 / %36 / %3 |

## Pazara göre (olay)

| Dönem | BIST: n · ortalama · endekse göre | ABD: n · ortalama · endekse göre |
|---|---|---|
| Geliştirme (2018–2023) | 4320 · %-0,04 · %-0,46 | 1491 · %-0,08 · %-0,26 |
| Doğrulama (2024 – 10.12.2025) | 1480 · %-0,19 · %-0,40 | 507 · %-0,19 · %-0,39 |
| Son 12 ay | 590 · %-0,69 · %-0,83 | 256 · %-0,23 · %-0,41 |

## Senaryo isabeti (bilgi; 5 gün içinde önce hangisi oldu)

Yukarı: gün içi yüksek satış yerine değdi. Aşağı: alım yerinin altında kapanış. Rastgele yürüyüş beklentisi: fiyatın alım yeri ile satış yeri arasındaki konumu (satış yerine ne kadar yakınsa yukarı o kadar olası).

| Dönem | Günler | n | Yukarı | Aşağı | Yatay | Rastgele beklenen yukarı |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | Alım düşünülebilir | 5830 | %47 | %47 | %6 | %23 |
| Geliştirme (2018–2023) | Bütün günler | 55495 | %63 | %29 | %8 | %51 |
| Doğrulama (2024 – 10.12.2025) | Alım düşünülebilir | 1987 | %47 | %49 | %5 | %24 |
| Doğrulama (2024 – 10.12.2025) | Bütün günler | 19044 | %64 | %31 | %6 | %51 |
| Son 12 ay | Alım düşünülebilir | 851 | %43 | %52 | %5 | %22 |
| Son 12 ay | Bütün günler | 9598 | %59 | %35 | %7 | %50 |

Dikkat: 'yukarı' gün içi yüksekle (iğne yeter), 'aşağı' kapanışla sayılıyor. Bu yüzden bütün günlerde de yukarı oranı rastgele beklenenden belirgin yüksek çıkıyor; aradaki fark tanımdan gelir, okumanın isabeti sayılmaz. Para kazandırıp kazandırmadığını yukarıdaki işlem tabloları gösterir. (Canlı karnedeki aynı karşılaştırma için de geçerli; ölçümden sonra kural yapılmaz, yalnızca not.)

## Sonuç

Şart (üç dönemde de ortalama > 0, endekse göre > 0 ve tabandan iyi): **GEÇMEDİ**.

Olay, dönem dönem: Geliştirme (2018–2023): ortalama %-0,05, endekse göre %-0,41 (taban %-0,44) · Doğrulama (2024 – 10.12.2025): ortalama %-0,19, endekse göre %-0,40 (taban %-0,43) · Son 12 ay: ortalama %-0,55, endekse göre %-0,70 (taban %-0,51).

Bilgi: %0,2 maliyetle ortalama %+0,05 · %-0,09 · %-0,45.

Ne demek: kart "alım düşünülebilir" dediğinde fiyat işlemlerin yaklaşık yarısında satış yerine ulaşıyor, yarısında zarar kese değiyor; kazançlar kayıpları ancak karşılıyor. Endekse göre sonuç rastgele bir günde aynı kuralla almaktan (taban) farksız, son 12 ayda daha kötü. Momentum şartı da bir şey eklemiyor (kontrolle aynı). Yani çizgiler grafiği okumaya, zarar kesin ve hedefin nerede olduğunu görmeye yarıyor, ama tek başına alım sinyali değil.

Geçmeyen okuma panelde 'geçmişte ölçüldü, tutmadı' diye yazılır; seviyeler tarif olarak kalır. Canlı karne (madde 24) ayrıca sürer. motor.karar() değişmez. Ters yönde çıkan bulgu sonradan kurala çevrilmez.

Not: evren bugün BIST30'da olan hisselerden oluşur (hayatta kalma yanlılığı). Okuma kuralı 12.12.2026'da güncel grafiklere (ASELS, TUPRS) bakılarak tasarlandı; son 12 ay bu yüzden şarttır. Yatırım tavsiyesi değildir.
