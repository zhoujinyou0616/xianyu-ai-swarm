"""
工具函数集合
"""

import os
import json
import hashlib
from datetime import datetime
from typing import Dict, Any, Optional
import asyncio


def load_config(config_path: str = "./config.json") -> Dict[str, Any]:
    """
    加载配置文件
    
    Args:
        config_path: 配置文件路径
        
    Returns:
        配置字典
    """
    if not os.path.exists(config_path):
        return {}
    
    with open(config_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_config(config: Dict[str, Any], config_path: str = "./config.json"):
    """
    保存配置文件
    
    Args:
        config: 配置字典
        config_path: 配置文件路径
    """
    os.makedirs(os.path.dirname(config_path) if os.path.dirname(config_path) else '.', exist_ok=True)
    
    with open(config_path, 'w', encoding='utf-8') as f:
        json.dump(config, f, indent=2, ensure_ascii=False)


def generate_id(prefix: str = "") -> str:
    """
    生成唯一ID
    
    Args:
        prefix: ID 前缀
        
    Returns:
        唯一ID
    """
    import uuid
    return f"{prefix}{uuid.uuid4().hex}"


def hash_password(password: str) -> str:
    """
    密码哈希
    
    Args:
        password: 明文密码
        
    Returns:
        哈希后的密码
    """
    return hashlib.sha256(password.encode()).hexdigest()


def verify_password(password: str, password_hash: str) -> bool:
    """
    验证密码
    
    Args:
        password: 明文密码
        password_hash: 哈希密码
        
    Returns:
        是否匹配
    """
    return hash_password(password) == password_hash


def format_datetime(dt: datetime = None) -> str:
    """
    格式化日期时间
    
    Args:
        dt: datetime 对象
        
    Returns:
        格式化字符串
    """
    if dt is None:
        dt = datetime.now()
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def parse_datetime(dt_str: str) -> Optional[datetime]:
    """
    解析日期时间字符串
    
    Args:
        dt_str: 日期时间字符串
        
    Returns:
        datetime 对象
    """
    try:
        return datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S")
    except:
        return None


async def retry_async(
    func,
    max_retries: int = 3,
    delay: float = 1.0,
    *args,
    **kwargs
):
    """
    异步重试
    
    Args:
        func: 异步函数
        max_retries: 最大重试次数
        delay: 重试延迟（秒）
        
    Returns:
        函数结果
    """
    for attempt in range(max_retries):
        try:
            return await func(*args, **kwargs)
        except Exception as e:
            if attempt == max_retries - 1:
                raise
            await asyncio.sleep(delay)
    
    return None


class Singleton:
    """单例模式基类"""
    
    _instances = {}
    
    def __new__(cls, *args, **kwargs):
        if cls not in cls._instances:
            cls._instances[cls] = super().__new__(cls)
        return cls._instances[cls]


# 环境变量工具
def get_env(key: str, default: str = None) -> Optional[str]:
    """获取环境变量"""
    return os.getenv(key, default)


def set_env(key: str, value: str):
    """设置环境变量"""
    os.environ[key] = value


# 路径工具
def ensure_dir(path: str):
    """确保目录存在"""
    os.makedirs(path, exist_ok=True)


def get_file_size(file_path: str) -> int:
    """获取文件大小"""
    if not os.path.exists(file_path):
        return 0
    return os.path.getsize(file_path)
