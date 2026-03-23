import pytest
import json
from src.vision.vlm_client import QwenVLClient, VLMParseError
from unittest.mock import MagicMock

@pytest.fixture
def mock_config():
    config = MagicMock()
    config.qwen_model = "qwen3-vl-32b"
    config.qwen_api_url = "https://api.example.com/v1"
    config.qwen_api_key = "test_key"
    return config

def test_json_extraction_from_markdown():
    client = QwenVLClient(MagicMock())
    
    # 场景 1: 纯 JSON
    raw_1 = '{"has_error": true, "error_text": "Duplicate"}'
    # mock choice response
    mock_resp = {"choices": [{"message": {"content": raw_1}}]}
    client.session.post = MagicMock(return_value=MagicMock(json=lambda: mock_resp, raise_for_status=lambda: None))
    assert client.analyze_image(MagicMock(), "test") == {"has_error": True, "error_text": "Duplicate"}

    # 场景 2: Markdown 代码块
    raw_2 = 'Some talk here...\n```json\n{"has_error": false}\n```\nMore talk...'
    mock_resp = {"choices": [{"message": {"content": raw_2}}]}
    client.session.post = MagicMock(return_value=MagicMock(json=lambda: mock_resp, raise_for_status=lambda: None))
    assert client.analyze_image(MagicMock(), "test") == {"has_error": False}

def test_parse_error():
    client = QwenVLClient(MagicMock())
    raw = "Not a JSON at all"
    mock_resp = {"choices": [{"message": {"content": raw}}]}
    client.session.post = MagicMock(return_value=MagicMock(json=lambda: mock_resp, raise_for_status=lambda: None))
    
    with pytest.raises(VLMParseError):
        client.analyze_image(MagicMock(), "test")
