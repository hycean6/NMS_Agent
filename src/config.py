from pydantic_settings import BaseSettings
from typing import Optional, Tuple
import os
from dotenv import load_dotenv

load_dotenv()

class AppConfig(BaseSettings):
    # VLM
    qwen_api_url: str = os.getenv("QWEN_API_URL", "https://api.example.com/v1")
    qwen_api_key: str = os.getenv("QWEN_API_KEY", "")
    qwen_model: str = os.getenv("QWEN_MODEL", "qwen3-vl-32b")
    
    # MiniMax (复杂推理)
    minimax_api_url: str = os.getenv("MINIMAX_API_URL", "")
    minimax_api_key: str = os.getenv("MINIMAX_API_KEY", "")
    
    # 屏幕参数
    screen_width: int = 3840       # 4K
    screen_height: int = 2160
    
    # ROI 定义（像素坐标）
    # 格式: (x1, y1, x2, y2)
    modal_center_roi: Tuple[int, int, int, int] = (1520, 780, 2320, 1380)  # 中心 800x600
    status_bar_roi: Tuple[int, int, int, int] = (0, 2100, 3840, 2160)      # 底部状态栏
    pagination_roi: Tuple[int, int, int, int] = (2800, 2000, 3840, 2160)    # 右下角分页区
    
    # 缓存
    ui_cache_path: str = "output/ui_cache.json"
    hash_similarity_threshold: float = 0.95
    
    # File Watcher
    watch_directory: str = os.getenv("WATCH_DIRECTORY", "")      # Windows: %USERPROFILE%\Downloads
    status_json_path: str = "output/status.json"
    status_server_port: int = 8765

    class Config:
        env_file = ".env"
        case_sensitive = False

config = AppConfig()
