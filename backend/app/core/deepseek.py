"""调用 DeepSeek 大模型的通用函数"""

import json
from typing import Optional

import httpx

from app.core.logging_config import logger


def call_deepseek(
    prompt: str,
    model: str = "deepseek-chat",
    temperature: float = 0.7,
    timeout: int = 300,
) -> Optional[str]:
    """
    调用 DeepSeek API，返回文本内容。

    参数:
        prompt: 用户提示词
        model: 模型名称，默认 deepseek-chat
        temperature: 温度参数，控制创造性
        timeout: 超时时间（秒）

    返回:
        模型生成的文本，失败返回 None
    """
    from app.core.config import settings

    if not settings.DEEPSEEK_API_KEY:
        logger.warning("[DeepSeek] API Key 未配置，跳过调用")
        return None

    url = "https://api.deepseek.com/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.DEEPSEEK_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
    }

    try:
        logger.info(f"[DeepSeek] 请求 URL: {url}")
        logger.info(f"[DeepSeek] 请求 Payload: {json.dumps(payload, ensure_ascii=False)[:200]}...")
        
        # 忽略系统代理设置
        with httpx.Client(timeout=timeout, trust_env=False) as client:
            resp = client.post(url, headers=headers, json=payload)
            logger.info(f"[DeepSeek] 响应状态: {resp.status_code}")
            logger.info(f"[DeepSeek] 响应内容: {resp.text[:500]}")
            resp.raise_for_status()
            data = resp.json()

        content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
        return content.strip() if content else None

    except httpx.HTTPStatusError as e:
        status = e.response.status_code
        error_detail = e.response.text
        logger.error(f"[DeepSeek] HTTP {status} 错误: {error_detail}")
        if status == 401:
            logger.error("[DeepSeek] 认证失败，请检查 API Key 是否正确配置")
        elif status == 403:
            logger.error("[DeepSeek] 访问被拒绝，请检查 API Key 权限")
        elif status == 404:
            logger.error(f"[DeepSeek] API 端点不存在: {url}")
        elif status == 429:
            logger.error("[DeepSeek] 请求频率超限，请稍后重试")
        return None
    except httpx.ConnectError as e:
        logger.error(f"[DeepSeek] 连接失败: {e}")
        return None
    except httpx.TimeoutException as e:
        logger.error(f"[DeepSeek] 请求超时 (timeout={timeout}s): {e}")
        return None
    except Exception as e:
        logger.error(f"[DeepSeek] 调用失败: {type(e).__name__}: {e}")
        return None


def call_deepseek_messages(
    messages: list,
    model: str = "deepseek-chat",
    temperature: float = 0.7,
    timeout: int = 300,
    max_tokens: int = 500,
) -> str | None:
    """
    调用 DeepSeek API，支持完整的 messages 列表（含 system prompt）。

    适用于需要 system prompt 的场景（如 NL2SQL）。
    """
    from app.core.config import settings

    if not settings.DEEPSEEK_API_KEY:
        logger.warning("[DeepSeek] API Key 未配置，跳过调用")
        return None

    url = "https://api.deepseek.com/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.DEEPSEEK_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    try:
        logger.info(f"[DeepSeek] 请求 Payload: {json.dumps(payload, ensure_ascii=False)[:200]}...")
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()

        content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
        return content.strip() if content else None

    except httpx.HTTPStatusError as e:
        status = e.response.status_code
        error_detail = e.response.text
        if status == 401:
            logger.error("[DeepSeek] 认证失败，请检查 API Key 是否正确配置")
        elif status == 429:
            logger.error("[DeepSeek] 请求频率超限，请稍后重试")
        else:
            logger.error(f"[DeepSeek] HTTP 错误: {status} {error_detail}")
        return None
    except httpx.ConnectError as e:
        logger.error(f"[DeepSeek] 连接失败，请检查网络或代理设置: {e}")
        return None
    except httpx.TimeoutException as e:
        logger.error(f"[DeepSeek] 请求超时 (timeout={timeout}s): {e}")
        return None
    except Exception as e:
        logger.error(f"[DeepSeek] 调用失败: {e}")
        return None


def call_deepseek_json(
    prompt: str,
    model: str = "deepseek-chat",
    temperature: float = 0.3,
    timeout: int = 300,
) -> Optional[dict]:
    """
    调用 DeepSeek API，返回 JSON 解析后的字典。

    适用于需要结构化输出的场景。
    返回解析后的 dict，失败返回 None。
    """
    from app.core.config import settings

    if not settings.DEEPSEEK_API_KEY:
        logger.warning("[DeepSeek] API Key 未配置，跳过调用")
        return None

    url = "https://api.deepseek.com/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.DEEPSEEK_API_KEY}",
        "Content-Type": "application/json",
    }
    # 添加 JSON 格式要求
    json_prompt = f"""{prompt}

请以 JSON 格式返回，包含以下字段。直接返回 JSON，不要添加 markdown 代码块标记。"""

    payload = {
        "model": model,
        "messages": [{"role": "user", "content": json_prompt}],
        "temperature": temperature,
    }

    try:
        logger.info(f"[DeepSeek] 请求 URL: {url}")
        logger.info(f"[DeepSeek] 请求 Payload: {json.dumps(payload, ensure_ascii=False)[:200]}...")
        
        # 忽略系统代理设置
        with httpx.Client(timeout=timeout, trust_env=False) as client:
            resp = client.post(url, headers=headers, json=payload)
            logger.info(f"[DeepSeek] 响应状态: {resp.status_code}")
            logger.info(f"[DeepSeek] 响应内容: {resp.text[:500]}")
            resp.raise_for_status()
            data = resp.json()

        content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
        if not content:
            return None

        # 清理可能的 markdown 代码块
        content = content.strip()
        if content.startswith("```json"):
            content = content[7:]
        if content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]
        content = content.strip()

        return json.loads(content)

    except httpx.HTTPStatusError as e:
        status = e.response.status_code
        error_detail = e.response.text
        if status == 401:
            logger.error("[DeepSeek] 认证失败，请检查 API Key 是否正确配置")
        elif status == 403:
            logger.error("[DeepSeek] 访问被拒绝，请检查 API Key 权限")
        elif status == 404:
            logger.error(f"[DeepSeek] API 端点不存在: {url}")
        elif status == 429:
            logger.error("[DeepSeek] 请求频率超限，请稍后重试")
        else:
            logger.error(f"[DeepSeek] HTTP 错误: {status} {error_detail}")
        return None
    except httpx.ConnectError as e:
        logger.error(f"[DeepSeek] 连接失败，请检查网络或代理设置: {e}")
        return None
    except httpx.TimeoutException as e:
        logger.error(f"[DeepSeek] 请求超时 (timeout={timeout}s): {e}")
        return None
    except json.JSONDecodeError as e:
        logger.error(f"[DeepSeek] JSON 解析失败: {e}, content={content}")
        return None
    except Exception as e:
        logger.error(f"[DeepSeek] 调用失败: {e}")
        return None
