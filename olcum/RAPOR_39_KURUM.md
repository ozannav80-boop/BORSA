# Rapor 39: KURUM motoru (sıfırdan, tek kararlı motor)

Üretim: 22.12.2026 · betikler: `python -m olcum.kurum_testi`, `python -m olcum.kurum_ayrinti`, `python -m olcum.kurum_tarama --gecmis --genis`.
Şartlar sonuçtan önce PLAN.md madde 47'ye yazıldı; ayrı commit'ler: `e6ff790` (T1–T4), `82f0e00` (T5), `7426ee5` (T6). Yatırım tavsiyesi değildir.

## Tek cümle

Motor grafiği tutarlı okuyor, yazdığı yüzdelerin üçü geçmişte doğru çıktı ve "uzak dur" uyarısı işe yaradı; ama **alım kuralı kazandırmadı**, bu yüzden ekranda AL değil GÖZLEM yazar.

## Sınavlar

| Sınav | Sonuç | Ne demek |
|---|---|---|
| T1 bilanço sürprizi | **GEÇMEDİ** | 581 olay, 34 hisse. Son dönemde yalnız 1 iyi olay var: veri yetersiz |
| T2 üç sütunlu puan (güç + kazanç + ucuzluk) | **GEÇMEDİ** | Yalnız göreli güçten kötü; doğrulama ve son sınav ölçülemedi |
| T3 AL kuralı | **GEÇMEDİ** | Rastgele alımdan iyi değil |
| T3 UZAK DUR uyarısı | **GEÇTİ** | Böyle hisseler 20 günde endeksin gerisinde kaldı |
| T4 önce hangi seviye görülür | **GEÇTİ** | Yazılan ihtimal doğru; yön üstünlüğü değildir |
| T5a seviyeye değme ihtimali | **GEÇMEDİ** | Son sınavda sapma 5 puan sınırını aştı; ekranda yazılmaz |
| T5b seviyede dönme / kırma payı | **GEÇTİ** | Yazılan pay doğru; ama güçlü seviye zayıftan belirgin iyi değil |
| T6 olağan hareket alanı | **GEÇTİ** | Kapanışların yaklaşık üçte ikisi alanın içinde kaldı |

### T3 kararın kendisi

1 lira riske ortalama kazanç (R). Kontrol: aynı hisse ve dönemden rastgele gün, aynı stop ve hedef uzaklığı.

|  | Geliştirme (2018–2023) | Doğrulama (2024 – 10.12.2025) | Son sınav (11.12.2025+) |
|---|---|---|---|
| AL sayısı | 558 | 160 | 103 |
| AL ortalama R | −0,05 | −0,04 | −0,29 |
| R %90 aralığı | −0,17 … +0,07 | −0,30 … +0,21 | −0,52 … −0,07 |
| Kontrol R | +0,03 | +0,08 | −0,01 |
| Geri çekilme / kırılım R | +0,04 / −0,12 | −0,17 / +0,05 | −0,27 / −0,32 |
| UZAK DUR: 20 gün, endekse göre | %−1,17 | %−1,52 | %−2,40 |
| Bütün hisseler: 20 gün, endekse göre | %−0,43 | %−0,77 | %−2,20 |

UZAK DUR farkı küçüktür: son sınavda bütün hisselerin ortalamasından yalnız 0,2 puan kötü. "Bu hisse düşecek" değil, "ortalamadan iyi olması için sebep yok" diye okunmalı.

### T1 ve T2

60 gün sonra endekse göre fark:

|  | Geliştirme (2018–2023) | Doğrulama (2024 – 10.12.2025) | Son sınav (11.12.2025+) |
|---|---|---|---|
| Beklentiyi aşan bilanço | %+2,4 (n=142) | %+9,4 (n=16) | %+3,4 (n=1) |
| Beklentinin altında kalan | %−2,2 (n=104) | %+1,9 (n=27) | %+8,0 (n=8) |

Üç sütunlu puan 40 ayda ölçülebildi, hepsi geliştirme dönemindeydi: aylık ortalama getiri %3,57, yalnız göreli güç %4,14. Betik bir ayı saymak için en az 20 hissede kazanç verisi istiyor; **bu 20 eşiği ön kayıtta yazmıyordu**. Doğrulama ve son sınav bu yüzden boş kaldı. Geliştirmede bile yalnız güçten kötü olduğu için sonuç değişmezdi. Kararda yalnız göreli güç kullanılır, bilanço ve ucuzluk Temel sekmesinde bilgi olarak durur.

