# Rapor 9: Grafik formasyonlarının isabeti

Üretim: 2026-12-12 11:32 · `python -m olcum.formasyon_testi` · 41 hisse, 90551 hisse-gün.

Formasyonlar her gün yalnızca o güne kadarki veriyle, panelde göründüğü haliyle tespit edildi. 'Oluşum' = formasyon ilk kez görünür, boyun henüz kırılmamış; 'onay' = boyun çizgisi kapanışla kırılmış. Alım t+1 açılışında, maliyet sonrası. Endekse göre: aynı penceredeki XU100 / S&P 500 düşülmüş.

**Kanıt şartı (önceden yazıldı):** geliştirme ve doğrulamada 10 gün sonrası getiri tabanı beklenen yönde geçer ve endekse göre fazla getiri beklenen yönde; n ≥ 30 / 10.

## Özet (10 gün, endekse göre fazla getiri)

| Formasyon | Beklenen | Geliştirme | Doğrulama | Son 12 ay | Doğrulama %90 aralık | Sonuç | BH |
|---|---|---|---|---|---|---|---|
| İkili dip (olusum) | yukarı | %+0,33 (n=475) | %-0,07 (n=189) | %-0,39 (n=87) | %-0,80 … %+0,68 | değil | — |
| İkili tepe (olusum) | aşağı | %+0,61 (n=497) | %+0,14 (n=166) | %-0,58 (n=87) | %-0,68 … %+0,92 | değil | — |
| Ters omuz-baş-omuz (TOBO) (olusum) | yukarı | %-0,78 (n=185) | %-0,74 (n=59) | %+0,22 (n=41) | %-1,78 … %+0,41 | değil | — |
| Omuz-baş-omuz (OBO) (olusum) | aşağı | %+0,49 (n=209) | %+1,03 (n=69) | %-0,22 (n=42) | %-0,21 … %+2,50 | değil | — |
| Yükselen üçgen (olusum) | yukarı | %+0,14 (n=289) | %-0,22 (n=92) | %-0,15 (n=56) | %-1,20 … %+0,73 | değil | — |
| Alçalan üçgen (olusum) | aşağı | %+0,60 (n=253) | %+0,41 (n=113) | %-0,74 (n=48) | %-0,67 … %+1,52 | değil | — |
| Simetrik üçgen (olusum) | — | %-0,50 (n=262) | %-0,57 (n=74) | %-0,84 (n=49) | %-2,10 … %+0,95 | değil | — |
| İkili dip (onay) | yukarı | %+0,39 (n=411) | %-0,39 (n=147) | %-2,68 (n=74) | %-1,29 … %+0,51 | değil | — |
| İkili tepe (onay) | aşağı | %+0,06 (n=298) | %+0,65 (n=112) | %-0,32 (n=63) | %-0,27 … %+1,57 | değil | — |
| Ters omuz-baş-omuz (TOBO) (onay) | yukarı | %+0,57 (n=110) | %-0,70 (n=47) | %-1,41 (n=21) | %-2,15 … %+0,95 | değil | — |
| Omuz-baş-omuz (OBO) (onay) | aşağı | %-0,36 (n=81) | %+0,76 (n=34) | %+0,72 (n=28) | %-0,86 … %+2,51 | değil | — |

## Mutlak getiri ve tabana göre fark (10 gün)

| Formasyon | Geliştirme | Doğrulama | Son 12 ay | Doğrulamada kazandıran |
|---|---|---|---|---|
| İkili dip (olusum) | %+1,20 / taban %+1,29 | %+1,28 / taban %+0,54 | %+0,74 / taban %-0,38 | %56 |
| İkili tepe (olusum) | %+1,34 / taban %+1,29 | %+1,57 / taban %+0,54 | %-0,66 / taban %-0,38 | %56 |
| Ters omuz-baş-omuz (TOBO) (olusum) | %+0,08 / taban %+1,29 | %+0,33 / taban %+0,54 | %+0,22 / taban %-0,38 | %47 |
| Omuz-baş-omuz (OBO) (olusum) | %+1,74 / taban %+1,29 | %+2,22 / taban %+0,54 | %-0,04 / taban %-0,38 | %59 |
| Yükselen üçgen (olusum) | %+0,77 / taban %+1,29 | %+0,84 / taban %+0,54 | %-0,40 / taban %-0,38 | %49 |
| Alçalan üçgen (olusum) | %+1,77 / taban %+1,29 | %+1,88 / taban %+0,54 | %-0,72 / taban %-0,38 | %55 |
| Simetrik üçgen (olusum) | %+0,45 / taban %+1,29 | %+0,70 / taban %+0,54 | %-1,23 / taban %-0,38 | %54 |
| İkili dip (onay) | %+1,69 / taban %+1,29 | %-0,18 / taban %+0,54 | %-1,30 / taban %-0,38 | %52 |
| İkili tepe (onay) | %+0,73 / taban %+1,29 | %+2,72 / taban %+0,54 | %-0,54 / taban %-0,38 | %60 |
| Ters omuz-baş-omuz (TOBO) (onay) | %+2,76 / taban %+1,29 | %+0,18 / taban %+0,54 | %-1,99 / taban %-0,38 | %45 |
| Omuz-baş-omuz (OBO) (onay) | %+0,14 / taban %+1,29 | %+1,24 / taban %+0,54 | %+2,01 / taban %-0,38 | %41 |

## Onaylı formasyonlar: hedef ve bozulma

Hedef: 40 iş günü içinde ölçülen hedefe değdi mi. Bozulma: 10 gün içinde boyun çizgisinin gerisine kapanış.

| Formasyon | Geliştirme (hedef / bozulma) | Doğrulama | Son 12 ay |
|---|---|---|---|
| İkili dip | %75 / %41 | %72 / %56 | %71 / %64 |
| İkili tepe | %55 / %62 | %51 / %72 | %58 / %65 |
| Ters omuz-baş-omuz (TOBO) | %66 / %44 | %53 / %51 | %42 / %68 |
| Omuz-baş-omuz (OBO) | %39 / %53 | %15 / %65 | %17 / %62 |

## Sonuç

Hiçbir formasyon kanıt şartını sağlamadı.
Kanıtlı olmayan formasyonlar panelde tarif olarak, yön rengi almadan ve bu ölçümün cümlesiyle gösterilir.

Yatırım tavsiyesi değildir.
