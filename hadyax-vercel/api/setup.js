import { cfg } from '../lib/config.js';
import { init, sql } from '../lib/db.js';
import { tg, webhookSecret } from '../lib/tg.js';
import { getBase, esc } from '../lib/util.js';

const page = (ok, title, lines) => `<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>HadyaX sozlash</title><body style="font:16px/1.6 -apple-system,system-ui,sans-serif;max-width:560px;margin:8vh auto;padding:0 20px;color:#111">
<h1 style="color:${ok ? '#16a34a' : '#dc2626'}">${esc(title)}</h1>${lines.map((l) => `<p>${l}</p>`).join('')}</body>`;

// Bir marta oching: webhook, menyu tugmasi va bazani sozlaydi
export default async function handler(req, res) {
  res.setHeader('Content-Type', 'text/html; charset=utf-8');
  if (!cfg.TOKEN) {
    return res.status(500).send(page(false, 'BOT_TOKEN topilmadi', [
      'Vercel &rarr; Settings &rarr; Environment Variables ga <b>9214641185:AAE9JWRIHC-Tdkr9tmCVxD7WYEcZdfzgmqc</b> nomi bilan @BotFather bergan tokenni qo\'shing, so\'ng <b>Redeploy</b> qiling.']));
  }
  try {
    await init();
    await sql`SELECT 1`;
  } catch (e) {
    return res.status(500).send(page(false, 'Baza ulanmagan', [
      'Vercel &rarr; Storage &rarr; <b>Neon</b> (Postgres) yarating va shu loyihaga ulang, so\'ng <b>Redeploy</b> qiling.']));
  }
  try {
    const base = getBase(req);
    const me = await tg('getMe');
    await tg('setWebhook', {
      url: `${base}/api/webhook`,
      secret_token: webhookSecret(),
      allowed_updates: ['message', 'pre_checkout_query'],
      drop_pending_updates: true,
    });
    await tg('setChatMenuButton', { menu_button: { type: 'web_app', text: 'HadyaX', web_app: { url: base } } });
    res.status(200).send(page(true, 'Tayyor!', [
      `Bot: <b>@${esc(me.username)}</b>`,
      `Mini-ilova manzili: ${esc(base)}`,
      'Endi Telegramda botingizga o\'ting va <b>/start</b> bosing.']));
  } catch (e) {
    res.status(500).send(page(false, 'Xatolik', [esc(e.message), 'BOT_TOKEN to\'g\'ri ekanini tekshiring.']));
  }
}
