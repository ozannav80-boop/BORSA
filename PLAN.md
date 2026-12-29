# Yatırım Paneli: Sadeleştirme ve Tutarlı Tahmin Planı

Bu dosya Claude Code'a verilmek için yazıldı. Her aşama ayrı bir oturumda yapılabilir.
Sıra önemli: **önce ölç, sonra teknik analizi güçlendir, sonra motoru kur, en son ekranı sadeleştir.**

## Bağlam

- Dosyalar: `yatirim_paneli.py` (Streamlit, ~8.300 satır) ve `hisse_analiz.py` (~310 satır). Panel, `hisse_analiz.py`'yi `ha` olarak içe aktarıyor.
- Çalıştırma: `pip install streamlit plotly yfinance pandas numpy reportlab` → `python -m streamlit run yatirim_paneli.py`
- Veri kaynağı: yfinance, günlük mumlar, `auto_adjust=True`.
- Kullanıcı hem **1–2 günlük kısa işlemler** hem de **uzun vadeli (haftalar–aylar)** pozisyonlar açıyor. Ağırlıklı olarak BIST (`.IS`) kullanıyor, ABD hisseleri ve emtia da var.
- Kullanıcının isteği: Az sekme, az kalabalık, sade Türkçe. Tutarlı tahminler ve daha iyi bir teknik analiz.

## Bugünkü durumda tespit edilen sorunlar

1. **Birbiriyle yarışan çok sayıda karar sistemi var.** Aynı hisse için farklı yerlerde farklı karar çıkabiliyor:
   - `hisse_analiz.sinyal()` (GÜÇLÜ AL / KADEMELİ AL / İZLE / UZAK DUR)
   - `teknik_skor()` + `temel_ozet()` → `birlesik` skor
   - `analist_yorumu()`, `basit_karar()` (AL / BEKLE / ALMA, SAT / AZALT / TUT)
   - `sonuc_karari()` (OLUMLU / BEKLE / OLUMSUZ, elle verilmiş +1/-1 puanlar)
   - `usta_analiz()` (7 maddelik kontrol listesi), `kanit_dengesi()`, `karar_ozet_hesapla()`
2. **Göstergeler iki farklı şekilde hesaplanıyor.** Örneğin RSI, `hisse_analiz.teknik()` içinde SMA ile, panelde (`rsi()`) Wilder yöntemiyle hesaplanıyor.
3. **Puanlar ve eşikler elle seçilmiş, hiçbiri ölçülmemiş.** Örneğin `sonuc_karari` içinde `puan >= 3` → OLUMLU. Var olan testler (`tahmin_geri_test`, `a1_walk_forward`) son kararın kendisini değil, seviye olasılıklarını ya da basit RSI/MACD/SMA stratejilerini test ediyor.
4. **Ekran aşırı kalabalık:** 7 ana sekme, yaklaşık 22 alt sekme, 18 açılır bölüm, "Usta modu" anahtarı ve çok sayıda ayar kaydırıcısı var.
5. **Global değişkenler kullanılıyor** (`BAGLAM`, `KS_AYAR`). Sonuç, kullanıcının ayarlarına bağlı olarak değişiyor, bu da tutarlılığı bozuyor.

## Değişmez kurallar (her aşamada geçerli)

- **Geleceği görme yasak (lookahead).** t günündeki karar sadece t günü kapanışına kadar olan veriyle verilir. Her yeni özellik için bunu doğrulayan bir test yazılır.
- **Her şey maliyet düşüldükten sonra ölçülür.** BIST için varsayılan olarak tek yön %0,10 komisyon ve %0,05 kayma.
- **Basit kural, karmaşık kuralı ancak test görmemiş veride açıkça yenerse yerini alabilir.**
- **Tek gerçek kaynak:** Göstergeler tek bir modülde, karar ise tek bir fonksiyonda üretilir. Ekran sadece bunları gösterir, kendi kararını üretmez.
- **Eski dosyaya dokunmadan önce** kopyası `eski/` klasörüne alınır. Her aşama ayrı commit olarak kaydedilir.
- Arayüzdeki tüm metinler sade Türkçe olur ve "Yatırım tavsiyesi değildir" notu korunur.

---

## Aşama 0: Hazırlık (yarım gün)

**Amaç:** Kodu, üzerinde güvenle çalışılabilir hale getirmek. Davranış değişmez.

- Git deposu aç, mevcut iki dosyayı ilk commit olarak kaydet.
- `requirements.txt` ekle.
- Hiçbir şeyi silmeden şu modülleri ayır:
  - `veri.py`: yfinance yükleme, önbellek ve veri kontrolü
  - `gostergeler.py`: RSI (Wilder), MACD, ATR, ADX, OBV, SMA/EMA, stokastik. **Tek bir sürüm olacak.**
  - `motor.py`: Şimdilik boş, 2. aşamada dolacak.
  - `olcum/`: Test ve ölçüm betikleri
- `pytest` kur. Göstergeler için birkaç sabit veri testi ve bir "geleceği görmüyor" testi yaz. Bu test, serinin sonunu kesince geçmiş değerlerin değişmediğini doğrular.

**Bitti sayılır:** Uygulama eskisi gibi açılıyor ve `pytest` yeşil.

## Aşama 1: Ölç, mevcut sinyaller ne kadar tutuyor? (1–2 gün)

**Amaç:** Hangi sinyalin ve göstergenin gerçekten işe yaradığını rakamla görmek. Bu adımda karar motoru değiştirilmez.

- **Test evreni:** BIST30 hisseleri (güncel liste) + XU100 endeksi + 5–10 büyük ABD hissesi. Son 5–8 yıllık günlük veri kullanılır. Not: Bugünkü BIST30 listesini kullanmak "hayatta kalan hisse yanlılığı" yaratır, bu raporda belirtilir.
- **`olcum/karar_testi.py`:** Her hisse ve her gün için mevcut karar fonksiyonlarını *o güne kadarki veriyle* çalıştırır. Kapsanacak fonksiyonlar: `basit_karar`, `sonuc_karari`, `teknik_skor`, `ha.sinyal`. Sonuç şu iki vadede ölçülür:
  - **Kısa vade:** 1 ve 2 gün sonraki getiri. Ayrıca stop ve hedef verilmişse, 2 gün içinde hangisinin önce görüldüğü.
  - **Uzun vade:** 20 ve 60 gün sonraki getiri.
- **`olcum/gosterge_testi.py`:** Her göstergenin tek başına öngörü gücü ölçülür. Göstergeler: RSI(2), RSI(14), fiyatın EMA20'ye uzaklığı (ATR cinsinden), ADX rejimi, hacim oranı, endekse göre güç, SMA200 eğimi, haftalık trend, mum formasyonları, uyumsuzluklar, destek/direnç yakınlığı. Her gösterge 5 dilime ayrılır ve her dilimdeki ileri getiri hesaplanır.
- **Rapordaki ölçütler:** İsabet oranı, ortalama kazanç / ortalama kayıp, işlem başı beklenen getiri (maliyet sonrası), işlem sayısı, en büyük düşüş ve olasılık tahminleri varsa Brier skoru ile kalibrasyon tablosu. **Karşılaştırma ölçütleri:** "her zaman al", "al ve tut" ve rastgele giriş.
- **Çıktı:** `olcum/RAPOR_1.md`. Sade Türkçe, en fazla bir sayfa özet ve altında tablolar. Kullanıcıya hangilerinin işe yaradığını, hangilerinin gürültü olduğunu söyler.

**Bitti sayılır:** Rapor, her karar sistemi ve her gösterge için iki vadede maliyet sonrası sonucu ve karşılaştırma ölçütlerine göre farkı gösteriyor.

## Aşama 2: Daha güçlü ve güvence veren teknik analiz (3–4 gün)

**Amaç:** Teknik analizi "çok gösterge" değil, **kanıtlı kurulumlar** üzerine kurmak. Güvenceyi üç şey sağlar: (1) birden fazla bağımsız işaretin aynı yönü göstermesi, (2) aynı kurulumun geçmişte ölçülmüş başarı kaydı, (3) emin olunmayan durumda işlem önermemek.

### 2.1 Piyasa rejimi filtresi (her sinyalden önce)
- Her gün için rejim belirlenir: **Yükselen trend / Düşen trend / Yatay / Aşırı oynak.** Ölçütler: SMA50–SMA200 dizilişi, SMA200 eğimi, ADX(14), ATR yüzdesinin 1 yıllık dağılımdaki yeri.
- Aynı rejim **XU100 endeksi** için de hesaplanır. Endeks düşen trend ya da aşırı oynak rejimdeyse kısa vadeli AL sinyallerinin eşiği yükseltilir ya da sinyal BEKLE'ye çevrilir.
- Her kurulum sadece işe yaradığı rejimde çalışır. Örneğin geri çekilmede alım sadece yükselen trendde, aşırı satımdan dönüş sadece yatay rejimde.

### 2.2 Çoklu zaman dilimi uyumu
- **Haftalık** ana yönü, **günlük** kurulumu, **60 dakikalık** veri ise giriş zamanlamasını verir. yfinance son ~730 günün 60 dakikalık verisini sağlıyor.
- Kısa vadeli AL sinyali için haftalık yön aşağı olmamalı, ayrıca 60 dakikalıkta dönüş onayı gelmeli (örneğin son yüksek kırılımı ya da VWAP üstü kapanış).

### 2.3 Kurulum kütüphanesi (her biri ayrı test edilir)
Her kurulum aynı arayüzü uygular: `tespit(d) -> {"var": bool, "yon": +1/-1, "giris", "stop", "hedef"}`. Aday kurulumlar şunlar (bazıları kodda zaten var: `holy_grail`, `vcp`, `pocket_pivot`, `td_kurulum`, `elder_impulse`, `wyckoff`):
- **Trendde geri çekilme:** Yükselen trendde EMA20/EMA50'ye dokunup dönüş mumu
- **Kısa vadeli aşırı satım dönüşü:** RSI(2) < 10, fiyat SMA200 üstünde
- **Sıkışma sonrası kırılım:** Bollinger/ATR daralması (VCP) ve ardından hacimli direnç kırılımı
- **Destekten ret / dirençten ret:** Seviye tutunması ve ertesi gün onay
- **Başarısız kırılım (tuzak):** Direnci kırıp aynı gün ya da ertesi gün altına dönme
- **Boşluk (gap) davranışı:** Boşluklu açılış sonrası 1–2 günlük devam ya da dolma eğilimi
- **Uyumsuzluk:** RSI/MACD uyumsuzluğu, sadece seviyeyle birlikte görüldüğünde

Aşama 1'in ölçüm altyapısıyla her kurulum için şunlar raporlanır: görülme sayısı, isabet oranı, ortalama kazanç/kayıp, maliyet sonrası beklenen getiri ve rejime göre kırılım. **Test görmemiş veride kendini kanıtlayamayan kurulum ekrandan kaldırılır.**

### 2.4 Daha sağlam seviyeler
- Destek ve direnç tek bir yöntemle değil, birkaç bağımsız kaynağın çakışmasıyla belirlenir: swing dip/tepeler, **hacim profili** (en çok işlem gören fiyat bölgeleri), yuvarlak sayılar, önceki gün/hafta yüksek-düşük, SMA200. Mevcut `seviye_kalitesi` ve `keskin_seviyeler` bu iş için yeniden kullanılır.
- Her seviyeye bir güç puanı verilir: kaç kez test edilmiş, kaç kaynakla çakışıyor, ne kadar hacim görmüş. Sadece en güçlü 2 destek ve 2 direnç gösterilir.

### 2.5 Güven puanı ve "işlem yok" kuralı
- Her sinyal için **güven puanı** üç şeyden oluşur: aynı yönü gösteren bağımsız işaret sayısı (rejim, çoklu zaman dilimi, kurulum, seviye, hacim, endeks), kurulumun geçmiş isabeti ve olasılığın kalibrasyonu.
- **Güven belirlenen eşiğin altındaysa sinyal BEKLE olur.** Böylece daha az ama daha güvenilir sinyal üretilir. Eşik, Aşama 1 altyapısıyla isabet ve işlem sayısı dengesine göre seçilir.
- Her sinyalin yanında **kanıt satırı** gösterilir: *"Bu kurulum bu hissede ve benzer hisselerde son 5 yılda 84 kez görüldü. 2 gün içinde %61'i hedefe stoptan önce ulaştı. Ortalama kazanç %2,1, ortalama kayıp %1,2."*
- Her sinyalde **geçersiz kılma seviyesi** net olur: "Gün sonu X altında kapanırsa bu analiz geçersizdir."

**Bitti sayılır:**
- Her kurulumun kanıt tablosu `olcum/RAPOR_2_TEKNIK.md` dosyasında.
- Sadece kanıtlı kurulumlar motora giriyor.
- Güven eşiğinin üstündeki sinyallerin isabet oranı, tüm sinyallerinkinden belirgin şekilde yüksek.

## Aşama 3: Tek ve tutarlı tahmin motoru (3–5 gün)

**Amaç:** Bütün karar sistemlerinin yerine, iki vadeli tek bir motor koymak.

`motor.py` içinde tek bir giriş noktası olacak:

```python
def karar(d: pd.DataFrame, endeks: pd.DataFrame | None, temel: dict | None) -> dict:
    return {
      "kisa": {"sinyal": "AL"|"BEKLE"|"SAT", "olasilik": 0.0-1.0,
               "giris": float, "stop": float, "hedef": float, "guven": 0-100, "kanit": str, "gecersiz": float, "nedenler": [str, str, str]},
      "uzun": {...aynı yapı...},
      "celiski": str | None,   # iki vade farklıysa tek cümlelik açıklama
      "veri_uyarisi": str | None,
    }
```

- **Kısa vade motoru (1–2 gün):**
  - Girdi olarak Aşama 2'deki rejim, çoklu zaman dilimi, kanıtlı kurulumlar, seviyeler ve güven puanı kullanılır. Bunlara ek olarak Aşama 1'de işe yaradığı kanıtlanan göstergeler de girer. Güçlü adaylar: aşırı satım/alım (RSI(2), EMA20 uzaklığı), trend filtresi (SMA200, haftalık trend), ADX rejimi, hacim, endeksin günlük yönü ve hissenin endekse göre gücü.
  - Yöntem önce şeffaf bir kural seti ile denenir, sonra lojistik regresyon ile karşılaştırılır. Hangisi test görmemiş veride daha iyiyse o seçilir. Olasılıklar kalibre edilir: "%60" diyorsa geçmişte gerçekten yaklaşık %60 tutmuş olmalı.
  - Stop ve hedef, ATR ile en yakın destek/direncin birleşimiyle belirlenir. Risk/ödül oranı 1,5'in altındaysa sinyal **BEKLE** olur.
- **Uzun vade motoru (haftalar–aylar):**
  - Girdiler: trend aşaması (fiyat > SMA200, SMA200 eğimi, Weinstein evresi), 3–12 aylık endekse göre güç ve temel kalite (mevcut Piotroski, Altman ve borç/nakit akışı hesapları yeniden kullanılır).
  - Stop haftalık yapıya göre belirlenir, hedef 20–60 günlük olur.
- **Test yöntemi:** Walk-forward (genişleyen pencere ile yılda bir yeniden eğitim). Eğitim ve test arasında vade kadar boşluk bırakılır. Son 12 ay hiç dokunulmayan son sınav verisi olarak ayrılır.
- **Eşikler sabitlenir.** Kullanıcı ayarı (kaydırıcılar, usta modu) sonucu değiştiremez.
- **Eski karar fonksiyonları** (`basit_karar`, `sonuc_karari`, `usta_analiz`, `kanit_dengesi`, `karar_ozet_hesapla`, `teknik_skor` ile `birlesik` skor, `ha.sinyal`) motoru çağıracak şekilde değiştirilir ya da kaldırılır.
- **Tahmin karnesi:** Motorun her gün verdiği kararlar `tahmin_defteri.csv` dosyasına yazılır. Gerçekleşen sonuçla karşılaştırılarak canlı isabet oranı gösterilir. Mevcut `tahmin_deftere_yaz` ve `tahmin_defteri_puanla` bu iş için uyarlanır.

**Bitti sayılır:**
- Son sınav verisinde iki vadenin her biri için maliyet sonrası beklenen getiri pozitif.
- Karşılaştırma ölçütlerini geçiyor ve kalibrasyon makul.
- Sonuçlar `olcum/RAPOR_3.md` dosyasında.

Bu koşul sağlanmazsa motor yine de kurulur. Ancak ekranda "bu vade için güvenilir sinyal yok" diye dürüstçe yazar.

## Aşama 4: Ekranı sadeleştir (2–3 gün)

**Amaç:** Açılışta tek bakışta karar. Detaylar gizli ama ulaşılabilir.

- **En fazla 3 sekme:**
  1. **Karar:** Üstte yan yana iki kart, **Kısa vade (1–2 gün)** ve **Uzun vade**. Her kartta büyük bir sinyal (AL / BEKLE / SAT), güven yüzdesi, kanıt satırı, giriş, stop, hedef, geçersiz kılma seviyesi ve 3 kısa "neden" bulunur. Çelişki varsa altında tek bir cümle gösterilir. Kartların altında seviyelerin çizildiği tek bir grafik ve motorun canlı karnesinden tek satır olur (örneğin "Son 60 kararda %57 isabet").
  2. **Detay:** Kapalı açılır bölümler: Teknik göstergeler, Temel analiz ve değerleme, Haberler, Test sonuçları.
  3. **Araçlar:** Portföy, Tarayıcı (motoru kullanarak sinyal verenleri listeler), Pozisyon hesabı, VİOP, PDF rapor, Yedekleme.
- **Kenar çubuğunda sadece** sembol girişi ve "Verileri yenile" kalır. Usta modu, ATR çarpanları ve seviye kaydırıcıları kaldırılır.
- **Tekrar eden anlatılar kaldırılır:** "Analist yorumu (uzun metin)", "Ayrıntılı anlatı", senaryolar, fiyat merdiveni ve usta kontrol listesi. Bunların içindeki değerli bilgi "neden" maddelerine ya da Detay sekmesine taşınır.
- Tüm metinler kısa ve sade olur. Teknik terimin yanında parantez içinde tek kelimelik açıklama verilir.

**Bitti sayılır:**
- Uygulama açıldığında tek ekranda, kaydırmadan iki vadenin kararı görünüyor.
- Ana dosya önemli ölçüde kısalmış, eski kod `eski/` klasöründe duruyor.
- Kullanıcı 5 hisse üzerinde deneyip onay veriyor.

---

## Aşama 5: Analiz sonrası eklemeler (12.12.2026)

Aşama 0, 2, 3 ve 4 uygulandıktan sonra bütün plan ve raporlar yeniden incelendi. Aşama 1 (RAPOR_1, eski karar
fonksiyonlarının ölçümü) **atlandı**: o fonksiyonlar Aşama 4'te `eski/` klasörüne taşındı ve artık kullanılmıyor.

### Bulunan eksikler
1. **Tek gerçek kaynak kuralı yeniden bozulmuştu.** Motor iki vadede BEKLE derken `anlatim.net_karar()` + `plan.py` +
   `etkenler.py` ayrı bir "NET KARAR" (AL / LİMİT EMİRLE AL) üretiyordu.
2. **Araştırmanın en güçlü bulgusu kullanılmamıştı.** RAPOR_2'de 20 günlük getiri 12-1 momentum, SMA200 eğimi, ADX ve
   6 aylık göreceli güç dilimlerinde düzenli artıyordu: bu, hisseler arası sıralama sinyalidir. Motor ise her hisseyi
   tek başına zamanlamaya çalışıyordu.
3. Getiriler yalnızca mutlak ölçülüyordu (BIST'te enflasyon şişirir); endekse göre fazla getiri yoktu.
4. Aynı günlerde açılan işlemler t değerini şişiriyordu; 14 kurulum × 4 rejim × 2 vade seçiminde çoklu test düzeltmesi yoktu.
5. Kısa vade sonucu tek maliyet varsayımına (%0,30) dayanıyordu.
6. Sonradan eklenen plan, dış etken ve büyük oyuncu modülleri evren genelinde ölçülmeden kararı değiştiriyordu.
7. Portföy düzeyi sonuç (eşzamanlı pozisyon, özsermaye eğrisi, düşüş) yoktu.
8. Canlı karne yalnızca panelde açılan hisselerle, çok yavaş birikiyordu.

### Yapılanlar
- **5.1 Ölçüm altyapısı** (`olcum/altyapi.py`): `fazla_getiri`, `endeks_donemi_getirisi`, haftaya göre kümelenmiş
  `tarih_bootstrap` (güven aralığı), `bootstrap_p` + `bh_duzeltme` (çoklu test), `maliyet_duyarlilik` (%0,10/0,20/0,30),
  `portfoy_ozet`.
- **5.2 Hisseler arası sıralama** (`siralama.py`, `olcum/siralama_testi.py` → `olcum/RAPOR_5_SIRALAMA.md`): her ay sonu
  beş işaretin eşit ağırlıklı yüzdelik sırası, en güçlü 5 BIST hissesi bir ay. Geçme şartı sonuçlardan önce yazıldı.
- **5.3 Ek modüller evren genelinde** (`olcum/ek_modul_testi.py` → `olcum/RAPOR_4_EKLER.md`, `olcum/sonuclar/ekler.json`):
  Aşama 2 kurulumları yeniden (endekse göre, bootstrap, BH, maliyet), plan kuralı, dış etkenler, büyük oyuncu izi.
- **5.4 Tek karar kuralı geri geldi** (`anlatim.motorla_uzlastir`, `karari_ayarla(..., ekler)`): üst etiket motoru aşamaz;
  plan kuralı kanıtlı değilse alım planı "Koşullu plan" olarak gösterilir; kanıtsız etken/mal boşaltma kararı değiştirmez.
  Hisse başı plan karnesi 100 işlemden azsa evren ortalamasına doğru dengelenir. Panel, tarayıcı ve `hisse_analiz.py`
  raporu aynı kuralı kullanır.
- **5.5 Canlı karne** (`olcum/gunluk_defter.py`): her iş günü bütün evren için motor kararı `tahmin_defteri.csv`'ye,
  ay sonlarında sıralamanın ilk 5'i `siralama_defteri.csv`'ye yazılır. Görev Zamanlayıcı komutu dosyanın başında.
- **5.6 Portföy düzeyi özet**: RAPOR_5 içinde (sıralama portföyü ve kanıtlı kurulumların 5 pozisyonlu portföyü).

### Sonuçlar (özet; ayrıntı raporlarda)
- Sıralama kuralı geliştirme ve doğrulamada XU100'ü ve eşit ağırlıklı evreni maliyet sonrası geçti. **Ama** evren bugünün
  büyük hisselerinden seçildiği için hayatta kalan hisse yanlılığı en çok bu kuralı iyi gösterir. Asıl sınav canlı
  sıralama defteridir. Panel bu yüzden sıralamayı karar olarak değil, bilgi satırı olarak gösterir.
- Plan kuralı, dış etkenler ve büyük oyuncu izi evren genelinde kanıtlanamadı → kararı değiştiremezler.
- Aşama 2'nin "kanıtlı" uzun vade kurulumları kümelenmiş güven aralığıyla şanstan ayırt edilemiyor; hiçbir kurulum
  çoklu test düzeltmesini geçmiyor. Kısa vadede %0,10 maliyette bazı kurulumlar pozitife dönüyor ama aralıkları sıfırı içeriyor.

### Sıradaki adımlar
- Canlı defterlerde en az 6 ay (sıralama için en az 12 ay sonu) birikince karne yeniden değerlendirilir.
- Evren genişletme: BIST100 + likidite filtresi; mümkünse endeksten çıkmış hisselerle (hayatta kalan yanlılığını azaltmak için).
- Sıralama canlıda da endeksi geçerse motorun uzun vade kartına "sıralamada ilk 5" kapısı eklenebilir (ayrı walk-forward ile).

## Aşama 6: Trader analizi (grafik okuma)

Amaç: teknik bölümü bir trader'ın grafiği okuduğu biçime getirmek (kullanıcının örneği: EUPWR, yatay bant + Bollinger +
RSI/MACD). Rakiplerden alınanlar: Trading Central (tercih / pivot / alternatif senaryo), Autochartist (formasyon +
olayın geçmiş istatistiği, en az 2–3 temas), TrendSpider (otomatik çizgiler, çoklu zaman dilimi), SMC (tepe/dip yapısı,
BOS/CHoCH), Türk analist pratiği (yatay bant kırılımı, Bollinger sıkışması, hacim onayı ≥ 1,5×, RSI > 50, MACD dönüşü).

