from pathlib import Path
import tomllib


ROOT = Path(__file__).resolve().parents[1]


def test_package_metadata_declares_runtime_and_test_dependencies() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]

    assert project["name"] == "nightwatch"
    assert project["requires-python"] == ">=3.13"
    assert project["dependencies"] == ["pygame-ce==2.5.8"]

    development_dependencies = project["optional-dependencies"]["dev"]
    assert any(dependency.startswith("pytest") for dependency in development_dependencies)
    assert not any("pytest" in dependency for dependency in project["dependencies"])


def test_readme_documents_install_launch_controls_and_tests() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    for expected in ("python -m nightwatch", "pip install", "pytest", "W A S D", "方向键", "Enter", "Esc"):
        assert expected in readme
