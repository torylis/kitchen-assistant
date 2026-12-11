"""Система 2. Способ вывода (текст, озвучка, картинка).

Каждое правило: (условия, вывод, вес, смысл).
Условия объединяются через «И» (минимум). Номера совпадают с docs/rules.md.
"""

RULES = [
    # --- за текст ---
    ({"share_text": "часто"}, "text", 1.0, "привычка"),
    ({"time": "ночь"}, "text", 1.0, "ночью озвучка мешает"),
    ({"confidence": "средняя"}, "text", 1.0, "пусть проверит, правильно ли поняли"),
    ({"input_method": "text", "share_text": "иногда"}, "text", 0.8, "печатал, будет и читать"),
    ({"experience": "опытный", "share_text": "иногда"}, "text", 0.7, "опытному хватает текста"),
    ({"share_speech": "редко", "share_image": "редко"}, "text", 0.8, "другими не пользуется"),
    ({"experience": "опытный", "share_image": "редко"}, "text", 0.7, ""),
    ({"input_method": "text", "time": "вечер"}, "text", 0.8, ""),
    ({"last_output": "text"}, "text", 0.5, "слабая привычка"),
    # --- за озвучку ---
    ({"share_speech": "часто"}, "speech", 1.0, "привычка"),
    ({"input_method": "voice"}, "speech", 0.7, "говорил голосом, руки заняты"),
    ({"input_method": "voice", "share_speech": "иногда"}, "speech", 0.8, ""),
    ({"time": "утро", "share_speech": "иногда"}, "speech", 0.8, "утром удобно слушать на ходу"),
    ({"time": "день", "input_method": "voice"}, "speech", 0.8, ""),
    ({"confidence": "высокая", "input_method": "voice"}, "speech", 0.9, "голос понят хорошо"),
    ({"experience": "любитель", "share_speech": "часто"}, "speech", 0.7, ""),
    ({"last_output": "speech"}, "speech", 0.5, "слабая привычка"),
    # --- за картинку ---
    ({"share_image": "часто"}, "image", 1.0, "привычка"),
    ({"experience": "новичок"}, "image", 0.8, "новичку нагляднее"),
    ({"input_method": "photo"}, "image", 0.8, "мыслит визуально"),
    ({"experience": "новичок", "share_image": "иногда"}, "image", 0.7, ""),
    ({"time": "день", "share_image": "иногда"}, "image", 0.8, ""),
    ({"share_text": "редко", "share_speech": "редко"}, "image", 0.8, "другими не пользуется"),
    ({"input_method": "photo", "share_image": "иногда"}, "image", 0.8, ""),
    ({"confidence": "высокая", "input_method": "photo"}, "image", 0.9, "фото распознано хорошо"),
    ({"last_output": "image"}, "image", 0.5, "слабая привычка"),
]

TIE_BREAK = {"text": "share_text", "speech": "share_speech", "image": "share_image"}
