# LOOP_STATE: 8 saatlik otonom tur

Başlangıç: 22.12.2026 08:40 · Bitiş: 22.12.2026 16:40

## Kurallar (kullanıcının sözü)
- Her turda tek küçük iş. Çalışan pandas/yfinance kodunu bozma, büyük refaktör yok, kripto ve forex eklenmez.
- Değişiklikten sonra en hızlı doğrulama; hiçbir test atlanmaz. Tur sonunda buraya kısa kayıt.
- Kota ya da uzunluk sınırı yaklaşırsa bu dosyayı yaz ve tek satırla dur.
- Çıktılar sade Türkçe, jargonsuz. Amaç: teknik analizi mümkün olan en iyi hale getirmek.
- Değişmeyenler: hiçbir özellik silinmez ya da gizlenmez; veri dosyalarına yalnız satır eklenir; GitHub'a gönderilmez; sonuç görüldükten sonra eşik gevşetilmez;
  seviye ağırlıkları sabit (PLAN.md 51).

## Yapılacaklar
- [x] Hattı tara: 2 BIST, 3 ABD hissesi, 3 altın/gümüş x 4 görünüm gerçek veriyle açıldı; çökme yok
- [x] A1 Yeni motor her pazarda çalışsın: fiyat adımı, para birimi, masraf pazara göre (`kurum/pazar.py`)
- [ ] A2 Yorum ve ekran metinlerindeki "TL / lira / BIST 100 / BIST 50" sözleri pazara göre
- [ ] A3 ABD hisselerinde Teknik ekranını aç (kıyas S&P 500); "bu kurallar BIST'te sınandı" uyarısı
- [ ] A4 Ons ve gram altında, gümüşte Teknik ekranını aç (hacimsiz ve endekssiz çalışma)
- [ ] A5 Altında eski koçun "[EKSIK VERİ] rejim hesaplanamadı" yazısı sade Türkçe olsun
- [ ] A6 ABD hisselerinde Temel: en azından sade şirket özeti (emsalsiz)
- [ ] B1 Araçlar, TRADER ve Bugün ekranlarını gerçek veriyle tara
- [ ] B2 BIST 50'nin tamamında Özet ekranını aç, hata ve bozuk yazı ara
- [ ] B3 Grafiği farklı hisselerde gözle denetle (yeni dip, zirve, düşük fiyatlı, yüksek fiyatlı)
- [ ] B4 Yorum cümlelerini ham veriden denetleyen betiği kalıcı teste çevir
- [ ] B5 Telefon görünümü: Teknik, Temel, tablolar
- [ ] C1 UZAK DUR ve yön sözleri ABD hisselerinde de tutuyor mu (önce şart, sonra ölçüm)
- [ ] C2 Bilanço/temel yorumunu bütün BIST 50'de oku, çelişki ara
- [ ] D1 Son tam test, son tarama, özet

## Kayıtlar

### Tur 0 (08:40)
- Yapılan iş: Bu dosya oluşturuldu.
- Test/hata durumu: Son tam test 920 geçti, 14 atlandı (08:35, ce4649f).
- Sonraki 1 adım: BIST, küresel hisse ve altın ekranlarını gerçek veriyle açıp hataları listelemek.
- Durum: CONTINUE

### Tur 1 (08:42)
- Yapılan iş: Motor pazara duyarlı oldu (kurum/pazar.py): fiyat adımı, masraf, açık mum saati.
- Test/hata durumu: 86 ilgili test geçti; 50 BIST hissesinin çıktısı birebir aynı (parmak izi).
- Sonraki 1 adım: A2: metinlerdeki TL, lira, BIST 100, BIST 50 sözleri pazara göre.
- Durum: CONTINUE
