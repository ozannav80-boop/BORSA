# RAPOR_33 — Yapı motoru (haftalık yapı + günlük kırılım + talep bölgesine ilk dönüş)

Ölçüm: 2026-12-16 19:30 · `olcum/yapi_testi.py` · ön kayıt PLAN.md 37B (commit ffba9f1). Evren: o yılın tarihsel likit-50'si (`evren_tarihce.csv`, 117 hisse). Veri bedelsiz/bölünme düzeltilmiş kopya; maliyet her yönde %0,15 komisyon + 1 fiyat adımı (Decimal). Giriş t+1 açılış, zarar kes / TP1 gün içinde, en geç 10 iş günü. XU100'e göre = net − XU100 (t+1 açılış → çıkış kapanışı). Rastgele seçim: aynı gün aynı evrenden rastgele hisse, aynı tutma süresi, 1000 tekrar.

## Sonuç: **KARAR VERİLEMEZ (az işlem)**

Geçme şartı (geliştirme VE doğrulama): işlem ≥ 30, ortalama net > 0, XU100'e göre > 0 ve rastgele seçimin %95 diliminden büyük. 2025–2026 yalnız bilgi.

**Özet ekranında kısa vade kararını veren:** eski kısa vade kartı (ön kayıt: yapı motoru geçerse ya da geliştirme VE doğrulamada ≥ 30 işlemle XU100'e göre eski kartın üstündeyse yerine geçer; eskiden iyi mi: hayır).

## Dönem tablosu

| Grup | Dönem | İşlem | Açılmayan | Ort. net | XU100'e göre | %90 aralık (haftalık küme) | Rastgele %95 | Rastgeleye göre yüzdelik | Kazanan | TP1 | Zarar kes | Ort. gün | Şart |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Yapı motoru (ana sinyal) | Geliştirme 2018–2022 | 0 | 0 | — | — | — … — | — | — | — | — | — | — | hayır |
| Yapı motoru (ana sinyal) | Doğrulama 2023–2024 | 1 | 0 | %−6,14 | %−1,87 | — … — | %+3,81 | %40 | %0 | %0 | %100 | 1,0 | hayır |
| Yapı motoru (ana sinyal) | 2025 – 11.12.2026 (yalnız bilgi) | 0 | 0 | — | — | — … — | — | — | — | — | — | — | hayır |
| Kontrol: haftalık şart yok | Geliştirme 2018–2022 | 2 | 0 | %+8,87 | %+5,94 | — … — | %+6,61 | %93 | %50 | %50 | %50 | 6,0 | bilgi |
| Kontrol: haftalık şart yok | Doğrulama 2023–2024 | 1 | 0 | %−6,14 | %−1,87 | — … — | %+3,81 | %40 | %0 | %0 | %100 | 1,0 | bilgi |
| Kontrol: haftalık şart yok | 2025 – 11.12.2026 (yalnız bilgi) | 1 | 0 | %−1,98 | %−2,31 | — … — | %+1,63 | %24 | %0 | %0 | %100 | 2,0 | bilgi |
| Eski kısa vade kartı (ŞİMDİ AL) | Geliştirme 2018–2022 | 2973 | 120 | %−1,08 | %−1,31 | %−1,47 … %−1,15 | %−1,23 | %68 | %34 | %35 | %62 | 2,5 | bilgi |
| Eski kısa vade kartı (ŞİMDİ AL) | Doğrulama 2023–2024 | 1051 | 14 | %−0,25 | %−0,37 | %−0,56 … %−0,17 | %−0,34 | %91 | %36 | %35 | %64 | 2,5 | bilgi |
| Eski kısa vade kartı (ŞİMDİ AL) | 2025 – 11.12.2026 (yalnız bilgi) | 1176 | 38 | %−0,41 | %−0,55 | %−0,71 … %−0,38 | %−0,36 | %57 | %35 | %34 | %65 | 2,5 | bilgi |

## Bilgi kırılımları (karar vermez; ters bulgu kural yapılmaz)

| Dönem | Alt grup | İşlem | XU100'e göre |
|---|---|---|---|
| Doğrulama 2023–2024 | Kırılım türü: BOS | 1 | %−1,87 |
| Doğrulama 2023–2024 | Bölgede likidite süpürmesi: var | 1 | %−1,87 |
| Doğrulama 2023–2024 | Bölgede likidite süpürmesi: yok | 0 | — |
| Doğrulama 2023–2024 | Piyasa ışığı: yesil | 1 | %−1,87 |

## Şart hunisi (evren günleri, son okunan neden)

| Neden | Hisse-gün |
|---|---|
| bolge_bekleniyor | 55195 |
| kirilim_yok | 43360 |
| bolge_kullanildi | 13107 |
| mum | 939 |
| bolge_kirildi | 167 |
| hacim | 133 |
| rr | 33 |
| veri | 18 |
| stop_uzak | 15 |
| hedef_yok | 3 |
| htf | 3 |
| likidite | 3 |
| sinyal | 1 |

Sinyal günü (tekrar dahil): yapı 1, kontrol 4, eski kart 7191. Eski kart yalnız RAPOR_32 önbelleğinin 'simdi_al' dediği ya da önbellekte olmayan günlerde yeniden hesaplandı (7191 hisse-gün; 0 hata); diğer günlerde aynı fonksiyonun aynı veriyle verdiği sonuç kullanıldı.

## Elle kontrol

YKBNK.IS, sinyal 06.01.2023 (tek ana sinyal): haftalık yapı yükseliş; kırılım BOS; talep bölgesi 9,173 – 9,568 (düzeltilmiş
fiyat); o gün açılış 9,278, düşük 8,830 (bölge altına iğne: likidite süpürmesi), kapanış 9,445 (yeşil, gün aralığının üst
yarısında); hacim önceki 20 günün ortalamasının 1,23 katı. Zarar kes = 9,173 − 0,25 × ATR 0,459 = 9,058 → fiyat adımıyla
9,06; TP1 10,27 (üstteki ilk teyitli tepe), R/Ö 2,14. Ertesi gün açılış 9,603'te giriş, aynı gün düşük 8,733 ≤ 9,06 →
zarar kesten çıkış; net %−6,14 (maliyet dahil), XU100'e göre %−1,87. Betikle aynı.

## Yorum

Şartlar birlikte neredeyse hiç oluşmadı: 9 yılda tarihsel likit-50 evreninde bölgeye ilk dönüş yaklaşık 1.130 kez oldu,
bunların 939'unda teyit mumu yoktu (fiyat bölgeye çoğunlukla kırmızı mumla iner), 133'ünde hacim yetmedi. Sonuç tek işlem;
sinyal hakkında hiçbir şey söylenemez. Ön kayda göre şartlar gevşetilmez; Özet'te kısa vade kararını eski kart vermeye
devam eder, yapı motoru kartın altında "Yapı" satırı olarak (harita, karar değil) görünür. Eski kartın kendisi de bu
ölçümde endeksin gerisinde (doğrulama %−0,37); o da daha önce "kanıtsız" notluydu (RAPOR_28).

## Notlar

- Yalnız alım ölçüldü. Açığa satış (VİOP), ABD hissesi ve emtia ölçülmedi: panelde "ölçülmedi" yazar.
- Eşikler (pivot 3/2, bölge 0,25–1 ATR, hacim 1,2×, zarar kes 0,5–2,5 ATR, R/Ö ≥ 2) ölçümden önce yazıldı; sonuca bakılarak değiştirilmez.
- Hayatta kalma yanlılığı: evren o yılın listesi, ama veri yalnız bugün hâlâ veri veren hisseler için var.
- Fikir kullanıcının "kurumsal yapı" isteğinden doğdu; BOS/CHoCH, süpürme ve destekten alım daha önce tek başına tutmamıştı (RAPOR_6, RAPOR_24–28).
