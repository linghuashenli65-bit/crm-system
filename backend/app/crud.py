"""
[兼容层] 保留向后兼容 - 所有函数已拆分至 app/crud/ 包

请更新导入为:
  from app.crud.user import get_user_by_email
  from app.crud.department import get_department
  from app.crud.employee import get_employee
  from app.crud.customer import get_customer
  from app.crud.potential_user import get_potential_user
  from app.crud.report import get_daily_report
  from app.crud.verification import create_email_verification
"""

from app.crud.user import *  # noqa: F401, F403
from app.crud.department import *  # noqa: F401, F403
from app.crud.employee import *  # noqa: F401, F403
from app.crud.customer import *  # noqa: F401, F403
from app.crud.potential_user import *  # noqa: F401, F403
from app.crud.report import *  # noqa: F401, F403
from app.crud.verification import *  # noqa: F401, F403
