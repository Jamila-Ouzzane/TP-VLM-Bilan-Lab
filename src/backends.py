"""Inference backends: local Ollama (Part C). Gemini API is added for Part B."""
from __future__ import annotations

import base64
import io
import time

import requests
from PIL import Image

from .config import OLLAMA_URL


def encode_image(path, max_side: int | None) -> tuple[str, list[int]]:
    with Image.open(path) as im:
        im = im.convert("RGB")
        if max_side and max(im.size) > max_side:
            im.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        return base64.b64encode(buf.getvalue()).decode("ascii"), list(im.size)


def ollama_chat(model: str, prompt: dict, image_path, *, max_side: int | None = 1600,
                num_ctx: int = 9216, num_predict: int = 5632, timeout: int = 1200,
                think: bool | None = None) -> dict:
    img, size = encode_image(image_path, max_side)
    messages = []
    if prompt["system"]:
        messages.append({"role": "system", "content": prompt["system"]})
    messages.append({"role": "user", "content": prompt["user"], "images": [img]})
    payload = {"model": model, "messages": messages, "stream": False, "keep_alive": "30m",
               "options": {"temperature": 0, "seed": 0, "num_ctx": num_ctx, "num_predict": num_predict}}
    if prompt["format"] is not None:
        payload["format"] = prompt["format"]
    if think is not None:  # thinking models (e.g. qwen3-vl:8b) spend the budget on hidden reasoning
        payload["think"] = think
    t0 = time.perf_counter()
    r = requests.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=timeout)
    wall = time.perf_counter() - t0
    r.raise_for_status()
    j = r.json()
    ns = 1e9
    return {
        "text": j.get("message", {}).get("content", ""),
        "wall_s": round(wall, 2),
        "load_s": round(j.get("load_duration", 0) / ns, 2),
        "prompt_eval_s": round(j.get("prompt_eval_duration", 0) / ns, 2),
        "eval_s": round(j.get("eval_duration", 0) / ns, 2),
        "input_tokens": j.get("prompt_eval_count"),
        "output_tokens": j.get("eval_count"),
        "done_reason": j.get("done_reason"),
        "thinking_chars": len(j.get("message", {}).get("thinking") or ""),
        "image_size": size,
    }


_GEMINI = None


def gemini_generate(model: str, prompt: dict, image_path, *, max_output_tokens: int = 16384,
                    retries: int = 3) -> dict:
    """Gemini API call. format=None -> plain text, "json" -> JSON mode (response_mime_type),
    dict -> constrained decoding with the JSON schema (response_json_schema)."""
    import os

    from google import genai
    from google.genai import types

    global _GEMINI
    if _GEMINI is None:
        key = os.environ.get("GEMINI_API_KEY")
        if not key:
            raise RuntimeError("GEMINI_API_KEY is not set")
        _GEMINI = genai.Client(api_key=key)
    with open(image_path, "rb") as f:
        png = f.read()
    cfg = {"temperature": 0, "max_output_tokens": max_output_tokens}
    if prompt["system"]:
        cfg["system_instruction"] = prompt["system"]
    if prompt["format"] == "json":
        cfg["response_mime_type"] = "application/json"
    elif isinstance(prompt["format"], dict):
        cfg["response_mime_type"] = "application/json"
        cfg["response_json_schema"] = prompt["format"]
    contents = [types.Part.from_bytes(data=png, mime_type="image/png"), prompt["user"]]
    last, attempts = None, 0
    for attempts in range(1, retries + 1):  # retry only transport/server errors (429/5xx)
        try:
            t0 = time.perf_counter()
            resp = _GEMINI.models.generate_content(model=model, contents=contents,
                                                   config=types.GenerateContentConfig(**cfg))
            wall = time.perf_counter() - t0
            break
        except Exception as e:
            last = e
            code = getattr(e, "code", None)
            if code not in (429, 500, 502, 503, 504) or attempts == retries:
                raise
            time.sleep(10 * attempts)
    u = resp.usage_metadata
    cand = resp.candidates[0] if resp.candidates else None
    return {
        "text": resp.text or "",
        "wall_s": round(wall, 2),
        "input_tokens": getattr(u, "prompt_token_count", None),
        "output_tokens": getattr(u, "candidates_token_count", None),
        "thought_tokens": getattr(u, "thoughts_token_count", None),
        "finish_reason": str(cand.finish_reason.name) if cand and cand.finish_reason else None,
        "model_version": getattr(resp, "model_version", None),
        "http_attempts": attempts,
        "image_size": None,
    }


def ollama_ps() -> list[dict]:
    """Loaded models with their VRAM share (to document GPU/CPU split)."""
    try:
        return [{"name": m["name"], "size_gb": round(m["size"] / 1e9, 2),
                 "vram_gb": round(m.get("size_vram", 0) / 1e9, 2),
                 "gpu_share": round(m.get("size_vram", 0) / m["size"], 3) if m["size"] else None,
                 "context": m.get("context_length")}
                for m in requests.get(f"{OLLAMA_URL}/api/ps", timeout=10).json().get("models", [])]
    except Exception as e:
        return [{"error": str(e)}]


def ollama_unload(model: str) -> None:
    requests.post(f"{OLLAMA_URL}/api/generate", json={"model": model, "keep_alive": 0}, timeout=60)
