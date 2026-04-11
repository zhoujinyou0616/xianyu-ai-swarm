"""
Utility functions for xianyu-bridge

Security helpers, logging utilities, XianyuAutoAgent protocol utilities.
"""

import re
import json
import time
import hashlib
import base64
import struct
import random
from typing import Any, Dict, List


# ========== XianyuAutoAgent Protocol Utilities ==========

def trans_cookies(cookies_str: str) -> Dict[str, str]:
    """解析cookie字符串为字典 (XianyuAutoAgent版本)"""
    cookies = {}
    for cookie in cookies_str.split("; "):
        try:
            parts = cookie.split('=', 1)
            if len(parts) == 2:
                cookies[parts[0]] = parts[1]
        except:
            continue
    return cookies


def generate_mid() -> str:
    """生成mid (XianyuAutoAgent版本)"""
    random_part = int(1000 * random.random())
    timestamp = int(time.time() * 1000)
    return f"{random_part}{timestamp} 0"


def generate_uuid() -> str:
    """生成uuid (XianyuAutoAgent版本)"""
    timestamp = int(time.time() * 1000)
    return f"-{timestamp}1"


def generate_device_id_xianyu(user_id: str) -> str:
    """生成设备ID (XianyuAutoAgent版本 - UUID格式)"""
    chars = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    result = []

    for i in range(36):
        if i in [8, 13, 18, 23]:
            result.append("-")
        elif i == 14:
            result.append("4")
        else:
            if i == 19:
                rand_val = int(16 * random.random())
                result.append(chars[(rand_val & 0x3) | 0x8])
            else:
                rand_val = int(16 * random.random())
                result.append(chars[rand_val])

    return ''.join(result) + "-" + user_id


def generate_sign(t: str, token: str, data: str) -> str:
    """
    生成MD5签名 (XianyuAutoAgent版本)

    Args:
        t: 时间戳字符串
        token: H5 token
        data: 请求数据JSON字符串

    Returns:
        str: MD5签名字符串
    """
    app_key = "34839810"
    msg = f"{token}&{t}&{app_key}&{data}"
    return hashlib.md5(msg.encode('utf-8')).hexdigest()


class MessagePackDecoder:
    """MessagePack解码器的纯Python实现"""

    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0
        self.length = len(data)

    def read_byte(self) -> int:
        if self.pos >= self.length:
            raise ValueError("Unexpected end of data")
        byte = self.data[self.pos]
        self.pos += 1
        return byte

    def read_bytes(self, count: int) -> bytes:
        if self.pos + count > self.length:
            raise ValueError("Unexpected end of data")
        result = self.data[self.pos:self.pos + count]
        self.pos += count
        return result

    def read_uint8(self) -> int:
        return self.read_byte()

    def read_uint16(self) -> int:
        return struct.unpack('>H', self.read_bytes(2))[0]

    def read_uint32(self) -> int:
        return struct.unpack('>I', self.read_bytes(4))[0]

    def read_uint64(self) -> int:
        return struct.unpack('>Q', self.read_bytes(8))[0]

    def read_int8(self) -> int:
        return struct.unpack('>b', self.read_bytes(1))[0]

    def read_int16(self) -> int:
        return struct.unpack('>h', self.read_bytes(2))[0]

    def read_int32(self) -> int:
        return struct.unpack('>i', self.read_bytes(4))[0]

    def read_int64(self) -> int:
        return struct.unpack('>q', self.read_bytes(8))[0]

    def read_float32(self) -> float:
        return struct.unpack('>f', self.read_bytes(4))[0]

    def read_float64(self) -> float:
        return struct.unpack('>d', self.read_bytes(8))[0]

    def read_string(self, length: int) -> str:
        return self.read_bytes(length).decode('utf-8')

    def decode_value(self) -> Any:
        """解码单个MessagePack值"""
        if self.pos >= self.length:
            raise ValueError("Unexpected end of data")

        format_byte = self.read_byte()

        # Positive fixint (0xxxxxxx)
        if format_byte <= 0x7f:
            return format_byte

        # Fixmap (1000xxxx)
        elif 0x80 <= format_byte <= 0x8f:
            size = format_byte & 0x0f
            return self.decode_map(size)

        # Fixarray (1001xxxx)
        elif 0x90 <= format_byte <= 0x9f:
            size = format_byte & 0x0f
            return self.decode_array(size)

        # Fixstr (101xxxxx)
        elif 0xa0 <= format_byte <= 0xbf:
            size = format_byte & 0x1f
            return self.read_string(size)

        # nil
        elif format_byte == 0xc0:
            return None

        # false
        elif format_byte == 0xc2:
            return False

        # true
        elif format_byte == 0xc3:
            return True

        # bin 8
        elif format_byte == 0xc4:
            size = self.read_uint8()
            return self.read_bytes(size)

        # bin 16
        elif format_byte == 0xc5:
            size = self.read_uint16()
            return self.read_bytes(size)

        # bin 32
        elif format_byte == 0xc6:
            size = self.read_uint32()
            return self.read_bytes(size)

        # float 32
        elif format_byte == 0xca:
            return self.read_float32()

        # float 64
        elif format_byte == 0xcb:
            return self.read_float64()

        # uint 8
        elif format_byte == 0xcc:
            return self.read_uint8()

        # uint 16
        elif format_byte == 0xcd:
            return self.read_uint16()

        # uint 32
        elif format_byte == 0xce:
            return self.read_uint32()

        # uint 64
        elif format_byte == 0xcf:
            return self.read_uint64()

        # int 8
        elif format_byte == 0xd0:
            return self.read_int8()

        # int 16
        elif format_byte == 0xd1:
            return self.read_int16()

        # int 32
        elif format_byte == 0xd2:
            return self.read_int32()

        # int 64
        elif format_byte == 0xd3:
            return self.read_int64()

        # str 8
        elif format_byte == 0xd9:
            size = self.read_uint8()
            return self.read_string(size)

        # str 16
        elif format_byte == 0xda:
            size = self.read_uint16()
            return self.read_string(size)

        # str 32
        elif format_byte == 0xdb:
            size = self.read_uint32()
            return self.read_string(size)

        # array 16
        elif format_byte == 0xdc:
            size = self.read_uint16()
            return self.decode_array(size)

        # array 32
        elif format_byte == 0xdd:
            size = self.read_uint32()
            return self.decode_array(size)

        # map 16
        elif format_byte == 0xde:
            size = self.read_uint16()
            return self.decode_map(size)

        # map 32
        elif format_byte == 0xdf:
            size = self.read_uint32()
            return self.decode_map(size)

        # Negative fixint (111xxxxx)
        elif format_byte >= 0xe0:
            return format_byte - 256

        else:
            raise ValueError(f"Unknown format byte: 0x{format_byte:02x}")

    def decode_array(self, size: int) -> List[Any]:
        """解码数组"""
        result = []
        for _ in range(size):
            result.append(self.decode_value())
        return result

    def decode_map(self, size: int) -> Dict[Any, Any]:
        """解码映射"""
        result = {}
        for _ in range(size):
            key = self.decode_value()
            value = self.decode_value()
            result[key] = value
        return result

    def decode(self) -> Any:
        """解码MessagePack数据"""
        try:
            return self.decode_value()
        except Exception as e:
            return base64.b64encode(self.data).decode('utf-8')


