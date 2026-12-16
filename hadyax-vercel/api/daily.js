import crypto from 'node:crypto';
import { cfg } from '../lib/config.js';
import { sql } from '../lib/db.js';
import { authed, dbFail } from '../lib/auth.js';
import { n } from '../lib/util.js';

export default async function handler(req, res) {
  const a = await authed(req, res);
  if (!a) return;
  try {
    const now = Date.now();
    const amount = cfg.DAILY_BONUS[crypto.randomInt(cfg.DAILY_BONUS.length)];
    const rows = await sql`
      UPDATE users SET coins = coins + ${amount}::bigint, last_daily = ${now}::bigint
      WHERE id = ${a.user.id}::bigint AND last_daily <= ${now - 86400e3}::bigint
      RETURNING coins`;
    if (!rows.length) return res.status(200).json({ ok: false, error: 'Hali erta, keyinroq keling' });
    res.status(200).json({ ok: true, amount, coins: n(rows[0].coins) });
  } catch (e) { dbFail(res, e); }
}
