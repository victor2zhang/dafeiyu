import fs from 'node:fs';
import path from 'node:path';

const ROOT = path.resolve(import.meta.dirname, '..');

function loadEnv() {
  const file = path.join(ROOT, '.env');
  if (!fs.existsSync(file)) return;
  for (const raw of fs.readFileSync(file, 'utf8').split(/\r?\n/)) {
    const line = raw.trim();
    if (!line || line.startsWith('#')) continue;
    const i = line.indexOf('=');
    if (i < 0) continue;
    const key = line.slice(0, i).trim();
    const val = line.slice(i + 1).trim().replace(/^["']|["']$/g, '');
    if (!(key in process.env)) process.env[key] = val;
  }
}
loadEnv();

const pick = (key, fallback = '') => {
  const v = process.env[key];
  return v === undefined || v === '' ? fallback : v;
};

export const config = {
  root: ROOT,
  dbPath: path.resolve(ROOT, pick('DB_PATH', 'data/fish.db')),
  mythPath: path.join(ROOT, 'docs', 'creation-myth.md'),
  tz: pick('TZ', 'Asia/Shanghai'),
  llmMode: pick('LLM_MODE', 'stub'),
  // 通用 LLM 配置优先，其次兼容旧的 DEEPSEEK_* 名字
  apiKey: pick('LLM_API_KEY', pick('DEEPSEEK_API_KEY')),
  model: pick('LLM_MODEL', pick('DEEPSEEK_MODEL', 'deepseek-flash')),
  baseUrl: pick('LLM_BASE_URL', pick('DEEPSEEK_BASE_URL', 'https://api.deepseek.com')),
  monthlyBudget: Number(pick('MONTHLY_BUDGET', '100')),
  qq: {
    appId: pick('QQ_APP_ID'),
    appSecret: pick('QQ_APP_SECRET'),
  },
};

// 价格表：每百万 token，单位见 currency
export const PRICES = {
  inputMiss: Number(pick('PRICE_IN_PER_M', '0.15')),
  inputHit: Number(pick('PRICE_CACHE_IN_PER_M', '0.03')),
  output: Number(pick('PRICE_OUT_PER_M', '0.50')),
  currency: pick('PRICE_CURRENCY', 'USD'),
};
