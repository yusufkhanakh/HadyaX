import { sql } from '../lib/db.js';
import { authed, dbFail } from '../lib/auth.js';
import { findGift, tg } from '../lib/tg.js';
import { n } from '../lib/util.js';

// Coin evaziga haqiqiy Telegram gift yuborish (bot o'z Stars balansidan to'laydi)
export default async function handler(req, res) {
  const a = await authed(req, res);
  if (!a) return;
  try {
    const gift = await findGift(a.body.gift_id);
    if (!gift) return res.status(200).json({ ok: false, error: 'Bu gift hozir mavjud emas' });
    const uid = a.user.id;
    const spent = await sql`
      UPDATE users SET coins = coins - ${gift.coins}::bigint
      WHERE id = ${uid}::bigint AND coins >= ${gift.coins}::bigint RETURNING coins`;
    if (!spent.length) return res.status(200).json({ ok: false, error: 'Coin yetarli emas' });
    try {
      await tg('sendGift', { user_id: uid, gift_id: gift.id, text: 'HadyaX dan sovg\'a' });
    } catch (e) {
      console.error('sendGift:', e.message);
      const back = await sql`UPDATE users SET coins = coins + ${gift.coins}::bigint WHERE id = ${uid}::bigint RETURNING coins`;
      return res.status(200).json({
        ok: false, coins: n(back[0].coins),
        error: 'Gift hozir yuborilmadi (botda Stars yetarli emas). Coin qaytarildi.',
      });
    }
    res.status(200).json({ ok: true, coins: n(spent[0].coins) });
  } catch (e) { dbFail(res, e); }
}
