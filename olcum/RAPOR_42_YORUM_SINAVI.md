# Rapor 42: BOS gerekli mi, okuma yanlışları, yorum cümlelerinin sınavı

Üretim: 22.12.2026 · betik `python -m olcum.yorum_testi` · ön kayıt `a71c3e8` (PLAN.md 52). Yatırım tavsiyesi değildir.

## 1. BOS / CHoCH gerekli mi?

Karar için gerekli değil. Klasik teknikteki "tepe ve dipler yükseliyor mu, son tepe aşıldı mı" sorusunun yeni adıdır. Terimleri yayan akım (ICT / "akıllı para") bireysel eğitim çevresinden çıkmıştır; bankaların bu etiketlerle
işlem yaptığını gösteren bağımsız bir kanıt bulamadım. Bu projede RAPOR_6'da ölçüldü: yukarı BOS'tan sonraki 10 günde endekse göre +0,11 / −0,62 / −1,08 puan; hiçbir türü kanıtlı değil.

- **Kaldı:** grafikte kapalı bir katman ve yapının sade açıklaması ("tepeler alçalıyor").
- **Çıktı:** teknik uyum puanındaki küçük payı. Karara zaten hiç girmiyordu.

## 2. Bulunan okuma yanlışları (ham mumdan bağımsız sayım)

| Yanlış | Ne kadar | Şimdi |
|---|---|---|
| Direnç için üstten, destek için alttan gelişler de sayılıyordu. KCHOL 188,60–190,90: "17 kez gelmiş, 6 kez dönmüş" yazıyordu; alttan 5 kez denenmiş, hiç dönmemişti | 390 bölgenin %76'sı | Yalnız kendi yönünden denemeler; döndü ve geçti ayrı |
| Son 5 gündeki gelişler sayılmıyordu | 390 bölgenin 90'ı | Sayılıyor, "sonucu henüz belli değil" yazıyor |
| "N gündür 50 günlük ortalamanın altında" ekrandakinden başka tür ortalamayla sayılıyordu (AEFES 68 yerine 92 gün) | 238 cümlenin 97'si | Aynı ortalama; yeniden sayımda 0 yanlış |
| "Haftalık grafikte de dönüş yeri" hemen her bölgeye yazılıyordu | bölgelerin %70'i | Yalnız dönüş gerçekten bölgenin içindeyse (%54) |
| Tepeler aynı yerdeyken "tepe ve dipler yükseliyor" deniyordu (AEFES 15,69 ve 15,70) | 5 hisse | "Tepeler aynı yerde takılıyor" |
| "Altında kapanırsa" denen yer fiyattan çok uzaktı (DOAS 103,90 iken 71,65) | 198 yorumun 16'sı | Yakındaki bölgenin altı; yoksa "altta yakın destek yok" |
| Hedef eşiğin hemen üstündeydi (BIMAS 390 → 392,50) | seyrek | "Yeri dar" diye yazılıyor |

Doğru çıkanlar: günlük değişim, 200 günlük uzaklık, hacim katı, endeks farkı ve ortalama sıralaması cümlelerinde yanlış yok. Tepe/dip noktalarının 1.200'ü, etiketlerinin 900'ü doğru.
**"Güçlü" bölge** hâlâ keskin bir çizgi demek değil: 68 güçlü bölgenin 39'undan fiyat bir yılda en az 8 kez geçmiş. Ağırlıklar PLAN.md 51 gereği değiştirilmedi; böyle bölgelerde bu artık yazıyor.

## 3. Koşullu cümleler tutuyor mu (T10a, T10b)

Şart gerçekleştikten sonra 20 günde hedef, iptalden önce görüldü mü? Parantezde aynı uzaklıkların rastgele bir gündeki payı. Geçmek için üç dönemde de en az 3 puan fark gerekiyordu.

| Cümle | 2018–2023 | 2024–2025 | Son bir yıl | Sonuç |
|---|---|---|---|---|
| "X altında kapanırsa sonraki destek Y" | %55,7 (%52,1), n=3525 | %56,7 (%58,1), n=1581 | %61,8 (%62,4), n=688 | geçmedi |
| "X üstünde hacimli kapanış gelirse Y" | %73,0 (%71,0), n=3067 | %72,8 (%70,0), n=1104 | %74,5 (%66,0), n=376 | geçmedi |
| aynısı, hacim şartı olmadan (yalnız tarif) | %71,4 (%69,4), n=4164 | %70,7 (%69,0), n=1577 | %70,5 (%65,6), n=577 | geçmedi |

Yukarı cümle kıl payı kaldı (+2,0 / +2,8 / +8,5); şart sonradan gevşetilmedi. Aşağı cümle rastgeleden farksız. Bu yüzden yorum artık "gündeme gelir" ve "yer açılır" yerine "bakacağım yer" diyor.

## 4. Yön sözleri tutuyor mu (T10c)

Sonraki 20 günde endekse göre getiri (puan): "alıcıdan yana" / "satıcıdan yana" → fark. Geçmek için üç dönemde de en az +0,50.

| Söz | 2018–2023 | 2024–2025 | Son bir yıl | Sonuç |
|---|---|---|---|---|
| ana yön | −0,00 / −1,57 → **+1,57** | −0,31 / −1,01 → **+0,71** | −1,44 / −3,92 → **+2,48** | geçti |
| kısa yön | +0,16 / −0,97 → **+1,13** | −0,16 / −1,29 → **+1,13** | −0,99 / −4,99 → **+4,00** | geçti |
| momentum | −0,02 / −0,74 → **+0,72** | −0,09 / −1,28 → **+1,18** | −1,87 / −4,12 → **+2,25** | geçti |
| hacim | −0,13 / −0,52 → **+0,39** | −0,06 / −1,11 → **+1,05** | −2,74 / −2,72 → **−0,02** | geçmedi |
| endekse göre güç | +0,23 / −0,95 → **+1,18** | −0,72 / −1,01 → **+0,29** | −0,83 / −4,06 → **+3,24** | geçmedi |
| günlük tepe ve dipler | −0,16 / −0,53 → **+0,38** | −0,30 / −0,94 → **+0,63** | −0,57 / −4,56 → **+3,99** | geçmedi |

**Bu projede yorumun işe yaradığı gösterilen ilk kısım budur.** Ama fark "alıcıdan yana" denenlerin kazanmasından değil, "satıcıdan yana" denenlerin geride kalmasından geliyor. Yani motor neyin alınacağını değil, **neden uzak durulacağını** iyi söylüyor.
Sınırlar: haftalık örnekler birbirine kısmen bağlıdır, sonraki 20 günler üst üste biner; dönemler bu projede önceden kullanılmıştır. Üç söz birbirinden bağımsız değildir (hepsi fiyatın son gidişini ölçer).

## 5. Puan: 77 / 100

Yorum 12 → 13 (ilk kez sınandı, üç sözü geçti, 97 yanlış cümle düzeldi). Grafik okuma 12'de kaldı: bulunan sayım yanlışları düzeldi ama önceki puan onları bilmeden verilmişti. Puanı motoru yazan verdi.
