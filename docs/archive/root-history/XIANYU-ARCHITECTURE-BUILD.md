# 五层体系搭建实施计划
## 核心架构优先，应用后置

**创建时间**: 2026-03-23 03:06  
**执行策略**: 自底向上，逐层搭建  
**验证方式**: 每层独立测试，最终集成测试

---

## 📋 搭建顺序

```
Phase 1: 基础设施层 (Day 1-2)
  ↓
Phase 2: 感知层 (Day 3-4)
  ↓
Phase 3: 记忆层 (Day 5-6)
  ↓
Phase 4: 大脑层 (Day 7-8)
  ↓
Phase 5: 行动层 (Day 9-10)
  ↓
Phase 6: 集成测试 (Day 11-12)
  ↓
Phase 7: APP 开发 (Day 13+)
```

---

## Phase 1: 基础设施层 (Day 1-2)

### 目标
搭建数据库、消息队列、Agent框架等基础设施

### 任务清单

#### 1.1 项目初始化 (1小时)
```bash
# 创建项目目录结构
cd /Users/eugene/ownerspace/xianyu-ai-swarm
mkdir -p {backend,agents,tools,data,logs,tests}

# 目录结构
xianyu-ai-swarm/
├── backend/
│   ├── api/                 # API 接口
│   ├── core/                # 核心模块
│   ├── models/              # 数据模型
│   └── main.py              # 主程序
├── agents/
│   ├── perception/          # 感知层 Agent
│   ├── memory/              # 记忆层 Agent
│   ├── brain/               # 大脑层 Agent
│   └── action/              # 行动层 Agent
├── tools/
│   ├── message_bus.py       # 消息总线
│   ├── database.py          # 数据库工具
│   └── utils.py             # 工具函数
├── data/
│   ├── xianyu.db            # SQLite 数据库
│   ├── chroma/              # Chroma 向量库
│   └── redis/               # Redis 数据
├── logs/
├── tests/
└── requirements.txt
```

#### 1.2 依赖安装 (30分钟)
```bash
# 创建虚拟环境
python3 -m venv venv
source venv/bin/activate

# 安装核心依赖
pip install fastapi uvicorn
pip install sqlalchemy aiosqlite
pip install chromadb redis
pip install playwright
pip install openai
pip install python-multipart

# 安装 OpenClaw (如果可用)
# pip install openclaw

# 保存依赖
pip freeze > requirements.txt
```

#### 1.3 数据库初始化 (2小时)
```python
# backend/core/database.py

from sqlalchemy import create_engine, Column, String, JSON, REAL, TIMESTAMP
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime

Base = declarative_base()

# 客户表
class Customer(Base):
    __tablename__ = 'customers'
    
    id = Column(String, primary_key=True)
    xianyu_id = Column(String, unique=True, nullable=False)
    name = Column(String)
    region = Column(String)
    age_range = Column(String)
    spending_power = Column(String)
    purchase_history = Column(JSON)
    behavior = Column(JSON)
    preferences = Column(JSON)
    clv_score = Column(REAL)
    risk_level = Column(String, default='LOW')
    created_at = Column(TIMESTAMP, default=datetime.utcnow)
    updated_at = Column(TIMESTAMP, default=datetime.utcnow, onupdate=datetime.utcnow)

# 商品表
class Product(Base):
    __tablename__ = 'products'
    
    id = Column(String, primary_key=True)
    xianyu_id = Column(String, unique=True, nullable=False)
    title = Column(String, nullable=False)
    description = Column(String)
    category = Column(String)
    price = Column(REAL)
    cost = Column(REAL)
    stock = Column(REAL, default=1)
    status = Column(String, default='active')
    created_at = Column(TIMESTAMP, default=datetime.utcnow)
    updated_at = Column(TIMESTAMP, default=datetime.utcnow, onupdate=datetime.utcnow)

# 初始化数据库
engine = create_engine('sqlite:///data/xianyu.db')
Base.metadata.create_all(engine)
SessionLocal = sessionmaker(bind=engine)
```

