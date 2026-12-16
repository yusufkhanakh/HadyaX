# HadyaX — Vercel uchun Telegram bot + mini-ilova

Google'dan hech narsa qidirish shart emas. Faqat shu qadamlarni bajaring.

## 1) Kodni Vercel'ga joylash
1. https://github.com saytida (bepul) yangi repository oching, masalan `hadyax`.
2. Shu papkadagi **hamma fayl va papkalarni** (`api`, `lib`, `public`, `package.json`, `vercel.json`) repository'ga sudrab tashlang ("Add file" -> "Upload files").
3. https://vercel.com ga GitHub orqali kiring -> **Add New -> Project** -> `hadyax` ni tanlang -> **Deploy**.

## 2) Baza ulash (coinlar saqlanadigan joy, bepul)
Vercel'da loyihangizni oching -> **Storage** -> **Create Database** -> **Neon (Postgres)** -> Free -> **Connect Project**.
`DATABASE_URL` o'zi qo'shiladi.

## 3) Bot tokenini kiritish
Loyiha -> **Settings -> Environment Variables** -> yangi qo'shing:
- Name: `BOT_TOKEN`  Value: @BotFather bergan token

Keyin **Deployments** -> oxirgisining yonidagi `...` -> **Redeploy**.

## 4) Botni yoqish (bir marta)
Brauzerda oching: `https://SIZNING-LOYIHA.vercel.app/api/setup`
"Tayyor!" yozuvi chiqsa, bot ishlayapti. Telegramda botga `/start` yuboring.

Agar `/api/setup` kirishda Vercel login so'rasa: Settings -> **Deployment Protection** -> **Vercel Authentication** ni o'chiring (Disabled).

## Qoidalar
- Hamma 0 coin bilan boshlaydi. Faqat admin @Yusufxonpro1 da 10 000 000 coin bor va u istalgan odamga coin bera oladi (ilovadagi "Admin" bo'limi yoki `/give @username 5000`).
- Coin ishlash: tanga bosish (kuniga 400 ta, Toshkent vaqti bilan yarim tunda yangilanadi), kunlik bonus, do'st chaqirish.
- Giftlar: Telegramning haqiqiy giftlari. **Coin bilan** yoki **Stars bilan** (to'lov Telegramning o'zida) olinadi.

## MUHIM: giftlar uchun Stars
Gift botning o'z Stars balansidan yuboriladi. Stars bilan sotib olingan to'lovlar botning balansiga tushadi va gift shu orqali yuboriladi.
Coin bilan olinadigan giftlar uchun bot balansida Stars bo'lishi kerak: Telegramda @BotFather -> botingiz -> Balance (yoki Stars bilan bir-ikkita gift sotib olib, balansni to'ldiring).
Gift yuborilmasa: coin avtomatik qaytariladi, Stars to'lovi esa qaytarib beriladi.

## Sozlamalar (ixtiyoriy, Environment Variables)
| Nomi | Standart | Ma'nosi |
|---|---|---|
| `TAP_LIMIT` | 400 | kuniga bosish limiti |
| `COINS_PER_STAR` | 100 | 1 Star = necha coin (gift narxi) |
| `STARS_MARKUP_PCT` | 0 | Stars narxiga ustama, foizda |
| `REF_INVITER` / `REF_FRIEND` | 1000 / 300 | do'st chaqirgan / chaqirilgan oladigan coin |
| `ADMIN_USERNAME` | Yusufxonpro1 | admin username |
| `ADMIN_ID` | — | xavfsizroq: admin Telegram ID raqami (bo'lsa username emas, shu tekshiriladi) |
| `ADMIN_COINS` | 10000000 | adminning boshlang'ich balansi |

Kreyt narxlari va mukofotlari: `lib/config.js`.
