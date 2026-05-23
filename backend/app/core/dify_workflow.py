"""调用 Dify 工作流的通用函数"""

import json
from typing import Optional

import httpx

from app.core.logging_config import logger


def call_dify_workflow(
    base_url: str,
    workflow_api_key: str,
    inputs: dict,
    timeout: int = 300,
    user_id: Optional[str] = None,
) -> Optional[str]:
    """
    调用 Dify 工作流（blocking 模式），返回输出文本。
    
    Args:
        user_id: 当前用户标识，用于 Dify 会话隔离。推荐使用用户ID或邮箱。
    """
    if not workflow_api_key:
        logger.warning("[DifyWorkflow] workflow_api_key 未配置，跳过调用")
        return None

    url = f"{base_url.rstrip('/')}/v1/workflows/run"
    headers = {
        "Authorization": f"Bearer {workflow_api_key}",
        "Content-Type": "application/json",
    }
    # 使用用户ID或随机标识确保会话隔离
    dify_user = user_id or f"user-{id(inputs)}"
    payload = {
        "inputs": inputs,
        "response_mode": "blocking",
        "user": dify_user,
    }

    logger.info(f"[DifyWorkflow] 调用 {url}")
    logger.info(f"[DifyWorkflow] 请求头: {headers}")
    logger.info(f"[DifyWorkflow] 请求体: {payload}")
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(url, headers=headers, json=payload)
            logger.info(f"[DifyWorkflow] HTTP状态码: {resp.status_code}")
            logger.info(f"[DifyWorkflow] 响应内容: {resp.text[:500]}")
            resp.raise_for_status()
            data = resp.json()

        workflow_data = data.get("data", {})
        status = workflow_data.get("status")
        logger.info(f"[DifyWorkflow] 状态: {status}")

        if status != "succeeded":
            logger.error(
                f"[DifyWorkflow] 工作流未成功 status={status}, "
                f"error={workflow_data.get('error', '')}"
            )
            return None

        outputs = workflow_data.get("outputs", {})
        for val in outputs.values():
            if isinstance(val, str) and val.strip():
                return val.strip()

        logger.warning(f"[DifyWorkflow] 工作流无文本输出 outputs={outputs}")
        return None

    except httpx.HTTPStatusError as e:
        logger.error(f"[DifyWorkflow] HTTP 错误: {e.response.status_code} {e.response.text}")
        return None
    except Exception as e:
        logger.error(f"[DifyWorkflow] 调用失败: {e}")
        return None


def call_dify_workflow_json(
    base_url: str,
    workflow_api_key: str,
    inputs: dict,
    timeout: int = 300,
    user_id: Optional[str] = None,
) -> Optional[dict]:
    """
    调用 Dify 工作流（blocking 模式），返回 JSON 解析后的字典。
    
    Args:
        user_id: 当前用户标识，用于 Dify 会话隔离。推荐使用用户ID或邮箱。
    """
    if not workflow_api_key:
        logger.warning("[DifyWorkflow] workflow_api_key 未配置，跳过调用")
        return None

    url = f"{base_url.rstrip('/')}/v1/workflows/run"
    headers = {
        "Authorization": f"Bearer {workflow_api_key}",
        "Content-Type": "application/json",
    }
    # 使用用户ID或随机标识确保会话隔离
    dify_user = user_id or f"user-{id(inputs)}"
    payload = {
        "inputs": inputs,
        "response_mode": "blocking",
        "user": dify_user,
    }

    logger.info(f"[DifyWorkflow] 调用 {url}")
    logger.info(f"[DifyWorkflow] 请求头: {headers}")
    logger.info(f"[DifyWorkflow] 请求体: {payload}")
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(url, headers=headers, json=payload)
            logger.info(f"[DifyWorkflow] HTTP状态码: {resp.status_code}")
            logger.info(f"[DifyWorkflow] 响应内容: {resp.text[:500]}")
            resp.raise_for_status()
            data = resp.json()

        workflow_data = data.get("data", {})
        status = workflow_data.get("status")
        logger.info(f"[DifyWorkflow] 状态: {status}")

        if status != "succeeded":
            logger.error(
                f"[DifyWorkflow] 工作流未成功 status={status}, "
                f"error={workflow_data.get('error', '')}"
            )
            return None

        # 从 outputs.text 中获取 JSON 字符串并解析
        text_output = workflow_data.get("outputs", {}).get("text", "")
        if text_output:
            try:
                # 解析 JSON 字符串（可能是 Unicode 转义格式）
                parsed = json.loads(text_output)
                if isinstance(parsed, dict):
                    logger.info(f"[DifyWorkflow] 成功解析 JSON，字段: {list(parsed.keys())}")
                    return parsed
            except json.JSONDecodeError as e:
                logger.warning(f"[DifyWorkflow] JSON 解析失败: {e}")

        # 尝试遍历 outputs 找其他 JSON
        outputs = workflow_data.get("outputs", {})
        for val in outputs.values():
            if isinstance(val, str) and val.strip():
                try:
                    parsed = json.loads(val.strip())
                    if isinstance(parsed, dict):
                        return parsed
                except json.JSONDecodeError:
                    continue

        logger.warning(f"[DifyWorkflow] 工作流无有效 JSON 输出 outputs={outputs}")
        return None

    except httpx.HTTPStatusError as e:
        logger.error(f"[DifyWorkflow] HTTP 错误: {e.response.status_code} {e.response.text}")
        return None
    except Exception as e:
        logger.error(f"[DifyWorkflow] 调用失败: {e}")
        return None
