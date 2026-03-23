#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
OUTPUT_DIR="$ROOT_DIR/dist/selfhost-release"
TIMESTAMP="$(date +%Y%m%d-%H%M%S)"
PACKAGE_NAME="xianyu-ai-swarm-selfhost-${TIMESTAMP}.tar.gz"

mkdir -p "$OUTPUT_DIR"

tar \
  --exclude='.git' \
  --exclude='node_modules' \
  --exclude='**/node_modules' \
  --exclude='.expo' \
  --exclude='dist' \
  --exclude='dist/selfhost-release' \
  --exclude='dist-deploy' \
  --exclude='web-build' \
  --exclude='_local_archive' \
  --exclude='volumes' \
  --exclude='data/*.db' \
  -czf "$OUTPUT_DIR/$PACKAGE_NAME" \
  -C "$ROOT_DIR" .

echo "已生成商家自托管安装包：$OUTPUT_DIR/$PACKAGE_NAME"
