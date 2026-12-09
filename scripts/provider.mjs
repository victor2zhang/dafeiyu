#!/usr/bin/env node
// 在 DeepSeek 官方与 Command Code 之间切换 DSH 的默认模型。
//
//   node scripts/provider.mjs status     # 看当前默认模型
//   node scripts/provider.mjs cc         # 默认切到 Command Code / GLM-5.3 Flash
//   node scripts/provider.mjs cc-deepseek# 默认切到 Command Code / DeepSeek V4.1 Flash
//   node scripts/provider.mjs dsh        # 默认切回 DeepSeek 官方
//
// 改的是 DSH profile 的 cordis.patch.yml；新会话才生效，当前会话不受影响。

import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';

const HOME = process.env.DSH_HOME || path.join(os.homedir(), '.dsh');
const PROFILE = process.env.DSH_PROFILE_DIR || path.join(HOME, 'profiles', 'desktop');
const PATCH = path.join(PROFILE, 'cordis.patch.yml');

const TARGETS = {
  cc: { provider: 'commandcode', model: 'z-ai/glm-5.3-flash', reasoningEffort: 'high' },
  'cc-deepseek': { provider: 'commandcode', model: 'deepseek/deepseek-v4.1-flash', reasoningEffort: 'high' },
  dsh: { provider: 'deepseek-account', model: 'deepseek-flash', reasoningEffort: 'high' },
};

function readPatch() {
  if (!fs.existsSync(PATCH)) {
    console.error(`找不到 ${PATCH}`);
    process.exit(1);
  }
  return fs.readFileSync(PATCH, 'utf8');
}

function currentBlock(text) {
  const m = text.match(/- id: agent-default-model[\s\S]*?(?=\n- id:|\s*$)/);
  return m ? m[0] : null;
}

function apply(text, target) {
  const block = `- id: agent-default-model
  name: "@deepseek-ai/dsh-agent-default-model"
  config:
    provider: ${target.provider}
    model: ${target.model}
    reasoningEffort: ${target.reasoningEffort}`;

  if (currentBlock(text)) {
    return text.replace(/- id: agent-default-model[\s\S]*?(?=\n- id:|\s*$)/, block);
  }
  return `${block}\n${text}`;
}

const cmd = process.argv[2] ?? 'status';
const text = readPatch();

if (cmd === 'status') {
  console.log(currentBlock(text) ?? '(没有 agent-default-model 配置)');
  console.log(`\n文件: ${PATCH}`);
  process.exit(0);
}

const target = TARGETS[cmd];
if (!target) {
  console.error(`未知目标: ${cmd}；可用: ${Object.keys(TARGETS).join(' / ')}`);
  process.exit(1);
}

const backup = `${PATCH}.bak-${Date.now()}`;
fs.copyFileSync(PATCH, backup);
fs.writeFileSync(PATCH, apply(text, target), 'utf8');
console.log(`已切换到 ${target.provider} / ${target.model}`);
console.log(`备份: ${backup}`);
console.log('新开的会话才会用这个默认模型；当前会话不变。');
