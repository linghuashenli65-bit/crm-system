"""删除旧user表"""
from app.core.db import engine
from sqlalchemy import text

with engine.connect() as conn:
    conn.execute(text("DROP TABLE IF EXISTS user CASCADE"))
    conn.commit()
print("已删除旧user表")
