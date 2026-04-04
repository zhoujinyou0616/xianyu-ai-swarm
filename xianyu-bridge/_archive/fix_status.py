import sys; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from sqlalchemy import create_engine, text
engine = create_engine('sqlite:///data/xianyu.db')
with engine.connect() as conn:
    conn.execute(text("UPDATE accounts SET status='active'"))
    conn.commit()
    r = conn.execute(text("SELECT status FROM accounts"))
    for row in r:
        print(f"status={row[0]}")
