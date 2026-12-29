import re
from pathlib import Path

SCRIPT_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")


class ScriptRepository:
    def __init__(self, directory: Path):
        self.directory = directory

    def list(self) -> list[str]:
        self.directory.mkdir(parents=True, exist_ok=True)
        return sorted(
            path.stem for path in self.directory.glob("*.lua") if path.is_file()
        )

    def read(self, name: str) -> str:
        path = self.path_for(name)
        if not path.exists():
            raise FileNotFoundError(f"script not found: {name}")
        return path.read_text(encoding="utf-8")

    def write(self, name: str, content: str) -> str:
        path = self.path_for(name)
        self.directory.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path.stem

    def delete(self, name: str) -> str:
        path = self.path_for(name)
        if path.exists():
            path.unlink()
        return path.stem

    def path_for(self, name: str) -> Path:
        normalized_name = normalize_name(name)
        path = (self.directory / f"{normalized_name}.lua").resolve()
        root = self.directory.resolve()
        if root not in path.parents:
            raise ValueError("script path escapes script directory")
        return path


def normalize_name(name: str) -> str:
    normalized_name = name.strip().removesuffix(".lua")
    if not SCRIPT_NAME_RE.match(normalized_name):
        raise ValueError("script name must match ^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
    return normalized_name
