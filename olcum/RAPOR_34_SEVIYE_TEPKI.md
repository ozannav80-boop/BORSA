# RAPOR_34 — Seviyelerin tepki gücü (17.12.2026)

Ön kayıt: PLAN.md madde 41 (commit 7db7798), ölçümden önce. Betik: `olcum/seviye_tepki_testi.py`. Evren: tarihsel likit-50 (117 hisse), düzeltilmiş veri, 2018 – 27.11.2026. Seviyeler panelin kendi haritası (`islem_plani.ortak_harita`, v2.1), her gün yalnız o güne kadarki veriyle.

**Soru:** Fiyat paneldeki bir seviyeye değince, aynı uzaklıktaki rastgele (sahte) bir seviyeye değdiğinden daha sık geri dönüyor mu?

**Tepki:** temastan sonraki 10 günde (sayım ertesi gün başlar), seviyenin 0,5 ATR ötesinde kapanmadan önce 1 ATR ters yöne gitmek. Aynı gün ikisi de olursa başarısız.

## Sonuç: GEÇMEDİ

Hiçbir grup iki dönemde birden şartı geçemedi: **panelin seviyeleri rastgele seviyeden belirgin daha iyi tepki vermiyor.**

Şart (her grup için): geliştirme ve doğrulamanın ikisinde de ≥ 300 temas, fark ≥ 5 puan, %90 aralığın alt ucu > 0, BH (q = 0,10) anlamlı.

### Geliştirme 2018–2022

Gerçek temas 27.233, sahte temas 6.112.

| Grup | Temas | Tepki | Kırıldı | Sonuçsuz | Sahte temas | Sahte tepki | Fark (puan) | %90 aralık | p | BH | Şart |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Tepe/dip | 16.376 | %51,2 | %44,0 | %4,9 | 2.404 | %50,5 | +0,7 | -1,2 … +2,6 | 0,279 | hayır | geçmez |
| Haftalık tepe/dip | 7.235 | %51,5 | %42,5 | %6,0 | 864 | %49,4 | +2,0 | -0,7 … +4,9 | 0,112 | hayır | geçmez |
| 50 günlük ortalama | 1.791 | %52,7 | %40,1 | %7,2 | 179 | %48,6 | +4,0 | -2,1 … +10,3 | 0,138 | hayır | geçmez |
| 200 günlük ortalama | 786 | %51,9 | %41,7 | %6,4 | 77 | %50,6 | +1,3 | -8,9 … +11,4 | 0,438 | hayır | geçmez |
| En çok işlem gören fiyat | 894 | %50,9 | %42,2 | %6,9 | 86 | %43,0 | +7,9 | -0,9 … +16,9 | 0,071 | hayır | geçmez |
| Yuvarlak sayı | 4.524 | %50,7 | %42,9 | %6,4 | 618 | %49,0 | +1,7 | -1,7 … +4,8 | 0,198 | hayır | geçmez |
| Kırılan destek | 5.329 | %48,0 | %45,1 | %6,9 | 619 | %50,1 | -2,1 | -6,0 … +2,0 | 0,793 | hayır | geçmez |
| Güçlü bölge | 21.292 | %51,0 | %44,5 | %4,4 | 3.421 | %49,3 | +1,8 | +0,3 … +3,2 | 0,025 | hayır | geçmez |
| Zayıf bölge | 5.941 | %47,3 | %51,5 | %1,2 | 2.691 | %48,1 | -0,8 | -2,5 … +1,0 | 0,765 | hayır | geçmez |
| Tümü | 27.233 | %50,2 | %46,0 | %3,7 | 6.112 | %48,8 | +1,5 | +0,3 … +2,6 | 0,024 | hayır | geçmez |

Yöne göre (bilgi): tepki oranı gerçek / sahte.

