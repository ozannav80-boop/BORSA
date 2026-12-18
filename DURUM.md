# DURUM — SARTNAME.md izleme

Dal: `analiz-motoru-10` (main'den, 18.12.2026). Her madde: durum · kanıt · not.

## Başlangıç
- Temel test: `python -m pytest -q` → hepsi geçti (16 atlandı), dal açılmadan önce.
- ARASTIRMA_TEKNIK_ANALIZ.md yok (ARASTIRMA_USTALAR.md var).

## 1) KORUMA — TAMAM
- Kaydedilmemiş iş (senaryo_defteri.csv +123 satır, .claude/launch.json) main'de commit edildi: `018907f`.
- Yedek proje dışına: `C:\Users\ozanalp\Documents\yatirim_paneli_yedek_20261218\` (tüm *.csv, *.json, rapor_*.md,
  olcum/sonuclar/*.json|csv). Bu yedek, karne [1] "veri kaybı 0" denetiminin karşılaştırma tabanıdır.
- CLAUDE.md: başa oturum kuralı + bu iş için iki kuralın geçersizliği; sona "Kullanıcı adıyla onaylamadan hiçbir özellik
  silinemez, gizlenemez." ve "yalnızca satır ekle".

## Kararlar (soru sormadan seçilenler)
- (boş)

## 2) BOS / CHoCH — TAMAM (kanıt: tests/test_piyasa_yapisi.py, 12 test)
- Yeni `piyasa_yapisi.py`: tek hesap. Tür kuralı `kirilim_turu()`; trader.yapi() kırılımı ve yapi_motoru (seriler, arz_bolgesi)
  türü artık buradan. Sinyal mantığı (RAPOR_33 ölçülen kural) değişmedi, yalnız etiket.
- Düzeltilen üç hata: tür kırılım günündeki yapıdan sabit; aşağı kırılım izleniyor; kararsız yapıda "KIRILIM".
- Ek düzeltme: yan yana eşit tepe/dip (aynı fiyat, ≤ n mum) tek pivot sayılıyor (eskiden yapı "yatay" çıkıyordu).
- Olay alanları: tarih, seviye, kapanış, hacim oranı, ATR gücü, geçerli mi, 3 günde (haftalıkta 3 haftada) geri döndü mü.
- Haftalık yalnız tamamlanmış haftalarla (son gün cuma değilse o hafta yok).
- 6 elle örnek: yükselişte BOS↑, yükselişte CHoCH↓, düşüşte CHoCH↑, düşüşte BOS↓, kararsızda KIRILIM, iğne sayılmaz.
- Gün gün ekleme: TUPRS/BIMAS/THYAO son 400 gün, her 7 günde kesilip tam veriyle karşılaştırıldı: geçmiş olay değişmiyor.
- Grafik: `tv_grafik` son 3 olayı (günlük+haftalık) kesik çizgi + ok + etiketle varsayılan çiziyor.
- Test değişikliği: tests/test_istek_denetimi.py eşit tepeli örnekte `in ("BOS","CHoCH")` yerine `== "KIRILIM"` (daha sıkı,
  şartname kuralı).
