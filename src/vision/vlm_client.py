import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import json
import os
import PIL.Image
from typing import Dict, Any
from src.vision.image_utils import image_to_base64
from src.config import config as app_config

class VLMParseError(Exception):
    """VLM 响应 JSON 解析失败"""
    pass

class QwenVLClient:
    def __init__(self, config=app_config):
        self.config = config
        self.session = requests.Session()
        # 配置重试: 最多3次，指数退避
        retries = Retry(
            total=3,
            backoff_factor=1.0,
            status_forcelist=[429, 500, 502, 503],
            allowed_methods=["POST"]
        )
        self.session.mount('https://', HTTPAdapter(max_retries=retries))
        self.session.mount('http://', HTTPAdapter(max_retries=retries))

    def analyze_image(self, image: PIL.Image.Image, prompt_text: str) -> Dict[str, Any]:
        """
        发送图像 + 提示词到 Qwen3-VL-32B，返回解析后的 JSON。
        """
        base64_img = image_to_base64(image)
        
        # 实际 API 调用逻辑（示例结构，需根据实际 Qwen API 调整）
        payload = {
            "model": self.config.qwen_model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt_text},
                        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{base64_img}"}}
                    ]
                }
            ],
            "response_format": {"type": "json_object"}
        }

        try:
            response = self.session.post(
                self.config.qwen_api_url,
                headers={"Authorization": f"Bearer {self.config.qwen_api_key}"},
                json=payload,
                timeout=30
            )
            response.raise_for_status()
            result = response.json()
            
            # 提取回复内容
            content = result["choices"][0]["message"]["content"]
            
            # 如果是字符串，尝试解析为 JSON
            if isinstance(content, str):
                # 处理可能带 markdown 的情况
                if "```json" in content:
                    content = content.split("```json")[1].split("```")[0].strip()
                elif "```" in content:
                    content = content.split("```")[1].strip()
                
                try:
                    return json.loads(content)
                except json.JSONDecodeError as e:
                    raise VLMParseError(f"Failed to parse inner JSON: {str(e)}\nRaw: {content}")
            
            return content

        except Exception as e:
            if isinstance(e, VLMParseError):
                raise
            raise Exception(f"VLM API call failed: {str(e)}")

    def analyze_with_prompt_file(self, image: PIL.Image.Image, prompt_file: str, **kwargs) -> Dict[str, Any]:
        """
        从 prompts 目录加载提示词模板，替换变量，发送分析。
        """
        prompt_path = os.path.join(os.path.dirname(__file__), "prompts", prompt_file)
        if not os.path.exists(prompt_path):
            raise FileNotFoundError(f"Prompt file not found: {prompt_path}")
            
        with open(prompt_path, "r", encoding="utf-8") as f:
            template = f.read()
            
        prompt_text = template.format(**kwargs)
        return self.analyze_image(image, prompt_text)