### T4, T5, T6: yazılan yüzdeler doğru mu

|  | Doğrulama | Son sınav | Şart |
|---|---|---|---|
| T4 ortalama sapma (puan) | 2,1 | 4,6 | ≤ 5 |
| T4 Brier (sabit oran) | 0,465 (0,616) | 0,460 (0,624) | sabit orandan küçük |
| T5a değme sapması | 1,9 | 5,7 | ≤ 5 |
| T5b dönme / kırma sapması | 3,2 | 2,8 | ≤ 5 |
| T6 5 gün: alanın içinde | %71,0 | %67,0 | %63–%73 |
| T6 20 gün: alanın içinde | %67,8 | %63,4 | %63–%73 |

Güçlü seviye zayıftan +2,2 / +4,3 / +2,7 puan daha çok döndü (üç dönem). Şart her dönemde en az 3 puandı; tutmadı. Fiyat bir seviyeye geldiğinde kırıp geçmesi (yaklaşık %52–65) dönmesinden (yaklaşık %32–40) daha sıktır. T6 20 gün son sınavda sınırın hemen üstünde kaldı.

## Ayrıntılı karne (AL kuralı işlem gibi yapılsaydı)

Yalnız tarif içindir, yeni bir geçme şartı değildir. Masraf ve kayma dahildir.

|  | Geliştirme (2018–2023) | Doğrulama (2024 – 10.12.2025) | Son sınav (11.12.2025+) |
|---|---|---|---|
| İşlem | 560 | 165 | 104 |
| Kazanma oranı | %41,6 | %38,2 | %26,0 |
| Ortalama kazanç / kayıp | %+7,8 / %−6,0 | %+8,4 / %−5,1 | %+9,2 / %−6,5 |
| Kâr çarpanı | 0,92 | 1,02 | 0,50 |
| Beklenti (R) | −0,055 | −0,010 | −0,279 |
| Toplam getiri (endeks) | %−19 (%+554) | %−11 (%+38) | %−19 (%−3) |
| En büyük düşüş (endeks) | %−30 (%−30) | %−25 (%−21) | %−23 (%−29) |
| Sharpe (endeks) | −0,31 (+1,28) | −0,58 (+0,79) | −1,78 (+0,01) |
| Sortino (endeks) | −0,47 (+2,02) | −0,90 (+1,16) | −2,26 (+0,02) |

Piyasa koşuluna göre: endeks 200 gün ortalamasının altında: R +0,01 (kontrol +0,08, n=205); endeks 200 gün ortalamasının üstünde: R −0,10 (kontrol +0,02, n=624). Hisselerin %42 kadarında toplam sonuç artı. İşlem sayıları sınav tablosundan biraz fazladır, çünkü kontrol günü bulunamayan işlemler de sayıldı.

### Eşikler oynatılınca

Her ayar: ortalama R (kontrol R). Amaç en iyisini seçmek değil, sonucun tek bir eşiğe bağlı olup olmadığını görmektir. **Hiçbir ayar üç dönemde birden kontrolü geçmedi**; tek tek dönemlerde geçenler oldu ve bunlardan kural çıkarılmadı.

| Ayar | Geliştirme (2018–2023) | Doğrulama (2024 – 10.12.2025) | Son sınav (11.12.2025+) |
|---|---|---|---|
| asıl | −0,05 (+0,03) | −0,01 (+0,08) | −0,28 (−0,01) |
| kazanç/risk en az 1,2 | −0,06 (+0,04) | +0,00 (+0,06) | −0,26 (+0,03) |
| kazanç/risk en az 2 | −0,10 (+0,07) | +0,03 (+0,03) | −0,39 (+0,18) |
| hacim şartı 1,0 | −0,07 (+0,02) | +0,00 (+0,09) | −0,31 (+0,03) |
| hacim şartı 1,5 | −0,06 (+0,03) | −0,10 (+0,11) | −0,27 (+0,10) |
| uzama sınırı 2 | −0,07 (+0,03) | −0,02 (+0,10) | −0,24 (+0,05) |
| uzama sınırı 3 | −0,05 (+0,02) | +0,03 (+0,07) | −0,30 (+0,03) |
| en güçlü yarı | −0,03 (+0,04) | −0,09 (+0,03) | −0,14 (−0,02) |
| en güçlü beşte bir | −0,03 (+0,05) | +0,06 (+0,12) | −0,23 (+0,05) |
| seviye puanı 1,0 | −0,08 (+0,05) | +0,12 (+0,10) | −0,18 (−0,01) |
| seviye puanı 2,5 | +0,03 (+0,04) | +0,08 (+0,04) | −0,09 (+0,06) |

