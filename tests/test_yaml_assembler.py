import pytest
from src.recorder.translator import SemanticAction
from src.recorder.yaml_assembler import YAMLAssembler

def test_yaml_assembly():
    assembler = YAMLAssembler(output_dir="/tmp/recordings")
    actions = [
        SemanticAction(verb_noun="Click Advanced Filter", type="tap", coordinates=(100, 200)),
        SemanticAction(verb_noun="Type '192.168.1.1'", type="type", value="192.168.1.1")
    ]
    
    yaml_data = assembler.assemble(actions, "test_task")
    
    assert len(yaml_data["tasks"]) == 1
    flow = yaml_data["tasks"][0]["flow"]
    assert len(flow) == 2
    assert flow[0]["ai"]["action"] == "tap"
    assert flow[0]["ai"]["locate"] == "Advanced Filter"
    assert flow[1]["aiInput"]["value"] == "192.168.1.1"

def test_yaml_file_save(tmp_path):
    output_dir = str(tmp_path / "recs")
    assembler = YAMLAssembler(output_dir=output_dir)
    actions = [SemanticAction(verb_noun="Click OK", type="tap")]
    
    path = assembler.save(actions, "sample.yaml")
    assert os.path.exists(path)
    with open(path, "r") as f:
        content = f.read()
        assert "tap" in content
        assert "OK" in content
