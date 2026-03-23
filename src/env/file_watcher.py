import time
import os
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from typing import Callable, Optional
from src.config import config as app_config

class DownloadHandler(FileSystemEventHandler):
    def __init__(self, callback: Callable[[str], None]):
        self.callback = callback

    def on_created(self, event):
        if not event.is_directory:
            self.process(event.src_path)

    def on_modified(self, event):
        if not event.is_directory:
            self.process(event.src_path)

    def process(self, filepath: str):
        # 仅关注 CSV 和 XLSX
        ext = os.path.splitext(filepath)[1].lower()
        if ext in ['.csv', '.xlsx']:
            self.callback(filepath)

class DownloadWatcher:
    """
    使用 watchdog 监控指定下载目录的新文件。
    """
    def __init__(self, config=app_config):
        self.config = config
        self.watch_dir = config.watch_directory
        self.observer = None
        self._processed_files = set() # 避免重复触发

    def start(self, on_file_ready: Callable[[str], None]):
        """
        启动监控。
        """
        if not self.watch_dir or not os.path.exists(self.watch_dir):
            print(f"Warning: Watch directory '{self.watch_dir}' not found. Watcher disabled.")
            return

        def debounced_callback(filepath: str):
            # 基础去重和锁检测
            if filepath in self._processed_files:
                return
            
            # 等待文件写入完成 (文件内容不再变化)
            if self._wait_for_file_ready(filepath):
                self._processed_files.add(filepath)
                on_file_ready(filepath)

        handler = DownloadHandler(debounced_callback)
        self.observer = Observer()
        self.observer.schedule(handler, self.watch_dir, recursive=False)
        self.observer.start()

    def stop(self):
        if self.observer:
            self.observer.stop()
            self.observer.join()

    def _wait_for_file_ready(self, filepath: str, timeout: float = 10.0) -> bool:
        """
        等待文件可读（轮询大小）。
        """
        start_time = time.time()
        last_size = -1
        
        while time.time() - start_time < timeout:
            if not os.path.exists(filepath):
                return False
                
            try:
                current_size = os.path.getsize(filepath)
                if current_size == last_size and current_size > 0:
                    # 大小稳定且大于 0，通常意味着下载完成
                    return True
                last_size = current_size
            except OSError:
                # 文件可能被占用
                pass
            
            time.sleep(0.5)
            
        return False
