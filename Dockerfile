FROM node:24-alpine

# node:sqlite 从 Node 23.4 起不需要 flag；24 足够
WORKDIR /app

COPY package.json ./
COPY src ./src
COPY docs ./docs

ENV TZ=Asia/Shanghai \
    NODE_ENV=production

# 数据目录挂卷，容器重建不丢记忆
VOLUME ["/app/data"]

CMD ["node", "src/index.js", "--qq", "--jobs", "--proactive"]
