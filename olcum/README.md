# olcum/

Sinyal ve göstergelerin geçmişte ne kadar tuttuğunu ölçen betikler burada durur.

- Aşama 1: `karar_testi.py`, `gosterge_testi.py` → `RAPOR_1.md`
- Aşama 2: kurulum testleri → `RAPOR_2_TEKNIK.md`
- Aşama 3: motor testi → `RAPOR_3.md`
- Aşama 5: `ek_modul_testi.py` → `RAPOR_4_EKLER.md` (+ `sonuclar/ekler.json`), `siralama_testi.py` → `RAPOR_5_SIRALAMA.md`
  (+ `sonuclar/siralama.json`)
- Canlı karne: `python -m olcum.gunluk_defter`. Windows Görev Zamanlayıcı'daki **YatirimPaneliDefter** görevi her iş günü
  19:00'da `olcum\gunluk_defter.cmd` dosyasını çalıştırır; çıktı `olcum\gunluk_defter.log` dosyasına eklenir.
  Görevi kaldırmak için: `Unregister-ScheduledTask -TaskName YatirimPaneliDefter`
- Trader analizi olayları (Aşama 6): `python -m olcum.trader_testi` → `RAPOR_6_TRADER.md` ve
  `sonuclar/trader_istatistik.json` (panelde her olayın yanındaki "geçmiş" cümlesi bu dosyadan okunur)
- Görünüm etiketi (Aşama 7): `python -m olcum.gorunum_testi` → `RAPOR_8_GORUNUM.md` ve `sonuclar/gorunum.json`
  (panel etiketi bu dosyaya göre renkli ya da nötr gösterir; çok çekirdekli, ~2 dakika)
- Formasyonlar (Aşama 7): `python -m olcum.formasyon_testi` → `RAPOR_9_FORMASYON.md` ve `sonuclar/formasyon_istatistik.json`
  (panelde her formasyonun altındaki "geçmişte" cümlesi bu dosyadan okunur; çok çekirdekli, ~40 saniye)
- Zarar kes (Aşama 7): `python -m olcum.stop_testi` → `RAPOR_10_STOP.md` ve `sonuclar/stop.json`
  (mevcut stop ile haftalık dip stopunu aynı plan sinyallerinde karşılaştırır)
- Geniş evren (Aşama 7): `python -m olcum.genis_evren` → `RAPOR_7_GENIS_EVREN.md` ve `sonuclar/genis_evren.json`
  (ilk sefer ~400 BIST hissesini indirir; `--yenile` ile yeniden indirir. Ayda bir çalıştırmak yeterli)
- Canlı olay defteri: aynı akşam görevi trader olaylarını `olay_defteri.csv`'ye yazar ve 10 gün sonra puanlar
  (log'da "Olay karnesi" satırları). Yalnızca 12.12.2026 ve sonrası sayılır.

Kurallar: geleceği görmek yasak, sonuçlar maliyet düşüldükten sonra (BIST: tek yön %0,10 komisyon + %0,05 kayma).

Birim testleri `tests/` klasöründedir: `python -m pytest`
