// Barcha sozlamalar shu yerda. Ko'pchiligini Vercel -> Settings -> Environment Variables orqali ham o'zgartirsa bo'ladi.
const num = (v, d) => {
  if (v === undefined || v === '') return d;
  const n = Number(v);
  return Number.isFinite(n) ? n : d;
};

export const cfg = {
  TOKEN: process.env.BOT_TOKEN || '',

  // Admin: coin bera oladi va boshlang'ich balansga ega bo'lgan yagona odam
  ADMIN_USERNAME: (process.env.ADMIN_USERNAME || 'Yusufxonpro1').replace('@', '').toLowerCase(),
  ADMIN_ID: process.env.ADMIN_ID || '', // ixtiyoriy: xavfsizroq (username o'zgarsa ham ishlaydi)
  ADMIN_COINS: num(process.env.ADMIN_COINS, 10_000_000),

  // Bosib coin ishlash (tap): kuniga eng ko'pi bilan TAP_LIMIT ta
  TAP_LIMIT: num(process.env.TAP_LIMIT, 400),
  TZ_OFFSET_H: num(process.env.TZ_OFFSET_H, 5), // Toshkent UTC+5 — kun yarim tunda yangilanadi

  // 1 Star = nechta coin (gift narxi = gift Stars narxi x shu son)
  COINS_PER_STAR: num(process.env.COINS_PER_STAR, 100),
  // Stars bilan to'lovga ustama foiz (0 = gift narxining o'zi)
  STARS_MARKUP_PCT: num(process.env.STARS_MARKUP_PCT, 0),

  REF_INVITER: num(process.env.REF_INVITER, 1000),
  REF_FRIEND: num(process.env.REF_FRIEND, 300),
  DAILY_BONUS: [50, 100, 150, 200, 300],
};

// Kreyt mukofotlari: [narxga ko'paytma, ehtimol vazni]. O'rtacha qaytim ~94%
export const MULTS = [[0.2, 38], [0.5, 30], [1, 18], [2, 9], [5, 4], [15, 1]];
export const CASES = [
  { id: 'starter', name: 'Starter', price: 100, c1: '#34d399', c2: '#047857', icon: 'leaf' },
  { id: 'rare', name: 'Rare', price: 500, c1: '#fb923c', c2: '#c2410c', icon: 'flame' },
  { id: 'epic', name: 'Epic', price: 1500, c1: '#c084fc', c2: '#6d28d9', icon: 'diamond' },
  { id: 'legend', name: 'Legendary', price: 5000, c1: '#fde047', c2: '#ca8a04', icon: 'crown' },
];
