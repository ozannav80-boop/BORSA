# RAPOR DENETİM — veri ve geleceği görme denetimi (14.12.2026)

Üretim: 2026-12-14 19:00. Yeni kural yok; yalnız denetim. Ön kayıt: PLAN.md madde 34 (commit `1fcd493`, ölçümden önce). Ayrıntılı sınama tabloları: RAPOR_29_DENETIM.md (13.12.2026). `motor.karar()` ve canlı karne değişmedi.

## Kısa cevap

- **Hata var mıydı?** Evet, iki veri hatası ve bir eksik: (1) eski ölçümlerin evreni bugünün büyük hisseleriydi (hayatta kalma yanlılığı); (2) yfinance verisinde 44 tane düzeltilmemiş bedelsiz/bölünme günü var (14 tanesi ölçüm evreninde); (3) eski altyapıda kayma fiyat adımıyla değil sabit %0,05 ile hesaplanıyordu. Geleceği görme hatası **yok**: pivotlar onay gününde kullanılıyor, giriş ertesi gün açılışta.
- **Eski sonuçlar değişti mi?** Grafik okuma v1–v3, plan kartı ve işlem planı sonuçları değişmedi (zaten tutmuyorlardı; fiyat adımı onları biraz daha kötüleştirir). Aylık ilk-5'in **geçmiş başarısı küçüldü**: eski ölçüm doğrulamada aylık %+1,80 fark buluyordu, düzeltilmiş ölçüm %+1,35.
- **Aylık ilk-5 hâlâ geçiyor mu?** Ön kayıtlı şarta göre (eski ölçümün kendi şartı ve dönem bölmesi): **GEÇİYOR**. Ama sağlam değil: aynı şart yılları Aşama 2–3'teki gibi bölünce (doğrulama 2023–2024) **geçmiyor**; 2023–2024'te aylık fark %−0,01, rastgele 5 hisseye göre yüzdelik %56. Sonuç hangi yılların doğrulama sayıldığına bağlı.

## a) Hayatta kalma yanlılığı

**Evet, 31 hisselik evren bugünün listesinden** (`olcum/evren.py`: "bugünkü büyük ve likit hisseler"). Resmi yıl başı BIST30/BIST50 bileşen listeleri makine okunur biçimde bulunamadığı için `olcum/evren_tarihce.csv` her yıl başında o güne kadarki 60 günlük medyan TL işlem hacmine göre en likit 30 ve 50 hisseyle kuruldu (resmi endekse yakın, birebir değil; borsadan çıkmış hisseler hâlâ yok). Yıllık listelerin birleşimi 61 hisse.

| Yıl | Bugünkü 31'den o yılın likit-30'unda olan | O yıl listede olmayan bugünkü hisseler |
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

### Aylık ilk-5: eski ve yeni evren yan yana (eski dönem bölmesi)

| Yapılandırma | Dönem | Ay | TL yıllık | XU100 yıllık | Aylık fark (XU100) | Aylık fark (eşit ağırlık) | Endeksi geçtiği ay | USD yıllık | XU100 USD yıllık | Rastgele 5'e göre yüzdelik |
|---|---|---|---|---|---|---|---|---|---|---|
| bugünkü 31 hisse, ham veri, eski maliyet (%0,15 oransal) | Geliştirme 2018–2023 | 70 | %+85,2 | %+43,7 | %+2,45 | %+1,25 | %69 | %+30,9 | %+1,5 | %100 |
| bugünkü 31 hisse, ham veri, eski maliyet (%0,15 oransal) | Doğrulama 2024 – 10.12.2025 | 23 | %+42,3 | %+15,9 | %+1,80 | %+1,67 | %70 | %+18,8 | %−3,3 | %98 |
| bugünkü 31 hisse, ham veri, eski maliyet (%0,15 oransal) | Son 12 ay (11.12.2025 sonrası) | 11 | %+39,9 | %−3,0 | %+3,13 | %+3,38 | %82 | %+16,5 | %−19,2 | %100 |
| tarihsel likit-30, ham veri, eski maliyet (%0,15 oransal) | Geliştirme 2018–2023 | 70 | %+57,4 | %+43,7 | %+0,92 | %+0,74 | %53 | %+11,2 | %+1,5 | %95 |
| tarihsel likit-30, ham veri, eski maliyet (%0,15 oransal) | Doğrulama 2024 – 10.12.2025 | 23 | %+35,7 | %+15,9 | %+1,41 | %+1,18 | %61 | %+13,2 | %−3,3 | %93 |
| tarihsel likit-30, ham veri, eski maliyet (%0,15 oransal) | Son 12 ay (11.12.2025 sonrası) | 11 | %+45,0 | %−3,0 | %+3,39 | %+3,85 | %64 | %+20,8 | %−19,2 | %99 |

## b) Kurumsal işlemler (tek günde %−35'ten büyük düşüş / %+50'den büyük artış)

