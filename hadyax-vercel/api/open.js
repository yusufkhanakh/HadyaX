import crypto from 'node:crypto';
import { CASES, MULTS } from '../lib/config.js';
import { sql } from '../lib/db.js';
import { authed, dbFail } from '../lib/auth.js';
import { n } from '../lib/util.js';

function pickMult() {
  const total = MULTS.reduce((s, m) => s + m[1], 0);
  let r = crypto.randomInt(total);
  for (const [mult, w] of MULTS) { if (r < w) return mult; r -= w; }
  return MULTS[0][0];
}

export default async function handler(req, res) {
  const a = await authed(req, res);
  if (!a) return;
  try {
    const c = CASES.find((x) => x.id === a.body.case);
    if (!c) return res.status(200).json({ ok: false, error: 'Kreyt topilmadi' });
    const mult = pickMult();
    const win = Math.floor(c.price * mult);
    // Narxni ayirish va yutuqni qo'shish — bitta atomik so'rov
    const rows = await sql`
      UPDATE users SET coins = coins - ${c.price}::bigint + ${win}::bigint
      WHERE id = ${a.user.id}::bigint AND coins >= ${c.price}::bigint
      RETURNING coins`;
    if (!rows.length) return res.status(200).json({ ok: false, error: 'Coin yetarli emas' });
    res.status(200).json({ ok: true, mult, amount: win, coins: n(rows[0].coins) });
  } catch (e) { dbFail(res, e); }
}
