---
name: teknik-olcum
description: Yatırım paneli projesinde bir teknik analiz fikrini (gösterge, formasyon, kırılım, geri test, VWAP, FVG, likidite, rejim, stop/çıkış kuralı, sıralama değişikliği…) geçmiş veride ölçülebilir olaya çevirip, geçme şartını ölçümden ÖNCE PLAN.md'ye yazıp commit eden, olcum/ altyapısıyla (üç dönem, maliyet sonrası, endekse göre, kümelenmiş bootstrap) ölçen, RAPOR_N üreten ve sonucu panele/kurumsal rapora yansıtan iş akışı. Kullanıcı "şunu ölç", "bu işe yarıyor mu", "backtest et", "test et", "hipotez", "tutuyor mu", "kanıtlı mı", "panele ekleyelim mi", "şu göstergeyi/formasyonu ekle" dediğinde ya da yeni bir teknik okumayı panele eklemek istediğinde — açıkça ölçüm istemese bile — bu skill'i kullan; bu projede ölçülmemiş bir okuma panelde karar gibi gösterilmez.
---

# Teknik analiz fikri ölçümü (yatırım paneli)

Bu projenin kuralı: panelde gösterilen her teknik okuma ya testte tutmuştur ya da açıkça "tarif / ölçülmedi / tutmadı"
diye etiketlenir. Bu skill bir fikri o etiketlerden birine taşıyan sabit yoldur. Yol sabit olmalı, çünkü bu projede en
büyük risk kötü kod değil **veriye uydurmaktır**: sonucu gördükten sonra eşiği değiştirmek, beğenilen dönemi seçmek, ters
çıkan bulguyu kurala çevirmek. Aşağıdaki sıra bunu önlemek için var; adımları atlamadan, sırasıyla uygula.

Kullanıcı Türkçe konuşur, kodlama terimlerini sevmez: kısa, sade Türkçe yaz, terimi parantez içinde bir kelimeyle açıkla.
Kullanıcı daha önce "izin isteme, ölçümlerin hepsini yap" dedi; ön kayıt ve sonuç commit'leri bu işin parçasıdır.

## 0. Önce bak: zaten ölçüldü mü?

`references/olculenler.md` tablosunu ve PLAN.md Aşama 5–7'yi oku. Aynı ya da çok yakın fikir ölçüldüyse sonucu söyle ve
dur. Yalnızca eşiği/vadeyi oynatıp yeniden ölçmek "beğenmeyince tekrar denemek"tir. Gerçekten farklı bir soruysa (yeni
evren, yeni tanım, yeni çıkış kuralı) devam et ve farkı şarta yaz.

Ölçülemeyenleri dürüstçe söyle: geçmiş bilanço yok (temel filtre), 60 dk veri yalnızca ~2 yıl (üç dönem kurulamaz),
Wyckoff/Elliott mekanik değil. Ölçülemeyen bir şeyi "ölçtüm" gibi sunma.

## 1. Fikri mekanik olaya çevir

Bir olay, t günü kapanışında **yalnızca t'ye kadarki veriyle** doğru/yanlış olan bir koşuldur. Yaz:
- **Olay tanımı:** sayılarla (ör. "kapanış önceki 20 günün en yükseğinin üstünde ve hacim ≥ 1,5 × 20 gün ortalaması").
  Eşikleri literatürden ya da panelde zaten kullanılandan al; veriye bakarak seçme.
- **Beklenen yön:** +1 (yukarı) ya da −1 (uyarı). Uyarılar "tabanın ve endeksin altında kalmalı" diye ölçülür.
- **Kontrol olayı** (varsa): fikrin eklediği şeyi ayırmak için aynı olay, eklenen şart olmadan. "Sıkışma sonrası kırılım"
  için kontrol "aynı kırılım, sıkışma şartı yok". Kontrol, fikrin gerçekten bir şey ekleyip eklemediğini gösterir.
- **Ana vade:** kısa okuma 10 gün, trend/göreli güç 20 gün (önceki ölçümlerle karşılaştırılabilir olsun).
- **Giriş/çıkış:** varsayılan t+1 açılış al, t+vade kapanış sat. Stop/hedef/R gerekiyorsa `altyapi.simule`.
- **Portföy düzeyi sorular** (sıralama değişikliği, çıkış kuralı, erken satış): olay yerine aylık portföy; örnek
  `olcum/erken_satis_testi.py` (pozisyon başına maliyet, en büyük düşüş, en kötü %5, Sharpe).