Borsa İstanbul'da günlük fiyat sınırı ±%10 olduğu için bu büyüklükte tek günlük hareket ya yansıtılmamış bedelsiz/bölünme ya da veri hatasıdır.

| Hisse | Gün | Tek gün | yfinance bölünme kaydı | Teşhis | Ölçüm evreninde |
|---|---|---|---|---|---|
| BJKAS | 2024-07-03 | %−76,7 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | evet |
| BSOKE | 2024-12-02 | %−74,2 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | evet |
| CCOLA | 2024-08-01 | %−90,7 | 2024-08-13 ×11 | bölünme yanlış güne düzeltilmiş | evet |
| CVKMD | 2026-08-03 | %−61,9 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | evet |
| FENER | 2024-12-09 | %−59,5 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | evet |
| FENER | 2025-06-23 | %−78,6 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | evet |
| FENER | 2025-12-29 | %−63,7 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | evet |
| GSRAY | 2024-12-23 | %−67,8 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | evet |
| HEKTS | 2024-09-09 | %−64,8 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | evet |
| KONTR | 2025-12-01 | %−48,6 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | evet |
| POLHO | 2025-09-16 | %+319,3 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | evet |
| TSPOR | 2025-06-19 | %+94,6 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | evet |
| TUKAS | 2025-02-03 | %−67,4 | 2025-02-04 ×3.05642 | bölünme kaydı var ama fiyat düzeltilmemiş | evet |
| USAK | 2026-01-26 | %−37,3 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | evet |
| ADEL | 2024-01-02 | %−90,8 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| AYGAZ | 2022-09-01 | %+72,5 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| BAKAB | 2024-02-01 | %−48,6 | 2024-02-07 ×2 | bölünme yanlış güne düzeltilmiş | hayır |
| BFREN | 2025-04-28 | %−74,8 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| BNTAS | 2025-02-18 | %−47,4 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| CELHA | 2025-07-16 | %−64,4 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| CRFSA | 2020-11-24 | %+458,7 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| DARDL | 2025-05-07 | %−59,7 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| DITAS | 2025-12-24 | %−44,1 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| DMSAS | 2024-02-19 | %−45,4 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| EGSER | 2023-05-04 | %+54,8 | 2023-05-04 ×3.8 | bölünme kaydı var ama fiyat düzeltilmemiş | hayır |
| EUREN | 2024-12-02 | %−63,5 | 2024-12-05 ×2.76316 | bölünme kaydı var ama fiyat düzeltilmemiş | hayır |
| FORMT | 2025-05-07 | %−40,6 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| INFO | 2020-11-24 | %−60,8 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| KGYO | 2025-07-01 | %+952,3 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| KRGYO | 2025-07-14 | %−57,8 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| MANAS | 2024-11-18 | %−45,5 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| MANAS | 2026-01-20 | %−46,5 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| MARTI | 2026-02-17 | %−36,7 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| MERKO | 2020-12-21 | %−50,2 | 2020-12-21 ×0.101752 | bölünme kaydı var ama fiyat düzeltilmemiş | hayır |
| MERKO | 2026-05-04 | %−86,5 | 2026-05-05 ×7.38338 | bölünme kaydı var ama fiyat düzeltilmemiş | hayır |
| OSMEN | 2024-08-01 | %−94,2 | 2024-08-09 ×19.0998 | bölünme yanlış güne düzeltilmiş | hayır |
| PKART | 2026-11-27 | %−92,9 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| SEKFK | 2026-07-13 | %−44,7 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| SELVA | 2025-10-22 | %−41,9 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| SKTAS | 2025-08-13 | %−42,2 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| TATGD | 2024-12-18 | %−44,3 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| TUCLK | 2025-12-02 | %−42,0 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| VKING | 2017-08-29 | %+56,5 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |
| YKSLN | 2025-12-01 | %−40,9 | yok | kayıtsız bedelsiz/bölünme (düzeltilmemiş) | hayır |

Temettü: veri `auto_adjust=True` ile temettüye göre düzeltilmiş geliyor; tek günde %−35 eşiğini aşan temettü düzeltme hatası görülmedi (listedeki bütün olaylar bedelsiz/bölünme büyüklüğünde).
Düzeltme: kalıcı sıçramalarda o günden önceki fiyatlar oranla geriye doğru düzeltildi (ölçüm kopyası, `olcum/veri_duzelt.py`; canlı veri değişmedi). Etkisi — aylık ilk-5, ham ve düzeltilmiş veri yan yana:

| Yapılandırma | Dönem | Ay | TL yıllık | XU100 yıllık | Aylık fark (XU100) | Aylık fark (eşit ağırlık) | Endeksi geçtiği ay | USD yıllık | XU100 USD yıllık | Rastgele 5'e göre yüzdelik |
|---|---|---|---|---|---|---|---|---|---|---|
| bugünkü 31 hisse, ham veri, eski maliyet (%0,15 oransal) | Geliştirme 2018–2023 | 70 | %+85,2 | %+43,7 | %+2,45 | %+1,25 | %69 | %+30,9 | %+1,5 | %100 |
| bugünkü 31 hisse, ham veri, eski maliyet (%0,15 oransal) | Doğrulama 2024 – 10.12.2025 | 23 | %+42,3 | %+15,9 | %+1,80 | %+1,67 | %70 | %+18,8 | %−3,3 | %98 |
| bugünkü 31 hisse, ham veri, eski maliyet (%0,15 oransal) | Son 12 ay (11.12.2025 sonrası) | 11 | %+39,9 | %−3,0 | %+3,13 | %+3,38 | %82 | %+16,5 | %−19,2 | %100 |
| bugünkü 31 hisse, düzeltilmiş veri, eski maliyet (%0,15 oransal) | Geliştirme 2018–2023 | 70 | %+85,2 | %+43,7 | %+2,45 | %+1,25 | %69 | %+30,9 | %+1,5 | %100 |
| bugünkü 31 hisse, düzeltilmiş veri, eski maliyet (%0,15 oransal) | Doğrulama 2024 – 10.12.2025 | 23 | %+42,3 | %+15,9 | %+1,80 | %+1,69 | %70 | %+18,8 | %−3,3 | %99 |
| bugünkü 31 hisse, düzeltilmiş veri, eski maliyet (%0,15 oransal) | Son 12 ay (11.12.2025 sonrası) | 11 | %+39,9 | %−3,0 | %+3,13 | %+3,38 | %82 | %+16,5 | %−19,2 | %100 |
| tarihsel likit-30, ham veri, eski maliyet (%0,15 oransal) | Geliştirme 2018–2023 | 70 | %+57,4 | %+43,7 | %+0,92 | %+0,74 | %53 | %+11,2 | %+1,5 | %95 |
| tarihsel likit-30, ham veri, eski maliyet (%0,15 oransal) | Doğrulama 2024 – 10.12.2025 | 23 | %+35,7 | %+15,9 | %+1,41 | %+1,18 | %61 | %+13,2 | %−3,3 | %93 |
| tarihsel likit-30, ham veri, eski maliyet (%0,15 oransal) | Son 12 ay (11.12.2025 sonrası) | 11 | %+45,0 | %−3,0 | %+3,39 | %+3,85 | %64 | %+20,8 | %−19,2 | %99 |
| tarihsel likit-30, düzeltilmiş veri, eski maliyet (%0,15 oransal) | Geliştirme 2018–2023 | 70 | %+57,4 | %+43,7 | %+0,92 | %+0,74 | %53 | %+11,2 | %+1,5 | %95 |
| tarihsel likit-30, düzeltilmiş veri, eski maliyet (%0,15 oransal) | Doğrulama 2024 – 10.12.2025 | 23 | %+35,7 | %+15,9 | %+1,41 | %+1,17 | %61 | %+13,2 | %−3,3 | %93 |
| tarihsel likit-30, düzeltilmiş veri, eski maliyet (%0,15 oransal) | Son 12 ay (11.12.2025 sonrası) | 11 | %+45,0 | %−3,0 | %+3,39 | %+3,85 | %64 | %+20,8 | %−19,2 | %99 |

Beklenen etki: düzeltilmemiş bir bedelsiz, hisseyi 12 ay boyunca "sert düşmüş" gösterir ve sıralama onu listeden düşürebilir. Gerçekte: ham ve düzeltilmiş veriyle ilk-5 listesi bugünkü 31 evreninde 109 ayın 0 tanesinde farklı, tarihsel likit-30 evreninde 109 ayın 0 tanesinde farklı. Düzeltilen hisseler düzeltmeden sonra da listenin dibindeydi (gerçekten düşen hisselerdi), bu yüzden seçim değişmedi; küçük farklar yalnız eşit ağırlıklı evrende (bedelsiz gününü içeren hisse-ay ham veride ölçüm dışı kalıyor):

| Hisse | Sıçrama günü | Ay sonu | Sıra (ham) | Sıra (düzeltilmiş) | Evren |
|---|---|---|---|---|---|
| HEKTS | 2024-09-09 | 2024-09-30 | 29 | 30 | 31 |
| HEKTS | 2024-09-09 | 2024-10-31 | 24 | 30 | 31 |
| HEKTS | 2024-09-09 | 2024-11-29 | 30 | 30 | 31 |
| HEKTS | 2024-09-09 | 2024-12-31 | 29 | 25 | 31 |
| HEKTS | 2024-09-09 | 2025-01-31 | 31 | 29 | 31 |
| HEKTS | 2024-09-09 | 2025-02-28 | 27 | 27 | 31 |
| KONTR | 2025-12-01 | 2025-12-31 | 29 | 26 | 31 |
| KONTR | 2025-12-01 | 2026-01-30 | 27 | 28 | 31 |
| KONTR | 2025-12-01 | 2026-02-27 | 31 | 30 | 31 |
| KONTR | 2025-12-01 | 2026-03-31 | 30 | 30 | 31 |
| KONTR | 2025-12-01 | 2026-04-30 | 31 | 30 | 31 |
| KONTR | 2025-12-01 | 2026-05-26 | 31 | 31 | 31 |