def decrypt(data: str) -> str:
    """
    解密函数 (XianyuAutoAgent版本)
    Base64 → msgpack decode → JSON

    Args:
        data: Base64编码的msgpack数据

    Returns:
        str: JSON字符串
    """
    try:
        # 1. Base64解码
        cleaned_data = ''.join(c for c in data if c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/=')

        while len(cleaned_data) % 4 != 0:
            cleaned_data += '='

        try:
            decoded_bytes = base64.b64decode(cleaned_data)
        except Exception as e:
            return json.dumps({"error": f"Base64 decode failed: {str(e)}", "raw_data": data})

        # 2. MessagePack解码
        try:
            decoder = MessagePackDecoder(decoded_bytes)
            result = decoder.decode()

            def json_serializer(obj):
                if isinstance(obj, bytes):
                    try:
                        return obj.decode('utf-8')
                    except:
                        return base64.b64encode(obj).decode('utf-8')
                elif hasattr(obj, '__dict__'):
                    return obj.__dict__
                else:
                    return str(obj)

            return json.dumps(result, ensure_ascii=False, default=json_serializer)

        except Exception as e:
            try:
                text_result = decoded_bytes.decode('utf-8')
                return json.dumps({"text": text_result})
            except:
                hex_result = decoded_bytes.hex()
                return json.dumps({"hex": hex_result, "error": f"Decode failed: {str(e)}"})

    except Exception as e:
        return json.dumps({"error": f"Decrypt failed: {str(e)}", "raw_data": data})


# ========== Original xianyu-bridge Utilities (Preserved) ==========


def redact_cookie(cookie: str | None, max_length: int = 20) -> str:
    """
    Redact cookie for safe logging

    Shows only first few characters and length, preventing sensitive data exposure.

    Args:
        cookie: Raw cookie string
        max_length: Maximum characters to show from start

    Returns:
        str: Redacted cookie string (e.g., "cookie2=...; t=... [245 chars]")
    """
    if not cookie:
        return "[None]"

    # Extract first field name for context (e.g., "cookie2=...")
    first_semicolon = cookie.find(";")
    if first_semicolon > 0 and first_semicolon < max_length:
        preview = cookie[:first_semicolon + 1]
    else:
        # Just show first max_length chars
        preview = cookie[:max_length] if len(cookie) > max_length else cookie

    # Show total length for debugging
    return f"{preview}... [{len(cookie)} chars]"


def redact_dict(data: dict, sensitive_keys: list[str] | None = None) -> dict:
    """
    Redact sensitive values in a dictionary for safe logging

    Args:
        data: Dictionary to redact
        sensitive_keys: List of keys to redact (default: common sensitive keys)

    Returns:
        dict: Dictionary with sensitive values redacted
    """
    if sensitive_keys is None:
        sensitive_keys = ["cookie", "password", "token", "secret", "api_key", "raw_cookie"]

    result = {}
    for key, value in data.items():
        if any(sensitive in key.lower() for sensitive in sensitive_keys):
            if isinstance(value, str):
                result[key] = redact_cookie(value)
            else:
                result[key] = "[REDACTED]"
        else:
            result[key] = value
    return result
