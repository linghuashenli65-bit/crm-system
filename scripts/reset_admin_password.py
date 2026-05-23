"""
重置管理员密码脚本
运行方式: python scripts/reset_admin_password.py
"""
import sys
import os

# 设置工作目录到 backend
os.chdir(os.path.join(os.path.dirname(__file__), "..", "backend"))
sys.path.insert(0, ".")

from sqlmodel import Session, select

from app.core.db import engine
from app.core.security import get_password_hash
from app.models import SystemUser


def reset_admin_password(email: str = "admin@example.com", password: str = "admin123"):
    with Session(engine) as session:
        # 查找用户
        user = session.exec(
            select(SystemUser).where(SystemUser.email == email)
        ).first()

        if user:
            # 更新密码
            user.hashed_password = get_password_hash(password)
            session.add(user)
            session.commit()
            session.refresh(user)
            print(f"✓ 用户 {email} 密码已重置为: {password}")
        else:
            # 创建新用户
            hashed_password = get_password_hash(password)
            new_user = SystemUser(
                email=email,
                hashed_password=hashed_password,
                is_superuser=True,
                is_active=True,
            )
            session.add(new_user)
            session.commit()
            session.refresh(new_user)
            print(f"✓ 创建新管理员用户: {email}, 密码: {password}")


if __name__ == "__main__":
    reset_admin_password()