#### 1.4 Redis 消息队列 (2小时)
```python
# tools/message_bus.py

import asyncio
import json
from datetime import datetime
from typing import Dict, Any
import uuid
import redis.asyncio as redis

class AgentMessageBus:
    """Agent 消息总线 - 基于 Redis Stream"""
    
    def __init__(self, redis_url='redis://localhost:6379'):
        self.redis = redis.from_url(redis_url)
        self.subscribers = {}
    
    async def publish(self, topic: str, message: Dict[str, Any]):
        """发布消息"""
        msg = {
            "id": str(uuid.uuid4()),
            "timestamp": datetime.now().isoformat(),
            "source": message.get("source"),
            "target": message.get("target"),
            "action": message.get("action"),
            "payload": message.get("payload"),
            "priority": message.get("priority", 0)
        }
        
        # 发布到 Redis Stream
        await self.redis.xadd(
            f"agent_stream:{topic}",
            {"data": json.dumps(msg)}
        )
        print(f"✅ 消息已发布到 {topic}: {msg['action']}")
    
    async def subscribe(self, topic: str, handler):
        """订阅消息"""
        self.subscribers[topic] = handler
        print(f"✅ 已订阅主题: {topic}")
    
    async def start_consumer(self, topic: str):
        """启动消费者"""
        while True:
            try:
                # 从 Stream 读取消息
                messages = await self.redis.xread(
                    {f"agent_stream:{topic}": "0"},
                    count=10,
                    block=1000
                )
                
                for stream, msgs in messages:
                    for msg_id, msg_data in msgs:
                        message = json.loads(msg_data[b"data"])
                        
                        # 调用处理器
                        if topic in self.subscribers:
                            await self.subscribers[topic](message)
                        
                        # 确认消息
                        await self.redis.xack(
                            f"agent_stream:{topic}",
                            "consumer_group",
                            msg_id
                        )
            except Exception as e:
                print(f"❌ 消费错误: {e}")
                await asyncio.sleep(1)
    
    async def start_all_consumers(self):
        """启动所有消费者"""
        tasks = [
            self.start_consumer(topic)
            for topic in self.subscribers.keys()
        ]
        await asyncio.gather(*tasks)
```

#### 1.5 Chroma 向量库初始化 (1小时)
```python
# tools/vector_db.py

import chromadb
from chromadb.config import Settings

class VectorDatabase:
    """向量数据库管理器"""
    
    def __init__(self, persist_directory='./data/chroma'):
        self.client = chromadb.Client(Settings(
            chroma_db_impl="duckdb+parquet",
            persist_directory=persist_directory
        ))
        
        # 创建集合
        self.product_knowledge = self.client.create_collection(
            name="product_knowledge",
            metadata={"hnsw:space": "cosine"}
        )
        
        self.customer_profiles = self.client.create_collection(
            name="customer_profiles",
            metadata={"hnsw:space": "cosine"}
        )
        
        self.marketing_templates = self.client.create_collection(
            name="marketing_templates",
            metadata={"hnsw:space": "cosine"}
        )
        
        print("✅ 向量数据库初始化完成")
    
    def add_product_knowledge(self, product_id: str, knowledge: str, metadata: dict = None):
        """添加商品知识"""
        self.product_knowledge.add(
            documents=[knowledge],
            metadatas=[metadata or {"product_id": product_id}],
            ids=[f"product_{product_id}"]
        )
    
    def query_product_knowledge(self, query: str, n_results: int = 3):
        """查询商品知识"""
        results = self.product_knowledge.query(
            query_texts=[query],
            n_results=n_results
        )
        return results
```

#### 1.6 Agent 基类 (1小时)
```python
# agents/base_agent.py

from abc import ABC, abstractmethod
from typing import Dict, Any
from tools.message_bus import AgentMessageBus

class BaseAgent(ABC):
    """Agent 基类"""
    
    def __init__(self, name: str, message_bus: AgentMessageBus):
        self.name = name
        self.message_bus = message_bus
        print(f"🤖 {self.name} Agent 初始化完成")
    
    @abstractmethod
    async def process(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """处理消息（子类必须实现）"""
        pass
    
    async def publish(self, topic: str, action: str, payload: Dict[str, Any]):
        """发布消息到其他 Agent"""
        await self.message_bus.publish(topic, {
            "source": self.name,
            "action": action,
            "payload": payload
        })
    
    async def subscribe(self, topic: str):
        """订阅主题"""
        await self.message_bus.subscribe(topic, self.process)
```

