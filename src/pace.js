/** 把一条回复切成 1–3 段，模拟人在 IM 里连着发 */
export function segment(text, { maxSegments = 3, softLimit = 28 } = {}) {
  const clean = text.replace(/\r/g, '').trim();
  if (!clean) return [];

  const explicit = clean.split(/\n+/).filter((s) => s.trim());
  if (explicit.length > 1) return explicit.slice(0, maxSegments);

  if (clean.length <= softLimit) return [clean];

  const parts = [];
  let buf = '';
  for (const ch of clean) {
    buf += ch;
    if ('。！？…~'.includes(ch) && buf.trim().length >= softLimit * 0.6) {
      parts.push(buf.trim());
      buf = '';
    }
  }
  if (buf.trim()) parts.push(buf.trim());

  if (parts.length <= maxSegments) return parts;

  // 太多就合并尾部
  const head = parts.slice(0, maxSegments - 1);
  const tail = parts.slice(maxSegments - 1).join('');
  return [...head, tail];
}

/** 打字延迟：越兴奋越快，但有上下限 */
export function delayFor(chunk, mood = 0, excitement = 0) {
  const base = 700 + chunk.length * 55;
  const factor = 1 - Math.max(0, mood) * 0.25 - Math.max(0, excitement) * 0.2;
  return Math.min(6000, Math.max(350, base * factor));
}

export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
