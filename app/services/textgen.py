"""Генерация текста через Cloudflare Workers AI: варианты блюд и рецепт.

suggest_dishes()  на общий запрос («что приготовить из курицы», фото продуктов)
                  предлагает 3 блюда на выбор; на конкретный («рецепт борща»)
                  говорит, что варианты не нужны.
generate_recipe() пишет рецепт по-русски. Первая строка это название блюда.
                  В конце модель добавляет служебные строки, которые мы вырезаем:
                    СЛОЖНОСТЬ: число от 1 до 10   (вход нечёткой системы 3)
                    EN: название по-английски      (для картинки блюда)
                    ШАГ1..ШАГ3: подпись | описание по-английски  (для картинок шагов)
Если ключей нет или сервис не ответил, берутся готовые ответы из stubs.py.
"""
import json
import logging
import re

from .. import config
from . import cloudflare, stubs

log = logging.getLogger(__name__)

SUGGEST_SYSTEM = (
    "Ты кулинарный помощник. Определи, назвал ли пользователь конкретное блюдо "
    "(например «рецепт борща», «как сделать омлет») или спрашивает, что можно "
    "приготовить (например «что приготовить из курицы», список продуктов). "
    "Ответь строго одним JSON без пояснений: "
    '{"specific": true} если блюдо конкретное, иначе '
    '{"specific": false, "dishes": ["блюдо 1", "блюдо 2", "блюдо 3"]} '
    "с тремя простыми домашними блюдами РАЗНОГО типа (например суп, салат и второе блюдо "
    "или запеканка), а не одним и тем же блюдом с переставленными словами. Требования к вариантам: "
    "конкретное название с главными ингредиентами (например «салат из огурцов и помидоров "
    "со сметаной», а не «овощной салат»); использовать в основном перечисленные продукты; "
    "учитывать пожелание пользователя, если оно есть; по-русски, заглавная только первая буква, "
    "не длиннее 6 слов."
)

RECIPE_SYSTEM = (
    "Ты кулинарный помощник. Отвечай только по-русски. "
    "Напиши один простой домашний рецепт по запросу пользователя. "
    "Формат ответа строго такой, без markdown, без звёздочек и решёток:\n"
    "первая строка: только название блюда\n"
    "пустая строка\n"
    "Ингредиенты: перечисление через запятую с количествами\n"
    "пустая строка\n"
    "Приготовление: 4-7 коротких предложений\n"
    "пустая строка\n"
    "СЛОЖНОСТЬ: число от 1 до 10, насколько блюдо сложное для новичка\n"
    "EN: название блюда по-английски\n"
    "ШАГ1: короткая подпись по-русски | what the photo shows, in English\n"
    "ШАГ2: короткая подпись по-русски | what the photo shows, in English\n"
    "ШАГ3: короткая подпись по-русски | what the photo shows, in English\n"
    "Для каждого шага после черты напиши по-английски, что именно видно на фото этого шага: какие продукты, в чём лежат (доска, миска, сковорода, кастрюля, тарелка) и в каком они состоянии, 10-20 слов. ШАГ1 это подготовка: сырые продукты нарезаны или разложены, ничего ещё не готовится. ШАГ2 это главный процесс готовки. ШАГ3 это блюдо почти готово или подаётся."
)


def _ask(system: str, user: str, max_tokens: int) -> str:
    result = cloudflare.run(config.CF_TEXT_MODEL, {
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "max_tokens": max_tokens,
    })
    return cloudflare.text_of(result)


# ---------- варианты блюд ----------