#### 1.7 测试基础设施 (2小时)
```python
# tests/test_infrastructure.py

import asyncio
import pytest
from tools.message_bus import AgentMessageBus
from tools.vector_db import VectorDatabase
from backend.core.database import SessionLocal, Customer

@pytest.mark.asyncio
async def test_message_bus():
    """测试消息总线"""
    bus = AgentMessageBus()
    
    received = []
    
    async def handler(message):
        received.append(message)
    
    await bus.subscribe("test", handler)
    
    # 发布消息
    await bus.publish("test", {
        "source": "test_sender",
        "action": "test_action",
        "payload": {"test": "data"}
    })
    
    # 启动消费者（1秒后停止）
    task = asyncio.create_task(bus.start_consumer("test"))
    await asyncio.sleep(2)
    task.cancel()
    
    assert len(received) > 0
    print("✅ 消息总线测试通过")

def test_vector_db():
    """测试向量数据库"""
    vdb = VectorDatabase()
    
    # 添加知识
    vdb.add_product_knowledge(
        "iPhone_13",
        "iPhone 13 Pro, 256GB, 远峰蓝色, 99新, A15芯片",
        {"category": "手机"}
    )
    
    # 查询知识
    results = vdb.query_product_knowledge("这个手机有什么特点？")
    
    assert len(results['documents']) > 0
    print("✅ 向量数据库测试通过")

def test_sqlite_db():
    """测试 SQLite 数据库"""
    db = SessionLocal()
    
    # 创建客户
    customer = Customer(
        id="test_001",
        xianyu_id="xianyu_test_001",
        name="测试客户"
    )
    db.add(customer)
    db.commit()
    
    # 查询客户
    result = db.query(Customer).filter_by(id="test_001").first()
    
    assert result is not None
    assert result.name == "测试客户"
    
    # 清理
    db.delete(result)
    db.commit()
    db.close()
    
    print("✅ SQLite 数据库测试通过")

if __name__ == "__main__":
    # 运行测试
    asyncio.run(test_message_bus())
    test_vector_db()
    test_sqlite_db()
    print("\n🎉 基础设施测试全部通过！")
```

### 验收标准
```
✅ 项目目录结构完整
✅ 所有依赖安装成功
✅ SQLite 数据库创建成功
✅ Redis 连接正常
✅ Chroma 向量库初始化成功
✅ Agent 基类定义完成
✅ 所有基础设施测试通过
```

---

## Phase 2: 感知层 (Day 3-4)

### 目标
实现消息监控和市场监控 Agent

### 任务清单

#### 2.1 消息监控 Agent (4小时)
```python
# agents/perception/message_monitor.py

from agents.base_agent import BaseAgent
from typing import Dict, Any
import asyncio

class MessageMonitorAgent(BaseAgent):
    """消息监控 Agent - 感知层核心"""
    
    def __init__(self, message_bus):
        super().__init__("message_monitor", message_bus)
        self.websocket = None
    
    async def process(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """处理消息"""
        action = message.get("action")
        
        if action == "new_message":
            # 解析消息
            parsed = await self.parse_message(message["payload"])
            
            # 发布到记忆层
            await self.publish("memory", "message_received", parsed)
            
            return parsed
    
    async def parse_message(self, raw_message: Dict[str, Any]) -> Dict[str, Any]:
        """解析消息内容"""
        return {
            "chat_id": raw_message.get("chat_id"),
            "customer_id": raw_message.get("customer_id"),
            "content": raw_message.get("content"),
            "intent": await self.detect_intent(raw_message.get("content")),
            "urgency": await self.assess_urgency(raw_message.get("content")),
            "timestamp": raw_message.get("timestamp")
        }
    
    async def detect_intent(self, content: str) -> str:
        """检测消息意图"""
        if any(word in content for word in ["在吗", "还在吗", "有货吗"]):
            return "availability_check"
        elif any(word in content for word in ["便宜", "优惠", "折扣"]):
            return "negotiation"
        elif any(word in content for word in ["质量", "怎么样", "好"]):
            return "quality_inquiry"
        elif any(word in content for word in ["退款", "退货", "投诉"]):
            return "complaint"
        else:
            return "general_inquiry"
    
    async def assess_urgency(self, content: str) -> str:
        """评估紧急程度"""
        if any(word in content for word in ["急", "快点", "马上"]):
            return "HIGH"
        elif any(word in content for word in ["尽快", "今天"]):
            return "MEDIUM"
        else:
            return "LOW"
    
    async def start_websocket_monitor(self, cookie: str):
        """启动 WebSocket 监控"""
        # TODO: 实现 WebSocket 连接
        print(f"🔌 {self.name} 开始监控 WebSocket...")
        pass
```

