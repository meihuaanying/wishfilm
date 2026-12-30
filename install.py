#!/usr/bin/env python3
"""Install wishfilm and optionally the pinned upstream Dramake skill."""
import argparse
import io
import json
from pathlib import Path, PurePosixPath
import shutil
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent
DRAMAKE_ARCHIVE = "https://codeload.github.com/xixihhhh/ai-short-drama-skill/zip/045db3b1fd0b9a6b1ca254a7e9ba3fe81b99249a"
SKILL_FILES = ("SKILL.md",)
SKILL_DIRS = ("agents", "assets", "references", "scripts")


def ensure_writable(target, force):
    if target.exists() and any(target.iterdir()) and not force:
        raise SystemExit(f"目标目录非空：{target}；确认覆盖时显式添加 --force")


def copy_tree(source, target, force):
    ensure_writable(target, force)
    target.mkdir(parents=True, exist_ok=True)
    for item in source.rglob("*"):
        if not item.is_file() or "__pycache__" in item.parts or item.suffix == ".pyc":
            continue
        relative = item.relative_to(source)
        if relative.as_posix() == "assets/engines.local.json":
            continue
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(item, destination)


def install_self(target_root, force):
    target = target_root / "wishfilm"
    ensure_writable(target, force)
    target.mkdir(parents=True, exist_ok=True)
    for name in SKILL_FILES:
        shutil.copy2(ROOT / name, target / name)
    for name in SKILL_DIRS:
        copy_tree(ROOT / name, target / name, force)
    return target


def install_dramake(target_root, force):
    target = target_root / "dramake"
    ensure_writable(target, force)
    request = urllib.request.Request(DRAMAKE_ARCHIVE, headers={"User-Agent": "wishfilm-installer"})
    with urllib.request.urlopen(request, timeout=90) as response:
        archive = zipfile.ZipFile(io.BytesIO(response.read()))
    roots = {PurePosixPath(name).parts[0] for name in archive.namelist() if name}
    if len(roots) != 1:
        raise SystemExit("Dramake 压缩包结构异常，已停止安装")
    prefix = roots.pop() + "/"
    skill_prefix = prefix + "skills/dramake/"
    target.mkdir(parents=True, exist_ok=True)
    count = 0
    for member in archive.infolist():
        if member.is_dir() or not member.filename.startswith(skill_prefix):
            continue
        relative = PurePosixPath(member.filename).relative_to(PurePosixPath(skill_prefix))
        if ".." in relative.parts or "__pycache__" in relative.parts or relative.suffix == ".pyc":
            continue
        destination = target.joinpath(*relative.parts)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(archive.read(member))
        count += 1
    license_name = prefix + "LICENSE"
    if license_name not in archive.namelist():
        raise SystemExit("Dramake 上游许可证缺失，已停止安装")
    (target / "LICENSE").write_bytes(archive.read(license_name))
    return target, count + 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target-root", required=True, help="Agent 的 Skills 根目录")
    parser.add_argument("--with-dramake", action="store_true", help="下载固定提交的 Dramake 及其 MIT 许可证")
    parser.add_argument("--force", action="store_true", help="允许覆盖目标 Skill 中已有的同名文件")
    args = parser.parse_args()
    target_root = Path(args.target_root).expanduser().resolve()
    target_root.mkdir(parents=True, exist_ok=True)
    result = {"wishfilm": str(install_self(target_root, args.force))}
    if args.with_dramake:
        dramake, count = install_dramake(target_root, args.force)
        result["dramake"] = str(dramake)
        result["dramake_files"] = count
    print(json.dumps({"ok": True, **result}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
