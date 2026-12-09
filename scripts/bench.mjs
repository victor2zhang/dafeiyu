// 测 OpenAI 兼容端点的速度：首 token 延迟 + 输出 tokens/s
// 用法：
//   node scripts/bench.mjs --base https://api.commandcode.ai/provider/v1 --key xxx --model deepseek/deepseek-v4-flash
// 可选：--runs 3 --max-tokens 300

const args = Object.fromEntries(
  process.argv.slice(2).reduce((acc, cur, i, arr) => {
    if (cur.startsWith('--')) acc.push([cur.slice(2), arr[i + 1]?.startsWith('--') ? true : arr[i + 1]]);
    return acc;
  }, [])
);

const base = (args.base ?? process.env.LLM_BASE ?? 'https://api.commandcode.ai/provider/v1').replace(/\/$/, '');
const key = args.key ?? process.env.LLM_KEY ?? process.env.CMD_API_KEY;
const model = args.model ?? process.env.LLM_MODEL;
const runs = Number(args.runs ?? 3);
const maxTokens = Number(args['max-tokens'] ?? 300);

if (!key) {
  console.error('缺少 --key 或环境变量 LLM_KEY / CMD_API_KEY');
  process.exit(1);
}
if (!model) {
  console.error('缺少 --model');
  process.exit(1);
}

const prompt =
  '用中文写一段 300 字左右的短文，描述一条鱼在水族箱里的一天。不要分段标题，直接写正文。';

async function oneRun(i) {
  const t0 = performance.now();
  let firstTokenAt = null;
  let text = '';
  let usage = null;

  const res = await fetch(`${base}/chat/completions`, {
    method: 'POST',
    headers: { 'content-type': 'application/json', authorization: `Bearer ${key}` },
    body: JSON.stringify({
      model,
      messages: [{ role: 'user', content: prompt }],
      max_tokens: maxTokens,
      stream: true,
      stream_options: { include_usage: true },
    }),
  });

  if (!res.ok) {
    const body = await res.text();
    throw new Error(`HTTP ${res.status}: ${body.slice(0, 300)}`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buf = '';

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });

    let idx;
    while ((idx = buf.indexOf('\n')) >= 0) {
      const line = buf.slice(0, idx).trim();
      buf = buf.slice(idx + 1);
      if (!line.startsWith('data:')) continue;
      const data = line.slice(5).trim();
      if (data === '[DONE]') continue;
      let json;
      try {
        json = JSON.parse(data);
      } catch {
        continue;
      }
      if (json.usage) usage = json.usage;
      const delta = json.choices?.[0]?.delta?.content;
      if (delta) {
        if (firstTokenAt === null) firstTokenAt = performance.now();
        text += delta;
      }
    }
  }

  const tEnd = performance.now();
  const ttft = firstTokenAt === null ? null : firstTokenAt - t0;
  const genMs = firstTokenAt === null ? null : tEnd - firstTokenAt;
  const outTok = usage?.completion_tokens ?? null;
  const tokPerSec = outTok && genMs ? outTok / (genMs / 1000) : null;

  console.log(
    `#${i + 1}  TTFT ${ttft === null ? '?' : ttft.toFixed(0)}ms  ` +
      `输出 ${outTok ?? '?'} tok  ${(tEnd - t0).toFixed(0)}ms  ` +
      `≈ ${tokPerSec === null ? '?' : tokPerSec.toFixed(1)} tok/s  ` +
      `(字符 ${text.length})`
  );
  return { ttft, tokPerSec, outTok, text };
}

const results = [];
for (let i = 0; i < runs; i++) {
  try {
    results.push(await oneRun(i));
  } catch (e) {
    console.error(`#${i + 1} 失败: ${e.message}`);
  }
  await new Promise((r) => setTimeout(r, 800));
}

const ok = results.filter((r) => r.tokPerSec);
if (ok.length) {
  const median = (xs) => xs.sort((a, b) => a - b)[Math.floor(xs.length / 2)];
  console.log('----');
  console.log(`中位 TTFT  ${median(ok.map((r) => r.ttft)).toFixed(0)}ms`);
  console.log(`中位速度  ${median(ok.map((r) => r.tokPerSec)).toFixed(1)} tok/s`);
  console.log(`样例输出长度 ${ok[0].text.length} 字`);
}
