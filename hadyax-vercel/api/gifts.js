import { getGifts } from '../lib/tg.js';
import { cfg } from '../lib/config.js';

export default async function handler(req, res) {
  if (!cfg.TOKEN) return res.status(500).json({ ok: false, error: 'BOT_TOKEN sozlanmagan' });
  try {
    const gifts = await getGifts();
    res.setHeader('Cache-Control', 'public, s-maxage=300, stale-while-revalidate=900');
    res.status(200).json({ ok: true, gifts, coins_per_star: cfg.COINS_PER_STAR });
  } catch (e) {
    console.error(e);
    res.status(200).json({ ok: false, gifts: [], error: 'Giftlarni yuklab bo\'lmadi' });
  }
}
