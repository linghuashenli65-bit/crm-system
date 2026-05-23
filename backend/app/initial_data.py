import logging

from sqlmodel import Session, select

from app.core.db import engine, init_db
from app.core.config import settings
from app.core.security import get_password_hash
from app.models import SystemUser

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def init() -> None:
    with Session(engine) as session:
        # 检查是否已存在初始管理员
        existing_user = session.exec(
            select(SystemUser).where(SystemUser.email == settings.FIRST_SUPERUSER)
        ).first()
        
        if not existing_user:
            # 创建初始管理员用户
            admin_user = SystemUser(
                email=settings.FIRST_SUPERUSER,
                full_name="系统管理员",
                hashed_password=get_password_hash(settings.FIRST_SUPERUSER_PASSWORD),
                is_superuser=True,
                is_active=True,
                user_type="admin",
            )
            session.add(admin_user)
            session.commit()
            logger.info(f"Created initial superuser: {settings.FIRST_SUPERUSER}")
        else:
            logger.info(f"Superuser {settings.FIRST_SUPERUSER} already exists")


def main() -> None:
    logger.info("Creating initial data...")
    init()
    logger.info("Initial data created")


if __name__ == "__main__":
    main()
