import { db } from './db.js';

export const TIERS = ['充裕', '紧', '快见底', '休眠'];

export function getState() {
  return db.prepare('SELECT * FROM state WHERE id = 1').get();
}

export function patchState(patch) {
  const keys = Object.keys(patch);
  if (!keys.length) return getState();
  const sets = keys.map((k) => `${k} = ?`).join(', ');
  db.prepare(`UPDATE state SET ${sets} WHERE id = 1`).run(...keys.map((k) => patch[k]));
  return getState();
}

/** 心情按天衰减，并夹在 [-1, 1] */
export function decayMood(lastActiveAt) {
  const st = getState();
  if (!lastActiveAt) return st.mood;
  const days = (Date.now() - new Date(lastActiveAt).getTime()) / 86400000;
  if (days <= 0) return st.mood;
  const mood = clamp(st.mood - 0.04 * Math.min(days, 30));
  patchState({ mood });
  return mood;
}

export function bumpMood(delta) {
  const st = getState();
  const mood = clamp(st.mood + delta);
  patchState({ mood });
  return mood;
}

export const clamp = (v) => Math.max(-1, Math.min(1, v));

/** 饿的程度 0..1 */
export function hunger(pct) {
  return clamp(1 - pct);
}

export function quotaTier(pct) {
  if (pct <= 0) return '休眠';
  if (pct < 0.1) return '快见底';
  if (pct < 0.3) return '紧';
  return '充裕';
}