| Grup | Destek temas | Destek gerçek / sahte | Direnç temas | Direnç gerçek / sahte |
|---|---|---|---|---|
| Tepe/dip | 8.013 | %55,0 / %52,9 | 8.363 | %47,5 / %48,1 |
| Haftalık tepe/dip | 3.583 | %55,5 / %52,5 | 3.652 | %47,5 / %46,5 |
| 50 günlük ortalama | 893 | %55,8 / %50,0 | 898 | %49,6 / %47,4 |
| 200 günlük ortalama | 414 | %57,0 / %46,3 | 372 | %46,2 / %55,6 |
| En çok işlem gören fiyat | 469 | %52,7 / %42,3 | 425 | %48,9 / %44,1 |
| Yuvarlak sayı | 2.293 | %54,5 / %50,0 | 2.231 | %46,8 / %48,1 |
| Kırılan destek | 288 | %53,5 / %63,6 | 5.041 | %47,7 / %49,6 |
| Güçlü bölge | 9.904 | %55,3 / %51,6 | 11.388 | %47,3 / %47,5 |
| Zayıf bölge | 3.247 | %50,6 / %50,7 | 2.694 | %43,5 / %45,2 |
| Tümü | 13.151 | %54,1 / %51,2 | 14.082 | %46,6 / %46,6 |

### Doğrulama 2023–2024

Gerçek temas 11.174, sahte temas 1.813.

| Grup | Temas | Tepki | Kırıldı | Sonuçsuz | Sahte temas | Sahte tepki | Fark (puan) | %90 aralık | p | BH | Şart |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Tepe/dip | 6.694 | %51,4 | %45,8 | %2,9 | 646 | %48,8 | +2,6 | -1,0 … +5,8 | 0,114 | hayır | geçmez |
| Haftalık tepe/dip | 1.958 | %51,9 | %45,0 | %3,1 | 165 | %47,9 | +4,0 | -2,3 … +10,7 | 0,135 | hayır | geçmez |
| 50 günlük ortalama | 778 | %50,5 | %45,9 | %3,6 | 44 | %45,5 | +5,1 | -8,1 … +17,0 | 0,278 | hayır | geçmez |
| 200 günlük ortalama | 337 | %52,2 | %43,9 | %3,9 | 17 | %58,8 | -6,6 | -24,7 … +12,7 | 0,731 | hayır | geçmez |
| En çok işlem gören fiyat | 278 | %55,8 | %41,4 | %2,9 | 16 | %37,5 | +18,3 | -3,5 … +38,3 | 0,077 | hayır | geçmez |
| Yuvarlak sayı | 2.185 | %52,1 | %44,4 | %3,5 | 178 | %52,2 | -0,1 | -5,6 … +5,8 | 0,502 | hayır | geçmez |
| Kırılan destek | 2.440 | %50,8 | %45,2 | %4,1 | 180 | %48,9 | +1,9 | -5,3 … +8,9 | 0,325 | hayır | geçmez |
| Güçlü bölge | 8.798 | %50,9 | %46,5 | %2,6 | 939 | %52,2 | -1,3 | -4,2 … +1,7 | 0,772 | hayır | geçmez |
| Zayıf bölge | 2.376 | %47,1 | %52,3 | %0,6 | 874 | %48,7 | -1,7 | -4,9 … +1,6 | 0,799 | hayır | geçmez |
| Tümü | 11.174 | %50,1 | %47,7 | %2,2 | 1.813 | %50,5 | -0,4 | -2,7 … +1,7 | 0,634 | hayır | geçmez |

Yöne göre (bilgi): tepki oranı gerçek / sahte.

| Grup | Destek temas | Destek gerçek / sahte | Direnç temas | Direnç gerçek / sahte |
|---|---|---|---|---|
| Tepe/dip | 3.283 | %52,6 / %46,3 | 3.411 | %50,2 / %51,1 |
| Haftalık tepe/dip | 988 | %55,0 / %38,4 | 970 | %48,8 / %55,4 |
| 50 günlük ortalama | 395 | %51,1 / %60,0 | 383 | %49,9 / %33,3 |
| 200 günlük ortalama | 175 | %54,9 / %55,6 | 162 | %49,4 / %62,5 |
| En çok işlem gören fiyat | 139 | %56,8 / %0,0 | 139 | %54,7 / %60,0 |
| Yuvarlak sayı | 1.099 | %54,4 / %53,2 | 1.086 | %49,8 / %51,5 |
| Kırılan destek | 149 | %53,7 / %66,7 | 2.291 | %50,6 / %48,0 |
| Güçlü bölge | 4.088 | %52,6 / %49,0 | 4.710 | %49,5 / %54,5 |
| Zayıf bölge | 1.321 | %46,6 / %47,0 | 1.055 | %47,6 / %50,7 |
| Tümü | 5.409 | %51,1 / %47,9 | 5.765 | %49,1 / %52,9 |

