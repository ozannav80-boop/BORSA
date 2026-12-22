Her oturumda SARTNAME.md ve DURUM.md'yi oku, kaldığın yerden devam et.

> SARTNAME.md işi (analiz motoru 10/10) için aşağıdaki "üzerine ekle" ve "yalnızca istenen adımı yap, dur" kuralları geçersizdir.

# Çalışma kuralları

- Uygulamayı baştan yazma, mevcut yapının üzerine ekle. Çalışan özelliği bozma.
- Kötü test sonucunu gizleme. "Avantaj bulunamadı" geçerli bir sonuçtur.
- Testi geçmeyen kural AL/SAT üretemez, yalnızca "gözlem" olarak gösterilir.
- Sinyal gün kapanışında oluşur, işlem en erken ertesi gün açılışında yapılır.
- Bilanço verisi, açıklandığı tarihten önce kullanılamaz.
- Emin olmadığın borsa kuralını uydurma; resmî kaynaktan doğrula.
- Kesin kazanç dili kullanma. Çıktılarda "Yatırım tavsiyesi değildir" yazsın.
- Kullanıcı teknik analiz bilmiyor: raporları kısa, sade Türkçe yaz.
- Yalnızca istenen adımı yap, sonra dur ve onay bekle.
- Kullanıcı adıyla onaylamadan hiçbir özellik silinemez, gizlenemez.
- Veri dosyalarına (defterler, portföy, kayıtlar) yalnızca satır eklenir, satır silinmez.

# Ekleme kuralı: Teknik motorunun metinleri (22.12.2026, kullanıcı onayı)
- Bir fiyatın ne anlama geldiği (ilk uyarı, stop, destek kaybı, yakın destek, görüş, duruş) yalnız `kurum/anlam.py`'de belirlenir. `yorum.py`, `anlatim.py`, `sorular.py`,
  `islem_plani.py` kendi eşiğini ya da kararını kurmaz, `a["anlam"]` okur.
- Yeni bir iddia cümlesi (ör. "destek yok", "geri döndü") yazıldıysa `kurum/cumle.py`'ye onu ham fiyatla sınayan kural da eklenir; `anlam.py` orada kullanılmaz.
- Eklemeden önce: `python -m pytest -q tests/test_anlam.py` ve `python -m olcum.kurum_tarama --gecmis` (sorun türü 0 olmalı).

# Korunan modüller (20.12.2026, kullanıcı isteği: hiçbir fonksiyon silinmez)
- `tepki_motoru.py`, `vade_ekran.py`, `uzun_vade.py`, `olcum/kisa_vade_defteri.py`, `olcum/tepki_testi.py` ve hisse sayfasındaki
  analist özeti, Kısa/Uzun vade sekmeleri, sade grafik ile "Grafikte tüm çizgiler" anahtarı silinmez, gizlenmez.
- Her değişiklikten sonra `python -m pytest -q tests/test_tepki_motoru.py` çalıştır; `test_ozellikler_ekranda_duruyor` kalırsa ekrandan
  bir özellik düşmüştür, geri ekle.
- Aynı klasörde birden çok yapay zekâ (Claude, ChatGPT/Codex) çalışabilir: dosyayı düzenlemeden hemen önce yeniden oku, başkasının yaptığı
  değişikliği silme, yaptığını DURUM.md'ye yaz.
