# Telegram bildirimi: kurulum (adım adım)

**Akşam tablosu ("Şarta en yakın hisseler", 25.12.2026):** 1–5. adımları bitirmen yeter; her iş günü akşam görevinden sonra tek mesaj gelir.
Şimdi denemek için `python -m bildirim --tablo-gonder`, kapatmak için `python -m bildirim --tablo-gonderim kapat`. Aşağıdaki 8. adım yalnız önceki
motorun olay bildirimlerini açar; tablo için gerekmez.

Akşam görevi her iş günü kapanıştan sonra olayları bulur ve `bildirim_defteri.csv`'ye yazar. **Gerçek gönderim
kapalıdır**; aşağıdaki adımları bitirip kendin açmadıkça Telegram'a mesaj gitmez. Bot anahtarını kimseyle paylaşma,
sohbete yapıştırma. Depo herkese açık: anahtar yalnız bilgisayardaki tek bir dosyada durur.

1. **Botu oluştur.** Telegram'da `@BotFather`'a yaz → `/newbot` → bota bir ad ve `_bot` ile biten bir kullanıcı adı
   ver. BotFather sana `123456789:ABC...` biçiminde bir anahtar verir.
2. **Anahtarı dosyaya yaz.** Not Defteri'ni aç, yalnız anahtarı tek satır olarak yapıştır (başka hiçbir şey yazma).
   Dosya → Farklı Kaydet → klasör: `yatırım paneli uygulaması` (ana klasör, `bildirim.py`'nin yanı) → Kayıt türü:
   **Tüm Dosyalar** → dosya adı: `telegram_anahtar.txt` → Kodlama: UTF-8 → Kaydet.
3. **Depo dışında olduğunu doğrula.** PowerShell'de ana klasörde:
   `git check-ignore -v telegram_anahtar.txt` → `.gitignore:...:telegram*.txt  telegram_anahtar.txt` yazmalı.
   `git status` listesinde `telegram_anahtar.txt` **görünmemeli**.
4. **Bota bir mesaj yaz.** Telegram'da kendi botunu aç, `merhaba` yaz.
5. **Sohbet numarasını kaydet.** `python -m bildirim --sohbet-bul` → numara `telegram_ayar.json`'a yazılır
   (bu dosya da depo dışında).
6. **Denetle.** `python -m bildirim --durum` → "Anahtar dosyası: var, biçim doğru", "Git dışında mı: evet",
   "Sohbet numarası: kayıtlı". Anahtar ekrana hiç yazılmaz.
7. **Deneme mesajı (isteğe bağlı).** `python -m bildirim --deneme-mesaji` → telefonuna tek bir deneme mesajı gelir.
8. **Gönderimi aç (onaydan sonra).** `python -m bildirim --gonderim ac`. Kapatmak için `--gonderim kapat`.

Takip listesi: `takip.csv`'de elde kalan hisseler. Başka hisse eklemek için `telegram_ayar.json`'daki
`"takip_ek": ["BIMAS", "KCHOL"]` listesine yaz.

Kurallar: yalnız kapanmış günlük mum; günde en fazla 5 mesaj; aynı olay tekrar gitmez (aynı hissede aynı tür olay
7 gün içinde, aynı seviye 30 gün içinde), bir hisseye günde tek mesaj; olay yoksa mesaj yok. Her bildirim ve 10 işlem
günü sonra ne olduğu `bildirim_defteri.csv`'ye yazılır. Örnek mesajlar: `python -m bildirim --ornek BIMAS KCHOL TUPRS`.

Anahtar ele geçtiyse: BotFather → `/revoke` ile anahtarı iptal et, yenisini dosyaya yaz.

Yatırım tavsiyesi değildir.