## Ek ölçümler (PLAN.md 49, ön kayıt `19614ee`)

**T7 benzer günler: GEÇMEDİ.** Bugüne en çok benzeyen 200 geçmiş günde hissenin endeksi geçme payı, ihtimal olarak kullanılabilir mi?

|  | Doğrulama | Son sınav | Şart |
|---|---|---|---|
| Brier (sabit oran) | 0,2461 (0,2441) | 0,2475 (0,2442) | sabit orandan küçük |
| Ortalama sapma (puan) | 3,3 | 5,4 | ≤ 5 |

Herkese aynı oranı söylemekten iyi değil; bu yüzden ekranda "benzer günlerde yüzde kaç yükseldi" yazılmaz.

**Başka zaman dilimleri (yalnız tarif).** Ortalama R (kontrol R), işlem sayısı:

|  | Geliştirme (2018–2023) | Doğrulama (2024 – 10.12.2025) | Son sınav (11.12.2025+) |
|---|---|---|---|
| haftalık mum | +0,40 (+1,06), n=4 | +0,89 (+0,44), n=21 | −0,27 (–), n=5 |
| en çok 10 gün | −0,11 (+0,01), n=580 | −0,04 (−0,01), n=165 | −0,27 (−0,03), n=104 |
| en çok 40 gün | −0,02 (+0,03), n=540 | −0,01 (+0,08), n=165 | −0,25 (+0,02), n=101 |

Haftalık mumda işlem sayısı hüküm vermeye yetmez. Tutma süresini değiştirmek sonucu düzeltmedi.

**Yıl yıl (AL kuralı):**

| Yıl | İşlem | R | Kontrol R |
|---|---|---|---|
| 2018 | 68 | −0,57 | +0,03 |
| 2019 | 76 | −0,21 | +0,10 |
| 2020 | 124 | +0,35 | −0,05 |
| 2021 | 104 | +0,02 | −0,02 |
| 2022 | 98 | −0,03 | +0,11 |
| 2023 | 90 | −0,20 | +0,05 |
| 2024 | 95 | +0,11 | +0,01 |
| 2025 | 73 | −0,11 | +0,15 |
| 2026 | 101 | −0,33 | +0,00 |

Kural 9 yılın yalnız 3 tanesinde (2020, 2021, 2024) rastgele alımdan iyiydi.

## Tarama: çelişki denetimi

En likit 100 hisse ile BIST 50'nin birleşimi (103 hisse), her birinde bugün ve 12 geçmiş gün: **1.339 analiz**. Her analizde denetlenenler: destek ve dirençlerin sırası ve genişliği, stop/giriş/hedef sırası, risk oranı, yorumdaki her fiyatın motorda karşılığı, karar ile yorumun uyumu, kelime sayısı, "nan/None" yazısı.

İlk taramada bulunup düzeltilenler: yorum ve kartta farklı stop (TUPRS: 334,75 ve 332,50); sıfıra bölme (KGYO); yuvarlama yüzünden iç içe geçen bölgeler (BTCIM, KGYO); çok az oynayan hissede anlamsız plan (artık "veri yetersiz"); endekse göre çok güçlü ve dipleri yükselen THYAO'ya "yatay" denmesi; %+144 uzaktaki dirence yakınmış gibi davranılması (BTCIM); eski kanal kırılımının haber gibi yazılması; kaynakta eksik olan son günün sessizce atlanması. Son taramada sorun kalmadı. Bu, denetimin aradığı türden hata kalmadı demektir; her hata yakalandı demek değildir.

## Eski ve yeni motor (50 hisse, 18.12.2026 kapanışı)

| | Yeni: BEKLE | Yeni: GÖZLEM | Yeni: UZAK DUR |
|---|---|---|---|
| **Eski: BEKLE** | 7 | 2 | 16 |
| **Eski: UZAK DUR** | 1 | 0 | 24 |

