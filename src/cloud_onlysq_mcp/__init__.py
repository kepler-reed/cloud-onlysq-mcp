"""MCP-сервер для OnlySq Cloud API (https://cloud.onlysq.me).

Без авторизации при первом запросе: сервер выдаёт cookie `user_token`
на год. Токен сохраняется в ~/.config/cloud-onlysq-mcp/cookies.json.
"""
from .server import main

if __name__ == "__main__":
    main()