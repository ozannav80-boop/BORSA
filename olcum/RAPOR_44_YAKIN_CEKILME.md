# RAPOR 44: Yakın geri çekilme planı (22.12.2026)

**Sonuç: GEÇMEDİ.** Plan ekranda yalnız "gözlem" olarak duruyor; kararı, canlı defteri ve asıl planları değiştirmiyor.

**Neden yapıldı?** TUPRS 351 iken motorun geri çekilme planı 320,25'teydi (%9 aşağıda). Arada 336,25–343 ara desteği vardı ama motor yalnız orta ve güçlü desteğe plan kuruyordu.

**Plan:** Fiyatın 0,5–2 günlük olağan hareket altındaki ara desteğe inip o gün yükselerek kapanış; giriş ertesi açılış; stop desteğin altında; satışın yarısı ilk, yarısı ikinci
orta/güçlü dirençte; en çok 20 gün; masraf dahil. Kural ve geçme şartı sonuçtan önce kaydedildi (PLAN.md 54, commit e6657df ve 097bd62).

| Dönem | İşlem | Kazanan | 1 lira riske ortalama | Rastgele günde alım | Fark | %90 aralık |
|---|---:|---:|---:|---:|---:|---|
| 2018–2023 | 227 | %43 | −0,005 | +0,06 | −0,06 | −0,17 / +0,17 |
| 2024 – 10.12.2025 | 66 | %49 | +0,20 | +0,15 | +0,05 | −0,06 / +0,46 |
| Son 12 ay | 43 | %49 | +0,19 | +0,13 | +0,06 | −0,20 / +0,58 |

Şart üç dönemde de kazanç ve rastgeleden en az 0,10 iyi olmaktı; hiçbir dönemde bu fark yok, ilk dönemde kazanç da yok.

**İki deneme yapıldı, ikisi de burada:** İlk tanımda (T12) plan yalnız ertesi gün geçerliydi; 11 / 5 / 2 işlem çıktı, "karar verilemez" (ortalamalar −0,15 / −0,53 / −1,03).
İkincide (T12b) plan 10 gün geçerli kaldı; tablo budur. Üçüncü tanım denenmeyecek.

**Sınırlar:** Son iki dönemin artısı sıfırdan ayırt edilemiyor. Sınav yalnız güçlü hisselerde (güç ≥ 67) yapıldı; ekranda plan, ana yönü yukarı olan daha zayıf hisselerde de görünebilir.
Bugün borsadan çıkmış hisseler veride yok.

Tekrar: `python -m olcum.yakin_cekilme_testi` (T12b), `python -m olcum.yakin_cekilme_testi 1` (T12). Yatırım tavsiyesi değildir.
