"""Распознавание фото через Cloudflare Workers AI.

Модель с поддержкой изображений получает фото и возвращает JSON: что на фото
(продукты или готовое блюдо), название блюда, список продуктов и уверенность от 0 до 1. Уверенность дальше идёт в нечёткий вывод
и в проверку «нужно ли уточнить запрос».
Если ключей нет или сервис не ответил, работает запасной ответ из stubs.py.
"""
import base64
import io
import json
import logging
import re

from .. import config
from . import cloudflare, stubs

log = logging.getLogger(__name__)

PROMPT = (
    "Посмотри на фото. Сначала реши, что на нём: сырые продукты (ингредиенты, содержимое "
    "холодильника) или уже приготовленное блюдо, готовое к еде (например на тарелке). "
    "Если это готовое блюдо, назови его коротко по-русски (например «курица с рисом и овощами»). "
    "Затем перечисли продукты, которые действительно видны. "
    "Не додумывай то, чего не видно, и не повторяй одно и то же разными словами. "
    "Не больше 10 продуктов. Пиши по-русски, строчными буквами, в именительном падеже, "
    "коротко (например «помидоры», «куриное филе»). "
    "Ответь строго одним JSON без пояснений в формате "
    '{"kind": "products" или "dish", "dish": "название блюда или пустая строка", '
    '"products": ["продукт1", "продукт2"], "confidence": 0.0}. '
    "confidence это число от 0 до 1, насколько ты уверен в распознавании. "
    'Если ничего съедобного не видно или фото неразборчиво, верни '
    '{"kind": "products", "dish": "", "products": [], "confidence": 0.1}.'
)


def _prepare(image: bytes) -> str:
    """Уменьшить фото до 1024 px и сжать в JPEG, чтобы запрос был небольшим."""
    try:
        from PIL import Image   # Pillow ставится вместе с matplotlib
        im = Image.open(io.BytesIO(image)).convert("RGB")
        im.thumbnail((1024, 1024))
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=85)
        image = buf.getvalue()
    except Exception:            # не картинка или нет Pillow: отправим как есть
        pass
    return "data:image/jpeg;base64," + base64.b64encode(image).decode("ascii")


def _parse(text: str) -> tuple[list[str], float, str]:
    """Ответ модели -> (продукты, уверенность, название блюда или "")."""
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        return [], 0.3, ""
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return [], 0.3, ""
    if not isinstance(data, dict):
        return [], 0.3, ""
    dish = str(data.get("dish") or "").strip().strip(".").lower() if data.get("kind") == "dish" else ""
    products = []
    for p in data.get("products", []):
        name = str(p).strip().strip(".").lower()
        if name and name not in products:          # без повторов
            products.append(name)
    products = products[:10]
    try:
        conf = float(data.get("confidence", 0.5))
    except (TypeError, ValueError):
        conf = 0.5
    conf = max(0.0, min(1.0, conf))
    if not products and not dish:
        conf = min(conf, 0.2)    # ничего не нашли: точно нужно уточнение
    return products, conf, dish


def recognize(image: bytes) -> tuple[str, float, str]:
    """Фото -> (продукты через запятую, уверенность 0..1, готовое блюдо или "")."""
    if not config.cloudflare_configured():
        return stubs.stub_vision(image)
    try:
        result = cloudflare.run(config.CF_VISION_MODEL, {
            "messages": [{
                "role": "user",
                "content": [
                    {"type": "text", "text": PROMPT},
                    {"type": "image_url", "image_url": {"url": _prepare(image)}},
                ],
            }],
            "max_tokens": 300,
        })
    except cloudflare.CloudflareError as e:
        log.warning("Распознавание фото не удалось, запасной ответ: %s", e)
        return stubs.stub_vision(image)

    products, conf, dish = _parse(cloudflare.text_of(result))
    return ", ".join(products), round(conf, 3), dish
