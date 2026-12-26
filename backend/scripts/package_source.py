"""Package only the redistributable source tree. No application config is loaded."""

import argparse
import hashlib
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "交付" / "知屿-源码.zip"
PREFIX = "knowledge-workspace/"
FILES = (
    ".env.example",
    ".gitignore",
    "README.md",
    "开发进度.md",
    "演示流程.md",
    "docker-compose.yml",
    "start.cmd",
    "stop.cmd",
    "backend/.python-version",
    "backend/alembic.ini",
    "backend/pyproject.toml",
    "backend/uv.lock",
    "frontend/.prettierrc",
    "frontend/components.json",
    "frontend/index.html",
    "frontend/package.json",
    "frontend/package-lock.json",
    "frontend/playwright.config.ts",
    "frontend/tsconfig.json",
    "frontend/vite.config.ts",
    "frontend/public/mark.svg",
    "frontend/public/lake.svg",
)
TREES = {
    "backend/app": (".py",),
    "backend/alembic": (".py", ".mako"),
    "backend/scripts": (".py",),
    "backend/tests": (".py",),
    "backend/data": (".json",),
    "backend/sql": (".sql",),
    "frontend/src": (".ts", ".tsx", ".css"),
    "frontend/tests": (".ts",),
    "frontend/scripts": (".mjs",),
}


def sources(root: Path) -> dict[str, Path]:
    paths = [root / name for name in FILES]
    for name, extensions in TREES.items():
        folder = root / name
        if not folder.is_dir():
            raise ValueError(f"缺少目录 {name}")
        for base, dirs, files in os.walk(folder):
            dirs[:] = [
                d
                for d in dirs
                if not d.startswith(".") and d not in {"__pycache__", "node_modules"}
            ]
            for file in files:
                if not file.startswith(".") and file.endswith(extensions):
                    paths.append(Path(base) / file)
    entries = {}
    for path in sorted(paths, key=lambda p: p.as_posix()):
        name = path.relative_to(root).as_posix()
        if path.resolve(strict=True) != path or not path.is_file():
            raise ValueError(f"仅接受源码目录内的普通文件 {name}")
        if name == ".env.example":
            for line in path.read_text(encoding="utf-8-sig").splitlines():
                key, _, value = line.partition("=")
                if (
                    key.strip().upper().endswith(("PASSWORD", "SECRET", "KEY", "TOKEN"))
                    and value.strip()
                ):
                    raise ValueError("示例配置需清空凭据后再打包")
        entries[PREFIX + name] = path
    return entries


def verify(archive: Path, entries: dict[str, Path]) -> None:
    with ZipFile(archive) as bundle:
        if bundle.namelist() != list(entries):
            raise ValueError("压缩包内文件清单与源码不一致")
        for name, path in entries.items():
            # ZipFile.read also verifies the CRC of each entry.
            if bundle.read(name) != path.read_bytes():
                raise ValueError(f"文件内容与工作区不一致 {name}")


def build(archive: Path, entries: dict[str, Path]) -> None:
    archive.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=archive.parent, suffix=".zip", delete=False) as temp:
        temporary = Path(temp.name)
    try:
        with ZipFile(temporary, "w") as bundle:
            for name, path in entries.items():
                info = ZipInfo(name)
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                bundle.writestr(info, path.read_bytes(), compress_type=ZIP_DEFLATED)
        verify(temporary, entries)
        temporary.replace(archive)
    finally:
        temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description="生成或核对知屿源码包")
    parser.add_argument("--check", action="store_true", help="仅核对既有压缩包")
    args = parser.parse_args()
    entries = sources(ROOT)
    if args.check:
        verify(OUTPUT, entries)
    else:
        build(OUTPUT, entries)
    digest = hashlib.sha256(OUTPUT.read_bytes()).hexdigest()
    print(f"已核对 {OUTPUT.name} 共 {len(entries)} 个文件，SHA-256 {digest}")


if __name__ == "__main__":
    main()