Var olan olay üreticilerini yeniden kullan, yenisini yazma: `trader.olay_serileri` (bant kırılımı, tuzak, geri test, BOS/CHoCH,
süpürme, sıkışma, uyumsuzluk), `trader.bant_serisi`, `seviyeler._pivotlar` (pivot i, **i+n gününde** bilinir),
`gostergeler.gostergeler` (RSI Wilder, MACD, ATR, ADX, BB, SMA…), `olcum/hipotez_testi.py` ve `hipotez2_testi.py`
(sıkışma, göreli güç, eşit tepe/dip, FVG). Bir okumayı panelde nasıl gösteriliyorsa öyle ölç; ayrı tanım yazarsan farkı not et.

## 2. Geçme şartını ölçümden ÖNCE yaz ve commit et

PLAN.md "Aşama 7" altına sıradaki numarayla madde ekle (madde 11–13'ü örnek al). İçinde:
- dosya ve rapor adı (`olcum/<ad>_testi.py` → `RAPOR_<N>_<AD>.md`; N = en büyük rapor numarası + 1),
- olay, kontrol, vade, giriş/çıkış, evren,
- **geçer ancak** cümlesi, varsayılan şart:
  - yukarı olay: geliştirme (2018–2023), doğrulama (2024 – 10.12.2025) ve son 12 ayın **üçünde de** n ≥ 30 / 10 / 10,
    olay sonrası getiri > taban ve endekse göre fazla getiri > 0 (kontrol varsa endekse göre > kontrol);
  - uyarı: aynısı ters yönde (< taban, < 0, < kontrol);
  - portföy kuralı: üç dönemde aylık fark ≥ 0 ve risk ölçüsü (en büyük düşüş, en kötü %5) daha iyi.
  Son 12 ay şarttır, çünkü bu projede fikirler genelde güncel grafiğe bakarak doğuyor ve doğrulama dönemi Aşama 2–6'da
  defalarca kullanıldı. Şartı gevşetmek için gerekçe yaz; sonuçtan sonra şart değiştirilmez.
- geçerse / geçmezse panelde ne olacağı (bkz. adım 5). Motor (`motor.karar()`) hiçbir durumda değişmez.

Sonra yalnızca PLAN.md'yi ayrı commit et: `Ön kayıt: <konu> için geçme şartları ölçümden önce`. Bu commit, şartın sonuçtan
önce yazıldığının kanıtıdır; sonuç commit'iyle birleştirme. Commit mesajı sonuna oturumun istediği imza satırını ekle.

## 3. Ölçüm betiğini yaz

`scripts/sablon_olcum.py` dosyasını `olcum/<ad>_testi.py` olarak kopyala ve yalnızca işaretli yerleri doldur (AD, BASLIK,
RAPOR numarası, OLAYLAR, KONTROLLER, `olay_serileri`, gerekiyorsa `gecer_mi`). Şablon şunları zaten yapar ve
değiştirilmemelidir, çünkü bütün raporların birbirleriyle karşılaştırılabilir olması bunlara bağlı:
maliyet gidiş-dönüş %0,30 (`ileri_getiri`), veri hatası şüpheli pencereleri atma (`supheli_gunler`), endekse göre fazla
getiri (`endeks_donemi_getirisi`), haftaya göre kümelenmiş bootstrap aralığı (`tarih_bootstrap`; aynı haftadaki olaylar
bağımsız değildir), doğrulamada BH çoklu test düzeltmesi, Türkçe sayı biçimi (`yuzde`, `md_tablo`).

`gecer_mi` PLAN.md'deki şartın birebir kodu olmalı. Farklı yazdıysan şimdi düzelt, çalıştırmadan önce.

**Geleceği görmeme testi** yaz (`tests/test_<ad>.py`): olay serisini tam veriyle ve kesilmiş veriyle hesapla, kesimden
önceki günler aynı olmalı. Örnek `tests/test_erken_satis.py::test_likidite_olaylari_gelecegi_gormuyor`:

```python
from yardimci import sabit_ohlcv
x = gostergeler(sabit_ohlcv())
tam, kes = olay_serileri(x, ec), olay_serileri(x.iloc[:450], ec)
assert (tam.iloc[:450].to_numpy() == kes.to_numpy()).all()
```

Elle kurulmuş küçük bir örnekle olayın doğru günde tetiklendiğini de test et (ör. `test_fvg_dolma_gunu`).
Önce `python -m pytest -q tests/test_<ad>.py`, sonra `python -m olcum.<ad>_testi --hizli` (5 hisse, rapor yazmaz) ile
betiğin çalıştığını gör. `--hizli` sonucuna bakıp tanımı değiştirme; o yalnızca hata ayıklama içindir.

## 4. Ölç

`python -m olcum.<ad>_testi` — bütün evren birkaç dakika sürebilir; Bash'te `run_in_background` ile çalıştır ve beklerken
panel işine geç. Geniş evren (417 BIST hissesi, `olcum/genis_evren.py`: `oku_hepsi`, `likit_evren`) daha uzun sürer.

Sonuç gelince bir örneği elle doğrula (bir hisse, bir olay günü: giriş açılışı, çıkış kapanışı, getiri tutuyor mu). Rapor
tablosundaki sayılarla PLAN.md şartını tek tek karşılaştır; "GEÇTİ/GEÇMEDİ" betiğin dediğiyle aynı olmalı.

Yorum kuralları:
- **Ters bulgu kurala çevrilmez.** "Eşit tepe kabulü aşağı gidiyor" gibi beklenmeyen yön çıkarsa raporda yaz, yeni kural
  yapma; o ancak yeni bir ön kayıtla ve canlı defterle sınanabilir.
- **Zayıf geçiş zayıf yazılır.** Şartı geçip %90 aralığı sıfırı içeriyorsa "şartı geçti, etki küçük, tek başına sinyal
  sayılmaz" de (RAPOR_13 ayı FVG örneği).
- Hayatta kalma yanlılığını (evren bugünün BIST30'u) ve fikrin hangi veriden doğduğunu rapora yaz.

## 5. Panele yansıt

Sonuç ne olursa olsun kullanıcıya görünmeli; "tutmadı" da değerli bilgidir. Yer seçimi:
- **Kurumsal rapor** (`kurumsal_rapor.py`, bölüm 4 "[ARAŞTIRMA GEREKLİ]" / "Ölçülmüş olanlar", bölüm 5 öğrenme notu): hipotez
  oradan geldiyse listeden çıkar, sonucu `_hipotez_durumu()` ile JSON'dan okuyarak "Ölçülmüş olanlar"a yaz. Yeni JSON
  dosyasını `_hipotez_durumu` listesine ekle. Sayılar koddan değil JSON'dan gelsin, yeniden ölçünce panel kendiliğinden güncellenir.
- **Trader analizi olayları** (`trader.py`): `kanit_cumlesi` her olayın yanına "geçmişte ne oldu" yazar; yeni olay
  `OLAY_YON`/`KANIT_ANAHTAR`'a eklendiyse `olcum/trader_testi.py` ile ölçülür.
- **Kanıt şeridi** (`kanit.py`): yalnızca güçlü ve tutan sonuçlar ("testte tuttu" rozeti). Zayıf geçişler buraya girmez.
- **Araçlar sekmeleri** (`yatirim_paneli.py`, ör. `siralama_goster`, `erken_satis_metni`): portföy/sıralama soruları.
  Metni ayrı bir fonksiyonda üret ki test edilebilsin (`tests/test_erken_satis_panel.py` örneği).
- **Canlı defter** (`olcum/gunluk_defter.py`): geçen bir olay canlıda izlenecekse olay defterine eklenir. Bunu kullanıcıya
  sor; canlı defteri değiştirmek önceki karar ölçütlerini etkileyebilir.
- `motor.karar()` değişmez. Motora bir şart eklemek ayrı walk-forward ve canlı defter sonucu ister (PLAN.md).

Metinler: sade Türkçe, sayılar virgüllü ("%−1,03"), Türkçe ek gerektiren yüzdelerden kaçın ("%57'si" yerine
"oranı yaklaşık %57"), "Yatırım tavsiyesi değildir" korunur. Panelde yalnızca JSON'da olan rakamı yaz, doğrulamadığın
genelleme yapma.

## 6. Doğrula ve commit et

1. `python -m pytest -q` — hepsi yeşil.
2. Panel: `.claude/launch.json`'daki `panel-deneme` (port 8510) ile aç, değişen sekmeyi bul, konsol ve sunucu hatası yok,
   yeni metin görünüyor; sonra sunucuyu durdur.
3. PLAN.md maddesinin altına **Sonuç (tarih): GEÇTİ/GEÇMEDİ** ve ana rakamları ekle; `references/olculenler.md` tablosuna satır ekle.
4. Tek commit: betik, rapor, JSON, testler, panel, PLAN.md. Başlık sonucu söylesin
   (ör. "Erken satış ölçüldü: düşüşü azaltıyor ama getiriyi düşürüyor"); gövdede ön kayıt commit'inin kısa hash'i.

## 7. Kullanıcıya anlat

Önce tek cümlelik hüküm (geçti / geçmedi ve neden), sonra üç dönemin ana rakamı küçük bir tabloda, sonra panelde neyin
değiştiği. Kod ayrıntısı değil, "bu ne demek" anlatılır: örneğin "düşüşü azaltıyor ama getiriyi aylık ~%1 düşürüyor, çünkü
satılan hisselerin yarısı ay sonuna kadar geri yükseliyor". Ölçemediğin ya da bilerek bıraktığın bir şey varsa söyle.
