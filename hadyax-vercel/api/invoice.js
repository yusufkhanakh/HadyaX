import { cfg } from '../lib/config.js';
import { authed, dbFail } from '../lib/auth.js';
import { findGift, tg } from '../lib/tg.js';

// Telegram Stars bilan to'g'ridan-to'g'ri sotib olish: foydalanuvchi Telegramning o'zida to'laydi
export default async function handler(req, res) {
  const a = await authed(req, res);
  if (!a) return;
  try {
    const gift = await findGift(a.body.gift_id);
    if (!gift) return res.status(200).json({ ok: false, error: 'Bu gift hozir mavjud emas' });
    const amount = Math.max(1, Math.ceil(gift.stars * (1 + cfg.STARS_MARKUP_PCT / 100)));
    const link = await tg('createInvoiceLink', {
      title: 'Telegram gift',
      description: `${gift.stars} Stars qiymatidagi gift chatingizga yuboriladi`,
      payload: `g:${gift.id}`,
      currency: 'XTR',
      prices: [{ label: 'Gift', amount }],
    });
    res.status(200).json({ ok: true, link, amount });
  } catch (e) { dbFail(res, e); }
}
