# Rapor 51: İyi şirketi ucuzken almak endeksi geçti mi, teknik alım yeri buna bir şey kattı mı? (ABD)

Veri sonu: 2026-12-24 · betik `python -m olcum.birlesik_testi olc` · ön kayıt `a556a56` (PLAN.md 60). Yatırım tavsiyesi değildir.

**Hayır.** Panelin "İyi şirket, fiyatı benzerlerinden ucuz" dediği hisseler ilk iki dönemde hem benzerlerinin ortalamasının hem S&P 500'ün gerisinde kaldı; yalnız 2022–2026'da öndeydi. Teknik süzgeç ve teknik alım yerini beklemek de her dönemde işe yarayan bir katkı vermedi.

Her ay sonu, o gün piyasa değeri en büyük 300 ABD şirketi (toplam 564 ayrı şirket, 179 ay). Yalnız o güne kadar SEC'e verilmiş bildirimler. Ertesi açılışta alınır, 6 ay tutulur; masraf ve temettü dâhil.

## T18: iyi + ucuz — **GEÇMEDİ**

| Dönem | Seçilenler (aylık) | 300 şirketin ortalaması | S&P 500 | Ortalamaya göre | S&P 500'e göre |
|---|---|---|---|---|---|
| 2012–2016 | %+0,98 | %+1,13 | %+1,13 | **−0,15 puan** | −0,15 puan |
| 2017–2021 | %+1,21 | %+1,36 | %+1,51 | **−0,15 puan** | −0,30 puan |
| 2022–2026 | %+1,23 | %+0,82 | %+0,95 | **+0,40 puan** | +0,27 puan |

- Ortalamaya göre aylık farkın %90 aralığı −0,16 … +0,24 puan: sıfırı içeriyor, yani şanstan ayırt edilemiyor.
- Yıllık getiri: seçilenler %13,2, 300 şirketin ortalaması %13,0, S&P 500 %14,3.
- En büyük düşüş (ay sonlarıyla): seçilenler %−24,3, S&P 500 %−23,9. Bir ayda ortanca 43 hisse seçildi.

## T19: teknik bir şey katıyor mu?

T18'e göre aylık fark, puan. Şart: üç dönemde de en az +0,10.

| | 2012–2016 | 2017–2021 | 2022–2026 | Sonuç |
|---|---|---|---|---|
| a) Ana yönü aşağı olanı alma | −0,07 | −0,10 | +0,22 | **KATMIYOR** |
| b) Teknik alım yerini bekle (en çok 63 gün) | +0,17 | +0,22 | −0,16 | **KATMIYOR** |

- Alım kuralı seçimlerin yalnız %25 kadarında çalıştı. Öteki %75 hiç alınmadı, para S&P 500'de kaldı; b satırındaki ilk iki artı büyük olasılıkla bundandır (o yıllarda S&P 500 seçilenlerden iyiydi).
- **Beklemek daha ucuza aldırmadı:** kural çalıştığında giriş fiyatı, hemen almaya göre ortalama %4,1 daha yüksekti; yalnız %29 kadarında daha ucuza alındı.
- Seçilenlerin %31 kadarında ana yön zaten aşağıydı: ucuz hisse çoğu kez düşmüş hissedir.

## Tarif: neyin payı var? (şarta girmez, kurala çevrilmez)

300 şirketin ortalamasına göre aylık fark, puan.

| Seçim | 2012–2016 | 2017–2021 | 2022–2026 |
|---|---|---|---|
| yalnız iyi | −0,08 | +0,19 | +0,12 |
| yalnız ucuz | −0,01 | −0,24 | +0,16 |
| F-Skoru ≥ 7 | −0,11 | +0,14 | +0,06 |
| puan dilimi 1 (en düşük) | +0,05 | −0,19 | −0,12 |
| puan dilimi 2 | +0,05 | −0,17 | −0,13 |
| puan dilimi 3 | +0,08 | −0,02 | +0,13 |
| puan dilimi 4 | −0,04 | +0,11 | +0,01 |
| puan dilimi 5 (en yüksek) | −0,15 | +0,28 | +0,14 |

Yüksek puan 2017'den sonra biraz önde, 2012–2016'da geride. Bu tabloya bakıp yeni kural yazılmaz; o ancak yeni ön kayıtla ve ileriye dönük kayıtla sınanır.

## Sınırlar

- **Önyargı (hayatta kalma):** batan ve satılan şirketlerin fiyatı yok. Bu ucuz hisseyi olduğundan iyi gösterir; buna rağmen geçmedi.
- Panelde Yahoo'nun tamamladığı satırlar (bazı borç, nakit, brüt kâr) geçmişte boş kaldı; F-Skoru 2012'de şirketlerin yaklaşık dörtte birinde hesaplanamadı.
- Sektör ve şirket türü bugünküdür. Altı aydan eski bilançosu olan şirket o ay ölçülmedi (200 gün; ön kayıtta yazmıyordu).
- Para SPY'de beklerken masraf yazılmadı: bekleyen kolu biraz kayırır.
- Sonuç yalnız büyük ABD şirketleri içindir. **BIST'te sınanmadı:** bunun için her bilançonun açıklandığı gün gerekir; elimizde yalnız az sayıda hisse için var (RAPOR_39).
- Kontrol: portföy kodu kullanılmadan yapılan ayrı hesap aynı işareti ve yakın büyüklüğü verdi (−0,09 / −0,14 / +0,39 puan).