#### 2.2 市场监控 Agent (4小时)
```python
# agents/perception/market_monitor.py

from agents.base_agent import BaseAgent
from typing import Dict, Any
import asyncio

class MarketMonitorAgent(BaseAgent):
    """市场监控 Agent - 感知层"""
    
    def __init__(self, message_bus):
        super().__init__("market_monitor", message_bus)
    
    async def process(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """处理消息"""
        action = message.get("action")
        
        if action == "scan_market":
            # 扫描市场
            result = await self.scan_hot_items(message["payload"])
            
            # 发布到记忆层
            await self.publish("memory", "market_data", result)
            
            return result
    
    async def scan_hot_items(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """扫描热门商品"""
        category = params.get("category", "全部")
        
        # TODO: 使用 Playwright 爬取闲鱼热门商品
        hot_items = []
        
        return {
            "category": category,
            "hot_items": hot_items,
            "timestamp": asyncio.get_event_loop().time()
        }
    
    async def track_price_trends(self, product_id: str):
        """追踪价格趋势"""
        # TODO: 实现价格追踪
        pass
    
    async def start_periodic_scan(self, interval: int = 3600):
        """启动定时扫描（每小时）"""
        while True:
            await self.scan_hot_items({"category": "全部"})
            await asyncio.sleep(interval)
```

#### 2.3 感知层测试 (2小时)
```python
# tests/test_perception.py

import asyncio
from agents.perception.message_monitor import MessageMonitorAgent
from agents.perception.market_monitor import MarketMonitorAgent
from tools.message_bus import AgentMessageBus

async def test_message_monitor():
    """测试消息监控 Agent"""
    bus = AgentMessageBus()
    agent = MessageMonitorAgent(bus)
    
    # 模拟消息
    test_message = {
        "action": "new_message",
        "payload": {
            "chat_id": "chat_001",
            "customer_id": "customer_001",
            "content": "这个商品还在吗？便宜点吧",
            "timestamp": "2026-03-23T03:00:00Z"
        }
    }
    
    result = await agent.process(test_message)
    
    assert result["intent"] == "availability_check"
    assert result["urgency"] in ["HIGH", "MEDIUM", "LOW"]
    print("✅ 消息监控 Agent 测试通过")

async def test_market_monitor():
    """测试市场监控 Agent"""
    bus = AgentMessageBus()
    agent = MarketMonitorAgent(bus)
    
    result = await agent.process({
        "action": "scan_market",
        "payload": {"category": "电子产品"}
    })
    
    assert "hot_items" in result
    print("✅ 市场监控 Agent 测试通过")

if __name__ == "__main__":
    asyncio.run(test_message_monitor())
    asyncio.run(test_market_monitor())
    print("\n🎉 感知层测试全部通过！")
```

### 验收标准
```
✅ 消息监控 Agent 实现完成
✅ 市场监控 Agent 实现完成
✅ 意图识别功能正常
✅ 紧急程度评估正常
✅ 消息发布到记忆层正常
✅ 所有感知层测试通过
```

---

## Phase 3: 记忆层 (Day 5-6)

### 任务清单

