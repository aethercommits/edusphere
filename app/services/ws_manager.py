from collections import defaultdict
from typing import Any, Dict, List

from fastapi import WebSocket


class TenantWebSocketManager:
    """Strict tenant-isolated WebSocket hub keyed by (school_id, user_id)."""

    def __init__(self) -> None:
        self._connections: Dict[str, Dict[str, List[WebSocket]]] = defaultdict(lambda: defaultdict(list))

    async def connect(self, school_id: str, user_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections[school_id][user_id].append(websocket)

    def disconnect(self, school_id: str, user_id: str, websocket: WebSocket) -> None:
        sockets = self._connections.get(school_id, {}).get(user_id, [])
        if websocket in sockets:
            sockets.remove(websocket)

    async def send_to_user(self, school_id: str, user_id: str, payload: Dict[str, Any]) -> None:
        sockets = list(self._connections.get(school_id, {}).get(user_id, []))
        for ws in sockets:
            try:
                await ws.send_json(payload)
            except Exception:
                self.disconnect(school_id, user_id, ws)

    async def broadcast_school(self, school_id: str, payload: Dict[str, Any]) -> None:
        users_map = self._connections.get(school_id, {})
        for uid in list(users_map.keys()):
            await self.send_to_user(school_id, uid, payload)


ws_manager = TenantWebSocketManager()
