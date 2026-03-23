# Redis 安装和配置指南

## Redis 安装完成 ✅

### 安装信息
- **安装方式**: Docker 容器
- **镜像版本**: redis:7-alpine
- **容器名称**: redis-xianyu
- **端口映射**: 6379:6379
- **运行模式**: standalone
- **Redis 版本**: 7.4.8

### 容器状态
```bash
CONTAINER ID   IMAGE            STATUS          PORTS
baead0d30909   redis:7-alpine   Up 3 seconds    0.0.0.0:6379->6379/tcp
```

## 使用指南

### 1. 基本命令

#### 启动 Redis 容器
```bash
/Applications/Docker.app/Contents/Resources/bin/docker start redis-xianyu
```

#### 停止 Redis 容器
```bash
/Applications/Docker.app/Contents/Resources/bin/docker stop redis-xianyu
```

#### 重启 Redis 容器
```bash
/Applications/Docker.app/Contents/Resources/bin/docker restart redis-xianyu
```

#### 查看 Redis 日志
```bash
/Applications/Docker.app/Contents/Resources/bin/docker logs redis-xianyu
```

### 2. 连接 Redis

#### 使用 redis-cli 连接
```bash
/Applications/Docker.app/Contents/Resources/bin/docker exec redis-xianyu redis-cli
```

#### 测试连接
```bash
/Applications/Docker.app/Contents/Resources/bin/docker exec redis-xianyu redis-cli ping
# 输出: PONG
```

#### 查看 Redis 信息
```bash
/Applications/Docker.app/Contents/Resources/bin/docker exec redis-xianyu redis-cli INFO server
```

### 3. Python 连接

#### 配置文件
```python
from redis_config import RedisConfig
import redis

# 方式 1: 使用配置字典
client = redis.Redis(**RedisConfig.get_config_dict())

# 方式 2: 使用连接 URL
client = redis.from_url(RedisConfig.get_redis_url())
```

#### 测试连接
```bash
cd /Users/eugene/ownerspace/xianyu-ai-swarm
python3 redis_config.py
```

### 4. Redis 数据结构

#### String (字符串)
```python
# 设置值
client.set("user:1:name", "张三")

# 获取值
name = client.get("user:1:name")

# 设置过期时间 (秒)
client.setex("session:123", 3600, "user_data")
```

#### Hash (哈希)
```python
# 设置哈希字段
client.hset("user:1", mapping={
    "name": "张三",
    "age": 25,
    "city": "北京"
})

# 获取单个字段
name = client.hget("user:1", "name")

# 获取所有字段
user_data = client.hgetall("user:1")
```

#### List (列表)
```python
# 添加到列表
client.lpush("messages", "消息1", "消息2", "消息3")

# 获取列表范围
messages = client.lrange("messages", 0, -1)
```

#### Stream (流) - 用于消息队列
```python
# 添加消息到 Stream
client.xadd("xianyu_messages", {
    "user_id": "123",
    "message": "你好，这个还在吗？",
    "timestamp": "2026-03-23 03:30:00"
})

# 读取消息
messages = client.xread({"xianyu_messages": "0"}, count=10)
```

### 5. 项目配置

#### 环境变量 (可选)
```bash
# 在 .env 文件中配置
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_DB=0
REDIS_PASSWORD=  # 无密码
REDIS_MAX_CONNECTIONS=10
```

#### 配置文件位置
```
/Users/eugene/ownerspace/xianyu-ai-swarm/redis_config.py
```

### 6. 常见问题

#### Q: Redis 容器没有启动?
```bash
# 检查容器状态
/Applications/Docker.app/Contents/Resources/bin/docker ps -a | grep redis

# 启动容器
/Applications/Docker.app/Contents/Resources/bin/docker start redis-xianyu
```

#### Q: 无法连接到 Redis?
```bash
# 检查端口是否被占用
lsof -i :6379

# 检查 Redis 是否运行
/Applications/Docker.app/Contents/Resources/bin/docker exec redis-xianyu redis-cli ping
```

#### Q: 如何清空 Redis 数据?
```bash
# ⚠️ 危险操作：清空所有数据
/Applications/Docker.app/Contents/Resources/bin/docker exec redis-xianyu redis-cli FLUSHALL
```

### 7. 性能优化

#### 内存优化
```bash
# 查看内存使用
/Applications/Docker.app/Contents/Resources/bin/docker exec redis-xianyu redis-cli INFO memory

# 设置最大内存 (可选)
/Applications/Docker.app/Contents/Resources/bin/docker exec redis-xianyu redis-cli CONFIG SET maxmemory 256mb
```

#### 持久化
```bash
# Redis 默认不开启持久化
# 如需持久化，可以挂载数据卷：
docker run -d \
  --name redis-xianyu \
  -p 6379:6379 \
  -v /Users/eugene/ownerspace/xianyu-ai-swarm/data/redis:/data \
  redis:7-alpine \
  redis-server --appendonly yes
```

### 8. 监控和调试

#### 实时监控
```bash
# 监控所有命令
/Applications/Docker.app/Contents/Resources/bin/docker exec redis-xianyu redis-cli MONITOR
```

#### 查看统计信息
```bash
# 查看所有统计信息
/Applications/Docker.app/Contents/Resources/bin/docker exec redis-xianyu redis-cli INFO

# 查看客户端连接
/Applications/Docker.app/Contents/Resources/bin/docker exec redis-xianyu redis-cli CLIENT LIST
```

---

**安装时间**: 2026-03-23 03:33
**安装人**: AutoClaw 🦞
