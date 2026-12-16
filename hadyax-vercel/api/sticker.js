import { cfg } from '../lib/config.js';
import { getGifts, tg } from '../lib/tg.js';

const TYPES = { tgs: 'application/x-tgsticker', webm: 'video/webm', webp: 'image/webp', png: 'image/png' };

// Gift animatsiyalarini bot tokenini oshkor qilmasdan beradi (faqat gift ro'yxatidagi fayllar)
export default async function handler(req, res) {
  try {
    const f = String(req.query.f || '');
    if (!f) return res.status(400).end();
    const gifts = await getGifts();
    if (!gifts.some((g) => g.file === f || g.thumb === f)) return res.status(404).end();
    const file = await tg('getFile', { file_id: f });
    const r = await fetch(`https://api.telegram.org/file/bot${cfg.TOKEN}/${file.file_path}`);
    if (!r.ok) return res.status(502).end();
    const buf = Buffer.from(await r.arrayBuffer());
    const ext = file.file_path.split('.').pop();
    res.setHeader('Content-Type', TYPES[ext] || 'application/octet-stream');
    res.setHeader('Cache-Control', 'public, max-age=86400, s-maxage=604800, immutable');
    res.status(200).send(buf);
  } catch (e) {
    console.error(e);
    res.status(500).end();
  }
}
