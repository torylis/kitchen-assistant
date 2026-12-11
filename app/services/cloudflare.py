"""Обращение к Cloudflare Workers AI по REST API.

Один общий запрос для всех трёх сервисов (фото, текст, картинка):
POST https://api.cloudflare.com/client/v4/accounts/<account_id>/ai/run/<model>
Используется стандартная библиотека (urllib), лишних зависимостей нет.
"""
import json
import urllib.error
import urllib.request

from .. import config

API = "https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{model}"


class CloudflareError(Exception):
    pass


def run(model: str, payload: dict, timeout: float = 90) -> dict:
    """Запустить модель и вернуть поле result из ответа."""
    if not config.cloudflare_configured():
        raise CloudflareError("Нет ключей Cloudflare в .env")
    url = API.format(account=config.CLOUDFLARE_ACCOUNT_ID, model=model)
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {config.CLOUDFLARE_API_TOKEN}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")[:500]
        raise CloudflareError(f"HTTP {e.code}: {body}") from e
    except OSError as e:                # нет сети, обрыв соединения, тайм-аут
        raise CloudflareError(f"Нет связи с Cloudflare: {e}") from e
    except ValueError as e:             # ответ пришёл не в JSON
        raise CloudflareError(f"Непонятный ответ Cloudflare: {e}") from e

    if not isinstance(data, dict):
        raise CloudflareError("Непонятный ответ Cloudflare")
    if not data.get("success", True):
        raise CloudflareError(f"Ошибка Cloudflare: {data.get('errors')}")
    return data.get("result", data)


def text_of(result) -> str:
    """Достать текст ответа языковой модели (форматы у моделей немного разные)."""
    if isinstance(result, dict):
        if isinstance(result.get("response"), str):
            return result["response"]
        if isinstance(result.get("response"), (dict, list)):
            return json.dumps(result["response"], ensure_ascii=False)
        choices = result.get("choices")
        if choices:
            msg = choices[0].get("message") or {}
            return msg.get("content") or choices[0].get("text", "")
    return str(result)
