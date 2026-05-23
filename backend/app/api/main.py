from fastapi import APIRouter

from app.api.routes import login, private, users, utils
from app.api.routes.crm import router as crm_router
from app.api.routes.reports import router as reports_router
from app.api.routes.scheduler import router as scheduler_router
from app.api.routes.analytics import router as analytics_router
from app.api.routes.user_analytics import router as user_analytics_router
from app.core.config import settings

api_router = APIRouter()
api_router.include_router(login.router)
api_router.include_router(users.router)
api_router.include_router(utils.router)
api_router.include_router(crm_router)
api_router.include_router(reports_router)
api_router.include_router(scheduler_router)
api_router.include_router(analytics_router)
api_router.include_router(user_analytics_router)


if settings.ENVIRONMENT == "local":
    api_router.include_router(private.router)

if __name__ == '__main__':
    import uvicorn
    uvicorn.run("main:api_router", host="0.0.0.0", port=8000, reload=True)