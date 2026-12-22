# KURUM motoru: şartname izleme listesi

Kullanıcının 21.12.2026 gecesi verdiği uzun istek (18 bölüm) buradan izlenir. Kod `kurum/`, ölçüm `olcum/kurum_testi.py`, ön kayıt PLAN.md madde 47.
Kurallar: eski motor ve hiçbir özellik silinmez; sahte veri, uydurma yüzde, zorla AL/SAT yok; GitHub'a gönderilmez.
İşaret: [x] bitti ve denendi · [~] kısmen · [ ] başlanmadı

- [x] 1-2 Mevcut sistemin denetimi (çalışan parçalar yeniden kullanıldı: gostergeler, piyasa_yapisi, maliyet, rejim.hizala)
- [x] 3.1 Veri motoru `veri_motoru.py`: hatalı mum, açık mum, güncellik, sıçrama, fiyat adımı
- [x] 3.2 Rejim `rejim.py`: dokuz koşul + rejime göre ağırlık
- [x] 3.3 Yapı `yapi.py`: HH/HL/LH/LL, BOS, CHoCH, MSS, iç/ana yapı, başarısız kırılım, geri test, onaysız uç
- [x] 3.4 Destek/direnç `teknik.py` + `seviye.py`: güç, rol değişimi, hacim, kalma süresi, haftalık karşılık, geçerlilik, gerekçe
- [x] 3.5 Trend · 3.6 Momentum · 3.7 Hacim · 3.11 Oynaklık · 3.14 Göreli güç `gucler.py`
- [x] 3.8 Hacim profili · 3.9 Likidite · 3.10 Akıllı para `bolgeler.py`
- [x] 3.12 Formasyon ve mum `formasyon.py` · 3.13 Zaman dilimleri `zaman.py`
- [x] Kurum masası: genişlik, rotasyon, beta, olağan bant `piyasa.py`
- [x] 4 Merkezi karar `karar.py` + `motor.py`
- [x] 5 Risk `risk.py`
- [x] 6 Olasılık `olasilik.py`: yalnız sınavı geçen tablolar ekrana yazılır
- [x] 7-11 Yorum `yorum.py`: 40-55 kelime + 16 bölüm + A/B/C/D senaryoları
- [x] Temel analiz `temel_veri.py`, `temel.py`, `temel_yorum.py` (yalnız BIST 50)
- [x] Grafik `grafik.py`, `grafik.html`
- [x] 12 Ölçüm: `olcum/RAPOR_39_KURUM.md`. **Alım kuralı GEÇMEDİ**, bu yüzden ekranda AL yerine GÖZLEM yazar
- [x] 13-14 Tutarlılık testleri `tests/test_kurum*.py`, tarama `olcum/kurum_tarama.py`
- [x] 15 100 puanlık denetim: 73 / 100 (RAPOR_39)
- [x] 16 Arayüz: hisse sayfasında "Teknik" ve "Temel" ayrı görünümler; eski görünümler duruyor
- [~] 10/10 hedefi: ulaşılmadı. Eksik olan gösterge değil, alım kuralının kanıtı. Canlı defter `kurum_defteri.csv` bunu ölçecek (PLAN.md 48)

## Madde sayımı (22.12.2026)

**252 / 255** madde yapıldı. "Yapıldı" kodda var ve deneniyor demektir; kazandırdığı anlamına gelmez. Sayımı motoru yazan yaptı.

| Bölüm | Yapılan | Not |
|---|---|---|
| 3.1 Veri motoru | 8 / 9 | tek ücretsiz kaynak (Yahoo); ikinci kaynakla karşılaştırma yok |
| 3.2 Piyasa rejimi | 9 / 9 |  |
| 3.3 Piyasa yapısı | 14 / 14 |  |
| 3.4 Destek ve direnç | 19 / 19 | hepsi var; ama güçlü seviyenin daha iyi tuttuğu kanıtlanmadı |
| 3.5 Trend | 11 / 11 |  |
| 3.6 Momentum | 10 / 10 |  |
| 3.7 Hacim | 11 / 11 |  |
| 3.8 Hacim profili | 8 / 8 | yaklaşık hesap, ekranda yazıyor |
| 3.9 Likidite | 8 / 8 | olası bölge |
| 3.10 Akıllı para | 8 / 8 | karara girmez |
| 3.11 Oynaklık | 9 / 9 |  |
| 3.12 Formasyon | 13 / 13 | flama 22.12.2026'da eklendi |
| 3.13 Zaman dilimleri | 5 / 5 |  |
| 3.14 Göreli güç | 6 / 7 | sektör endeksi yerine aynı sektörün BIST 50 hisseleri kullanılıyor |
| 4 Karar motorunun soruları | 10 / 10 | `sorular.py`, 22.12.2026 |
| 5 Risk | 14 / 14 | üçüncü hedef, günlük %10 sınır ve satılabilirlik uyarısı 22.12.2026'da eklendi |
| 6 Olasılık yöntemleri | 10 / 10 | hepsi denendi; benzer günler GEÇMEDİ, ekrana yazılmaz |
| 7 Yorum | 11 / 11 |  |
| 9 Ayrıntılı bölümler | 16 / 16 |  |
| 10 Senaryolar | 4 / 4 | işlem yapmama nedenleri 22.12.2026'da eklendi |
| 12 Geçmiş test | 22 / 23 | borsadan çıkmış hisselerin verisi yok (hayatta kalma yanlılığı) |
| 13 Yazılım | 12 / 12 |  |
| 14 Zorunlu testler | 14 / 14 |  |

İkinci okumada (22.12.2026, RAPOR_41) "yapıldı" sayılan altı maddenin eksik olduğu görüldü ve tamamlandı: saatlik düzeltme/bozulma ayrımı, fitil ve kırılma sayısı,
tepe/dip eşiği, görünür karar zinciri, ekranda kalibrasyon tablosu, neden-sonuç anlatım. Sektör endeksi Banka ve Sınai için eklendi.

Tamamlanamayan üçü de veri ister: ikinci fiyat kaynağı, sektör endeksi, borsadan çıkmış hisselerin geçmişi.
