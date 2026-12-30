"""OpenAI-compatible Chat Completions transport. Credentials stay here."""

import os
from pathlib import Path

import httpx
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
PRICES = {"deepseek-flash": (0.04, 2, 8), "deepseek-v4-pro": (0.30, 9, 27)}


def config():
    env = {**dotenv_values(ROOT / ".env", interpolate=False), **os.environ}
    key = (env.get("DEEPSEEK_API_KEY") or "").strip()
    base = env.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")
    model = env.get("DEEPSEEK_MODEL", "deepseek-flash")
    if base not in ("https://api.deepseek.com", "https://api.deepseek.com/v1"):
        raise ValueError("DeepSeek 接口地址不在许可范围内")
    if model not in PRICES:
        raise ValueError("请核对模型和价格配置")
    return key, base, model


def settings():
    key, base, model = config()
    return dict(configured=bool(key), base=base, model=model, prices=PRICES)


class APIError(Exception):
    def __init__(self, msg, retry=False):
        super().__init__(msg)
        self.retry = retry


class DeepSeek:
    def request(self, payload=None):
        key, base, _ = config()
        if not key:
            raise APIError("请在项目 .env 中设置 DEEPSEEK_API_KEY")
        try:
            headers = {"Authorization": "Bearer " + key}
            with httpx.Client(headers=headers, timeout=90, follow_redirects=False) as c:
                r = (
                    c.get(base + "/models")
                    if payload is None
                    else c.post(base + "/chat/completions", json=payload)
                )
            if r.status_code != 200:
                raise APIError(
                    "DeepSeek HTTP " + str(r.status_code),
                    r.status_code in (408, 429, 500, 502, 503, 504),
                )
            return r.json()
        except httpx.HTTPError as e:
            raise APIError("DeepSeek 网络错误 " + type(e).__name__, True) from None
        except (UnicodeError, ValueError):
            raise APIError("请检查密钥格式或接口响应") from None

    def check(self):
        ids = [m["id"] for m in self.request()["data"]]
        return dict(available=config()[2] in ids, models=ids)


def cost(model, usage):
    hit = usage.get("prompt_cache_hit_tokens", 0)
    miss = usage["prompt_tokens"] - hit
    a, b, c = PRICES[model]
    return (a * hit + b * miss + c * usage["completion_tokens"]) / 1e6