### 2025 – veri sonu (yalnız bilgi)

Gerçek temas 10.524, sahte temas 1.505.

| Grup | Temas | Tepki | Kırıldı | Sonuçsuz | Sahte temas | Sahte tepki | Fark (puan) | %90 aralık | p | BH | Şart |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Tepe/dip | 7.119 | %51,8 | %44,8 | %3,4 | 584 | %48,5 | +3,3 | -0,2 … +6,8 | 0,058 | hayır | bilgi |
| Haftalık tepe/dip | 3.506 | %51,7 | %44,2 | %4,2 | 241 | %50,2 | +1,4 | -4,5 … +7,2 | 0,335 | hayır | bilgi |
| 50 günlük ortalama | 774 | %52,6 | %42,4 | %5,0 | 47 | %63,8 | -11,2 | -20,8 … -0,4 | 0,959 | hayır | bilgi |
| 200 günlük ortalama | 462 | %53,2 | %43,5 | %3,2 | 13 | %53,8 | -0,6 | -25,8 … +26,5 | 0,528 | hayır | bilgi |
| En çok işlem gören fiyat | 546 | %52,7 | %43,4 | %3,8 | 33 | %45,5 | +7,3 | -7,7 … +21,7 | 0,198 | hayır | bilgi |
| Yuvarlak sayı | 1.700 | %51,7 | %43,8 | %4,5 | 184 | %40,2 | +11,5 | +5,9 … +16,9 | 0,001 | evet | bilgi: şartı karşılardı |
| Kırılan destek | 2.463 | %53,8 | %41,3 | %4,8 | 155 | %48,4 | +5,4 | -2,3 … +12,9 | 0,129 | hayır | bilgi |
| Güçlü bölge | 8.684 | %51,1 | %45,7 | %3,2 | 841 | %45,2 | +5,9 | +3,0 … +8,8 | 0,001 | evet | bilgi: şartı karşılardı |
| Zayıf bölge | 1.840 | %47,4 | %52,1 | %0,5 | 664 | %43,8 | +3,6 | -0,8 … +7,7 | 0,084 | hayır | bilgi |
| Tümü | 10.524 | %50,4 | %46,8 | %2,7 | 1.505 | %44,6 | +5,9 | +3,5 … +8,3 | 0,001 | evet | bilgi: şartı karşılardı |

Yöne göre (bilgi): tepki oranı gerçek / sahte.

| Grup | Destek temas | Destek gerçek / sahte | Direnç temas | Direnç gerçek / sahte |
|---|---|---|---|---|
| Tepe/dip | 3.442 | %50,6 / %48,2 | 3.677 | %52,9 / %48,8 |
| Haftalık tepe/dip | 1.742 | %49,8 / %49,3 | 1.764 | %53,5 / %51,4 |
| 50 günlük ortalama | 373 | %50,4 / %66,7 | 401 | %54,6 / %60,0 |
| 200 günlük ortalama | 231 | %55,0 / %50,0 | 231 | %51,5 / %57,1 |
| En çok işlem gören fiyat | 272 | %50,4 / %35,0 | 274 | %55,1 / %61,5 |
| Yuvarlak sayı | 842 | %50,7 / %40,0 | 858 | %52,7 / %40,5 |
| Kırılan destek | 139 | %49,6 / %40,0 | 2.324 | %54,1 / %48,7 |
| Güçlü bölge | 4.038 | %50,1 / %46,0 | 4.646 | %51,9 / %44,4 |
| Zayıf bölge | 1.056 | %48,0 / %46,2 | 784 | %46,6 / %40,8 |
| Tümü | 5.094 | %49,7 / %46,1 | 5.430 | %51,1 / %43,0 |

## Sahte seviye seçimi

Deneme 2.188.513: o gün fiyat sahte seviyeye değmedi 782.138, yakınında (0,25 ATR) gerçek bölge olduğu için atıldı 1.396.945, kabul 9.430.
Temas olan denemeler içinde yakınında gerçek seviye olduğu için atılanların oranı: %99,3. Sahtesi bulunamayan gerçek temas: 39.501.

