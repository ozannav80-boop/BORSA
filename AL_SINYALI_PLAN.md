# AL sinyali: ön kayıt (19.12.2026, ölçümden ÖNCE yazıldı)

Kaynak: kullanıcının 19.12.2026 araştırma raporundaki kurulumlar. Amaç: 1 gün – 2 hafta vadede, kanıt durumu
üstünde yazan bir AL listesi. `analiz_motoru`, tarayıcı, K1–K4, aylık ilk-5 ve canlı defterler DEĞİŞMEZ.

## Evren, veri, maliyet
- Geçmiş: o yılın tarihsel likit-50'si (`evren_tarihce.csv`). Canlı: `bist50.json`, 20 günlük medyan tutar ≥ 50 milyon TL.
  (Geçmişte TL eşiği uygulanmaz: enflasyon yüzünden 2018'in 50 milyonu bugünküyle aynı değil; likit-50 üyeliği onun yerine.)
- Bedelsiz/bölünme düzeltilmiş kopya + gerçek fiyat çarpanı; her yönde %0,15 komisyon + 1 fiyat adımı.
- Sinyal t kapanışında, yalnız t'ye kadarki veriyle. Emir yalnız t+1 için geçerli.
- Emir gün içinde dolduysa o günün yükseği hedef sayılmaz; +2R günü fiyat girişe de indiyse kalan yarı girişten çıkar.
- Aynı gün hem zarar kes hem hedef → zarar kes. Penceresinde ±%10,5'i aşan gün olan işlem sayılmaz. Aynı hissede aynı
  kurulumdan çakışan işlem yok.

## Ortak filtre
- Piyasa (XU100): kapanış > 200 günlük VE 50 günlüğün 10 günlük eğimi > 0 → pozitif; yalnız biri → nötr; hiçbiri → negatif.
  Negatifte AL yok. Nötrde yalnız A1 ve A3.
- ATR(14)/kapanış ≤ %6; son 10 günde |günlük getiri| ≥ %9,5 olan gün < 2; en az 250 gün veri.

## Kurulumlar
- **A1 Geri çekilme:** kapanış > SMA50 > SMA200, SMA50 10 günde yükselmiş; t−8…t−3'ün en yüksek kapanışından ≥ 1,5 ATR
  aşağıda; |kapanış − EMA20| ≤ 0,5 ATR; o tepeden sonraki günlerin ortalama hacmi < 20 günlük ortalama; 63 günlük XU100'e
  göre getiri evrenin en iyi %30'unda; kapanış ≥ 0,75 × 52 hafta zirvesi. Tetik = t'nin yükseği (EMA20'ye ≤ 0,5 ATR).
  Giriş [tetik, tetik + 0,25 ATR] (açılış bandın üstündeyse işlem yok). Zarar kes = tepeden beri en düşük − 0,25 ATR,
  mesafe ≤ 1,5 ATR. +2R'de yarısı, zarar kes girişe; kalan +3R. 5 günde +1R görülmediyse çık; kapanış < SMA50 çık; en geç 10 gün.
- **A2 Sıkışmadan kırılım:** önceki 10 günün bandı ≤ %8, ATR10/ATR50 ≤ 0,75, bant üstü 52 hafta zirvesine ≤ %10; kapanış >
  bant üstü, hacim ≥ 1,5 × 20 gün ort., gün getirisi < %7; göreli güç şartı A1 gibi. Giriş [bant üstü, +0,5 ATR] limit.
  Zarar kes = max(bant altı, giriş − 1,5 ATR). +2R'de yarısı, zarar kes girişe; kalan EMA10 altı kapanışta. İlk 3 günde bant
  üstünün altında kapanış → çık. En geç 10 gün.
- **A3 Aşırı satımdan dönüş:** kapanış > SMA200, RSI(2) < 10, 3 günde düşüş ≥ 2 ATR. Giriş limit kapanış − 0,25 ATR. Zarar
  kes giriş − 1,5 ATR; çıkış +1,5R ya da kapanış > SMA5; en geç 5 gün.
- **A4 Zirveye yakın güç (kısa):** kapanış ≥ 0,95 × 52 hafta zirvesi ve hacim > 1,5 × 20 gün ort. (RAPOR_30'daki H3'ün
  girişi). t+1 açılış. Zarar kes = son 10 günün dibi − 0,5 ATR; en geç 5 gün.
- **A5 Zirveye yakın güç (uzun):** A4 ile aynı giriş ve zarar kes; kapanış önceki 10 günün dibinin altında → çık; en geç 20 gün.
  **Uyarı:** H3'ün sonuçları (likit-30, filtresiz) bu plan yazılırken biliniyordu; A4/A5 bu yüzden tam temiz deneme değil.
- Bilanço sonrası kurulum yok: güvenilir açıklanma tarihi verisi yok.

## Etiket (geliştirme 2018–2022 + doğrulama 2023–2024 birlikte; 2025–2026 yalnız bilgi)
- **AL - ONAYLI:** her iki dönemde N ≥ 30, net > 0, XU100'e göre > 0 ve rastgele seçimin %95 diliminden iyi VE canlı defterde
  ≥ 30 sonuçlanan işlemde net > 0 ve XU100'e göre > 0.
- **AL - DENEME:** birlikte N ≥ 30, ortalama net > 0 VE XU100'e göre ortalama > 0.
- **ALMA:** N ≥ 30 ama bu iki ortalamadan biri ≤ 0. (Yalnız net > 0 yetmez: enflasyonda rastgele hisse de TL'de kazandırır.)
- **İZLE:** N < 30.
Şartlar ve eşikler sonuca bakılarak değiştirilmez; ters bulgu kural yapılmaz. Beş kurulum = beş deneme.

## Sonuç (19.12.2026, olcum/RAPOR_35_AL_SINYALI.md)
- Tam geçme şartını sağlayan kurulum YOK; "AL - ONAYLI" çıkmaz.
- A5 → **AL - DENEME**: 673 işlem, ort. net %+3,74, XU100'e göre %+0,77 (%90 aralık %−0,09 … %+1,61). Doğrulamada %−0,18;
  medyan işlem %−1,96; en iyi 10 işlem çıkarılınca %−0,19. Yani avantaj az sayıda büyük kazanca dayanıyor.
- A1, A3, A4 → ALMA. A2 → İZLE (7 işlem).
- Ekran: Bugün sayfasının en üstü (`al_listesi_kutusu`). Akşam görevi `olcum/sonuclar/al_listesi.json` yazar; canlı defter
  `al_sinyali_defteri.csv` (yalnız eklenir, gitignore).
- `analiz_motoru` kararı değişmedi; AL kartında farklıysa adıyla yazılır. DUZELTME.md F2 ("ekranlar arası karar farkı 0")
  yapılırken bu liste ayrı, adı belli bir kural olarak ele alınmalı.