- 50 hissenin 17'sinde UZAK DUR kararı ayrışıyor. Ana neden: yeni motor ana yön aşağıysa doğrudan uzak dur diyor.
- Hiçbir hissede biri "şartlar tamam" derken öbürü UZAK DUR demiyor. Ayrışma Teknik ekranında nedeniyle yazılır.
- Yakın ve kazancı riskine değer görünen yer: yeni motorda 41 hissede, eskide 21 hissede var. Ortanca uzaklık %2,1 (eski %4,1), en uzağı %4,7 (eski %9,4). Yakın olması daha kazançlı olduğu anlamına gelmez; UZAK DUR denen hissede bu yerler yalnız haritadır.
- Eski motorun kararı geçmişte ölçülmemişti; bu yüzden "yeni motor daha kazançlı" denemez.

## Sınırlar

- Evren o ayın en çok işlem gören hisselerinden kuruldu, ama borsadan çıkmış hisselerin verisi eksik (hayatta kalma yanlılığı tam giderilemedi).
- Ölçümde göreli güç likit 100 içinde, ekranda BIST 50 içinde hesaplanır; ikisi birebir aynı sıra değildir.
- Doğrulama ve son sınav dönemleri bu projede önceden defalarca kullanıldı. Geçen sonuçlar bile ancak canlı kayıtla kesinleşir.
- Hacim profili günlük/saatlik mumdan yaklaşıktır; emir defteri ve gerçek para akışı verisi yoktur.
- Formasyon, uyumsuzluk, likidite ve FVG/emir bloğu okumaları karara girmez; kazandırdıkları gösterilmedi.
- Temel veri Yahoo Finance'ten gelir, BIST 50 ile sınırlıdır; geçmiş anlık görüntüsü olmadığı için Temel puanı geçmişte sınanamadı.

## 100 puanlık değerlendirme

Puanı motoru yazan verdi, bağımsız bir denetçi değil; bu yüzden kanıtı olmayan yerde puan kırıldı.

| Kategori | Puan | Dayanak | Neden tam değil |
|---|---:|---|---|
| Matematiksel doğruluk | 14 / 15 | RSI, ATR, MACD, ADX, Bollinger, CMF, MFI, Kaufman, VWAP, hacim profili ve risk oranı ikinci bir formülle karşılaştırılıyor (`test_kurum_matematik.py`) | Trend çizgisi ve formasyon geometrisi böyle karşılaştırılmadı |
| Grafik okuma ve piyasa yapısı | 11 / 15 | Geleceği görmeme testi, onaylı ve onaysız uç ayrımı, yapay serilerde doğru yön | Okumalar gerçek bir analistin işaretlediği grafiklerle karşılaştırılmadı |
| Destek ve direnç | 6 / 10 | Dönme ve kırma payı doğru (T5b); yakın yerler gösteriliyor | Güçlü seviye zayıftan belirgin iyi değil, değme ihtimali sınavı geçmedi |
| Merkezi karar motoru | 8 / 15 | Tek karar, çelişki açıklaması, UZAK DUR sınavı geçti | **Alım kuralı kazandırmadı** (T3) |
| Analist yorumu | 11 / 15 | 40–55 kelime, yorumdaki her fiyat motorda var, 1.339 analizde çelişki çıkmadı | Kullanıcı okuyup değerlendirmedi; kalıplar yer yer benzer |
| Risk ve senaryolar | 8 / 10 | Stop, hedef, masraf, kayma, lot ve en çok kayıp; dört senaryo | Planlar kazandırdığını göstermedi |
| İstatistik ve geçmiş test | 8 / 10 | Önceden yazılmış şartlar, üç dönem, kontrol grubu, eşik oynatma, geçmeyenler yazılı | Borsadan çıkan hisseler eksik, dönemler önceden kullanılmıştı |
| Yazılım ve testler | 4 / 5 | Ayrı modüller, otomatik testler, saniyenin altında analiz | Eski motorlar da duruyor, aynı ekranda birden çok okuma var |
| Veri güvenilirliği | 3 / 5 | Eksik gün, açık mum ve sıçrama denetimi | Tek ücretsiz kaynak; son kapanışı geç verebiliyor |
| **Toplam** | **73 / 100** | | |

En çok puan kaybettiren şey eksik gösterge değil, alım kuralının kanıtlanamamasıdır. Bunu daha çok gösterge eklemek değil, canlı kayıt çözer.

## Canlı kayıt

`kurum_defteri.csv` (PLAN.md madde 48, ön kayıt `08000e4`): akşam görevi her gün 50 hissenin kararını yazar. En az 30 sonuç ve 8 hafta dolmadan hüküm verilmez.
