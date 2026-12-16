import { cfg, CASES, MULTS } from '../lib/config.js';
import { sql } from '../lib/db.js';
import { authed, upsertUser, isAdmin, dbFail } from '../lib/auth.js';
import { botUsername } from '../lib/tg.js';
import { dayInfo, n } from '../lib/util.js';

export default async function handler(req, res) {
  const a = await authed(req, res);
  if (!a) return;
  try {
    const { user } = a;
    await upsertUser(user);
    const [row] = await sql`SELECT coins, invited, last_daily, tap_day, tap_count FROM users WHERE id = ${user.id}::bigint`;
    const { day, resetIn } = dayInfo();
    let bot = '';
    try { bot = await botUsername(); } catch {}
    const dailyLeft = Math.max(0, Math.ceil((n(row.last_daily) + 86400e3 - Date.now()) / 1000));
    res.status(200).json({
      ok: true,
      coins: n(row.coins),
      admin: isAdmin(user),
      name: user.first_name || '',
      invited: row.invited,
      daily_left: dailyLeft,
      tap_limit: cfg.TAP_LIMIT,
      tap_count: row.tap_day === day ? row.tap_count : 0,
      reset_in: resetIn,
      ref_link: bot ? `https://t.me/${bot}?start=ref_${user.id}` : '',
      ref_inviter: cfg.REF_INVITER,
      ref_friend: cfg.REF_FRIEND,
      cases: CASES,
      mults: MULTS.map((m) => m[0]),
    });
  } catch (e) { dbFail(res, e); }
}
