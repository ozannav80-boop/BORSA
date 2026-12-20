# GÖREV: Teknik analiz motorunu 10/10 karneye ulaştır

Önce CLAUDE.md, DURUM.md, SARTNAME.md ve DUZELTME.md'yi oku. DUZELTME.md geçerlidir; bu dosya onu tamamlar, çelişirse bu dosya geçerlidir. Bu iş için CLAUDE.md'deki "tek adım yap, dur" ve "üzerine ekle" kuralları geçersiz. Soru sormadan sonuna kadar git. Yalnızca veri silmek veya main'e göndermek gerekirse dur.

"10/10" analizin kalitesidir (aşağıdaki karne), fiyatı bilme garantisi değildir. Karneyi tutturmak için test gevşetme, eşiği sonuca göre ayarlama, geçmeyen maddeyi geçmiş gösterme.

## 0) Hazırlık
- `analiz-motoru-10` dalında çalış. Kaydedilmemiş iş varsa önce commit et.
- Proje klasöründeki `al_sinyali_ve_karne.patch` dosyasını `git am --keep-cr` ile uygula. Olmazsa `git am --abort`, sonra `git apply --3way` dene. O da olmazsa nedenini DURUM.md'ye yaz ve devam et. Patch dosyasını commit etme.
- Patch şunları getirir: `al_sinyali.py`, Bugün sayfasında AL listesi, `olcum/seviye_karnesi.py`, RAPOR_35. Bunları yeniden yazma.
- Bazı dosyalar CRLF satır sonlu. Satır sonlarını koru; `git diff --stat` yalnız gerçek değişikliği göstersin.
- Tek dosyaya birleştirme, baştan yazma, özellik silme, yeni gösterge ekleme yok.

## 1) Bugünkü durum (31 hisse x 250 gün, ölçüldü)
- Gösterilen seviyelerin %73'ü 0,6 ATR'den geniş, %35'i uzaklık sınırının dışında.
- Alım yerlerinin %31'i 1,5 ATR'den fazla aşağıda; fiyat 10 günde alım yerlerinin %52'sine ulaşıyor.
- Seviyeye değince 5 günde 1 ATR dönme oranı %39,3; rastgele seviyede de %39,3.

## 2) Seviyeler (`analiz_motoru.seviyeler`, `sec_seviyeler`; DUZELTME A)
- Aday: teyitli günlük tepe/dip (n=3), sonraki 5 günde ters yönde en az 1 ATR hareket olduysa. Tepki oluşana kadar aday değildir.
- Günlük adaylar son 120 gün; daha eskisi yalnız haftalık tepe/dip ise. Haftalıkta yalnız tamamlanmış hafta.
- Kümeleme: aralık en çok 0,5 ATR, genişlik en çok 0,6 ATR. Ana çizgi = dönüşlerin medyanı. `GENISLIK_MIN_ATR` ile yapay genişletmeyi kaldır: tek dönüşlü seviye tek çizgidir (yoksa TUPRS 347,75 fiyatı içine alıyor).
- Güçlü = en az 2 ayrı dönüş veya haftalık. Fiyata EN YAKIN 2 güçlü destek + 2 güçlü direnç seç.
- Sınır: ana çizgi fiyattan en çok min(3 ATR, %10) uzakta. Dışındakiler yalnız koçta "uzak seviye". Yoksa "yakında belirgin destek/direnç yok".
- Tek dönüşlüler "zayıf ara seviye"; 50/200 günlük ortalama "hareketli destek/direnç". Her seviyede dönüş tarihleri yazsın.

## 3) Alım yeri (yeni fonksiyon `kapilar`; DUZELTME B)
- Geri çekilme kapısı: en yakın güçlü ve sınanmış destek, fiyattan en çok 1,5 ATR aşağıda, bant en çok 0,5 ATR. Onay: banda değip üstünde yeşil kapanış.
- Kırılım kapısı: dirençleri aşağıdan yukarı dene; bir sonraki güçlü dirence net R/Ö en az 1,5 olan ilk direncin üst ucu. Onay: günlük kapanış + hacim en az 1,2 kat.
- Üstte güçlü direnç yoksa hedef uydurma: "hedef hesaplanamıyor" yaz, kapı uygun değildir. Zirvedeki hisseleri AL listesi (A5) ele alıyor.
- Zarar kes: yapının 0,25 ATR altı ve girişten en az 1 ATR. R/Ö masraf sonrası net (`olcum/maliyet.py`: her yönde %0,15 + 1 fiyat adımı).
- `en_fazla` yalnız üst sınırdır, asla "beklenen fiyat" değildir. `min(adaylar)` seçimini kaldır.
- İki kapı da uygun değilse `beklenen_fiyat` None, metin: "Şu an ne aşağıda ne yukarıda uygun alım yeri var" + nedeni. SARTNAME'deki "BEKLE'de her zaman fiyat olur" kuralının yerine bu geçer. SARTNAME.md, `tests/test_tek_motor.py` ve `olcum/karne_analiz.py`'yi yalnız buna ve net R/Ö'ye göre güncelle; değişen her testin nedenini DURUM.md'ye yaz.

