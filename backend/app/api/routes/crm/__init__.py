# CRM module - Customer Relationship Management

from fastapi import APIRouter

from app.api.routes.crm.department import router as department_router
from app.api.routes.crm.employee import router as employee_router
from app.api.routes.crm.customer import router as customer_router
from app.api.routes.crm.user import router as user_router
from app.api.routes.crm.daily_report import router as daily_report_router
from app.api.routes.crm.weekly_report import router as weekly_report_router
from app.api.routes.crm.dify import router as dify_router

router = APIRouter(prefix="/crm", tags=["CRM"])

router.include_router(department_router)
router.include_router(employee_router)
router.include_router(customer_router)
router.include_router(user_router)
router.include_router(daily_report_router)
router.include_router(weekly_report_router)
router.include_router(dify_router)
