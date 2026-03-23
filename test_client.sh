#!/bin/bash

# API 测试客户端

BASE_URL="http://localhost:13000"

echo "🧪 测试闲鱼 AI 客服系统 API"
echo "================================"
echo ""

# 1. 健康检查
echo "1️⃣  健康检查"
curl -s "$BASE_URL/health" | jq .
echo ""
echo ""

# 2. 创建客户
echo "2️⃣  创建客户"
CUSTOMER_RESPONSE=$(curl -s -X POST "$BASE_URL/api/v1/customers" \
  -H "Content-Type: application/json" \
  -d '{"name": "测试客户", "xianyu_id": "test_001", "region": "北京"}')
echo "$CUSTOMER_RESPONSE" | jq .
CUSTOMER_ID=$(echo "$CUSTOMER_RESPONSE" | jq -r '.id')
echo ""
echo ""

# 3. 创建商品
echo "3️⃣  创建商品"
PRODUCT_RESPONSE=$(curl -s -X POST "$BASE_URL/api/v1/products" \
  -H "Content-Type: application/json" \
  -d '{"title": "iPhone 15 Pro", "price": 7999.0, "stock": 5, "category": "手机"}')
echo "$PRODUCT_RESPONSE" | jq .
echo ""
echo ""

# 4. 发送消息（调用 AI Agent）
echo "4️⃣  发送消息（调用 AI Agent）"
MESSAGE_RESPONSE=$(curl -s -X POST "$BASE_URL/api/v1/messages/send" \
  -H "Content-Type: application/json" \
  -d '{"conversation_id": "test_chat_001", "content": "你好，这个还在吗？多少钱？能便宜点吗？"}' \
  --max-time 30)
echo "$MESSAGE_RESPONSE" | jq .
echo ""
echo ""

# 5. 获取会话列表
echo "5️⃣  获取会话列表"
curl -s "$BASE_URL/api/v1/messages/conversations" | jq .
echo ""
echo ""

# 6. 获取客户列表
echo "6️⃣  获取客户列表"
curl -s "$BASE_URL/api/v1/customers" | jq .
echo ""
echo ""

# 7. 获取商品列表
echo "7️⃣  获取商品列表"
curl -s "$BASE_URL/api/v1/products" | jq .
echo ""
echo ""

echo "✅ 测试完成"
