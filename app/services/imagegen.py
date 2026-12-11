"""Генерация картинок через Cloudflare Workers AI (flux-1-schnell).

generate_image()  одна картинка готового блюда
generate_steps()  три картинки шагов готовки, рисуются по очереди
                  (одновременные запросы Cloudflare часто отклоняет)

Модель возвращает картинку в base64 (JPEG). Сохраняем её в static/generated,
чтобы она осталась в ленте чата и после перезагрузки страницы.
Если ключей нет или сервис не ответил, показывается картинка-заглушка.
"""
import base64
import logging
import time
import uuid

from .. import config
from . import cloudflare, stubs

log = logging.getLogger(__name__)


def _prompt(recipe_text: str, en_title: str) -> str:
    dish = en_title or recipe_text.split("\n", 1)[0]
    return (f"Appetizing home-cooked dish: {dish}. Food photography, served on a plate, "
            "top-down view, soft natural light, realistic, no text")


def _draw(prompt: str, attempts: int = 2) -> str:
    """Нарисовать одну картинку по английскому описанию и вернуть её адрес."""
    for attempt in range(1, attempts + 1):
        try:
            result = cloudflare.run(config.CF_IMAGE_MODEL, {"prompt": prompt, "steps": 4})
            image = base64.b64decode(result["image"])
            break
        except (cloudflare.CloudflareError, KeyError, TypeError, ValueError) as e:
            log.warning("Генерация картинки не удалась (попытка %d из %d): %s", attempt, attempts, e)
            if attempt < attempts:
                time.sleep(2)
    else:
        return stubs.STUB_IMAGE_URL
    config.GENERATED_DIR.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex}.jpg"
    (config.GENERATED_DIR / name).write_bytes(image)
    return f"/generated/{name}"


def generate_image(recipe_text: str, en_title: str = "") -> str:
    """Рецепт -> адрес картинки готового блюда."""
    if not config.cloudflare_configured():
        return stubs.STUB_IMAGE_URL
    return _draw(_prompt(recipe_text, en_title))


def generate_steps(steps: list[dict]) -> list[dict]:
    """Шаги [{caption, prompt}] -> [{url, caption}], по картинке на шаг."""
    if not config.cloudflare_configured():
        return [{"url": stubs.STUB_IMAGE_URL, "caption": st["caption"]} for st in steps]
    # описание того, что видно на фото шага; названия блюда и слова «step» нет:
    # с названием модель рисует готовое блюдо, а «step» пишет на картинке
    urls = [_draw(f"Realistic home kitchen photo: {st['prompt']}. "
                  "Natural light, no text, no letters, no captions")
            for st in steps]
    return [{"url": u, "caption": st["caption"]} for u, st in zip(urls, steps)]