## 4) Karar, anlatım, ekran (DUZELTME C ve F'nin tamamı)
- Uzun vade iptali fiyatın üstünde, kısa iptal uzun iptalin altında olamaz.
- Her kartta "6 şarttan kaçı tamam": piyasa, güç, yapı, seviye, hacim/onay, R/Ö.
- Anlatım en çok 110 kelime, cümlede en çok 2 sayı. Okuyan borsa bilmiyor: "şu fiyatın üstünde kapanırsa şuraya gidebilir" dili.
- Özet, Analiz, Bugün ve tarayıcı aynı kararı `analiz_motoru`'ndan okusun.
- Bugün'deki "AL sinyalleri" ayrı, adı belli bir kuraldır; kaldırma, şartlarını değiştirme. Hisse o listedeyse hisse sayfasında tek satırla etiketi ve kanıt durumu yazsın.

## 5) Araştırmadan gelen sınırlar
- RSI, MACD, Fibonacci, mum formasyonları, uyumsuzluk, Elliott, order block/FVG karara girmez; yalnız "Derin analiz"de bilgi.
- Ölçüldü ve geçmedi, AL kuralı olarak geri getirme: geri çekilme (A1), aşırı satımdan dönüş (A3), 5 günlük zirve (A4), K1-K4, BOS/CHoCH, destekten alım.
- Yeni alım kuralı gerekirse önce şartını yazıp commit et, sonra ölç. 2025-2026 verisiyle ayar yapma.
- Sinyal t kapanışında, işlem en erken t+1. Kesin kazanç dili yok. Her ekranda "Yatırım tavsiyesi değildir".

## 6) Çalışma şekli
- Sıra: 2, 3, TUPRS kontrolü (DUZELTME D), 4, karne. Her maddede: hatayı yakalayan test, düzeltme, bütün testler, commit, DURUM.md.
- 2 ve 3 bitince TUPRS, BIMAS, THYAO, GARAN, ASELS, EREGL grafiklerini aç ve bak: çizgiler fiyatın gerçekten döndüğü yerde mi? Değilse kuralı düzelt; hisseye özel istisna yazma, beklenen sayıları koda gömme.
- Limit dolmaya yakınsa testleri geçir, commit et, dalı GitHub'a gönder, kalanı DURUM.md'ye yaz. Yeni oturum DURUM.md'den devam eder.

## 7) 10/10 karnesi (her madde 1 puan, kanıtsız puan yok)
1. **Dar ve yakın seviye:** 0,6 ATR'den geniş bölge 0; uzaklık sınırını aşan 0.
2. **Gerçek seviye:** her ana seviyenin dönüş tarihleri grafikte görünüyor; 6 hissenin grafiğinde gözle yanlış çizgi 0; TUPRS kontrolü tutuyor ya da 1 ATR'yi aşan fark açıklanmış.
3. **Alım yeri:** 1,5 ATR'den uzak geri çekilme alımı 0; güçlü seviyeye dayanmayan alım 0; uygun yer yoksa "yok" yazıyor.
4. **Risk hesabı:** zarar kes, net R/Ö, lot ve fiyat adımı en az 3 elle hesapla aynı; net R/Ö 1,5 altında önerilen alım 0.
5. **Çelişki yok:** Özet, Analiz, Bugün, tarayıcı, PDF ve Telegram arasında karar ve fiyat farkı 0.
6. **Yasaklar:** piyasa kırmızıyken ŞARTLAR TAMAM 0; fiyatın üstünde uzun iptal 0; önbellek yokken sahte "100 GÜÇLÜ" 0.
7. **Anlaşılırlık:** kodu görmeyen ayrı alt ajan 12 analizi okur; kararı, nedenini ve iptal fiyatını 12'sinde doğru söyler, "çelişkili/saçma" dediği madde 0.
8. **Ekran:** 375 px telefonda yatay taşma 0; kararı, alım yerini ve zarar kesi görmek için kaydırma gerekmez; aynı bilgi iki kez yazmaz.
9. **Dürüstlük:** her kararın altında kanıt durumu yazıyor; alım yerine ulaşma ve seviyenin rastgeleye göre dönme oranı eski/yeni yan yana raporlanmış (kötü çıkarsa da puan alır, gizlenirse almaz).
10. **Sağlamlık:** geleceği görme testi ve bütün testler geçiyor; kayıp özellik 0; kişisel veriye dokunulmamış.

**Döngü:** Karneyi çalıştır. Puan alamayan maddeyi düzelt, bütün karneyi baştan çalıştır. 10/10 olana kadar tekrarla. Bir madde üç denemede geçmezse nedenini yaz, diğerlerine geç, sonra dön. 10/10 değilse "bitti" deme, gerçek puanı yaz.

Ölçüm: `python -m olcum.seviye_karnesi --ad yeni` (eskisi `olcum/sonuclar/seviye_karnesi_eski.json`) ve `python -m olcum.karne_analiz`.

## Teslim
Karne tablosu ve kanıtları, eski/yeni ölçüm tablosu, TUPRS/BIMAS/THYAO ekran görüntüleri, TUPRS anlatımının tam metni, test çıktısı, yapılamayanların listesi. Dalı GitHub'a gönder, main'e birleştirme.
