import mss
import PIL.Image
import io
import base64
import imagehash
from typing import Tuple, Optional
from src.config import config

def capture_screen() -> PIL.Image.Image:
    """
    使用 mss 捕获全屏。
    """
    with mss.mss() as sct:
        # 捕获第一个显示器
        monitor = sct.monitors[1]
        sct_img = sct.grab(monitor)
        return PIL.Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")

def crop_region(img: PIL.Image.Image, roi: Tuple[int, int, int, int]) -> PIL.Image.Image:
    """
    裁剪指定区域。roi: (x1, y1, x2, y2)
    """
    return img.crop(roi)

def crop_modal_center(img: PIL.Image.Image) -> PIL.Image.Image:
    """
    裁剪中心模态框区域。
    """
    return crop_region(img, config.modal_center_roi)

def crop_status_bar(img: PIL.Image.Image) -> PIL.Image.Image:
    """
    裁剪底部状态栏。
    """
    return crop_region(img, config.status_bar_roi)

def crop_pagination_area(img: PIL.Image.Image) -> PIL.Image.Image:
    """
    裁剪右下角分页信息区。
    """
    return crop_region(img, config.pagination_roi)

def crop_around_point(img: PIL.Image.Image, x: int, y: int, size: int = 200) -> PIL.Image.Image:
    """
    裁剪指定坐标周围区域。确保不超出边界。
    """
    half = size // 2
    left = max(0, x - half)
    top = max(0, y - half)
    right = min(img.width, x + half)
    bottom = min(img.height, y + half)
    
    # 如果裁剪大小不足 size，进行偏移尝试保持 size
    if right - left < size:
        if left == 0:
            right = min(img.width, size)
        elif right == img.width:
            left = max(0, img.width - size)
            
    if bottom - top < size:
        if top == 0:
            bottom = min(img.height, size)
        elif bottom == img.height:
            top = max(0, img.height - size)
            
    return img.crop((left, top, right, bottom))

def image_to_base64(img: PIL.Image.Image) -> str:
    """
    Image 转 base64。
    """
    buffered = io.BytesIO()
    img.save(buffered, format="PNG")
    return base64.b64encode(buffered.getvalue()).decode('utf-8')

def compute_phash(img: PIL.Image.Image) -> str:
    """
    计算感知哈希 (pHash)。
    """
    return str(imagehash.phash(img))
