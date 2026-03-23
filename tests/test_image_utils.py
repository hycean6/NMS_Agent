import pytest
from PIL import Image
from src.vision.image_utils import crop_modal_center, crop_around_point, compute_phash
from src.config import config

def test_crop_modal_center():
    # 创建 4K 图像
    img = Image.new("RGB", (3840, 2160), color="white")
    cropped = crop_modal_center(img)
    # config.modal_center_roi = (1520, 780, 2320, 1380) -> width=800, height=600
    assert cropped.size == (800, 600)

def test_crop_around_point_bounds():
    img = Image.new("RGB", (1000, 1000), color="white")
    
    # 中心点
    c1 = crop_around_point(img, 500, 500, 200)
    assert c1.size == (200, 200)
    
    # 靠近左上角 (0, 0)
    c2 = crop_around_point(img, 10, 10, 200)
    assert c2.size == (200, 200)
    
    # 靠近右下角 (1000, 1000)
    c3 = crop_around_point(img, 990, 990, 200)
    assert c3.size == (200, 200)

def test_phash_consistency():
    img1 = Image.new("RGB", (100, 100), color="red")
    img2 = Image.new("RGB", (100, 100), color="red")
    img3 = Image.new("RGB", (100, 100), color="blue")
    
    h1 = compute_phash(img1)
    h2 = compute_phash(img2)
    h3 = compute_phash(img3)
    
    assert h1 == h2
    assert h1 != h3
