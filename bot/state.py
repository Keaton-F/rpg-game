from typing import Any

# Активные PvE-бои: {telegram_id: dict}
ACTIVE_BATTLES: dict[int, dict[str, Any]] = {}

# Ожидающие PvP-вызовы: {target_id: {"challenger_id": int, "chat_id": int}}
PENDING_DUELS: dict[int, dict[str, int]] = {}

# Активные PvP-дуэли: {user_id: duel_session_dict}
ACTIVE_PVP: dict[int, dict[str, Any]] = {}
