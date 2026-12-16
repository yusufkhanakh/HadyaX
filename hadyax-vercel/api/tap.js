import { cfg } from '../lib/config.js';
import { sql } from '../lib/db.js';
import { authed, dbFail } from '../lib/auth.js';
import { dayInfo, n } from '../lib/util.js';

// Kuniga eng ko'pi bilan TAP_LIMIT ta bosish. Hisob-kitob bazada, bitta atomik so'rovda.
export default async function handler(req, res) {
  const a = await authed(req, res);
  if (!a) return;
  try {
    const lim = cfg.TAP_LIMIT;
    const k = Math.max(1, Math.min(lim, Math.floor(Number(a.body.n)) || 1));
    const { day } = dayInfo();
    const rows = await sql`
      UPDATE users SET
        coins = coins + (CASE WHEN tap_day = ${day}::text
                              THEN LEAST(${lim}::int, tap_count + ${k}::int) - tap_count
                              ELSE LEAST(${lim}::int, ${k}::int) END),
        tap_count = CASE WHEN tap_day = ${day}::text
                         THEN LEAST(${lim}::int, tap_count + ${k}::int)
                         ELSE LEAST(${lim}::int, ${k}::int) END,
        tap_day = ${day}::text
      WHERE id = ${a.user.id}::bigint
      RETURNING coins, tap_count`;
    if (!rows.length) return res.status(200).json({ ok: false, error: 'Ilovani qayta oching' });
    res.status(200).json({ ok: true, coins: n(rows[0].coins), tap_count: rows[0].tap_count, tap_limit: lim });
  } catch (e) { dbFail(res, e); }
}
