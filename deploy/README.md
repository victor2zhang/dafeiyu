# 上云部署

目标：让泡泡在 VPS 上 7×24 活着，家里电脑断电不受影响。

## 两种方式

- **Docker（推荐）**：环境隔离、重启策略简单、升级只换镜像
- **systemd**：不想装 Docker 时用，Node 直接跑

---

## 方式 A：Docker

### 1. 本地准备好要传的东西

```powershell
# 在 E:\fishAbout 下
scp -r src docs package.json Dockerfile docker-compose.yml .dockerignore .env user@VPS:/opt/dafeiyu/
```

`.env` 里有密钥，建议用 `scp` 而不是 git。

### 2. 服务器上

```bash
cd /opt/dafeiyu
mkdir -p data
docker compose up -d --build
docker compose logs -f
```

看到 `[qq] 就绪` 就是活了。

### 3. 换版本

```bash
cd /opt/dafeiyu
scp ... # 覆盖 src
docker compose up -d --build
```

记忆在 `data/fish.db`，容器重建不影响。

---

## 方式 B：systemd

```bash
# 1. 装 Node 22+（用 nvm 或 nodesource）
curl -fsSL https://deb.nodesource.com/setup_24.x | sudo -E bash -
sudo apt install -y nodejs

# 2. 建用户和目录
sudo useradd -r -m -s /bin/bash fish || true
sudo mkdir -p /opt/dafeiyu && sudo chown fish:fish /opt/dafeiyu

# 3. 把 code 传到 /opt/dafeiyu（同方式 A 的 scp）
sudo mkdir -p /opt/dafeiyu/data && sudo chown -R fish:fish /opt/dafeiyu

# 4. 装 service
sudo cp deploy/fish.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now fish
sudo journalctl -u fish -f
```

---

## 首次上云容易踩的坑

| 坑 | 处理 |
|---|---|
| **本地和云端同时在跑** | 同一个 QQ 机器人只能有一个 WebSocket 连接。上云后**必须停掉本地那个**，否则互相抢连接、消息随机丢 |
| **数据库锁** | 传 `data/fish.db` 前先停本地进程（SQLite 有 WAL） |
| **时区** | 容器/服务都设了 `TZ=Asia/Shanghai`，日记的“凌晨 3 点”才准 |
| **`.env` 权限** | `chmod 600 .env` |
| **主动消息额度** | 云上跑通了不代表能主动发；看日志里有没有 403 |

## 从本地迁移数据

```powershell
# 1. 本地停掉 bot
Get-Process node | Stop-Process -Force

# 2. 打包数据库
Copy-Item data\fish.db data\fish.db.bak
scp data\fish.db user@VPS:/opt/dafeiyu/data/
```

或者干脆不带数据，让她在云上第一次醒来（`node src/index.js --reset` 的效果）。

## 健康检查

```bash
# 容器在不在
docker compose ps

# 最近日志
docker compose logs --tail 50

# 数据库有没有在写
ls -lh /opt/dafeiyu/data/
```