def suggest_dishes(query: str, force: bool = False) -> list[str]:
    """Вернуть 3 варианта блюд или пустой список, если блюдо уже конкретное.

    force=True (запрос по фото продуктов): варианты предлагаются всегда.
    """
    if not config.cloudflare_configured():
        return stubs.stub_suggest(query, force)
    try:
        text = _ask(SUGGEST_SYSTEM, query, 150)
        data = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
    except (cloudflare.CloudflareError, AttributeError, json.JSONDecodeError) as e:
        log.warning("Подбор вариантов блюд не удался, запасной ответ: %s", e)
        return stubs.stub_suggest(query, force)
    if not isinstance(data, dict):
        return stubs.stub_suggest(query, force)
    if data.get("specific") and not force:
        return []
    dishes = []
    for d in data.get("dishes") or []:
        d = str(d).strip().strip(".")
        if d:
            dishes.append(d[0].upper() + d[1:].lower())   # «Салат из огурцов», а не «Салат Из Огурцов»
    dishes = dishes[:3]
    return dishes if len(dishes) >= 2 else stubs.stub_suggest(query, force)


# ---------- рецепт ----------

def _parse_recipe(text: str) -> dict:
    """Вырезать служебные строки и разобрать их."""
    complexity, en, steps = None, "", []
    kept = []
    for line in text.splitlines():
        clean = re.sub(r"[*#`]+", "", line).strip()
        m = re.match(r"(?i)^сложность\s*:\s*(\d+(?:[.,]\d+)?)", clean)
        if m:
            complexity = float(m.group(1).replace(",", "."))
            continue
        m = re.match(r"(?i)^en\s*:\s*(.+)$", clean)
        if m:
            en = m.group(1).strip()
            continue
        m = re.match(r"(?i)^шаг\s*\d\s*[:.)]\s*(.+)$", clean)
        if m:
            ru, _, en_step = m.group(1).partition("|")
            steps.append({"caption": ru.strip(), "prompt": en_step.strip() or ru.strip()})
            continue
        kept.append(clean)
    body = re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()
    if complexity is not None:
        complexity = max(0.0, min(10.0, complexity))
    return {"text": body, "en_title": en, "complexity": complexity, "steps": steps[:3]}


STEPS_SYSTEM = (
    "Ты кулинарный помощник. По рецепту выдели три главных шага готовки. "
    "Ответь строго тремя строками, без markdown:\n"
    "ШАГ1: короткая подпись по-русски | what the photo shows, in English\n"
    "ШАГ2: короткая подпись по-русски | what the photo shows, in English\n"
    "ШАГ3: короткая подпись по-русски | what the photo shows, in English\n"
    "Для каждого шага после черты напиши по-английски, что именно видно на фото этого шага: какие продукты, в чём лежат (доска, миска, сковорода, кастрюля, тарелка) и в каком они состоянии, 10-20 слов. ШАГ1 это подготовка: сырые продукты нарезаны или разложены, ничего ещё не готовится. ШАГ2 это главный процесс готовки. ШАГ3 это блюдо почти готово или подаётся."
)


def make_steps(recipe_text: str) -> list[dict]:
    """Описать три шага готовки, если в рецепте их не оказалось."""
    if not config.cloudflare_configured():
        return [dict(s) for s in stubs.STUB_STEPS]
    try:
        steps = _parse_recipe(_ask(STEPS_SYSTEM, recipe_text, 300))["steps"]
    except cloudflare.CloudflareError as e:
        log.warning("Описание шагов не удалось, общие шаги: %s", e)
        steps = []
    return steps if len(steps) == 3 else [dict(s) for s in stubs.STUB_STEPS]


def generate_recipe(query: str) -> dict:
    """Запрос -> {text, en_title, complexity, steps}."""
    if not config.cloudflare_configured():
        return stubs.stub_recipe_full(query)
    try:
        parsed = _parse_recipe(_ask(RECIPE_SYSTEM, query, 900))
    except cloudflare.CloudflareError as e:
        log.warning("Генерация рецепта не удалась, запасной рецепт: %s", e)
        return stubs.stub_recipe_full(query)
    if not parsed["text"]:
        return stubs.stub_recipe_full(query)
    if parsed["complexity"] is None:
        parsed["complexity"] = 5.0                     # модель не оценила: считаем средним
    return parsed
