import PIL.Image
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from src.vision.image_utils import crop_around_point
from src.vision.vlm_client import QwenVLClient
from src.vision.ui_cache import UIElementCache
from src.recorder.listener import RawEvent
from src.config import config as app_config

@dataclass
class SemanticAction:
    verb_noun: str
    type: str  # 'tap' | 'type'
    value: Optional[str] = None
    coordinates: Optional[tuple] = None

class ClickToSemantics:
    """
    将 RawEvent 翻译为语义化描述。
    """
    def __init__(self, vlm_client: QwenVLClient, ui_cache: UIElementCache, config=app_config):
        self.vlm_client = vlm_client
        self.ui_cache = ui_cache
        self.config = config

    def translate_event(self, event: RawEvent, full_screenshot: PIL.Image.Image) -> Optional[SemanticAction]:
        """
        输入: 原始事件 + 全屏截图
        输出: 语义化动作
        """
        if event.type == 'click':
            # 1. 裁剪点击区域
            crop = crop_around_point(full_screenshot, event.x, event.y, 200)
            
            # 2. 查缓存 (Bypass VLM if matched)
            cached = self.ui_cache.lookup(crop)
            if cached:
                return SemanticAction(
                    verb_noun=f"Click {cached['label']}",
                    type="tap",
                    coordinates=(event.x, event.y)
                )

            # 3. VLM 翻译
            result = self.vlm_client.analyze_with_prompt_file(
                crop, 
                "identify_ui_element.txt"
            )
            
            description = result.get("description", "Unknown UI element")
            
            # 4. 注册缓存
            self.ui_cache.register(crop, description, (event.x, event.y))
            
            return SemanticAction(
                verb_noun=f"Click {description}",
                type="tap",
                coordinates=(event.x, event.y)
            )

        elif event.type == 'type':
            return SemanticAction(
                verb_noun=f"Type '{event.key_text}'",
                type="type",
                value=event.key_text
            )
            
        return None
