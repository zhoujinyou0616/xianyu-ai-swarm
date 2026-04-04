"""
Update account cookie in DB with full cookie (including httpOnly)
"""
import sys
import os
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# Read full cookie
with open(os.path.join(os.path.dirname(__file__), "full_cookie.txt")) as f:
    full_cookie = f.read().strip()

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from cryptography.fernet import Fernet
import base64

# Init DB
from xianyu_bridge.config import get_settings
from xianyu_bridge.db import init_db, Account

settings = get_settings()
engine = init_db(settings.db_path)

# Encrypt cookie
def encrypt_cookie(raw: str, key: str) -> str:
    fernet = Fernet(key.encode() if isinstance(key, str) else key)
    return fernet.encrypt(raw.encode()).decode()

with Session(engine) as db:
    account = db.query(Account).filter(Account.id == "2d6f664f-fba2-418f-a286-0270a644b36d").first()
    if account:
        encrypted = encrypt_cookie(full_cookie, settings.encryption_key)
        account.encrypted_cookie = encrypted
        account.xianyu_id = "734100362"
        account.nickname = "金富wealthy"
        account.status = "active"
        db.commit()
        print(f"Updated account {account.id}")
        print(f"  xianyu_id: {account.xianyu_id}")
        print(f"  nickname: {account.nickname}")
        print(f"  cookie length: {len(full_cookie)} chars")
        print(f"  has cookie2: {'cookie2' in full_cookie}")
    else:
        print("Account not found!")
