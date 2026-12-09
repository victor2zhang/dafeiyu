import { seedState } from './db.js';
import { config, PRICES } from './config.js';
import { db } from './db.js';
import { getState } from './state.js';
import { budgetSnapshot } from './budget.js';
import { countMemories, countDiaries, countAnchors, eventCount } from './memory.js';

const args = new Set(process.argv.slice(2));

process.on('unhandledRejection', (err) => console.error('[unhandled]', err));
process.on('uncaughtException', (err) => console.error('[uncaught]', err));

function pad(n) {
  return String(n).padStart(2, '0');
}

function printStats() {
  const now = new Date();
  const dayStart = new Date(now.getFullYear(), now.getMonth(), now.getDate()).toISOString();
  const monthStart = new Date(now.getFullYear(), now.getMonth(), 1).toISOString();

  const q = (from) =>
    db
      .prepare(
        'SELECT COUNT(*) n, COALESCE(SUM(in_tok),0) i, COALESCE(SUM(out_tok),0) o, COALESCE(SUM(cost),0) c FROM ledger WHERE ts >= ?'
      )
      .get(from);

  const day = q(dayStart);
  const month = q(monthStart);
  const st = getState();
  const b = budgetSnapshot();
  const cur = PRICES.currency === 'USD' ? '$' : '¥';

  console.log(`模型     ${config.model}  (${config.llmMode})`);
  console.log(`名字     ${st.name ?? '（还没起）'}`);
  console.log(`心情     ${st.mood.toFixed(2)}`);
  console.log(`额度     ${((1 - b.pct) * 100).toFixed(2)}% 已用 / 档位 ${b.tier}`);
  console.log('');
  console.log(`今天     ${day.n} 次调用  ${day.i} 输入  ${day.o} 输出  ${cur}${day.c.toFixed(4)}`);
  console.log(`本月     ${month.n} 次调用  ${month.i} 输入  ${month.o} 输出  ${cur}${month.c.toFixed(4)}`);
  if (month.n) {
    console.log(`平均     ${Math.round(month.i / month.n)} 输入 / ${Math.round(month.o / month.n)} 输出 每轮`);
  }
  console.log('');
  console.log(`事件     ${eventCount()}`);
  console.log(`记忆     ${countMemories()}`);
  console.log(`日记     ${countDiaries()}`);
  console.log(`锚点     ${countAnchors()}`);
}

function wipeDebugData() {
  const tables = ['events', 'memories', 'diaries', 'anchors', 'contacts', 'kv'];
  for (const t of tables) db.prepare(`DELETE FROM ${t}`).run();
  db.prepare('DELETE FROM ledger').run();
  db.prepare(
    `UPDATE state SET name = NULL, mood = 0.1, stage = 'newborn',
       born_at = ?, last_active_at = NULL, last_proactive_at = NULL,
       proactive_count = 0, proactive_day = NULL WHERE id = 1`
  ).run(new Date().toISOString());
}

async function main() {
  seedState();

  if (args.has('--reset')) {
    wipeDebugData();
    console.log('已清空：事件、记忆、日记、锚点、联系人、账本、kv，名字与心情重置');
    console.log('她的下一句话，就是第一次醒来。');
    return;
  }

  if (args.has('--stats')) {
    printStats();
    return;
  }

  console.log(
    `[boot] 模型=${config.model} 模式=${config.llmMode} 库=${config.dbPath} 月额度=${config.monthlyBudget}${PRICES.currency}`
  );

  if (args.has('--qq')) {
    const { runQq, makeProactiveHooks } = await import('./adapters/qq.js');
    const { startJobs } = await import('./jobs.js');
    if (args.has('--jobs')) {
      startJobs({ onProactive: args.has('--proactive') ? makeProactiveHooks() : null });
    }
    await runQq();
    return;
  }

  const { runCli } = await import('./adapters/cli.js');
  await runCli({ fast: args.has('--fast') });
  process.exit(0);
}

main().catch((err) => {
  console.error('[fatal]', err);
  process.exit(1);
});
