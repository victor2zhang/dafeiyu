# 工作区约定

代理规则已在全局 `~/.dsh/AGENTS.md` 里声明，本文件不重复；排查手册见 `~/.dsh/network.md`。

- `.env`、`.tools/`、`data/` 不进 git。
- 改 `src/` 之外的东西（尤其是 DSH profile）要先说明再动手。
- 本工作区自带 `scripts/proxy-env.ps1`（一键启用代理）和 `scripts/netprobe.mjs`（测 DNS/TCP/TLS/TTFB）。
