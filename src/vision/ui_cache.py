import json
import os
import time
from typing import Optional, Dict, Tuple, Any
import PIL.Image
from src.vision.image_utils import compute_phash
from src.config import config as app_config

class UIElementCache:
    """
    基于感知哈希 (pHash) 的 UI 元素缓存。
    """
    def __init__(self, config=app_config):
        self.config = config
        self.cache_path = config.ui_cache_path
        self.cache: Dict[str, Dict[str, Any]] = {}
        self.load()

    def load(self):
        """从文件加载缓存"""
        if os.path.exists(self.cache_path):
            try:
                with open(self.cache_path, "r", encoding="utf-8") as f:
                    self.cache = json.load(f)
            except Exception:
                self.cache = {}
        else:
            # 确保目录存在
            os.makedirs(os.path.dirname(self.cache_path), exist_ok=True)
            self.cache = {}

    def save(self):
        """保存缓存到文件"""
        os.makedirs(os.path.dirname(self.cache_path), exist_ok=True)
        with open(self.cache_path, "w", encoding="utf-8") as f:
            json.dump(self.cache, f, indent=2, ensure_ascii=False)

    def lookup(self, image_crop: PIL.Image.Image) -> Optional[Dict[str, Any]]:
        """
        计算 pHash，查找相似条目。
        """
        target_hash = compute_phash(image_crop)
        
        # 精确匹配优先
        if target_hash in self.cache:
            entry = self.cache[target_hash]
            entry["last_seen"] = time.time()
            return entry
            
        # 模糊匹配 (计算汉明距离)
        # 注意：这里如果缓存很大可能需要优化，但通常 UI 元素不会有几万个
        for h, entry in self.cache.items():
            similarity = self._calculate_similarity(target_hash, h)
            if similarity >= self.config.hash_similarity_threshold:
                entry["last_seen"] = time.time()
                return entry
                
        return None

    def register(self, image_crop: PIL.Image.Image, label: str, coordinates: Tuple[int, int]):
        """
        将新元素添加到缓存。
        """
        target_hash = compute_phash(image_crop)
        self.cache[target_hash] = {
            "label": label,
            "coordinates": coordinates,
            "last_seen": time.time(),
            "phash": target_hash
        }
        self.save()

    def _calculate_similarity(self, hash1: str, hash2: str) -> float:
        """
        计算两个 64 位 16 进制哈希的相似度 (1 - 汉明距离/64)。
        """
        # pHash 是 64 位的
        try:
            h1 = int(hash1, 16)
            h2 = int(hash2, 16)
            # XOR 获取差异位
            diff = bin(h1 ^ h2).count('1')
            return 1.0 - (float(diff) / 64.0)
        except Exception:
            return 0.0
