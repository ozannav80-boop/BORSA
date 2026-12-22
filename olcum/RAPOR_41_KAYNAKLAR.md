# Rapor 41: hangi çizgi gerçekten tutuyor, YouTube analistiyle karşılaştırma, şartname ikinci okuma

Üretim: 22.12.2026 · betik `python -m olcum.kaynak_testi` · ön kayıt `4de0c69` (PLAN.md 51). Yatırım tavsiyesi değildir.

## Tek cümle

Motorun göstergeleri analistin TradingView ekranıyla aynı; ama 19 çizgi türünün **hiçbiri**, Kaufman dahil, aynı uzaklığa konan rastgele çizgiden belirgin iyi tutmadı.

## 1. Kaufman önemli mi?

Hayır. Analistin sarı çizgisi Kaufman 21'dir; fiyata göre hızı değişen bir ortalamadır. Bu projede iki kez sınandı: RAPOR_36'da üstüne çıkış ve altına iniş sinyali geçmedi, burada destek/direnç olarak da geçmedi
(rastgele çizgiye göre +0,4 / −1,0 / −2,2 puan). Analistle aynı dili konuşmak için grafikte durur, karara girmez.

## 2. Çizgi çizgi sınav

Sayılar: fiyat o çizgiye değince dönme payı, aynı uzaklıktaki rastgele çizgiden kaç puan farklı. Geçmek için üç dönemde de en az +2 gerekiyordu.

| Çizgi | 2018–2023 | 2024–2025 | Son bir yıl | En az olay | Sonuç |
|---|---|---|---|---|---|
| 200 günlük ortalama | +0,1 | +0,3 | +3,1 | 482 | geçmedi |
| haftalık dönüş | +0,6 | +0,9 | +0,0 | 2558 | geçmedi |
| 20 günlük ortalama | +0,1 | +0,0 | +0,5 | 1203 | geçmedi |
| ara dönüş (2 mum) | −0,1 | +1,1 | +1,3 | 3078 | geçmedi |
| büyük dönüş (5 mum) | −0,2 | +0,6 | +0,8 | 2966 | geçmedi |
| hacim yığılması | +0,2 | +1,5 | −0,4 | 1060 | geçmedi |
| yuvarlak sayı | −0,9 | +0,4 | +2,1 | 1959 | geçmedi |
| geçen ayın en yükseği / düşüğü | −0,9 | −0,3 | +0,1 | 1408 | geçmedi |
| en çok işlem gören fiyat | −1,0 | +3,5 | +1,5 | 577 | geçmedi |
| geçen haftanın en yükseği / düşüğü | −1,2 | +0,6 | −0,4 | 2301 | geçmedi |
| son günün en yükseği / düşüğü | −0,1 | −0,9 | −1,4 | 2333 | geçmedi |
| bir yılın zirvesi / dibi | −1,4 | −1,1 | −1,8 | 584 | geçmedi |
| geri alma oranı (%38 / 50 / 62) | +1,1 | +0,6 | −1,9 | 1414 | geçmedi |
| Bollinger alt bandı | −1,1 | −1,9 | +1,2 | 877 | geçmedi |
| 50 günlük ortalama | −0,3 | −0,1 | −1,9 | 836 | geçmedi |
| 100 günlük ortalama | −0,9 | −1,2 | −2,0 | 606 | geçmedi |
| **Kaufman 21** | +0,4 | −1,0 | −2,2 | 1192 | geçmedi |
| trend çizgisi | −1,9 | −0,2 | −2,6 | 797 | geçmedi |
| Bollinger üst bandı | +0,2 | −1,3 | −3,9 | 919 | geçmedi |

Tek dönemde iyi görünenler var (en çok işlem gören fiyat 2024–2025'te, 200 günlük son yılda), ama 19 çizgi sınanınca bu beklenir; üç dönemde tutmadıkları için ağırlıkları artırılmadı.
Ön kayda uygun olarak **seviye motorunun ağırlıkları artık değiştirilmeyecek.** Çizgi ne işe yarar: nerede karar vereceğini, stopu ve vazgeçme yerini önceden belirlemeye. Fiyatın oradan döneceğini söylemez.

## 3. YouTube analistiyle karşılaştırma

Kullanıcının gönderdiği görüntüler (9, 10 ve 21 Aralık 2026) kullanıldı.

- **Göstergeler:** TUPRS, ENJSA, ASELS ve BIMAS'ta ekranda okunan 44 değer (ortalamalar, Kaufman, Bollinger, RSI, MACD) motorla aynı. Artık otomatik test (`test_tradingview_ile_ayni`).
- **Trend çizgisi:** ASELS'te elle çizdiği düşen çizgi 21 Aralık'ta yaklaşık 366,5; motorun kendiliğinden bulduğu 371,5 (fark %1,4).
- **Seviyeler:** Çizdiği ya da imleçle gösterdiği 10 seviyenin 8'i motorun bölgelerinin 0,25 ATR yakınında (v1'de 5). Harita sık olduğu için rastgele bir fiyatın da isabet payı ortalama %76; yani **bu, doğruluk kanıtı sayılmaz.**
- **Kaçırılan:** EUPWR 27,60. Hisse bir yılın dibindeydi, motor daha eskiye bakmıyordu. Artık bir yıldan eski haftalık dönüşler ara seviye olarak ekleniyor (26,10–27,30 bulundu). Yalnız haritadır, plan kurulmaz.
- **Asıl fark okumadaydı:** Analist önce ortalamalara bakıyor, sonra neden-sonuç kuruyor. "Analist anlatıyor" bölümü bu düzende yazıldı; grafikte "Analist" düğmesi onun çizgilerini açar.

## 4. Şartname ikinci okuma: ilk sayımda gözden kaçanlar

İlk denetimde "yapıldı" saydığım altı şey eksikti ya da yüzeyseldi; tamamlandı:

| Bölüm | Eksik | Şimdi |
|---|---|---|
| 3.13 | Saatlik düşüş düzeltme mi, bozulma mı ayrımı yoktu | Günlük yapıyı bozan fiyata göre söyleniyor |
| 3.4, 3.9 | Fitil tepkisi ve kırılma sayısı seviyede yoktu | Tabloda "geldi / tepki / kırıldı", yazıda iğne sayısı |
| 3.3 | Tepe/dip etiketi en küçük farkta bile değişiyordu | 0,15 ATR'den küçük fark "eşit" |
| 4 | Karar sıralaması görünmüyordu | "Motor bu karara nasıl geldi?" 13 adım |
| 6 | Kalibrasyon tablosu yalnız dosyadaydı | Ekranda: yazılan yüzde ve gerçekte olan |
| 7 | Yorum kısa cümle dizisiydi | Neden-sonuç kuran 1 dakikalık anlatım |

Kısmen: **sektör endeksi** artık bankalar (BIST Banka) ve sanayi (BIST Sınai) için var; Yahoo ötekilerin geçmişini vermiyor. **Veri kaynağı:** günlük fiyat 60 dakikalık akışla karşılaştırılıyor, ama ikisi de Yahoo'dan; bağımsız ikinci kaynak hâlâ yok.
Yapılamayan: borsadan çıkmış hisselerin geçmişi.

## 5. Puan: 76 / 100

Matematik 14 → 15 (TradingView ile aynı), grafik okuma 11 → 12 (ilk kez gerçek bir analistle karşılaştırıldı), yorum 11 → 12 (neden-sonuç anlatım). Destek/direnç 5, karar 8 olarak kaldı: ikisi de ancak geçmiş ya da canlı sınavla artar.
Puanı motoru yazan verdi.
