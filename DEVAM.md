# Devam notu (12.12.2026)

Yeni oturumda bu dosyayı okuyup oradan devam et. Bütün işler kayıtlı (son commit e0d40d5).

## Bu oturumda yapılanlar
- **Teşhis (TESHIS.md, RAPOR_19):** veri sağlam. Testte tutan tek alım kuralı **aylık sıralama**: her ay sonu
  31 BIST hissesinden ilk 5 alınır. Ayrıca rastgele seçime karşı sağlam (RAPOR_22, yüzdelik dilim %99).
- **Tutmayanlar:**
  - RAPOR_20: sıralamayı güçlendirme denemeleri.
  - RAPOR_21: ABD sıralaması.
  - RAPOR_23: ABD sektör rotasyonu.
  - Grafik planı, yön okumaları ve istatistik motoru (RAPOR_3, RAPOR_4).
- **Arayüz baştan:**
  - Üstte tek satır: tür, sembol, yenile.
  - Fiyatın altında **Özet / Analiz / Araçlar** sekmeleri.
  - **Özet:** grafik, tek karar kartı (İşlem yok / Onay bekle / Alım yapılabilir), kısa ve uzun trend, alım bölgesi, satış
    bölgesi, zarar kes, notlar (ör. TUPRS–Brent petrol bağı), flaş haberler.
  - **Analiz:** trader koçu kalıbında 6 bölüm: karar, gürültü temizliği, sade görünüm, koşullu plan, iptal ve tuzak,
    araştırma notu.
  - **Araçlar:** sıralama, canlı karne, portföy, tarayıcı, VİOP, teknik ve temel, diğer.
- **Bölgeler:** fiyata en yakın gerçek tepe/dip ve ortalamalardan hesaplanıyor (`ozet.yakin_plan`). Eski plan TUPRS'ta
  %13 aşağıyı gösteriyordu. Test edilmiş `plan.py` ve `motor.karar()` değişmedi.
- **Kod yerleri:**
  - `ozet.py`: trend, bölgeler, notlar, trader kararı ve raporu.
  - `tests/test_ozet.py`: bunların testleri.
  - `yatirim_paneli.py`: `ozet_ekrani`, `analiz_ekrani`, `karar_verisi`.

## Yapılacaklar
1. **Kullanıcı geri bildirimi:**
   - Yeni Özet ve Analiz ekranını başka hisselerde de (SASA, ASELS, GARAN, AAPL) gerçek grafikle karşılaştır.
   - Seviyeler mantıklı mı, kontrol et.
   - Ekran hâlâ kalabalıksa kısalt.
2. **Ay sonu değişim ekranı:**
   - Sermaye girilir; 31.12.2026 kapanışından sonra hangi hisseden kaç adet satılıp alınacağı ve masraf hesaplanır.
3. **Takip ekranı:** gerçekte alınanlar, kuralın seçtikleri ve XU100 kıyası.
4. **Takvim kontrolleri:**
   - **15.12.2026:** akşam defterinin 14.12 akşamı kendiliğinden çalışıp çalışmadığına bak.
   - **31.12.2026:** ilk canlı sıralama ayının deftere yazıldığını kontrol et.
5. **Eski panel:** 8501'deki eski panel eski kodla çalışıyor ve hata veriyor. Kapatılıp yeniden açılmalı; yeni panel 8510'da.
6. **İsteğe bağlı:** `karar_sekmesi` artık ekranda kullanılmıyor; ileride kaldırılabilir.

## Kurallar (değişmez)
- **Yeni ölçüm:**
  - Önce geçme şartı PLAN.md'ye yazılır ve ayrı commit edilir, sonra ölçülür.
  - Ters bulgu kural yapılmaz.
  - `motor.karar()` değişmez.
- Ölçümler için izin sorma ("izin isteme").
- Ayı FVG canlı olay defterine **eklenmez** ("Şimdilik hayır").
- **Arayüz:** Midas/Robinhood gibi sade olmalı. Gösterge tek tek anlatılmaz; tek net çıkarım yazılır. Seviyeler fiyata
  gerçekçi uzaklıkta olmalı.
- Yatırım tavsiyesi değildir.
