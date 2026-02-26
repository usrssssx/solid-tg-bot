import os
import secrets
from dataclasses import dataclass

try:
    from dotenv import load_dotenv
except Exception:  # pragma: no cover - optional dependency
    load_dotenv = None


@dataclass(frozen=True)
class Config:
    bot_token: str
    discussion_chat_id: int
    operator_chat_id: int
    admin_user_id: int
    admin_http_host: str
    admin_http_port: int
    admin_http_token: str
    operator_only_default: bool
    log_file: str
    log_max_bytes: int
    log_backup_count: int
    llm_url: str
    llm_model: str
    llm_timeout_sec: int
    delete_delay_sec: int


def _get_env_int(key: str) -> int:
    value = os.getenv(key)
    if value is None or value == "":
        raise RuntimeError(f"Missing env var: {key}")
    return int(value)


def from_env() -> Config:
    if load_dotenv is not None:
        load_dotenv()

    token_file = os.getenv("ADMIN_HTTP_TOKEN_FILE", "admin_token.txt")
    admin_http_token = _load_or_create_admin_token(token_file)

    return Config(
        bot_token=os.getenv("BOT_TOKEN", ""),
        discussion_chat_id=_get_env_int("DISCUSSION_CHAT_ID"),
        operator_chat_id=_get_env_int("OPERATOR_CHAT_ID"),
        admin_user_id=_get_env_int("ADMIN_USER_ID"),
        admin_http_host=os.getenv("ADMIN_HTTP_HOST", "127.0.0.1"),
        admin_http_port=int(os.getenv("ADMIN_HTTP_PORT", "8081")),
        admin_http_token=admin_http_token,
        operator_only_default=_get_env_bool("OPERATOR_ONLY", False),
        log_file=os.getenv("LOG_FILE", "bot.log"),
        log_max_bytes=int(os.getenv("LOG_MAX_BYTES", "5000000")),
        log_backup_count=int(os.getenv("LOG_BACKUP_COUNT", "3")),
        llm_url=os.getenv("LLM_URL", "http://127.0.0.1:8012/v1/chat/completions"),
        llm_model=os.getenv("LLM_MODEL", "llama.cpp"),
        llm_timeout_sec=int(os.getenv("LLM_TIMEOUT_SEC", "15")),
        delete_delay_sec=int(os.getenv("DELETE_DELAY_SEC", "60")),
    )


def _load_or_create_admin_token(token_file: str) -> str:
    env_token = os.getenv("ADMIN_HTTP_TOKEN")
    if env_token:
        return env_token

    try:
        if os.path.exists(token_file):
            with open(token_file, "r", encoding="utf-8") as f:
                token = f.read().strip()
                if token:
                    return token
    except Exception:
        pass

    token = secrets.token_urlsafe(32)
    try:
        with open(token_file, "w", encoding="utf-8") as f:
            f.write(token + "\n")
    except Exception:
        pass
    return token


def _get_env_bool(key: str, default: bool) -> bool:
    value = os.getenv(key)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")
