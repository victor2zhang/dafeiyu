import { db } from './db.js';
import { config, PRICES } from './config.js';
import { getState, quotaTier } from './state.js';

export function spend(model, inTok, outTok) {
  const cost = (inTok * PRICES.inputMiss + outTok * PRICES.output) / 1e6;
  const pct = remainingPct(cost);
  const tier = quotaTier(pct);
  db.prepare(
    'INSERT INTO ledger (ts, model, in_tok, out_tok, cost, tier) VALUES (?, ?, ?, ?, ?, ?)'
  ).run(new Date().toISOString(), model, inTok, outTok, cost, tier);
  return { cost, pct, tier };
}

function monthStartISO() {
  const now = new Date();
  const s = new Date(now.getFullYear(), now.getMonth(), 1);
  return s.toISOString();
}

export function monthCost() {
  const row = db
    .prepare('SELECT COALESCE(SUM(cost), 0) AS c FROM ledger WHERE ts >= ?')
    .get(monthStartISO());
  return row.c;
}

export function remainingPct(extra = 0) {
  const budget = config.monthlyBudget;
  if (budget <= 0) return 1;
  const used = monthCost() + extra;
  return Math.max(0, 1 - used / budget);
}

export function budgetSnapshot() {
  const pct = remainingPct();
  return {
    pct,
    tier: quotaTier(pct),
    used: monthCost(),
    budget: config.monthlyBudget,
    currency: PRICES.currency,
  };
}

export function isSleeping() {
  const st = getState();
  const pct = remainingPct();
  return quotaTier(pct) === '休眠' || st.stage === 'sleeping';
}
