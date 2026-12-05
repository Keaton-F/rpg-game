from aiogram import F, Router

from bot.group_pvp.combat import router as combat_router
from bot.group_pvp.inventory import router as inventory_router
from bot.group_pvp.lobby import router as lobby_router

group_router = Router()
group_router.message.filter(F.chat.type.in_({"group", "supergroup"}))

group_router.include_router(lobby_router)
group_router.include_router(combat_router)
group_router.include_router(inventory_router)