Not: harita çok yoğun (tepe/dip, ortalamalar, Bollinger, trend çizgisi, yuvarlak sayı, günlük pivot…); bu yüzden "yakınında hiç seviye olmayan" fiyat azdır ve sahte seviyeler haritanın boşluklarından gelir.

## Ek (bilgi, şart değil)

**Seviyeye ulaşma:** en yakın destek / direnç sonraki 10 günde görüldü mü.

| Uzaklık | Geliştirme 2018–2022 | Doğrulama 2023–2024 | 2025 – veri sonu (yalnız bilgi) |
|---|---|---|---|
| destek < 1 ATR | %79,1 (n 58.220) | %80,1 (n 22.992) | %83,4 (n 22.461) |
| destek 1–2 ATR | %45,3 (n 3.161) | %47,9 (n 1.250) | %54,2 (n 1.252) |
| destek 2–4 ATR | %20,3 (n 301) | %22,8 (n 114) | %24,6 (n 142) |
| destek ≥ 4 ATR | %25,0 (n 20) | %0,0 (n 21) | %13,8 (n 29) |
| direnc < 1 ATR | %89,3 (n 60.347) | %89,2 (n 23.883) | %86,1 (n 23.445) |
| direnc 1–2 ATR | %60,6 (n 1.177) | %57,3 (n 426) | %57,9 (n 354) |
| direnc 2–4 ATR | %25,5 (n 137) | %25,0 (n 56) | %27,1 (n 70) |
| direnc ≥ 4 ATR | %20,9 (n 43) | %0,0 (n 10) | %22,7 (n 22) |

Not: en yakın seviye çoğu gün 1 ATR'den yakın olduğu için ulaşma oranı yüksek görünür; bu seviyenin gücünü değil, haritanın yoğunluğunu gösterir.

**Kırılınca sıradaki seviye:** kırılış gününden sonraki 10 günde aynı haritanın bir sonraki bölgesine ulaşma.

| Dönem | Kırılan temas (sonraki bölge var) | Sıradakine ulaştı |
|---|---|---|
| Geliştirme 2018–2022 | 12.503 | %97,6 |
| Doğrulama 2023–2024 | 5.316 | %97,0 |
| 2025 – veri sonu (yalnız bilgi) | 4.887 | %97,6 |

Not: harita yoğun olduğu için sıradaki bölge genelde kırılan bölgenin hemen altında (üstünde) durur; bu oran "kırılırsa büyük düşüş" anlamına gelmez, yalnız bir sonraki çizgiye değildiğini söyler.

## Ne anlama geliyor

Fiyat paneldeki bir seviyeye değince yaklaşık yarı yarıya döndü, yarı yarıya kırdı. Aynı uzaklıktaki rastgele bir seviyede de oran neredeyse aynı. Destek tarafında küçük bir fark var ama şartı geçecek kadar büyük ve düzenli değil. 2025 – veri sonunda fark büyüdü (güçlü bölge, yuvarlak sayı); bu dönem daha önce görüldüğü için yalnız bilgi, canlı defterle izlenebilir. Ters ya da beklenmeyen bulgular kurala çevrilmez.

## Elle doğrulama

KCHOL 06.07.2026: destek bölgesi 187,87–187,87, ATR 4,87 (düzeltilmiş fiyat); o gün düşük 187,20 (≤ 187,87, temas). Tepki eşiği 192,74 (yüksek), kırılış eşiği 185,43 (kapanış). Betik: kirildi (2. gün); ham veriden yeniden hesap: kirildi (2. gün). Aynı.

## Sınırlar

- Hayatta kalma yanlılığı azaltıldı (o yılın likit-50'si) ama borsadan çıkmış hisselerin verisi yok.
- Bir bölge birden çok türe girebilir; türler birbirinden bağımsız değildir.
- 2025 – veri sonu daha önceki işlerde görüldü; yalnız bilgi.
- Kırılım tanımı ayrı bir oturumda değişiyorsa bu ölçüm bugünkü (v2.1) tanımla yapıldı.
- Harita kurulamayan gün: 0.

Yatırım tavsiyesi değildir.
