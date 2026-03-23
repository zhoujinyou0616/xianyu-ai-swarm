# 五层体系搭建 - 快速部署脚本
# 使用方式：bash deploy.sh

set -e

echo "🦞 闲鱼 AI 商业系统 - 五层体系部署"
echo "===================================="
echo ""

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 项目路径
PROJECT_DIR="/Users/eugene/ownerspace/xianyu-ai-swarm"
CODE_DIR="/Users/eugene/workspace/promo-code/xianyu-ai-code"

# 步骤1：检查目录
echo "📂 步骤 1/6: 检查项目目录..."
if [ ! -d "$PROJECT_DIR" ]; then
    echo -e "${YELLOW}项目目录不存在，正在创建...${NC}"
    mkdir -p "$PROJECT_DIR"
fi
echo -e "${GREEN}✅ 项目目录已就绪${NC}"
echo ""

# 步骤2：复制代码
echo "📋 步骤 2/6: 复制基础设施代码..."
cp "$CODE_DIR/requirements.txt" "$PROJECT_DIR/"
cp "$CODE_DIR/database.py" "$PROJECT_DIR/"
cp "$CODE_DIR/message_bus.py" "$PROJECT_DIR/"
cp "$CODE_DIR/vector_db.py" "$PROJECT_DIR/"
cp "$CODE_DIR/base_agent.py" "$PROJECT_DIR/"
cp "$CODE_DIR/utils.py" "$PROJECT_DIR/"

# 创建目录结构
mkdir -p "$PROJECT_DIR/data"
mkdir -p "$PROJECT_DIR/tests"
mkdir -p "$PROJECT_DIR/logs"
mkdir -p "$PROJECT_DIR/agents/perception"
mkdir -p "$PROJECT_DIR/agents/memory"
mkdir -p "$PROJECT_DIR/agents/brain"
mkdir -p "$PROJECT_DIR/agents/action"
mkdir -p "$PROJECT_DIR/backend/core"

# 复制测试文件
cp "$CODE_DIR/test_infrastructure.py" "$PROJECT_DIR/tests/"

echo -e "${GREEN}✅ 代码复制完成${NC}"
echo ""

# 步骤3：创建虚拟环境
echo "🐍 步骤 3/6: 创建 Python 虚拟环境..."
cd "$PROJECT_DIR"
if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo -e "${GREEN}✅ 虚拟环境创建完成${NC}"
else
    echo -e "${YELLOW}虚拟环境已存在，跳过创建${NC}"
fi
echo ""

# 步骤4：安装依赖
echo "📦 步骤 4/6: 安装 Python 依赖..."
source venv/bin/activate
pip install --upgrade pip -q
pip install -r requirements.txt -q
echo -e "${GREEN}✅ 依赖安装完成${NC}"
echo ""

# 步骤5：启动 Redis
echo "🔌 步骤 5/6: 检查 Redis 服务..."
if ! docker ps | grep -q redis; then
    echo -e "${YELLOW}Redis 未运行，正在启动...${NC}"
    docker run -d -p 6379:6379 --name xianyu-redis redis:7-alpine > /dev/null 2>&1 || true
    sleep 2
    echo -e "${GREEN}✅ Redis 已启动${NC}"
else
    echo -e "${GREEN}✅ Redis 已在运行${NC}"
fi
echo ""

# 步骤6：运行测试
echo "🧪 步骤 6/6: 运行基础设施测试..."
echo ""
python tests/test_infrastructure.py

echo ""
echo "===================================="
echo -e "${GREEN}🎉 五层体系基础设施部署完成！${NC}"
echo ""
echo "📂 项目目录: $PROJECT_DIR"
echo ""
echo "接下来："
echo "  1. 开发感知层 Agent (消息监控、市场监控)"
echo "  2. 开发记忆层 Agent (客户画像、商品知识)"
echo "  3. 开发大脑层 Agent (决策引擎、议价策略)"
echo "  4. 开发行动层 Agent (自动回复)"
echo "  5. 集成测试"
echo "  6. APP 开发"
echo ""
