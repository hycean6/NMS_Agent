import pytest
import os
from PIL import Image
from src.vision.ui_cache import UIElementCache
from src.config import AppConfig

@pytest.fixture
def temp_cache_path(tmp_path):
    return str(tmp_path / "ui_cache.json")

def test_cache_hit_and_miss(temp_cache_path):
    cfg = AppConfig(ui_cache_path=temp_cache_path)
    cache = UIElementCache(cfg)
    
    img1 = Image.new("RGB", (100, 100), color="green")
    img2 = Image.new("RGB", (100, 100), color="red")
    
    # 1. 初始未命中
    assert cache.lookup(img1) is None
    
    # 2. 注册
    cache.register(img1, "Green Button", (100, 100))
    
    # 3. 命中
    hit = cache.lookup(img1)
    assert hit is not None
    assert hit["label"] == "Green Button"
    
    # 4. 不同图片未命中
    assert cache.lookup(img2) is None

def test_cache_similarity(temp_cache_path):
    cfg = AppConfig(ui_cache_path=temp_cache_path, hash_similarity_threshold=0.9)
    cache = UIElementCache(cfg)
    
    img = Image.new("RGB", (100, 100), color="white")
    cache.register(img, "White Box", (0, 0))
    
    # 轻微修改图片（加一个像素）
    img_alt = img.copy()
    img_alt.putpixel((50, 50), (200, 200, 200))
    
    assert cache.lookup(img_alt) is not None
