# Usta teknikçiler nasıl çalışır, kanıt ne diyor, bu projeye ne eklenir (12.12.2026)

Amaç: "uygulama tahminde başarısız" şikâyetine, dünyanın tanınmış teknikçilerinin yöntemleri ve akademik kanıtla bakmak;
projede henüz ölçülmemiş ve kanıtı en güçlü olanları seçip aynı ön kayıt kuralıyla ölçmek.

## 1. Ustalar neyi farklı yapıyor

| Usta / ekol | Ne yapar | Projede durumu |
|---|---|---|
| William O'Neil (CAN SLIM), Mark Minervini (trend şablonu, VCP), Stan Weinstein (evre analizi) | Yalnızca güçlü trenddeki (2. evre) ve göreli gücü yüksek hisseyi alır; fiyat 150/200 günlük ortalamanın üstünde, ortalama yükseliyor, 52 haftalık zirveye yakın, dipten uzak. Zarar kesme ~%7–8, sıkı. | Göreli güç ve trend sıralamada var (testte tuttu). VCP / sıkışma kırılımı ölçüldü, tutmadı. **Trend şablonunun filtre olarak kullanımı ölçülmedi.** |
| Richard Dennis / Turtles, Ed Seykota, trend takipçi fonlar | 20/55 günlük kanal kırılımında girer, 2 ATR ilk stop, 20 günlük kanal dibinde çıkar. İsabet düşüktür (%35–45); kazanç, büyük kazananları uzun tutmaktan gelir. Pozisyon büyüklüğü oynaklığa göre (ATR). | Kırılımlar hep "10 gün sonra" diye sabit vadeyle ölçüldü. **Kendi çıkış kuralıyla (iz süren stop) bir sistem olarak ölçülmedi.** |
| Paul Tudor Jones ("200 günlük ortalamanın altındaki her şeyden çık"), Meb Faber (10 aylık ortalama) | Piyasa trend filtresi: endeks uzun ortalamanın altındaysa risk azaltılır. | RAPOR_16: sıralama düşüş aylarında da endeksi geçti; filtre bu veride getiri kaybettirir görünüyor (küçük örnek). Ölçmeye değmez. |
| Risk yönetimi ekolü (Van Tharp, kurumsal momentum fonları) | Asıl iş "kaç lot" sorusu: oynaklık arttığında pozisyon küçültülür. | **Ölçülmedi.** Sıralamanın asıl zayıflığı da burada: BIST30'da %−26, geniş evrende %−53 / %−74 düşüş (RAPOR_12). |
| Klasik formasyon / gösterge okuyucuları (Bulkowski, Edwards & Magee) | OBO/TOBO, üçgen, uyumsuzluk, destek/direnç. | Hepsi ölçüldü (RAPOR_6, 9, 13–15): tek başına yön tahmini olarak tutmadı. |

## 2. Akademik kanıt ne diyor

- **Klasik kural tabanlı teknik analiz:** Park & Irwin'in taraması sonuçların karışık olduğunu ve çalışmaların çoğunda veri
  madenciliği, sonradan kural seçme ve maliyet sorunları bulunduğunu söyler. Uzun dönemli çok piyasalı bir çalışma
  (Springer, 2023) piyasaların son yıllarda tahmin edilemez hale geldiğini ve sonuçların makul maliyetlere çok duyarlı
  olduğunu bulur. **Bu projenin bulgusu (formasyonlar, göstergeler, olaylar tek başına tutmuyor) literatürle aynı.**
- **Momentum / göreli güç** (Jegadeesh & Titman; Moskowitz, Ooi & Pedersen 2012 "Time series momentum"): en sağlam
  bulgulardan biri. Projede sıralamanın geçmesi bununla uyumlu.
- **52 haftalık zirveye yakınlık** (George & Hwang 2004): momentum kârının büyük kısmını açıklar, uzun vadede tersine
  dönmez; iyimser dönemlerde güçlü, kötümser dönemlerde zayıf. Projede ZIRVE52_UZAK özelliği RAPOR_2'de dilimlere bölündü
  ve düzenli bir sıra göstermedi; yeniden ölçmek "beğenmeyince tekrar" olur.
- **Momentumun çöküşleri ve oynaklık yönetimi** (Barroso & Santa-Clara 2015, "Momentum has its moments"): momentumun
  riski zamanla çok değişir ve önceden tahmin edilebilir; oynaklık yüksekken pozisyonu küçültmek çöküşleri büyük ölçüde
  önler ve Sharpe oranını yaklaşık ikiye katlar. Sonraki çalışmalar faydanın en çok momentumda görüldüğünü söyler.
  **Bu projenin sıralaması bir momentum portföyü olduğu için en doğrudan uygulanabilir bulgu bu.**
- **Trend şablonu / evre analizi:** bağımsız, hakemli bir test bulunamadı; yalnızca satıcı firmaların testleri var
  (hayatta kalma yanlılığı olan evrenle). Bu yüzden "kanıtlı" değil, ölçülmesi gereken bir aday.
- **Turtle / Donchian sistemleri:** hisselerde bağımsız test bulunamadı; internetteki yüksek isabet iddiaları doğrulanmamış.
  Asıl tasarım düşük isabet, yüksek kazanç/kayıp oranı bekler.

## 3. "Tahminler tutmuyor" ne demek