Yapılan:
- `trader.py`: piyasa yapısı (YT/AT/YD/AD, BOS/CHoCH), yatay bant kutusu ve ölçülen hedef, sıkışma (Bollinger yüzdeliği,
  TTM, NR7, iç mum), RSI ortalaması / MACD histogram dönüşü / uyumsuzluk, ortalama dizilimi ve dinamik seviyeler,
  hacim profili (POC, değer alanı), son dip/zirveden çapalı VWAP, OBV, mum ve grafik formasyonları (ikili dip/tepe,
  TOBO/OBO, üçgenler), Fibonacci, haftalık görünüm; sonuçta tercih + pivot + alternatif + onay listesi.
  Tarif eder, **karar vermez** (karar motor.karar()'da kalır).
- `harita.harita(..., ek=)`: trader seviyeleri (bant, son tepe/dip, POC, VWAP, Fibonacci) seviye haritasına katılır.
- Panel: grafikte bant kutusu, tepe/dip etiketleri, pivot ve POC çizgisi; Karar sekmesinde "Trader analizi" kartı.
  `hisse_analiz.py` raporunda 6. bölüm.
- `olcum/trader_testi.py` → `olcum/RAPOR_6_TRADER.md` + `sonuclar/trader_istatistik.json`; panel her olayın yanına
  "geçmişte ne oldu" cümlesini yazar.

Sonuç (10 gün, maliyet sonrası, doğrulama 2024 – 10.12.2025): **hiçbir olay kanıt şartını geçmedi.** Yukarı kırılımlar
(bant, BOS/CHoCH, sıkışma) tabanın ve endeksin altında kaldı; aşağı kırılımlardan sonra fiyat çoğu zaman geri döndü
(bu evrende ortalamaya dönüş baskın). Hacimli bant kırılımları 20 günde %63–71 oranında ölçülen hedefe ulaşıyor, yaklaşık
%42–43'ü ilk 5 günde bandın içine geri dönüyor. Bu yüzden trader analizi bilgi olarak kalır ve motoru değiştirmez.

### Aşama 6b: tuzak, geri test, süpürme (12.12.2026)

Fikir ilk ölçümün doğrulama sonucundan doğduğu için kural ölçmeden önce ağırlaştırıldı: yeni olaylar geliştirme +
doğrulama + **son 12 ay** (11.12.2025 sonrası) üç dönemde de aynı yönde tutmalı (`olcum/trader_testi.py` başı).

Sonuç (10 gün, endekse göre geliştirme / doğrulama / son 12 ay):
- Başarısız aşağı kırılım → yukarı: **tutmadı** (yalnızca doğrulamada; diğer iki dönemde tabanın altında). Ortalamaya
  dönüş fikri tek başına işe yaramıyor; panelde "tek başına alım nedeni sayma" yazıyor.
- Aşağı kırılım sonrası geri test (kırılan alt sınıra aşağıdan gelip geçememe) → zayıflık: **kanıtlı**
  (−%0,34 / −%0,91 / −%0,55; doğrulamada %90 aralık −%1,48 … −%0,30, BH geçti). En sağlam bulgu.
- Başarısız yukarı kırılım → zayıflık: kanıtlı ama çok küçük (−%0,07 / −%0,10 / −%0,23; BH geçmedi).
- Yukarı geri test, dip/tepe süpürmesi: kanıtlı değil.
Kullanım: kanıtlı iki uyarı trader analizinde "Son günlerin olayları" bölümünde görünür ve görünüm puanını −2 etkiler.
motor.karar()'a girmez; etkisi küçük olduğu için yalnızca "yeni alım için uyarı".

Sonraki adımlar:
- ~~Görünüm puanı ölçülmeli~~ → Aşama 7'de ölçüldü, geçmedi.
- Canlı olay defteri kuruldu (12.12.2026): `olcum/gunluk_defter.py` her akşam son 5 veri gününde görülen trader
  olaylarını `olay_defteri.csv`'ye yazar (kanıtlı/kanıtsız etiketiyle, tekrar yazmadan) ve 10 gün sonra endekse ve
  evrenin aynı günkü ortalamasına göre puanlar. Yalnızca 12.12.2026 ve sonrası sayılır (öncesi ölçümde kullanıldı).
  Karar ölçütü önceden yazıldı: kanıtlı iki uyarı en az 30 canlı kayıtta endekse göre ortalama < 0 ve beklenen yönde
  oranı > %50 ise canlıda tutmuş sayılır; o zaman motorun uzun vade AL kapısına "son 5 günde aşağı geri test yok"
  filtresi ayrı walk-forward ile denenebilir.
- ~~Formasyonların isabeti ölçülmeli~~ → Aşama 7'de ölçüldü, hiçbiri kanıtlı değil.

## Aşama 7: Backtest denetimi: çalışmayan ve eksik olanlar (12.12.2026)

Amaç: uygulamada gösterilen ama ölçülmemiş ya da yanlı ölçülmüş şeyleri bulmak. Geçme şartları ölçmeden önce yazıldı
(her betiğin başında).

1. **Görünüm etiketi ve "tercih" satırı ölçüldü: GEÇMEDİ** (`olcum/gorunum_testi.py` → `RAPOR_8_GORUNUM.md`).
   41 hisse, 2018'den bugüne her 5. gün, 17 bin örnek. Doğrulamada "olumsuz" günler "olumlu" günlerden iyi gitti
   (10 gün sonra +%1,17'ye karşı +%0,34); puan dilimleri düzenli sıralanmıyor. "Tercih" aynı puandan geldiği için
   aynı sonuç. Panelde artık "Grafik görünümü (tarif)" olarak nötr renkte, ölçüm notuyla gösteriliyor; "Tercih"
   başlığı "Grafiğin okunuşu" oldu. Seviyeler, pivot ve bölümler tarif olarak kalır.
2. **Hayatta kalma yanlılığı sınandı** (`olcum/genis_evren.py` → `RAPOR_7_GENIS_EVREN.md`). Sıralama kuralı her ay
   o günkü en likit 100 BIST hissesine (417 hisselik veri, bugün endeks dışı olanlar dahil) değiştirilmeden uygulandı.
   Önceden yazılan şartla **geçti** (doğrulamada aylık XU100'e göre +%4,37, %90 aralık +%0,26 … +%8,76), ama:
   geliştirmede aralık sıfırı içeriyor (+%0,81, −%0,98 … +%2,55) ve en büyük düşüş %−53; geniş evrende kural küçük,
   spekülatif hisseleri seçti (2025: +%338; 2026 ağustos–eylül tek ayda %−57 ve %−31, seçilenlerin bazıları
   %60–80 düştü). Sonuç: yön doğru, ama BIST30 dışına çıkınca risk kabul edilemez. Panel listeyi büyük hisselerle
   sınırlı tutar. Kote olmaktan tamamen çıkmış hisselerin verisi olmadığı için yanlılık azaldı, sıfırlanmadı.
   Spekülatif hisse filtresi (fiyat/hacim sıçraması, piyasa değeri) sonradan eklenirse veriye uydurma olur;
   ancak canlı defterle sınanabilir.
3. **Panelde eksik olan**: testlerden geçen tek kural (aylık sıralama) panelde yalnızca açık hisse için bir cümleydi.
   Araçlar → **Sıralama** sekmesi eklendi: güncel liste, ilk 5, sonraki değişim günü, test sonucu, geniş evren
   uyarısı.
4. **Formasyonlar ölçüldü: hiçbiri kanıtlı değil** (`olcum/formasyon_testi.py` → `RAPOR_9_FORMASYON.md`).
   41 hissede her gün, panelde göründüğü haliyle (yalnızca o güne kadarki veri); oluşum (ilk görüldüğü gün) ve onay
   (boyun kırılımı) ayrı ölçüldü. Bazıları iki dönemde de TERS yönde: TOBO oluşumu endekse göre −%0,78 / −%0,74,
   OBO oluşumu +%0,49 / +%1,03. Bu ters bulgu sonradan kurala çevrilmedi (veriye uydurma olur). Onaylı ikili dipte
   ölçülen hedefe 40 günde değme %72–75, ama %41–64'ü 10 gün içinde boyun çizgisinin altına geri döndü.
   Panelde formasyonlar artık yön rengi almıyor; her birinin altında geçmiş sonucu yazıyor.
5. **Haftalık yapıya göre zarar kes ölçüldü: GEÇMEDİ, mevcut stop kaldı** (`olcum/stop_testi.py` → `RAPOR_10_STOP.md`).
   Aynı plan sinyalleri, aynı giriş ve hedef; yalnızca stop değişti (A: destek − 1 ATR; B: teyitli haftalık dip −
   0,5 ATR). B daha seyrek tetiklendi (stop olan %36–40, A'da %57–58) ve işlem başı getirisi yüksek, ama riski
   2,5–3 kat (%10–13'e karşı %4); aynı sermaye riskiyle daha az adet alındığından birim risk başına sonuç (R) aynı
   (B − A: −0,02 / −0,01, aralık sıfırı içeriyor), en kötü %5 işlem iki kat kötü, son 12 ayda her ölçüde kötü.
   Panel planında haftalık dip yalnızca bilgi olarak ("geniş zarar kes … adedi buna göre azalt") yazıyor.
6. **Karar sekmesi ölçüm sonuçlarına göre sadeleştirildi** (Aşama 4'ün tamamlanması). Yeni `kanit.py`: en üstte
   "Kanıt özeti" şeridi, testte tutanlar önce (aylık sıralama, kanıtlı zayıflık uyarıları), sonra tutmayanlar
   (istatistik motoru, grafik okuması ve plan), her satırda "testte tuttu / tutmadı" rozeti. Net karar kartı
   sadeleşti: plan sayıları yalnızca etiket AL ise açık, değilse "Plan sayıları … (kural testte tutmadı)" kapalı
   bölümünde. Trader bölümleri, büyük oyuncu izi, dış etkenler ve haberler kapalı başlıyor. Aynı özet
   `hisse_analiz.py` raporunun başında ("#### 0. KANIT ÖZETİ"). Testler: `tests/test_kanit.py`.
7. **Panel bütün bölümleriyle çalıştırıldı** (THYAO.IS, AAPL, GC=F; Karar, Detay'ın dört bölümü, Araçlar'ın tamamı,
   PDF): hata veren bölüm yok.
8. **Araçlar → Canlı karne sekmesi.** Akşam defteri (`olcum/gunluk_defter.py`) her çalışmada
   `olcum/sonuclar/canli_karne.json` yazar (`karne_ozeti`); panel yalnızca bu dosyayı okur, ağ kullanmaz. Sekmede:
   aylık sıralamanın her kaydı (süren ay dahil, bugüne kadarki getiri ve XU100 farkı), kanıtlı uyarıların kayıt
   sayısı ve önceden yazılan ölçüte ilerleme (30 kayıt), motorun canlı isabeti. Karar ölçütleri kodda sabit
   (`OLCUT_OLAY_N = 30`, `OLCUT_SIRALAMA_AY = 12`); ölçüt dolunca sekme "canlıda tuttu / tutmadı" yazar.
   Testler: `tests/test_olay_defteri.py` (sıralama aylarının süren/tamamlanan ayrımı, özet ve JSON).

9. **Panel açılışı hızlandırıldı** (ilk açılış THYAO 20 → 6 sn, AAPL 28 → 12,5 sn; sonuç değişmedi). Seviyeler yalnızca
   gereken günler için (`seviye_serisi(bas=)`, motor son 300 gün, plan karnesi test dönemi); etken testi pencereleri tek
   seferde; ağ istekleri aynı anda (`_on_yukle`, `veri.yukle`, `veri_topla`). Eşdeğerlik: `tests/test_hiz.py` ve
   41 hisse × 3 gün gerçek veri karşılaştırması (fark yok).

10. **Kurumsal teknik rapor (5 başlık).** Yeni `kurumsal_rapor.py`: rejim tespiti (trend / sıkışma / sıkışmadan genişleme /
    yüksek volatilite / yatay), çok ekollü görünüm (yapı, likidite havuzları ve eşit tepe/dip, FVG, premium/discount,
    anchored VWAP, VSA çaba/sonuç, ADX/DMI, Stokastik, CCI, ATR, Bollinger/Keltner squeeze, Fibonacci), yukarı/aşağı
    senaryolar (tetik, hedef, iptal) ve R:R tablosu, `[EKSIK VERİ]` / `[ARAŞTIRMA GEREKLİ]` listesi, backtest hipotezi.
    Panelde Karar sekmesinde kapalı bölüm (indirilebilir .md), `hisse_analiz.py` raporunda 7. bölüm. Seviyeler yalnızca
    veriden (trader senaryosu, seviye haritası, likidite havuzları); Elliott ve harmonik sayım uydurulmaz. Bu okumaların
    hiçbiri ölçülmedi: rapordaki `[ARAŞTIRMA GEREKLİ]` hipotezleri (sıkışma sonrası kırılım, düşen endekste göreli güç,
    likidite kabul/süpürme, FVG dolma) sıradaki ölçüm adaylarıdır. Testler: `tests/test_kurumsal_rapor.py`.

11. **Kurumsal rapordaki iki hipotez ölçülüyor** (`olcum/hipotez_testi.py` → RAPOR_11). Geçme şartları ölçümden ÖNCE,
    12.12.2026'da yazıldı. Evren 31 BIST + 10 ABD (`olcum/evren.py`); olay t kapanışında bilinir, t+1 açılışta alınır,
    maliyet sonrası (gidiş-dönüş %0,30); endekse göre = aynı penceredeki XU100 / S&P 500 getirisi düşülmüş.
    Fikirler Aralık 2026 THYAO verisine bakılarak doğdu, yani son 12 ay (11.12.2025 sonrası) içinden. Bu yüzden son 12 ay da
    üçüncü dönem olarak şarttır (Aşama 6b ile aynı kural).
    - **H1, sıkışma sonrası güçlü kırılım** (ana vade 10 gün). Olay: 5 gün önce Bollinger genişliğinin 120 günlük yüzdeliği
      ≤ 0,15; bugün kapanış önceki 20 günün en yükseğinin üstünde; kapanış ≥ gün yükseği × 0,995; hacim ≥ 1,5 × önceki
      20 günün ortalaması. Kontrol: aynı kırılım ve hacim şartı, sıkışma ve gün yükseğinde kapanış şartı olmadan.
      **Geçer** ancak: (a) geliştirme, doğrulama ve son 12 ayın üçünde de olay sonrası getiri tabanı geçer ve endekse göre
      fazla getiri > 0 (n ≥ 30 / 10 / 10); (b) geliştirme ve doğrulamada "ilk 5 günde kırılım seviyesinin altında kapanış"
      oranı kontrolünkinden düşük.
    - **H2, düşen endekste göreli güç** (ana vade 20 gün). Olay: hissenin 63 günlük getirisi − endeksin 63 günlük getirisi
      ≥ 0,25 ve endeks kapanışı 200 günlük ortalamasının altında; durum bir önceki gün sağlanmıyordu (duruma giriş günü).
      Kıyas tabanı: endeks 200 günlük ortalamanın altındayken bütün hisse-günlerin endekse göre 20 günlük fazla getirisi.
      **Geçer** ancak üç dönemde de (n ≥ 30 / 10 / 10) olayın endekse göre fazla getirisi > 0 ve kıyas tabanından büyük.
      Aynı giriş, endeks 200 günlük ortalamanın üstündeyken de ayrıca raporlanır (yorum için, şart değil).
    Geçen hipotez yalnızca kurumsal raporda "testte tuttu" etiketiyle gösterilir; motor.karar()'ı değiştirmez.
    **Sonuç (12.12.2026): ikisi de GEÇMEDİ** (`olcum/RAPOR_11_HIPOTEZ.md`).
    - H1, 10 gün endekse göre: +%0,37 / −%1,03 / +%0,08 (n 139 / 42 / 15). Geri dönüş geliştirme ve doğrulamada
      kontrolden az (%33'e karşı %42 ve %38), son 12 ayda fazla (%60'a karşı %49).
    - H2, 20 gün endekse göre: +%0,31 (kıyas +%0,37) / +%1,20 / −%1,77 (n 141 / 28 / 14).
    Kurumsal rapor bu sonuçları `olcum/sonuclar/hipotez_istatistik.json`'dan okuyup "Ölçülmüş olanlar" altında yazar.
    Bu iki okuma tarif olarak kalır.

12. **Sıralama hissesinde kanıtlı uyarı gelince erken satış** (`olcum/erken_satis_testi.py` → `RAPOR_12_ERKEN_SATIS.md`).
    Geçme şartları ölçümden ÖNCE, 12.12.2026'da yazıldı.
    - Soru: aylık sıralamadan seçilen hisse, tutulduğu ay içinde kanıtlı iki zayıflık uyarısından birini (aşağı kırılım
      sonrası geri test, başarısız yukarı kırılım; `trader.olay_serileri`) verirse ertesi gün açılışta satmak sonucu
      iyileştiriyor mu, en büyük düşüşü azaltıyor mu?
    - Kural: seçim ve giriş RAPOR_5 ile aynı (ay sonu kapanışında en güçlü 5, ertesi gün açılışta al). Uyarı t kapanışında
      bilinir, t+1 açılışta satılır; t+1 normal çıkış gününden önce değilse değişiklik yok. Satıştan sonra para ay sonuna
      kadar **nakitte, getirisi 0** (temkinli: BIST'te faiz yüksek, bu erken satışın aleyhine). Pozisyon başına maliyet:
      taşınmayan girişte ve çıkışta tek yön %0,15; erken satılan hisse ertesi ay yeniden seçilirse yeniden giriş maliyeti
      ödenir. Karşılaştırılan "tut" portföyü aynı maliyet modeliyle hesaplanır.
    - Evrenler: (A) RAPOR_5 evreni (31 BIST hissesi), (B) RAPOR_7 geniş evren (her ay o günkü en likit 100 hisse). (B),
      uyarıların ölçüldüğü hisselerin dışındaki hisseleri de içerdiği için uyarı ölçümünden bağımsıza yakın sınavdır.
    - **Geçer** ancak (A) ve (B)'nin ikisinde de:
      1. geliştirme, doğrulama ve son 12 ayın üçünde de aylık ortalama getiri farkı (erken − tut, maliyet sonrası) ≥ 0;
      2. geliştirme ve doğrulamada aylık özsermaye eğrisinin en büyük düşüşü erken satışta daha küçük **ve** pozisyon-ay
         getirilerinin en kötü %5'inin ortalaması daha iyi; son 12 ayda en büyük düşüş daha kötü değil.
    - Bilgi (şart değil): iki uyarı ayrı ayrı; satıştan sonra para endekse geçerse; erken satılan pozisyonların ay sonuna
      kadar tutulsaydı getirisi.
    - Geçerse: Araçlar → Sıralama'da "ay içinde uyarı gelirse erken sat" kuralı ve bu ay uyarı veren seçilmiş hisseler
      gösterilir. Geçmezse: aynı yerde "ölçüldü, erken satış iyileştirmedi" yazar; uyarılar yalnızca yeni alım için kalır.
      Her iki durumda motor.karar() değişmez.
    **Sonuç (12.12.2026): GEÇMEDİ** (`olcum/RAPOR_12_ERKEN_SATIS.md`, `sonuclar/erken_satis.json`). Erken satış düşüşü
    azalttı ama getiriyi düşürdü:
    - (A) BIST30: aylık fark −%1,14 / −%1,03 / +%1,09 (geliştirme / doğrulama / son 12 ay; ilk ikisinde %90 aralık sıfırın
      altında). En büyük düşüş %−26,2 → %−18,5, %−19,0 → %−15,1, %−17,9 → %−10,6. Sharpe 2,02 → 1,86, 1,97 → 1,76.
      Seçilen hisselerin ~%56'sı ay içinde en az bir uyarı veriyor; satılanlar geliştirme ve doğrulamada ay sonuna kadar ortalama +%1,7–1,9 toparladı.
    - (B) Geniş evren: aylık fark −%0,67 / −%0,84 / −%0,75; son 12 aydaki çöküşte düşüş %−74,3 → %−72,8 (koruma yok).
    - Uyarılar ayrı ayrı ve satıştan sonra endekse geçiş de iki dönemde negatif.
    Panel: Araçlar → Sıralama'da "Ölçüldü: hayır; seçilen hisse ay sonuna kadar tutulur" paragrafı; kanıt şeridindeki
    uyarı notuna "elde tutulan sıralama hissesinde erken satış getiriyi düşürdü" eklendi.

13. **Kurumsal rapordaki kalan üç hipotez** (`olcum/hipotez2_testi.py` → `RAPOR_13_HIPOTEZ2.md`). Şartlar ölçümden ÖNCE,
    12.12.2026'da yazıldı. Evren, giriş/çıkış, maliyet ve dönemler madde 11 ile aynı; hepsi için son 12 ay da şarttır.
    - **H3, eşit tepe/dip likiditesinde "kabul"** (10 gün). Havuz: son 250 günün teyitli swing tepeleri (dipleri) içinde
      aralarındaki fark ≤ 0,25 ATR olan en az iki tepe (dip); her tepe ancak teyit günü sonrasında bilinir. Olay: gün içi
      yüksek havuzun üstüne ilk kez çıkar (önceki gün yüksek ≤ havuz) ve kapanış havuzun üstünde (dip için tersi).
      Kontrol: aynı tanım tek (eşit olmayan) swing tepe/dip için. **Geçer** ancak üç dönemde de (n ≥ 30 / 10 / 10) tepe
      kabulünde olay sonrası getiri tabanı geçer ve endekse göre > 0, ve endekse göre kontrolden büyük; dip kabulü
      (uyarı) ayrı değerlendirilir: üç dönemde tabanın altında ve endekse göre < 0 ve kontrolden küçük.
    - **H4, FVG dolması** (10 gün). Boğa FVG: Low[i] > High[i−2], büyüklük ≥ 0,25 ATR; dolma = sonraki 20 gün içinde
      ilk kez Low ≤ High[i−2] (FVG'nin alt sınırı). Olay dolma günü. Ayı FVG tersi. Raporlanır: 5/10/20 günde dolma
      oranı. **Geçer** ancak boğa FVG dolmasından sonra üç dönemde de getiri tabanı geçer ve endekse göre > 0
      (n ≥ 30 / 10 / 10) — "dolan boşluk destek olur" iddiası. Ayı FVG dolması ayrı: tabanın altında ve endekse göre < 0.
    - **H5, kırılımdan sonra geri test girişi kovalamaktan iyi mi** (R cinsinden). Olay: yatay bant yukarı kırılımı
      (`trader.olay_serileri` bant_yukari). Ortak: stop = kırılan üst sınır − 1 ATR, hedef = ölçülen hedef (üst sınır +
      bant yüksekliği), en fazla 20 gün, maliyet sonrası R = getiri / (giriş − stop) / giriş. Kovalama: t+1 açılışta al.
      Geri test: t+1'den itibaren 10 gün, limit = üst sınır + 0,25 ATR; gün içi düşük limite inerse alınır (açılış
      altındaysa açılıştan); önce kapanış stopun altına inerse ya da 10 günde dolmazsa işlem yok. **Geçer** ancak üç
      dönemde de (kovalama işlem sayısı ≥ 100 / 30 / 10) geri testin işlem başı ortalama R'si kovalamadan yüksek **ve**
      sinyal başı ortalama R'si (dolmayan = 0) kovalamadan yüksek.
    - Wyckoff fazı ve Elliott sayımı ölçülmez: mekanik tanımları serbest parametre çok olduğu için veriye uydurmadan
      yazılamıyor; raporda "ölçülemez" olarak kalır.
    - Geçen hipotez kurumsal raporda "testte tuttu", geçmeyen "ölçüldü, tutmadı" diye yazılır; motor.karar() değişmez.
    **Sonuç (12.12.2026)** (`olcum/RAPOR_13_HIPOTEZ2.md`, `sonuclar/hipotez2_istatistik.json`):
    - H3 **geçmedi**. Eşit tepe kabulünden sonra 10 günde endekse göre −%0,32 / −%0,57 / −%0,85 (beklenenin tersi; ters
      bulgu kurala çevrilmedi). Eşit dip kabulü uyarı olarak da tutmadı (son 12 ayda +%0,64).
    - H4: boğa FVG dolması **geçmedi** (−%0,01 / −%0,10 / −%0,69). Ayı FVG dolması (uyarı) şartı **geçti** ama zayıf:
      −%0,12 / −%0,25 / −%0,98, ilk iki dönemde %90 aralık sıfırı içeriyor. Kurumsal raporda "şartı geçti, etki küçük,
      tek başına sinyal sayılmaz" diye yazılır; kanıt özetine ve motora girmez. Boğa FVG'lerin ~%50'si 10, ~%60'ı 20 günde doluyor.
    - H5 **geçmedi**. İşlem başı R (geri test / kovalama): +0,16 / +0,18, −0,04 / +0,01, −0,25 / −0,18. Aynı kırılımda
      ikisi de işlem açtığında geri test +0,06–0,08 R iyi, ama dolmayan %15–20 kırılım en güçlüleri; beklemek onları kaçırıyor.
    - Kurumsal rapor bu sonuçları "Ölçülmüş olanlar" altında yazar; Wyckoff/Elliott "ölçülemez" olarak kalır.
    - Açık kalan tek kurumsal rapor maddesi: rejime göre bölünmüş ölçüm (önceden yazılmış bir şart olmadan yapılırsa
      veriye uydurma riski yüksek; ancak tek bir önceden yazılmış soru ile yapılmalı).

14. **Çapalı VWAP (anchored VWAP) okuması** (`olcum/vwap_testi.py` → `RAPOR_14_VWAP.md`). Şartlar ölçümden ÖNCE,
    12.12.2026'da yazıldı (`teknik-olcum` skill'i). Evren, giriş/çıkış, maliyet ve dönemler madde 11 ile aynı; son 12 ay şart.
    - Panelde nasıl: `trader.hacim()` son 120 günün en düşük günü (dip) ve en yüksek günü (tepe) en az 4 gün önceyse
      oradan bugüne hacim ağırlıklı ortalama fiyatı (tipik fiyat × hacim) yazar ve yorumlar: "fiyat dipten VWAP'ın
      altında: dipten alanlar bile zararda, zayıflık"; "fiyat tepeden VWAP'ın üstünde: zirveden alanlar bile kârda".
      Ölçümde aynı tanım her gün yalnızca o güne kadarki veriyle hesaplanır.
    - Durum günlerce sürdüğü için olay **duruma giriş günüdür** (kesişme):
      - **V1, dipten VWAP'ın altına kapanış** (uyarı, −1): bugün kapanış < dip VWAP'ı, dün kapanış ≥ dünkü dip VWAP'ı.
        Kontrol: kapanışın 20 günlük kayan VWAP'ın altına inmesi (aynı kesişme, çapasız).
      - **V2, tepeden VWAP'ın üstüne kapanış** (+1): bugün kapanış > tepe VWAP'ı, dün ≤ dünkü. Kontrol: 20 günlük
        kayan VWAP'ın üstüne çıkış.
    - Ana vade 10 gün. **Geçer** ancak geliştirme, doğrulama ve son 12 ayın üçünde de n ≥ 30 / 10 / 10 ve
      V2: getiri > taban, endekse göre > 0 ve endekse göre > kontrol; V1: getiri < taban, endekse göre < 0 ve < kontrol.
    - Geçerse: trader analizinin hacim bölümünde ilgili cümlenin yanına "testte tuttu" ve kurumsal raporda "Ölçülmüş
      olanlar". Geçmezse: aynı yerlerde "ölçüldü, yön tahmini olarak tutmadı; seviye olarak tarif". motor.karar() değişmez.
    **Sonuç (12.12.2026): ikisi de GEÇMEDİ** (`olcum/RAPOR_14_VWAP.md`, `sonuclar/vwap_istatistik.json`).
    - V1 (dipten VWAP'ın altına iniş), 10 gün endekse göre −%0,20 / −%0,33 / −%0,53 (n 1755 / 660 / 441): yön beklenen
      gibi ama doğrulamada olay sonrası getiri tabanın üstünde (+%0,86'ya karşı +%0,54), şart bu yüzden tutmadı;
      doğrulamada kontrolle (20 günlük VWAP'ın altına iniş, −%0,32) neredeyse aynı; üç dönemde de %90 aralık sıfırı içeriyor.
    - V2 (tepeden VWAP'ın üstüne çıkış): −%0,16 / −%0,20 / −%0,14, beklenenin tersi (kurala çevrilmedi).
    - Panel: trader analizinin hacim bölümünde VWAP cümlelerinden "destek / direnç olur / zayıflık" yorumları kaldırıldı,
      yanına ölçüm notu (`trader.vwap_notu`, JSON'dan) eklendi; kurumsal raporda "Ölçülmüş olanlar". Seviyeler tarif olarak kalır.

15. **Panelde kalan ölçülmemiş okumalar: hacim bölümü, Keltner sıkışması, rejim etiketi** (`olcum/okumalar_testi.py` →
    `RAPOR_15_OKUMALAR.md`). Şartlar ölçümden ÖNCE, 12.12.2026'da yazıldı (`teknik-olcum` skill'i). Evren, giriş/çıkış,
    maliyet, dönemler madde 11 ile aynı; ana vade 10 gün; son 12 ay şart. Tanımlar panelin koduyla birebir aynı
    (`trader.hacim`, `trader.hacim_profili`, `kurumsal_rapor.olcumler/rejim`), her gün yalnızca o güne kadarki veriyle.
    Durumlar günlerce sürdüğü için olay **duruma giriş günüdür** (dün durum yoktu, bugün var). On olay:
    - **P1 / P2, değer alanı** (son 120 gün hacim profili, hacmin %70'i): kapanış değer alanının üstüne çıkar (+1; panel:
      "alıcılar fiyatı kabul görmüş bölgenin üstüne taşıdı") / altına iner (−1).
    - **B1 / B2, birikim / dağıtım**: son 20 günde yükselen günlerin hacmi düşen günlerin ≥ 1,3 katı (+1; "sessiz alım izi")
      / ≤ 0,77 katı (−1; "satış baskısı").
    - **O1 / O2, OBV uyumsuzluğu**: 20 günde fiyat < −%1 ve OBV yükseldi (+1) / fiyat > +%1 ve OBV düştü (−1).
    - **K1 / K2, Keltner sıkışmasının bitişi**: dün Bollinger bantları Keltner kanalının (EMA20 ± 1,5 ATR) içindeydi, bugün
      değil; kapanış EMA20'nin üstünde (+1) / altında (−1). Panel sıkışmaya yön vermez; yön TTM sıkışması geleneğinden.
    - **R1 / R2, rejim "Trend (yukarı)" / "Trend (aşağı)"na giriş** (`kurumsal_rapor.rejim`: ADX ≥ 25, +DI / −DI baskın,
      önce yüksek volatilite ve sıkışma kuralları). Bütün rejimlerin 10 günlük sonucu ayrıca tarif olarak raporlanır.
    - **Geçer** ancak üç dönemde de n ≥ 30 / 10 / 10 ve +1 olay: getiri > taban ve endekse göre > 0; −1 olay: getiri <
      taban ve endekse göre < 0. On olay aynı anda sınandığı için doğrulamada Benjamini–Hochberg (q = %10) sonucu yanına
      yazılır; BH'yi de geçmeyen bir geçiş "zayıf" diye etiketlenir.
    - Geçen okuma panelde yanına "testte tuttu" (zayıfsa "şartı geçti, etkisi küçük") alır; geçmeyen okumanın yanına
      "ölçüldü, tutmadı" yazılır ve "alıcılar / satış baskısı" gibi yön ima eden yorumlar yumuşatılır. motor.karar() değişmez.
    **Sonuç (12.12.2026): on okumadan dokuzu GEÇMEDİ; O2 (negatif OBV uyumsuzluğu) şartı ZAYIF geçti**
    (`olcum/RAPOR_15_OKUMALAR.md`, `sonuclar/okumalar_istatistik.json`). 10 gün, endekse göre (geliştirme / doğrulama / son 12 ay):
    - P1 değer alanı üstüne çıkış −%0,01 / −%0,81 / −%1,11 (beklenenin tersi; son iki dönemde aralık sıfırın altında, kurala
      çevrilmedi). P2 altına iniş −%0,32 / −%0,46 / −%0,03 (doğrulamada getiri tabanın üstünde).
    - B1 birikim +%0,05 / −%0,19 / −%0,65. B2 dağıtım +%0,02 / −%0,54 / −%0,86 (geliştirmede tutmadı).
    - O1 pozitif OBV uyumsuzluğu −%0,42 / −%0,48 / −%0,46 (beklenenin tersi). **O2 negatif OBV uyumsuzluğu −%0,11 / −%0,50 /
      −%0,83: şartı geçti ama zayıf**: geliştirmede aralık sıfırı içeriyor, doğrulamada getiri tabandan yalnızca %0,003 düşük
      (+%0,540 / +%0,543), doğrulamada BH'yi geçmedi. Tek başına sinyal sayılmaz; kanıt şeridine girmez.
    - K1 Keltner sıkışması yukarı bitiş +%0,19 / −%0,26 / +%0,16; K2 aşağı bitiş −%0,19 / +%0,01 / +%0,54.
    - R1 yukarı trende giriş +%0,69 / −%0,03 / −%0,59 (yalnızca geliştirmede); R2 aşağı trende giriş +%0,12 / −%0,81 / −%0,44
      (doğrulamada BH'yi geçti ama geliştirmede tutmadı).
    - Rejimlerin bütün günleri tarif olarak raporlandı (şart değil). Panel: hacim bölümünde "alıcılar fiyatı taşıdı", "sessiz
      alım", "satış baskısı" yorumları kaldırıldı, her okumanın yanına JSON'dan ölçüm notu (`trader.okuma_notu`); kurumsal
      raporda rejim ve squeeze satırlarına not, "Ölçülmüş olanlar"a RAPOR_15 satırı. trader `puan` değişmedi (görünüm etiketi
      RAPOR_8'de bütün olarak ölçüldü ve tarif sayılıyor).

16. **Rejime göre bölünmüş ölçüm** (`olcum/rejim_testi.py` → `RAPOR_16_REJIM.md`). Şartlar ölçümden ÖNCE, 12.12.2026'da
    yazıldı (`teknik-olcum` skill'i). Soru: kanıtlı iki uyarı ve aylık sıralama bazı rejimlerde daha mı iyi, ya da hiç mi
    çalışmıyor? Dönemler madde 11 ile aynı; rejim olay günü kapanışında yalnızca o güne kadarki veriyle belirlenir.
    - **A. Uyarılar** (`geritest_asagi`, `tuzak_yukari`; trader_testi ile aynı olay, giriş, maliyet; 10 gün, endekse göre).
      İki ayrı bölme:
      - *Hisse rejimi* (`kurumsal_rapor.rejim`, RAPOR_15'te panelle aynı olduğu test edildi), dört grup: Trend (yukarı ve
        aşağı), Dar bant (Sıkışma ve Sıkışmadan genişlemeye geçiş), Yatay / geçiş, Yüksek volatilite.
      - *Piyasa rejimi* (`kurumsal_rapor.endeks_baglami` kuralı; XU100 ya da ^GSPC): yükseliş (kapanış SMA50 ve SMA200
        üstünde), düşüş (ikisinin altında), karışık.
      - Bir grupta uyarı **"daha güçlü"** sayılır ancak üç dönemde de n ≥ 30 / 10 / 10, endekse göre < 0 ve aynı bölmedeki
        diğer grupların toplamından düşük. **"Bu rejimde tutmuyor"** sayılır ancak üç dönemde de n yeterli ve endekse
        göre ≥ 0. Diğer her durum "fark gösterilemedi"; n yetmezse "yetersiz örnek". 14 karşılaştırma aynı anda yapıldığı
        için doğrulamada BH (q = %10) yanına yazılır; BH'yi geçmeyen sonuç "zayıf".
    - **B. Aylık sıralama** (siralama_testi ile aynı portföy ve maliyet), ay sonunda XU100 piyasa rejimine göre üç grup.
      Ölçü: aylık fazla getiri (portföy − XU100). Ay sayısı az olduğu için eşik n ≥ 12 / 4 / 3 ay; sonuç her durumda
      "küçük örnek, bilgi amaçlı" diye etiketlenir. "Bu rejimde endeksi geçemiyor": üç dönemde de ortalama < 0.
      "Bu rejimde daha iyi": üç dönemde de > 0 ve diğer ayların ortalamasından yüksek.
    - Sonuç ne olursa olsun **hiçbir kural değişmez**: uyarılar gösterilmeye, sıralama her rejimde aynı uygulanmaya devam
      eder. Geçen bir bulgu panelde ilgili uyarının / sıralamanın yanına not olarak yazılır; rejim filtresi ancak ayrı
      walk-forward ve canlı defterle denenebilir. Geçmeyenler kurumsal raporun öğrenme notunda "ölçüldü" diye yazılır.
    **Sonuç (12.12.2026)** (`olcum/RAPOR_16_REJIM.md`, `sonuclar/rejim_istatistik.json`). Bölünmemiş toplamlar trader
    ölçümüyle birebir aynı (geri test −%0,34 / −%0,91 / −%0,55). 10 gün, endekse göre (geliştirme / doğrulama / son 12 ay):
    - Hisse rejimine göre (trend / dar bant / yatay / yüksek volatilite): iki uyarıda da hiçbir grupta tutarlı fark yok.
    - **Geri test, piyasa yükselişteyken "daha güçlü" (BH geçti)**: −%0,44 / −%1,55 / −%0,55, diğer rejimler −%0,28 /
      −%0,31 / −%0,55. Fark esas olarak doğrulamadan geliyor; son 12 ayda fark %0,001 (yok denecek kadar küçük).
    - Başarısız yukarı kırılım, piyasa karışıkken "daha güçlü" ama zayıf (−%0,69 / −%0,55 / −%1,04; BH yok, son iki
      dönemde aralık sıfırı içeriyor); piyasa düşüşteyken "tutmuyor" ama zayıf (+%0,01 / +%0,02 / +%0,52; son 12 ayda n 19).
    - Aylık sıralama, piyasa yükselişteyken "daha iyi" (aylık endekse göre +%3,72 / +%2,04 / +%5,09, 36 / 13 / 5 ay;
      küçük örnek). Düşüşte de endeksi geçti (+%0,64 / +%3,00 / +%4,72) ama son 12 ayda 2 ay (yetersiz); karışık
      piyasada fark yok (+%1,10 / +%0,01 / −%0,12).
    - Kural değişmedi. Panel: kanıtlı uyarı kartının notuna ve Sıralama sekmesine JSON'dan özet (`trader.rejim_ozeti`);
      kurumsal raporda rejim hipotezi yerine ölçüm sonucu. Rejim filtresi denenmek istenirse ayrı walk-forward + canlı defter.

17. **Ustaların risk tarafı: sıralama portföyüne iki kural** (`olcum/usta_portfoy_testi.py` → `RAPOR_17_USTA_PORTFOY.md`).
    Kaynak: `ARASTIRMA_USTALAR.md`. Şartlar ölçümden ÖNCE, 12.12.2026'da yazıldı. Seçimler, pozisyon getirisi ve maliyet
    RAPOR_12 ile aynı (`erken_satis_testi.pozisyonlar`, `maliyet_ekle`); Evren A (BIST30) ana şart, Evren B (geniş, en
    likit 100) aynı ölçülerle bilgi olarak.
    - **17a Oynaklık yönetimi** (Barroso & Santa-Clara 2015 uyarlaması). Her ay sonunda seçilen 5 hissenin eşit ağırlıklı
      günlük kapanış getirisinin son 126 gündeki yıllık oynaklığı σp ve XU100'ün aynı penceredeki oynaklığı σx. Hisse
      ağırlığı w = min(1, σx / σp), kalan nakit (getiri sıfır; TL faizi yok sayıldı, bu kuralın aleyhine). Ay getirisi
      w × (portföyün maliyet sonrası getirisi) − %0,15 × |w − önceki w|. Kaldıraç yok. **Geçer ancak** Evren A'da üç
      dönemde de yıllık Sharpe (aylık ortalama / aylık std × √12) yönetilmeyenden yüksek ve en büyük düşüş daha küçük.
    - **17b Minervini trend şablonu filtresi.** Puan sırasına göre şablonu geçen ilk 5 hisse alınır; 5'ten az geçerse
      eksik kısım nakit. Şablon (ay sonu kapanışında): kapanış > SMA150 ve > SMA200; SMA150 > SMA200; SMA200 21 gün
      öncesinden yüksek; SMA50 > SMA150 ve > SMA200; kapanış > SMA50; kapanış ≥ 1,30 × 52 haftalık dip; kapanış ≥ 0,75 ×
      52 haftalık zirve (göreli güç şartı sıralamada zaten var). **Geçer ancak** Evren A'da üç dönemde de aylık ortalama
      getiri farkı ≥ 0 ve en büyük düşüş daha küçük ya da eşit.
    - İki kural aynı soruda sınandığı için ikisi de raporlanır, hangisi geçerse geçsin "çoklu deneme" notu düşülür.
      Geçen kural sıralamayı DEĞİŞTİRMEZ: Sıralama sekmesinde ölçülmüş bir seçenek olarak gösterilir ("oynaklık yüksek:
      hisse payı %X önerilir" / "şablonu geçmeyen hisse"); sıralamanın kendisine eklenmesi canlı defter ister. Geçmeyen
      yalnızca rapor ve araştırma notunda kalır.
    **Sonuç (12.12.2026): ikisi de GEÇMEDİ** (`olcum/RAPOR_17_USTA_PORTFOY.md`). Kuralsız sıralamanın rakamları RAPOR_12 ile
    birebir aynı (doğrulama).
    - 17a oynaklık yönetimi, Evren A: en büyük düşüş üç dönemde de küçüldü (−%26,2 → −%21,6; −%19,0 → −%15,8; −%17,9 →
      −%14,8), Sharpe 1,69 → 1,63 / 1,77 → 1,83 / 1,07 → 1,11: geliştirmede düştüğü için geçmedi. Aylık getiri %5,81 →
      %4,71 / %3,17 → %2,98 / %3,33 → %2,90. Evren B'de de düşüş belirgin küçüldü (−%52,8 → −%34,6; −%28,2 → −%25,9; −%74,3 →
      −%65,6), Sharpe 1,09 → 1,09 / 1,38 → 1,30 / 0,27 → 0,32. Yorum: risk azaltıcı, getiri/risk oranını iyileştirmiyor
      (nakit getirisi sıfır alındı; TL faizi bu kuralın lehine olurdu ama ön kayıtta yoktu, sonradan eklenmez).
    - 17b trend şablonu: A'da üç dönemde de daha kötü (aylık %5,39 / %1,70 / %2,25; düşüş −%34,3 / −%21,0 / −%20,5);
      B'de geliştirme ve doğrulamada daha kötü. Sıralamanın kendisi zaten trendi ölçtüğü için şablon yalnızca hisse eliyor.
    - Panel değişmedi (ön kayıt: geçmeyen yalnızca raporda).


18. **Turtle tipi trend sistemi, kendi çıkış kuralıyla** (`olcum/turtle_testi.py` → `RAPOR_18_TURTLE.md`). Şartlar ölçümden
    ÖNCE, 12.12.2026'da yazıldı. Evren A (31 BIST + 10 ABD). Hisse başına aynı anda tek işlem.
    - Giriş: t kapanışı önceki 55 günün en yüksek High'ının üstünde → t+1 açılışta al. İlk stop: giriş − 2 × N; N =
      t gününe kadarki 20 günlük ortalama gerçek aralık (TR). Gün içi Low stop'a değerse stop'tan çıkılır (açılış stop'un
      altındaysa açılıştan). Çıkış: kapanış önceki 20 günün en düşük Low'unun altında → ertesi açılış. Maliyet gidiş-dönüş
      %0,30; penceresinde veri hatası şüpheli gün olan işlem atılır; veri sonunda açık kalan işlem son kapanıştan kapatılır.
    - Ölçü: işlem başı getiri − aynı tutma süresinde endeks getirisi (fazla getiri); isabet, ortalama kazanç / ortalama
      kayıp, ortalama süre. Dönem giriş gününe göre.
    - Kontrol: aynı stop ve çıkış, ama 55 günlük kırılım şartı yok (pozisyon yokken ertesi gün yeniden girilir). Kırılım
      girişinin bir şey ekleyip eklemediğini gösterir.
    - **Geçer ancak** üç dönemde de n ≥ 30 / 10 / 10 işlem, işlem başı fazla getiri > 0 ve kontrolden yüksek.
    - Geçerse trader analizinde "trend sistemi" satırı (55 günlük kırılım seviyesi, 20 günlük çıkış seviyesi, 2N stop)
      "testte tuttu" etiketiyle gösterilir; geçmezse yalnızca rapor ve araştırma notu. motor.karar() değişmez.
    **Sonuç (12.12.2026): GEÇMEDİ** (`olcum/RAPOR_18_TURTLE.md`). İşlem başı endekse göre +%2,97 / −%0,01 / +%0,87
    (550 / 208 / 85 işlem), kontrol +%1,46 / +%0,23 / −%1,39: doğrulamada sıfır ve kontrolün altında. İsabet %40 / %32 /
    %34, ortalama kazanç %32 / %17 / %17, ortalama kayıp −%5,6 / −%5,1 / −%5,9: ustaların tarif ettiği yapı (az isabet,
    büyük kazanç) var, ama 2024–2025'te kenar kalmadı. Panel değişmedi.

19. **Teşhis: panelin ana kararı yanlış sorudan geliyor; sıranın kendisi hisse başına karar olarak kullanılabilir mi?**
    (`olcum/sira_testi.py` → `RAPOR_19_SIRA.md`; teşhis notu `TESHIS.md`). Şartlar ölçümden ÖNCE, 12.12.2026'da yazıldı.
    Panelin büyük harfli "Net karar"ı alım bölgesi planından gelir (RAPOR_4: endekse göre −%0,09 / −%0,17, kanıtsız);
    testte tutan tek kural sıralamadır ama yalnızca ilk 5 portföyü ölçüldü. Yeni ana ekran her BIST hissesi için "sıralamada
    kaçıncı, hangi grupta" diyecekse sıranın her seviyede bilgi taşıdığı gösterilmeli.
    - Her ay sonunda 31 hisse puan sırasına göre altı gruba ayrılır: 1–5, 6–10, 11–15, 16–20, 21–25, 26–31. Ölçü: her
      grubun bir sonraki ayki eşit ağırlıklı getirisi − XU100 (açılıştan açılışa, maliyetsiz; siralama_testi ile aynı).
    - **Geçer ancak** üç dönemde de (geliştirme / doğrulama / son 12 ay): ilk grup > 0 ve son grubun üstünde, ve her ay
      hesaplanan sıra ile sonraki ay getirisi arasındaki Spearman korelasyonunun ortalaması < 0 (iyi sıra = yüksek getiri).
    - Geçerse: Karar sekmesinin en üstüne "Bu ayın portföyü" kartı ve her BIST hissesi için sıra grubu, ana karar olarak;
      eski "Net karar" "grafik planı (testte tutmadı)" diye adlandırılır. Geçmezse: kart yalnızca ilk 5 portföyünü
      gösterir (RAPOR_5 zaten geçti), sıra grubu gösterilmez. Her iki durumda motor.karar() değişmez.
    - **Sonuç (12.12.2026): GEÇTİ, zayıf.** Sıra 1–5 grubu XU100'e göre aylık %+2,47 / %+1,93 / %+3,23 (maliyetsiz);
      son grup (26+) %+0,07 / %−0,63 / %−3,68; Spearman −0,068 / −0,104 / −0,151. Doğrulamada ilk−son farkının %90 aralığı
      %−0,11 … %+5,18 (sıfırı az farkla içeriyor). Ara gruplar düzenli sıralanmıyor: belirgin olan ilk 5 ve en alt grup.
      Panel: Karar sekmesinin en üstünde "Bu ayın portföyü" kartı (kanit.portfoy_ozeti); hissenin sırası ve grubunun
      doğrulama sonucu yazılır, orta gruplar için "belirgin bir şey söylemiyor" denir. Eski "Net karar" kartının başlığı
      "Grafik planı ve istatistik motoru · testte tutmadı". Teşhis: TESHIS.md. motor.karar() değişmedi.

20. **Sıralamayı güçlendirme: üç aday** (`olcum/siralama_iyilestirme_testi.py` → `RAPOR_20_SIRALAMA_IYILESTIRME.md`).
    Şartlar ölçümden ÖNCE, 12.12.2026'da yazıldı. Tutan tek kural sıralama olduğu için iyileştirme orada aranır; her aday
    literatürden gelir, eşikleri literatürden ya da panelden alınır, veriye bakılarak seçilmez.
    - **20a Artık momentum** (Blitz, Huij & Martens 2011): MOM_12_1 yerine piyasadan arındırılmış momentum. Her ay sonunda
      son 36 ayın (en az 24) aylık getirileri XU100 aylık getirisine regresyonla ayrılır (α + β·piyasa); t−12 … t−2 aylarının
      artıklarının toplamı / aynı penceredeki artıkların standart sapması. Diğer dört işaret aynı.
    - **20b Kanıtlı uyarı filtresi:** ay sonu dahil son 5 iş gününde `geritest_asagi` ya da `tuzak_yukari` (RAPOR_6'da
      tutan iki uyarı, `trader.olay_serileri`) görülen hisse atlanır, sıradaki alınır.
    - **20c Tutma tamponu** (Novy-Marx & Velikov 2016): elde olan hisse sırası ≤ 10 (2 × ILK_N) kaldıkça tutulur; boşalan
      yer, elde olmayan en iyi sıradaki hisseyle dolar. Amaç maliyeti düşürmek.
    - Giriş/çıkış ve maliyet RAPOR_17 ile aynı (ay sonu ertesi açılış, gidiş-dönüş %0,30, yalnızca değişen hisseye).
      Evren A (31 BIST) ve Evren B (her ay en likit 100, RAPOR_7).
    - **Geçer ancak** iki evrende ve üç dönemin hepsinde (6 hücre) aylık fark (aday − mevcut sıralama, maliyet sonrası)
      ≥ 0 ve doğrulamada iki evrende de en büyük düşüş mevcuttan kötü değil. Birden fazla aday geçerse 6 farkın ortalaması
      en yüksek olan alınır; birleşimleri denenmez (çoklu deneme).
    - Geçen olursa: `siralama.py` değişir; canlı sıralama defteri henüz hiç ay yazmadığı için yeni kuralla başlar;
      RAPOR_5, 7 ve 19 yeni kuralla yeniden üretilir. Geçmezse hiçbir şey değişmez. motor.karar() değişmez.
    - **Sonuç (12.12.2026): üçü de GEÇMEDİ; sıralama değişmedi.** Aylık fark (aday − mevcut, maliyet sonrası),
      Evren A / Evren B, geliştirme · doğrulama · son 12 ay:
      20a artık momentum A %+0,13 · %+0,33 · %+0,60, B %+0,31 · **%−2,99** · %+1,33 (A'da üçü de iyi, geniş evrende
      doğrulamada çok kötü); 20b uyarı filtresi A %−0,30 · %−0,48 · %+0,22, B %−0,40 · %−0,35 · %+0,50;
      20c tutma tamponu A %+0,02 · %−1,19 · %−0,11, B %−0,42 · %−0,98 · %−1,33 (maliyet kazancı, momentumun bir ayda
      sönmesiyle kayboldu). Panel: Araçlar → Sıralama altında not (kanit.siralama_denemeleri_notu).

21. **ABD için sıralama** (`olcum/abd_siralama_testi.py` → `RAPOR_21_ABD_SIRALAMA.md`). Şartlar ölçümden ÖNCE,
    12.12.2026'da yazıldı. Panelde ABD hisseleri için testte tutan hiçbir alım kuralı yok; aynı sıralama kuralının ABD'de
    tutup tutmadığı bilinmiyor.
    - Evren: S&P 100'ün bugünkü üyeleri (dosyada sabit liste). Hayatta kalma yanlılığı büyüktür (bugün endekste olanlar
      geçmişte kazananlardır); bunu kısmen dengelemek için kıyas aynı evrenin eşit ağırlıklı ortalamasıdır.
    - Kural değişmez: beş işaret, eşit ağırlık, ilk 5, bir ay; RS126 S&P 500'e (^GSPC) göre. Maliyet gidiş-dönüş %0,30.
    - **Geçer ancak** üç dönemin hepsinde aylık ortalama fazla getiri hem ^GSPC'ye hem eşit ağırlıklı evrene göre > 0
      ve doğrulamada yıllık getiri ^GSPC'den yüksek.
    - Geçerse: Karar sekmesindeki portföy kartı ABD hisselerinde ABD sıralamasını gösterir (liste `sonuclar/
      siralama_abd.json`, ölçüm ve akşam defteri yeniler). Geçmezse kart "ABD'de ölçüldü, tutmadı" der.
    - **Sonuç (12.12.2026): GEÇMEDİ.** 99 hisse (BK indirilemedi). Aylık fazla getiri ^GSPC'ye göre %+0,00 / %+0,47 /
      %−0,26, eşit ağırlığa göre %−0,34 / %+0,48 / %−0,72 (geliştirme / doğrulama / son 12 ay). Yıllık: ilk 5 %+9,7 ·
      ^GSPC %+9,5 · eşit ağırlık %+14,1 (geliştirme). Kural ABD büyük hisselerinde endeksi geçmiyor. Panel: ABD hissesinde
      portföy kartı "ABD'de de ölçüldü, tutmadı" der.

22. **Tutan kuralın sağlamlığı: rastgele seçime karşı** (`olcum/saglamlik_testi.py` → `RAPOR_22_SAGLAMLIK.md`). Şartlar
    ölçümden ÖNCE, 12.12.2026'da yazıldı. Soru: aylık sıralamanın ilk 5'i, aynı 31 hisseden her ay rastgele seçilen 5
    hisseden gerçekten ayrılıyor mu, yoksa evrenin kendisi mi iyi (hayatta kalma yanlılığı)?
    - Her ay, o ay getirisi olan hisselerden rastgele 5 hisse, eşit ağırlık, aynı ay tutma; 5000 rastgele yol (tohum 0).
      Ölçü maliyetsiz aylık ortalama getiri (rastgele seçimin devri daha yüksek olduğu için maliyet sıralamanın lehine
      olurdu; adil olsun diye ikisi de maliyetsiz). Getiriler `siralama_testi.aylik_getiriler` ile aynı.
    - Her dönemde sıralamanın ortalamasının rastgele dağılımdaki yüzdeliği.
    - **"Sağlam" ancak** geliştirme, doğrulama ve son 12 ayın üçünde de yüzdelik ≥ %95. Değilse "rastgele seçimden
      belirgin ayrılmıyor" (hangi dönemde olduğu yazılır).
    - Panel: Karar sekmesindeki portföy kartı ve Araçlar → Sıralama bu sonucu gösterir. Kural değişmez.
    - **Sonuç (12.12.2026): SAĞLAM.** Sıralamanın ilk 5'i aylık %5,93 / %3,29 / %3,44, rastgele 5'in ortalaması %4,65 /
      %1,50 / %−0,04 (maliyetsiz); yüzdelik %99,6 / %98,6 / %99,3. Başarı evrenin iyi olmasından değil seçimden geliyor.
      Panel: portföy kartında ve Araçlar → Sıralama'da (kanit.saglamlik_cumlesi).

23. **ABD için sektör ETF rotasyonu** (`olcum/sektor_rotasyon_testi.py` → `RAPOR_23_SEKTOR_ROTASYON.md`). Şartlar
    ölçümden ÖNCE, 12.12.2026'da yazıldı. RAPOR_21'de hisse sıralaması ABD'de tutmadı. Sektör ETF'leri hayatta kalma
    yanlılığı taşımaz (evren baştan bellidir). Literatür: sektör momentumu (Moskowitz & Grinblatt 1999; Faber,
    "Relative Strength Strategies", en güçlü üçte bir).
    - Evren: XLB XLE XLF XLI XLK XLP XLU XLV XLY; XLRE ve XLC en az 1 yıllık verileri olunca katılır.
    - Kural: sıralamadaki beş işaret değişmeden (RS126 ^GSPC'ye göre), her ay sonu en güçlü 3 ETF, eşit ağırlık, bir ay.
      Maliyet gidiş-dönüş %0,30 (ETF için yüksek; muhafazakâr).
    - **Geçer ancak** üç dönemin hepsinde aylık fazla getiri hem ^GSPC'ye hem ETF'lerin eşit ağırlığına göre > 0 ve
      doğrulamada yıllık getiri ^GSPC'den yüksek.
    - Geçerse: ABD hisselerinde portföy kartı bu ayın 3 sektör ETF'ini gösterir (`sonuclar/sektor_rotasyon.json`).
      Geçmezse kart "ABD'de sektör rotasyonu da tutmadı" der.
    - **Sonuç (12.12.2026): GEÇMEDİ.** 11 ETF. Aylık fazla getiri ^GSPC'ye göre %−0,09 / %−0,41 / %−0,52, eşit ağırlığa
      göre %−0,10 / %−0,11 / %−1,00. ABD için panelde hâlâ testte tutan bir alım kuralı yok; kart bunu söyler.

24. **Grafik okuması senaryo karnesi (canlı)** (`senaryo.py`, akşam defteri → `senaryo_defteri.csv`). Şartlar ölçümden
    ÖNCE, 12.12.2026'da yazıldı. Özet ekranındaki `ozet.grafik_okuma()` (alım yeri, satış yeri, zarar kes, üç senaryo)
    geçmişte ölçülmedi; burada yalnızca canlı veriyle puanlanır.
    - Kayıt: akşam defteri her iş günü evrendeki her sembol için o günün okumasını yazar (veri günü ≥ 11.12.2026; aynı
      sembol + gün bir kez). Okuma yalnızca o günün kapanışına kadarki veriyle yapılır.
    - **Ölçüm A, alım kurulumu (karar ölçütü):** kart "alım düşünülebilir" dediğinde (fiyat alım yerinde, momentum alıcı).
      Giriş ertesi gün açılış; zarar kes ya da satış yeri (hedef1) önce gelirse oradan, gelmezse 10. işlem günü kapanışı
      (`olcum.altyapi.simule` kuralları; aynı gün ikisi birden → zarar kes). Maliyet gidiş-dönüş %0,2. Endeks farkı: aynı
      giriş-çıkış penceresinde XU100 (ABD için ^GSPC).
      **Geçer ancak** en az 30 tamamlanmış işlemde maliyet sonrası ortalama getiri > 0 **ve** endekse göre ortalama fark
      > 0. 30'a kadar "veri birikiyor" denir, sonuç söylenmez.
      Geçmezse: kart "alım düşünülebilir" demez, "canlıda ölçüldü, tutmadı" der. Geçerse cümle kalır ve "canlıda tuttu
      (n işlem)" eklenir. Kural yine motor.karar()'ı değiştirmez.
    - **Ölçüm B, senaryo isabeti (bilgi, karar ölçütü değil):** her kayıtta 5 işlem günü içinde önce hangisi oldu:
      "Yukarı" (gün içi yüksek ≥ satış yeri), "Aşağı" (alım yerinin altında kapanış), ikisi de değilse "Yatay".
      Rastgele yürüyüşte beklenen yukarı oranı = (fiyat − alım alt) / (satış − alım alt); gerçekleşen oranla yan yana
      gösterilir. Fark kural yapılmaz.

25. **Grafik okuması alım kurulumu, geçmiş veride** (`olcum/grafik_okuma_testi.py` → `RAPOR_24_GRAFIK_OKUMA.md`).
    Şartlar ölçümden ÖNCE, 12.12.2026'da yazıldı. Madde 24'teki canlı karnenin cevabını beklemeden ön fikir almak için
    aynı kurulum geçmişte ölçülür. Canlı karne (madde 24) bundan bağımsız sürer ve son sözü o söyler. RAPOR_4'teki "plan
    (alım bölgesi)" kuralından farkı: seviyeler `ozet.grafik_okuma()` ile (ortalamalar, Bollinger, trend çizgileri dahil,
    4 ATR içinde), momentum şartı var, çıkış satış yerinde.
    - Evren: standart (31 BIST + 10 ABD), 2018 – bugün; geliştirme / doğrulama / son 12 ay.
    - Her gün t için okuma yalnızca t kapanışına kadarki veriyle yapılır: `grafik_okuma(x.iloc[:t+1], trend_cizgileri(...))`,
      panelde gösterildiği gibi (aynı fonksiyon).
    - **Olay:** `alim_sinyali` (kod = alim_yerinde ve momentum alıcı; kartın "alım düşünülebilir" dediği gün).
    - **Kontrol (bilgi):** kod = alim_yerinde, momentum şartı yok. **Taban:** okumanın alım yeri ve satış yeri olan bütün
      günler, aynı giriş/çıkış kuralıyla.
    - Giriş t+1 açılış; çıkış `olcum.altyapi.simule` (zarar kes = plan stop, hedef = satış yeri; aynı gün ikisi → zarar kes;
      gelmezse 10. işlem günü kapanışı). Maliyet gidiş-dönüş %0,30 (bütün raporlarla aynı; canlıdaki %0,2'den temkinli).
      Endekse göre: giriş gününden çıkış gününe XU100 / ^GSPC (kapanıştan kapanışa) düşülür. Veri hatası şüpheli
      pencereler atılır.
    - **Geçer ancak** üç dönemin hepsinde n ≥ 30 / 10 / 10, maliyet sonrası ortalama getiri > 0, endekse göre ortalama
      fark > 0 **ve** endekse göre fark tabanınkinden büyük. Kontrolle karşılaştırma şart değildir (gerekçe: kullanıcının
      sorusu kartın alım cümlesinin işe yarayıp yaramadığı; momentum şartının ayrıca katkısı bilgi olarak yazılır).
    - Bilgi (şart değil): senaryo isabeti (madde 24 Ölçüm B tanımıyla, 5 gün; yukarı / aşağı / yatay ve rastgele yürüyüş
      beklentisi), %0,2 maliyetle sonuç, hedefe / zarar kese / süreye çıkış oranları.
    - Geçerse: kartın "alım düşünülebilir" cümlesine "geçmişte tuttu (üç dönem, n işlem)" eklenir. Geçmezse: aynı yerde
      "geçmişte ölçüldü, tutmadı" uyarısı çıkar; seviyeler tarif olarak kalır. Her iki durumda canlı karne sürer,
      motor.karar() değişmez.
    - **Sonuç (12.12.2026): GEÇMEDİ.** 41 hisse, 90.051 okuma günü, 11.225 "alım düşünülebilir" günü. İşlem başı
      ortalama (maliyet sonrası) %−0,05 / %−0,19 / %−0,55; endekse göre %−0,41 / %−0,40 / %−0,70, taban %−0,44 / %−0,43 /
      %−0,51 (geliştirme / doğrulama / son 12 ay; n 5811 / 1987 / 846). Satış yerine ulaşma ~%50, zarar kes ~%45–54.
      Kontrol (momentum şartsız) aynı: momentum bir şey eklemiyor. Senaryo isabetinde "yukarı" oranının rastgele
      beklenenden yüksek çıkması tanımdan geliyor (yukarı gün içi yüksekle, aşağı kapanışla sayılıyor); isabet sayılmaz.
      Panel: alım cümlesinin altında "geçmiş veride ölçüldü ve tutmadı" uyarısı; kartta ve Araçlar → Canlı karne 4'te
      geçmiş sonuç satırı (senaryo.gecmis_cumlesi). Canlı karne sürüyor.

26. **Grafik okuması v2 (güçlü seviye + onay)** (`ozet.grafik_okuma_v2`, `olcum/grafik_okuma_v2_testi.py` →
    `RAPOR_25_GRAFIK_OKUMA_V2.md`). Şartlar ölçümden ÖNCE, 13.12.2026'da yazıldı. `ozet.grafik_okuma()` (v1) değişmez;
    canlı karne (madde 24) onu ölçmeye devam eder. v2 ayrı fonksiyondur. Sorunlar (13.12.2026 gözden geçirme): her küçük
    pivot seviye sayılıyor, satış yeri çoğu hissede 0,5 ATR içinde, Bollinger ters rolde seçilebiliyor, tutunma onayı ve
    trend ayrımı yok. Bütün sayılar aşağıda sabit; sonuca bakarak değiştirilmez.
    - **Seviye adayları** (t gününe kadarki veri): son 250 günün günlük tepe/dipleri (n = 3; i. gün pivotu i+3'te
      bilinir), SMA20/50/100/200, kırılmamış trend çizgileri, haftalık tepe/dipler (son 104 hafta, n = 2; t'yi içeren
      hafta o güne kadarki veriyle), Bollinger alt bandı yalnızca destek ve üst bandı yalnızca direnç olarak ve yalnızca
      fiyat bandın içindeyken. Fiyattan en fazla 4 ATR aşağı / 6 ATR yukarı. 0,4 ATR içindekiler tek bölge (en geniş 0,8 ATR).
    - **Güç puanı** = min(bölgedeki günlük tepe/dip sayısı, 4) + kaynak türü sayısı (günlük pivot, her ortalama, trend
      çizgisi, haftalık pivot, Bollinger ayrı türler) + 1 (son 60 günde bölgede pivot varsa, tazelik) + 1 (hacim profili:
      son 250 günün hacmi tipik fiyata göre 0,5 ATR'lik kutulara dağıtılır; bölgenin kutu ortalaması kutuların %70.
      yüzdeliğinin üstündeyse) + 1 (bölgede hem tepe hem dip varsa, rol değişimi). Yalnızca günlük pivotlardan oluşan
      bölge puanı 4'ün altındaysa elenir.
    - **Alım yeri** = kalan bölgelerden fiyatın altındaki (ya da fiyatı içeren) en yakın. **Satış yeri** = fiyatın en az
      1 ATR üstündeki en yakın bölge; 1 ATR'den yakın bölge "önce geçmesi gereken engel" notudur, hedef değildir.
      **Kırılırsa hedef** = satış yerinin üstündeki sıradaki bölge. **Zarar kes** = alım bölgesindeki en alçak günlük dip
      (yoksa bölgenin alt kenarı) − 0,4 ATR; giriş (min(fiyat, alım üst)) − zarar kes en az 1 ATR olacak şekilde aşağı
      çekilir.
    - **Alım yerinde (v2)**: t günü düşük ≤ alım üst + 0,1 ATR (seviyeye değdi), kapanış ≥ alım alt (üstünde kapandı),
      kapanış − alım üst ≤ 0,5 ATR. **Onay**: üç şarttan en az ikisi: boğa mumu (kapanış > açılış), alt iğne ≥ mum
      boyunun %40'ı, hacim ≥ 1,2 × 20 gün ortalaması. **Etiket** (bilgi): "trend alımı" (kapanış > SMA200 ve SMA50 >
      SMA200), değilse "tepki alımı". Haftalık en yakın büyük seviye senaryo cümlesine eklenir (ölçüme girmez).
    - **Olay (v2)**: alım yerinde + onay + satış yeri var. **Kontrol (bilgi)**: v2 alım yerinde, onay şartı yok.
      **Taban (rastgele gün)**: v2'nin alım ve satış yeri olan bütün günleri, aynı kural. **v1 olayı**: aynı koşuda
      `grafik_okuma()` "alım düşünülebilir" (RAPOR_24 tanımı, v1'in kendi seviyeleriyle).
    - Evren standart (31 BIST + 10 ABD), 2018 – bugün; geliştirme / doğrulama / son 12 ay. Giriş t+1 açılış; çıkış
      `olcum.altyapi.simule` (zarar kes / satış yeri, aynı gün ikisi → zarar kes, gelmezse 10. işlem günü kapanışı).
      Maliyet gidiş-dönüş %0,30. Endekse göre: aynı pencerede XU100 / ^GSPC. Şüpheli veri pencereleri atılır.
      Bilgi: satış yerine zarar kesten önce varma oranı, trend / tepki alımı ayrımı, %0,2 maliyet.
    - **Geçer ancak** üç dönemin hepsinde: n ≥ 30 / 10 / 10, maliyet sonrası ortalama getiri > 0, endekse göre fark > 0,
      endekse göre fark tabanınkinden (rastgele gün) büyük **ve** v1 olayınınkinden büyük.
    - Geçerse: Özet'teki grafik okuması kartı v2'ye geçer (trend/tepki etiketi, onay, "önce geçmesi gereken engel",
      haftalık seviye), "geçmişte tuttu (üç dönem, n işlem)" yazılır; canlı karne v1'i ölçmeyi bitirince v2 için ayrı
      kayıt açılır. Geçmezse: ekrana geçmez, v1 ve uyarısı kalır; sonuç Canlı karne'deki geçmiş satırına ve
      `references/olculenler.md`'ye yazılır. motor.karar() hiçbir durumda değişmez; ters bulgu kural yapılmaz.
    - **Sonuç (13.12.2026): GEÇMEDİ.** 41 hisse; onaylı alım 8078 / 2953 / 1462 işlem. Ortalama getiri (maliyet sonrası)
      %+0,15 / %−0,07 / %−0,60; endekse göre %−0,32 / %−0,40 / %−0,62. Rastgele gün (taban) %−0,28 / %−0,41 / %−0,65,
      v1 %−0,41 / %−0,40 / %−0,70 (aynı koşuda; RAPOR_24 ile birebir aynı). v2 v1'den biraz iyi ama rastgele günden
      farksız; geliştirmede tabandan kötü. Satış yerine zarar kesten önce varma %48 / %47 / %43. Onay şartı (kontrolle
      aynı) ve trend / tepki ayrımı bir şey eklemiyor. Panel: v2 ekrana alınmadı; Canlı karne'de tek satır
      (senaryo.v2_cumlesi). Fonksiyon `ozet.grafik_okuma_v2` kodda ve testli duruyor.

27. **Grafik okuması v3 (kırılım, sert mum, güçlü destek)** (`ozet.grafik_okuma_v3`, `olcum/grafik_okuma_v3_testi.py` →
    `RAPOR_26_GRAFIK_OKUMA_V3.md`). Şartlar ölçümden ÖNCE, 13.12.2026'da yazıldı. Kaynak: kullanıcının TUPRS vakası
    (11.12.2026, kapanış 317,50, gün −%4,44): v1 kırılım gününde "fiyat alım yerinde" dedi. v1 (`grafik_okuma`, canlı
    karne) ve v2 (`grafik_okuma_v2`, RAPOR_25) değişmez; v3 ayrı fonksiyon, v2'nin seviyeleri üstüne kurulur.
    Not: grafik okuması üçüncü kez ölçülüyor (RAPOR_24, 25); deneme sayısı arttıkça şansla geçme olasılığı artar, bu
    yüzden v3 v1 ve v2'den de iyi olmalı ve son 12 ay şarttır. Bütün sayılar sabit; sonuca bakarak değiştirilmez.
    - **Seviyeler:** madde 26'daki v2 adayları + yuvarlak sayılar (adım = 5 × 10^(basamak − 1); 317 → 50'nin katları,
      138 → 50, 1,29 → 0,5) ayrı kaynak türü olarak. Güç puanı madde 26'daki gibi; **güçlü bölge** = puan ≥ 6.
    - **Alım yeri** = fiyatın altındaki (ya da fiyatı içeren) ilk güçlü bölge (4 ATR içinde). Aradaki daha zayıf
      bölgeler "ilk durak (zayıf)". **Satış yeri** = en az 1 ATR yukarıdaki ilk bölge (v2 gibi); daha yakın bölge "ilk
      direnç". **Zarar kes** = güçlü bölgedeki en alçak dip (yoksa alt kenar) − 0,4 ATR, girişe en az 1 ATR.
    - **Kırılım aşağı:** son 3 günden birinde (k = 0, 1, 2), bir önceki günün okumasında fiyatın altındaki ya da fiyatı
      içeren ilk bölgenin (güç şartı yok) alt kenarının altında kapanış olduysa ve o günden bugüne kapanış bölgenin üst
      kenarını geçmediyse → kod `kirilim_asagi`, "destek kırıldı, X geri alınmadıkça alım yok" (X = bölgenin üst kenarı).
      Kırılan bölge ilk direnç olarak yazılır (rol değişimi).
    - **Sert satış mumu:** bugün ya da dün: kırmızı mum, (gövde ≥ 1,5 ATR ya da günlük düşüş ≥ %3), kapanış gün
      aralığının alt %25'inde, hacim ≥ 1,2 × önceki 20 gün ortalaması → "sert satış mumu, düşen bıçak"; alım sinyali yok.
    - **Uzun vade etiketi** (bilgi, ekran): kapanış < SMA200 → "aşağı"; değilse SMA20 < SMA50 ya da SMA50'nin 10 günlük
      eğimi < 0 → "yukarı ama bozuluyor"; değilse "yukarı". Trend / tepki alımı etiketi madde 26'daki gibi.
    - **Olay (v3, "alım düşünülebilir"):** kırılım yok, sert mum yok, v2 tanımıyla alım yerinde (güçlü bölgeye değdi,
      üstünde kapandı, en fazla 0,5 ATR yukarıda) + v2 onayı (üç şarttan ikisi) + satış yeri var + risk/ödül ≥ 1,5.
      **Kontrol (bilgi):** aynı ama risk/ödül şartı yok. **Taban (rastgele gün):** v3'ün güçlü alım yeri ve satış yeri
      olan bütün günleri, aynı kural. **v1 ve v2 olayları:** RAPOR_24 / RAPOR_25 JSON'larından (aynı evren, dönem, giriş /
      çıkış ve maliyet; yeniden hesaplanmaz). **Bilgi:** kırılım günleri ve sert mum günlerinden sonraki 10 günün endekse
      göre getirisi (t+1 açılış → t+10 kapanış), bütün günlerle yan yana.
    - Evren standart (31 BIST + 10 ABD), 2018 – bugün; giriş t+1 açılış, `olcum.altyapi.simule` (zarar kes / satış yeri,
      aynı gün ikisi → zarar kes, en geç 10 gün), gidiş-dönüş %0,30, endekse göre XU100 / ^GSPC, şüpheli veri atılır.
    - **Geçer ancak** üç dönemin hepsinde: n ≥ 30 / 10 / 10, maliyet sonrası ortalama > 0, endekse göre > 0, endekse
      göre tabandan, v1 olayından ve v2 olayından büyük.
    - Geçerse: Özet kartı v3 okumasını "alım düşünülebilir" cümlesiyle ve "geçmişte tuttu" notuyla gösterir.
      **Geçmezse: kart v3'ü yalnızca harita olarak gösterir** (destek / direnç / zarar kes yerleri, kırılım ve sert mum
      uyarıları, uzun vade etiketi, risk/ödül; "alım düşünülebilir" denmez, "geçmişte ölçüldü, tutmadı" yazılır).
      Uyarılar (kırılım, sert mum) alım demediği için iki durumda da gösterilir. Canlı karne v1'i ölçmeye devam eder.
      motor.karar() değişmez; ters bulgu kural yapılmaz.
    - **Sonuç (13.12.2026): GEÇMEDİ.** 41 hisse, 90.051 okuma günü; v3 alım 2480 / 978 / 412 işlem. Ortalama getiri
      (maliyet sonrası) %+0,35 / %+0,09 / %−0,72; endekse göre %−0,30 / %−0,29 / %−1,03 (%90 aralıkların hepsi sıfırın
      altında). Rastgele gün %−0,26 / %−0,37 / %−0,55; v1 %−0,41 / %−0,40 / %−0,70; v2 %−0,32 / %−0,40 / %−0,62.
      Satış yerine zarar kesten önce varma %46 / %44 / %37. Geliştirme ve doğrulamada v1/v2'den biraz iyi, son 12 ayda
      hepsinden kötü. Bilgi: kırılım günlerin %41'inde çıkıyor ve sonraki 10 gün bütün günlerden farksız (%+0,30 / %−0,11
      / %+0,07 ile %+0,32 / %−0,03 / %−0,13); sert satış mumu sonrası da farksız ya da biraz iyi (%+0,51 / %−0,05 /
      %+0,23). Yani uyarılar düşüşü öngörmüyor; ters bulgu kural yapılmadı. Elle kontrol: THYAO 08.03.2024, giriş
      278,41, 14.03'te zarar kes 265,25, %−5,03 (betikle aynı). Panel: Özet kartı v3'ü "harita" olarak gösteriyor
      (alım denmez, "geçmişte ölçüldü, endeksi geçmedi"); kırılım / sert mum uyarıları risk notu olarak, geçmiş
      sonucuyla birlikte. Canlı karne v1'i ölçmeye devam ediyor.
28. **Dört durumlu plan kartı** (`plan_karti.plan_karti`, `olcum/plan_karti_testi.py` → `RAPOR_27_PLAN_KARTI.md`).
    Şartlar ölçümden ÖNCE, 13.12.2026'da yazıldı. Kaynak: kullanıcının kuralı (13.12.2026) "çıktı hiçbir zaman boş
    olmaz": her hisse için dört durumdan biri, somut sayılarla. Seviyeler v3'ün (madde 27: v2 adayları + yuvarlak sayı,
    güç puanı, güçlü = puan ≥ 6, kırılım, sert mum, uzun vade etiketi). Bütün sayılar sabit; sonuca bakarak değiştirilmez.
    TUPRS beklentisi (bant 301,5–304, stop 297, TP1 ~317) kural yazılırken hedef alınmadı.
    - **Sıra:** uzun vade "aşağı" (kapanış < SMA200) → 4. Değilse 1 uygunsa 1; değilse 3 uygunsa 3; değilse 2 uygunsa
      2; değilse 4. Bütün alım durumlarında R/Ö ≥ 2.
    - **1 ŞİMDİ ALINABİLİR:** kırılım yok, sert mum yok, v3 alım yerinde (güçlü bölge) + v2 onayı (üçten ikisi);
      giriş = kapanış (ölçümde t+1 açılış), stop = v3 zarar kesi, TP1 = v3 satış yeri (≥ 1 ATR yukarıdaki ilk bölge),
      TP2 = sonraki bölge; R/Ö = (TP1 − giriş) / (giriş − stop) ≥ 2.
    - **3 KIRILIMDA AL:** sert mum yok; fiyatın üstündeki ilk güçlü direnç (puan ≥ 6) için alt kenar − kapanış ≤ 0,5 ATR;
      Z = bölgenin üst kenarı; stop = Z − 1 ATR; TP = Z'nin en az 1 ATR üstündeki ilk güçlü direncin alt kenarı (6 ATR
      içinde); R/Ö = (TP − Z) / (Z − stop) ≥ 2. Tetik: sonraki 10 iş gününde Z üstünde günlük kapanış ve hacim ≥ 1,2 ×
      önceki 20 gün ortalaması → ertesi gün açılışta giriş.
    - **2 ŞU OLURSA AL (bekleme emri):** fiyatın altındaki (ya da fiyatı içeren) v3 destek bölgeleri (puan ≥ 4, 4 ATR
      içinde), yakından uzağa; her bölge için giriş = bölgenin üst kenarı (kapanıştan yüksekse kapanış), stop = bölgedeki
      en alçak dip (yoksa alt kenar) − 0,4 ATR, girişe en az 0,5 ATR; TP1 = girişin en az 1 ATR üstündeki ilk bölge
      (destek ya da direnç, kırılan destek dahil) alt kenarı, TP2 = sonraki; R/Ö ≥ 2 sağlayan ilk bölge seçilir. Tetik:
      sonraki 10 iş gününde düşük ≤ üst kenar ve kapanış ≥ alt kenar → ertesi gün açılışta giriş. "10 günde banda gelme
      olasılığı" = hissenin son 500 gününde, kapanıştan aynı ATR uzaklığına 10 gün içinde inme oranı (bilgi).
    - **4 UZAK DUR:** neden (düşüş trendi / sert satış mumu / R/Ö < 2 ve uygun bant yok) + "şu olursa tekrar bakılır" =
      ilk direncin üst kenarı üstünde günlük kapanış (düşüş trendinde SMA200 üstünde kapanış).
    - "Fikrimi değiştirecek şey", "Elinde varsa" (tut / azalt / sat + seviye) ve lot (hesap × %1 risk / (giriş − stop))
      ekran bilgisidir, ölçülmez; kartta "ölçülmedi" yazar.
    - **Ölçüm:** evren standart (31 BIST + 10 ABD), 2018 – bugün, her gün yalnızca o güne kadarki veri; çıkış
      `olcum.altyapi.simule` (stop / TP1, aynı gün ikisi → stop, en geç 10 gün), gidiş-dönüş %0,30, endekse göre XU100 /
      ^GSPC, şüpheli veri atılır. Durum 1, 2 (tetiklenenler) ve 3 (tetiklenenler) ayrı ayrı. Taban: RAPOR_26 JSON'undaki
      taban (v3'ün güçlü alım ve satış yeri olan bütün günleri). Bilgi: tetiklenme oranı (2, 3), durum 4 günlerinden
      sonraki 10 günün endekse göre getirisi bütün günlerle yan yana.
    - **Bir durum geçer ancak** üç dönemin hepsinde: n ≥ 30 / 10 / 10, maliyet sonrası ortalama > 0, endekse göre > 0
      ve endekse göre tabandan büyük.
    - Kart her durumda gösterilir (kullanıcının kuralı). Geçen durumun yanında "geçmişte ölçüldü, tuttu", geçmeyenin
      yanında "geçmişte ölçüldü, endeksi geçmedi: tek başına sinyal değil" yazar. Canlı karne v1'i ölçmeye devam eder;
      motor.karar() değişmez; ters bulgu kural yapılmaz.
    - **Sonuç (13.12.2026): üç durum da GEÇMEDİ** (RAPOR_27). Endekse göre işlem başı: durum 1 (şimdi al) %−0,13 /
      %+0,08 / %−1,30 (581 / 175 / 91 işlem); durum 2 (bekleme emri, tetiklenen) %−0,32 / %−0,34 / %−0,45 (22.793 /
      7.086 / 3.630); durum 3 (kırılımda al, tetiklenen) %−0,71 / %−1,35 / %−1,35 (270 / 122 / 31). Rastgele gün
      %−0,26 / %−0,37 / %−0,55. R/Ö ≥ 2 planlansa da TP1 stoptan önce yalnızca %20–59 oranında geliyor. Kart günlerin
      çoğunda "şu olursa al" gösteriyor (geliştirmede 40.472 / 59.810 gün); bekleme emri %58–63 tetikleniyor. "Uzak dur"
      günleri sonrası 10 gün bütün günlerden farksız (%+0,19 / %−0,02 / %−0,11). Elle kontrol: GARAN 01.03.2024, bant
      54,70–55,05, 07.03 tetik, 08.03 açılış 55,14, 11.03 açılış TP1 üstü, %+6,45 (betikle aynı). Kontrolde ekrandaki
      "bant altında kapanırsa emir iptal" cümlesinin ölçülen kuralda olmadığı görüldü; ekran cümlesi ölçülen kurala
      uyduruldu (kural değişmedi). Panel: kart her durumda gösterilir, yanında "geçmişte ölçüldü, endeksi geçmedi".
29. **İşlem planı motoru v2: kısa vade ve uzun vade ayrı** (`islem_plani.py`: `kisa_vade_plani`, `uzun_vade_plani`,
    `analist_anlatimi`; `olcum/islem_plani_testi.py` → `RAPOR_28_ISLEM_PLANI.md`). Şartlar ölçümden ÖNCE, 13.12.2026'da
    yazıldı. Kaynak: kullanıcının 13.12.2026 isteği (TUPRS vakası; çelişkisiz, iki vadeli, senaryolu kart). v1
    (`grafik_okuma`, canlı karne), v2, v3, plan kartı (madde 28) ve motor.karar() değişmez. Bütün eşikler `islem_plani.py`
    başındaki sabitlerdir; sonuca bakarak değiştirilmez. Grafik okumasının beşinci ölçümü: şansla geçme olasılığı artıyor,
    bu yüzden v1 olayından da iyi olmak şart.
    - **Seviyeler (iki vade ortak):** günlük tepe/dip (n = 3, 250 gün), SMA20/50/100/200, Bollinger (fiyat bandın içindeyken;
      alt bant yalnızca SMA20 5 günde yükselen/yatayken destek, üst bant yalnızca düşen/yatayken direnç), kırılmamış trend
      çizgileri, yuvarlak sayılar (adım 5 × 10^(basamak − 1)), haftalık tepe/dip (n = 3, 156 hafta), hacim profilinin en
      yoğun fiyatı (250 gün, 0,5 ATR kutu), kırılan seviye (rol değişimi). Kısa vadeye ek: önceki günün yükseği/düşüğü,
      günlük pivot P/R1/S1, son 10 günün kısa tepe/dipleri (n = 2), son 21 günün tepesi/dibi. 0,25 ATR içindekiler tek
      bölge (en geniş 0,6 ATR). **Güçlü** = ≥ 3 ayrı tepe/dip teması ya da ≥ 2 farklı kaynak türü (ya da kırılan seviye);
      değilse "zayıf ara durak", alım/satış yeri seçilmez. Arama aralığı kısa 4 ATR aşağı / 4 yukarı, uzun 6 / 8.
    - **Sert hareket günü:** günlük ≤ −%3 (≥ +%3) ya da gövde ≥ 1,5 ATR + kapanış gün aralığının dip (tepe) %25'inde +
      hacim ≥ 1,2 × önceki 20 gün. Son 5 günde sert gün varsa ve durulmadıysa (sonraki bir günde yeni dip/tepe yok ya da
      gün aralığı < sert günün %70'i) ters yönde "şimdi al / şimdi sat" yazılmaz; ölçümde tetik günü ters yönde sert
      gün olamaz.
    - **Kırılım:** son 3 günde (k = 0, 1, 2), bir önceki günün ilk güçlü desteğinin alt kenarının altında kapanış ve o
      günden bugüne kapanış bölgenin üst kenarını geçmediyse: o vadede alım durumu yok, "destek kırıldı, X geri
      alınmadıkça alım yok"; kırılan bölge güçlü direnç olur.
    - **Alım bandı** = güçlü destek ile destek + 0,3 ATR (destek = bölgenin üst kenarı; fiyat bölgenin içindeyse alt
      kenarı). R/Ö = (TP1 − bandın üst ucu) / (bandın üst ucu − stop), bant üst ucu fiyatı geçmez; **R/Ö ≥ 2** şart.
    - **Kısa vade (1–5 gün):** yön = fiyatın SMA5/10/20'ye göre konumu (≥ 2'sinin üstü yukarı, ≤ 1 aşağı) + son 3 günün
      tepe/dibi önceki 3 güne göre. Stop = bant içindeki ya da 0,5 ATR altındaki son kısa dip (yoksa bant alt ucu) −
      0,3 ATR, girişe en az 0,5, en çok 1,2 ATR (aşarsa işlem yok). TP1 = önündeki ilk güçlü direncin 0,1 ATR altı,
      girişten 1–2 ATR (ilk uygun güçlü direnç 2 ATR'den uzaksa hedef yok); TP2 sonraki güçlü direnç. Yön aşağıysa alım
      durumu (2, 3) yazılmaz. **Açığa satış** (yalnızca VİOP listesindeki hisseler, yön aşağı ya da kırılım varsa, alım
      durumu yoksa): bant = ilk güçlü direncin alt kenarı − 0,3 ATR ile alt kenar; stop bant üstü (ya da bölgedeki son
      kısa tepe) + 0,3 ATR, girişe 0,5–1,2 ATR; TP1 ilk güçlü desteğin 0,1 ATR üstü, 1–2 ATR; R/Ö ≥ 2. Risk %0,5.
    - **Uzun vade (haftalar–aylar):** yön etiketi: fiyat ≥ SMA200 iken SMA20 < 50 < 100 ya da SMA50 10 günde düşüyorsa
      "yukarı ama bozuluyor", SMA50 > SMA200 ve SMA200 20 günde düşmüyorsa "yukarı", değilse "yatay"; fiyat < SMA200 iken
      SMA50 < SMA200 ya da SMA200 düşüyorsa "aşağı", değilse "yatay". "Aşağı" ve fiyat SMA20 ile SMA50'nin altındaysa
      yalnızca istisna: güçlü tarihi destek (≥ 3 temas ya da haftalık seviye) + hacimli yeşil dönüş mumu + R/Ö ≥ 3 ile
      "şimdi al". Stop = destek bölgesindeki ya da 1 ATR altındaki en alçak dip (yoksa bölge alt kenarı) − 0,5 ATR,
      girişe 1,5–2,5 ATR. TP1 = ilk güçlü direncin 0,2 ATR altı, bant üstünden ≥ 1,5 ATR; TP2 sonraki. Risk %1.
    - **Durumlar ve sıra:** 1 ŞİMDİ ALINABİLİR (ilk güçlü destek bandında: düşük ≤ bant üstü, kapanış bant içinde ya da
      en fazla 0,1 ATR üstünde; onay mumu: yeşil, alt iğne ≥ %40, hacim ≥ 1,2 × üçten ikisi; R/Ö ≥ 2; kırılım yok; sert
      satış durulmuş) → 3 KIRILIMDA AL (ilk güçlü direncin alt kenarı fiyata ≤ 0,5 ATR; Z = üst kenar; stop kısa Z'nin
      altında 0,5–1,2 ATR / uzun 1,5–2,5 ATR; R/Ö ≥ 2) → 2 ŞU OLURSA AL (güçlü destekler yakından uzağa, R/Ö ≥ 2 veren
      ilk bant) → kısa vadede AÇIĞA SATIŞ → 4 UZAK DUR (neden + tekrar bakılacak seviye). Kart hiçbir zaman boş değil.
    - **Ölçüm:** evren standart (31 BIST + 10 ABD), 2018 – bugün, her gün yalnızca o güne kadarki veri (kırılım için
      önceki günlerin ilk güçlü desteği o günlerin verisiyle). Giriş: durum 1 → t+1 açılış; durum 2 → tetik (sonraki
      kısa 5 / uzun 10 iş gününde düşük ≤ bant üstü ve kapanış ≥ bant altı, o gün sert satış günü değil) → ertesi açılış;
      durum 3 → tetik (aynı sürede kapanış > Z ve hacim ≥ 1,2 × önceki 20 gün) → ertesi açılış; açığa satış → tetik (5 gün
      içinde yüksek ≥ bant altı ve kapanış ≤ bant üstü, o gün sert alış günü değil) → ertesi açılış. Çıkış **kısa**:
      `olcum.altyapi.simule` (stop / TP1 gün içinde, açılış stop ötesindeyse açılışta, aynı gün ikisi → stop, en geç 5.
      gün kapanışı). Çıkış **uzun**: TP1 gün içinde (açılış üstündeyse açılışta); stop yalnızca haftanın son işlem
      gününde kapanış stop altındaysa o kapanıştan (giriş günü açılışı stop altındaysa açılışta); en geç 40. gün kapanışı.
      Maliyet gidiş-dönüş %0,30. Endekse göre: aynı pencerede XU100 / ^GSPC (açığa satışta getiri + endeks getirisi, yani
      endekse karşı korumalı satış). Şüpheli veri pencereleri atılır. **Taban (rastgele gün)**: her vade için en yakın
      güçlü desteğin alım adayının stop ve TP1'i olan bütün günler, t+1 açılış, aynı çıkış; açığa satış için satış
      adayının stop ve TP1'i olan bütün günler. **v1**: RAPOR_24 JSON'undaki "alım düşünülebilir" (endekse göre).
      Bilgi: TP1'e stoptan önce varma oranı, tetiklenme oranı, durum günlerinin sıklığı, %0,2 maliyet.
    - **Bir durum geçer ancak** üç dönemin (geliştirme 2018–2023, doğrulama 2024 – 10.12.2025, son 12 ay) hepsinde:
      n ≥ 30 / 10 / 10, maliyet sonrası ortalama > 0, endekse göre > 0, endekse göre tabandan büyük **ve** (alım
      durumlarında) v1 olayından büyük. Kısa vade ve uzun vade ayrı ayrı değerlendirilir; her vadede durumlar ayrı.
    - Kart her durumda gösterilir. Geçen durumun yanında "geçmiş veride ölçüldü: tuttu (… işlem, endekse göre …)",
      geçmeyenin yanında "ölçüldü, tutmadı – yalnızca harita". Kartın kısa vade etiketi ölçüm gelene kadar "geçmiş
      veride ölçülmedi / deneysel". "Fikrimi değiştirecek şey", "Elinde varsa", lot ve analist anlatımı ölçülmez.
      Kararlar ayrı bir canlı deftere (`islem_plani_defteri.csv`, akşam defteri) yazılır ve Canlı karne'de aynı kurallarla
      puanlanır (en az 30 tamamlanmış işlem olmadan sonuç söylenmez). motor.karar() değişmez; ters bulgu kural yapılmaz.
    - **Sonuç (13.12.2026): yedi durumun hiçbiri GEÇMEDİ** (RAPOR_28). Endekse göre işlem başı (geliştirme / doğrulama /
      son 12 ay). Kısa: şimdi al %−0,42 / %−0,43 / %−0,75; şu olursa al %−0,37 / %−0,40 / %−0,43; kırılımda al %−0,43 /
      %−0,31 / %−0,44; açığa satış %−0,12 / %−0,08 / %−0,02 (rastgele gün %−0,38 / %−0,44 / %−0,45; açığa satış tabanı
      %−0,20 / %−0,16 / %−0,14). Uzun: şimdi al %+1,01 / %−1,27 / %−3,53; şu olursa al %+0,67 / %−0,54 / %−0,92; kırılımda
      al %−0,47 / %−0,44 / %−1,14 (rastgele gün %−0,04 / %−0,50 / %−0,58). Uzun vadede geliştirmede iyi olan iki durum
      sonraki iki dönemde endeksin gerisinde kaldı. Elle kontrol: TUPRS uzun şu olursa al, 07.07.2022 tetik, 08.07 açılış
      22,04, 14.07 (15.07 tatil, haftanın son günü) kapanışta stop, %−6,82 (betikle aynı). Panel: kart gösterilir, yanında
      "ölçüldü, tutmadı – yalnızca harita".
    - **13.12.2026 düzeltmeleri (v2.1, RAPOR_28'den SONRA, kullanıcının TUPRS kontrolü üzerine; geçmiş veride ölçülmedi):**
      (a) iki vade ve anlatım TEK seviye listesini kullanır (`ortak_harita`: kısa vadenin ek kaynakları dahil, aralık 6
      ATR aşağı / 8 yukarı; kırılım her vadenin kendi önceki günleriyle bulunur, kırılan bölge "kırılan destek, artık
      direnç" olarak listeye girer); "ilk direnç" her yerde ilk güçlü direnç. (b) Açığa satış bandı önce kırılan desteğin
      geri testinde aranır; R/Ö ≥ 2 vermezse bir alttaki güçlü direnç. (c) Tetik bandın fiyat tarafındaki (dış) ucunda:
      şu olursa al → bant üstü üstünde kapanış + dönüş mumu; açığa satış → bant altı altında kapanış + dönüş mumu
      (üçten ikisi: renk, ≥ %40 iğne, hacim ≥ 1,2×). (d) Kısa vadede TP2 girişten en fazla 3 ATR (yoksa TP2 yok).
      (e) "Elinde varsa" tek kutuda, amaca göre iki satır; uzun vadede zarar kes ile elindekinin çıkışı farklıysa nedeni.
      (f) Aylık güç sırası ilk 5'te iken kısa vadede açığa satış önerilirse kartın en üstünde kanıtlı kural uyarısı.
      (g) Uzun vade kartında "kırılımda al" alt seçeneği (öncelikli yukarı senaryonun direnci; R/Ö < 2 ise "yetersiz").
      (h) Weinstein hesap hatası düzeltildi: evreyi önce 150 günlük ortalamanın eğimi belirler; yükselen ortalamanın
      altına sarkan fiyat artık "1 (taban)" değil "2" (TUPRS 11.12.2026). Canlı defter (`islem_plani_defteri.csv`) v2.1
      kararlarını ve v2.1 tetiğini puanlar. TUPRS'ta sonuç: kısa vade açığa satış 325,50–329,25 (geri test), zarar kes
      332,75, TP1 302,75, R/Ö 3,1, TP2 yok; uzun vade UZAK DUR (kırılan destek 329,25–333 hedef yolunu kesiyor, en iyi
      bant R/Ö 1,8; kırılımda al 325,50 → R/Ö 1,1, yetersiz).
    - **Sonuç (13.12.2026): iki vadede de bütün durumlar GEÇMEDİ** (RAPOR_28, 41 hisse). Endekse göre işlem başı
      (geliştirme / doğrulama / son 12 ay):
      - Kısa vade: şimdi al %−0,42 / %−0,43 / %−0,75 (3355 / 1217 / 566 işlem); şu olursa al %−0,37 / %−0,40 / %−0,43;
        kırılımda al %−0,43 / %−0,31 / %−0,44; açığa satış %−0,12 / %−0,08 / %−0,02 (9008 / 3462 / 1911). Rastgele gün
        alım %−0,38 / %−0,44 / %−0,45, rastgele satış %−0,20 / %−0,16 / %−0,14; v1 %−0,41 / %−0,40 / %−0,70. Açığa satış
        rastgele satıştan biraz iyi ama sıfırın altında.
      - Uzun vade: şimdi al %+1,01 / %−1,27 / %−3,53 (594 / 197 / 88); şu olursa al %+0,67 / %−0,54 / %−0,92 (3565 / 1036 /
        524); kırılımda al %−0,47 / %−0,44 / %−1,14. Rastgele gün %−0,04 / %−0,50 / %−0,58. Geliştirmede (2018–2023)
        şimdi al ve şu olursa al tabanın üstünde, sonraki iki dönemde altında: tutmuyor.
      - TP1'e stoptan önce varma: kısa %30–73, uzun %24–64; R/Ö ≥ 2 planlansa da hedefe varma oranı bunu karşılamıyor.
      - Elle kontrol: TUPRS uzun vade şu olursa al, 07.07.2022 tetik, 08.07 açılış 22,04, 14.07 (haftanın son işlem
        günü, 15.07 tatil) kapanış 20,60 stop altında → çıkış, %−6,82 (betikle aynı).
      - Panel: iki kartın altında "ölçüldü, tutmadı – yalnızca harita". Canlı defter (`islem_plani_defteri.csv`) sürüyor.
        Sonuç: tek hissenin kendi grafiğinden alım/satım yeri okuması beşinci kez de rastgele günden ayrışmadı; tutan tek
        alım kuralı aylık sıralama.

30. **TRADER sekmesi: dört swing kurulumu, piyasa filtresi, sabit işlem yönetimi** (`trader_kurulum.py`,
    `olcum/trader_kurulum_testi.py` → `olcum/RAPOR_TRADER.md`, `olcum/sonuclar/trader_kurulum_istatistik.json`). Şartlar
    ölçümden ÖNCE, 13.12.2026'da yazıldı. Kaynak: kullanıcının 13.12.2026 "iyi swing trader gibi çalışsın" isteği.
    **Uyarı (ölçülenler tablosu):** bunlara çok yakın fikirler ölçüldü ve tutmadı: trendde geri çekilme, VCP/sıkışma
    kırılımı, Wyckoff (RAPOR_2), sıkışma sonrası kırılım (RAPOR_11), geri test (RAPOR_6, 13), destekten alım (RAPOR_24–28).
    Farkı: kurulumlar birlikte trend şartı + hacim + R/Ö ≥ 2 + TP1'de yarım satış / başa baş stop / 10 günlük ortalamayla
    takip eden sabit yönetimle ve piyasa filtresiyle ölçülüyor. Önceki sonuçlar yüzünden geçme ihtimali düşük; yine de
    kullanıcının tanımı olduğu için ayrı sürüm olarak ölçülür. Gün içi işlem yok. motor.karar() ve canlı karne değişmez.
    - **Evren:** 31 BIST hissesi (`olcum.evren.BIST`), endeks XU100. ABD ölçülmez (piyasa filtresi XU100). 2018 – 11.12.2026.
      Her gün t yalnızca t'ye kadarki veriyle. ATR = `gostergeler` ATR (14). Hacim ortalaması = önceki 20 gün (t hariç).
    - **Piyasa filtresi (t günü XU100):** kapanış > SMA50 ve SMA50 > SMA50[t−10] → yeşil; değilse kapanış > SMA200 → sarı
      (yarım risk); değilse kırmızı (yeni alım yok).
    - **Ortak:** trend şartı T = kapanış > SMA50 > SMA200 ve SMA200 > SMA200[t−20] (K4 hariç). Hacim teyidi V = hacim ≥ 1,2 ×
      ortalama. Güçlü seviye = `islem_plani.seviye_haritasi(d, trend_cizgileri(d), islem_plani.UZUN)` bölgelerinden
      `guclu` olanlar (panelin seviyeleriyle aynı kaynak). R/Ö = (TP1 − kapanış_t) / (kapanış_t − zarar kes); **R/Ö < 2
      ise kurulum yok**. TP2 (hepsinde) = TP1'in üstündeki ilk güçlü direncin alt kenarı, kapanış_t + 3 ATR'yi geçmiyorsa;
      yoksa TP2 yok (kalan yarı yalnızca 10 günlük ortalama / süre / başa baş stopla çıkar).
    - **K1 geri çekilmede alım:** T; son 20 günün (t dahil) en yükseği − düşük_t ≥ 1 ATR; güçlü bir destek bölgesi Z
      (alt kenarı ≤ kapanış) için Z.alt − 0,5 ATR ≤ düşük_t ≤ Z.ust + 0,5 ATR (birden çoksa en üstteki); kapanış > açılış,
      kapanış > yüksek_{t−1}; V. Zarar kes = Z.alt − 0,5 ATR. TP1 = son 20 günün (t dahil) en yükseği.
    - **K2 sıkışmadan kırılım:** T; bant = t−15 … t−1 (15 gün), tepe = en yüksek, dip = en düşük; bant yüksekliği ≤ 3,5 ATR_{t−1}
      ve |kapanış_{t−1} − kapanış_{t−15}| ≤ 0,6 × yükseklik (yatay, panelin bant tanımıyla aynı eşikler); üç 5 günlük
      dilimin aralığı (en yüksek − en düşük) her biri bir öncekinden küçük; son dilimin ortalama hacmi < ilk dilimin;
      kapanış_t > bant tepesi ve hacim ≥ 1,5 × ortalama. Zarar kes = son dilimin dibi − 0,3 ATR; kapanıştan uzaklık
      2 ATR'yi geçerse kapanış − 2 ATR. TP1 = kapanış + 2 × (kapanış − zarar kes) (R/Ö tanımdan 2).
    - **K3 kırılan direncin testi:** T; t−10 … t−1 arasında bir k gününde kapanış_k > D = k'dan önceki 60 günün en
      yükseği (ilk böyle gün; birden çok k varsa en yakını); t'de düşük_t ≤ D + 0,5 ATR, kapanış_t > D, kapanış > açılış.
      Zarar kes = D − 0,7 ATR. TP1 = k … t−1 arasındaki en yüksek.
    - **K4 sahte kırılım (spring):** trend şartı yok; kapanış_t ≥ SMA200 − 1 ATR; S = önceki 60 günün en düşüğü
      (aynı gün: t−60 … t−1; ertesi gün: t−61 … t−2). Aynı gün: düşük_t < S ve kapanış_t > S. Ertesi gün: düşük_{t−1} < S,
      kapanış_{t−1} ≤ S, kapanış_t > S. V (t günü). İğne dibi = olaydaki en düşük. Zarar kes = iğne dibi − 0,3 ATR.
      TP1 = kapanışın üstündeki ilk güçlü direncin alt kenarı (yoksa kurulum yok).
    - **İşlem yönetimi (hepsinde aynı):** giriş t+1 açılış (açılış ≤ zarar kes ya da ≥ TP1 ise işlem açılmaz, sayılır).
      Her gün j: açılış ≤ stop → açılıştan çık; düşük ≤ stop → stoptan; (TP1 alınmadıysa) açılış ≥ TP1 → yarısı açılıştan,
      yüksek ≥ TP1 → yarısı TP1'den; aynı gün stop ve TP1 → stop. TP1'den sonra stop = giriş; TP1 günü düşük ≤ giriş ise
      kalan yarı girişten çıkar. Kalan yarı: TP2 (açılış ≥ TP2 → açılış, yüksek ≥ TP2 → TP2), sonra kapanış < SMA10 →
      kapanıştan. 20. işlem günü (t+20) kapanışında hepsi kapanır. Maliyet tek yön %0,15 (gidiş-dönüş %0,30, parçalı
      satışlar dahil). Getiri = iki yarının ortalaması − %0,30; R = getiri / ((giriş − zarar kes) / giriş).
      Endekse göre = getiri − aynı pencerede XU100 (giriş açılışından son çıkış gününün kapanışına). Şüpheli veri günü
      (±%10,5) pencereye düşerse işlem sayılmaz.
    - **Güç puanı (0–100, yalnızca sıralama; şartı etkilemez):** aylık sırada ilk 5: 30, 6–10: 15 (sıra bir önceki ay
      sonunun `siralama` puanıyla); haftalık uyum: haftalık kapanış > 10 haftalık ortalama 10 + ortalama 4 hafta öncesinden
      yüksek 10; hacim 20 × kırp((hacim/ort − 1), 0, 1); endekse göre 63 günlük fark 15 × kırp(fark / %10, 0, 1); R/Ö
      15 × kırp((R/Ö − 2) / 2, 0, 1).
    - **Kıyaslar:** (a) rastgele giriş: her işlem için aynı hissede aynı dönemden rastgele bir gün, aynı tutma süresi
      (işlemin gün sayısı), t+1 açılış al, süre sonu kapanış sat, %0,30, endekse göre; 1000 tekrar → ortalamaların
      dağılımı (tohum 0). (b) XU100 al-tut, dönemde yıllık. (c) aylık ilk 5'i ay sonu almak (`siralama_testi.portfoy`),
      dönemde yıllık. Portföy (bilgi): sermayenin %1'i risk (sarıda %0,5), lot = risk / (giriş − zarar kes), pozisyon
      değeri en fazla sermayenin 1/5'i (kaldıraç yok), aynı anda en fazla 5 işlem (aynı gün güç puanı sırasıyla),
      gerçekleşen sonuçla sermaye eğrisi → yıllık getiri ve en büyük düşüş. %10 düşüşte durma kuralı ölçümde uygulanmaz
      (yeniden başlama tanımı yok); panelde uyarıdır.
    - **Varyantlar (16):** K1–K4 × piyasa filtresi kapalı / açık (açık: kırmızı günlerde işlem yok) × bütün hisseler /
      yalnız aylık ilk 5. **Ana varyant = filtre açık, bütün hisseler**; rozet yalnızca ana varyanttan gelir. Alt grupta
      geçip ana varyantta geçmeyen kurulum "alt grupta geçti, yeni ön kayıt + canlı defter gerekir" diye yazılır, rozeti
      değişmez.
    - **Bir kurulum geçer ancak** doğrulama (2024 – 10.12.2025) VE son 12 ay (11.12.2025 – 11.12.2026) dönemlerinin
      ikisinde de: işlem ≥ 30, endekse göre ortalama > 0 ve > rastgele girişin 1000 ortalamasının %95 dilimi. İki dönemden
      birinde işlem < 30 ise **KARAR VERİLEMEZ** (sarı "Henüz kanıt yok"). Geliştirme (2018–2023) yalnızca rapor edilir.
      Bilgi: işlem sayısı, yılda fırsat, kazanma oranı, ortalama R, işlem başı getiri, endekse göre, %90 aralık (haftaya
      göre kümelenmiş bootstrap), portföy yıllık getiri / en büyük düşüş, XU100 al-tut, aylık ilk 5.
    - **Panel (her sonuçta):** TRADER sekmesi kurulumları gösterir; rozet GEÇTİ → yeşil "Geçmişte tuttu", GEÇMEDİ → gri
      "Geçmişte tutmadı – yalnız harita", KARAR VERİLEMEZ → sarı "Henüz kanıt yok". Geçmeyen kurulum hiçbir zaman "ŞİMDİ
      AL" diye büyük gösterilmez. "Yarın izle", güç puanı, analist anlatımı ve analist karnesi ölçülmez. Sanal işlemler
      yukarıdaki yönetimle (aynı fonksiyon) yürür ve kendi karnesi 30 işlemden önce "henüz karar için az" der.
    - **Sonuç (13.12.2026): dördü de KARAR VERİLEMEZ** (RAPOR_TRADER, ana varyant). Kurulumlar çok seyrek: 31 hissede
      doğrulama / son 12 ayda K1 12 / 9, K2 4 / 3, K3 7 / 7, K4 0 / 1 işlem (hepsi birlikte yılda ~12–20). Çıkan az işlem de
      endekse göre eksi: K1 %−1,02 / %−2,05, K2 %−1,08 / %−5,90, K3 %−1,68 / %−1,63 (rastgele girişin %95 dilimi %+2 … %+5).
      Geliştirmede (2018–2023) K1 %+0,59 (80 işlem; rastgele %95 dilimi %+1,20'nin altında), K2 %−1,51, K3 %−3,03.
      Bütün kurulumlar birlikte portföy: yıllık %+3,0 / %−2,4 / %−5,9; aynı dönemlerde XU100 %+36,5 / %+22,6 / %−4,0,
      aylık ilk 5 %+83,3 / %+42,4 / %+39,9. Hiçbir alt grup (filtre kapalı, yalnız ilk 5) geçmedi. Elle kontrol: BIMAS K1,
      02.06.2026 sinyal, 03.06 açılış 375,26, zarar kes / TP1 görülmedi, 20. gün (30.06) kapanış 363,05 → %−3,55, XU100
      %−0,49 (betikle aynı). Panel: rozetler sarı "Henüz kanıt yok" + "az sayıdaki işlem de endeksin gerisinde kaldı";
      hiçbir kurulum "ŞİMDİ AL" olarak gösterilmiyor. Tutan tek alım kuralı hâlâ aylık sıralama.

31. **Olasılık + aralık motoruna geçiş — Aşama 0–1 (denetim ve altyapı)** (13.12.2026, kullanıcının "grafik okuma
    kurallarından kanıta dayalı olasılık + aralık motoruna" isteği). `olcum/denetim.py` → `olcum/RAPOR_29_DENETIM.md`:
    hayatta kalma yanlılığı VAR (evren bugünün listesi) → `olcum/evren_tarihce.csv` (her yıl başı o güne kadarki veriyle
    en likit 30/50 hisse, BIST30/50'ye yakın, resmi liste değil); 44 düzeltilmemiş bedelsiz/bölünme günü (14'ü evrende)
    ölçüm kopyasında düzeltildi (`olcum/veri_duzelt.py`); pivot ve seri fonksiyonlarında geleceği görme YOK; `ozet.haftalik`
    yarım haftayı kullanıyor (sızıntı değil, yeniden boyanma); girişler ertesi gün açılışta. Altyapı: `olcum/maliyet.py`,
    `tabanlar.py`, `dogrulama.py`, `istatistik.py`, `deneme_kaydi.csv`, `veri_paneli.py`.
    **Bu ve sonraki maddelerin dönemleri farklıdır:** geliştirme 2018–2022, doğrulama 2023–2024, son sınav 2025 – 11.12.2026
    (`olcum/dogrulama.py`). Son sınav bütün kurallar ve model dondurulduktan sonra TEK KEZ açılır (kilit dosyası
    `olcum/sonuclar/son_sinav_kilidi.json`). Dürüstlük notu: 2025–2026 verisi önceki ölçümlerde (RAPOR_24–28, TRADER) "son 12
    ay" olarak görüldü; tamamen temiz bir sınav değildir.

32. **Aşama 2: aday kurallar H1–H5** (`olcum/h_kurallar.py`, `olcum/h_testi.py` → `olcum/RAPOR_30_KURALLAR.md`,
    `olcum/sonuclar/h_kurallar.json`). Şartlar ölçümden ÖNCE, 13.12.2026'da yazıldı. motor.karar() ve canlı karne değişmez.
    **Uyarı (ölçülenler tablosu):** H1 RSI(2) dönüşü, sıkışma kırılımı, holy grail, pocket pivot, TD9, başarısız kırılım
    RAPOR_2'de 31 hissede (eski evren, eski maliyet, sabit 1,5R hedef) tutmadı. Fark: yalnız momentum ilk-5 hisselerde,
    tarihsel evrende, yeni maliyetle ve zaman/dip kırılımı çıkışıyla ölçülüyor. Geçme ihtimali düşük.
    - **Evren (ana):** tarihsel likit-30 (`evren_tarihce.csv`, o yılın listesi). **Momentum ilk-5:** her ay sonu o günün
      likit-30'unda `siralama.puan_tablosu` ile en güçlü 5 (liste ay sonu kapanışında bilinir, sonraki ay sonuna kadar).
      Veri: düzeltilmiş kopya. Endeks XU100. Sinyal t kapanışında, giriş t+1 açılış. Aynı hissede açık işlem varken yeni
      sinyal alınmaz. ±%10,5'i aşan gün işlem penceresine düşerse işlem sayılmaz.
    - **Maliyet:** her yönde %0,15 komisyon + BIST fiyat adımı tablosuna göre girişte ve çıkışta 1 adım kayma (adım gerçek
      fiyata göre). Getiri = net getiri; **XU100'e göre fazla** = net − XU100 (giriş günü açılışından çıkış günü kapanışına);
      USD bazı = (1 + net) × USDTRY_giriş / USDTRY_çıkış − 1.
    - **Ortak stop/çıkış ("kırılım yönetimi", H2, H3, H5):** yapısal stop = son 10 günün (t dahil) en düşüğü − 0,5 ATR(14).
      t+1 açılış ≤ stop ise işlem açılmaz. Her gün j: açılış ≤ stop → açılıştan; düşük ≤ stop → stoptan; kapanış < önceki
      10 günün (j−10 … j−1) en düşüğü → kapanıştan; j = t+20 → kapanıştan. R = (net getiri) / ((giriş dolumu − stop) / giriş
      dolumu).
    - **H1:** ilk-5 hissede kapanış > SMA200 ve RSI(2) (Wilder) < 10 → t+1 açılış al; ilk kapanış > SMA5 olan günün
      kapanışında ya da t+10 kapanışında çık. Stop yok. R için nominal risk = yukarıdaki yapısal stop (yalnız rapor).
    - **H2:** ilk-5 hissede (t−1 günü ATR(5)/ATR(50) < 0,6 ya da t−1 günü NR7) ve kapanış_t > önceki 20 günün en yükseği →
      kırılım yönetimi. ATR(5), ATR(50) = gerçek aralığın 5/50 günlük basit ortalaması; NR7 = günün aralığı son 7 günün en
      darı.
    - **H3:** (ilk-5 şartı YOK, bütün tarihsel likit-30) kapanış ≥ 0,95 × son 252 günün (t dahil) en yükseği ve hacim > 1,5 ×
      önceki 20 günün ortalaması → kırılım yönetimi.
    - **H4 rejim filtresi:** XU100 / USDTRY kapanışı 200 günlük ortalamasının üstünde değilse işlem yok. H1–H3'ün filtreli
      sürümleri (H1f, H2f, H3f) ayrı deneme olarak aynı şartlarla ölçülür; ayrıca filtreli − filtresiz farkı (fazla getiri
      ve işlem dizisinin en büyük düşüşü) raporlanır. **H4 faydalı sayılır ancak** doğrulamada ve son sınavda filtreli
      sürümün ortalama fazla getirisi filtresizden yüksek VE en büyük düşüşü daha küçükse (üç kuralın en az ikisinde).
    - **H5 mevcut kurallar** (ilk-5 hissede, olay günü, kırılım yönetimiyle): holy grail (`kurulumlar.holy_grail`), Wyckoff
      spring yaklaşığı = 20 gün dibinin altına sarkıp geri dönüş (`kurulumlar.basarisiz_kirilim_asagi`), pocket pivot
      (`kurulumlar.pocket_pivot`), VCP yaklaşığı = Bollinger daralması sonrası hacimli 20 gün zirve kırılımı
      (`kurulumlar.sikisma_kirilim`), DeMark TD9 alış (`kurulumlar.td9_alis`), Elder impulse yeşile dönüş (EMA13 yükseliyor ve
      MACD histogramı yükseliyor; dün değildi), Weinstein evre 2'ye giriş (SMA150'nin 20 günlük eğimi > %+1 ve kapanış >
      SMA150; dün değildi), 50/200 altın kesişim (SMA50 bugün SMA200 üstünde, dün değildi).
    - **Kıyaslar:** (a) rastgele giriş: aynı dönemde kuralın uygun olduğu hisse-günlerinden (H1/H2/H5: ilk-5 hisse-günleri;
      H3: likit-30 hisse-günleri; filtreli sürümlerde ayrıca rejim uygun günler) işlem sayısı kadar rastgele gün, elde tutma
      süreleri kuralın gerçek sürelerinden, aynı maliyet; 1000 tekrar, ortalamaların %95 dilimi (tohum 0). (b) XU100 tutmak
      (fazla getiri tanımı + dönem yıllık getirisi). (c) momentum ilk-5'i tutmak: işlem penceresinde ilk-5 portföyünün günlük
      eşit ağırlıklı getirisine göre fark + dönem yıllık getirisi (yalnızca rapor).
    - **Çoklu test:** aile = bu maddenin 14 denemesi (H1, H2, H3, H1f, H2f, H3f, H5 × 8). p = doğrulamada ortalama fazla
      getiri > 0 için haftaya göre kümelenmiş bootstrap (tek yönlü); BH ile q. DSR: işlem başı fazla getiri Sharpe'ı,
      deneme sayısı N = `deneme_kaydi.csv` toplamı (önceki ~129 dahil), Sharpe varyansı = ailenin doğrulama Sharpe'larının
      varyansı.
    - **Bir kural geçer ancak** doğrulamada (2023–2024): işlem ≥ 30, maliyet sonrası ortalama XU100'e göre fazla getiri > 0,
      bu ortalama rastgele tabanın %95 diliminin üstünde, BH q ≤ 0,10 ve DSR > 0,95; VE son sınavda (2025 – 11.12.2026)
      işlem ≥ 10 ve ortalama fazla getiri > 0. Doğrulamada < 30 işlem → KARAR VERİLEMEZ. Geliştirme yalnızca rapor edilir.
      Rapor her dönem için: işlem, isabet, beklenti R, ortalama net, XU100'e göre, rastgele taban %95 dilimi ve kuralın
      yüzdeliği, ilk-5'e göre, USD bazı, en büyük düşüş, en uzun kayıp serisi, q, DSR.
    - **Son sınav** Aşama 3 modeli de dondurulduktan sonra `olcum/son_sinav.py` ile tek kez açılır; o zamana kadar H
      raporu yalnız geliştirme ve doğrulamayı gösterir.
    - **Panel:** geçen kural "ONAYLI" etiketli gösterilir; geçmeyen (ve KARAR VERİLEMEZ) kurallar yalnız "Harita"
      sekmesinde, gri ve küçük, "HARİTA — geçmiş testte rastgeleden farksız" notuyla; asla al/sat önerisi gibi değil.
      Ters çıkan bulgu (ör. bir kural tabanın belirgin altında) kurala çevrilmez.
    - **Ara sonuç (13.12.2026, geliştirme + doğrulama; son sınav kapalı): hiçbiri doğrulamada geçmedi** (RAPOR_30).
      Doğrulamada (2023–2024) XU100'e göre işlem başı: H1 %+0,08 (118 işlem; rastgele %95 dilimi %+0,12), H1f %+0,28 (78; %95
      dilimi %+0,28), H3 %−0,33 (146), H3f %−0,39, pocket pivot %+0,46 (89; %95 dilimi %+1,03), Elder %−0,57 (132), spring
      %−1,02 (83); H2, H2f, holy grail, VCP, TD9, Weinstein evre 2 (16 işlem, %+5,61), altın kesişim < 30 işlem → KARAR
      VERİLEMEZ. Bütün q = 1,00, DSR ≈ 0 (143 deneme). H4 filtresi doğrulamada 3 kuralın 2'sinde biraz iyi, son sınav bekliyor.
      **Yan bulgu (önemli):** momentum ilk-5 tarihsel evrende geliştirmede yıllık %+55,6 (XU100 %+33,0), doğrulamada %+37,4
      (XU100 %+40,9; aylık fark ≈ 0). Eski 31 hisselik evrende geliştirme %+91,3 idi: hayatta kalma yanlılığı sıralamanın
      geçmiş başarısının büyük kısmını şişirmiş. Elle kontrol: AKBNK H3, 21.03.2024 sinyal (kapanış 40,91 ≥ 0,95 × 41,87; hacim
      197 M > 1,5 × 77 M), 22.03 açılış 41,07, 20. gün (25.04) kapanış 54,45 → net %+31,99, XU100 %+6,05 (betikle aynı).
    - **Son sınav (13.12.2026, `olcum/son_sinav.py`, tek kez açıldı): sonuç değişmedi — H1–H5'ten hiçbiri GEÇMEDİ.**
      Doğrulamada kalan kural son sınavda geçemez. Son sınavda iyi görünenler (H2 26 işlem XU100'e göre %+7,08, H2f %+8,06,
      pocket pivot %+2,09, Elder %+1,98) doğrulamada az işlemli ya da rastgeleden farksızdı; ters/sonradan bulgu kural yapılmaz.
      H4 rejim filtresi ön kayıtlı ölçüte göre FAYDALI (doğrulama ve son sınavda 3 kuralın 2'sinde getiri ve düşüş daha iyi):
      ekranda "İŞLEM YOK" nedenlerinden biri olarak kalır. Momentum ilk-5 (tarihsel evren) son sınavda yıllık %+45,6, XU100
      %+5,7 (aylık fark %+2,72); doğrulamadaki ≈ 0 farkla birlikte okununca sıralama yıllara göre çok dalgalı.

33. **Aşama 3: olasılık + aralık motoru** (`olasilik/` paketi; `olcum/olasilik_testi.py` → `olcum/RAPOR_31_OLASILIK.md`,
    `olcum/sonuclar/olasilik.json`, canlı model `olasilik/model.json`). Şartlar ölçümden ÖNCE, 13.12.2026'da yazıldı (H1–H5
    sonuçlarından bağımsız; model tanımı H sonuçlarına göre değiştirilmez). motor.karar() ve canlı karne değişmez.
    - **Örnekler:** tarihsel likit-30 evrenindeki her hisse-gün t (düzeltilmiş veri). Geçersiz: t+1 açılış ≤ stop, [t, t+10]
      içinde ±%10,5 gün, özellik eksik.
    - **Etiket (üçlü bariyer, ufuk 10 işlem günü):** E = t+1 açılış, stop S = son 10 günün (t dahil) en düşüğü − 0,5 ATR(14)
      (H kurallarıyla aynı yapısal stop), R = E − S, üst bariyer U = E + R, alt bariyer S. j = t+1 … t+10: (j > t+1 ve açılış ≤ S)
      ya da düşük ≤ S → "alt önce" (çıkış min(açılış, S)); değilse açılış ≥ U ya da yüksek ≥ U → "üst önce" (çıkış
      max(açılış, U)); aynı gün ikisi → alt; hiçbiri → "süre doldu" (çıkış t+10 kapanış). İkili hedef y = üst önce.
      Gerçekleşen net R = maliyet.net_getiri(E, çıkış) / ((alış dolumu − S) / alış dolumu).
    - **Ek hedefler:** 5 ve 10 günlük XU100'e göre fazla getiri (t+1 açılış → t+5 / t+10 kapanış, aynı pencerede XU100) ve
      ekrandaki TL aralığı için 5 günlük ham getiri (t kapanışı → t+5 kapanış); %10 / %50 / %90 kantilleri.
    - **Özellikler (hepsi t kapanışına kadar):** 1/3/6/12 ay getiri; son ay hariç 3/6/12 ay; evren içi sıra (o günün likit-30'unda
      siralama'nın beş işaretinin yüzdelik ortalaması ve 12−1 momentum yüzdeliği); 52 hafta zirve ve dip uzaklığı; fiyat/SMA50,
      fiyat/SMA200, SMA200 20 günlük eğimi; 1–5 günlük getiriler; RSI(2); ATR%; ATR(5)/ATR(50); NR7; göreli hacim; XU100 dolar
      rejimi (0/1); XU100 20 günlük oynaklığının 500 günlük yüzdeliği; USDTRY 20 günlük değişim; mevcut kural bayrakları (H1, H2,
      H3, H5 × 8, momentum ilk-5'te olmak); stopa uzaklık (ATR cinsinden, bariyer genişliği). İşlem: eğitim verisinde %1 / %99
      kırpma, medyanla doldurma, standartlaştırma.
    - **Modeller:** (1) L2 düzenlileştirilmiş lojistik regresyon, C = 0,1 sabit (ayar araması YOK). (2) Kantil regresyon
      (sklearn QuantileRegressor, L1 alpha = 0,0001, highs), eğitimden en fazla 20 000 rastgele örnek (tohum 0). (3) Sığ
      LightGBM YALNIZ lojistik doğrulamada geçerse: num_leaves 7, max_depth 3, learning_rate 0,05, 200 ağaç,
      min_child_samples 200, subsample 0,8, colsample 0,8, tohum 0; lojistiğin yerine geçmesi için aynı şartları geçmeli ve
      doğrulama Brier beceri skoru lojistikten yüksek olmalı.
    - **Doğrulama düzeni:** yıllık walk-forward (`dogrulama.walk_forward`): test yılı Y; eğitim = etiketi Y−1 başından 10 iş
      günü önce biten örnekler (purge + embargo), kalibrasyon = Y−1 (etiketi Y'den önce biten); izotonik kalibrasyon
      kalibrasyon yılında. Test yılları 2020–2022 (geliştirme), 2023–2024 (doğrulama), 2025–2026 (son sınav, tek kez).
    - **Eşik (canlı ve değerlendirmede aynı):** "yüksek olasılık dilimi" = kalibre olasılık ≥ kalibrasyon yılındaki kalibre
      olasılıkların %90 dilimi (her yıl kendi eşiği; test verisine bakılmadan).
    - **Meta-etiket:** aday = H1, H2, H3 ya da H5 kurallarından biri o gün tetiklendi (uygun evrende). Model "işlem yap" =
      aday ve olasılık ≥ eşik; "yapma" = değil; boyut yalnız bilgi (yarım Kelly). Rapor: adayların hepsi vs model "yap"
      dediği adaylar (beklenti R, XU100'e göre).
    - **Olasılık motoru geçer ancak** doğrulamada (2023–2024, birleşik): Brier beceri skoru > 0 (taban = o katın eğitim
      verisindeki sınıf oranı), yüksek olasılık dilimindeki örnek ≥ 100, bu dilimin maliyet sonrası ortalama net R'si > 0 VE
      ortalama XU100'e göre fazla getirisi aynı dönemde momentum ilk-5 hisse-günlerinin aynı bariyer işlemlerinin
      ortalamasından yüksek; VE son sınavda (2025–2026) aynı üç şart (Brier beceri > 0, dilim net R > 0, ilk-5'ten iyi).
      Doğrulamada geçip son sınavda kalırsa GEÇMEDİ. Güvenilirlik (kalibrasyon) tablosu her dönem raporlanır.
    - **Aralık (kantil) modeli geçer ancak** doğrulamada ve son sınavda: [%10, %90] aralığının gerçekleşen kapsama oranı
      %75–%85 arasında VE ortalama kantil kaybı (pinball) koşulsuz tabandan (eğitim döneminin sabit kantilleri) düşük; üç
      hedefte ayrı ayrı karar.
    - **Panel:** olasılık ve aralık her hisse kartında gösterilir; geçen model "ONAYLI", geçmeyen "HARİTA" (gri, küçük,
      "geçmiş testte tabandan farksız"). Senaryo satırları her durumda HARİTA etiketli. "İŞLEM YOK" kutusu: rejim kötü,
      olasılık eşiğin altında, beklenen değer ≤ 0, düşük likidite (o yılın likit-50'si dışında), 2 gün içinde bilanço/KAP
      (takvim varsa), düşüş freni aktif. Model geçmezse olasılık hiçbir zaman al/sat önerisi gibi sunulmaz.
    - **Ara sonuç (13.12.2026, geliştirme + doğrulama; son sınav kapalı)** (RAPOR_31, 147 deneme):
      **Olasılık modeli GEÇMEDİ.** Doğrulamada Brier beceri 0,053 (> 0, sıralama bilgisi var), yüksek dilim 3764 örnek, üst önce
      oranı %46,7 (taban %33,2) AMA dilimin maliyet sonrası net R'si −0,145 ve XU100'e göre %−0,38 (ilk-5 hisse-günleri %−0,80;
      bu karşılaştırmayı geçiyor, net R şartını geçmiyor). Neden: modelin en güçlü işareti "stopa uzaklık" (negatif katsayı);
      yüksek olasılık dar stoplu günlerde çıkıyor, orada R küçük olduğu için maliyet ve fiyat adımı R cinsinden büyüyor. Geliştirmede
      de aynı (net R −0,234). Meta-etiket: model süzmesi adayları iyileştirmedi (doğrulama aday −0,054 R, "yap" −0,121 R).
      LightGBM ön kayıt gereği denenmedi. **Aralık modeli üç hedefte doğrulamada geçti** (kapsama %76,0 / %80,7 / %81,9,
      kayıp sabitten düşük); son sınav bekliyor. Not: ham 5 günlük aralıkta geliştirme kaybı sabitten yüksekti (şart yalnız
      doğrulama + son sınav).
    - **Son sınav (13.12.2026, tek kez):** Olasılık modeli **GEÇMEDİ** (Brier beceri 0,085, kalibrasyon iyi, ama yüksek dilim
      2965 örnekte net R −0,219, XU100'e göre %−0,55; ilk-5 %+0,37). Meta-etiket son sınavda biraz iyi (aday 0,020 R → "yap"
      0,037 R) ama ölçüt değil, bilgi. Aralık: **5 gün XU100'e göre GEÇTİ** (kapsama %76,9, kayıp 0,01201 < 0,01226),
      **10 gün XU100'e göre GEÇTİ** (%76,5; 0,01805 < 0,01833), **5 günlük ham TL aralığı GEÇMEDİ** (kapsama %74,7 < %75 ve
      kayıp sabitten yüksek). Canlı model 2026 kalibrasyonuyla yeniden kuruldu (eğitim sonu 03.12.2025). Panel: "Olasılık"
      görünümü — olasılık ve TL aralığı HARİTA, 5 günlük endekse göre fark aralığı ONAYLI; İŞLEM YOK kutusu; risk kartı;
      Harita bölümü (`olasilik_ekran.py`, `olasilik/canli.py`).

34. **Denetim: aylık ilk-5'in veri düzeltmeleriyle yeniden ölçümü** (14.12.2026, `olcum/denetim_ilk5.py` →
    `olcum/RAPOR_DENETIM.md`, `olcum/sonuclar/denetim_ilk5.json`). Yeni kural değil; mevcut kural (`siralama.puan_tablosu`,
    ay sonu ilk 5, ertesi gün açılış, yalnız değişen hisselere maliyet) aynen. Şart ölçümden ÖNCE yazıldı.
    - **Sekiz yapılandırma:** evren {bugünkü 31 hisse, tarihsel likit-30} × veri {ham yfinance, bedelsiz/bölünme düzeltilmiş
      kopya} × kayma {eski: tek yön %0,15 oransal, yeni: tek yön %0,15 komisyon + alış/satışta 1 fiyat adımı (gerçek fiyat)}.
      Eski ölçümün (RAPOR_5/19) karşılığı = 31 hisse + ham + eski kayma.
    - **Raporlanan:** TL yıllık bileşik, XU100 yıllık, aylık ortalama fark (XU100'e ve evrenin eşit ağırlıklı ortalamasına
      göre), endeksi geçtiği ay oranı, USD bazında yıllık (portföy ve XU100), aynı evrenden her ay rastgele 5 hisse seçen
      1000 portföye göre yüzdelik. İki dönem bölmesi: eski (2018–2023 / 2024 – 10.12.2025 / 11.12.2025 sonrası) ve yeni
      (2018–2022 / 2023–2024 / 2025–2026).
    - **"Hâlâ geçiyor" ancak** ana yapılandırmada (tarihsel likit-30 + düzeltilmiş veri + fiyat adımı) ESKİ ölçümün kendi
      şartı eski dönem bölmesiyle sağlanırsa: geliştirme (2018–2023) VE doğrulama (2024 – 10.12.2025) dönemlerinin her birinde
      maliyet sonrası aylık ortalama fark hem XU100'e hem eşit ağırlıklı evrene göre > 0 VE doğrulamada yıllık getiri XU100'den
      yüksek. Yeni dönem bölmesindeki sonuç ve diğer yedi yapılandırma yalnız bilgi (hangi düzeltmenin ne kadar etkilediği).
      Sonuç ne çıkarsa çıksın kural, ekran ve canlı defter bu denetimle değişmez; ters bulgu kural yapılmaz.
    - **Sonuç (14.12.2026, RAPOR_DENETIM): GEÇİYOR, ama sağlam değil.** Ana yapılandırma eski bölmeyle: geliştirme
      (2018–2023) yıllık %+54,9 / XU100 %+43,7, aylık fark %+0,78 (eşit ağırlığa göre %+0,60); doğrulama (2024 – 10.12.2025)
      %+34,7 / %+15,9, aylık fark %+1,35 (%+1,11). Eski ölçüm birebir yeniden üretildi (doğrulama aylık %+1,80; RAPOR_5
      %+1,81). Etkiler: evren (hayatta kalma) büyük — geliştirme aylık fark %+2,45 → %+0,92; fiyat adımı küçük (≈ %0,05–0,14
      aylık); bedelsiz düzeltmesi sıfır (109 ayın hiçbirinde liste değişmedi; düzeltilen HEKTS/KONTR zaten 24–31. sıradaydı).
      Aynı şart yeni bölmeyle (doğrulama 2023–2024) geçmiyor: aylık fark %−0,01, rastgele 5'e göre yüzdelik %56. Yıl yıl:
      2019 ve 2023 eksi, diğer yedi yıl artı. Kural, ekran ve canlı defter değişmedi.

35. **BIST 50 Tarayıcı** (`tarayici.py`, `olcum/tarayici_testi.py` → `olcum/RAPOR_32_TARAYICI.md`,
    `olcum/sonuclar/tarayici.json`; canlı defter `tarayici_defteri.csv`). Şartlar ölçümden ve koddan ÖNCE, 15.12.2026'da
    yazıldı. Kaynak: kullanıcının 15.12.2026 isteği ("tek düğmeyle BIST 50'yi tara, 1–5 iş gününde alıma uygun görüneni
    söyle"). **Yeni sinyal yok:** islem_plani v2.1 kısa vade kartı (madde 29), trader_kurulum K1–K4 (madde 30) ve piyasa
    ışığı (madde 30) aynen kullanılır; eşikleri değişmez. motor.karar(), aylık ilk-5, `olcum/evren.py` (31 hisse) ve mevcut
    canlı defterlerin tanımı değişmez. Araçlar'daki eski tarayıcı (plan.py + motor) kaldırılır, yerine bu tarayıcı gelir.
    **Uyarı:** bileşenler ayrı ayrı ölçüldü ve tutmadı (RAPOR_28: kısa vade "şimdi al" endekse göre %−0,42 / %−0,43 /
    %−0,75; RAPOR_TRADER: K1–K4 karar verilemez, az işlem endeksin gerisinde). Birleşimin geçme ihtimali düşük.
    - **Liste (canlı):** `bist50.json` — Borsa İstanbul'un resmî bileşen dosyası (`borsaistanbul.com/datum/hisse_endeks_ds.csv`,
      endeks kodu XU050), semboller `.IS` ekli, kaynak, dosya tarihi ve geçerlilik sonu (endeks dönemi sonu). Geçerlilik
      sonu geçtiyse ekranda "liste eski olabilir".
    - **Veri:** yfinance toplu indirme (5 yıl, günlük), önbellek. Kapanmamış mum kullanılmaz (BIST: İstanbul saatiyle
      18:30'dan önce bugünün mumu atılır, `gunluk_defter._kesinlesmemisi_at` ile aynı). Bir hissenin verisi yoksa ya da
      260 günden kısaysa tarama durmaz, hisse "veri alınamadı" listesine yazılır.
    - **Tarama kuralı (t günü, yalnız t kapanışına kadarki veri):** piyasa = `trader_kurulum.piyasa_isigi(XU100)`.
      Adaylar: (a) `islem_plani.kisa_vade_plani` durumu "simdi_al" (giriş, zarar kes, TP1 kartın fiyat adımına yuvarlı
      değerleri); (b) `trader_kurulum.kurulumlar_t(hazirla(x), t)` ile t günü tetiklenen her K1–K4 (giriş = kapanış_t,
      zarar kes ve TP1 `plan.fiyat_adimi`'na en yakın adıma yuvarlanır). Aday geçerli ancak zarar kes var, zarar kes <
      giriş < TP1 ve R/Ö = (TP1 − giriş) / (giriş − zarar kes) ≥ 1,5 (Decimal).
      - **UYGUN GÖRÜNÜYOR:** en az bir geçerli aday VE piyasa yeşil ya da sarı. Birden çok aday varsa en yüksek R/Ö
        (eşitse kısa vade planı, sonra K1, K2, K3, K4).
      - **BEKLE:** UYGUN değil ve (i) geçerli aday var ama piyasa kırmızı ya da bilinmiyor ("BIST100 200 günlük ortalamayı
        X geçerse"); ya da (ii) kısa vade kartı "bekleme_emri" ("A–B bandına gelip dönüş mumu yaparsa"); ya da (iii)
        "kirilimda_al" ("Z üstünde hacimli kapanış yaparsa"). (ii) ve (iii)'te de zarar kes var ve R/Ö ≥ 1,5 şart.
      - **UZAK DUR:** geri kalan hepsi; neden = kısa vade kartının nedeni (tek cümle). Kart "aciga_satis" ise UZAK DUR
        ("kısa vadede yön aşağı"); açığa satış alım listesine karışmaz.
      - **Sıralama:** UYGUN'lar R/Ö büyükten küçüğe (eşitse sembol); ekranda en fazla 5 kart. BEKLE: tetik fiyatına
        uzaklık (ATR cinsinden) küçükten büyüğe. Uygun yoksa "Bugün uygun hisse yok, beklemek de bir karardır."
    - **Geçmiş ölçüm:** evren = o yılın tarihsel likit-50'si (`olcum/evren_tarihce.csv`, sira ≤ 50; seçim önceki yılın son
      günü o güne kadarki veriyle) — bugünün BIST 50 listesi geçmişte KULLANILMAZ. Veri: bedelsiz/bölünme düzeltilmiş kopya
      (`veri_duzelt.temiz_veri`) + gerçek fiyat çarpanı; XU100 ham. 2018-01-01 – 11.12.2026. Tarama kuralı her gün
      canlıdakiyle aynı fonksiyonla (`tarayici.hisse_tara`) yalnız t'ye kadarki veriyle çalıştırılır.
      - **İşlem:** UYGUN günü t → t+1 açılış al (açılış ≤ zarar kes ya da ≥ TP1 ise işlem açılmaz, ayrıca sayılır).
        j = t+1 … t+5: (j > t+1 ve açılış ≤ zarar kes) → açılıştan; düşük ≤ zarar kes → zarar kesten; (j > t+1 ve
        açılış ≥ TP1) → açılıştan; yüksek ≥ TP1 → TP1'den; aynı gün ikisi → zarar kes; hiçbiri → t+5 kapanışı
        (`altyapi.simule` ile aynı kural). Aynı hissede açık işlem varken yeni UYGUN işlem açılmaz. Penceresinde ±%10,5'i
        aşan gün olan işlem sayılmaz.
      - **Maliyet:** `olcum/maliyet`: her yönde %0,15 komisyon + gerçek fiyata göre 1 fiyat adımı kayma (alışta +,
        satışta −). Net getiri ve fark Decimal ile hesaplanır. **XU100'e göre** = net − XU100 (t+1 açılış → çıkış günü
        kapanışı).
      - **Rastgele seçim:** her işlem için aynı t gününde aynı evrenden (o günün likit-50'si; verisi ve temiz penceresi
        olan) rastgele bir hisse: t+1 açılış al, işlemin çıkış gününde kapanıştan sat, aynı maliyet; 1000 tekrar
        (tohum 0) → ortalama XU100'e göre fazlanın dağılımı ve %95 dilimi.
      - **Dönemler:** geliştirme 2018–2022, doğrulama 2023–2024 (`olcum/dogrulama.py`). 2025 – 11.12.2026 yalnız bilgi:
        son sınav 13.12.2026'da açıldı ve bileşenler o dönemi gördü; yeniden temiz sınav SAYILMAZ.
      - **Bilgi (karar vermez):** yalnız her günün ilk 5 kartı, kaynak bazında (kısa vade / K1–K4), piyasa yeşil / sarı,
        TP1'e varma oranı, açılmayan işlem oranı, günde ortalama UYGUN sayısı ve "uygun yok" günlerinin oranı, haftaya göre
        kümelenmiş bootstrap %90 aralığı, XU100 al-tut yıllık. Deneme kaydına 1 deneme.
    - **Geçmiş test geçer ancak** geliştirme VE doğrulama dönemlerinin her birinde: açılan UYGUN işlem ≥ 30, maliyet
      sonrası ortalama net getiri > 0, ortalama XU100'e göre fazla > 0 VE bu ortalama rastgele seçimin %95 diliminden büyük.
    - **Canlı kayıt (son karar):** akşam defteri her iş günü (veri günü ≥ 15.12.2026) BIST 50'yi tarar ve her hissenin
      sonucunu `tarayici_defteri.csv`'ye yazar (veri günü, sembol, sonuç, kaynak, giriş, zarar kes, TP1, R/Ö, piyasa).
      UYGUN satırları 5 iş günü dolunca yukarıdaki işlem kuralıyla puanlanır (aynı maliyet, XU100'e göre, rastgele seçim
      o günün defterdeki BIST 50 listesinden). **Tarayıcı kanıtlı sayılır ancak** geçmiş test geçti VE canlı defterde
      ≥ 30 sonuçlanan UYGUN işlemde ortalama net > 0, XU100'e göre > 0 ve rastgele seçimin %95 diliminden büyük. Geçmiş test
      geçmezse sonuç GEÇMEDİ; canlı defter bilgi için sürer, canlıda tutsa bile tek başına kanıt sayılmaz (yeni ön kayıt
      gerekir). Şartlar sonuca bakılarak değiştirilmez; ters bulgu kural yapılmaz.
    - **Ekran (TRADER sekmesinin en üstü; Araçlar → Tarayıcı aynı bileşen):** büyük "BIST 50'yi tara" düğmesi ve ilerleme
      çubuğu, tek cümlelik özet ("50 hisseden 2'si uygun, 11'i beklemede."), verinin tarihi, en fazla 5 kart (hisse, giriş,
      zarar kes, hedef, R/Ö, tek cümlelik neden; basınca o hissenin analizi açılır), kapalı "Tüm liste" (BEKLE, UZAK DUR,
      veri alınamadı). Kanıtlı olana kadar her kartta "Geçmiş testte kanıtlanmadı, emir değil adaydır."; altta "Yatırım
      tavsiyesi değildir."
    - **Sonuç (15.12.2026, RAPOR_32): GEÇMEDİ.** Tarihsel likit-50 (117 hisse), maliyet sonrası. Geliştirme 2018–2022:
      2.139 işlem, ortalama net %−1,04, XU100'e göre %−1,18 (rastgele seçim ortalaması %−1,26, %95 dilimi %−1,13).
      Doğrulama 2023–2024: 954 işlem, net %−0,43, XU100'e göre %−0,47 (rastgele %−0,50, %95 %−0,32). İki dönemde de net
      ve XU100'e göre fazla sıfırın altında; doğrulamada rastgele seçimden de ayrışmıyor. 2025–2026 (yalnız bilgi): 962
      işlem, XU100'e göre %−0,54. Zarar kes oranı ~%59, TP1 ~%30. Şartlar değiştirilmedi; ekran kalır, kartlarda
      "kanıtlanmadı" notu sürer, canlı defter bilgi için yazılır (tek başına kanıt sayılmaz).
36. **Risk hesabı: kaç lot almalıyım?** (`risk/boyut.py` → `risk_hesabi()`, ekran TRADER sekmesinde tarayıcının altı ve
    Araçlar → Risk; Araçlar → Diğer'deki eski "Pozisyon hesabı (elle)" bunun yerine geçer). Ön kayıt 15.12.2026.
    - **Ne yapar:** sermaye, işlem başı risk, giriş, zarar kes ve (varsa) hedef girilir; kaç lot alınacağı, pozisyon
      tutarı, zarar keste ve hedefte kaç TL kaybedilip kazanılacağı gösterilir. **Tahmin yapmaz, al/sat demez;** girilen
      fiyatların aritmetiğidir. Bu yüzden geçmiş veri ölçümü ve geçme şartı YOKTUR; "kanıtlı" diye sunulmaz.
    - **Kurallar (mevcut `risk/boyut.py` ile aynı, değiştirilmez):** işlem başı risk varsayılan %0,5, seçenekler %0,25 /
      %0,5 / %1, üst sınır %1. İşlem günlüğündeki açık işlemlerle toplam açık risk ≤ sermayenin %4'ü, aynı sektörde en
      fazla 2 pozisyon, sermaye zirveden %10 aşağıdaysa risk yarıya, %15 aşağıdaysa yeni işlem yok. Kaldıraç yok:
      pozisyon sermayeyi aşamaz.
    - **Hesap (Decimal, tarayıcı ve RAPOR_32 ile aynı maliyet):** BIST'te fiyatlar fiyat adımına yuvarlanır. Alış birimi
      = (giriş + 1 adım) × (1 + %0,15); zarar keste satış birimi = (zarar kes − 1 adım) × (1 − %0,15). Hisse başı kayıp =
      alış birimi − satış birimi. Lot = aşağı yuvarla(risk bütçesi / hisse başı kayıp); sermayeyi aşarsa aşağı
      yuvarla(sermaye / alış birimi). Hedefte kazanç aynı maliyetle; masraf sonrası R/Ö = hedefte kazanç / zarar keste
      kayıp. BIST dışı: adım ve kayma yok, yalnız komisyon; kripto kesirli (6 hane).
    - **Kötü gün satırı:** zarar kes girişten %10'dan yakınsa "fiyat bir günde %10 düşüp (BIST günlük alt sınırı) zarar
      kesin altında açılırsa kayıp" gösterilir: zarar kes her zaman o fiyattan çalışmaz.
    - **Uyarılar (eşikler şimdiden sabit):** 1 lot bile alınamıyorsa engel; pozisyon sermayenin %25'inden büyükse
      yoğunluk uyarısı; masraf sonrası R/Ö < 1,5 ise "hedef riske göre küçük"; masraf hisse başı kaybın %20'sinden
      büyükse "zarar kes girişe çok yakın, masraf kaybı büyütüyor"; zarar kes girişe 2 fiyat adımından yakınsa uyarı.
    - **Bağlantılar:** tarayıcı kartında "Risk hesapla" düğmesi giriş / zarar kes / hedefi doldurur; Araçlar → Risk o
      anki hissenin kısa vade planını doldurur (plan yoksa alanlar boş, kullanıcı girer). Sermaye yalnız oturumda tutulur,
      dosyaya yazılmaz.
    - **Doğrulama (geçme şartı yerine):** en az 3 elle hesaplanmış örnek kuruşu kuruşuna tutar; maliyet tarayıcının
      `net_getiri()`'siyle aynı çıkar; mevcut `pozisyon()` ve testleri değişmez; sınır durumları (zarar kes ≥ giriş,
      sıfır lot, sermaye sınırı, düşüş freni, sektör, %4 sınırı) test edilir. motor.karar(), aylık ilk-5, tarayıcı ve
      canlı defterler değişmez.

37. **Kurumsal yapı motoru ve sade karar dili** (15.12.2026, kullanıcının "piyasa yapısı + katı risk yönetimi, sade çıktı"
    isteği). İki adım: (A) ölçüm gerektirmeyen ekran / güvenlik katmanı, (B) yeni yapı sinyali — ön kayıtla ölçülür.
    **A. Karar katmanı (al/sat kuralı DEĞİŞMEZ; ekran yalnızca daha temkinli olur, ölçülmedi):**
    - `enstruman.py`: tür (BIST spot, VİOP pay vadeli kontratı, ABD hissesi, emtia/altın, döviz, kripto, endeks), seans,
      günlük mumun kesinleştiği saat (BIST 18:30 İstanbul, ABD 16:15 New York, 7/24 ve emtia: gün bitince), fiyat adımı,
      açığa satış yolu (spot: yalnız VİOP ekranında; ABD/emtia: yok), hacim verisi anlamlı mı, düşük likidite eşiği
      (20 günlük medyan kapanış × hacim: BIST 20 milyon TL, ABD 5 milyon USD, kripto 10 milyon; **ölçülmemiş güvenlik
      filtresi**, yalnız "Uzak Dur" der). VİOP kontrat fiyatı Yahoo'da yok: VİOP ekranı dayanak spot veri + teorik vadeli.
    - Panel planları artık SON KAPANMIŞ mumla kurulur (önceden gün içindeki kesinleşmemiş mumla kurulup gün boyu
      önbellekte kalıyordu); kesinleşmemiş satır yalnız üstteki fiyat ve `gecerlilik.py` için kullanılır.
    - `gecerlilik.py`: gün içinde zarar kes / geçersizlik görüldü, TP1 görüldü, "şimdi al" planında güncel fiyattan R/Ö <
      1,5 (kovalanmaz) ya da veri 5 günden eski → **Senaryo Geçersiz (güncellenmeli)**; kırılım / bant / tekrar bakılacak
      seviye gün içinde geçildi ama gün kapanmadı → **Beklemede (şart oluşmadı)**. Tarayıcı sonucu son kapanıştan eskiyse kartlar
      "Senaryo Geçersiz".
    - `karar_dili.py`: dört durum. ŞİMDİ ALINABİLİR → İşlem Koşulu Uygun; ŞU OLURSA AL / KIRILIMDA AL → Teyit Bekleniyor;
      UZAK DUR, eksik/kısa/NaN veri, düşük likidite, endeks, R/Ö (TP1) < 1,5 → Uzak Dur; geçerlilikten kalan → Senaryo Geçersiz.
      Spot / ABD / emtia'da "AÇIĞA SATIŞ FIRSATI" → Uzak Dur (spot grafikte VİOP yönlendirmesi yok); açığa satış yalnız
      Araçlar → VİOP'ta (VİOP profili). Ham kart (canlı defter, tarayıcı, ölçümler) değişmez. Her kutuda: durum, yön ve yapı,
      giriş şartı, geçersizlik / zarar kes, TP1, TP2, R/Ö, kural notu ("şart günlük kapanışla oluşmazsa işlem yok"), ölçüm notu.
    - Risk: `risk_hesabi` TP2 ve masraf sonrası R/Ö'sü, kalite (< 1,5 "Pas – düşük kalite"); `risk/viop.viop_risk_hesabi`
      sözleşme sayısı (çarpan 100, teminat, sermayenin en fazla yarısı teminata, komisyon varsayımı tek yön %0,03), kasa riski.
      VİOP ekranının yönü artık `motor.karar()` değil kısa vade işlem planı (VİOP profiliyle). `motor.karar()` değişmedi.
    - Testler `tests/test_karar_katmani.py`.
    **B. Yapı motoru (yeni alım sinyali; `yapi_motoru.py`, `olcum/yapi_testi.py` → `olcum/RAPOR_33_YAPI.md`,
    `olcum/sonuclar/yapi.json`). Şartlar ölçümden ve koddan ÖNCE, 15.12.2026'da yazıldı.** Eşikler literatürden / panelde
    zaten kullanılanlardan; veriye bakılarak seçilmedi. `motor.karar()`, aylık ilk-5, tarayıcı, K1–K4 ve canlı defterler
    değişmez. **Uyarı (ölçülenler):** BOS/CHoCH ve süpürme tek başına (RAPOR_6), destekten / bölgeden alım (RAPOR_24–28),
    K1–K4 (RAPOR_TRADER), tarayıcı (RAPOR_32) tutmadı. Fark: üst zaman dilimi yapısı + günlük yapı kırılımı + kırılımı
    başlatan talep bölgesine ilk dönüş + mum + hacim birlikte zorunlu; zarar kes yapısal. Geçme ihtimali düşük.
    - **Veri ve evren:** tarihsel likit-50 (`evren_tarihce.csv`, o yılın listesi), bedelsiz/bölünme düzeltilmiş kopya +
      gerçek fiyat çarpanı, XU100 ham; 2018-01-01 – 11.12.2026; sinyal t kapanışında, yalnız t'ye kadarki veri. Yalnız ALIM
      (uzun) ölçülür: açığa satış / VİOP / ABD / emtia ölçülmez (panelde "ölçülmedi" der).
    - **Günlük swing (işlem zaman dilimi):** `seviyeler._pivotlar(n=3)`; i'deki tepe/dip i+3 gününde bilinir. ATR = ATR(14).
    - **Üst zaman dilimi (haftalık):** günlükten haftalık mum (yalnız TAMAMLANMIŞ haftalar: t'nin haftası kullanılmaz),
      haftalık pivot n = 2 (i+2. haftada bilinir). Son iki teyitli haftalık tepe ve dip: ikisi de yükseliyorsa **yükseliş
      (HH-HL)**, ikisi de düşüyorsa **düşüş (LH-LL)**, değilse **yatay**. Alım şartı: HTF yükseliş.
    - **Günlük yapı kırılımı:** b günü kapanış_b > o gün bilinen son teyitli günlük tepe (ve kapanış_{b−1} ≤ o tepe).
      O an günlük yapı HH-HL ise "BOS", değilse "CHoCH" (ikisi de geçerli; tür bilgi için kaydedilir).
    - **Talep bölgesi:** kırılımı başlatan dip: [b−15, b] içindeki en düşük düşüğün günü z; bölge = [Low_z, max(Open_z,
      Close_z)]; genişlik < 0,25 ATR_b ise üst = Low_z + 0,25 ATR_b, > 1 ATR_b ise üst = Low_z + 1 ATR_b.
    - **Sinyal (t), hepsi zorunlu:** (1) HTF yükseliş; (2) t−20 ≤ b < t kırılım var (en yakın b); (3) bölgeye İLK dönüş:
      Low_t ≤ bölge üstü, Close_t > bölge altı, b+1 … t−1 arasında Low ≤ bölge üstü olmamış; (4) mum teyidi: Close_t >
      Open_t ve Close_t ≥ Low_t + 0,5 × (High_t − Low_t); (5) hacim_t ≥ 1,2 × önceki 20 günün ortalama hacmi (t hariç;
      panelin K1–K4 hacim şartıyla aynı); (6) 20 günlük medyan kapanış × hacim ≥ 20 milyon TL (A'daki filtre).
      MA / RSI / MACD şartta YOK (ekranda yan bilgi).
    - **Zarar kes (yapısal + ATR):** S = bölge altı − 0,25 ATR_t; Close_t − S < 0,5 ATR_t ise S = Close_t − 0,5 ATR_t;
      Close_t − S > 2,5 ATR_t ise sinyal yok (yapı çok uzak).
    - **Hedefler:** TP1 = son 250 günün teyitli günlük tepelerinden Close_t + 0,5 ATR_t'nin üstündeki en düşüğü (yoksa
      sinyal yok); TP2 = TP1 + 0,5 ATR_t'nin üstündeki bir sonraki (yoksa yok). Fiyatlar BIST fiyat adımına yuvarlanır.
      **R/Ö = (TP1 − Close_t) / (Close_t − S) ≥ 2** (panelin plan kartı eşiği), değilse sinyal yok.
    - **İşlem:** t+1 açılış al (açılış ≤ S ya da ≥ TP1 ise açılmaz, sayılır); j = t+1 … t+10: (j > t+1 ve açılış ≤ S) →
      açılıştan; düşük ≤ S → S'den; (j > t+1 ve açılış ≥ TP1) → açılıştan; yüksek ≥ TP1 → TP1'den; aynı gün ikisi → S;
      hiçbiri → t+10 kapanış (`tarayici.islem_sonucu`, sure = 10). TP2 ölçülmez (ekranda bilgi). Aynı hissede açık işlem
      varken yeni işlem yok. Penceresinde ±%10,5 gün olan işlem sayılmaz. Maliyet: her yönde %0,15 + 1 fiyat adımı (Decimal).
      XU100'e göre = net − XU100 (t+1 açılış → çıkış kapanışı).
    - **Rastgele seçim:** her işlem için aynı gün aynı evrenden rastgele hisse, aynı tutma süresi, aynı maliyet; 1000 tekrar
      (tohum 0), %95 dilimi (RAPOR_32 ile aynı fonksiyon).
    - **Kontrol (bilgi):** aynı sinyal HTF şartı olmadan (HTF'nin bir şey ekleyip eklemediği). Bilgi kırılımları: BOS /
      CHoCH, bölgede likidite süpürmesi (Low_t < bölgedeki son teyitli dip ve Close_t > o dip) var / yok, piyasa ışığı.
    - **Dönemler:** geliştirme 2018–2022, doğrulama 2023–2024; 2025 – 11.12.2026 yalnız bilgi (son sınav açıldı).
    - **Geçer ancak** geliştirme VE doğrulamanın her birinde: açılan işlem ≥ 30, ortalama net > 0, ortalama XU100'e göre
      > 0 VE rastgele seçimin %95 diliminden büyük. Geliştirmede ya da doğrulamada < 30 işlem → KARAR VERİLEMEZ.
    - **Eski kartla kıyas (Özet'te hangisi karar verir):** aynı döngüde, aynı evren / gün / işlem kuralı / maliyetle eski kısa
      vade kartının "ŞİMDİ ALINABİLİR" günleri (`tarayici._kisa_kart`, giriş/zarar kes/TP1 kartın kendisi) de simüle edilir.
      Yapı motoru Özet kısa vade kartının kararının YERİNE geçer ancak: GEÇTİ; ya da (geçmese de) geliştirme VE doğrulamada
      ≥ 30 işlem ve her ikisinde XU100'e göre ortalaması eski kartınkinden yüksek. Aksi halde eski kart karar verir, yapı
      motoru kartın altında tek satır "Yapı" bilgisi olarak (yön ve yapı, bölge, kırılım) "ölçüldü, tutmadı" notuyla gösterilir.
      Her iki durumda da ekranda kanıt notu sürer; geçmeyen model "kanıtlı" diye sunulmaz, şartlar sonuca bakılarak
      değiştirilmez, ters bulgu kural yapılmaz.
    - **Sonuç (16.12.2026): KARAR VERİLEMEZ (az işlem)** (`olcum/RAPOR_33_YAPI.md`, ön kayıt ffba9f1). 9 yılda 117
      hissede ana sinyal 1 işlem (doğrulama, YKBNK 06.01.2023, zarar kesten %−6,14; XU100'e göre %−1,87); kontrol (haftalık
      şart yok) 4 işlem. Bölgeye ilk dönüş ~1.130 kez, 939'unda teyit mumu yok, 133'ünde hacim yetmedi. Eski kısa vade
      kartı aynı kuralla: geliştirme 2.973 işlem %−1,31, doğrulama 1.051 işlem %−0,37 (XU100'e göre). Ön kayda göre
      **Özet'te kısa vade kararını eski kart vermeye devam eder**; yapı motoru kartın altında "Yapı" satırı (haftalık yapı,
      günlük yapı, kırılım, talep bölgesi, süpürme) ve "Ölçüldü (RAPOR_33): … kanıtı yok: harita, karar değil" notuyla
      görünür. ABD/emtia/VİOP'ta "Ölçülmedi (yalnız BIST hissesinde ölçüldü)". Şartlar gevşetilmez.

38. **İsteğin yeniden denetimi: kalan iki eksik** (16.12.2026, kullanıcı aynı "kurumsal yapı + katı risk + sade çıktı"
    isteğini yeniden verdi). Madde madde denetim: enstrüman ayrımı (`enstruman.py`), HTF + BOS/CHoCH + talep bölgesi +
    süpürme (`yapi_motoru.py`), MA/RSI/MACD yalnız yan bilgi, hacim 1,2 × 20 gün ortalaması, ATR + yapısal zarar kes,
    senaryo geçersizliği ve veri zaman satırı (`gecerlilik.py`, `enstruman.zaman_satiri`), R/Ö ve "Pas – düşük kalite",
    dört durumlu karar dili (`karar_dili.py`) 37A/37B'de var. Kalan eksikler (ikisi de AL/SAT KURALINI DEĞİŞTİRMEZ,
    yeni sinyal değil, ölçüm gerektirmez):
    - **Arz bölgesi (harita, ölçülmedi):** yapı satırında yalnız talep bölgesi vardı. Simetrik tanım: son 20 gün içinde
      günlük kapanış o gün bilinen son teyitli günlük dibin altına ilk kez inerse (düşüş kırılımı; o an günlük yapı
      yükselişteyse CHoCH, değilse BOS), [b−15, b] içindeki en yüksek tepenin günü z: bölge = [max(Open_z, Close_z), High_z],
      genişlik 0,25–1 ATR. Fiyat bölgenin üstünde kapanmışsa bölge bozulmuş sayılır, gösterilmez. Yalnız "Yapı:" satırında,
      "arz bölgesi ölçülmedi" notuyla; karar kutusunun durumunu değiştirmez, açığa satış önermez (spot).
      `seriler()` (RAPOR_33'te ölçülen fonksiyon) değişmez.
    - **Özet'te kasa riski:** lot satırı masrafsız basit formüldü ve TL yazmıyordu. Artık Araçlar → Risk ile aynı
      `risk.boyut.risk_hesabi` (komisyon + kayma, fiyat adımı, %1 üst sınır): lot, pozisyon tutarı, zarar keste kayıp ve
      kasaya oranı, TP1'de kazanç, masraf sonrası R/Ö; masraf sonrası R/Ö < 1,5 ise "Pas – düşük kalite". Risk oranı
      seçilebilir (varsayılan kısa vade %0,5, uzun vade %1; %0,25 / %0,5 / %1). Hesap engel verirse (ör. zarar kes ≥ giriş)
      lot yazılmaz, nedeni yazılır.
    - Testler `tests/test_istek_denetimi.py`.

39. **Trader disiplini katmanı: tek kaynak, rejim eşiği, piyasa ışığı, kayıp freni, sabit çıktı sırası** (16.12.2026,
    kullanıcının "klasik gösterge yorumundan çıkıp çelişkisiz, risk odaklı karar motoru" isteği). 37A/38'e karşı denetlendi;
    enstrüman, geçersizlik, TP1/TP2, R/Ö, lot ve kasa riski, spot/VİOP ayrımı orada var. Ekranda bulunan eksikler:
    (a) Özet'te piyasa rejimi (trend / yatay) yok; (b) Bugün sayfası "piyasa kırmızı, kısa vade alımı yok" derken hisse
    kartı "İşlem Koşulu Uygun" diyebiliyor (tarayıcı aynı hisseye BEKLE der); (c) haftalık yapı iki ayrı fonksiyondan
    geliyor (`islem_plani.haftalik_yapi` bitmemiş haftayı da sayar, yapı motoru yalnız tamamlanmış haftaları), ikisi
    çelişebilir; (d) kısa vade kartı destek kırılınca da satış tarafına düşüyor ama metin her zaman "kısa vadede yön aşağı"
    yazıyor: eğilim "yatay" iken aynı kutuda "yön aşağı" çıkıyor; (e) ardışık / günlük kayıp freni yok; (f) kutu sırası
    istenen sırada değil (neden, plandan önce). **AL/SAT KURALI DEĞİŞMEZ; aşağıdakiler yalnızca daha temkinli gösterir
    (eşik sıkılaşır, asla gevşemez), ölçülmedi, "kanıtlı" diye sunulmaz.** motor.karar(), aylık ilk-5, tarayıcı, K1–K4,
    yapı motoru sinyali ve canlı defterler değişmez.
    - **Tek yapı kaynağı:** ekranın her yerinde haftalık yapı = yapı motorunun okuması (tamamlanmış haftalar, pivot n = 2);
      okunamazsa `islem_plani.haftalik_yapi`. Metinde üç ayrı etiket: "Yapı (haftalık)", "Kısa vadeli eğilim (günlük)",
      "Uzun vade eğilimi". Satış tarafı kartının nedeni gerçek eğilimden yazılır: eğilim aşağıysa "kısa vadeli eğilim
      aşağı", değilse "destek kırıldı" ya da "eğilim {yatay}, satış tarafı ağır basıyor"; "yön aşağı" yalnızca eğilim
      aşağıyken yazılır.
    - **Rejim (yalnız kısa vade, son kapanmış gün, mevcut `rejim.rejim_serisi`):** YUKSELEN → "Trend (yukarı)", DUSEN →
      "Trend (aşağı)", YATAY → "Yatay / kararsız", OYNAK → "Aşırı oynak", okunamazsa "okunamadı". Kısa vade R/Ö (TP1)
      eşiği: yükselen trendde 1,5 (değişmez); yatay / kararsız, düşen trend ve okunamadı → 2,0; aşırı oynak → yeni kısa
      vade girişi yok (Uzak Dur). Eşik altındaki plan "Uzak Dur – düşük kalite (rejim)" olur. Uzun vade eşiği 1,5 kalır.
      (RAPOR_16: rejime göre fark gösterilemedi; bu yüzden eşik yalnız sıkılaştırır, gevşetmez.)
    - **Piyasa ışığı (yalnız BIST spot, kısa vade; tarayıcıyla aynı `trader_kurulum.piyasa_isigi`, XU100 kapanmış mumlar):**
      kırmızı → "İşlem Koşulu Uygun" kart "Teyit Bekleniyor"a iner, neden tarayıcının cümlesi ("Hissede şart oluştu ama
      piyasa ışığı kırmızı; piyasa düzelmeden alım yok."); Teyit kartına "piyasa kırmızıyken şart oluşsa da alım yok" notu.
      Sarı → lot hesabında risk yarıya (tarayıcının "yarım boyut"u). Endeks verisi yoksa "piyasa ışığı okunamadı" notu.
    - **Kayıp freni (`risk/gunluk.koruma`, işlem günlüğünün kapanmış işlemleri):** son kapanan işlemlerden üst üste ≥ 3
      zarar → "yeni işlem yok (bugün), sonraki işlemde risk yarıya"; bugün kapanan işlemlerin toplamı ≤ −2R → "günlük
      kayıp sınırı, bugün yeni işlem yok". Fren açıkken "İşlem Koşulu Uygun" → "Uzak Dur" (neden fren). Günlük yoksa ya da
      okunamazsa yalnız sabit kural notu: "Günde −2R'de ya da üst üste 3 zararda o gün yeni işlem yok."
    - **Sabit çıktı sırası (sağ kutu, her vade; `karar_dili.cikti`):** 1) Durum (dört etiketten biri), 2) Piyasa ve yapı
      (rejim · yapı · eğilim · piyasa ışığı, tek satır), 3) Plan / şartlar (tetikleyici, zarar kes / geçersizlik, TP1 – TP2
      ve R/Ö; yalnız Uygun / Teyit), 4) Neden işlem yok / kural notu (ne beklenecek; tekrar bakılacak seviye). Lot ve kasa
      riski kartta (38). Eksik / NaN / None girdide hata yok, "—" ya da "okunamadı" yazılır.
    - **Grafik ile kutu:** grafikteki plan çizgileri kutunun gösterdiği plandan gelir (`plan_goster`): kutu planı
      göstermiyorsa grafik de çizmez; Teyit'e inen kartta plan çizgileri kalır.
    - Testler `tests/test_trader_disiplini.py`.
    - **Yapıldı (16.12.2026):** `karar_dili.py` (rejim_oku, piyasa_oku, htf_kod, cikti; karar() yeni parametrelerle,
      verilmezse eski davranış), `islem_plani.satis_nedeni`, `risk/gunluk.koruma`, panelde `karar_kutulari` /
      `karar_ozeti` / `vade_karti`. Ekranda denetlendi (TUPRS, AKBNK, AAPL; 375 px genişlikte taşma yok): AKBNK'ta
      tarayıcı BEKLE, kart "Teyit Bekleniyor"; grafik etiketleri (bant, zarar kes, TP1, TP2, tekrar bak) kutuyla aynı.
      Rejim etiketi "Rejim (ana trend, 50/200 gün)" diye yazılır: kısa vadeli eğilimle karıştırılmasın.

40. **İsteğin yeniden denetimi: 39'un dokunmadığı ekranlar** (16.12.2026 gece, kullanıcı aynı "trader disiplini" isteğini
    yeniden verdi). Madde 1–5 Özet'te 37/38/39 ile karşılanıyor. Kalan çelişkiler başka ekranlarda; **al/sat kuralı,
    tarayıcının UYGUN/BEKLE/UZAK sonucu, canlı defterler ve ölçümler değişmez; yalnız metin ve daha temkinli gösterim,
    ölçülmedi.**
    - **Tarayıcı metni:** satış tarafına düşen hissede tarayıcı "Kısa vadede yön aşağı" yazıyordu (eğilim yatay olsa da).
      Artık `islem_plani.satis_nedeni` ile aynı cümle. Sonuç (UZAK) değişmez.
    - **VİOP ekranı:** Özet'teki rejim eşiği ve kayıp freni VİOP kısa vade kararına da uygulanır (aynı `karar_dili.karar`
      parametreleri; piyasa ışığı alım kuralı olduğu için VİOP'ta yok). Aynı hisse Özet'te "Uzak Dur (rejim)", VİOP'ta
      "Uygun" çıkmasın.
    - **Bugün ↔ Özet:** tarayıcı bir hisseyi UYGUN sayıp Özet kartı başka durum gösterebiliyor (tarayıcı K1–K4'ü de
      tarar, Özet yalnız kısa vade planını; Özet rejim eşiği uygular). Fark gizlenmez, adıyla yazılır: (a) tarayıcı her
      hissenin rejim kodunu da kaydeder (`rejim`, yalnız bilgi; tarama_ozeti.json'da isteğe bağlı alan, `bugun.denetle`
      denetler); Bugün kartında rejim yükselen değil ve R/Ö < 2 ise "hisse kartında rejim eşiği 1 : 2, orada Uzak Dur"
      notu; (b) Özet kutusunda hisse bugünkü taramanın UYGUN listesindeyse "BIST 50 taraması bugün bu hisseyi {kurulum}
      ile uygun saydı (giriş, zarar kes, TP1, R/Ö)" satırı ve kart farklı durumdaysa nedeni.
    - **Banda gelme olasılığı:** fiyat zaten alım bandının içindeyken "%100" yazıyordu; artık "Fiyat şu an bandın
      içinde." yazar (olasılık hesabı değişmez).
    - Testler `tests/test_trader_disiplini.py` ve `tests/test_bugun.py`.

41. **Seviyelerin tepki gücü: panelin seviyeleri rastgele seviyeden iyi mi?** (`olcum/seviye_tepki_testi.py` →
    `olcum/RAPOR_34_SEVIYE_TEPKI.md`, `olcum/sonuclar/seviye_tepki.json`). **Şartlar ölçümden ve betikten ÖNCE, 17.12.2026'da
    yazıldı; tanımlar kullanıcının isteğinden, eşikler panelden (KUME_ATR 0,25, güçlü bayrağı) alındı, veriye bakılarak
    seçilmedi.** Yeni seviye türü eklenmez, `islem_plani.py` ve hiçbir eşik değişmez; ölçüm betiği panel fonksiyonlarını
    yalnız çağırır. Daha önce ölçülen "destekten alım" kurulumları (RAPOR_24–28) getiriye bakıyordu; bu ölçüm seviyenin
    kendisinin fiyatı döndürüp döndürmediğine bakar (farklı soru).
    - **Veri ve evren:** tarihsel likit-50 (`evren_tarihce.csv`, sira ≤ 50, o yılın listesi, `tarayici_testi.evren_maskesi`),
      bedelsiz/bölünme düzeltilmiş veri (`veri_duzelt.temiz_veri`) + gerçek fiyat çarpanı; 2018-01-01 – verinin son günü.
      Her gün yalnız o güne kadarki veri. Harita o günün gerçek fiyat ölçeğinde kurulur (pencerenin fiyat sütunları ×
      o günün çarpanı; yuvarlak sayılar gerçek fiyatta), sonra düzeltilmiş ölçeğe geri çevrilir.
    - **Harita (panelle aynı):** `islem_plani.ortak_harita(d[:u+1], trend_cizgileri(d[:u+1]), onceki_k, onceki_u)`, v2.1
      (kırılım için önceki 3 günün ilk güçlü desteği, her vade için o günlerin verisiyle). Bölge = haritadaki her bölge
      [alt, ust], türleri ve `guclu` bayrağı panelinki. Ayrı bir oturumda kırılım tanımı değiştirilirse bu ölçüm eski
      (bugünkü) tanımla yapılmış sayılır.
    - **Temas:** harita günü t−1, temas günü t; A = ATR(14)_{t−1}. Fiyatı içeren bölge (alt ≤ C_{t−1} ≤ ust) temas adayı
      değildir. Destek: ust < C_{t−1}; Low_t ≤ ust ise en yakın destekle (en büyük ust) temas. Direnç: alt > C_{t−1};
      High_t ≥ alt ise en yakın dirençle temas. Bir günde her yönde en çok bir temas. Aynı hissede aynı yönde önceki
      temasın sonucu belli olana kadar (sonuç günü ya da t+10) yeni temas sayılmaz. t evrende ve ≥ 2018-01-01; [t, t+10]
      içinde ±%10,5 şüpheli gün varsa ya da veri t+10'a ulaşmıyorsa temas sayılmaz.
    - **Tepki (başarı):** sayım t+1'de başlar, j = t+1 … t+10. Destek: High_j ≥ ust + 1A → tepki; Close_j < alt − 0,5A →
      kırıldı; ilk olan sayılır, aynı gün ikisi de olduysa kırıldı (başarısız). Direnç ters yönde: Low_j ≤ alt − 1A →
      tepki; Close_j > ust + 0,5A → kırıldı. 10 günde hiçbiri → sonuçsuz (başarısız sayılır). Tepki oranı = tepki / temas.
    - **Gruplar (10):** bölgenin kaynak türleri: tepe/dip (`pivot`), haftalık tepe/dip, 50 günlük ort., 200 günlük ort.,
      en çok işlem gören fiyat (`poc`), yuvarlak sayı, kırılan destek (`rol`); güçlü, zayıf (panelin bayrağı); tümü. Bir
      bölge birden çok türe girebilir. Destek ve direnç birlikte değerlendirilir; yönlere ayrı oranlar bilgi.
    - **Sahte seviye (kıyas):** her gerçek temas için (hisse, dönem, yön, uzaklık k = (C_{t−1} − ust)/A destekte,
      (alt − C_{t−1})/A dirençte, genişlik w = (ust − alt)/A) aynı hissede, aynı dönemde, evrende rastgele bir gün v
      (tohum 0, en çok 50 deneme): A_v = ATR_{v−1}; destekte ust' = C_{v−1} − k·A_v, alt' = ust' − w·A_v ve Low_v ≤ ust'
      olmalı (o gün temas olmuş); dirençte simetrik. Temiz pencere ve veri şartı gerçekteki gibi. **Yakınında gerçek seviye
      olan sahte atılır:** v−1 haritasında sahte bölgeyle kesişen ya da ona 0,25 ATR'den yakın bir bölge varsa; atılan
      denemelerin oranı raporlanır. Sahtenin sonucu aynı tepki kuralıyla; sahte, eşleştiği gerçek temasın gruplarını taşır.
      Sahtesi bulunamayan gerçek temasların sayısı raporlanır.
    - **Fark ve aralık:** fark = gerçek tepki oranı − sahte tepki oranı (puan). %90 aralık: temas haftasına göre kümelenmiş
      bootstrap (2000 örnek, tohum 0; sahte, eşleştiği gerçek temasın haftasında); her örnekte iki oran yeniden hesaplanır.
      p = bootstrap farklarından ≤ 0 olanların payı (en az 1/2000). BH (q = 0,10) her dönemde 10 grup üzerinde.
    - **Geçer ancak (her grup için):** geliştirme 2018–2022 VE doğrulama 2023–2024'ün İKİSİNDE de gerçek temas ≥ 300,
      fark ≥ 5 puan, %90 aralığın alt ucu > 0 ve BH anlamlı. 2025 – verinin son günü yalnız bilgi. Hiçbir grup geçmezse
      sonuç "panelin seviyeleri rastgele seviyeden belirgin daha iyi tepki vermiyor" olarak yazılır.
    - **Ek ölçüm (bilgi, şart değil):** (a) **Ulaşma:** her evren günü t−1 haritasında en yakın destek ve direnç (fiyatı
      içeren hariç) için t … t+9 içinde temas olasılığı, uzaklık dilimlerine göre (< 1, 1–2, 2–4, ≥ 4 ATR). (b) **Kırılınca
      sıradaki seviye:** "kırıldı" biten temaslarda, kırılış günü k'dan sonra k+1 … k+10 içinde aynı (t−1) haritasındaki bir
      sonraki bölgeye (destekte bir alttaki bölgenin ust'ü, dirençte bir üstteki bölgenin alt'ı) ulaşma olasılığı;
      sonraki bölge yoksa sayılmaz.
    - **Geçerse / geçmezse:** kullanıcı yalnız rapor istedi; panele yansıtma (ör. seviye listesinde "testte tuttu /
      tutmadı" notu) ayrı onayla yapılır. `motor.karar()`, aylık ilk-5, tarayıcı ve canlı defterler değişmez.
    - **Testler:** `tests/test_seviye_tepki.py`: temas ve tepki kuralı elle kurulmuş örnekte (aynı gün ikisi → başarısız,
      sayım ertesi gün başlar), harita yalnız t−1'e kadarki veriyle (kesilmiş veriyle aynı sonuç).
    - **Sonuç (17.12.2026, RAPOR_34): GEÇMEDİ.** 117 hisse, 2018 – 27.11.2026. Hiçbir grup iki dönemde birden şartı
      geçmedi. Tümü: geliştirme 27.233 temas, tepki %50,2 / sahte %48,8 (fark +1,5 puan, %90 +0,3 … +2,6, BH hayır);
      doğrulama 11.174 temas, %50,1 / %50,5 (−0,4 puan). En iyi tür en çok işlem gören fiyat (+7,9 / +18,3 puan) ama sahte
      sayısı az (86 / 16), aralık sıfırı içeriyor. 2025 – veri sonu (bilgi): güçlü bölge +5,9, yuvarlak sayı +11,5 puan.
      Harita çok yoğun: temas olan sahte denemelerin %99,3'ü yakınında gerçek bölge olduğu için atıldı; 39.501 gerçek
      temasın sahtesi bulunamadı. Ek: en yakın seviye < 1 ATR ise 10 günde ulaşma ~%80 (destek) / ~%89 (direnç);
      kırılınca sıradaki bölgeye ulaşma ~%97 (sıradaki bölge çok yakın olduğu için). Panelde hiçbir tür "tepki bölgesi"
      olarak gösterilmez; hepsi "harita seviyesi".

42. **Kırılımda "destek" tanımı: dirençten dönüş ayrı yazılır** (17.12.2026, kullanıcı BIMAS 16.12.2026 ekranında
    "destek kırıldı" yazısının yanlış olduğunu gösterdi; tanım koddan ÖNCE buraya yazıldı). Sorun:
    `islem_plani.kirilim()` ve `ozet.kirilim_v3()`, bir önceki günün haritasında fiyatı İÇEREN bölgeyi ilk destek
    sayıyor; fiyat bölgeye alttan girip ertesi gün altına kapanınca da "destek kırıldı" diyor. Örnek: bölge
    392,25–394,34; kapanışlar 374, 378, 386, 393,25, 382,75 → fiyat bölgenin üstünde hiç tutunmadı.
    - **Tanım (sabit, ölçülmedi):** kırılım günü t (kapanış < bölge altı, t−1 kapanışı ≥ bölge altı; mevcut kural
      aynen) için t'den ÖNCEKİ son `TUTUNMA_BAKIS` = 10 kapanışa bakılır. Bölge **destek** sayılır ancak ikisi
      birden doğruysa: (a) bu 10 kapanış içinde bölgenin DIŞINDA kalan en yeni kapanış bölgenin **üst kenarının
      üstündedir** (fiyat bölgeye üstten girmiştir); (b) bu 10 kapanıştan en az `TUTUNMA_MIN` = 2 tanesi bölgenin
      üst kenarının üstündedir (fiyat orada tutunmuştur). Biri tutmazsa (bölgenin dışında kapanış yoksa da) olay
      **dirençten dönüş**tür. Örnekte en yeni dış kapanış 386 (altta) ve üstte kapanış yok → dirençten dönüş.
    - **Tek kaynak:** tür `ozet.kirilim_turu()` ile bulunur; `islem_plani` de onu çağırır (iki ekran aynı sonucu
      söyler). Kırılım tuple'ı (alt, üst, kaç gün önce) değişmez; tür ayrı alanda (`kirilim_tur`).
    - **Karar değişmez, yalnız metin:** iki türde de bölge üst kenarının üstünde günlük kapanış olmadan yeni alım
      açılmaz (`alim_serbest = not kir` aynen), bölge listeye direnç olarak girer (aynı "rol" mantığı), "tekrar
      bakılacak yer" aynı. VİOP açığa satış koşulu (`yon aşağı ya da kir`) bu maddede DEĞİŞMEZ (ayrı karar ister).
      Metinler: "Destek kırıldı" yerine "Dirençten dönüş (fiyat X–Y bölgesinin üstünde tutunamadı)"; seviye adı
      "kırılan destek" yerine "dönülen direnç"; "Sahte kırılım senaryosu" yerine "Direnç aşılırsa senaryosu".
    - **Canlı defter:** `islem_plani.SURUM` "v2.1" → "v2.2" (metin ve tür alanı; durum kuralı aynı). İşlem planı
      defterinin eski dosyası (`islem_plani_defteri.csv`, sürüm kolonu yok) DOKUNULMADAN kalır ve v2.1 kaydı sayılır;
      yeni kayıtlar sürüm kolonlu `islem_plani_defteri_surumlu.csv`'ye yazılır. Aynı sembol + gün + vade iki dosyada
      bir kez. Karne iki dosyayı birlikte okur, kayıt sayısını sürüme göre yazar. v3 okumasının canlı defteri yok
      (senaryo defteri v1 okumasını yazar) → orada sürüm değişmez.
    - Testler `tests/test_islem_plani.py` ve `tests/test_grafik_okuma_v3.py` (kullanıcının örneği önce başarısız
      yazıldı).

43. **Analist anlatımı: YouTube analisti akışı, kartla aynı sayılar** (17.12.2026, `islem_plani.analist_anlatimi()`,
    `senaryolar()`, `anlatim_seviyeleri()`, `anlatim_celiskileri()`; yeni sinyal ya da hesap YOK)
    - **Sıra:** ne oldu (1 cümle) > şu an neredeyiz (1 cümle) > her vade için yukarı senaryo > aşağı senaryo > ben neyi
      beklerim > fikir nerede iptal. Toplam en çok 10 cümle. Her senaryoda şart, ilk hedef ve sonraki hedef.
    - **Sayılar kartla aynı:** anlatım ekranda gösterilen kartla kurulur (karar katmanı planı gizlediyse plan yok sayılır).
      Planda iptal = kartın zarar kesi, hedef = TP1 (ve TP2); plansızda şart ve iptal = kartın "tekrar bakılacak yeri"
      (kilit direnç). Diğer hedefler ortak seviye listesindeki sıradaki güçlü bölgeler.
    - **Seviye adları grafikle aynı:** "kilit direnç", "tepki bölgesi" (yalnız RAPOR_34'te testi geçen türde; geçen yok →
      hepsi "harita seviyesi"), "iptal". Grafik etiketleri: KİLİT DİRENÇ, HARİTA SEVİYESİ / TEPKİ BÖLGESİ, İPTAL (eski
      "ZARAR KES" ve "TEKRAR BAK").
    - **Duruma göre cümle:** dirençten dönüş, destek kırılımı, düşüş, sıkışma (`trader.sikisma`), geri çekilme, yükseliş,
      yatay; kart alanlarından seçilir. "Al" denmez, "işlem düşünmem / beklerim" denir.
    - **Çelişki testi:** `anlatim_celiskileri()` kartta olmayan sayıyı, al / açığa sat önerisini, yanlış iptal / hedefi,
      kırılım türüyle ters cümleyi, testi geçmemiş seviyeye "tepki bölgesi" demeyi ve 10 cümleyi aşmayı yakalar
      (`tests/test_islem_plani.py`).
44. **Özet'te seviye bölümü: dört satır, ölçülen ve sahte oran** (17.12.2026, `seviye_ozeti.py`, panelde
    `seviye_bolumu()`; yalnız BIST spot, çünkü RAPOR_34 yalnız BIST likit-50'de ölçüldü)
    - **Satırlar:** (1) tepki bölgesi / harita seviyesi, (2) şu an iyi fiyat mı, (3) kırılırsa sıradaki hedef, (4) fikir
      nerede iptal. Bölge = kısa vade kartının ilk güçlü desteği (anlatımla aynı liste); iptal = bölgenin alt kenarı
      altında günlük kapanış; sıradaki hedef = onun altındaki ilk güçlü destek.
    - **Oranlar:** RAPOR_34'ün aynı temas tablosundan sayım (`olcum/sonuclar/seviye_tepki_panel.json`, `python -m
      olcum.seviye_tepki_testi --panel`; ölçüm yeniden çalışmaz). Gösterilen dönem doğrulama 2023–2024; grup bölgenin
      güçlü / zayıf işareti, yön destek. Satır 1–2: tepki oranı gerçek / sahte; satır 3: kırılınca sıradakine inme
      (sahtede ölçülmedi, öyle yazılır); satır 4: kırılma oranı gerçek / sahte.
    - **Ad:** yalnız RAPOR_34'te geçen tür "tepki bölgesi"; geçen yok → "harita seviyesi · testte geçmedi".
    - **"İyi fiyat" (üçü birden):** fiyat bölgeye en çok 0,5 ATR (içindeyse 0); maliyet sonrası R/Ö ≥ 2, giriş = son
      kapanış, zarar = bölgenin alt kenarı, hedef = kilit direnç, maliyet gidiş-dönüş %0,30 (kazançtan düşülür, riske
      eklenir); BIST100 piyasa ışığı kırmızı değil (bilinmiyorsa şart tutmaz). Yanında: "riski düşük demektir,
      yükselecek demek değildir".
    - **AL sinyali değil:** karar kutusu (`karar_dili`) bu bölümü okumaz; metinde al / sat önerisi yok (testte denetlenir).
    - **Canlı defter:** ayrı dosya `seviye_ozeti_defteri.csv`, sürüm "seviye-v1", 17.12.2026'dan itibaren akşam defteriyle
      her BIST hissesi için günde bir satır. İşlem planı defterine dokunmaz. Bu madde sonuç şartı koymaz; "iyi fiyat"
      günlerinin sonradan ölçülmesi ayrı bir ön kayıt ister.

45. **Kaufman 21 çizgisi bir şey söylüyor mu?** (ön kayıt 21.12.2026, ölçümden önce yazıldı; `olcum/kaufman_testi.py` →
    `olcum/RAPOR_36_KAUFMAN.md`)
    - **Neden:** kullanıcının gönderdiği analist ekranındaki ana çizgi; panelde "Ortalamalar" ve "Analist yorumu"nda zemin diye
      yazılıyor, hiç ölçülmedi. Fikir TUPRS'ın 18–21.12.2026 grafiğine bakarak doğdu. Desteğe dayalı planların kendisi
      yeniden ölçülmez: RAPOR_26, 27, 28, 34 ve `tepki_testi` zaten aynı soruyu ölçtü, geçmedi.
    - **Çizgi:** `gostergeler.kaufman` (21 gün, 0,666 / 0,0645). Başka uzunluk ya da katsayı denenmez.
    - **Olay 1, yukarı (`kaufman_ustu`):** kapanış hem Kaufman 21'in hem SMA 50'nin üstünde, önceki gün ikisinin birden üstünde değildi.
      Kontrol: aynı olay, Kaufman yerine SMA 20.
    - **Olay 2, uyarı (`kaufman_alti`):** kapanış Kaufman 21'in altında, önceki 5 kapanışın hepsi çizginin üstünde ya da üzerindeydi.
      Kontrol: aynı olay, SMA 20 ile.
    - **Ölçüm:** `olcum/evren.BIST` (31 hisse); t kapanışında bilinir, t+1 açılış al, 10. gün kapanış sat, maliyet %0,30; 5 ve 20 gün bilgi içindir.
    - **Geçer ancak:** geliştirme (2018–2023), doğrulama (2024 – 10.12.2025) ve son 12 ayın üçünde de n ≥ 30 / 10 / 10; yukarı olayda
      getiri > taban, XU100'e göre fazla > 0 ve fazla > kontrolün fazlası; uyarıda aynısı ters yönde.
    - **Geçerse:** yorumda "testte tuttu (gözlem)" yazılır. **Geçmezse:** çizgi grafikte ve yorumda kalır, yanına "ölçüldü, tutmadı"
      yazılır. İki durumda da karar kuralı ve AL/SAT değişmez.
    - **Sonuç (21.12.2026): İKİSİ DE GEÇMEDİ** (RAPOR_36). 10 gün, XU100'e göre: üstüne çıkış %−0,11 / %−0,49 / %−1,21; altına iniş
      %+0,28 / %+0,08 / %+0,13 (uyarının tersi). SMA 20 kontrolünden belirgin farkı yok. Ters bulgu kurala çevrilmez.

46. **Analist yorumu planının canlı defteri** (21.12.2026, ilk kayıttan önce yazıldı; `olcum/analist_defteri.py`)
    - **Defter:** `analist_plan_defteri.csv`, sürüm "analist-v1". Her akşam BIST 50'nin her hissesi için bir satır; plan yoksa da
      "plansiz" diye yazılır. Satır silinmez, değiştirilmez. Yalnız o günkü kapanışla aynı güne ait taze veriyle yazılır.
    - **Giriş:** plandaki örnek giriş fiyatına bekleyen alım emri, sonraki 10 işlem günü geçerli. Fiyat o yere inerse girilmiş sayılır
      (açılış daha aşağıdaysa açılıştan); inmezse "girilmedi", zarar kesin altında açılırsa "geçersiz".
    - **Çıkış:** girişten sonra en çok 10 işlem günü (giriş günü dahil); zarar kes mi hedef mi önce. Aynı gün ikisi de değerse zarar kes;
      giriş gününde hedef sayılmaz (sıra bilinemez). Hiçbiri olmazsa 10. gün kapanışı. Masraf `olcum/maliyet`.
    - **Bağımsız sayım:** aynı hissede önceki plan bitmeden verilen yeni planlar deftere yazılır ama karneye katılmaz.
    - **Temettü / bedelsiz:** seviyeler plan gününün kapanışı ile düzeltilmiş kapanışın oranıyla ölçeklenir.
    - **Karar:** en az 30 bağımsız sonuç VE en az 8 ayrı giriş haftası olmadan "karar verilmez". O zaman geçer ancak: ortalama R > 0 ve
      aynı günlerde XU100'e göre ortalama fark > 0. Tutmazsa "avantaj yok" yazılır. Kural değişirse sürüm değişir, eski kayıt kalır.
    - Karar kuralı ve AL/SAT değişmez.

47. **KURUM motoru: sıfırdan, tek karar** (ön kayıt 21.12.2026 gece, ölçümden önce; kod `kurum/teknik.py`, `kurum/karar.py`; betik
    `olcum/kurum_testi.py` → `RAPOR_39_KURUM.md`). Kullanıcı isteği: tek motor, 30 saniyelik senaryolu yorum. Dört ayrı soru ölçülür.
    - **Yeni bilgi:** Yahoo'nun bilanço takvimi (gerçek açıklanma zamanı, beklenen ve gerçekleşen hisse başı kâr). "Geçmiş bilanço yok"
      kabulü bunun için geçerli değil; bu veriyle hiçbir şey ölçülmedi. Kapsam sınırlı: yalnız analist takip eden hisseler.
      Beklentinin açıklamadan önceki değer olduğu Yahoo'nun beyanıdır, doğrulanamaz.
    - **Ortak:** `veri_duzelt` ile düzeltilmiş fiyat, giriş t+1 açılış, `olcum/maliyet`, şüpheli pencere atılır, XU100'e göre fark. Dönemler:
      geliştirme 2018–2023, doğrulama 2024 – 10.12.2025, son 12 ay. Aralık: %90, haftaya (portföyde aya) göre kümelenmiş.
    - **T1 bilanço sürprizi (olay):** açıklamadan sonra kapanan ilk gün t. İyi: sürpriz > 0 VE o gün XU100'e göre getiri > 0. Kötü: ikisi de < 0.
      Vade 60 işlem günü (literatürdeki süre), 20 gün bilgi. Kontrol: bütün açıklamalar. **Geçer ancak** iyi olay üç dönemin üçünde de
      (n ≥ 30) XU100'e göre > 0 ve kontrolden yüksekse; kötü olay üçünde de < 0 ve kontrolden düşükse. Ayrı ayrı karar verilir.
    - **T2 üç sütunlu puan (aylık portföy):** Güç = `siralama.py` beş işaret (değişmedi). Kazanç = son 100 günde açıklanan sürpriz % (±100'e
      kırpılır) ile hisse başı kârın bir yıl öncesine göre değişiminin, (yeni−eski)/(|yeni|+|eski|), yüzdelik ortalaması. Değer = son dört
      çeyrek kâr / fiyat. Evren: o ayın likit-100'ünden kazanç verisi olanlar. Eşit ağırlık; en iyi beşte bir, aylık. Kontrol: yalnız Güç.
      **Geçer ancak** maliyet sonrası aylık fark üç dönemde de hem XU100'e hem evren ortalamasına karşı > 0 ise ve bütün süre
      ortalaması yalnız Güç'ten yüksekse. Geçmezse kararda yalnız Güç kullanılır, kazanç ve değer yorumda bilgi olur.
    - **T3 kararın kendisi (günlük):** likit-50 (o ayın), `karar.karar`. AL: t+1 açılış, yarısı hedef 1, yarısı hedef 2, ortak stop, en çok 20 gün;
      aynı gün ikisi de değerse stop. Kontrol: aynı hisse ve dönemden 10 rastgele gün, aynı ATR uzaklıkları. **Geçer ancak** üç dönemde de
      n ≥ 30, ortalama R > 0 ve kontrolden ≥ 0,10 R iyi ise. UZAK DUR: haftada bir gün, 20 gün sonraki getiri üç dönemde de
      XU100'ün ve evren ortalamasının altındaysa geçer.
    - **T4 senaryo olasılığı:** haftada bir gün; 20 gün içinde önce üst seviyeye mi alt seviyeye mi değer, yoksa ikisi de değmez mi. Tahmin
      yalnız uzaklıklardan (ATR) kurulan tablo, yalnız geliştirmede öğrenilir. **Geçer ancak** doğrulama ve son 12 ayda Brier puanı sabit
      orandan iyi ve tahmin ile gerçekleşen arasındaki ortalama sapma ≤ 5 puan ise. Bu yön üstünlüğü değil, doğru yazılmış ihtimal demektir.
    - **T5 seviye olasılığı** (ek ön kayıt, 21.12.2026 gece; T1–T4 dahil henüz hiçbir sonuç görülmeden yazıldı). Kullanıcı isteği: bütün
      destek ve dirençler, güçlü mü zayıf mı, olasılığıyla. RAPOR_38 "güçlü seviye rastgeleden iyi mi" diye sordu, tutmadı; bu ayrı bir
      soru: yazılan yüzde doğru mu. Haftada bir gün, puanı ≥ 0,75 olan bölgeler, her yanda en yakın 5. Güç: ≥ 3 güçlü, ≥ 1,5 orta, altı zayıf.
      (a) **Değme:** 20 gün içinde bölgenin yakın kenarına değer mi; tahmin yalnız uzaklıktan (ATR, dokuz kutu, yön ayrı).
      (b) **Dönme:** değdikten sonraki 10 gün içinde (değdiği gün dahil) önce hangisi: kapanış bölgenin öte kenarını 0,25 ATR aşar (kırıldı)
      ya da yakın kenardan 1 ATR geri döner (döndü); hiçbiri olmazsa kararsız. Tahmin yalnız güç sınıfı ve yönden.
      İki tablo da yalnız geliştirmede öğrenilir. **Geçer ancak** doğrulama ve son 12 ayın ikisinde de ortalama sapma ≤ 5 puan ise (ayrı ayrı).
      Güçlünün zayıftan daha çok döndüğü ancak fark üç dönemde de aynı yöndeyse ve en az 3 puansa söylenir; yoksa ekranda "güç,
      tutma ihtimalini artırmadı" diye yazılır.
    - **T6 beklenen fiyat bandı** (ek ön kayıt, sonuç görülmeden): bugünkü fiyat × exp(±k·σ·√h); σ = son 60 günün üstel ağırlıklı (yarı ömür 20)
      günlük oynaklığı, h = 5 ve 20 gün, k = 1. Beklenen: kapanışın %68'i bandın içinde. **Geçer ancak** doğrulama ve son 12 ayın ikisinde de
      gerçek pay %63–%73 arasındaysa (h ayrı ayrı). Yön söylemez, "olağan hareket alanı" demektir. RAPOR_31'deki 5 günlük ham aralık başka bir
      modeldi ve son sınavda tutmamıştı.
    - **Geçerse / geçmezse:** T3 geçmezse AL "kural sınavı geçmedi" notuyla ve gözlem olarak yazılır. T4 geçmezse yorumda yüzde yazılmaz.
      Eşikler sonuçtan sonra değiştirilmez. Eski `motor.karar()` ve `analiz_motoru.karar` değişmez; uygulamaya eklemek kullanıcı onayı ister.
    - Son 12 ay ve doğrulama önceki ölçümlerde defalarca kullanıldı: geçen sonuç bile ancak canlı defterle doğrulanmış sayılır.
    - **Sonuç (22.12.2026, `olcum/RAPOR_39_KURUM.md`):** T1 GEÇMEDİ (veri yetersiz) · T2 GEÇMEDİ (üç sütun yalnız güçten kötü; doğrulama ve
      son sınav ölçülemedi) · **T3 AL GEÇMEDİ** (R −0,05 / −0,04 / −0,29; kontrol +0,03 / +0,08 / −0,01), UZAK DUR GEÇTİ (%−1,17 / %−1,52 /
      %−2,40; fark küçük) · T4 GEÇTİ (sapma 2,1 / 4,6 puan) · T5a değme GEÇMEDİ (1,9 / 5,7), T5b dönme GEÇTİ (3,2 / 2,8), güçlü seviye
      zayıftan belirgin iyi değil (+2,2 / +4,3 / +2,7 puan) · T6 GEÇTİ (5 gün %71,0 / %67,0; 20 gün %67,8 / %63,4).
      Ekranda AL yerine GÖZLEM yazar. Eşikler sonuçtan sonra değiştirilmedi. T2'deki "ayda en az 20 hisse" eşiği ön kayıtta yoktu.

48. **KURUM motorunun canlı defteri** (22.12.2026, ilk kayıttan önce yazıldı; `olcum/kurum_defteri.py`)
    - **Defter:** `kurum_defteri.csv`, sürüm "kurum-v1". Her akşam BIST 50'nin her hissesi için bir satır: etiket, fiyat, varsa çalışan planın
      stop ve hedefleri, 20 günlük olağan hareket alanı. Yalnız o akşam indirilen taze veriyle; satır silinmez, değiştirilmez.
    - **GÖZLEM (alım kuralı):** ertesi açılışta giriş, yarısı hedef 1, yarısı hedef 2, ortak stop, en çok 20 gün; aynı gün ikisi de değerse
      stop; masraf dahil (madde 47 T3 ile aynı kod). Aynı hissede önceki işlem bitmeden gelen yeni kayıt sayılmaz.
    - **UZAK DUR:** hisse başına haftanın ilk kaydı; 20 işlem günü sonraki getiri eksi aynı günlerde XU100 ve eksi o haftanın bütün kayıtlarının ortalaması.
    - **Olağan alan:** 20 işlem günü sonraki kapanış alanın içinde mi (haftanın ilk kaydı).
    - **Karar:** en az 30 sonuç VE en az 8 ayrı hafta olmadan "karar verilmez". Sonra: GÖZLEM geçer ancak ortalama R > 0 ve XU100'e göre
      fark > 0; UZAK DUR geçer ancak iki fark da < 0; alan geçer ancak pay %63–%73. Kural değişirse sürüm değişir, eski kayıt kalır.
    - GÖZLEM canlıda geçse bile ekranda AL yazması kullanıcı onayı ister. Karar kuralı değişmez.

49. **KURUM: tarihsel benzerlik (T7) ve iki tarif** (ön kayıt 22.12.2026, sonuç görülmeden; `olcum/kurum_ek.py` → RAPOR_39'a ek). Şartnamenin
    6. ve 12. bölümünde kalan eksikler.
    - **T7 benzer günler:** her likit-50 hissesinde haftada bir gün. Yedi ölçü: 200 günlük ortalamadan uzaklık, 20 günlük ortalamadan ATR uzaklığı, RSI,
      ATR yüzdesi, 60 günde endekse göre fark, hacim oranı (log), 60 günlük aralıktaki yer. Geliştirme döneminin ortalama ve sapmasıyla ölçeklenir.
      En yakın 200 geliştirme günü bulunur; ihtimal = bu günlerin kaçında hisse sonraki 20 günde endeksi geçti.
    - **T7 geçer ancak:** doğrulama ve son sınavın ikisinde de Brier, geliştirmenin sabit oranından küçük VE on kutulu ortalama sapma ≤ 5 puan. Geçmezse
      ekranda benzer gün yüzdesi YAZILMAZ. k ve ölçüler oynatılmaz.
    - **Yalnız tarif (geçme şartı yok, motora ayar alınmaz):** aynı AL kuralı haftalık mumlarla; aynı kural en çok 10 ve 40 gün tutularak; yıl yıl R (ileri yürüyen bakış).
    - **Sonuç (22.12.2026): T7 GEÇMEDİ.** Brier 0,2461 / 0,2475, sabit oran 0,2441 / 0,2442; sapma 3,3 / 5,4 puan. Ekranda benzer gün yüzdesi yok.
      Tarifler AL kuralını düzeltmedi; kural 9 yılın 3'ünde kontrolden iyi. Ayar alınmadı.


50. **KURUM seviye motoru v2** (ön kayıt 22.12.2026, sonuç görülmeden; `kurum/teknik.py` SURUM=2, `olcum/kurum_v2.py`). Çıkış yeri: kullanıcı TUPRS'ta 350
    civarındaki ara direncin görülmediğini söyledi; yani fikir tek bir güncel grafikten doğdu, bu yüzden bütün evrende sınanır.
    - **Değişen:** (1) iki yanında 2 mum olan ara dönüşler, büyük dönüşün yarı ağırlığıyla sayılır; (2) son 120 günün yaklaşık hacim profilinden en yoğun
      fiyat (1,0) ve yığılma tepeleri (0,75) sayılır; (3) iki bölge arası en az boşluk 0,75 yerine 0,35 ATR.
    - **Eşikler sonuca bakılmadan seçildi:** geliştirmede günlük orta ve güçlü bölge sayısı v1 ile aynı kalacak biçimde orta 2,3, güçlü 4,1; gösterilen
      zayıf bölge eşiği 0,75 (sayı 1,5 katına çıkar).
    - **T8a** dönme/kırma payı: geliştirmede öğrenilen tablo, doğrulama ve son sınavda ortalama sapma ≤ 5 puan. Geçmezse ekranda yüzde yazılmaz.
    - **T8b** güçlü bölge zayıftan her üç dönemde en az 3 puan daha çok döner. Geçmezse "güçlü yazması tutacağı anlamına gelmez" notu kalır.
    - **T8c** sahte seviye: aynı hissenin aynı dönemdeki başka bir gününün bölge uzaklıkları bugüne konur. Gerçek bölge her üç dönemde sahteden en az 2 puan
      daha çok döner. Geçmezse "seviyeler rastgele yerden iyi değil" açıkça yazılır.
    - **T8d** AL kuralı ve UZAK DUR: madde 47 T3 şartları aynen. AL geçse bile canlı defter ve kullanıcı onayı olmadan ekranda AL yazmaz. T4 şartı aynen.
    - **Ekran:** v2 harita olarak her durumda gösterilir (kullanıcı isteği); yukarıdaki sonuçlar yanında yazılır. Canlı defterin sürümü "kurum-v2" olur
      (v1 ile hiç satır yazılmadı). Ağırlık ve eşik oynatılmaz.
    - **Sonuç (22.12.2026):** T8a GEÇTİ (sapma 3,0 / 2,7 puan). T8b GEÇMEDİ (fark 1,6 / 1,9 / 1,4 puan). **T8c GEÇMEDİ:** dönme payı gerçek %36,7 / 37,5 / 36,1,
      sahte %36,7 / 38,2 / 36,0; v1'de de aynı (%35,9 / 36,5 / 35,1; sahte %35,9 / 36,8 / 34,9). Yani seviyeler rastgele yerden iyi değil. T8d: AL GEÇMEDİ
      (R −0,04 / −0,05 / −0,34; kontrol +0,10 / +0,07 / +0,15), UZAK DUR GEÇTİ (değişmedi). T4 GEÇTİ. Yüzdeler grafikten kalktı, tabloda açıklamasıyla durur.

51. **Hangi seviye kaynağı gerçekten tutuyor (T9)** (ön kayıt 22.12.2026, sonuç görülmeden; `olcum/kaynak_testi.py` → RAPOR_41). Soru kullanıcıdan: "seviyeleri
    daha doğru tespit etmek" ve "Kaufman çok önemli mi". RAPOR_40'ta seviyelerin TOPLAMI rastgeleden iyi çıkmadı; burada kaynaklar tek tek sınanır.
    - **19 kaynak:** 20, 50, 100, 200 günlük ortalama, Kaufman 21, Bollinger üst, Bollinger alt, büyük dönüş (5 mum), ara dönüş (2 mum), haftalık dönüş, en çok
      işlem gören fiyat, hacim yığılması, bir yılın zirvesi/dibi, trend çizgisi, son günün en yüksek/düşüğü, geçen haftanın en yüksek/düşüğü, geçen ayın en
      yüksek/düşüğü, yuvarlak sayı (gerçek fiyatta), 60 günlük salınımın %38,2 / %50 / %61,8 geri alması.
    - **Olay:** haftada bir gün, likit-50; her kaynağın fiyatın üstünde ve altında en yakın seviyesi, 0,25–3 ATR uzakta. 20 günde değerse sonraki 10 günde
      en az 1 ATR dönmesi "döndü", 0,25 ATR ötede kapanması "kırıldı" (RAPOR_40 ile aynı kural).
    - **Sahte kıyas:** aynı kaynağın, aynı hissenin aynı dönemdeki başka bir günündeki uzaklığı.
    - **Bir kaynak geçer ancak:** üç dönemin hepsinde n ≥ 300 ve dönme payı sahteden en az 2 puan yüksekse. 19 kaynak sınandığı için tek dönemde iyi çıkan sayılmaz.
    - **Sonra:** geçen kaynak varsa seviye motorunda ağırlığı artırılmak üzere yeni bir ön kayıt (v3) yazılır; geçmeyenler haritada kalır, "tutar" denmez.
      Hiçbiri geçmezse seviye motoru artık değiştirilmez.
    - **Sonuç (22.12.2026): 0 / 19 GEÇTİ.** Kaufman +0,4 / −1,0 / −2,2 puan. Seviye ağırlıkları sabitlendi. Yalnız haritaya, bir yıllık pencerede yer kalmadığında
      bir yıldan eski haftalık dönüşler ara seviye olarak eklendi (puanı ve planı etkilemez).


52. **Yorum cümleleri tutuyor mu (T10)** (ön kayıt 22.12.2026, sonuç görülmeden; `olcum/yorum_testi.py` → RAPOR_42). Seviye ağırlıkları değişmez (madde 51).
    - **T10a "X üstünde hacimli kapanış gelirse Y gündeme gelir":** haftada bir gün, likit-50, orta/güçlü bölgelerden kurulan kırılım planı. 20 günde eşik üstünde
      kapanış + 1,2 kat hacim gelirse, sonraki 20 günde hedef 1, iptal fiyatı altında kapanıştan önce görüldü mü. **T10b "X altında kapanırsa Y'ye yer açılır":** aynısı
      ters yönde; iptal, bölgenin üst kenarının üstünde kapanış. **Kontrol:** aynı hisse ve dönemden rastgele gün, kapanışa göre aynı ATR uzaklıkları.
      Cümle geçer ancak: üç dönemde de n ≥ 100 ve gerçek pay kontrolden en az 3 puan yüksekse. Geçmezse yorum "olur" demez, "bakılacak yer" der.
    - **T10a'ya ek tarif:** hacim şartı olmadan aynı pay (hacmin eklediği şey). Geçme şartı değildir.
    - **T10c yorumdaki sözler:** ana yön, kısa yön, momentum, hacim, endekse göre güç ve yapı (tepe/dip) ailelerinin "alıcıdan yana" (≥ 0,25) ve "satıcıdan yana" (≤ −0,25) dediği
      günlerin sonraki 20 günlük endekse göre getirisi. Söz geçer ancak: fark üç dönemde de en az +0,5 puansa. Geçmeyen söz yalnız tarif olarak kalır, "bu yüzden yükselir" diye
      bağlanmaz.
    - **BOS / CHoCH:** RAPOR_6'da ölçüldü ve kanıtlanmadı; yeniden ölçülmez. Teknik uyum puanından çıkarılır, çizim katmanı ve açıklaması kalır.
    - **Sonuç (22.12.2026):** T10a GEÇMEDİ (fark +2,0 / +2,8 / +8,5; şart 3), T10b GEÇMEDİ (+3,6 / −1,4 / −0,6). T10c: ana yön (+1,57 / +0,71 / +2,48), kısa yön (+1,13 / +1,13 / +4,00) ve
      momentum (+0,72 / +1,18 / +2,25) GEÇTİ; hacim, endekse göre güç ve tepe/dip sözü GEÇMEDİ. Yorum dili buna göre değişti. Karar kuralı aynı.


53. **KURUM sözleri ABD hisselerinde de tutuyor mu (T11)** (ön kayıt 22.12.2026, sonuç görülmeden; `olcum/kurum_abd_testi.py` → RAPOR_43). Teknik ekranı ABD'de açıldı
    ama kurallar yalnız BIST'te sınanmıştı.
    - **Evren:** önbellekteki büyük ABD hisseleri (fonlar hariç; bugünün listesi, hayatta kalma yanlılığı vardır). Kıyas S&P 500. Dönemler BIST ile aynı. Haftada bir gün.
    - **UZAK DUR (ana yön aşağı):** sonraki 20 günde S&P 500'e göre ortalama getiri üç dönemde de hem 0'dan hem bütün hisselerin ortalamasından küçükse geçer.
      Göreli güç sıralaması ABD'de hesaplanmadığı için yalnız ana yön kullanılır.
    - **Yön sözleri** (ana, kısa, momentum, hacim, göreli güç, yapı): "alıcıdan yana" eksi "satıcıdan yana" farkı üç dönemde de en az +0,5 puansa geçer (T10c ile aynı).
    - **Sonra:** geçen söz ABD ekranında "burada da tuttu" diye yazılır; geçmeyen için "burada tutmadı" yazılır. AL hiçbir durumda yazılmaz. Etiket UZAK DUR ancak
      bu sınav geçerse kullanılır. Eşik ve ağırlık değişmez.
    - **Sonuç (22.12.2026): HİÇBİRİ GEÇMEDİ** (101 hisse). UZAK DUR +0,09 / −0,56 / +0,47 (bütün hisseler −0,02 / −0,29 / +0,06). ABD ekranında "sınandı, tutmadı" yazılır, etiket GÖZLEM kalır.


54. **Yakın geri çekilme planı (T12)** (ön kayıt 22.12.2026, sonuç görülmeden; `olcum/yakin_cekilme_testi.py` → RAPOR_44). Kullanıcı isteği: "bu planlamayı hallet".
    Neden: TUPRS 351 iken motorun geri çekilme planı 320,25'te (%9 aşağıda); arada 336,25–343 ara desteği var ama plan yalnız orta ve güçlü bölgeye kuruluyor.
    Ölçülmüş olan (RAPOR_39/40) orta ve güçlü bölgelerdi; ara (zayıf) bölgeye kurulan plan ölçülmedi.
    - **Plan (t−1 kapanışında, `teknik.yakin_cekilme`):** fiyatın 0,5–2 ATR altındaki ilk destek bölgesi; bölge ara sınıftaysa (orta/güçlüyse asıl plan zaten oradadır) ve fiyatla
      arasında orta/güçlü bölge yoksa. Giriş bölgenin üstü, stop asıl planla aynı formül (alt − 0,4 ATR, girişten 1–2 ATR), hedefler yalnız orta/güçlü dirençler, aynı sınırlarla.
      Yoldaki ara dirençler hedef sayılmaz, metinde yazılır.
    - **Tetik (t günü):** gün içi en düşük ≤ giriş < kapanış ve kapanış > açılış. **Kapı** AL kuralıyla aynı: ana yön yukarı, güç ≥ 67, aşırı uzama yok, RSI < 75, kazanç/risk ≥ 1,5.
    - **İşlem:** ertesi açılış, yarısı ilk yarısı ikinci hedefte, stop, en çok 20 gün, masraf dahil. Evren, dönemler ve kontrol (aynı hisse ve dönemden rastgele gün, aynı uzaklıklar) T3 ile aynı.
    - **Geçer ancak** üç dönemde de n ≥ 30, ortalama R > 0 ve kontrolden en az 0,10 R iyiyse (T3 ile aynı şart). n yetmezse "karar verilemez".
      Güç kapısı olmadan sonuç yalnız tarif için yazılır, şarta girmez.
    - **Sonra:** plan her durumda ekranda **gözlem** kartı olur, geçmiş sonucu kartta yazar. Karar kuralı (`karar.karar`), canlı defter ve asıl planlar DEĞİŞMEZ; geçse bile AL yazmaz.
      Uzaklık, stop ve hedef sınırları sonuçtan sonra oynatılmaz.
    - **Sonuç T12 (22.12.2026): KARAR VERİLEMEZ.** İşlem 11 / 5 / 2, ortalama R −0,15 / −0,53 / −1,03 (kontrol +0,26 / −0,15 / +0,47). Yön eksi.
    - **T12b (ikinci ve SON deneme; ön kayıt, sonucu görülmeden).** İlk tanımda kusur: plan yalnız ertesi gün geçerliydi; fiyat desteğe günler içinde yaklaşınca uzaklık 0,5 ATR'nin
      altına inip plan kayboluyordu. Kusur işlem sayısından anlaşıldı; T12'nin eksi sonucu biliniyor. Değişen TEK şey: plan kurulduğu günün fiyatlarıyla **10 işlem günü** geçerli kalır
      (projedeki seviye ölçümlerinin penceresi). O sürede kapanış stopun altına inerse ya da ilk hedef görülürse iptal. Değdiği gün kırmızı kapanırsa beklemek sürer. Aynı gün birden çok
      plan varsa en son kurulan. Tetik, kapı, stop, hedef, evren, kontrol ve **geçme şartı T12 ile aynı**. Bundan sonra üçüncü tanım denenmez.
    - **Sonuç T12b (22.12.2026): GEÇMEDİ** (RAPOR_44). İşlem 227 / 66 / 43; ortalama R −0,005 / +0,20 / +0,19; kontrol +0,06 / +0,15 / +0,13. Plan ekranda yalnız gözlem.


55. **Yeni taban, henüz onaylanmadı (T13)** (ön kayıt 22.12.2026, sonuç görülmeden; `olcum/yeni_taban_testi.py` → RAPOR_45). Kullanıcı onayı: "evet yeni tabanı ekle".
    Neden: elle çizimle kıyasta motor son 1–2 haftada oluşan tabanı görmedi (TCELL 79–80, EREGL 29,40–29,90); tepe/dip onayı beklediği için geç kalıyor.
    - **Tanım (`teknik.yeni_taban`, yalnız kapanmış mumlar):** son n günün (n = 10'dan 4'e, ilk uyan) en düşüğü A; en düşüğü A ile A + 0,5 ATR arasında kalan en az 4 gün var; bölge A ile bu günlerin
      en yüksek dibi arası; fiyat bölgenin üstünde. Haritadaki bir desteğe 0,25 ATR'den yakınsa yazılmaz (zaten var). Sayılar TCELL ve EREGL örneğine bakılarak kuruldu; bu üç hissenin 2026 Aralık günleri kanıt sayılmaz.
    - **Ölçüm:** T8c ile aynı: değince 10 gün içinde döndü (≥ 1 ATR) mü, kırıldı mı; kontrol = aynı hisse ve dönemden rastgele günde aynı uzaklık ve genişlikte bant. Beş günde bir, BIST likit 50.
    - **Tuttu denir ancak** üç dönemde de n ≥ 30 ve dönme payı kontrolden en az 2 puan yüksekse.
    - **Sonra:** sonuç ne olursa olsun yalnız grafikte kesikli kutu ve yorumda "yeni taban, henüz onaylanmadı" olarak görünür. Karar, planlar, stop, hedef, güç puanı ve canlı defter DEĞİŞMEZ. Tanım sonuçtan sonra oynatılmaz.
    - **Sonuç T13 (22.12.2026): TUTMADI** (RAPOR_45). Döndü %43,4 / %28,4 / %38,0; rastgele bant %38,7 / %41,2 / %35,0. Yalnız "onaylanmadı" notuyla gösterim.


56. **Zayıf direnci kazanç/risk oranına katmak (T14)** (ön kayıt 22.12.2026, sonuç görülmeden; `olcum/plan_deneme_testi.py` → RAPOR_46). Kullanıcı isteği: "hepsini yap, tutarsız hiçbir şeyi ekleme".
    Neden: TUPRS 22.12.2026'da plan 355–356 ara direncini orana katmıyor (oran 2,1); eski motor katıyor (0,8). Bugünkü kuralın sonucu biliniyor (RAPOR_40: R −0,04 / −0,05 / −0,34).
    - **Değişen TEK şey:** hedefler yalnız orta ve güçlü dirençlerden değil, haritadaki BÜTÜN dirençlerden (ara dahil, `ESIK[0]`) seçilir; `_hedefler` formülü, giriş, stop, tetik ve kapılar (ana yön yukarı, güç ≥ 67,
      uzama ≤ 2,5 ATR, RSI < 75, oran ≥ 1,5) aynıdır. Oran yeni hedeflerle hesaplanır, yani bazı planlar elenir.
    - **İşlem, evren, dönem, masraf, kontrol:** T3 ile aynı (`kurum_testi.sim`; BIST ayın likit 50'si; ertesi açılış; yarısı ilk, yarısı ikinci hedef; 20 gün; aynı hisse ve dönemden rastgele gün).
    - **Plan değişir ancak** üç dönemde de n ≥ 30, ortalama R bugünkü kuraldan en az 0,05 yüksek ve kontrolden düşük değilse. n yetmezse "karar verilemez" ve plan değişmez.
    - **Ekranda AL yazar ancak** T3 şartı (üç dönemde n ≥ 30, R > 0, kontrolden en az 0,10 iyi) sağlanırsa.
    - **Geçmezse:** plan ve oran aynen kalır; ara direnç bugünkü gibi yalnız metinde söylenir.
    - **Sonuç T14 (22.12.2026): KARAR VERİLEMEZ, plan değişmedi** (RAPOR_46). İşlem 105 / 35 / 24; R +0,03 / +0,39 / −0,29, kontrol +0,10 / −0,00 / −0,11. Geliştirmede kontrolden kötü, son yılda eksi: sayı yetseydi de geçmezdi.

57. **Stopu bölgenin dışına almak (T15)** (ön kayıt 22.12.2026, sonuç görülmeden; aynı betik → RAPOR_46). Neden: önceki sayımda 188 planın 77'sinde stop bir bölgenin içindeydi.
    - **Değişen TEK şey:** bugünkü formülün stopu girişin altındaki herhangi bir bölgenin (ara dahil, destek ya da direnç, dünkü harita) içindeyse stop o bölgenin alt kenarının 0,25 ATR altına iner (0,25: projede "bölge kırıldı"
      sayılma payı). Yeni yer de bir bölgenin içindeyse bir kez daha uygulanır. Giriş–stop uzaklığı 3 ATR'yi aşarsa plan yok sayılır. Hedefler aynı; oran ≥ 1,5 yeni stopla aranır.
    - İşlem, evren, kontrol ve **geçme şartları T14 ile aynı**. Yalnız stopu değişen işlemlerin eski ve yeni sonucu tarif için ayrıca yazılır, şarta girmez.
    - T14 ve T15 ayrı ayrı sınanır; birleşimi ve başka uzaklık değerleri DENENMEZ. Bu alım kuralının geçmiş veride son denemesidir: aynı dönemler defalarca kullanıldı, bundan sonrası canlı defterin işidir.
    - **Sonuç T15 (22.12.2026): GEÇMEDİ** (RAPOR_46). İşlem 308 / 90 / 61; R −0,06 / −0,06 / −0,35, bugünkü kural −0,04 / −0,05 / −0,34. Stop yeri değişmedi.

58. **KURUM okumaları kriptoda tutuyor mu (T16)** (ön kayıt 22.12.2026, sonuç görülmeden; `olcum/kurum_kripto_testi.py` → RAPOR_47). Kripto Teknik ekranına bugün bağlandı; kurallar orada sınanmadı.
    - **Evren (sabit):** 2018 başının büyük coinleri: BTC ETH XRP BCH ADA LTC XEM XLM IOTA DASH NEO XMR TRX EOS ETC QTUM BTG LSK ICX XVG BNB STEEM ZEC SC OMG WAVES DOGE DCR ZRX BAT; panelde olduğu için SOL LINK AVAX.
      Liste hafızadan yazıldı, Yahoo'da 500 günden kısa ya da fiyatı yuvarlanmış (60 günde 30'dan az farklı kapanış) olan günler ve coinler çıkar. Son üçü sonradan büyüyenlerdir: hayatta kalma yanlılığı var.
    - **(a) UZAK DUR** (ana yön aşağı): 5 günde bir, ertesi mumun açılışından 20 gün sonraki kapanışa, masraf sonrası; kıyas aynı günlerde evrenin eşit ağırlıklı ortalaması (en az 8 coin).
      **Tuttu ancak** üç dönemde de fazla getiri < 0 ve bütün günlerin ortalamasından düşükse; her dönemde n ≥ 100.
    - **(b) Yön sözleri** (ana yön, kısa yön, momentum): "yukarı" eksi "aşağı" farkı üç dönemde de en az 0,50 puansa tuttu (RAPOR_42 ve 43 ile aynı şart).
    - **(c) Alım planı:** aynı tetik ve kapılar, göreli güç kapısı olmadan (kriptoda güç puanı yok). **Tuttu ancak** T3 şartıyla.
    - Dönemler BIST ile aynı takvimde. Mum gün sonu 00:00 UTC, hafta pazar.
    - **Sonra:** sonuç kripto ekranında açıkça yazar. (a) tutarsa kriptoda etiket UZAK DUR olabilir; (c) ne çıkarsa çıksın kripto AL yazmaz, canlı kayıt olmadan. Tutmayan "sınandı, tutmadı" diye yazılır. Eşikler oynatılmaz.
    - **Sonuç T16 (22.12.2026): HİÇBİRİ TUTMADI** (RAPOR_47). UZAK DUR +0,11 / −1,07 / +0,14 puan; alım R +0,12 / −0,14 / +0,05, işlem 407 / 192 / 20. Kripto GÖZLEM kalır.


59. **Erken uyarı: ana yön henüz yukarıyken bozulma (T17)** (ön kayıt 25.12.2026, sonuç görülmeden; `olcum/erken_uyari_testi.py` → RAPOR_50). Kullanıcı isteği: "geliştirilmesi gereken yerleri planla, bul ve düzelt".
    Neden: Bitcoin 2026 sonbaharında kısa yön 22 Ekim'de (81.312) aşağı döndü, UZAK DUR 4 Aralık'ta (45.358) geldi; kıyaslanan başka bir göstergenin ATR iz çizgisi 5 Kasım'da dönmüştü. T10c kısa yönü BÜTÜN günlerde
    sınadı; ana yön yukarıyken ayrıca hiç bakılmadı. Fikir tek bir Bitcoin örneğinden doğdu; o örnek kanıt sayılmaz ve bu ölçümde yoktur.
    - **Evren ve ölçü T10c ile aynı:** BIST ayın likit 50'si, 5 günde bir, ertesi açılıştan 20. günün kapanışına, masraf sonrası, XU100'e göre fazla getiri. Yalnız ana yönün yukarı (1) olduğu günler alınır.
    - **E1:** kısa yön aşağı (`teknik.yon`: fiyat 20 günlük, Kaufman ve 50 günlük ortalamanın altında). Kontrol: kısa yön aşağı değil.
    - **E2:** ATR iz çizgisi (Supertrend; yaygın varsayılanı 10 gün ve 3 kat, başka değer denenmez) aşağıda. Kontrol: çizgi yukarıda.
    - **Geçti denir ancak** üç dönemde de uyarı günü n ≥ 100, uyarı günlerinin fazla getirisi < 0 ve kontrolden en az 0,50 puan düşükse. Haftaya göre kümelenmiş %90 aralık yazılır; farkın aralığı sıfırı içeriyorsa "zayıf geçti" denir.
    - **Tarif (şarta girmez):** uyarının ilk günlerinden kaçının ardından 60 günde ana yön aşağı döndü (kalanı boş alarm); dönenlerde kaç gün ve yüzde kaç daha yukarıda uyarmış oldu.
    - **Geçerse:** yalnız BIST'te, ana yön yukarıyken "erken uyarı" cümlesi çıkar. Karar, etiket, plan, stop ve hedef DEĞİŞMEZ; UZAK DUR kuralı aynı kalır.
    - **Geçmezse:** ekrana uyarı eklenmez; "sınandı, tutmadı" satırı güven tablosuna yazılır. ABD ve kriptoda kısa yön zaten tutmadı (T11, T16); sonuç ne olursa olsun oraya taşınmaz.
    - **Sonuç T17 (25.12.2026): E1 GEÇTİ, E2 ZAYIF GEÇTİ** (RAPOR_50). E1 uyarı −1,01 / −1,47 / −3,14, fark −1,32 / −1,54 / −2,24 puan; ana yön uyarıların yalnız %22 / %38 / %36 kadarında 60 günde döndü. Ekrana yalnız E1 kondu; karar değişmedi.


60. **İyi şirket + ucuz fiyat, üstüne teknik alım yeri: ABD (T18, T19)** (ön kayıt 26.12.2026, sonuç görülmeden; `olcum/birlesik_testi.py` → RAPOR_51). Kullanıcı isteği: "ikisini karıştıran, iyi şirketi
    teknik yardımıyla doğru fiyattan alabilen bir motor oluşturduk mu?" ... "Sınava başla".
    Yeni olan: SEC bildirimlerinde her rakamın VERİLDİĞİ gün yazıyor. "Geçmiş bilanço yok, temel filtre sınanamaz" notu ABD için kalktı. Temel puan daha önce hiçbir dönemde ölçülmedi; üç dönem de bu soru için yenidir.
    - **O günün bilgisi:** ay sonu t'de yalnız `filed` < t olan rakamlar (düzeltmeler verildikleri günden sonra). Fiyat t kapanışı. Tablo, ölçü, puan ve başlık panelin kendi kodundan (`sec`, `abd._sec_ile`, `olcu`, `karne`);
      Yahoo'nun tamamladığı satırlar geçmişte bilinmediği için YOKTUR, boş kalır. Piyasa değeri = o gün bilinen seyreltilmiş pay sayısı × o günkü fiyat (bölünme düzeltilir).
    - **Evren:** bugün Yahoo'da NYSE/Nasdaq'ta işlem gören, piyasa değeri 3 milyar doları aşan ve SEC'e bu biçimde bildirim yapan şirketler; her ay sonu bunların O GÜNKÜ piyasa değeriyle en büyük 300'ü. Aynı şirketin iki payı bir sayılır.
      Bugün bulunan piyasa değeri Yahoo'nunkinden %30'dan çok sapan şirket pay sayısı güvenilmediği için baştan çıkar. Benzerler = aynı ay, aynı sektör.
    - **Önyargı (önceden yazılıyor):** batan ve satılan şirketlerin fiyatı yok (hayatta kalma). Bu, en çok "ucuz" olanı güzel gösterir: ucuzken batan listede değildir. Yani GEÇMEDİ sonucu güvenilir, GEÇTİ sonucu yalnız adaylıktır.
      Ana kıyas bu yüzden aynı evrenin eşit ağırlıklı ortalamasıdır; S&P 500 (SPY, temettü dâhil) ikinci kıyastır.
    - **T18 seçim:** paneldeki başlık "İyi şirket, fiyatı benzerlerinden ucuz" (fiyatsız not ≥ 65, zarar yok, fiyat sözü "ucuz"). Her ay sonu seçilenler eşit ağırlıkla ertesi gün açılışında alınır, 126 işlem günü (6 ay) tutulur;
      altı aylık dilim üst üste biner. Masraf her dilimin girişinde ve çıkışında %0,15. Temettü dâhil. Bir günde %75'ten çok oynayan hisse-ay veri hatası sayılır ve iki koldan da çıkar.
    - **Dönemler:** 2012–2016, 2017–2021, 2022–2026 (SEC'in etiketli verisi 2009–2011'de başladığı için ilk seçim 31.01.2012).
    - **T18 geçti denir ancak** üç dönemin ÜÇÜNDE de aylık ortalama getiri hem evren ortalamasından hem SPY'den yüksek, bir ayda ortanca seçilen hisse ≥ 10 ve bütün dönemin en büyük düşüşü SPY'ninkinden en çok 5 puan kötüyse.
      Evrene göre farkın %90 aralığı (altı aylık blok bootstrap) sıfırı içeriyorsa "zayıf geçti" denir.
    - **T19a eğilim:** T18 seçiminden, seçildiği gün ana yönü aşağı (`teknik.yon` < 0) olanlar alınmaz; payları kalanlara dağılır. **Bir şey katıyor denir ancak** üç dönemde de T18'den aylık en az 0,10 puan iyiyse.
    - **T19b alım yeri beklemek:** T18'in her hissesi için en çok 63 işlem günü, paneldeki alım kuralının çalışması beklenir (`karar.karar`, güç puanı ABD'de hesaplanmadığı için o kapı açık sayılır); ertesi açılışta alınır, dilimin aynı
      günü satılır. O güne kadar ve hiç çalışmazsa para SPY'de durur. **Bir şey katıyor denir ancak** üç dönemde de T18'den aylık en az 0,10 puan iyiyse.
    - **Tarif (şarta girmez):** yalnız "iyi", yalnız "ucuz", puana göre beş dilim, F-Skoru ≥ 7; T19b'de kuralın kaç seçimde çalıştığı ve bekleyenin ortalama daha ucuza alıp almadığı.
    - **Sonra:** T18 geçerse ABD'de "İyi şirket, ucuz fiyat" listesi "geçmişte tuttu, hayatta kalma önyargısı var" notuyla gösterilir; BIST'te ayrıca sınanmadan aynı söz kullanılmaz. Geçmezse liste yalnız gözlemdir ve "sınandı, geçmedi" yazar.
      T19 bir şey katmıyorsa teknik alım yeri listede şart olmaz, yalnız bilgi olarak durur. Teknik karar (AL/BEKLE/UZAK DUR), plan ve defter hiçbir durumda DEĞİŞMEZ. Eşik, süre, ağırlık ve evren sonuçtan sonra oynatılmaz.
    - **Sonuç T18 (26.12.2026): GEÇMEDİ** (RAPOR_51). 300 şirketin ortalamasına göre aylık −0,15 / −0,15 / +0,40 puan, S&P 500'e göre −0,15 / −0,30 / +0,27; %90 aralık −0,16 … +0,24. Yıllık %13,2, S&P 500 %14,3.
    - **Sonuç T19 (26.12.2026): a) KATMIYOR** (−0,07 / −0,10 / +0,22), **b) KATMIYOR** (+0,17 / +0,22 / −0,16). Alım kuralı seçimlerin %25'inde çalıştı ve ortalama %4,1 daha pahalıya aldırdı. Ekrana yalnız gözlem listesi kondu; karar değişmedi.


61. **Düşen hissede tepki yükselişi: kısa trade olur mu (T20)** (ön kayıt 27.12.2026, sonuç görülmeden; `olcum/tepki_trade_testi.py` → RAPOR_52). Kullanıcı isteği: "borsa düştüğünden sürekli bekle, alım yok,
    uzak dur diyor; bazı hisselerde tepki yükselişi veya trade fırsatı varsa onu da söylesin kartta".
    Neden yeni: T10c kısa yönü BÜTÜN günlerde ve 20 günde, T17 yalnız ana yön YUKARIYKEN sınadı; `tepki_testi` seviyeye değip dönmeyi ölçtü. Ana yön aşağıyken kısa yönün yukarı dönmesi (T17'nin aynası) ayrıca hiç
    ölçülmedi. Fikir 23–25.12.2026'da UZAK DUR denirken yaklaşık %20 yükselen ISCTR'den doğdu; o günler ölçümde yoktur, kanıt sayılmaz.
    - **Evren ve masraf T17 ile aynı:** BIST ayın likit 50'si, şüpheli günler dışarıda, masraf sonrası.
    - **R1:** ana yön aşağı (`teknik.yon` = −1), kısa yön bugün yukarı (fiyat 20 günlük, Kaufman ve 50 günlük ortalamanın üstünde) ve önceki 5 günün hiçbirinde yukarı değildi: tepkinin İLK günü.
    - **R2:** R1 ve o gün kapanış bir önceki kapanışın üstünde, hacim 20 günlük ortalamanın en az 1,2 katı (`teknik.HACIM_KAT`; başka değer denenmez).
    - **İşlem:** ertesi açılışta al, 10. günün kapanışında sat. Stop ve hedef yok. Aynı hissede bir işlem bitmeden yenisi sayılmaz.
    - **Kontrol:** aynı evrende ana yönü aşağı olup kısa yönü yukarı OLMAYAN günler (5 günde bir).
    - **Geçti denir ancak** üç dönemin ÜÇÜNDE de n ≥ 100 / 30 / 30, ortalama net getiri > 0, BIST 100'e göre fazla getiri > 0 ve fazla getiri kontrolden en az 0,50 puan iyiyse. Haftaya göre kümelenmiş %90 aralık
      yazılır; fazla getirinin aralığı sıfırı içeriyorsa "zayıf geçti" denir.
    - **Tarif (şarta girmez):** 5 ve 20 günlük sonuç, kazanan payı, ortanca, en kötü %10, on günde görülen en yüksek kapanışın ortancası, kaçının ardından kısa yön 10 gün içinde yeniden kaybedildi.
    - **Ekranda, geçse de geçmese de:** kullanıcı istediği için kartta "Tepki yükselişi" satırı çıkar: nerede takılabileceği ve hangi fiyatın altında biteceği, yanında bu ölçümün sayıları. Geçmezse "geçmişte
      kazandırmadı, yalnız izle" diye yazar. Karar etiketi (BEKLE / UZAK DUR), plan, stop, adet ve defter hiçbir durumda DEĞİŞMEZ; AL denmez. Yalnız BIST'te çıkar: ABD, kripto ve altında ölçülmedi.
    - Eşik, süre ya da tanım sonuca bakılarak değiştirilmez; başka tepki tanımı bu veride yeniden denenmez.
    - **Sonuç T20 (27.12.2026): R1 GEÇMEDİ, R2 GEÇMEDİ** (RAPOR_52). R1 ortalama −0,14 / −1,06 / −2,46, endekse göre −1,35 / −0,47 / −0,36, kazanan %45 / %41 / %41. Kartta yalnız izleme satırı; karar değişmedi.


62. **Temel puan BIST'te kazandırıyor mu (T21, T22, T23)** (ön kayıt 27.12.2026, sonuç görülmeden; `olcum/temel_bist_testi.py` → RAPOR_53). Kullanıcı isteği: "uygulamamın 10/10 analiz yapmasını istiyorum".
    Neden: uygulama her şirkete 100 üzerinden temel puan ve "iyi şirket, ucuz fiyat" başlığı veriyor; BIST'te hiç sınanmadı. ABD'deki sınav (T18) geçmedi. Yeni olan: açıklanma günleri toplanmadan da sınanabilir, çünkü her
    bilanço yasal son günden SONRA bilinir sayılırsa geleceğe bakılmaz (yalnız biraz geç davranılmış olur).
    - **O günün bilgisi:** bilanço, dönem sonundan şu kadar gün sonra kullanılır: yıllık 80, 3 ve 9 aylık 60, 6 aylık 65. Yasal süre konsolide 70 / 40 / 50 gündür (II-14.1). Uzatılanlar: 2023 yıl sonu 145, 2024/3 95, 2024/6 97 gün (SPK 81/1820:
      10 ve 6 hafta ek süre); 2019 yıl sonu 110 ve 2020/3 90 gün (salgın uzatması doğrulanamadı, ihtiyaten). Tablolar İş Yatırım'dan, 2012'den bugüne; o gün bilinmeyen dönemler atılır, enflasyon muhasebesinde sonradan yeniden yazılan tutar
      o günkü raporun parasına geri çevrilir. Ölçü, puan ve başlık panelin kendi kodundan (`olcu`, `karne`); Bankalar Birliği ölçüleri geçmişte olmadığı için boş kalır.
    - **Atlanan aylar:** 2022 yıl sonu ve 2023'ün ara dönem tabloları kaynakta yalnız sonradan enflasyona göre yeniden yazılmış hâliyle var. Bilinen son bilançonun bunlardan biri olduğu aylarda (31.03.2023 – 30.04.2024) SEÇİM YAPILMAZ.
    - **Piyasa değeri:** o gün bilinen son bilançodaki ödenmiş sermaye × o günkü bölünmesi geri alınmış fiyat (dönem sonundan sonraki bedelsizler eklenir).
    - **Evren:** `likit100.json`: her ay sonu o günün en çok işlem gören 100 BIST hissesi. Benzerler: o ay tablosu bilinen bütün şirketler (listelerde geçen 304 hisse). İş Bankası ve Kardemir'in öteki pay grupları çıkar.
    - **İşlem T18 ile aynı:** ay sonunda seçilenler eşit ağırlıkla ertesi açılışta alınır, 126 işlem günü tutulur, dilimler üst üste biner. Masraf girişte ve çıkışta %0,25 (komisyon ve kayma). Bir günde %25'ten çok oynayan hisse-ay iki koldan da çıkar.
    - **T21 seçim:** o ayın temel puanı en yüksek beşte biri. **T22 seçim:** başlığı "İyi şirket, fiyatı benzerlerinden ucuz" olanlar.
    - **Dönemler (seçim ayı):** 31.01.2018–30.06.2020, 31.07.2020–28.02.2023, 31.05.2024–2026.
    - **Geçti denir ancak** üç dönemin ÜÇÜNDE de (1) temettü dâhil aylık ortalama getiri aynı ayların 100 hissesinin eşit ağırlıklı ortalamasından yüksek, (2) temettüsüz getiri BIST 100'den yüksek (endekste temettü yoktur), (3) yalnız T21'de: en yüksek
      beşte bir, en düşük beşte birden yüksek; ayrıca bir ayda ortanca seçilen hisse T21'de ≥ 10, T22'de ≥ 5 ve en büyük düşüş BIST 100'ünkinden en çok 5 puan kötüyse. Ortalamaya göre farkın %90 aralığı (altı aylık blok) sıfırı içeriyorsa "zayıf geçti".
    - **T23 teknik katkı:** T21 seçiminden seçildiği gün ana yönü aşağı olanlar (`teknik.yon` < 0) alınmaz. **Katıyor denir ancak** üç dönemde de T21'den aylık en az 0,10 puan iyiyse.
    - **Tarif (şarta girmez, kurala çevrilmez):** beş dilim, fiyatsız kalite notunun en yüksek beşte biri, yalnız "ucuz", F-Skoru ≥ 7.
    - **Önyargı (önceden yazılıyor):** borsadan çıkan şirketler yok; şirket türü ve iş kolu bugünküdür; sonradan düzeltilen tablo düzeltilmiş hâliyledir. Yani GEÇMEDİ güvenilir, GEÇTİ yalnız adaylıktır.
    - **Sonra:** geçerse temel puanın yanında "BIST'in geçmişinde tuttu, önyargısı var" yazar. Geçmezse "BIST'te sınandı, geçmedi: şirketi tanımak içindir" yazar. İki durumda da Teknik karar, plan, puan ağırlıkları ve defter DEĞİŞMEZ; ağırlık, süre ve evren
      sonuçtan sonra oynatılmaz.
    - **Sonuç (27.12.2026): T21 GEÇMEDİ, T22 GEÇMEDİ, T23 KATMIYOR** (RAPOR_53). T21 ortalamaya göre aylık −0,77 / +0,22 / +0,67 puan, BIST 100'e göre +0,55 / −0,60 / −0,50; T22 −0,51 / +0,24 / −0,30; T23 −0,13 / +0,23 / +0,08.
      Ekranda "BIST'te sınandı, geçmedi" yazar; puan ve karar değişmedi.


63. **Karttaki "Kısa trade aralığı" kazandırıyor mu (T24)** (ön kayıt 28.12.2026, sonuç görülmeden; `olcum/aralik_testi.py` → RAPOR_54). Kullanıcının trade tanımı: "CCOLA'yı 74,50'den alıp 77,50'den satmak". Kart bu aralığı yazıyor
    (`anlam._aralik`), yanındaki "10 denemenin 4–6'sı kazandırdı" cümlesi ise eski motorun BENZER kuralından (`tepki_testi.py`: değip yeşil kapanan günün ertesi, sabit stop). Aralığın kendisi hiçbir pazarda sınanmadı; ABD, altın ve
    kriptoda zaten "bu pazarda sınanmadı" yazıyor.
    - **Aralık:** ekrandakiyle aynı kod: `seviye.harita` (ilk destek, ilk direnç, ikisi de 2,5 ATR içinde) ve `DAR_KAR` (en iyi hâlde net %2'den az olan "dar" aralık sayılmaz). Hacim profili katılmaz (yalnız bölgenin puanını etkiler, yerini değil).
    - **Gün:** her haftanın son işlem günü kapanışında o güne kadarki veriyle. Karar etiketine bakılmaz, çünkü kart aralığı UZAK DUR'da da yazıyor.
    - **Alış:** sonraki 5 işlem gününde alış tarafının ÜST kenarına limit emir; açılış daha aşağıdaysa açılıştan. Açılış alış tarafının altındaysa ya da emir dolmadan bir gün altında kapanırsa emir iptal.
    - **Satış:** satış tarafının ALT kenarına limit (alındığı gün satış sayılmaz; açılış daha yukarıdaysa açılıştan). Alış tarafının altında günlük kapanışta ertesi açılışta çıkılır (kartın "bozulur" dediği yer). İkisi de olmazsa 10. işlem günü
      kapanışında çıkılır. Aynı hissede işlem sürerken yenisi açılmaz. Masraf `pazar.net_getiri` (komisyon + bir fiyat adımı kayma).
    - **Kontrol:** aynı varlık ve dönemden 10 rastgele haftanın ertesi açılışında alınır; satış ve bozulma uzaklığı yüzde olarak aynıdır, çıkış kuralı aynıdır.
    - **Pazarlar (ayrı hüküm):** BIST (her ay en likit 100), ABD (önbellekteki 100 kadar büyük hisse), vadeli emtia (altın GC, ham petrol CL ve BZ, doğalgaz NG; gümüş, platin ve bakırın günlük tablosu bozuk olduğu için yok), kripto (madde 58'in coinleri).
    - **Geçti denir ancak** üç dönemin (2018–2023, 2024–10.12.2025, sonrası) ÜÇÜNDE de n ≥ 30, ortalama net getiri > 0, kontrolden en az 0,10 puan iyi ve (BIST ile ABD'de) aynı günlerin endeksinden iyi. n yetmezse "karar verilemez". Ortalamanın
      %90 aralığı (haftaya göre kümelenmiş) bir dönemde bile sıfırı içeriyorsa "zayıf geçti".
    - **Tarif (şarta girmez, kurala çevrilmez):** ana yön yukarı / aşağı ayrımı; kazanan oranı, ortalama kazanç ve kayıp; kaç emir doldu.
    - **Ekranda:** kartın altındaki geçmiş cümlesi her pazarda bu ölçümün sayılarından kurulur; "bu pazarda sınanmadı" yalnız ölçülmeyen pazarda (döviz, gram seriler, gümüş) kalır. Geçse de geçmese de aralık gözlemdir; karar, plan, eşik ve defter
      DEĞİŞMEZ, AL denmez.
    - Eşik, süre ya da çıkış sonuca bakılarak değiştirilmez.
    - **Sonuç T24 (28.12.2026): dört pazarda da GEÇMEDİ** (RAPOR_54). İşlem başına net ortalama: BIST −0,91 / −0,61 / −1,05 (22.633 işlem; rastgele gün −0,43 / −0,47 / −0,63), ABD −0,13 / −0,08 / −0,18, altın-petrol-doğalgaz −0,57 / −0,26 / −0,70,
      kripto −1,00 / −0,54 / −0,95. Kazanan oranı %42–55. Kart ve liste artık bu sayıları yazar; aralık gözlem olarak kalır.


64. **Alım sebepleri trend şartı olmadan işe yarıyor mu (T25, T26, T27)** (ön kayıt 29.12.2026, sonuç görülmeden; `olcum/sebep_testi.py` → RAPOR_55). Kullanıcı isteği: "sadece yükselirken mi alacağız? alımı farklı sebeplerden
    çeşitlendir, fırsat oluşursa söyle; bugün BIST çok arttı ama hisseler hâlâ beklemede". Yeni olan: önceki ölçümler sebepleri TEK TEK ya da ana yön şartıyla sınadı; birkaç ayrı ailenin aynı günlerde, trendden bağımsız bir araya gelmesi ve
    "borsa düşüş dönemindeyken gelen sert yükseliş günü" hiç sınanmadı.
    - **Sekiz sebep** (`kurum/sebep.py`; ekran aynı kodu okur): destekten dönüş, direnci hacimle kırma, güçlü alıcı günü (en az 1 ATR yükseliş, 1,2 kat hacim, kapanış günün üst üçte birinde), kısa yönün yeni dönmesi (madde 61'in tanımı), satışın
      yorulması (RSI son 10 günde ≤ 35, şimdi ≥ 40, MACD farkı artıyor), dibin yükselmesi, 20 günde endeksten ≥ 5 puan iyi, borsa genelinde güçlü gün (BIST 100 ≥ %2 ve geri verilmemiş). Olaylar 3 gün geçerlidir. 200 günlük ortalama hiçbirinde yoktur.
    - **Fırsat günü:** en az DÖRT sebep, içlerinden en az biri fiyatın kendi olayı (ilk dördü), fiyat 20 günlük ortalamadan 2,5 ATR'den çok uzak değil; önceki 5 günde fırsat günü yok. Dört sınırı yalnız SIKLIĞA bakılarak seçildi (8 hisse, günlerin
      yaklaşık %5'i; üç sebep %12, beş sebep %2); getiriye bakılmadı.
    - **Evren ve işlem:** her ayın en likit 100 BIST hissesi, ertesi açılışta al, 10. işlem günü kapanışında sat, masraf sonrası, endekse göre. Kontrol: aynı hisselerin fırsat günü olmayan günleri (her 5 günde bir).
    - **T25 (bütün hisseler) ve T26 (yalnız ana yönü aşağı olanlar; kontrol da öyle) geçti denir ancak** üç dönemin (2018–2023, 2024–10.12.2025, sonrası) ÜÇÜNDE de n ≥ 100 / 30 / 30, net getiri > 0, endekse göre > 0 ve kontrolden en az 0,5 puan
      iyiyse. %90 aralığı (haftaya göre kümelenmiş) sıfırı içeriyorsa "zayıf geçti".
    - **UZAK DUR sorusu:** ana yönü aşağı hissede fırsat gününden sonraki 20 günün endekse göre sonucu üç dönemde de ≥ 0 ve öteki aşağı yönlü günlerden en az 0,5 puan iyiyse, o günlerde UZAK DUR uyarısının dayanağı yoktur ve kart "GÖZLEM" yazar;
      değilse etiket değişmez.
    - **T27 borsa:** BIST 100 200 günlük ortalamasının altındayken bir günde ≥ %2 yükselirse (önceki 10 günde böyle gün yoksa) ertesi açılıştan 10. gün kapanışına endeks. Dönemler 1998–2008, 2009–2017, 2018–2026. Geçti: üçünde de n ≥ 20, ortalama > 0
      ve ortalamanın altındaki öteki günlerden en az 0,5 puan iyi.
    - **Tarif (şarta girmez, kurala çevrilmez):** sebep sayısına göre sonuç, sebeplerin tek tek sonucu, 5 ve 20 gün, %3 eşiği.
    - **Önyargı:** soru 29.12.2026'daki %3,9'luk günden doğdu; ölçüm verisi 11.12.2026'da bitiyor, o gün içinde değil. Borsadan çıkan şirketler eksik.
    - **Ekranda:** sonuç ne olursa olsun kart sebepleri sayar, nelerin eksik olduğunu ve bu ölçümün sonucunu yazar. Geçse de AL yazılmaz (canlı kayıt ve kullanıcı onayı gerekir); geçmezse "gözlem" kalır. Karar kuralı, plan ve defter değişmez. Eşik, sebep
      ve süre sonuca bakılarak oynatılmaz.
    - **Sonuç (29.12.2026): T25 GEÇMEDİ, T26 GEÇMEDİ, T27 KARAR VERİLEMEZ** (RAPOR_55). Fırsat günü endekse göre 10 günde −1,00 / −0,82 / −0,89 puan (kazanan %48 / %46 / %41); ana yönü aşağı hissede −2,16 / −0,29 / −2,28, bu yüzden UZAK DUR etiketi
      değişmedi. Borsa düşüş dönemindeyken ≥ %2 günler: 19 / 23 / 21 gün, sonraki 10 gün +0,52 / +0,62 / +1,34 (öteki günler +0,75 / +0,73 / +1,10); ilk dönemde 20 örnek yok. Kartta sayı, liste ve bu sonuç yazar; karar, plan ve defter değişmedi.


65. **Güçlü destekten dönüş: stoplu, şişmemiş hissede (T28, T29, T30)** (ön kayıt 29.12.2026, sonuç görülmeden; `olcum/destek_donus_testi.py` → RAPOR_56). Kullanıcının tarifi: "güçlü desteğe gelmiş, oradan geri dönecek diye bir plan; stop-loss olacak;
    bazen hisseler fazla şişer, onların desteği çalışmaz". Madde 63'ten (T24) farkı: yalnız GÜÇLÜ destek (T24 her desteği alıyordu), stop gün içinde fiyat değince çalışır (T24 kapanışı bekliyordu), satış motorun iki hedefinde yarı yarıya, en az 1,5 kazanç/risk ve
    fazla şişmiş hisse elenir. Şişme süzgeci hiç sınanmadı. Bu, kullanıcının açık isteğiyle destek alımının son denemesidir.
    - **Yer (`kurum/destek_donus.py`; ekran aynı kodu okur):** bir gün ÖNCEKİ haritada fiyatın altındaki ilk "güçlü" bölge (puan ≥ 4,1). Stop: bölgenin altı − 0,4 ATR (1–2 ATR arası). Satış: yarısı ilk, yarısı ikinci dirençte (en çok 3 ve 5 ATR). Masraf sonrası oran ≥ 1,5.
    - **Şişmiş hisse:** 200 günlük ortalamanın ≥ %40 üstünde ya da 60 günde BIST 100'den ≥ 30 puan fazla yükselmiş. Sınır yalnız SIKLIĞA bakılarak seçildi (14 hissede günlerin yıllara göre %9–37'si); getiriye bakılmadı.
    - **T28 dönüş:** gün içinde bölgenin üst kenarına değip yükselişle üstünde kapanan günün ertesi açılışında alınır. **T29 bekleyen emir:** bölgenin üst kenarına limit emir, değdiği gün alınır; aynı gün stopa da değdiyse stopla çıkılmış sayılır, satış ertesi günden başlar.
    - **Çıkış:** stop (altında açılırsa açılıştan), satış yerleri, en çok 20 işlem günü. Aynı hissede işlem sürerken yenisi açılmaz. Masraf: binde 1,5 komisyon + bir fiyat adımı, her yönde.
    - **Evren:** her ayın en likit 100 BIST hissesi. **Kontrol:** aynı hisse ve dönemden 5 rastgele günün ertesi açılışı; stop ve satış uzaklıkları ATR olarak aynı.
    - **Geçti denir ancak** üç dönemin (2018–2023, 2024–10.12.2025, sonrası) ÜÇÜNDE de n ≥ 100 / 30 / 30, işlem başına net > 0, aynı günlerin BIST 100'ünden iyi ve kontrolden en az 0,10 puan iyiyse. %90 aralığı (haftaya göre kümelenmiş) sıfırı içeriyorsa "zayıf geçti".
    - **T30 "şişenin desteği çalışmaz":** aynı iki kol şişmiş hisselerde de ölçülür. Doğru denir ancak T28 ve T29'un ikisinde de, üç dönemde de şişmemiş hissenin sonucu şişmişten en az 0,50 puan iyiyse.
    - **Tarif (şarta girmez, kurala çevrilmez):** ana yön ayrımı, zayıf desteklerde aynı kural, kazanan oranı, ortalama kazanç ve kayıp, stopla çıkan oranı.
    - **Önyargı:** borsadan çıkan şirketler eksik; ölçüm verisi 11.12.2026'da bitiyor, soru sonraki günlere bakılarak doğdu.
    - **Ekranda:** geçerse "güçlü destekten dönüş" ayrı bir plan olarak yazılır, AL yazdırmak yine kullanıcı onayı ve canlı kayıt ister. Geçmezse yerler "gözlem" olarak, bu ölçümün sonucuyla yazılır. T30 doğruysa şişmiş hissede uyarı çıkar, değilse çıkmaz. Sınırlar sonuca
      bakılarak oynatılmaz.
    - **Sonuç (29.12.2026): T28 GEÇMEDİ, T29 GEÇMEDİ, T30 KANITLANMADI** (RAPOR_56). T28 işlem başına net +1,07 / +0,71 / −1,92 (275 / 62 / 52 işlem, kazanan %46 / %37 / %21), endekse göre −0,48 / −0,11 / −0,74. T29 0,00 / −0,46 / −1,40. Şişmiş hisse 2024–2025'te
      şişmemişten İYİ çıktı (az örnek), bu yüzden uyarı yazılmaz; süzgeç listede kalır. Yerler gözlem olarak ana sayfada, Bugün sayfasında ve kartta; karar, plan ve defter değişmedi.


Eski araştırmadan hâlâ açık kalanlar (önem sırasıyla):
- Motorun iki vadesi de güvenilir değil (RAPOR_3); uzun vade için Aşama 3'te planlanan girdiler (Weinstein evresi,
  3–12 ay göreli güç, temel kalite) motora değil sıralamaya girdi. Motoru yeniden eğitmek son sınav kullanıldığı için
  yalnızca canlı defterle değerlendirilebilir.
- ~~Temel analiz filtresi~~ → ABD'de (madde 60, RAPOR_51) ve BIST'te (madde 62, RAPOR_53) ölçüldü, ikisinde de geçmedi.
- ~~Haftalık yapıya göre stop~~ → ölçüldü, iyileştirmedi (madde 5).

## Claude Code'a verilecek komut örnekleri

- Aşama 0: *"PLAN.md'yi oku. Aşama 0'ı uygula. Davranışı değiştirme, sadece modüllere ayır ve testleri kur."*
- Aşama 1: *"PLAN.md Aşama 1'i uygula. Karar motoruna dokunma, sadece ölç ve RAPOR_1.md'yi yaz."*
- Aşama 2: *"PLAN.md Aşama 2'yi uygula: rejim filtresi, çoklu zaman dilimi, kurulum kütüphanesi, seviyeler ve güven puanı. Her kurulumu ayrı test et ve RAPOR_2_TEKNIK.md'yi yaz."*
- Aşama 3: *"RAPOR_1 ve RAPOR_2_TEKNIK sonuçlarına göre PLAN.md Aşama 3'teki motoru kur. Son 12 ayı son sınav olarak ayır."*
- Aşama 4: *"PLAN.md Aşama 4'e göre arayüzü sadeleştir. Karar sadece motor.karar()'dan gelsin."*

> Not: Hiçbir sistem her seferinde doğru tahmin yapamaz. Hedef, isabet oranı ölçülebilen, kalibre edilmiş ve maliyetler düşüldükten sonra kazancı kaybından büyük olan tutarlı bir sistemdir.
