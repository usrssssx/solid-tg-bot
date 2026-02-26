# TG Comment Bot (skeleton)

## Overview
Tracks new comments under channel posts, routes them to LLM or operators, and replies in the same thread. Includes a local admin panel with token auth, analytics, error notifications, and an operator-only mode.

## Flow
1. New comment in the discussion group.
2. If author is not an operator, text is sent to LLM (unless operator-only mode is ON).
3. LLM returns JSON: `{verdict: "answer"|"operator", text: "..."|null}`.
4. If `answer`, bot replies to the same comment in the same thread.
5. If `operator`, bot copies the comment to the operator chat. Operator replies to that message. Bot sends the reply back to the original comment and deletes the comment after 60 seconds.

## Requirements
- Python 3.10+
- Bot added as admin in the discussion group with delete permission
- Bot privacy mode disabled
- Llama.cpp running at `http://127.0.0.1:8012/v1/chat/completions`

## Setup
1. Create `.env` from `.env.example` and fill values.
2. Install deps:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

3. Run:

```bash
python3 -m bot.main
```

## Configuration (.env)
- `BOT_TOKEN` Telegram bot token from @BotFather.
- `DISCUSSION_CHAT_ID` ID of the discussion group linked to the channel.
- `OPERATOR_CHAT_ID` ID of the operator chat (group/supergroup).
- `ADMIN_USER_ID` Your Telegram user ID.
- `ADMIN_HTTP_HOST` Admin panel host, default `127.0.0.1`.
- `ADMIN_HTTP_PORT` Admin panel port, default `8081`. Set `0` to disable.
- `ADMIN_HTTP_TOKEN` Admin panel token (optional). If empty, token is generated.
- `ADMIN_HTTP_TOKEN_FILE` Token file path, default `admin_token.txt`.
- `OPERATOR_ONLY` Set `1` to force all comments to operators (skip LLM).
- `LOG_FILE` Log file path, default `bot.log`. Empty disables file logging.
- `LOG_MAX_BYTES` Max log file size before rotation, default `5000000`.
- `LOG_BACKUP_COUNT` Number of rotated log files to keep, default `3`.
- `LLM_URL` Llama.cpp endpoint, default `http://127.0.0.1:8012/v1/chat/completions`.
- `LLM_MODEL` Model name string for Llama.cpp.
- `LLM_TIMEOUT_SEC` LLM timeout in seconds, default `15`.
- `DELETE_DELAY_SEC` Delete delay after operator reply, default `60`.

## How to Get IDs
- `DISCUSSION_CHAT_ID`
  - Start the bot.
  - Write a comment under a channel post.
  - In that discussion group, use `/id` (admin only).
- `OPERATOR_CHAT_ID`
  - Add bot to operator chat and send any message.
  - Use `/id` in that chat (admin only).
- `ADMIN_USER_ID`
  - Send `/me` to the bot (admin only) or use @userinfobot.

## Commands
- `/status` (admin only)
- `/op_add <user_id> [name]` (admin only)
- `/op_del <user_id>` (admin only)
- `/id` (admin only)
- `/me` (admin only)
- `/mode on|off` (admin only, toggles operator-only mode)

## Admin Panel
- Local HTTP: `http://127.0.0.1:8081/?token=YOUR_TOKEN`
- Auth: pass token as `?token=...` or header `X-Admin-Token` / `Authorization: Bearer ...`
- Token is read from `ADMIN_HTTP_TOKEN` or `admin_token.txt`
- JSON endpoints: `/health`, `/errors`
- Shows analytics: total comments, LLM answered, operator routed/answered, avg operator response time.

## Analytics
Tracked metrics:
- total comments processed (non-operators)
- LLM answered
- routed to operators
- operator answered
- average operator response time

## Logging
- Logs to stdout and to a rotating log file (`LOG_FILE`).
- Set `LOG_FILE=` to disable file logging.

## Notifications
- Admin receives messages on start/stop and on unhandled errors.

## Notes
- The bot must be an admin in the discussion group to delete comments.
- Privacy mode must be disabled or the bot will not receive all messages.
- If you change `ADMIN_HTTP_TOKEN`, restart the bot.
