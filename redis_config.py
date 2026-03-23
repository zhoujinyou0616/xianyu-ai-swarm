"""
Redis 配置文件
用于连接 Redis 消息队列
"""

import os
from typing import Optional

class RedisConfig:
    """Redis 连接配置"""
    
    # Redis 连接信息
    REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
    REDIS_DB = int(os.getenv("REDIS_DB", "0"))
    REDIS_PASSWORD: Optional[str] = os.getenv("REDIS_PASSWORD", None)
    
    # Redis 连接池配置
    REDIS_MAX_CONNECTIONS = int(os.getenv("REDIS_MAX_CONNECTIONS", "10"))
    REDIS_SOCKET_TIMEOUT = int(os.getenv("REDIS_SOCKET_TIMEOUT", "5"))
    REDIS_SOCKET_CONNECT_TIMEOUT = int(os.getenv("REDIS_SOCKET_CONNECT_TIMEOUT", "5"))
    
    # Redis Stream 配置
    STREAM_NAME = "xianyu_messages"
    CONSUMER_GROUP = "xianyu_agents"
    CONSUMER_NAME = "agent_1"
    
    @classmethod
    def get_redis_url(cls) -> str:
        """获取 Redis 连接 URL"""
        if cls.REDIS_PASSWORD:
            return f"redis://:{cls.REDIS_PASSWORD}@{cls.REDIS_HOST}:{cls.REDIS_PORT}/{cls.REDIS_DB}"
        return f"redis://{cls.REDIS_HOST}:{cls.REDIS_PORT}/{cls.REDIS_DB}"
    
    @classmethod
    def get_config_dict(cls) -> dict:
        """获取配置字典"""
        return {
            "host": cls.REDIS_HOST,
            "port": cls.REDIS_PORT,
            "db": cls.REDIS_DB,
            "password": cls.REDIS_PASSWORD,
            "max_connections": cls.REDIS_MAX_CONNECTIONS,
            "socket_timeout": cls.REDIS_SOCKET_TIMEOUT,
            "socket_connect_timeout": cls.REDIS_SOCKET_CONNECT_TIMEOUT,
        }


# 测试连接
if __name__ == "__main__":
    import redis
    
    print("🔍 测试 Redis 连接...")
    print(f"   Host: {RedisConfig.REDIS_HOST}")
    print(f"   Port: {RedisConfig.REDIS_PORT}")
    print(f"   DB: {RedisConfig.REDIS_DB}")
    
    try:
        client = redis.Redis(**RedisConfig.get_config_dict())
        result = client.ping()
        print(f"✅ Redis 连接成功: {result}")
        
        # 测试基本操作
        client.set("test_key", "test_value", ex=10)
        value = client.get("test_key")
        print(f"✅ 测试写入/读取: {value.decode()}")
        
        # 获取 Redis 信息
        info = client.info("server")
        print(f"✅ Redis 版本: {info['redis_version']}")
        print(f"✅ 运行模式: {info['redis_mode']}")
        
    except Exception as e:
        print(f"❌ Redis 连接失败: {e}")
