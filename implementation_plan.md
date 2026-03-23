# NMS_Agent — Visual & Env Adapter 详细开发方案

基于 [CODING_AGENT_TASKS.md](file:///Users/sakywu/Agent/NMS_Agent/CODING_AGENT_TASKS.md) 的 4 个 Milestone，设计一套 **Python 为主、TypeScript 辅助** 的视觉自动化适配层，与已有 Core Engine（`midscene_opt`）协同工作。

> [!IMPORTANT]
> **运行环境**：目标部署在 Windows PC（Chrome Remote Desktop / WebRDP 访问 NMS 系统）。开发阶段在 macOS 上进行，Windows 专用模块（如 pynput 全局监听、Downloads 目录 watchdog）做好平台抽象，确保跨平台可测试。

> [!WARNING]
> **VLM 成本约束**：Qwen3-VL-32B 调用昂贵且慢。所有模块 **必须** 设计 bypass 机制（裁剪 ROI、哈希缓存、确定性脚本优先），仅在必要时才发起 VLM 调用。

## User Review Required

1. **语言选型**：本方案以 **Python** 作为主力语言（匹配 pynput/watchdog/Pillow 生态），YAML 模板与 Core Engine 的 TypeScript 接口通过 JSON 文件或 HTTP API 桥接。是否同意？
2. **项目位置**：所有代码放在 `/Users/sakywu/Agent/NMS_Agent/` 下，是否正确？
3. **Core Engine 集成**：Milestone 3 的 File Watcher 通过 `status.json` 或 HTTP endpoint 与 `midscene_opt` 的 QueueManager 通信。这个接口方式是否合适？

---

## 项目目录结构

```
NMS_Agent/
├── CODING_AGENT_TASKS.md           # 需求文档（已存在）
├── pyproject.toml                  # Python 项目配置
├── requirements.txt                # 依赖列表
├── .env.example                    # 环境变量模板
├── src/
│   ├── __init__.py
│   ├── config.py                   # 全局配置 (dotenv + Pydantic)
│   ├── vision/                     # Milestone 1: 视觉感知层
│   │   ├── __init__.py
│   │   ├── image_utils.py          # 图像裁剪与预处理
│   │   ├── vlm_client.py           # Qwen3-VL-32B API 客户端
│   │   ├── ui_cache.py             # UI 元素哈希缓存
│   │   └── prompts/                # VLM Prompt 模板库
│   │       ├── extract_error_modal.txt
│   │       ├── read_pagination_total.txt
│   │       └── identify_ui_element.txt
│   ├── recorder/                   # Milestone 2: 动作录制器
│   │   ├── __init__.py
│   │   ├── listener.py             # 全局鼠标/键盘监听
│   │   ├── translator.py           # Click-to-Semantics VLM 翻译
│   │   └── yaml_assembler.py       # YAML 生成器
│   ├── env/                        # Milestone 3: 远程 I/O 桥接
│   │   ├── __init__.py
│   │   ├── file_watcher.py         # 下载目录监控
│   │   ├── file_verifier.py        # CSV/XLSX 文件验证
│   │   └── status_server.py        # HTTP 状态端点
│   └── yaml_templates/             # Milestone 4: 业务 YAML
│       ├── alarms_advanced_export.yaml
│       └── kpi_batch_export.yaml
├── recordings/                     # Recorder 输出目录
│   └── .gitkeep
├── tests/
│   ├── conftest.py                 # 通用 fixtures
│   ├── test_image_utils.py         # M1: 图像裁剪测试
│   ├── test_vlm_prompts.py         # M1: Prompt JSON 解析测试
│   ├── test_ui_cache.py            # M1: 哈希缓存测试
│   ├── test_translator.py          # M2: 语义翻译测试
│   ├── test_yaml_assembler.py      # M2: YAML 生成测试
│   ├── test_file_watcher.py        # M3: 文件监控测试
│   ├── test_file_verifier.py       # M3: 文件验证测试
│   ├── test_status_server.py       # M3: HTTP 端点测试
│   ├── test_yaml_templates.py      # M4: YAML 模板运行测试
│   └── fixtures/                   # 测试用静态资源
│       ├── sample_screenshot.png
│       ├── sample_error_modal.png
│       ├── sample_pagination.png
│       ├── sample_export.csv
│       └── mock_vlm_responses/
│           ├── error_modal_response.json
│           ├── pagination_response.json
│           └── click_semantic_response.json
└── output/                         # 运行时输出
    ├── ui_cache.json
    └── status.json
```

---

## Proposed Changes

### Milestone 1: Token-Optimized Perception Layer (视觉感知层)

核心目标：通过 **本地图像裁剪 + 哈希缓存** 将 VLM 调用量降至最低，仅在未缓存/不确定场景下才请求 Qwen3-VL-32B。

---

#### [NEW] [config.py](file:///Users/sakywu/Agent/NMS_Agent/src/config.py)

全局配置管理，使用 `pydantic-settings` + `python-dotenv`：

```python
class AppConfig(BaseSettings):
    # VLM
    qwen_api_url: str
    qwen_api_key: str
    qwen_model: str = "qwen3-vl-32b"
    # MiniMax (复杂推理)
    minimax_api_url: str = ""
    minimax_api_key: str = ""
    # 屏幕参数
    screen_width: int = 3840       # 4K
    screen_height: int = 2160
    # ROI 定义（像素坐标）
    modal_center_roi: tuple = (1520, 780, 2320, 1380)  # 中心 800x600
    status_bar_roi: tuple = (0, 2100, 3840, 2160)      # 底部状态栏
    pagination_roi: tuple = (2800, 2000, 3840, 2160)    # 右下角分页区
    # 缓存
    ui_cache_path: str = "output/ui_cache.json"
    hash_similarity_threshold: float = 0.95
    # File Watcher
    watch_directory: str = ""      # Windows: %USERPROFILE%\Downloads
    status_json_path: str = "output/status.json"
    status_server_port: int = 8765
```

---

#### [NEW] [image_utils.py](file:///Users/sakywu/Agent/NMS_Agent/src/vision/image_utils.py)

**核心功能：**

| 函数 | 输入 | 输出 | 说明 |
|------|------|------|------|
| `capture_screen()` | — | `PIL.Image` | mss 截屏 |
| `crop_region(img, roi)` | Image + (x1,y1,x2,y2) | Image | 通用裁剪 |
| `crop_modal_center(img)` | Image | Image | 裁剪中心 800×600 模态框区域 |
| `crop_status_bar(img)` | Image | Image | 裁剪底部状态栏 |
| `crop_pagination_area(img)` | Image | Image | 裁剪右下角分页信息区 |
| `crop_around_point(img, x, y, size=200)` | Image + 坐标 | Image (200×200) | 裁剪指定坐标周围区域（Recorder 用） |
| `image_to_base64(img)` | Image | str | 转 base64 编码 |
| `compute_phash(img)` | Image | str | 感知哈希(pHash)，用于缓存比对 |

**设计要点：**
- 所有函数都是纯函数，无副作用，方便测试
- `crop_modal_center` 的 ROI 参数从 config 读取，可按实际 NMS 界面调整
- `compute_phash` 使用 `imagehash` 库的 pHash 算法（比 dHash 更鲁棒）

---

#### [NEW] [vlm_client.py](file:///Users/sakywu/Agent/NMS_Agent/src/vision/vlm_client.py)

Qwen3-VL-32B API 客户端：

```python
class QwenVLClient:
    def __init__(self, config: AppConfig):
        self.config = config
        self.session = requests.Session()
        # 配置重试: 最多3次，指数退避
        self.session.mount('https://', HTTPAdapter(
            max_retries=Retry(total=3, backoff_factor=1.0, status_forcelist=[429, 500, 502, 503])
        ))

    def analyze_image(self, image: PIL.Image, prompt_text: str) -> dict:
        """
        发送图像 + 提示词到 Qwen3-VL-32B，返回解析后的 JSON。
        强制 JSON 输出格式，失败时抛出 VLMParseError。
        """

    def analyze_with_prompt_file(self, image: PIL.Image, prompt_file: str, **kwargs) -> dict:
        """
        从 prompts/ 目录加载提示词模板，替换 {variables}，发送分析。
        """
```

**错误处理：**
- API 返回非 JSON → 尝试 `json.loads` 提取 markdown code block 中的 JSON → 仍失败则 `VLMParseError`
- 网络超时 → `requests.exceptions.Timeout` + 自动重试
- 429 限流 → `urllib3.Retry` 指数退避

---

#### [NEW] [prompts/extract_error_modal.txt](file:///Users/sakywu/Agent/NMS_Agent/src/vision/prompts/extract_error_modal.txt)

```
You are analyzing a screenshot of an error modal dialog from a network management system.

Extract the following information and respond ONLY with valid JSON (no markdown, no explanation):
{
  "has_error": true/false,
  "error_text": "exact error message text",
  "buttons": ["OK", "Cancel", ...],
  "severity": "error" | "warning" | "info"
}

Rules:
- If no error modal is visible, set has_error to false and leave other fields empty
- Copy the error text EXACTLY as shown, preserving Chinese characters
- List ALL visible buttons in order from left to right
```

---

#### [NEW] [prompts/read_pagination_total.txt](file:///Users/sakywu/Agent/NMS_Agent/src/vision/prompts/read_pagination_total.txt)

```
You are analyzing a screenshot of the bottom-right corner of a data table in a network management system.

Find the total record count. It may appear as:
- "共 50000 条"
- "Total: 100/5000"  (5000 is the total)
- "1-100 of 5000"

Respond ONLY with valid JSON:
{
  "total_records": <integer>,
  "current_page": <integer or null>,
  "page_size": <integer or null>,
  "raw_text": "the exact text you read"
}

If no pagination info is visible, return: {"total_records": 0, "raw_text": ""}
```

---

#### [NEW] [prompts/identify_ui_element.txt](file:///Users/sakywu/Agent/NMS_Agent/src/vision/prompts/identify_ui_element.txt)

通用 UI 元素识别提示词，用于 hash cache miss 时的 fallback。

---

#### [NEW] [ui_cache.py](file:///Users/sakywu/Agent/NMS_Agent/src/vision/ui_cache.py)

```python
class UIElementCache:
    """
    基于感知哈希(pHash)的 UI 元素缓存。
    避免重复调用 VLM 识别已知 UI 元素。
    """
    def __init__(self, cache_path: str, threshold: float = 0.95):
        self.cache: dict[str, CacheEntry] = {}
        # CacheEntry = { hash: str, label: str, coordinates: (x,y), last_seen: timestamp }

    def lookup(self, image_crop: PIL.Image) -> Optional[CacheEntry]:
        """计算 pHash，在缓存中查找相似度 >= threshold 的条目"""

    def register(self, image_crop: PIL.Image, label: str, coordinates: tuple):
        """注册新的 UI 元素到缓存"""

    def save(self) / def load(self):
        """持久化到 JSON 文件"""
```

**缓存流程：**
```
需要点击 "Export" 按钮
  ↓
截取该坐标区域 200×200 图片
  ↓
计算 pHash → 查缓存
  ├─ 命中 (similarity >= 0.95) → 直接点击，跳过 VLM ✓
  └─ 未命中 → 调用 VLM 识别 → 注册到缓存 → 执行操作
```

---

### Milestone 2: SOP Recording Translator (动作录制与翻译)

核心目标：后台录制人工操作，通过 VLM 将物理坐标翻译为语义化的 Midscene YAML。

---

#### [NEW] [listener.py](file:///Users/sakywu/Agent/NMS_Agent/src/recorder/listener.py)

```python
class ActionListener:
    """
    使用 pynput 监听全局鼠标点击和键盘输入。
    仅记录 Chrome 窗口区域内的事件。
    """
    def __init__(self, config: AppConfig):
        self.events: list[RawEvent] = []
        # RawEvent = { type: 'click'|'type'|'scroll', x: int, y: int,
        #              timestamp: float, key_text: str | None }
        self.chrome_rect: tuple = (0, 0, 0, 0)  # Chrome 窗口坐标

    def start(self):
        """启动后台监听线程"""

    def stop(self) -> list[RawEvent]:
        """停止监听，返回收集的事件"""

    def _on_click(self, x, y, button, pressed):
        """鼠标点击回调 — 过滤 Chrome 窗口外的点击"""

    def _on_key(self, key):
        """键盘输入回调 — 聚合连续按键为文本输入"""

    def _get_chrome_window_rect(self):
        """获取 Chrome 窗口位置（Windows: win32gui, macOS: AppKit）"""
```

**平台抽象：**
- Windows: `pynput` + `win32gui.FindWindow("Chrome_WidgetWin_1")` 获取窗口坐标
- macOS (开发测试): `pynput` + `AppKit.NSWorkspace` 或 mock

**键盘输入聚合：**
连续按键（间隔 < 500ms）聚合为一个 `type` 事件，避免逐键发送到 VLM。

---

#### [NEW] [translator.py](file:///Users/sakywu/Agent/NMS_Agent/src/recorder/translator.py)

```python
class ClickToSemantics:
    """
    将 RawEvent 翻译为语义化描述。
    Pipeline: 截取点击区域 → 查缓存 → (miss时) 调用 VLM → 返回语义短语
    """
    def __init__(self, vlm_client: QwenVLClient, cache: UIElementCache, config: AppConfig):
        pass

    def translate_event(self, event: RawEvent, full_screenshot: PIL.Image) -> SemanticAction:
        """
        输入: 原始事件 + 全屏截图
        输出: SemanticAction = { verb_noun: "Click Advanced Filter",
                                  type: "tap" | "type",
                                  value: str | None }
        """
        if event.type == 'click':
            crop = crop_around_point(full_screenshot, event.x, event.y, 200)
            # 1. 查缓存
            cached = self.cache.lookup(crop)
            if cached:
                return SemanticAction(verb_noun=f"Click {cached.label}", type="tap")

            # 2. VLM 翻译
            prompt = (
                "Look at this UI fragment. The user clicked the center. "
                "What is the semantic meaning of this action? "
                "Output a short verb-noun phrase like 'Click Advanced Filter' or 'Open Dropdown'."
            )
            result = self.vlm_client.analyze_image(crop, prompt)
            # 3. 注册缓存
            self.cache.register(crop, result['description'], (event.x, event.y))
            return SemanticAction(verb_noun=result['description'], type="tap")

        elif event.type == 'type':
            return SemanticAction(verb_noun=f"Type '{event.key_text}'", type="type", value=event.key_text)
```

---

#### [NEW] [yaml_assembler.py](file:///Users/sakywu/Agent/NMS_Agent/src/recorder/yaml_assembler.py)

```python
class YAMLAssembler:
    """
    将 SemanticAction 列表组装为标准 Midscene YAML 格式。
    """
    def assemble(self, actions: list[SemanticAction], task_name: str = "recorded_task") -> str:
        """
        输出格式:
        tasks:
          - name: recorded_task
            flow:
              - ai:
                  locate: "Advanced Filter"
                  action: tap
              - aiInput:
                  locate: "IP Address Input"
                  value: "192.168.1.1"
        """

    def save(self, yaml_content: str, output_path: str):
        """保存 YAML 到 recordings/ 目录"""
```

---

### Milestone 3: Remote I/O Bridge (跨机文件闭环)

核心目标：监控下载目录，验证导出文件完整性，向 Core Engine 反馈状态。

---

#### [NEW] [file_watcher.py](file:///Users/sakywu/Agent/NMS_Agent/src/env/file_watcher.py)

```python
class DownloadWatcher:
    """
    使用 watchdog 监控指定下载目录的新文件。
    """
    def __init__(self, config: AppConfig):
        self.watch_dir = config.watch_directory
        self.callback: Callable | None = None

    def start(self, on_file_ready: Callable[[str], None]):
        """
        启动 watchdog Observer。
        当检测到新 .csv/.xlsx 文件且文件锁释放后，调用 callback。
        """

    def stop(self):
        """停止监控"""

    def _wait_for_file_ready(self, filepath: str, timeout: float = 10.0) -> bool:
        """
        等待文件可读（锁释放）：
        - 轮询文件大小，连续 2 次间隔 500ms 大小不变 → 视为下载完成
        - 超时返回 False
        """
```

**文件锁检测策略：**
```
新文件事件（Created/Modified）
  ↓
等待 500ms → 读文件大小 S1
等待 500ms → 读文件大小 S2
  ├─ S1 == S2 → 下载完成，触发回调
  └─ S1 != S2 → 继续等待（最多 timeout 秒）
```

---

#### [NEW] [file_verifier.py](file:///Users/sakywu/Agent/NMS_Agent/src/env/file_verifier.py)

```python
class FileVerifier:
    """
    验证已下载文件的完整性。
    """
    def verify(self, filepath: str) -> VerificationResult:
        """
        返回:
        VerificationResult = {
            filename: str,
            file_size_bytes: int,
            row_count: int,       # CSV 行数 或 XLSX 行数
            column_count: int,
            headers: list[str],   # 前几列表头
            download_time: str,   # ISO 时间戳
            is_valid: bool        # 行数 > 0 且文件 > 1KB
        }
        """

    def _count_csv_rows(self, filepath: str) -> int:
        """高性能 CSV 行数统计（不加载到内存）"""

    def _count_xlsx_rows(self, filepath: str) -> int:
        """使用 openpyxl read_only 模式统计 XLSX 行数"""
```

---

#### [NEW] [status_server.py](file:///Users/sakywu/Agent/NMS_Agent/src/env/status_server.py)

提供两种反馈机制（Core Engine 可选任一种读取状态）：

**方式 A — JSON 文件：**
```python
class StatusFileWriter:
    """写入 output/status.json，供 Core Engine 轮询"""
    def update(self, result: VerificationResult):
        status = {
            "last_download": result.dict(),
            "timestamp": datetime.now().isoformat(),
            "ready": True
        }
        # 原子写入（写临时文件再 rename）
```

**方式 B — HTTP 端点：**
```python
class StatusServer:
    """
    轻量 HTTP 服务器（基于 aiohttp）暴露状态端点。
    GET /status → 最新下载状态
    GET /health → 健康检查
    POST /reset → 重置状态（Core Engine 取完数据后调用）
    """
    def __init__(self, config: AppConfig, verifier: FileVerifier):
        self.latest_result: VerificationResult | None = None

    async def start(self):
        """启动 HTTP 服务，默认端口 8765"""
```

---

### Milestone 4: Business YAML Implementation (业务脚本固化)

利用 Core Engine 的 YAML Executor + Task Splitter 能力，编写生产级导出脚本。

---

#### [NEW] [alarms_advanced_export.yaml](file:///Users/sakywu/Agent/NMS_Agent/src/yaml_templates/alarms_advanced_export.yaml)

```yaml
tasks:
  - name: alarms_advanced_export
    variables:
      start_time: "${start_time}"
      end_time: "${end_time}"
      ne_type: "${ne_type}"
    flow:
      # Step 1: 打开高级筛选
      - ai:
          locate: "Advanced Filter button or '高级筛选'"
          action: tap
      - sleep: 1000

      # Step 2: 设置开始时间
      - ai:
          locate: "Start Time input or '开始时间'"
          action: tap
      - aiInput:
          locate: "Start Time input field"
          value: "${start_time}"

      # Step 3: 设置结束时间
      - ai:
          locate: "End Time input or '结束时间'"
          action: tap
      - aiInput:
          locate: "End Time input field"
          value: "${end_time}"

      # Step 4: 设置网元类型
      - ai:
          locate: "NE Type dropdown or '网元类型'"
          action: tap
      - ai:
          locate: "${ne_type}"
          action: tap

      # Step 5: 点击查询
      - ai:
          locate: "Query button or '查询'"
          action: tap
      - sleep: 3000

      # Step 6: VLM 验证 — 检查是否空数据
      - aiAssert:
          assertion: "The table should contain data rows, NOT an empty state graphic or '暂无数据' message"
          onFailure: "abort"
          errorMessage: "Query returned empty results — aborting export"

      # Step 7: 点击导出
      - ai:
          locate: "Export button or '导出'"
          action: tap
      - sleep: 2000

      # Step 8: 确认导出（如有确认弹窗）
      - ai:
          locate: "Confirm or OK button in export dialog"
          action: tap
          optional: true
```

---

#### [NEW] [kpi_batch_export.yaml](file:///Users/sakywu/Agent/NMS_Agent/src/yaml_templates/kpi_batch_export.yaml)

```yaml
tasks:
  - name: kpi_batch_export
    variables:
      offset: "${offset}"
      limit: "${limit}"
    flow:
      # Step 1: 导航到 KPI 数据页
      - ai:
          locate: "KPI Data or 'KPI数据' in navigation menu"
          action: tap
      - sleep: 2000

      # Step 2: 读取总记录数（触发 Task Splitter）
      - ai:
          locate: "Pagination info showing total records at bottom-right"
          action: read
          outputVariable: "pagination_text"

      # Step 3: 设置分页参数（如果 UI 支持跳页）
      - ai:
          locate: "Page number input or '跳至' input"
          action: tap
      - aiInput:
          locate: "Page number input field"
          value: "${offset}"

      # Step 4: 点击导出
      - ai:
          locate: "Export button or '导出'"
          action: tap
      - sleep: 2000

      # Step 5: 处理"导出限制"弹窗
      # 当弹窗出现时, Core Engine 捕获此错误,
      # 触发 M = ceil(Total / K) 分割逻辑
      - aiAssert:
          assertion: "No 'Export Limit Exceeded' or '导出数量超限' popup is visible"
          onFailure: "signal_split"
          errorMessage: "EXPORT_LIMIT_EXCEEDED"
          metadata:
            splitTrigger: true
            totalVariable: "pagination_text"

      # Step 6: 等待下载完成（File Watcher 会在后台验证）
      - sleep: 5000

      # Step 7: 确认导出成功
      - aiAssert:
          assertion: "Export progress is complete or 'Download complete' notification is visible"
```

---

## 依赖列表

### Python 依赖 (`requirements.txt`)

```
# Vision / Image Processing
Pillow>=10.0.0
imagehash>=4.3.0
mss>=9.0.0

# VLM API
requests>=2.31.0
urllib3>=2.0.0

# Recorder
pynput>=1.7.6

# File Watcher
watchdog>=4.0.0
openpyxl>=3.1.0

# Status Server
aiohttp>=3.9.0

# Config
pydantic>=2.5.0
pydantic-settings>=2.1.0
python-dotenv>=1.0.0

# YAML
pyyaml>=6.0.1

# Testing
pytest>=8.0.0
pytest-asyncio>=0.23.0
pytest-mock>=3.12.0
```

---

## Verification Plan

### Automated Tests (pytest)

所有测试使用 pytest 运行：

```bash
cd /Users/sakywu/Agent/NMS_Agent && python -m pytest tests/ -v
```

#### 1. VLM Prompt JSON 解析测试 (`tests/test_vlm_prompts.py`)

**目标：** 验证 VLM 返回的 JSON 被 100% 正确解析

- **测试场景 A：** 正常 JSON 响应 → 正确解析
- **测试场景 B：** JSON 包在 markdown ` ```json ... ``` ` 中 → 正确提取
- **测试场景 C：** 包含中文 Unicode → 正确处理
- **测试场景 D：** 完全无效响应 → 抛出 `VLMParseError`
- **测试场景 E：** `extract_error_modal` 模板返回 → 验证字段完整
- **测试场景 F：** `read_pagination_total` 模板返回 → 验证 total_records 为整数

使用 mock VLM 响应（`tests/fixtures/mock_vlm_responses/`），不实际调用 API。

#### 2. 图像裁剪测试 (`tests/test_image_utils.py`)

- 创建 3840×2160 测试图像，验证 `crop_modal_center` 输出 800×600
- 验证 `crop_around_point` 边界处理（靠近图像边缘时不越界）
- 验证 `compute_phash` 对相似图像返回相近哈希值
- 验证 `image_to_base64` 编码/解码一致

#### 3. UI 哈希缓存测试 (`tests/test_ui_cache.py`)

- 注册元素 → lookup 命中
- 不同元素 → lookup 未命中
- 持久化：save → load → 数据一致
- 阈值边界：相似度恰好 = 0.95 的情况

#### 4. YAML 组装测试 (`tests/test_yaml_assembler.py`)

- 输入 5 个 `SemanticAction` → 输出有效 YAML → `yaml.safe_load` 解析成功
- 验证 `tap` 和 `type` 动作正确映射为 `ai` 和 `aiInput`
- 空输入 → 输出最小有效 YAML

#### 5. 文件验证测试 (`tests/test_file_verifier.py`)

- 准备 100 行 CSV → 验证 `row_count == 100`
- 空 CSV（仅表头）→ `row_count == 0, is_valid == False`
- XLSX 文件 → 正确统计行数
- 大文件（10000 行）→ 验证 2 秒内完成

#### 6. 文件监控测试 (`tests/test_file_watcher.py`)

- 启动 watcher → 创建临时 CSV → 验证回调触发
- 验证非 CSV/XLSX 文件不触发回调
- 验证 `_wait_for_file_ready` 的超时机制

#### 7. HTTP 状态端点测试 (`tests/test_status_server.py`)

- `GET /health` → 200
- `GET /status`（无数据）→ `{"ready": false}`
- 推送验证结果 → `GET /status` → 返回完整结果
- `POST /reset` → 状态清空

#### 8. YAML 模板验证测试 (`tests/test_yaml_templates.py`)

- 加载 `alarms_advanced_export.yaml` → `yaml.safe_load` 成功
- 验证所有 `${variable}` 可被正确替换
- 验证步骤数量和类型符合预期
- 验证 `aiAssert` 步骤的 `onFailure` 字段正确

### 运行命令汇总

```bash
# 安装依赖
cd /Users/sakywu/Agent/NMS_Agent && pip install -r requirements.txt

# 运行全部测试
cd /Users/sakywu/Agent/NMS_Agent && python -m pytest tests/ -v --tb=short

# 运行单个 Milestone 的测试
cd /Users/sakywu/Agent/NMS_Agent && python -m pytest tests/test_image_utils.py tests/test_vlm_prompts.py tests/test_ui_cache.py -v  # M1
cd /Users/sakywu/Agent/NMS_Agent && python -m pytest tests/test_translator.py tests/test_yaml_assembler.py -v  # M2
cd /Users/sakywu/Agent/NMS_Agent && python -m pytest tests/test_file_watcher.py tests/test_file_verifier.py tests/test_status_server.py -v  # M3
cd /Users/sakywu/Agent/NMS_Agent && python -m pytest tests/test_yaml_templates.py -v  # M4

# 类型检查（如使用 mypy）
cd /Users/sakywu/Agent/NMS_Agent && python -m mypy src/ --ignore-missing-imports
```

### Definition of Done 验证清单

| # | 验证项 | 测试方法 | 通过标准 |
|---|--------|----------|----------|
| 1 | VLM prompt JSON 100% 解析 | `test_vlm_prompts.py` 6 个场景全通过 | 0 regex 失败 |
| 2 | Recorder 5 步 → 有效 YAML | `test_yaml_assembler.py` 端到端测试 | `yaml.safe_load` 成功 |
| 3 | File Watcher 2s 内返回行数 | `test_file_verifier.py` 计时断言 | elapsed < 2.0s |
| 4 | YAML 模板在 Mock Engine 上运行 | `test_yaml_templates.py` 结构校验 | 所有断言通过 |
