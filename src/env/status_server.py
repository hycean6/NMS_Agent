import json
import os
from aiohttp import web
from typing import Optional
from src.env.file_verifier import VerificationResult
from src.config import config as app_config

class StatusServer:
    """
    提供 HTTP 状态端点和 JSON 文件反馈。
    """
    def __init__(self, config=app_config):
        self.config = config
        self.latest_result: Optional[VerificationResult] = None
        self.app = web.Application()
        self.app.add_routes([
            web.get('/status', self.get_status),
            web.get('/health', self.get_health),
            web.post('/reset', self.reset_status)
        ])

    async def get_status(self, request):
        if not self.latest_result:
            return web.json_response({"ready": False})
        return web.json_response({
            "ready": True,
            "data": self.latest_result.dict()
        })

    async def get_health(self, request):
        return web.json_response({"status": "ok"})

    async def reset_status(self, request):
        self.latest_result = None
        self._update_status_json()
        return web.json_response({"status": "reset"})

    def update_result(self, result: VerificationResult):
        self.latest_result = result
        self._update_status_json()

    def _update_status_json(self):
        """同步更新 status.json 文件"""
        path = self.config.status_json_path
        os.makedirs(os.path.dirname(path), exist_ok=True)
        
        data = {
            "ready": self.latest_result is not None,
            "last_download": self.latest_result.dict() if self.latest_result else None,
            "timestamp": self.latest_result.download_time if self.latest_result else None
        }
        
        # 原子写入
        temp_path = path + ".tmp"
        with open(temp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(temp_path, path)

    def run(self):
        web.run_app(self.app, port=self.config.status_server_port)
