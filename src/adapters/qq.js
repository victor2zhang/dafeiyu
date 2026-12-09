import { config } from '../config.js';
import { handleIncoming } from '../turn.js';
import { segment, delayFor, sleep } from '../pace.js';
import { getState } from '../state.js';
import { eventCount, getKv, setKv } from '../memory.js';

const API = 'https://api.sgroup.qq.com';
const TOKEN_URL = 'https://bots.qq.com/app/getAppAccessToken';
const INTENTS = 1 << 25; // 群与私聊事件

let token = null;
let tokenExpiry = 0;
let msgSeq = 1;

async function getToken(force = false) {
  if (!force && token && Date.now() < tokenExpiry - 60_000) return token;
  const res = await fetch(TOKEN_URL, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ appId: config.qq.appId, clientSecret: config.qq.appSecret }),
  });
  const data = await res.json().catch(() => ({}));
  if (!data.access_token) throw new Error(`获取 access_token 失败: ${JSON.stringify(data)}`);
  token = data.access_token;
  tokenExpiry = Date.now() + Number(data.expires_in ?? 7200) * 1000;
  return token;
}

async function api(path, { method = 'GET', body } = {}) {
  const t = await getToken();
  const res = await fetch(`${API}${path}`, {
    method,
    headers: {
      authorization: `QQBot ${t}`,
      'content-type': 'application/json',
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  const text = await res.text();
  if (!res.ok) throw new Error(`API ${path} ${res.status}: ${text.slice(0, 300)}`);
  return text ? JSON.parse(text) : {};
}

async function send(kind, targetId, msgId, content) {
  const body = { content, msg_type: 0, msg_seq: msgSeq++ };
  if (msgId) body.msg_id = msgId; // 被动回复带 msg_id；主动消息不带
  if (kind === 'group') return api(`/v2/groups/${targetId}/messages`, { method: 'POST', body });
  return api(`/v2/users/${targetId}/messages`, { method: 'POST', body });
}

async function say(kind, targetId, msgId, fullText) {
  const parts = segment(fullText);
  for (const [i, part] of parts.entries()) {
    if (i > 0) await sleep(delayFor(part, getState().mood));
    await send(kind, targetId, msgId, part);
  }
}

function dispatch(d) {
  return (async () => {
    const t = d.t;
    const data = d.d;

    if (t === 'C2C_MESSAGE_CREATE') {
      const openid = data.author?.user_openid;
      const text = (data.content ?? '').trim();
      if (!openid || !text) return;
      setKv('qq:last_c2c_user', openid);
      const reply = await handleIncoming({
        channel: 'qq',
        account: config.qq.appId,
        externalId: openid,
        displayName: '你',
        text,
      });
      await say('c2c', openid, data.id, reply.join('\n'));
      return;
    }

    if (t === 'GROUP_AT_MESSAGE_CREATE') {
      const group = data.group_openid;
      const openid = data.author?.member_openid;
      const text = (data.content ?? '').replace(/<@!?\d+>/g, '').trim();
      if (!group || !text) return;
      const reply = await handleIncoming({
        channel: 'qq',
        account: config.qq.appId,
        externalId: openid ?? group,
        displayName: '群里的人',
        text,
      });
      await say('group', group, data.id, reply.join('\n'));
    }
  })().catch((err) => console.error('[dispatch]', err));
}

export async function runQq() {
  if (!config.qq.appId || !config.qq.appSecret) {
    throw new Error('缺少 QQ_APP_ID / QQ_APP_SECRET，先在 .env 里填上');
  }

  let backoff = 2000;

  const connect = async () => {
    const gw = await api('/gateway');
    const ws = new WebSocket(gw.url);
    let seq = null;
    let heartbeat = null;
    let acked = true;

    const identify = () => {
      ws.send(
        JSON.stringify({
          op: 2,
          d: { token: `QQBot ${token}`, intents: INTENTS, shard: [0, 1], properties: {} },
        })
      );
    };

    ws.addEventListener('open', () => console.log('[qq] 已连接'));

    ws.addEventListener('message', (ev) => {
      let pkt;
      try {
        pkt = JSON.parse(ev.data);
      } catch {
        return;
      }
      if (pkt.s) seq = pkt.s;

      if (pkt.op === 10) {
        identify();
        const interval = pkt.d?.heartbeat_interval ?? 30000;
        heartbeat = setInterval(() => {
          if (!acked) {
            console.warn('[qq] 心跳无响应，重连');
            ws.close();
            return;
          }
          acked = false;
          ws.send(JSON.stringify({ op: 1, d: seq }));
        }, interval);
        return;
      }

      if (pkt.op === 11) {
        acked = true;
        return;
      }

      if (pkt.op === 7) {
        console.warn('[qq] 服务端要求重连');
        ws.close();
        return;
      }

      if (pkt.op === 0) {
        if (pkt.t === 'READY') {
          backoff = 2000;
          console.log('[qq] 就绪', pkt.d?.user?.username ?? '');
          return;
        }
        if (pkt.t === 'C2C_MESSAGE_CREATE' || pkt.t === 'GROUP_AT_MESSAGE_CREATE') {
          console.log(`[qq] ${pkt.t}`);
          dispatch(pkt).catch((e) => console.error(e));
        }
      }
    });

    ws.addEventListener('close', (e) => {
      if (heartbeat) clearInterval(heartbeat);
      console.warn(`[qq] 断开 ${e.code}，${backoff}ms 后重连`);
      setTimeout(() => connect().catch((err) => console.error('[qq] 重连失败', err)), backoff);
      backoff = Math.min(backoff * 2, 60_000);
    });

    ws.addEventListener('error', (e) => console.error('[qq] ws 错误', e?.message ?? e));
  };

  await getToken(true);
  await connect();

  // 极简自检：第一次运行时可主动发给主人（如果配置了）
  if (process.env.QQ_FIRST_HELLO === '1' && eventCount() === 0) {
    console.log('[qq] 提示：QQ 主动消息需要额度，首条问候请在私聊里发一句再触发。');
  }

  return new Promise(() => {}); // 常驻
}

/** 单独测 appId/appSecret 是否能换到 token */
export async function checkQqCredentials() {
  const t = await getToken(true);
  const gw = await api('/gateway');
  return { ok: true, tokenLength: t.length, gateway: gw.url };
}

/**
 * 主动开口用的钩子：给调度器一个 contactId 和一个真正发送的函数。
 * 主动消息需要机器人有主动消息额度，失败只记日志，不影响进程。
 */
export function makeProactiveHooks() {
  const openid = getKv('qq:last_c2c_user');
  if (!openid) return null;

  return {
    contactId: `qq:${openid}`,
    contactName: '你',
    async onSay(segments) {
      try {
        for (const [i, part] of segments.entries()) {
          if (i > 0) await sleep(delayFor(part, getState().mood));
          await send('c2c', openid, null, part);
        }
      } catch (err) {
        console.error('[proactive] 发送失败：', err.message ?? err);
      }
    },
  };
}
