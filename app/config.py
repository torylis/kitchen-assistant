"""Настройки из файла .env в корне проекта.

Читаем .env сами, без дополнительных библиотек: строки вида КЛЮЧ=значение.
Значения, уже заданные в окружении, не перезаписываются.
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_env(path: Path):
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_env(ROOT / ".env")

CLOUDFLARE_ACCOUNT_ID = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "")
CLOUDFLARE_API_TOKEN = os.environ.get("CLOUDFLARE_API_TOKEN", "")

# модели Cloudflare Workers AI (можно поменять в .env)
CF_TEXT_MODEL = os.environ.get("CF_TEXT_MODEL", "@cf/meta/llama-4-scout-17b-16e-instruct")
CF_VISION_MODEL = os.environ.get("CF_VISION_MODEL", "@cf/meta/llama-4-scout-17b-16e-instruct")
CF_IMAGE_MODEL = os.environ.get("CF_IMAGE_MODEL", "@cf/black-forest-labs/flux-1-schnell")

# куда сохранять сгенерированные картинки (отдаются браузеру как /generated/...)
GENERATED_DIR = ROOT / "static" / "generated"


def cloudflare_configured() -> bool:
    return bool(CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN)
