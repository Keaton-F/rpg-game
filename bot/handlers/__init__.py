from aiogram import F, Router

from bot.handlers.admin import router as admin_router
from bot.handlers.guide import router as guide_router
from bot.handlers.inventory import router as inventory_router
from bot.handlers.profile import router as profile_router
from bot.handlers.pve import router as pve_router
from bot.handlers.shop import router as shop_router

router = Router()
router.message.filter(F.chat.type == "private")
router.callback_query.filter(F.message.chat.type == "private")

router.include_router(profile_router)
router.include_router(pve_router)
router.include_router(inventory_router)
router.include_router(guide_router)
router.include_router(admin_router)
router.include_router(shop_router)