## c) Pivotlar ve destek/direnç: onay günü

Her fonksiyon tam veriyle ve kesilmiş veriyle hesaplandı (36 sınama, 36 tanesi geçti): pivot i günü değil, sağında n mum oluştuktan sonra (i + n) kullanılıyor; ölçümler planı o güne kadar kesilmiş veriyle kuruyor. **Düzeltilecek bir şey çıkmadı, bu yüzden eski sonuçlar pivot açısından değişmiyor.** Fiyat adımı kaymasının etkisi de eklendi (31 hissede 2024–2025 ortalama gidiş-dönüş adım maliyeti %0,16; olay ve taban aynı ölçüde düşer, karşılaştırma değişmez):

| Rapor | Pivot düzeltmesi | Doğrulamada XU100'e göre (eski) | Rastgele gün tabanı (eski) | Fiyat adımı eklenince (yaklaşık) | Sonuç |
|---|---|---|---|---|---|
| Grafik okuma v1 (RAPOR_24) | gerekmedi | %−0,40 | %−0,43 | %−0,56 | GEÇMEDİ → GEÇMEDİ |
| Grafik okuma v2 (RAPOR_25) | gerekmedi | %−0,40 | %−0,41 | %−0,55 | GEÇMEDİ → GEÇMEDİ |
| Grafik okuma v3 (RAPOR_26) | gerekmedi | %−0,29 | %−0,37 | %−0,44 | GEÇMEDİ → GEÇMEDİ |
| Plan kartı: ŞİMDİ ALINABİLİR (RAPOR_27) | gerekmedi | %+0,08 | %−0,37 | %−0,08 | GEÇMEDİ → GEÇMEDİ |
| Plan kartı: ŞU OLURSA AL (RAPOR_27) | gerekmedi | %−0,34 | %−0,37 | %−0,50 | GEÇMEDİ → GEÇMEDİ |
| Plan kartı: KIRILIMDA AL (RAPOR_27) | gerekmedi | %−1,35 | %−0,37 | %−1,51 | GEÇMEDİ → GEÇMEDİ |
| İşlem planı kısa vade: şimdi al (RAPOR_28) | gerekmedi | %−0,43 | %−0,44 | %−0,59 | GEÇMEDİ → GEÇMEDİ |
| İşlem planı kısa vade: şu olursa al (RAPOR_28) | gerekmedi | %−0,40 | %−0,44 | %−0,55 | GEÇMEDİ → GEÇMEDİ |
| İşlem planı kısa vade: kırılımda al (RAPOR_28) | gerekmedi | %−0,31 | %−0,44 | %−0,47 | GEÇMEDİ → GEÇMEDİ |
| İşlem planı uzun vade: şimdi al (RAPOR_28) | gerekmedi | %−1,27 | %−0,50 | %−1,43 | GEÇMEDİ → GEÇMEDİ |
| İşlem planı uzun vade: şu olursa al (RAPOR_28) | gerekmedi | %−0,54 | %−0,50 | %−0,69 | GEÇMEDİ → GEÇMEDİ |
| İşlem planı uzun vade: kırılımda al (RAPOR_28) | gerekmedi | %−0,44 | %−0,50 | %−0,60 | GEÇMEDİ → GEÇMEDİ |

Aylık ilk-5 pivot kullanmıyor (beş işaret: 12 aylık momentum, 6 aylık endekse göre güç, 200 gün ortalama eğimi, ADX, düşük oynaklık).

## d) Haftalık/aylık: bitmemiş dönem

Kalıcı test: `tests/test_denetim_adim_donem.py`.

| Yer | Bitmemiş dönemi kullanıyor mu | Sonuç |
|---|---|---|
| zaman_dilimi.haftalik_yon_serisi / haftalik_yuksek_dusuk (motor, seviyeler) | hayır — yalnız biten önceki hafta | hafta içinde değer sabit (test) |
| ozet.haftalik (işlem planı uzun vade, grafik okuma v2 haftalık seviye, TRADER haftalık uyum) | evet — yarım hafta | geleceği görmüyor; hafta bitince okuma değişebilir |
| trader.haftalik, yatirim_paneli.haftalik_trend, etkenler._haftalik (ekran) | evet — yarım hafta | yalnız ekran |
| siralama.ay_sonlari (aylık ilk-5) | son ay bitmemişse son gün ay sonu sayılır | yalnız canlı önizleme; ölçümde o aydan sonra getiri olmadığından ölçüme girmez |
| Aylık gösterge | yok — momentum işaretleri iş günü sayısıyla (21/126/252 gün) | — |