#### 3.1 客户画像 Agent (4小时)
```python
# agents/memory/customer_profile.py

from agents.base_agent import BaseAgent
from typing import Dict, Any
from backend.core.database import SessionLocal, Customer
from tools.vector_db import VectorDatabase
import json

class CustomerProfileAgent(BaseAgent):
    """客户画像 Agent - 记忆层核心"""
    
    def __init__(self, message_bus):
        super().__init__("customer_profile", message_bus)
        self.db = SessionLocal()
        self.vdb = VectorDatabase()
    
    async def process(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """处理消息"""
        action = message.get("action")
        
        if action == "message_received":
            # 从消息中提取客户信息
            customer_id = message["payload"]["customer_id"]
            
            # 获取或创建客户画像
            profile = await self.get_or_create_profile(customer_id)
            
            # 更新画像
            await self.update_profile(profile, message["payload"])
            
            # 发布到大脑层
            await self.publish("brain", "customer_profile_ready", {
                "customer_id": customer_id,
                "profile": profile
            })
            
            return profile
    
    async def get_or_create_profile(self, customer_id: str) -> Dict[str, Any]:
        """获取或创建客户画像"""
        # 从数据库查询
        customer = self.db.query(Customer).filter_by(id=customer_id).first()
        
        if not customer:
            # 创建新客户
            customer = Customer(
                id=customer_id,
                xianyu_id=f"xianyu_{customer_id}",
                behavior={},
                preferences={},
                purchase_history=[]
            )
            self.db.add(customer)
            self.db.commit()
        
        return {
            "id": customer.id,
            "name": customer.name,
            "region": customer.region,
            "clv_score": customer.clv_score,
            "behavior": customer.behavior or {},
            "preferences": customer.preferences or {}
        }
    
    async def update_profile(self, profile: Dict[str, Any], message_data: Dict[str, Any]):
        """更新客户画像"""
        # 更新行为数据
        if "behavior" not in profile:
            profile["behavior"] = {}
        
        # 记录响应时间
        if "response_times" not in profile["behavior"]:
            profile["behavior"]["response_times"] = []
        
        # 更新数据库
        customer = self.db.query(Customer).filter_by(id=profile["id"]).first()
        if customer:
            customer.behavior = profile["behavior"]
            self.db.commit()
```

#### 3.2 商品知识 Agent (4小时)
```python
# agents/memory/product_knowledge.py

from agents.base_agent import BaseAgent
from typing import Dict, Any
from tools.vector_db import VectorDatabase

class ProductKnowledgeAgent(BaseAgent):
    """商品知识 Agent - 记忆层"""
    
    def __init__(self, message_bus):
        super().__init__("product_knowledge", message_bus)
        self.vdb = VectorDatabase()
    
    async def process(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """处理消息"""
        action = message.get("action")
        
        if action == "query_product":
            # 查询商品知识
            result = await self.query_knowledge(
                message["payload"]["product_id"],
                message["payload"]["question"]
            )
            
            return result
    
    async def add_knowledge(self, product_id: str, knowledge: Dict[str, Any]):
        """添加商品知识"""
        # 向量化存储
        knowledge_text = f"{knowledge['title']} {knowledge['description']} {' '.join(knowledge.get('selling_points', []))}"
        
        self.vdb.add_product_knowledge(
            product_id,
            knowledge_text,
            metadata={
                "category": knowledge.get("category"),
                "price": knowledge.get("price")
            }
        )
    
    async def query_knowledge(self, product_id: str, question: str) -> str:
        """查询商品知识（RAG）"""
        # 向量检索
        results = self.vdb.query_product_knowledge(question, n_results=3)
        
        # 返回最相关知识
        if results['documents']:
            return results['documents'][0][0]
        else:
            return "暂无相关知识"
```

#### 3.3 记忆层测试 (2小时)
```python
# tests/test_memory.py

import asyncio
from agents.memory.customer_profile import CustomerProfileAgent
from agents.memory.product_knowledge import ProductKnowledgeAgent
from tools.message_bus import AgentMessageBus

async def test_customer_profile():
    """测试客户画像 Agent"""
    bus = AgentMessageBus()
    agent = CustomerProfileAgent(bus)
    
    # 模拟消息
    test_message = {
        "action": "message_received",
        "payload": {
            "customer_id": "test_customer_001",
            "content": "你好，这个商品还在吗？"
        }
    }
    
    profile = await agent.process(test_message)
    
    assert "id" in profile
    assert "behavior" in profile
    print("✅ 客户画像 Agent 测试通过")

async def test_product_knowledge():
    """测试商品知识 Agent"""
    bus = AgentMessageBus()
    agent = ProductKnowledgeAgent(bus)
    
    # 添加知识
    await agent.add_knowledge("iPhone_13", {
        "title": "iPhone 13 Pro",
        "description": "256GB 远峰蓝色 99新",
        "category": "手机",
        "selling_points": ["A15芯片", "Pro级摄像头"]
    })
    
    # 查询知识
    result = await agent.process({
        "action": "query_product",
        "payload": {
            "product_id": "iPhone_13",
            "question": "这个手机有什么特点？"
        }
    })
    
    assert result is not None
    print("✅ 商品知识 Agent 测试通过")

if __name__ == "__main__":
    asyncio.run(test_customer_profile())
    asyncio.run(test_product_knowledge())
    print("\n🎉 记忆层测试全部通过！")
```

