import yaml
import os
from typing import List, Dict, Any
from src.recorder.translator import SemanticAction

class YAMLAssembler:
    """
    将 SemanticAction 列表组装为标准 Midscene YAML 格式。
    """
    def __init__(self, output_dir: str = "recordings"):
        self.output_dir = output_dir
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)

    def assemble(self, actions: List[SemanticAction], task_name: str = "recorded_task") -> Dict[str, Any]:
        """
        生成 YAML 字典结构。
        """
        flow = []
        for action in actions:
            if action.type == "tap":
                # 去掉 'Click ' 前缀，尽量精简 locate 描述
                locate_text = action.verb_noun.replace("Click ", "")
                flow.append({
                    "ai": {
                        "locate": locate_text,
                        "action": "tap"
                    }
                })
            elif action.type == "type":
                flow.append({
                    "aiInput": {
                        "locate": "Focused input field", # 可能需要后续优化自动关联前一个点击的输入框
                        "value": action.value
                    }
                })

        return {
            "tasks": [
                {
                    "name": task_name,
                    "flow": flow
                }
            ]
        }

    def save(self, actions: List[SemanticAction], filename: str = "raw_task.yaml"):
        """
        保存为 YAML 文件。
        """
        data = self.assemble(actions, filename.replace(".yaml", ""))
        # 使用 PyYAML 保存
        path = os.path.join(self.output_dir, filename)
        with open(path, "w", encoding="utf-8") as f:
            yaml.dump(data, f, sort_keys=False, allow_unicode=True, default_flow_style=False)
        return path
