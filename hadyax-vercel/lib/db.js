import { neon } from '@neondatabase/serverless';

let impl = null;
// Testlar uchun: boshqa SQL ijrochisini o'rnatish
export function setSql(fn) { impl = fn; }

function getImpl() {
  if (!impl) {
    const url = process.env.DATABASE_URL || process.env.POSTGRES_URL;
    if (!url) throw new Error('NO_DB');
    impl = neon(url);
  }
  return impl;
}

export const sql = (strings, ...values) => getImpl()(strings, ...values);

let ready = null;
export function init() {
  if (!ready) {
    ready = (async () => {
      await sql`CREATE TABLE IF NOT EXISTS users (
        id BIGINT PRIMARY KEY,
        username TEXT,
        name TEXT,
        coins BIGINT NOT NULL DEFAULT 0,
        ref_by BIGINT,
        invited INT NOT NULL DEFAULT 0,
        last_daily BIGINT NOT NULL DEFAULT 0,
        tap_day TEXT NOT NULL DEFAULT '',
        tap_count INT NOT NULL DEFAULT 0,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
      )`;
      await sql`CREATE TABLE IF NOT EXISTS payments (
        charge_id TEXT PRIMARY KEY,
        user_id BIGINT NOT NULL,
        gift_id TEXT,
        stars INT,
        status TEXT NOT NULL DEFAULT 'paid',
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
      )`;
    })().catch((e) => { ready = null; throw e; });
  }
  return ready;
}
