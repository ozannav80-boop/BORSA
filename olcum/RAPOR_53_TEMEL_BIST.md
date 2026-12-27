# Rapor 53: Yüksek temel puanlı BIST hissesi daha çok kazandırdı mı?

Veri sonu: 2026-12-25 · betik `python -m olcum.temel_bist_testi olc` · ön kayıt `33a6cdb` (PLAN.md 62). Yatırım tavsiyesi değildir.

**Hayır.** Ne en yüksek puanlı beşte bir ne de "İyi şirket, fiyatı benzerlerinden ucuz" başlığı üç dönemin üçünde de öndeydi. Temel puan şirketi tanımak içindir; tek başına alım nedeni değildir.

Her ay sonu, o günün en çok işlem gören 100 BIST hissesi (273 ayrı hisse, ayda ortanca 96 puanlı). Bilanço, yasal son açıklama gününden sonra bilinir sayıldı. Ertesi açılışta alınır, 6 ay tutulur; masraf dâhil. Farklar aylık puandır.

## T21: temel puanı en yüksek beşte bir — **GEÇMEDİ**

| Seçim ayları | Ay | Seçilenler (aylık) | 100 hissenin ortalaması | BIST 100 | Ortalamaya göre | BIST 100'e göre (temettüsüz) | En düşük beşte bire göre |
|---|---|---|---|---|---|---|---|
| 01.2018–06.2020 | 28 | %+1,91 | %+2,68 | %+1,09 | **−0,77** | +0,55 | −2,23 |
| 07.2020–02.2023 | 32 | %+5,50 | %+5,28 | %+5,83 | **+0,22** | −0,60 | +0,33 |
| 05.2024– | 31 | %+0,14 | %−0,53 | %+0,47 | **+0,67** | −0,50 | +0,76 |

- Ortalamaya göre farkın %90 aralığı −0,60 … +0,65 puan. Bir ayda ortanca 20 hisse. En büyük düşüş (ay sonlarıyla) %−33,0, BIST 100 %−25,5.
- Yıllık: seçilenler %31,8, 100 hissenin ortalaması %30,1, BIST 100 (temettüsüz) %31,3.

## T22: "İyi şirket, fiyatı benzerlerinden ucuz" — **GEÇMEDİ**

| Seçim ayları | Ay | Seçilenler (aylık) | 100 hissenin ortalaması | BIST 100 | Ortalamaya göre | BIST 100'e göre (temettüsüz) |
|---|---|---|---|---|---|---|
| 01.2018–06.2020 | 28 | %+2,17 | %+2,68 | %+1,09 | **−0,51** | +0,81 |
| 07.2020–02.2023 | 32 | %+5,52 | %+5,28 | %+5,83 | **+0,24** | −0,62 |
| 05.2024– | 31 | %−0,83 | %−0,53 | %+0,47 | **−0,30** | −1,46 |

- %90 aralık −0,85 … +0,54 puan. Bir ayda ortanca 8, en az 3 hisse.

## T23: ana yönü aşağı olanı almamak — **KATMIYOR**

T21'e göre −0,13 / +0,23 / +0,08 puan. Seçilenlerin %23,5 kadarında ana yön aşağıydı.

## Tarif (şarta girmez, kurala çevrilmez)

100 hissenin ortalamasına göre aylık fark, puan.

| Seçim | 01.2018–06.2020 | 07.2020–02.2023 | 05.2024– |
|---|---|---|---|
| puan dilimi 1 | +1,47 | −0,11 | −0,09 |
| puan dilimi 2 | +0,03 | +0,22 | −1,25 |
| puan dilimi 3 | −0,40 | +0,29 | +0,08 |
| puan dilimi 4 | −0,31 | −0,68 | +0,39 |
| puan dilimi 5 | −0,77 | +0,22 | +0,67 |
| yalnız şirket (fiyatsız not) en iyi beşte bir | −0,66 | −0,20 | +0,76 |
| yalnız ucuz | −0,29 | +0,45 | +0,30 |
| F-Skoru ≥ 7 | −0,83 | −0,10 | +0,24 |

2018–2020'de en düşük puanlılar en çok yükselenlerdi; sonraki iki dönemde yüksek puan biraz öndeydi. Bu tabloya bakıp ağırlık değiştirilmez.

## Sınırlar

- **Önyargı (hayatta kalma):** borsadan çıkan şirketler yok. Bu, zayıf şirketleri olduğundan iyi gösterebilir; 2018–2020 farkının bir bölümü bundan olabilir.
- 31.03.2023 – 30.04.2024 arasında seçim yapılmadı: o ayların bilançoları kaynakta yalnız sonradan enflasyona göre yeniden yazılmış hâliyle var. İlk iki ayda (01–02.2018) geçmiş dönem eksikliğinden puan hesaplanamadı.
- Bilançolar gerçekte daha erken açıklanmış olabilir; burada hep yasal son günden sonra kullanıldı.
- Şirket türü ve iş kolu bugünküdür. Bankalar Birliği ölçüleri geçmişte olmadığı için bankalarda boş kaldı.
- Kontrol: o gün açıklanan ara dönem kârına geri çevirme 1.282 örneğin %93 kadarında %1 içinde tuttu. Portföy kodu kullanılmadan yapılan ayrı hesapta üç dönemin işaretleri aynı çıktı.