### 验收标准
```
✅ 客户画像 Agent 实现完成
✅ 商品知识 Agent 实现完成
✅ 向量存储功能正常
✅ RAG 检索功能正常
✅ 消息发布到大脑层正常
✅ 所有记忆层测试通过
```

---

## Phase 4: 大脑层 (Day 7-8)

### 任务清单

#### 4.1 决策引擎 Agent (4小时)
```python
# agents/brain/decision_engine.py

from agents.base_agent import BaseAgent
from typing import Dict, Any
import openai

class DecisionEngineAgent(BaseAgent):
    """决策引擎 Agent - 大脑层核心"""
    
    def __init__(self, message_bus, api_key: str, api_url: str):
        super().__init__("decision_engine", message_bus)
        openai.api_key = api_key
        openai.api_base = api_url
    
    async def process(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """处理消息"""
        action = message.get("action")
        
        if action == "customer_profile_ready":
            # 做出决策
            decision = await self.make_decision(message["payload"])
            
            # 发布到行动层
            await self.publish("action", "execute_action", decision)
            
            return decision
    
    async def make_decision(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """智能决策"""
        # 构建提示词
        prompt = f"""
        你是一个闲鱼卖家AI助手，需要根据以下信息做出决策：
        
        客户画像: {context['profile']}
        当前消息: {context.get('message', {})}
        
        请给出你的决策建议（JSON格式）：
        {{
            "action": "回复动作类型",
            "message": "建议的回复内容",
            "strategy": "策略类型",
            "confidence": 0.0-1.0
        }}
        """
        
        # 调用 AI
        response = openai.ChatCompletion.create(
            model="doubao-pro-32k",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7
        )
        
        # 解析决策
        decision_text = response.choices[0].message.content
        
        return {
            "action": "reply_message",
            "message": decision_text,
            "strategy": "auto",
            "confidence": 0.85
        }
```

#### 4.2 议价策略 Agent (4小时)
```python
# agents/brain/negotiation.py

from agents.base_agent import BaseAgent
from typing import Dict, Any

class NegotiationAgent(BaseAgent):
    """议价策略 Agent - 大脑层"""
    
    STRATEGIES = {
        "温和型": {"initial_discount": 0.05, "max_discount": 0.15},
        "激进型": {"initial_discount": 0.10, "max_discount": 0.25},
        "专家型": {"initial_discount": 0.03, "max_discount": 0.10}
    }
    
    def __init__(self, message_bus):
        super().__init__("negotiation", message_bus)
    
    async def process(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """处理消息"""
        action = message.get("action")
        
        if action == "negotiate":
            return await self.negotiate(
                message["payload"]["customer_id"],
                message["payload"]["product_id"],
                message["payload"]["offer_price"]
            )
    
    async def negotiate(self, customer_id: str, product_id: str, offer_price: float) -> Dict[str, Any]:
        """智能议价"""
        # 识别客户类型
        customer_type = await self.classify_customer(customer_id)
        
        # 选择策略
        strategy = self.STRATEGIES[customer_type]
        
        # 计算反报价
        counter_offer = await self.calculate_counter_offer(
            product_id, offer_price, strategy
        )
        
        return {
            "counter_offer": counter_offer,
            "strategy": customer_type,
            "message": f"老板好！这个价格确实有点低了，最低可以给您 {counter_offer} 元"
        }
    
    async def classify_customer(self, customer_id: str) -> str:
        """识别客户类型"""
        # TODO: 基于客户画像分类
        return "温和型"
    
    async def calculate_counter_offer(self, product_id: str, offer: float, strategy: Dict) -> float:
        """计算反报价"""
        # TODO: 实现动态定价算法
        base_price = 5000  # 假设基础价格
        min_price = base_price * (1 - strategy["max_discount"])
        return max(offer, min_price)
```

