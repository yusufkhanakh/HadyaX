import { cfg } from './config.js';

export const n = (v) => Number(v);

// Toshkent vaqti bo'yicha bugungi kun va kun yangilanishigacha qolgan soniyalar
export function dayInfo() {
  const off = cfg.TZ_OFFSET_H * 3600e3;
  const t = Date.now() + off;
  const day = new Date(t).toISOString().slice(0, 10);
  const next = (Math.floor(t / 86400e3) + 1) * 86400e3;
  return { day, resetIn: Math.max(0, Math.ceil((next - t) / 1000)) };
}

export function getBase(req) {
  if (process.env.WEBAPP_URL) return process.env.WEBAPP_URL.replace(/\/$/, '');
  const host = req.headers['x-forwarded-host'] || req.headers.host;
  return `https://${host}`;
}

export function esc(s) {
  return String(s ?? '').replace(/[&<>]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));
}

export function userError(res, status, error) {
  return res.status(status).json({ ok: false, error });
}
