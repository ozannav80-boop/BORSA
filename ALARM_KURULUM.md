# Fiyat alarmı: kurulum (bir kez, yaklaşık 10 dakika)

Bilgisayarın **kapalıyken de çalışır**: fiyata GitHub'ın bilgisayarı bakar, haber Telegram'dan gelir. Ücretsizdir.
Anahtarı ve sohbet numarasını kimseyle paylaşma, sohbete ya da depodaki bir dosyaya yazma (depo herkese açık).

1. **Botu oluştur ve sohbet numaranı bul.** `TELEGRAM_KURULUM.md` içindeki 1–5. adımlar. Sonunda elinde iki şey olur:
   botun anahtarı (`telegram_anahtar.txt`) ve sohbet numaran (`telegram_ayar.json` içindeki `sohbet_no`).
2. **İkisini GitHub'ın gizli kutusuna koy.** https://github.com/ozannav80-boop/BORSA/settings/secrets/actions →
   **New repository secret**:
   - Name: `TELEGRAM_ANAHTAR`, Secret: botun anahtarı → **Add secret**
   - Name: `TELEGRAM_SOHBET`, Secret: sohbet numaran → **Add secret**
3. **Dene.** Telegram'da botuna `THYAO 350` yaz. Sonra https://github.com/ozannav80-boop/BORSA/actions →
   soldan **Fiyat alarmı** → **Run workflow**. Bir iki dakika içinde bottan "Kuruldu" cevabı gelmeli.

## Kullanım (Telegram'dan)
- `THYAO 350`, `gram altın 6500`, `bitcoin 45000`: alarm kurar. Hedef şimdiki fiyatın üstündeyse "çıkarsa", altındaysa "inerse" haber verir.
- `liste`: alarmların. `sil 2`: 2 numaralıyı siler. `sil hepsi`: hepsini siler.
- Botun sabitlediği "Fiyat alarmların" mesajını **silme**: listen orada durur.

## Bilmen gerekenler
- Kontrol en sık 5 dakikada birdir. GitHub yoğunken gecikebilir ya da bir turu atlayabilir; Borsa İstanbul fiyatı da yaklaşık 15 dakika
  gecikmelidir. **Zarar kes emri yerine geçmez**; o emri aracı kurumunda ver.
- İki kontrol arasında hedefe değip dönen fiyat da yakalanır (5 dakikalık en yüksek ve en düşüğe bakılır).
- Haber verilen alarm listeden düşer; aynı alarmı istersen yeniden yaz.
- Depoda 60 gün hiç hareket olmazsa GitHub zamanlayıcıyı kapatır; Actions sayfasından tek tıkla açılır.
- Durdurmak için: Actions → Fiyat alarmı → sağ üstte **···** → **Disable workflow**.

Yatırım tavsiyesi değildir.
