import time
import threading
from typing import List, Dict, Any, Optional
from pynput import mouse, keyboard
from dataclasses import dataclass, asdict

@dataclass
class RawEvent:
    type: str  # 'click' | 'type' | 'scroll'
    x: int
    y: int
    timestamp: float
    button: str = None
    pressed: bool = None
    key_text: str = None

class ActionListener:
    """
    使用 pynput 监听全局鼠标点击和键盘输入。
    """
    def __init__(self, config=None):
        self.config = config
        self.events: List[RawEvent] = []
        self._running = False
        self._mouse_listener = None
        self._keyboard_listener = None
        
        # 记录键盘输入的临时缓冲区，用于聚合 type 事件
        self._key_buffer = []
        self._last_key_time = 0
        self._buffer_lock = threading.Lock()

    def start(self):
        """启动监听"""
        if self._running:
            return
            
        self._running = True
        self.events = []
        
        self._mouse_listener = mouse.Listener(on_click=self._on_click)
        self._keyboard_listener = keyboard.Listener(on_press=self._on_press)
        
        self._mouse_listener.start()
        self._keyboard_listener.start()
        
        # 启动缓冲区清理线程
        self._flush_thread = threading.Thread(target=self._flush_buffer_loop, daemon=True)
        self._flush_thread.start()

    def stop(self) -> List[RawEvent]:
        """停止监听并返回事件"""
        self._running = False
        if self._mouse_listener:
            self._mouse_listener.stop()
        if self._keyboard_listener:
            self._keyboard_listener.stop()
            
        self._flush_buffer() # 确保最后的内容被清除
        return self.events

    def _on_click(self, x, y, button, pressed):
        if not self._running:
            return
            
        # 只有在点击时记录（避免松开时产生重复事件）
        if pressed:
            event = RawEvent(
                type='click',
                x=int(x),
                y=int(y),
                timestamp=time.time(),
                button=str(button),
                pressed=True
            )
            self.events.append(event)

    def _on_press(self, key):
        if not self._running:
            return
            
        with self._buffer_lock:
            try:
                # 尝试获取字符
                char = key.char
            except AttributeError:
                # 特殊按键 (Enter, Space, etc.)
                if key == keyboard.Key.space:
                    char = " "
                elif key == keyboard.Key.enter:
                    char = "\n"
                else:
                    char = "" # 忽略其他功能键，或记录为 [Enter] 等
            
            if char:
                self._key_buffer.append(char)
                self._last_key_time = time.time()

    def _flush_buffer_loop(self):
        while self._running:
            time.sleep(0.1)
            # 如果超过 0.5 秒没输入，冲刷缓冲区
            if self._key_buffer and (time.time() - self._last_key_time > 0.5):
                self._flush_buffer()

    def _flush_buffer(self):
        with self._buffer_lock:
            if not self._key_buffer:
                return
                
            text = "".join(self._key_buffer)
            if float(len(text)) > 0:
                event = RawEvent(
                    type='type',
                    x=0, y=0, # 文本输入通常不关联单一坐标
                    timestamp=self._last_key_time,
                    key_text=text
                )
                self.events.append(event)
            self._key_buffer = []

    def save_raw_events(self, path: str):
        """保存原始事件到 JSON，用于调试"""
        data = [asdict(e) for e in self.events]
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
