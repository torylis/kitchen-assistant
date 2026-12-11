"""Логика приложения без привязки к веб-фреймворку.

main.py только принимает HTTP-запросы и вызывает эти функции.
"""
from datetime import datetime

from . import features, storage
from .fuzzy import infer_illustration, infer_input, infer_output
from .fuzzy.engine import ILLUSTRATION_SYSTEM, INPUT_SYSTEM, OUTPUT_SYSTEM
from .fuzzy.membership import trapezoid
from .fuzzy.variables import CONFIDENCE_TERMS, OUTPUT_METHODS
from .services import imagegen, speech, textgen, vision

CLARIFY_MESSAGES = {
    "text": "Напишите, что хотите приготовить.",
    "voice": "Не удалось уверенно разобрать запрос. Скажите ещё раз чуть медленнее "
             "или выберите другой способ ввода.",
    "photo": "Не удалось уверенно распознать, что на фото. Загрузите другое фото "
             "или опишите продукты словами.",
}


def is_low_confidence(conf):
    """Уточнение нужно, если уверенность скорее «низкая» (степень класса ≥ 0,5)."""
    if conf is None:
        return False
    return trapezoid(conf, *CONFIDENCE_TERMS["низкая"][0]) >= 0.5


def state():
    return {"profile": storage.get_profile()}


def save_profile(data: dict):
    output = data.get("preferred_output")
    profile = {
        "experience": data.get("experience", "любитель"),
        "preferred_input": data.get("preferred_input", "text"),
        "preferred_output": output if output in OUTPUT_METHODS else "text",
        "font_size": data.get("font_size", "обычный"),
    }
    storage.save_profile(profile)
    return profile


def recommend_input(hour=None):
    """Система 1: какой способ ввода предложить."""
    profile = storage.get_profile()
    if profile is None:
        return None
    values = features.input_values(profile, storage.get_history(), hour)
    return infer_input(values)


def process_query(method, text=None, file_bytes=None, duration_sec=None, hour=None):
    """Распознать запрос и, если всё в порядке, рекомендовать способ вывода."""
    confidence = None
    products = None
    photo_dish = ""
    if method == "text":
        query = (text or "").strip()
    elif method == "voice":
        query, confidence = speech.recognize(file_bytes or b"", duration_sec)
    elif method == "photo":
        products, confidence, photo_dish = vision.recognize(file_bytes or b"")
        wish = (text or "").strip()                  # подпись к фото, необязательная
        # на фото готовое блюдо: ищем рецепт этого блюда, иначе готовим из продуктов
        base = f"Блюдо на фото: {photo_dish}" if photo_dish else f"Продукты: {products}"
        query = base + (f". Пожелание: {wish}" if wish else "")
    else:
        raise ValueError("неизвестный способ ввода")

    if (method == "text" and not query) or is_low_confidence(confidence):
        return {"clarify": True, "message": CLARIFY_MESSAGES[method],
                "confidence": confidence}

    # на общий запрос и на фото продуктов сначала предлагаем варианты блюд;
    # для фото готового блюда варианты будут, только если об этом просит подпись
    dishes = textgen.suggest_dishes(query, force=(method == "photo" and not photo_dish))

    profile = storage.get_profile()
    values = features.output_values(profile, storage.get_history(), method, confidence, hour)
    return {"clarify": False, "query": query, "confidence": confidence,
            "products": products if method == "photo" else None,
            "photo_dish": photo_dish or None,
            "dishes": dishes, "output": infer_output(values)}


def make_answer(query, output_method, dish=None):
    """Сгенерировать ответ в выбранной форме.

    Для ответа с картинкой система 3 решает, что рисовать: готовое блюдо или шаги.
    """
    full_query = f"{dish}. Исходный запрос: {query}" if dish else query
    recipe = textgen.generate_recipe(full_query)
    # en_title и steps нужны интерфейсу, чтобы потом перерисовать картинку другим типом
    answer = {"text": recipe["text"], "en_title": recipe["en_title"], "steps": recipe["steps"],
              "image_url": None, "images": None, "illustration": None, "illustration_rec": None}
    if output_method != "image":
        return answer

    values = features.illustration_values(storage.get_profile(), storage.get_history(),
                                          recipe["complexity"])
    rec = infer_illustration(values)
    answer["illustration_rec"] = rec
    answer.update(_draw(rec["recommended"], recipe["text"], recipe["en_title"], recipe["steps"]))
    return answer


def _draw(kind, text, en_title, steps):
    """Нарисовать картинку нужного типа: dish (готовое блюдо) или steps (три шага)."""
    if kind == "steps":
        if not steps:                                  # модель не описала шаги в рецепте
            steps = textgen.make_steps(text)
        images = imagegen.generate_steps(steps)
        return {"illustration": "steps", "images": images, "image_url": images[0]["url"],
                "steps": steps}
    return {"illustration": "dish", "images": None,
            "image_url": imagegen.generate_image(text, en_title)}


def redraw(data: dict):
    """Пользователь сам попросил другой тип картинки.

    Его выбор записывается в историю, поэтому система 3 учтёт его
    в следующих ответах (через долю ответов с шагами).
    """
    result = _draw(data["illustration"], data.get("text", ""), data.get("en_title", ""),
                   data.get("steps") or [])
    if data.get("record_id"):
        storage.update_illustration(data["record_id"], result["image_url"],
                                    result["images"], result["illustration"])
    return result


def finish(data: dict, hour=None):
    """Вывод завершён: записать историю и пересчитать рекомендацию ввода."""
    record = {
        "time": datetime.now().isoformat(timespec="seconds"),
        "chat_id": data.get("chat_id"),
        "input_method": data["input_method"],
        "query": data.get("query", ""),
        "confidence": data.get("confidence"),
        "recommended_input": data.get("recommended_input"),
        "recommended_output": data.get("recommended_output"),
        "output_method": data["output_method"],
        "answer": data.get("answer", ""),          # текст рецепта, чтобы показать в ленте
        "image_url": data.get("image_url"),
        "images": data.get("images"),               # картинки шагов [{url, caption}]
        "illustration": data.get("illustration"),   # dish или steps
    }
    record_id = storage.add_record(record)
    return {"record_id": record_id, "input": recommend_input(hour)}


def history(chat_id):
    """Запросы одного чата для ленты."""
    return storage.get_history(chat_id)


def chats():
    return storage.list_chats()


def new_chat():
    return storage.create_chat()


def delete_chat(chat_id):
    storage.delete_chat(chat_id)
    return {"ok": True}


def debug_systems():
    return {name: {"variables": sys.describe(), "options": sys.options}
            for name, sys in (("input", INPUT_SYSTEM), ("output", OUTPUT_SYSTEM),
                              ("illustration", ILLUSTRATION_SYSTEM))}


def debug_infer(system, values):
    return {"input": infer_input, "output": infer_output,
            "illustration": infer_illustration}[system](values)


def reset():
    storage.reset()
    return {"ok": True}
