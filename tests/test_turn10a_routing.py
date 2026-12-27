from pathlib import Path

from tribunal import prompts


def test_public_execution_route_is_selected_version_not_hardcoded():
    source = Path("tribunal/ui/courtroom.py").read_text()
    assert '_run(current_version, "public_free", accepted)' in source
    assert '_run("single_llm", "public_free", accepted)' not in source
