"""
日志配置模块
"""
import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from app.core.config import settings


def setup_logging() -> logging.Logger:
    """配置应用日志"""
    # 日志目录
    log_dir = Path(__file__).parent.parent.parent / "logs"
    log_dir.mkdir(exist_ok=True)
    
    # 创建 logger
    logger = logging.getLogger("app")
    logger.setLevel(logging.DEBUG if settings.ENVIRONMENT == "local" else logging.INFO)
    
    # 避免重复添加 handler
    if logger.handlers:
        return logger
    
    # 日志格式
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s:%(funcName)s:%(lineno)d | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    
    # 控制台 Handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.DEBUG)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # 文件 Handler - 应用日志
    app_file_handler = RotatingFileHandler(
        log_dir / "app.log",
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=10,
        encoding="utf-8"
    )
    app_file_handler.setLevel(logging.INFO)
    app_file_handler.setFormatter(formatter)
    logger.addHandler(app_file_handler)
    
    # 文件 Handler - 错误日志
    error_file_handler = RotatingFileHandler(
        log_dir / "error.log",
        maxBytes=10 * 1024 * 1024,
        backupCount=10,
        encoding="utf-8"
    )
    error_file_handler.setLevel(logging.ERROR)
    error_file_handler.setFormatter(formatter)
    logger.addHandler(error_file_handler)
    
    # 文件 Handler - 操作日志
    access_file_handler = RotatingFileHandler(
        log_dir / "access.log",
        maxBytes=10 * 1024 * 1024,
        backupCount=10,
        encoding="utf-8"
    )
    access_file_handler.setLevel(logging.INFO)
    access_file_handler.setFormatter(formatter)
    logger.addHandler(access_file_handler)
    
    return logger


# 创建全局 logger 实例
logger = setup_logging()


class AccessLogger:
    """访问日志记录器"""
    
    @staticmethod
    def log_request(
        method: str,
        path: str,
        status_code: int,
        username: str = "anonymous",
        ip_address: str = "-",
        user_agent: str = "-",
        duration_ms: float = 0,
        request_id: str = "-",
    ) -> None:
        """记录 HTTP 请求"""
        logger.info(
            f"[ACCESS] {method} {path} | "
            f"status={status_code} | "
            f"user={username} | "
            f"ip={ip_address} | "
            f"duration={duration_ms:.2f}ms | "
            f"request_id={request_id}"
        )
    
    @staticmethod
    def log_user_action(
        username: str,
        action: str,
        resource: str,
        resource_id: str = "-",
        details: str = "-",
        ip_address: str = "-",
    ) -> None:
        """记录用户操作"""
        logger.info(
            f"[USER_ACTION] user={username} | "
            f"action={action} | "
            f"resource={resource}:{resource_id} | "
            f"details={details} | "
            f"ip={ip_address}"
        )
    
    @staticmethod
    def log_error(
        error_type: str,
        error_message: str,
        username: str = "anonymous",
        path: str = "-",
        traceback: str = "-",
    ) -> None:
        """记录错误信息"""
        logger.error(
            f"[ERROR] type={error_type} | "
            f"message={error_message} | "
            f"user={username} | "
            f"path={path} | "
            f"traceback={traceback}"
        )


def get_access_logger() -> AccessLogger:
    """获取访问日志记录器"""
    return AccessLogger()
