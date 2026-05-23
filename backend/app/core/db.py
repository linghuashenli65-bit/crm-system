from sqlmodel import Session, create_engine

from app.core.config import settings

# 企业级连接池配置
engine = create_engine(
    str(settings.SQLALCHEMY_DATABASE_URI),
    pool_size=10,              # 连接池大小
    max_overflow=20,           # 最大溢出连接数
    pool_pre_ping=True,        # 连接前检查有效性
    pool_recycle=3600,         # 连接回收时间（1小时）
    pool_timeout=30,           # 等待连接超时（秒）
    echo=False,                # 生产环境关闭 SQL 日志
)


def init_db(session: Session) -> None:
    # Using custom database tables, skip auto creation
    pass
