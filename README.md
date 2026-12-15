# HadyaX Telegram bot

## Ishga tushirish (3 qadam)
1. `.env` faylini oching, `BOT_TOKEN=` dan keyin @BotFather bergan tokenni yozing.
2. Terminalda: `python run.py`
3. Tamom. Skript o'zi kutubxonalarni o'rnatadi, HTTPS manzil (Cloudflare tunnel) ochadi,
   botni va mini-ilovani ishga tushiradi, menyu tugmasini ham o'zi sozlaydi.

(O'z domeningiz bo'lsa `.env` ichida `WEBAPP_URL=https://domen.uz` deb yozing — tunnel ochilmaydi.)

## Qoidalar
- Oddiy foydalanuvchi **0 coin** bilan boshlaydi. Boshlang'ich balans faqat admin @Yusufxonpro1 da.
- Coin olish yo'llari: admin beradi, kunlik bepul sovg'a, do'st chaqirish (+5000, do'st +1000).
- Coin sarflash: kreytlar (Starter, Rare, Epic, Legendary) va haqiqiy Telegram giftlari.
- Admin: ilovadagi "Admin" bo'limi yoki `/give @username 50000`.

## Muhim
Haqiqiy giftlarni bot o'zining Telegram Stars balansidan yuboradi (BotFather → bot → Balance).
Stars bo'lmasa gift yuborilmaydi va coin avtomatik qaytariladi.
Tunnel manzili har ishga tushirishda o'zgaradi — doimiy ishlashi uchun VPS + domen ishlating.
Sozlamalar (kreyt narxlari, mukofotlar, referal summasi) `bot.py` tepasida.