#### 4.3 大脑层测试 (2小时)
```python
# tests/test_brain.py

import asyncio
from agents.brain.decision_engine import DecisionEngineAgent
from agents.brain.negotiation import NegotiationAgent
from tools.message_bus import AgentMessageBus

async def test_decision_engine():
    """测试决策引擎 Agent"""
    bus = AgentMessageBus()
    agent = DecisionEngineAgent(
        bus,
        api_key="74378c22-4bf8-4280-9f1a-40c31aee8a30",
        api_url="https://ark.cn-beijing.volces.com/api/v3"
    )
    
    # 模拟消息
    test_message = {
        "action": "customer_profile_ready",
        "payload": {
            "profile": {"id": "test_001", "name": "测试客户"},
            "message": {"content": "你好，这个商品还在吗？"}
        }
    }
    
    decision = await agent.process(test_message)
    
    assert "action" in decision
    assert "message" in decision
    print("✅ 决策引擎 Agent 测试通过")

async def test_negotiation():
    """测试议价策略 Agent"""
    bus = AgentMessageBus()
    agent = NegotiationAgent(bus)
    
    result = await agent.process({
        "action": "negotiate",
        "payload": {
            "customer_id": "test_001",
            "product_id": "iPhone_13",
            "offer_price": 4500
        }
    })
    
    assert "counter_offer" in result
    assert "strategy" in result
    print("✅ 议价策略 Agent 测试通过")

if __name__ == "__main__":
    asyncio.run(test_decision_engine())
    asyncio.run(test_negotiation())
    print("\n🎉 大脑层测试全部通过！")
```

### 验收标准
```
✅ 决策引擎 Agent 实现完成
✅ 议价策略 Agent 实现完成
✅ AI 决策功能正常
✅ 议价算法正常
✅ 消息发布到行动层正常
✅ 所有大脑层测试通过
```

---

## Phase 5: 行动层 (Day 9-10)

### 任务清单

#### 5.1 自动回复 Agent (4小时)
```python
# agents/action/reply.py

from agents.base_agent import BaseAgent
from typing import Dict, Any

class ReplyAgent(BaseAgent):
    """自动回复 Agent - 行动层核心"""
    
    def __init__(self, message_bus):
        super().__init__("auto_reply", message_bus)
    
    async def process(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """处理消息"""
        action = message.get("action")
        
        if action == "execute_action":
            # 执行回复
            result = await self.execute_reply(message["payload"])
            
            # 发布到记忆层（记录历史）
            await self.publish("memory", "action_completed", result)
            
            return result
    
    async def execute_reply(self, decision: Dict[str, Any]) -> Dict[str, Any]:
        """执行回复"""
        chat_id = decision.get("chat_id")
        message = decision.get("message")
        
        # TODO: 实际发送消息到闲鱼
        print(f"📤 发送消息到 {chat_id}: {message}")
        
        return {
            "status": "success",
            "chat_id": chat_id,
            "message": message,
            "timestamp": asyncio.get_event_loop().time()
        }
```

#### 5.2 行动层测试 (2小时)
```python
# tests/test_action.py

import asyncio
from agents.action.reply import ReplyAgent
from tools.message_bus import AgentMessageBus

async def test_reply_agent():
    """测试自动回复 Agent"""
    bus = AgentMessageBus()
    agent = ReplyAgent(bus)
    
    result = await agent.process({
        "action": "execute_action",
        "payload": {
            "chat_id": "chat_001",
            "message": "你好！商品可以拍，秒发货哦~"
        }
    })
    
    assert result["status"] == "success"
    print("✅ 自动回复 Agent 测试通过")

if __name__ == "__main__":
    asyncio.run(test_reply_agent())
    print("\n🎉 行动层测试全部通过！")
```

### 验收标准
```
✅ 自动回复 Agent 实现完成
✅ 消息执行功能正常
✅ 反馈到记忆层正常
✅ 所有行动层测试通过
```

---

## Phase 6: 集成测试 (Day 11-12)

### 目标
测试完整的5层架构协作流程

### 任务清单

