#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT_DIR"

if [[ ! -f .env.selfhost ]]; then
  cp deploy/selfhost/.env.example .env.selfhost
  echo "已创建 .env.selfhost，请先修改管理员账号、密码和密钥后再重新执行。"
  exit 0
fi

mkdir -p volumes/data volumes/redis
docker compose --env-file .env.selfhost -f docker-compose.mobile-selfhost.yml up -d --build

echo "手机端自托管服务已启动："
echo "API: http://<server-ip>:13000"
echo "Gateway: 内部服务 xianyu-gateway:13003（不需要对公网开放）"
echo "请在 Android App 登录页填写该地址。"