Yarım hafta etkisi (son 400 gün, hafta içi günler): THYAO 50/321 günde haftalık tepe/dip kümesi biten haftalardan farklı; SASA 62/321 günde haftalık tepe/dip kümesi biten haftalardan farklı. Ölçümler canlıyla aynı yarım haftayı kullandığı için geleceği görmüyor.

## e) Giriş ve çıkış fiyatı

- Bütün ölçümler sinyal günü kapanışında karar verip **ertesi gün açılışta** giriyor (RAPOR_29 tablo e).
- **Eski altyapı (`olcum/altyapi.py`) fiyat adımı kullanmıyordu:** gidiş-dönüş %0,30 = tek yön %0,10 komisyon + %0,05 sabit kayma. Eklendi: `ileri_getiri(..., adim=çarpan)` ve `simule(..., adim=çarpan)` alışta +1, satışta −1 BIST fiyat adımı (gerçek fiyata göre: <20: 0,01; 20–50: 0,02; 50–100: 0,05; 100–250: 0,10; 250–500: 0,25; 500–1000: 0,50; 1000–2500: 1,00; 2500+: 2,50). Varsayılan kapalı: eski raporlar aynen yeniden üretilebilsin. Yeni altyapı (`olcum/maliyet.py`, Aşama 2–3 ölçümleri) zaten %0,15 + 1 adımla ölçüyor.

Ortalama gidiş-dönüş fiyat adımı maliyeti (bugünkü 31 hisse, gerçek açılış fiyatı):

| Yıl | 2 adım / fiyat |
|---|---|
| 2018 | %0,50 |
| 2019 | %0,50 |
| 2020 | %0,35 |
| 2021 | %0,27 |
| 2022 | %0,18 |
| 2023 | %0,14 |
| 2024 | %0,15 |
| 2025 | %0,17 |
| 2026 | %0,19 |

## f) Aylık ilk-5: bütün yapılandırmalar (XU100'e göre ve USD bazında)

Eski dönem bölmesi (eski ölçümün şartı bu bölmeyle):

