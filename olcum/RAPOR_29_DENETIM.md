# RAPOR 29 — Aşama 0: veri ve geleceği görme denetimi

Tarih: 2026-12-13 22:49. Veri: yfinance günlük (olcum/onbellek), 417 BIST hissesi, 2017 – 11.12.2026.
Bu denetim canlı fonksiyonlara dokunmaz; yalnızca okur ve sınar. Düzeltmeler ölçüm kopyasında yapılır (`olcum/veri_duzelt.py`).

## a) Hayatta kalma yanlılığı

**Bulgu: evet.** Bugüne kadarki bütün ölçümlerin ana evreni (`olcum/evren.py`, 31 hisse) **bugünün** büyük ve likit hisselerinden seçildi. 2018'de küçük olup sonra büyüyen hisseler (ör. ASTOR, KONTR) baştan listede; geçmişte büyük olup sonra küçülen ya da düşen hisseler listede yok. Bu, özellikle momentum (güç sırası) kuralını olduğundan iyi gösterir.

Yapılan: `olcum/evren_tarihce.csv` — her yılın başında, **o güne kadarki** veriyle son 60 işlem gününün medyan TL hacmine göre en likit 30 hisse (BIST30'a yakın) ve 50 hisse (BIST50'ye yakın); en az 260 günlük geçmiş şartı. Resmi endeks listesi değildir (Borsa İstanbul'un geçmiş bileşen listeleri makine okunur biçimde yok); seçim yalnızca likiditeye göredir. Kaynak havuz bugün yfinance'te verisi olan ~420 hissedir: borsadan tamamen çıkmış hisseler hâlâ eksik, yani yanlılık azalır ama sıfırlanmaz.

| Yıl | Bugünkü 31'den o yılın likit-30'unda olan | O yıl likit-30'da OLMAYAN bugünkü hisseler |
|---|---|---|
| 2018 | 19 | ALARK, ASTOR, DOAS, ENKAI, FROTO, GUBRF, HEKTS, KONTR, MGROS, OYAKC, SISE, TOASO |
| 2019 | 21 | ALARK, ASTOR, DOAS, ENKAI, FROTO, GUBRF, HEKTS, KONTR, OYAKC, TOASO |
| 2020 | 19 | ARCLK, ASTOR, DOAS, ENKAI, FROTO, GUBRF, HEKTS, KONTR, MGROS, OYAKC, TAVHL, TOASO |
| 2021 | 19 | ALARK, ASTOR, DOAS, ENKAI, FROTO, HEKTS, KONTR, MGROS, OYAKC, SAHOL, SASA, TOASO |
| 2022 | 24 | ALARK, ASTOR, DOAS, ENKAI, KONTR, MGROS, OYAKC |
| 2023 | 23 | ARCLK, ASTOR, DOAS, ENKAI, KONTR, MGROS, OYAKC, TAVHL |
| 2024 | 24 | ALARK, ARCLK, ASTOR, DOAS, MGROS, OYAKC, TAVHL |
| 2025 | 25 | ALARK, ARCLK, DOAS, KONTR, OYAKC, TAVHL |
| 2026 | 23 | ALARK, ARCLK, DOAS, ENKAI, GUBRF, HEKTS, OYAKC, TAVHL |

Tarihsel likit-30 listelerinin birleşimi 61 farklı hisse. Yeni ölçümler (Aşama 2–3) ana evren olarak bu tarihsel evreni kullanır; eski 31 hisse yalnızca karşılaştırma için raporlanır. Sonuçlar yine de **iyimser olabilir** (kote olmaktan çıkmış hisseler yok).

## b) Kurumsal işlemler (bedelsiz, bölünme)

Borsa İstanbul'da günlük fiyat sınırı ±%10'dur; tek günde %−35'ten büyük düşüş ya da %+50'den büyük artış gerçek bir hareket olamaz: ya bedelsiz/bölünme fiyata yansıtılmamış ya da veri hatalıdır.

| Hisse | Gün | Tek gün | yfinance bölünme kaydı (±30 gün) | Teşhis | Ölçüm evreninde |
|---|---|---|---|---|---|
| BJKAS | 2024-07-03 | %-76,7 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | evet |
| BSOKE | 2024-12-02 | %-74,2 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | evet |
| CCOLA | 2024-08-01 | %-90,7 | 2024-08-13 ×11 | bölünme yanlış güne düzeltilmiş | evet |
| CVKMD | 2026-08-03 | %-61,9 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | evet |
| FENER | 2024-12-09 | %-59,5 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | evet |
| FENER | 2025-06-23 | %-78,6 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | evet |
| FENER | 2025-12-29 | %-63,7 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | evet |
| GSRAY | 2024-12-23 | %-67,8 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | evet |
| HEKTS | 2024-09-09 | %-64,8 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | evet |
| KONTR | 2025-12-01 | %-48,6 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | evet |
| POLHO | 2025-09-16 | %+319,3 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | evet |
| TSPOR | 2025-06-19 | %+94,6 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | evet |
| TUKAS | 2025-02-03 | %-67,4 | 2025-02-04 ×3.05642 | bölünme kaydı var ama fiyat düzeltilmemiş | evet |
| USAK | 2026-01-26 | %-37,3 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | evet |
| ADEL | 2024-01-02 | %-90,8 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| AYGAZ | 2022-09-01 | %+72,5 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| BAKAB | 2024-02-01 | %-48,6 | 2024-02-07 ×2 | bölünme yanlış güne düzeltilmiş | hayır |
| BFREN | 2025-04-28 | %-74,8 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| BNTAS | 2025-02-18 | %-47,4 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| CELHA | 2025-07-16 | %-64,4 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| CRFSA | 2020-11-24 | %+458,7 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| DARDL | 2025-05-07 | %-59,7 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| DITAS | 2025-12-24 | %-44,1 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| DMSAS | 2024-02-19 | %-45,4 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| EGSER | 2023-05-04 | %+54,8 | 2023-05-04 ×3.8 | bölünme kaydı var ama fiyat düzeltilmemiş | hayır |
| EUREN | 2024-12-02 | %-63,5 | 2024-12-05 ×2.76316 | bölünme kaydı var ama fiyat düzeltilmemiş | hayır |
| FORMT | 2025-05-07 | %-40,6 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| INFO | 2020-11-24 | %-60,8 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| KGYO | 2025-07-01 | %+952,3 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| KRGYO | 2025-07-14 | %-57,8 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| MANAS | 2024-11-18 | %-45,5 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| MANAS | 2026-01-20 | %-46,5 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| MARTI | 2026-02-17 | %-36,7 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| MERKO | 2020-12-21 | %-50,2 | 2020-12-21 ×0.101752 | bölünme kaydı var ama fiyat düzeltilmemiş | hayır |
| MERKO | 2026-05-04 | %-86,5 | 2026-05-05 ×7.38338 | bölünme kaydı var ama fiyat düzeltilmemiş | hayır |
| OSMEN | 2024-08-01 | %-94,2 | 2024-08-09 ×19.0998 | bölünme yanlış güne düzeltilmiş | hayır |
| PKART | 2026-11-27 | %-92,9 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| SEKFK | 2026-07-13 | %-44,7 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| SELVA | 2025-10-22 | %-41,9 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| SKTAS | 2025-08-13 | %-42,2 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| TATGD | 2024-12-18 | %-44,3 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| TUCLK | 2025-12-02 | %-42,0 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| VKING | 2017-08-29 | %+56,5 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| YKSLN | 2025-12-01 | %-40,9 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |

Toplam 44 şüpheli gün: kayıtsız bedelsiz/bölünme (düzeltilmemiş): 36; bölünme kaydı var ama fiyat düzeltilmemiş: 5; bölünme yanlış güne düzeltilmiş: 3.

**Düzeltme (ölçüm kopyası):** kalıcı sıçramalarda o günden önceki fiyatlar oranla geriye doğru düzeltildi (`veri_duzelt.duzelt`; o günün gerçek getirisi sıfır varsayılır, hata en fazla ±%10). Geri dönen tek günlük hatalar düzeltilmez; ±%10,5'i aşan günü içeren işlem pencereleri eskisi gibi ölçüm dışıdır.
Ayrıca %10,5–%35 arası (sınırı aşan ama eşiğin altında kalan) günler: bütün veride 4619 gün; bunların bir kısmı da küçük bedelsizlerdir. Bu günleri içeren işlem pencereleri ölçüm dışı tutulur.
Önceki ölçümlerin etkisi: eski sıralama ölçümleri düzeltilmemiş veriyi kullandı; düzeltilmemiş bedelsiz 12 aylık momentumu bir yıl boyunca yapay olarak düşürür (ör. HEKTS 09.2024, KONTR 12.2025). Bu hata sıralamayı kötüleştirir yönde çalışır; yeni ölçümler düzeltilmiş veriyle yapıldı.

## c) Pivot ve destek/direnç: onay günü

Bir tepe/dip, sağında n mum oluşmadan bilinemez. Sınama: her fonksiyon tam veriyle ve kesilmiş veriyle hesaplandı; kesimden önceki günlerin değerleri aynı olmalı (gelecek veri kullanılıyorsa değişir). Nokta fonksiyonlarında (bir günün planı) fonksiyon tam veriyle ve o güne kadar kesilmiş veriyle çağrıldı.

| Fonksiyon | Hisse | Kesim/gün | Sonuç |
|---|---|---|---|
| ozellikler.hazirla (motorun/kurulumların bütün kolonları, S1/R1 dahil) | THYAO | 5 | GEÇTİ |
| seviyeler.seviye_serisi (destek/direnç, pivot onayı) | THYAO | 5 | GEÇTİ |
| kurulumlar.tara (RAPOR_2 kurulumları) | THYAO | 5 | GEÇTİ |
| trader.olay_serileri (kırılım, tuzak, geri test, BOS/CHoCH, uyumsuzluk) | THYAO | 5 | GEÇTİ |
| trader_kurulum.hazirla (K1–K4 ön şartları) | THYAO | 5 | GEÇTİ |
| zaman_dilimi.haftalik_yon_serisi (önceki biten hafta) | THYAO | 5 | GEÇTİ |
| zaman_dilimi.haftalik_yuksek_dusuk (önceki biten hafta) | THYAO | 5 | GEÇTİ |
| hipotez2.likidite_olaylari (eşit tepe/dip, pivot i+5'te) | THYAO | 5 | GEÇTİ |
| trader_kurulum.kurulumlar_t (K1–K4, seviye haritası) | THYAO | 9 | GEÇTİ |
| trader.swingler (tepe/dip etiketleri) | THYAO | 9 | GEÇTİ |
| seviyeler.trend_cizgileri | THYAO | 9 | GEÇTİ |
| seviyeler._pivotlar (i+n onayı, alt küme) | THYAO | 7 | GEÇTİ |
| ozellikler.hazirla (motorun/kurulumların bütün kolonları, S1/R1 dahil) | HEKTS | 5 | GEÇTİ |
| seviyeler.seviye_serisi (destek/direnç, pivot onayı) | HEKTS | 5 | GEÇTİ |
| kurulumlar.tara (RAPOR_2 kurulumları) | HEKTS | 5 | GEÇTİ |
| trader.olay_serileri (kırılım, tuzak, geri test, BOS/CHoCH, uyumsuzluk) | HEKTS | 5 | GEÇTİ |
| trader_kurulum.hazirla (K1–K4 ön şartları) | HEKTS | 5 | GEÇTİ |
| zaman_dilimi.haftalik_yon_serisi (önceki biten hafta) | HEKTS | 5 | GEÇTİ |
| zaman_dilimi.haftalik_yuksek_dusuk (önceki biten hafta) | HEKTS | 5 | GEÇTİ |
| hipotez2.likidite_olaylari (eşit tepe/dip, pivot i+5'te) | HEKTS | 5 | GEÇTİ |
| trader_kurulum.kurulumlar_t (K1–K4, seviye haritası) | HEKTS | 9 | GEÇTİ |
| trader.swingler (tepe/dip etiketleri) | HEKTS | 9 | GEÇTİ |
| seviyeler.trend_cizgileri | HEKTS | 9 | GEÇTİ |
| seviyeler._pivotlar (i+n onayı, alt küme) | HEKTS | 7 | GEÇTİ |
| ozellikler.hazirla (motorun/kurulumların bütün kolonları, S1/R1 dahil) | SASA | 5 | GEÇTİ |
| seviyeler.seviye_serisi (destek/direnç, pivot onayı) | SASA | 5 | GEÇTİ |
| kurulumlar.tara (RAPOR_2 kurulumları) | SASA | 5 | GEÇTİ |
| trader.olay_serileri (kırılım, tuzak, geri test, BOS/CHoCH, uyumsuzluk) | SASA | 5 | GEÇTİ |
| trader_kurulum.hazirla (K1–K4 ön şartları) | SASA | 5 | GEÇTİ |
| zaman_dilimi.haftalik_yon_serisi (önceki biten hafta) | SASA | 5 | GEÇTİ |
| zaman_dilimi.haftalik_yuksek_dusuk (önceki biten hafta) | SASA | 5 | GEÇTİ |
| hipotez2.likidite_olaylari (eşit tepe/dip, pivot i+5'te) | SASA | 5 | GEÇTİ |
| trader_kurulum.kurulumlar_t (K1–K4, seviye haritası) | SASA | 9 | GEÇTİ |
| trader.swingler (tepe/dip etiketleri) | SASA | 9 | GEÇTİ |
| seviyeler.trend_cizgileri | SASA | 9 | GEÇTİ |
| seviyeler._pivotlar (i+n onayı, alt küme) | SASA | 7 | GEÇTİ |

**Bulgu: geleceği görme yok.** Pivotlar (`seviyeler._pivotlar`, `trader.swingler`, uyumsuzluk, eşit tepe/dip) onay gününde (i + n) kullanılıyor; ölçüm betikleri planları `x.iloc[:t+1]` ile hesaplıyor. Bu yüzden eski/yeni sonuç karşılaştırması gerekmedi (düzeltilecek bir şey çıkmadı).

## d) Haftalık seviyeler ve bitmemiş hafta/ay

- `zaman_dilimi.haftalik_yon_serisi` ve `haftalik_yuksek_dusuk` (motor, seviyeler): yalnızca **biten önceki hafta** kullanılır — kesim sınamasını geçti.
- `ozet.haftalik` (işlem planı haftalık tepe/dipleri, uzun vade haftalık yapı, TRADER haftalık uyum): **son hafta bitmemişse yarım haliyle** kullanılır. Bu geleceği görme değildir (yalnızca o güne kadarki veri), ama hafta bitince değişebilen bir okumadır ("yeniden boyanma"). Etki: THYAO: son 400 günün hafta içi 321 gününden 50 günde haftalık tepe/dip kümesi biten haftalarla bulunandan farklı; SASA: son 400 günün hafta içi 321 gününden 62 günde haftalık tepe/dip kümesi biten haftalarla bulunandan farklı.
  Ölçümler canlıyla aynı yarım haftayı kullandığı için sonuçlar geleceği görmüyor; yeni modüller (Aşama 2–3) haftalık veri kullanmıyor.
- Aylık sıralama (`siralama.ay_sonlari`): ölçümde her ayın son işlem günü; verinin son ayı (Aralık 2026) bitmemiş ve son gün (11.12.2026) ay sonu sayılıyor — yalnızca canlı listeyi etkiler, ölçüm getirilerini değil (o aydan sonra getiri yok).

## e) Giriş fiyatı

| Yer | Kural | Giriş |
|---|---|---|
| olcum/altyapi.py | ileri_getiri / simule | t+1 açılış (o[t+1]) |
| olcum/trader_kurulum_testi.py + trader_kurulum.islem_yonet | K1–K4 | t+1 açılış |
| olcum/islem_plani_testi.py, plan_karti_testi.py, grafik_okuma_* | plan kartları | t+1 açılış (altyapi) |
| olcum/siralama_testi.py, genis_evren.py | aylık sıralama | ay sonunun ertesi günü açılış |
| kurulumlar.tara | GIRIS = sinyal günü kapanışı | yalnızca R ve hedef hesabında; işlem t+1 açılışta (simule) |

Bütün ölçümler sinyal günü kapanışında karar verip **ertesi gün açılışta** giriyor. Yeni altyapı (`olcum/maliyet.py`) buna fiyat adımı kadar kayma ekler: alışta açılış + 1 adım, satışta çıkış fiyatı − 1 adım, her yönde %0,15 komisyon. Fiyat adımı gerçek (o günkü) fiyata göre bulunur; yfinance fiyatları sonraki bedelsizlere göre küçültülmüş olduğu için gerçek fiyat bölünme kayıtları ve 0b düzeltmeleriyle geri hesaplanır.
