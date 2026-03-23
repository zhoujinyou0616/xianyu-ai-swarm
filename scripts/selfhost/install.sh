#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT_DIR"

if [[ ! -f .env.selfhost ]]; then
  cp deploy/selfhost/.env.example .env.selfhost
  echo "已创建 .env.selfhost，请先修改其中的管理员账号、密码和密钥后再重新执行。"
  exit 0
fi

mkdir -p volumes/data volumes/redis
docker compose --env-file .env.selfhost -f docker-compose.selfhost.yml up -d --build

echo "自托管服务已启动："
echo "API:         http://<server-ip>:13000"
echo "Merchant UI: http://<server-ip>:13001"
echo "Admin UI:    http://<server-ip>:13002"