#### 6.1 端到端测试 (4小时)
```python
# tests/test_integration.py

import asyncio
from tools.message_bus import AgentMessageBus
from agents.perception.message_monitor import MessageMonitorAgent
from agents.memory.customer_profile import CustomerProfileAgent
from agents.brain.decision_engine import DecisionEngineAgent
from agents.action.reply import ReplyAgent

async def test_full_flow():
    """测试完整流程"""
    print("\n🚀 开始端到端测试...\n")
    
    # 1. 初始化消息总线
    bus = AgentMessageBus()
    print("✅ 消息总线初始化完成")
    
    # 2. 初始化所有 Agent
    perception = MessageMonitorAgent(bus)
    memory = CustomerProfileAgent(bus)
    brain = DecisionEngineAgent(
        bus,
        api_key="74378c22-4bf8-4280-9f1a-40c31aee8a30",
        api_url="https://ark.cn-beijing.volces.com/api/v3"
    )
    action = ReplyAgent(bus)
    
    # 3. 订阅主题
    await perception.subscribe("perception")
    await memory.subscribe("memory")
    await brain.subscribe("brain")
    await action.subscribe("action")
    
    print("✅ 所有 Agent 初始化完成\n")
    
    # 4. 启动所有消费者
    consumers = asyncio.create_task(bus.start_all_consumers())
    
    # 5. 模拟新消息到达
    print("📨 模拟新消息到达...")
    await bus.publish("perception", {
        "source": "system",
        "action": "new_message",
        "payload": {
            "chat_id": "chat_001",
            "customer_id": "customer_001",
            "content": "你好，这个商品还在吗？便宜点吧",
            "timestamp": "2026-03-23T03:00:00Z"
        }
    })
    
    # 6. 等待处理完成
    await asyncio.sleep(5)
    
    # 7. 停止消费者
    consumers.cancel()
    
    print("\n✅ 端到端测试完成！")

if __name__ == "__main__":
    asyncio.run(test_full_flow())
```

#### 6.2 性能测试 (2小时)
```python
# tests/test_performance.py

import asyncio
import time
from tools.message_bus import AgentMessageBus

async def test_throughput():
    """测试吞吐量"""
    bus = AgentMessageBus()
    
    start_time = time.time()
    message_count = 100
    
    for i in range(message_count):
        await bus.publish("test", {
            "source": "test",
            "action": "test_action",
            "payload": {"index": i}
        })
    
    elapsed = time.time() - start_time
    tps = message_count / elapsed
    
    print(f"✅ 吞吐量测试: {tps:.2f} TPS")
    assert tps > 50  # 至少 50 TPS

async def test_latency():
    """测试延迟"""
    bus = AgentMessageBus()
    
    start_time = time.time()
    
    await bus.publish("test", {
        "source": "test",
        "action": "test_action",
        "payload": {}
    })
    
    elapsed = time.time() - start_time
    
    print(f"✅ 延迟测试: {elapsed*1000:.2f} ms")
    assert elapsed < 0.1  # 小于 100ms

if __name__ == "__main__":
    asyncio.run(test_throughput())
    asyncio.run(test_latency())
    print("\n🎉 性能测试全部通过！")
```

### 验收标准
```
✅ 端到端测试通过
✅ 消息流转正常
✅ 吞吐量 > 50 TPS
✅ 延迟 < 100ms
✅ 所有 Agent 协作正常
```

---

## Phase 7: APP 开发 (Day 13+)

### 前置条件
```
✅ 5层架构搭建完成
✅ 所有测试通过
✅ 性能达标
```

### 后续计划
```
Phase 1: PWA 快速验证 (3天)
Phase 2: 原生 App 完整功能 (7天)
```

---

## 📋 总体验收清单

```
✅ Phase 1: 基础设施层
  ✅ 项目结构完整
  ✅ 数据库创建成功
  ✅ Redis 连接正常
  ✅ 向量库初始化成功
  ✅ Agent 基类定义完成

✅ Phase 2: 感知层
  ✅ 消息监控 Agent 实现
  ✅ 市场监控 Agent 实现
  ✅ 意图识别功能正常

✅ Phase 3: 记忆层
  ✅ 客户画像 Agent 实现
  ✅ 商品知识 Agent 实现
  ✅ 向量存储检索正常

✅ Phase 4: 大脑层
  ✅ 决策引擎 Agent 实现
  ✅ 议价策略 Agent 实现
  ✅ AI 决策功能正常

✅ Phase 5: 行动层
  ✅ 自动回复 Agent 实现
  ✅ 消息执行功能正常

✅ Phase 6: 集成测试
  ✅ 端到端测试通过
  ✅ 性能测试达标
  ✅ 所有 Agent 协作正常
```

---

## 🚀 开始执行

**现在开始 Phase 1: 基础设施层搭建**

准备好的话，回复 **"开始"** 我立即开始创建项目结构和代码！🦞
