// 测到某个 HTTPS 端点的网络延迟：DNS / TCP / TLS / TTFB
// 用法: node scripts/netprobe.mjs [host] [path] [times]
import https from 'node:https';

const host = process.argv[2] ?? 'api.commandcode.ai';
const path = process.argv[3] ?? '/provider/v1/models';
const times = Number(process.argv[4] ?? 5);

function probe() {
  return new Promise((resolve) => {
    const t0 = performance.now();
    const marks = { dns: null, tcp: null, tls: null };
    const req = https.request(
      { host, path, method: 'GET', headers: { authorization: 'Bearer probe' }, timeout: 12000 },
      (res) => {
        const ttfb = performance.now() - t0;
        resolve({ status: res.statusCode, ...marks, ttfb });
        res.resume();
      }
    );
    req.on('socket', (s) => {
      s.once('lookup', () => (marks.dns = performance.now() - t0));
      s.once('connect', () => (marks.tcp = performance.now() - t0));
      s.once('secureConnect', () => (marks.tls = performance.now() - t0));
    });
    req.on('timeout', () => {
      req.destroy();
      resolve({ err: 'timeout 12s' });
    });
    req.on('error', (e) => resolve({ err: e.code ?? e.message }));
    req.end();
  });
}

const rows = [];
for (let i = 0; i < times; i++) {
  const r = await probe();
  rows.push(r);
  if (r.err) console.log(`#${i + 1}  失败: ${r.err}`);
  else
    console.log(
      `#${i + 1}  DNS ${r.dns?.toFixed(0) ?? '?'}ms  TCP ${r.tcp?.toFixed(0) ?? '?'}ms  ` +
        `TLS ${r.tls?.toFixed(0) ?? '?'}ms  TTFB ${r.ttfb.toFixed(0)}ms  HTTP ${r.status}`
    );
  await new Promise((res) => setTimeout(res, 400));
}

const ok = rows.filter((r) => !r.err);
if (ok.length) {
  const med = (xs) => xs.filter((x) => x != null).sort((a, b) => a - b)[Math.floor(xs.length / 2)];
  console.log('----');
  console.log(
    `中位   TCP ${med(ok.map((r) => r.tcp))?.toFixed(0) ?? '?'}ms  TLS ${med(ok.map((r) => r.tls))?.toFixed(0) ?? '?'}ms  TTFB ${med(ok.map((r) => r.ttfb)).toFixed(0)}ms`
  );
  console.log(`成功 ${ok.length}/${rows.length}`);
}
