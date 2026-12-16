import { cfg, CASES } from '../lib/config.js';
import { init, sql } from '../lib/db.js';
import { upsertUser, findUser, isAdmin } from '../lib/auth.js';
import { tg, webhookSecret, findGift } from '../lib/tg.js';
import { getBase, esc, n } from '../lib/util.js';

async function handleStart(msg, base) {
  const from = msg.from;
  const arg = (msg.text || '').split(/\s+/)[1] || '';
  let ref = null;
  if (/^ref_\d+$/.test(arg)) {
    const id = arg.slice(4);
    if (id !== String(from.id)) {
      const ex = await sql`SELECT id FROM users WHERE id = ${id}::bigint`;
      if (ex.length) ref = id;
    }
  }
  const isNew = await upsertUser(from, ref);
  let extra = '';
  if (isNew && ref) {
    await sql`UPDATE users SET coins = coins + ${cfg.REF_INVITER}::bigint, invited = invited + 1 WHERE id = ${ref}::bigint`;
    await sql`UPDATE users SET coins = coins + ${cfg.REF_FRIEND}::bigint WHERE id = ${from.id}::bigint`;
    extra = `\n\nDo'st taklifi orqali keldingiz: <b>+${cfg.REF_FRIEND}</b> coin sovg'a.`;
    try { await tg('sendMessage', { chat_id: Number(ref), parse_mode: 'HTML', text: `Do'stingiz qo'shildi. <b>+${cfg.REF_INVITER}</b> coin oldingiz.` }); } catch {}
  }
  await tg('sendMessage', {
    chat_id: msg.chat.id,
    parse_mode: 'HTML',
    text:
      `Salom, <b>${esc(from.first_name)}</b>!\n\n` +
      `<b>HadyaX</b> ga xush kelibsiz. Har kuni coin yig'ing, kreytlar oching va haqiqiy Telegram giftlarini oling.` +
      extra +
      `\n\nBoshlash uchun pastdagi tugmani bosing.`,
    reply_markup: { inline_keyboard: [[{ text: 'Launch App', web_app: { url: base } }]] },
  });
}

async function handleGive(msg) {
  if (!isAdmin(msg.from)) return;
  const [, target, amt] = (msg.text || '').split(/\s+/);
  const amount = Math.trunc(Number(amt));
  if (!target || !Number.isFinite(amount) || amount === 0) {
    return tg('sendMessage', { chat_id: msg.chat.id, text: 'Format: /give @username 50000' });
  }
  const u = await findUser(target);
  if (!u) return tg('sendMessage', { chat_id: msg.chat.id, text: 'Foydalanuvchi topilmadi (u botga /start bosgan bo\'lishi kerak).' });
  const rows = await sql`UPDATE users SET coins = GREATEST(0, coins + ${amount}::bigint) WHERE id = ${u.id}::bigint RETURNING coins`;
  await tg('sendMessage', { chat_id: msg.chat.id, text: `${u.username || u.id} balansi: ${n(rows[0].coins).toLocaleString('en-US')} coin` });
  if (amount > 0) { try { await tg('sendMessage', { chat_id: Number(u.id), text: `Admin sizga ${amount.toLocaleString('en-US')} coin berdi.` }); } catch {} }
}

// Stars to'lovi tushgach gift yuboriladi; yuborilmasa Stars qaytariladi
async function handlePayment(msg) {
  const sp = msg.successful_payment;
  const charge = sp.telegram_payment_charge_id;
  const giftId = String(sp.invoice_payload || '').replace(/^g:/, '');
  const uid = msg.from.id;
  const ins = await sql`
    INSERT INTO payments (charge_id, user_id, gift_id, stars, status)
    VALUES (${charge}::text, ${uid}::bigint, ${giftId}::text, ${sp.total_amount}::int, 'paid')
    ON CONFLICT (charge_id) DO NOTHING RETURNING charge_id`;
  if (!ins.length) return; // takroriy xabar
  try {
    const gift = await findGift(giftId);
    if (!gift) throw new Error('gift topilmadi');
    await tg('sendGift', { user_id: uid, gift_id: gift.id, text: 'HadyaX dan sovg\'a' });
    await sql`UPDATE payments SET status = 'sent' WHERE charge_id = ${charge}::text`;
  } catch (e) {
    console.error('payment gift xato:', e.message);
    try {
      await tg('refundStarPayment', { user_id: uid, telegram_payment_charge_id: charge });
      await sql`UPDATE payments SET status = 'refunded' WHERE charge_id = ${charge}::text`;
      await tg('sendMessage', { chat_id: msg.chat.id, text: 'Gift hozir yuborilmadi, Stars qaytarildi. Keyinroq urinib ko\'ring.' });
    } catch (e2) {
      console.error('refund xato:', e2.message);
      await sql`UPDATE payments SET status = 'failed' WHERE charge_id = ${charge}::text`;
    }
  }
}

async function handleUpdate(u, base) {
  if (u.pre_checkout_query) {
    const ok = String(u.pre_checkout_query.invoice_payload || '').startsWith('g:');
    return tg('answerPreCheckoutQuery', ok
      ? { pre_checkout_query_id: u.pre_checkout_query.id, ok: true }
      : { pre_checkout_query_id: u.pre_checkout_query.id, ok: false, error_message: 'Noto\'g\'ri buyurtma' });
  }
  const msg = u.message;
  if (!msg) return;
  if (msg.successful_payment) return handlePayment(msg);
  const text = msg.text || '';
  if (text.startsWith('/start')) return handleStart(msg, base);
  if (text.startsWith('/give')) return handleGive(msg);
  if (msg.chat.type === 'private') {
    return tg('sendMessage', {
      chat_id: msg.chat.id,
      text: 'Ilovani ochish uchun tugmani bosing.',
      reply_markup: { inline_keyboard: [[{ text: 'Launch App', web_app: { url: base } }]] },
    });
  }
}

export default async function handler(req, res) {
  if (req.method !== 'POST') return res.status(200).send('HadyaX webhook');
  if (!cfg.TOKEN || req.headers['x-telegram-bot-api-secret-token'] !== webhookSecret()) {
    return res.status(401).end();
  }
  try {
    await init();
    await handleUpdate(req.body || {}, getBase(req));
  } catch (e) {
    console.error('webhook xato:', e); // Telegram qayta yubormasligi uchun baribir 200
  }
  res.status(200).json({ ok: true });
}
