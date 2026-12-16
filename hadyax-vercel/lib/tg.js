import crypto from 'node:crypto';
import { cfg } from './config.js';

export async function tg(method, params = {}) {
  const r = await fetch(`https://api.telegram.org/bot${cfg.TOKEN}/${method}`, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(params),
  });
  const j = await r.json();
  if (!j.ok) {
    const e = new Error(j.description || 'Telegram xatosi');
    e.code = j.error_code;
    throw e;
  }
  return j.result;
}

export const webhookSecret = () =>
  crypto.createHash('sha256').update('hadyax:' + cfg.TOKEN).digest('hex').slice(0, 48);

let me = null;
export async function botUsername() {
  if (process.env.BOT_USERNAME) return process.env.BOT_USERNAME.replace('@', '');
  if (!me) me = await tg('getMe');
  return me.username;
}

// ---- Haqiqiy Telegram giftlari (5 daqiqa keshlanadi) ----
let cache = { t: 0, list: [] };
export async function getGifts(force = false) {
  if (!force && cache.list.length && Date.now() - cache.t < 300_000) return cache.list;
  const res = await tg('getAvailableGifts');
  const list = (res.gifts || [])
    .filter((g) => g.remaining_count === undefined || g.remaining_count > 0)
    .sort((a, b) => a.star_count - b.star_count)
    .map((g) => ({
      id: String(g.id),
      stars: g.star_count,
      coins: g.star_count * cfg.COINS_PER_STAR,
      kind: g.sticker.is_animated ? 'tgs' : g.sticker.is_video ? 'webm' : 'webp',
      file: g.sticker.file_id,
      thumb: g.sticker.thumbnail?.file_id || null,
      limited: g.total_count != null,
      remaining: g.remaining_count ?? null,
      total: g.total_count ?? null,
    }));
  cache = { t: Date.now(), list };
  return list;
}

export async function findGift(id) {
  let list = await getGifts();
  let g = list.find((x) => x.id === String(id));
  if (!g) {
    list = await getGifts(true);
    g = list.find((x) => x.id === String(id));
  }
  return g || null;
}
