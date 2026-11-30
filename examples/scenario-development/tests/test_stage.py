import json
from uuid import uuid4

import pytest
from stage import stage


@pytest.mark.parametrize("example,phase_count", [("canary", 1), ("http", 1), ("multi", 4)])
def test_stage_preserves_identity_and_installs_model(tmp_path, example, phase_count):
    scenario_id, phase_id = str(uuid4()), str(uuid4())
    (tmp_path / "main.py").write_text(f'TrackerId = "{scenario_id}"')
    (tmp_path / "generated_phase.py").write_text(f'TrackerId = "{phase_id}"')
    (tmp_path / "descriptor.json").write_text(json.dumps({"resources": [{}]}))
    stage(tmp_path, example)
    identity = (tmp_path / "course_identity.py").read_text()
    assert scenario_id in identity
    assert phase_id in identity
    assert not (tmp_path / "generated_phase.py").exists()
    assert (tmp_path / "scenario_course/canary.py").is_file()
    assert (tmp_path / "course_phases.py").read_text().count("class ") == phase_count
    model = json.loads((tmp_path / "model.json").read_text())
    schema = json.loads((tmp_path / "descriptor.json").read_text())["resources"][0]["schema"]
    assert set(model) == set(schema["required"])
    assert schema["properties"]["example"]["enum"] == [example]
    with pytest.raises(ValueError, match="fresh"):
        stage(tmp_path, example)