Ustaların hiçbiri günlük yönü yüksek isabetle tahmin etmez. Trend takipçilerinin isabeti çoğunlukla %50'nin altındadır;
para, kaybı küçük kesip kazananı uzun tutmaktan ve oynaklığa göre pozisyon küçültmekten gelir. Bu projede "testte tutan"
tek şeyin hisseler arası sıralama olması ve motorun "güvenilir sinyal yok" demesi bir eksiklik değil, verinin söylediği
şeydir. Eksik olan, ustaların **risk ve çıkış** tarafının ölçülmemiş olmasıdır.

## 4. Seçilen adaylar (ön kayıtla ölçülecek: PLAN.md Aşama 7 madde 17–18)

1. **Sıralama portföyünde oynaklık yönetimi** (Barroso & Santa-Clara uyarlaması): seçilen 5 hissenin geçmiş oynaklığı
   endeksinkinden yüksekse ağırlık düşürülür, kalan nakit.
2. **Sıralamaya Minervini trend şablonu filtresi:** yalnızca şablonu geçen hisseler alınır.
3. **Turtle tipi trend sistemi** (55 günlük kırılım, 2 ATR stop, 20 günlük dipte çıkış), kendi çıkış kuralıyla; giriş
   kırılımı rastgele günle karşılaştırılır.

## 5. Ölçüm sonuçları (12.12.2026)

| Aday | Sonuç | Ne öğrendik |
|---|---|---|
| Sıralamada oynaklık yönetimi (RAPOR_17) | GEÇMEDİ (kıl payı) | En büyük düşüşü iki evrende, altı dönemin altısında küçülttü (geniş evrende −%53 → −%35), ama getiriyi de aynı oranda düşürdü; Sharpe geliştirmede 1,69 → 1,63. Risk azaltıcıdır, "daha iyi strateji" değildir. |
| Sıralamaya trend şablonu (RAPOR_17) | GEÇMEDİ | Sıralama zaten trendi ve göreli gücü ölçüyor; şablon iyi hisseleri de eliyor, getiri ve düşüş kötüleşti. |
| Turtle sistemi (RAPOR_18) | GEÇMEDİ | Usta yapısı birebir görüldü (isabet %32–40, kazanç kaybın 3–6 katı), 2018–2023'te endeksi işlem başı ~%3 geçti, ama 2024–2025'te kenar sıfırlandı. |
| Artık (piyasadan arındırılmış) momentum, Blitz vd. (RAPOR_20) | GEÇMEDİ | 31 hissede üç dönemde de biraz daha iyi, ama en likit 100'de doğrulamada aylık %3 kötü. Literatürde güçlü; burada sağlam değil. |
| Tutma tamponu, Novy-Marx & Velikov (RAPOR_20) | GEÇMEDİ | Maliyet düştü ama BIST'te momentum bir ayda sönüyor; eski kazananı tutmak getiriyi düşürdü. |
| Aynı sıralama ABD'de (RAPOR_21) | GEÇMEDİ | S&P 100'de endeksi geçmiyor; momentum etkisi ABD büyük hisselerinde BIST'tekinden zayıf. |
| ABD sektör ETF rotasyonu (RAPOR_23) | GEÇMEDİ | En güçlü 3 sektör üç dönemde de S&P 500'ün gerisinde. |
| Sıralama rastgele seçime karşı (RAPOR_22) | SAĞLAM | Aynı evrenden rastgele 5 hisseye karşı üç dönemde de en iyi %1–2'lik dilimde. |

Sonuç: ustaların yaptığı şeylerden bu projede testte tutan, zaten var olan **göreli güç / momentum sıralaması**dır. Risk
tarafındaki en işe yarar bulgu oynaklık yönetiminin düşüşü azaltmasıdır; bu bir kural olarak eklenmedi (ön kayıtlı şart
geçilmedi), ama riskini azaltmak isteyen bir kullanıcı için ölçülmüş bilgi olarak raporda duruyor.

## Kaynaklar

- Park & Irwin, The Profitability of Technical Analysis: A Review — https://ageconsearch.umn.edu/record/37487?ln=en
- Çok piyasalı teknik kural çalışması (Springer, 2023) — https://link.springer.com/content/pdf/10.1007/s11408-023-00433-2.pdf
- George & Hwang, The 52-Week High and Momentum Investing — https://www.bauer.uh.edu/tgeorge/papers/gh5-paper.pdf
- Alpha Architect, 52 haftalık zirve yorumu — https://alphaarchitect.com/the-secret-to-momentum-is-the-52-week-high/
- Barroso & Santa-Clara, Momentum Has Its Moments (JFE 2015) — https://econpapers.repec.org/RePEc:eee:jfinec:v:116:y:2015:i:1:p:111-120
- Momentum çöküşlerinden kaçınma (Alpha Architect) — https://alphaarchitect.com/avoiding-momentum-crashes/
- Moskowitz, Ooi & Pedersen, Time Series Momentum — https://papers.ssrn.com/abstract=2089463
- Minervini trend şablonu satıcı testi (MarketInOut) — https://www.marketinout.com/blog/minervini-trend-template-backtest-markets
- Turtle stratejisi açıklaması (TradingView, doğrulanmamış topluluk içeriği) — https://www.tradingview.com/script/EHnZGhY5-Turtles-Strategy
