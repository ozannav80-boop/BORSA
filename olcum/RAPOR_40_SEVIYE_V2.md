# Rapor 40: seviye motoru v2, anlık veri ve grafik denetimi

Üretim: 22.12.2026 · betik `python -m olcum.kurum_v2` · ön kayıt `35e1754` (PLAN.md 50). Yatırım tavsiyesi değildir.

## Tek cümle

TUPRS'ta 350 çevresi gibi ara seviyeler artık görülüyor, ama ölçüm açık: **destek ve dirençler, aynı uzaklığa rastgele konan çizgilerden daha iyi tutmuyor.** Harita olarak kullanılır, tek başına alım nedeni değildir.

## 1. Eski grafikte bulunan hatalar ve çelişkiler

| Sorun | Bulgu | Düzeltme |
|---|---|---|
| Fiyat başlığı eski | Yahoo günlük tabloda son kapanışı boş veriyordu; başlık 347,50 (18.12) derken gerçek son 351,00 (21.12) idi | Gün içi veriden tamamlanıyor, saati yazılıyor |
| Eksende ölçek yanılsaması | Sağdaki etiketler çakışınca gerçek yerinden kaydırılıyordu; 361,75 ile 362,49 yan yana, 347,50 yanlış yükseklikteydi | Eksende yalnız son fiyat ve tek senaryonun fiyatları var; sıkışan yazı bölgesine çizgiyle bağlı |
| İki bölümde farklı ortalama | Teknik ham fiyatla (200 günlük 309,19), önceki Özet temettü düzeltmeli fiyatla hesaplıyor | İkisi de kendi içinde doğru; önceki Özet değiştirilmedi, fark sürüyor. Ayrışırlarsa Teknik esas alınır |
| Yukarı hedef ile aşağı yapı etiketleri birlikte | Ana yön yukarı, günlük yapı aşağıydı; ikisi aynı anda eşit güçte çiziliyordu | Tek birincil senaryo + bir ikincil koşul; ana yön aşağıysa birincil hedef yukarı olamaz |
| "Döner %X, kırar %Y" | Sayım doğru, ama rastgele çizgide de aynı | Grafikten kalktı; tabloda yöntemi ve bu sonuç yazıyor |
| Ara seviyeler yok | Yalnız iki yanında 5 mum olan dönüşler sayılıyordu; yakındaki güçlü bölge ötekini siliyordu | Ara dönüş ve hacim yığılması eklendi, boşluk 0,75 yerine 0,35 ATR |
| Karışıklık | 5 ortalama + 11 seviye + yapı + göstergeler birlikte açıktı | Sade görünüm; bütün katmanlar düğmede |

## 2. Katman önceliği

- **Her zaman açık:** mumlar, yakın seviyeler (her yanda 2 + ilk güçlü), tek senaryo, 50 ve 200 günlük ortalama, hacim, RSI.
- **Bir tık uzakta:** uzak seviyeler, 20/100 günlük, Kaufman 21, Bollinger, MACD, trend çizgisi, kanal, formasyon.
- **Yalnız inceleme için (kazandırdığı kanıtlanmadı):** BOS / CHoCH, hacim profili, VWAP, likidite, akıllı para.

## 3. Yerleşim ve anlatım kuralları

1. Grafikte tek kalın ok olur; ters koşul ince, gri ve tek yazıdır.
2. Seviye yazıları fiyat sırasını hiç bozmaz; sıkışırsa aralık açılır ve ince çizgiyle bağlanır. Öteki yazılar boş yer bulamazsa çizilmez.
3. Kalıp: **EĞER** [günlük kapanış + hacim koşulu] **İSE** [bakılacak yerler]. **İPTAL:** [fiyat] ötesinde günlük kapanış.
4. Kazanç/risk masraf dahil iki sayıdır: ilk hedefe ve iki hedefe yarı yarıya. İlk hedef tek başına dar ise gizlenmez.
5. Zaman dilimi (günlük) ve süre (en çok 20 işlem günü) hep yazılır. Pay yalnız sınavı geçen tablodan ve "yalnız uzaklığa bağlı" notuyla verilir.
6. Bitmemiş mum çizilir ve "gün bitmedi" yazar; seviye, ortalama ve karar son kapanıştandır.

## 4. Veri tutarlılığı kontrol listesi

`kurum/saglama.py`; her açılışta çalışır, ekranda görünür, kalan madde uyarı çıkarır. Taramada 1.339 analizin hepsinde de koşar.

1. Başlıktaki fiyat ile son mum aynı seriden · 2. Ortalamalar mumlardan yeniden hesaplanınca aynı · 3. Ortalamalar kendi döneminin en düşük–en yüksek aralığında · 4. Mumlar geçerli · 5. Yalnız kapanmış günlük mum ·
6. Direnç üstte, destek altta ve sıralı · 7. Seviyeler bir yıllık fiyat ölçeğinde ve geçerli fiyat adımında · 8. Stop < giriş, hedef 1 ≤ 2 < 3 · 9. Kazanç/risk elle hesapla aynı · 10. Tek birincil senaryo ve kararla aynı yön ·
11. İptal fiyatı doğru yanda · 12. Paylar 100 ediyor ve sınavı geçmiş · 13. Boş ya da sonsuz değer yok.

İlk koşuda iki açık yakaladı: dipteki hissede senaryonun boş kalması ve ölçek sınırının fazla dar olması. İkisi de düzeldi.

## 5. Ölçüm

| | Geliştirme | Doğrulama | Son sınav | Sonuç |
|---|---|---|---|---|
| T8a dönme/kırma tablosunun sapması (puan) | – | 3,0 | 2,7 | GEÇTİ (≤ 5) |
| T8b güçlü − zayıf (puan) | 1,6 | 1,9 | 1,4 | GEÇMEDİ (≥ 3) |
| **T8c** gerçek bölgede dönme | %36,7 | %37,5 | %36,1 | |
| T8c rastgele çizgide dönme | %36,7 | %38,2 | %36,0 | **GEÇMEDİ** (≥ 2 puan fark) |
| v1: gerçek / rastgele | %35,9 / %35,9 | %36,5 / %36,8 | %35,1 / %34,9 | aynı |
| T8d AL kuralı R (kontrol) | −0,04 (+0,10) | −0,05 (+0,07) | −0,34 (+0,15) | GEÇMEDİ |

UZAK DUR uyarısı seviyeye bağlı değildir ve yine geçti. Önce hangi seviye görülür tablosu (T4) da geçti.

**Ne demek:** Daha çok seviye eklemek grafiği daha anlaşılır yapar, kazandırmaz. Fikir TUPRS'ın güncel grafiğinden doğdu; sınav bütün evrende yapıldı.

## 6. Puan

Kendi puanım yine 73 / 100. Veri 3'ten 4'e çıktı (anlık tamamlama, 13 maddelik kontrol). Destek/direnç 6'dan 5'e indi: rastgele çizgi sınavı ilk kez yapıldı ve geçilemedi.