| Yapılandırma | Dönem | Ay | TL yıllık | XU100 yıllık | Aylık fark (XU100) | Aylık fark (eşit ağırlık) | Endeksi geçtiği ay | USD yıllık | XU100 USD yıllık | Rastgele 5'e göre yüzdelik |
|---|---|---|---|---|---|---|---|---|---|---|
| bugünkü 31 hisse, ham veri, eski maliyet (%0,15 oransal) | Geliştirme 2018–2023 | 70 | %+85,2 | %+43,7 | %+2,45 | %+1,25 | %69 | %+30,9 | %+1,5 | %100 |
| bugünkü 31 hisse, ham veri, eski maliyet (%0,15 oransal) | Doğrulama 2024 – 10.12.2025 | 23 | %+42,3 | %+15,9 | %+1,80 | %+1,67 | %70 | %+18,8 | %−3,3 | %98 |
| bugünkü 31 hisse, ham veri, eski maliyet (%0,15 oransal) | Son 12 ay (11.12.2025 sonrası) | 11 | %+39,9 | %−3,0 | %+3,13 | %+3,38 | %82 | %+16,5 | %−19,2 | %100 |
| bugünkü 31 hisse, ham veri, %0,15 + 1 fiyat adımı | Geliştirme 2018–2023 | 70 | %+82,5 | %+43,7 | %+2,33 | %+1,13 | %63 | %+29,0 | %+1,5 | %100 |
| bugünkü 31 hisse, ham veri, %0,15 + 1 fiyat adımı | Doğrulama 2024 – 10.12.2025 | 23 | %+41,4 | %+15,9 | %+1,75 | %+1,61 | %65 | %+18,0 | %−3,3 | %98 |
| bugünkü 31 hisse, ham veri, %0,15 + 1 fiyat adımı | Son 12 ay (11.12.2025 sonrası) | 11 | %+39,2 | %−3,0 | %+3,08 | %+3,34 | %82 | %+15,9 | %−19,2 | %100 |
| bugünkü 31 hisse, düzeltilmiş veri, eski maliyet (%0,15 oransal) | Geliştirme 2018–2023 | 70 | %+85,2 | %+43,7 | %+2,45 | %+1,25 | %69 | %+30,9 | %+1,5 | %100 |
| bugünkü 31 hisse, düzeltilmiş veri, eski maliyet (%0,15 oransal) | Doğrulama 2024 – 10.12.2025 | 23 | %+42,3 | %+15,9 | %+1,80 | %+1,69 | %70 | %+18,8 | %−3,3 | %99 |
| bugünkü 31 hisse, düzeltilmiş veri, eski maliyet (%0,15 oransal) | Son 12 ay (11.12.2025 sonrası) | 11 | %+39,9 | %−3,0 | %+3,13 | %+3,38 | %82 | %+16,5 | %−19,2 | %100 |
| bugünkü 31 hisse, düzeltilmiş veri, %0,15 + 1 fiyat adımı | Geliştirme 2018–2023 | 70 | %+82,5 | %+43,7 | %+2,33 | %+1,13 | %63 | %+29,0 | %+1,5 | %100 |
| bugünkü 31 hisse, düzeltilmiş veri, %0,15 + 1 fiyat adımı | Doğrulama 2024 – 10.12.2025 | 23 | %+41,4 | %+15,9 | %+1,75 | %+1,64 | %65 | %+18,0 | %−3,3 | %99 |
| bugünkü 31 hisse, düzeltilmiş veri, %0,15 + 1 fiyat adımı | Son 12 ay (11.12.2025 sonrası) | 11 | %+39,2 | %−3,0 | %+3,08 | %+3,34 | %82 | %+15,9 | %−19,2 | %100 |
| tarihsel likit-30, ham veri, eski maliyet (%0,15 oransal) | Geliştirme 2018–2023 | 70 | %+57,4 | %+43,7 | %+0,92 | %+0,74 | %53 | %+11,2 | %+1,5 | %95 |
| tarihsel likit-30, ham veri, eski maliyet (%0,15 oransal) | Doğrulama 2024 – 10.12.2025 | 23 | %+35,7 | %+15,9 | %+1,41 | %+1,18 | %61 | %+13,2 | %−3,3 | %93 |
| tarihsel likit-30, ham veri, eski maliyet (%0,15 oransal) | Son 12 ay (11.12.2025 sonrası) | 11 | %+45,0 | %−3,0 | %+3,39 | %+3,85 | %64 | %+20,8 | %−19,2 | %99 |
| tarihsel likit-30, ham veri, %0,15 + 1 fiyat adımı | Geliştirme 2018–2023 | 70 | %+54,9 | %+43,7 | %+0,78 | %+0,60 | %51 | %+9,5 | %+1,5 | %95 |
| tarihsel likit-30, ham veri, %0,15 + 1 fiyat adımı | Doğrulama 2024 – 10.12.2025 | 23 | %+34,7 | %+15,9 | %+1,35 | %+1,12 | %61 | %+12,4 | %−3,3 | %93 |
| tarihsel likit-30, ham veri, %0,15 + 1 fiyat adımı | Son 12 ay (11.12.2025 sonrası) | 11 | %+44,3 | %−3,0 | %+3,34 | %+3,80 | %64 | %+20,2 | %−19,2 | %99 |
| tarihsel likit-30, düzeltilmiş veri, eski maliyet (%0,15 oransal) | Geliştirme 2018–2023 | 70 | %+57,4 | %+43,7 | %+0,92 | %+0,74 | %53 | %+11,2 | %+1,5 | %95 |
| tarihsel likit-30, düzeltilmiş veri, eski maliyet (%0,15 oransal) | Doğrulama 2024 – 10.12.2025 | 23 | %+35,7 | %+15,9 | %+1,41 | %+1,17 | %61 | %+13,2 | %−3,3 | %93 |
| tarihsel likit-30, düzeltilmiş veri, eski maliyet (%0,15 oransal) | Son 12 ay (11.12.2025 sonrası) | 11 | %+45,0 | %−3,0 | %+3,39 | %+3,85 | %64 | %+20,8 | %−19,2 | %99 |
| tarihsel likit-30, düzeltilmiş veri, %0,15 + 1 fiyat adımı | Geliştirme 2018–2023 | 70 | %+54,9 | %+43,7 | %+0,78 | %+0,60 | %51 | %+9,5 | %+1,5 | %95 |
| tarihsel likit-30, düzeltilmiş veri, %0,15 + 1 fiyat adımı | Doğrulama 2024 – 10.12.2025 | 23 | %+34,7 | %+15,9 | %+1,35 | %+1,11 | %61 | %+12,4 | %−3,3 | %93 |
| tarihsel likit-30, düzeltilmiş veri, %0,15 + 1 fiyat adımı | Son 12 ay (11.12.2025 sonrası) | 11 | %+44,3 | %−3,0 | %+3,34 | %+3,80 | %64 | %+20,2 | %−19,2 | %99 |

Yeni dönem bölmesi (Aşama 2–3 ile aynı; bilgi):

