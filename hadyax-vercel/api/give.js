import { sql } from '../lib/db.js';
import { authed, dbFail, findUser, isAdmin } from '../lib/auth.js';
import { tg } from '../lib/tg.js';
import { n } from '../lib/util.js';

export default async function handler(req, res) {
  const a = await authed(req, res);
  if (!a) return;
  try {
    if (!isAdmin(a.user)) return res.status(403).json({ ok: false, error: 'Ruxsat yo\'q' });
    const u = await findUser(a.body.target);
    const amount = Math.trunc(Number(a.body.amount));
    if (!u) return res.status(200).json({ ok: false, error: 'Foydalanuvchi topilmadi (u botga /start bosishi kerak)' });
    if (!Number.isFinite(amount) || amount === 0) return res.status(200).json({ ok: false, error: 'Miqdorni kiriting' });
    const rows = await sql`UPDATE users SET coins = GREATEST(0, coins + ${amount}::bigint) WHERE id = ${u.id}::bigint RETURNING coins`;
    if (amount > 0) { try { await tg('sendMessage', { chat_id: Number(u.id), text: `Admin sizga ${amount.toLocaleString('en-US')} coin berdi.` }); } catch {} }
    res.status(200).json({ ok: true, coins: n(rows[0].coins), user: u.username || String(u.id) });
  } catch (e) { dbFail(res, e); }
}
