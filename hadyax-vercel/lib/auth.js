import crypto from 'node:crypto';
import { cfg } from './config.js';
import { init, sql } from './db.js';

export function verifyInitData(initData) {
  if (!initData || typeof initData !== 'string') return null;
  const p = new URLSearchParams(initData);
  const hash = p.get('hash');
  if (!hash) return null;
  p.delete('hash');
  const check = [...p.entries()].map(([k, v]) => `${k}=${v}`).sort().join('\n');
  const secret = crypto.createHmac('sha256', 'WebAppData').update(cfg.TOKEN).digest();
  const calc = crypto.createHmac('sha256', secret).update(check).digest('hex');
  const a = Buffer.from(calc);
  const b = Buffer.from(hash);
  if (a.length !== b.length || !crypto.timingSafeEqual(a, b)) return null;
  const age = Date.now() / 1000 - Number(p.get('auth_date') || 0);
  if (age > 86400) return null;
  try { return JSON.parse(p.get('user')); } catch { return null; }
}

export function isAdmin(u) {
  if (cfg.ADMIN_ID) return String(u.id) === String(cfg.ADMIN_ID);
  return (u.username || '').toLowerCase() === cfg.ADMIN_USERNAME;
}

// Barcha API'lar uchun umumiy kirish: POST + imzo tekshiruvi
export async function authed(req, res) {
  if (req.method !== 'POST') { res.status(405).json({ ok: false, error: 'POST kerak' }); return null; }
  if (!cfg.TOKEN) { res.status(500).json({ ok: false, error: 'BOT_TOKEN sozlanmagan' }); return null; }
  const body = typeof req.body === 'string' ? JSON.parse(req.body || '{}') : (req.body || {});
  const user = verifyInitData(body.initData);
  if (!user) { res.status(401).json({ ok: false, error: 'Ilovani Telegram ichidan oching' }); return null; }
  try { await init(); } catch (e) { dbFail(res, e); return null; }
  return { user, body };
}

export function dbFail(res, e) {
  console.error(e);
  const msg = e.message === 'NO_DB'
    ? 'Baza ulanmagan (Vercel > Storage > Neon Postgres)'
    : 'Server xatosi, birozdan keyin urinib ko\'ring';
  res.status(500).json({ ok: false, error: msg });
}

export async function upsertUser(u, refBy = null) {
  const name = [u.first_name, u.last_name].filter(Boolean).join(' ');
  const start = isAdmin(u) ? cfg.ADMIN_COINS : 0;
  const rows = await sql`
    INSERT INTO users (id, username, name, coins, ref_by)
    VALUES (${u.id}::bigint, ${u.username ?? null}::text, ${name}::text, ${start}::bigint, ${refBy}::bigint)
    ON CONFLICT (id) DO UPDATE SET username = EXCLUDED.username, name = EXCLUDED.name
    RETURNING (xmax = 0) AS inserted`;
  return rows[0].inserted === true;
}

export async function findUser(target) {
  const t = String(target || '').trim().replace(/^@/, '');
  if (!t) return null;
  const rows = /^\d+$/.test(t)
    ? await sql`SELECT * FROM users WHERE id = ${t}::bigint`
    : await sql`SELECT * FROM users WHERE lower(username) = ${t.toLowerCase()}::text`;
  return rows[0] || null;
}
