# routers/config_router.py
from fastapi import APIRouter
from config import settings

router = APIRouter(prefix="/config", tags=["config"])


@router.get("/payment")
async def get_payment_config():
    """
    获取付费功能配置

    返回付费功能是否启用，以及各功能的光子费用配置。
    前端根据此接口决定是否显示光子费用徽章。
    """
    return {
        "enabled": settings.ENABLE_PAID_FEATURES,
        "costs": {
            "search": settings.PHOTON_COST_SEARCH,
            "mindmap": settings.PHOTON_COST_MINDMAP,
            "chat": settings.PHOTON_COST_CHAT,
            "idea_generate": settings.PHOTON_COST_IDEA_GENERATE,
            "idea_feedback": settings.PHOTON_COST_IDEA_FEEDBACK,
            "summary": settings.PHOTON_COST_SUMMARY
        }
    }