| Yapılandırma | Dönem | Ay | TL yıllık | XU100 yıllık | Aylık fark (XU100) | Aylık fark (eşit ağırlık) | Endeksi geçtiği ay | USD yıllık | XU100 USD yıllık | Rastgele 5'e göre yüzdelik |
|---|---|---|---|---|---|---|---|---|---|---|
| bugünkü 31 hisse, ham veri, eski maliyet (%0,15 oransal) | Geliştirme 2018–2022 | 59 | %+94,1 | %+39,4 | %+3,11 | %+1,76 | %69 | %+41,7 | %+1,7 | %100 |
| bugünkü 31 hisse, ham veri, eski maliyet (%0,15 oransal) | Doğrulama 2023–2024 | 23 | %+36,4 | %+39,2 | %+0,00 | %−0,32 | %61 | %−2,3 | %−0,3 | %41 |
| bugünkü 31 hisse, ham veri, eski maliyet (%0,15 oransal) | Son sınav 2025–2026 | 22 | %+48,3 | %+5,7 | %+2,89 | %+3,03 | %82 | %+22,7 | %−12,6 | %100 |
| bugünkü 31 hisse, ham veri, %0,15 + 1 fiyat adımı | Geliştirme 2018–2022 | 59 | %+91,1 | %+39,4 | %+2,98 | %+1,63 | %64 | %+39,4 | %+1,7 | %100 |
| bugünkü 31 hisse, ham veri, %0,15 + 1 fiyat adımı | Doğrulama 2023–2024 | 23 | %+35,6 | %+39,2 | %−0,05 | %−0,38 | %52 | %−3,0 | %−0,3 | %41 |
| bugünkü 31 hisse, ham veri, %0,15 + 1 fiyat adımı | Son sınav 2025–2026 | 22 | %+47,4 | %+5,7 | %+2,84 | %+2,98 | %82 | %+21,9 | %−12,6 | %100 |
| bugünkü 31 hisse, düzeltilmiş veri, eski maliyet (%0,15 oransal) | Geliştirme 2018–2022 | 59 | %+94,1 | %+39,4 | %+3,11 | %+1,76 | %69 | %+41,7 | %+1,7 | %100 |
| bugünkü 31 hisse, düzeltilmiş veri, eski maliyet (%0,15 oransal) | Doğrulama 2023–2024 | 23 | %+36,4 | %+39,2 | %+0,00 | %−0,34 | %61 | %−2,3 | %−0,3 | %42 |
| bugünkü 31 hisse, düzeltilmiş veri, eski maliyet (%0,15 oransal) | Son sınav 2025–2026 | 22 | %+48,3 | %+5,7 | %+2,89 | %+3,08 | %82 | %+22,7 | %−12,6 | %100 |
| bugünkü 31 hisse, düzeltilmiş veri, %0,15 + 1 fiyat adımı | Geliştirme 2018–2022 | 59 | %+91,1 | %+39,4 | %+2,98 | %+1,63 | %64 | %+39,4 | %+1,7 | %100 |
| bugünkü 31 hisse, düzeltilmiş veri, %0,15 + 1 fiyat adımı | Doğrulama 2023–2024 | 23 | %+35,6 | %+39,2 | %−0,05 | %−0,39 | %52 | %−3,0 | %−0,3 | %42 |
| bugünkü 31 hisse, düzeltilmiş veri, %0,15 + 1 fiyat adımı | Son sınav 2025–2026 | 22 | %+47,4 | %+5,7 | %+2,84 | %+3,02 | %82 | %+21,9 | %−12,6 | %100 |
| tarihsel likit-30, ham veri, eski maliyet (%0,15 oransal) | Geliştirme 2018–2022 | 59 | %+58,1 | %+39,4 | %+1,22 | %+0,96 | %56 | %+15,3 | %+1,7 | %98 |
| tarihsel likit-30, ham veri, eski maliyet (%0,15 oransal) | Doğrulama 2023–2024 | 23 | %+38,2 | %+39,2 | %+0,05 | %+0,04 | %39 | %−1,1 | %−0,3 | %58 |
| tarihsel likit-30, ham veri, eski maliyet (%0,15 oransal) | Son sınav 2025–2026 | 22 | %+46,4 | %+5,7 | %+2,77 | %+2,91 | %73 | %+21,1 | %−12,6 | %100 |
| tarihsel likit-30, ham veri, %0,15 + 1 fiyat adımı | Geliştirme 2018–2022 | 59 | %+55,3 | %+39,4 | %+1,07 | %+0,80 | %54 | %+13,3 | %+1,7 | %98 |
| tarihsel likit-30, ham veri, %0,15 + 1 fiyat adımı | Doğrulama 2023–2024 | 23 | %+37,2 | %+39,2 | %−0,01 | %−0,02 | %39 | %−1,8 | %−0,3 | %58 |
| tarihsel likit-30, ham veri, %0,15 + 1 fiyat adımı | Son sınav 2025–2026 | 22 | %+45,6 | %+5,7 | %+2,72 | %+2,86 | %73 | %+20,4 | %−12,6 | %100 |
| tarihsel likit-30, düzeltilmiş veri, eski maliyet (%0,15 oransal) | Geliştirme 2018–2022 | 59 | %+58,1 | %+39,4 | %+1,22 | %+0,96 | %56 | %+15,3 | %+1,7 | %98 |
| tarihsel likit-30, düzeltilmiş veri, eski maliyet (%0,15 oransal) | Doğrulama 2023–2024 | 23 | %+38,2 | %+39,2 | %+0,05 | %+0,03 | %39 | %−1,1 | %−0,3 | %56 |
| tarihsel likit-30, düzeltilmiş veri, eski maliyet (%0,15 oransal) | Son sınav 2025–2026 | 22 | %+46,4 | %+5,7 | %+2,77 | %+2,91 | %73 | %+21,1 | %−12,6 | %100 |
| tarihsel likit-30, düzeltilmiş veri, %0,15 + 1 fiyat adımı | Geliştirme 2018–2022 | 59 | %+55,3 | %+39,4 | %+1,07 | %+0,80 | %54 | %+13,3 | %+1,7 | %98 |
| tarihsel likit-30, düzeltilmiş veri, %0,15 + 1 fiyat adımı | Doğrulama 2023–2024 | 23 | %+37,2 | %+39,2 | %−0,01 | %−0,03 | %39 | %−1,8 | %−0,3 | %56 |
| tarihsel likit-30, düzeltilmiş veri, %0,15 + 1 fiyat adımı | Son sınav 2025–2026 | 22 | %+45,6 | %+5,7 | %+2,72 | %+2,86 | %73 | %+20,4 | %−12,6 | %100 |

