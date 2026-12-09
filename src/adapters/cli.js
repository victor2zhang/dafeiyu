import readline from 'node:readline/promises';
import { stdin as input, stdout as output } from 'node:process';
import { handleIncoming, firstHello } from '../turn.js';
import { delayFor, sleep } from '../pace.js';
import { getState } from '../state.js';
import { eventCount } from '../memory.js';

export async function runCli({ fast = false, externalId = 'owner' } = {}) {
  const say = async (segments) => {
    for (const s of segments) {
      output.write(`\x1b[36m她>\x1b[0m ${s}\n`);
      if (!fast) await sleep(delayFor(s, getState().mood));
    }
  };

  if (eventCount() === 0) {
    say(await firstHello({ channel: 'cli', externalId, displayName: '你' }));
  }

  const rl = readline.createInterface({ input, output });
  output.write('\x1b[2m（输入内容回车发送，Ctrl+C 退出。这是 CLI 通道，只用来联调。）\x1b[0m\n');

  while (true) {
    let line;
    try {
      line = await rl.question('\x1b[32m你>\x1b[0m ');
    } catch {
      break;
    }
    if (!line.trim()) continue;
    if (['/exit', '/quit'].includes(line.trim())) break;
    if (line.trim().startsWith('/name ')) {
      const nm = line.trim().slice(6).trim();
      if (nm) {
        const { patchState } = await import('../state.js');
        patchState({ name: nm, stage: 'named' });
        output.write(`\x1b[2m（她的名字定为「${nm}」）\x1b[0m\n`);
      }
      continue;
    }

    const reply = await handleIncoming({
      channel: 'cli',
      externalId,
      displayName: '你',
      text: line.trim(),
    });
    await say(reply);
  }

  rl.close();
}