Rastgele yüzdelik: aynı ay, aynı evrenden rastgele 5 hisse seçen 1000 portföyün (maliyetsiz) aylık ortalamalarına göre ilk-5'in maliyetsiz aylık ortalamasının yeri. USD: TL getirisi giriş ve çıkış günü kuruyla dolara çevrildi.

### Yıl yıl (ay sonu tarihinin yılı; ilk satır eski ölçüm, ikinci satır düzeltilmiş ana yapılandırma)

| Yıl | Ay | İlk-5 (eski) | İlk-5 (ana) | XU100 | Aylık fark (eski) | Aylık fark (ana) | İlk-5 USD (ana) | XU100 USD |
|---|---|---|---|---|---|---|---|---|
| 2018 | 12 | %+3,4 | %−6,2 | %−13,3 | %+1,41 | %+0,65 | %−32,3 | %−37,4 |
| 2019 | 12 | %+67,5 | %+8,5 | %+14,8 | %+3,29 | %−0,38 | %−5,0 | %+0,4 |
| 2020 | 11 | %+117,3 | %+78,1 | %+58,6 | %+2,96 | %+1,01 | %+51,1 | %+34,6 |
| 2021 | 12 | %+54,7 | %+55,0 | %+35,6 | %+1,36 | %+1,27 | %−15,5 | %−26,1 |
| 2022 | 12 | %+378,2 | %+225,2 | %+148,2 | %+6,53 | %+2,78 | %+133,1 | %+77,9 |
| 2023 | 11 | %+44,0 | %+52,6 | %+69,2 | %−1,11 | %−0,76 | %−9,1 | %+0,8 |
| 2024 | 12 | %+29,9 | %+24,5 | %+16,5 | %+1,03 | %+0,68 | %+5,4 | %−1,4 |
| 2025 | 12 | %+88,0 | %+62,4 | %+37,1 | %+2,75 | %+1,40 | %+34,0 | %+13,1 |
| 2026 | 10 | %+11,6 | %+27,7 | %−22,6 | %+3,06 | %+4,30 | %+5,9 | %−35,8 |

(Kısmi yıllarda "yıllık" o ayların yıllığa çevrilmiş bileşik getirisidir.)

### Karar (ön kayıtlı şart, PLAN 34)

| Yapılandırma | Eski şart (eski bölme) | Aynı şart yeni bölmeyle (bilgi) |
|---|---|---|
| eski31, ham, eski | geçiyor | geçmiyor |
| eski31, ham, adim | geçiyor | geçmiyor |
| eski31, duz, eski | geçiyor | geçmiyor |
| eski31, duz, adim | geçiyor | geçmiyor |
| tarihsel, ham, eski | geçiyor | geçmiyor |
| tarihsel, ham, adim | geçiyor | geçmiyor |
| tarihsel, duz, eski | geçiyor | geçmiyor |
| tarihsel, duz, adim | geçiyor | geçmiyor |

**Ana yapılandırma (tarihsel likit-30, düzeltilmiş veri, fiyat adımı): GEÇİYOR.** Şart: geliştirme ve doğrulamada aylık fark hem XU100'e hem eşit ağırlıklı evrene göre > 0 ve doğrulamada yıllık getiri XU100'den yüksek. Bu denetim kuralı, ekranı ve canlı defteri değiştirmez; asıl sınav canlı sıralama defteri (en az 12 canlı ay).

Yatırım tavsiyesi değildir.