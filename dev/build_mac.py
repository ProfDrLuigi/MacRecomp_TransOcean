#!/usr/bin/env python3
"""Build and package the standalone Apple silicon player and launcher."""
import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile
import zipfile

DEV = Path(__file__).resolve().parent
PROJECT = DEV.parent
APP = "TransOcean - The Shipping Company.app"
PROFILE = json.loads((DEV / "inputs.json").read_text())
ARCHIVE = f"TransOcean-{PROFILE['wrapper']}-macos-arm64.zip"


def run(*arguments):
    subprocess.run(arguments, check=True)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(bundle):
    run("/usr/bin/codesign", "--verify", "--deep", "--strict", bundle)


def build(source, destination, player):
    verify(source)
    base = source / "Contents"
    info = plistlib.loads((base / "Info.plist").read_bytes())
    if (info["CFBundleExecutable"] != "TransOceanLauncher" or
            info["CFBundleIdentifier"] not in ("org.pcnative.transocean", "org.pcnative.transocean.wrapper")):
        raise ValueError("Unexpected source app")
    host = player / "transocean-arm64"
    run("/usr/bin/codesign", "--verify", "--strict", host)
    if subprocess.check_output(["/usr/bin/lipo", "-archs", host]).strip() != b"arm64":
        raise ValueError("The player must be native ARM64")
    for path, value in PROFILE["player"].items():
        if digest(player / "GameData" / path) != value:
            raise ValueError(f"Incorrect player module {path}")
    info["PCNativeGameVersion"] = PROFILE["game"]
    info["CFBundleIdentifier"] = "org.pcnative.transocean.wrapper"
    info["CFBundleVersion"] = PROFILE["wrapper"]
    info["CFBundleShortVersionString"] = PROFILE["wrapper"]
    target = destination / APP
    destination.mkdir(parents=True, exist_ok=True)
    if target.exists():
        raise FileExistsError(target)
    with tempfile.TemporaryDirectory(dir=destination) as tmp:
        bundle = Path(tmp) / APP
        contents = bundle / "Contents"
        mac = contents / "MacOS"
        resources = contents / "Resources"
        mac.mkdir(parents=True)
        resources.mkdir()
        (contents / "Info.plist").write_bytes(plistlib.dumps(info))
        shutil.copytree(player / "Frameworks", contents / "Frameworks")
        shutil.copytree(base / "Resources/Licenses", resources / "Licenses")
        modules = resources / "Player"
        modules.mkdir()
        for path in PROFILE["player"]:
            shutil.copyfile(player / "GameData" / path, modules / path)
        for file in ("Defaults.reg", "AppIcon.icns"):
            shutil.copyfile(base / "Resources" / file, resources / file)
        shutil.copyfile(DEV / "inputs.json", resources / "inputs.json")
        native = mac / "transocean-arm64"
        shutil.copy2(host, native)
        run("/usr/bin/install_name_tool", "-rpath", "@executable_path/Frameworks",
            "@executable_path/../Frameworks", native)
        run("/usr/bin/codesign", "--force", "--sign", "-", native)
        launcher = mac / "TransOceanLauncher"
        run("/usr/bin/clang", "-arch", "arm64", "-mmacosx-version-min=26.6", "-O2",
            "-fobjc-arc", "-Wall", "-Wextra", "-framework", "AppKit", "-framework", "Security",
            DEV / "launcher.m", DEV / "installation.m", "-o", launcher)
        run("/usr/bin/codesign", "--force", "--sign", "-", launcher)
        run("/usr/bin/codesign", "--force", "--sign", "-", bundle)
        verify(bundle)
        bundle.rename(target)
    print(target)


def package(bundle, destination):
    verify(bundle)
    if bundle.name != APP or (bundle / "Contents/Resources/GameData").exists():
        raise ValueError("Expected the standalone launcher")
    if (bundle / "Contents/Resources/inputs.json").read_bytes() != (DEV / "inputs.json").read_bytes():
        raise ValueError("The launcher is out of date")
    runtime = bundle / "Contents/Resources/Player"
    for module, expected in PROFILE["player"].items():
        if digest(runtime / module) != expected:
            raise ValueError(f"Invalid runtime module {module}")
    destination.mkdir(parents=True, exist_ok=True)
    path = destination / ARCHIVE
    with zipfile.ZipFile(path, "x", zipfile.ZIP_DEFLATED, compresslevel=5) as archive:
        for file in sorted(bundle.rglob("*")):
            if file.parent == runtime and file.name in PROFILE["player"] and not file.is_symlink():
                archive.write(file, file.relative_to(bundle.parent))
                continue
            if file.is_symlink() or file.suffix.lower() in {".dll", ".exe", ".loca", ".sav", ".assets", ".crgl"}:
                raise ValueError(f"Unexpected launcher file {file.name}")
            if file.is_file() and file.name != ".DS_Store":
                archive.write(file, file.relative_to(bundle.parent))
        for name in ("README.md", "LICENSE", "QUIVER.md", "recomplauncher.json"):
            archive.write(PROJECT / name, name)
    with zipfile.ZipFile(path) as archive:
        if archive.testzip() is not None:
            raise ValueError("ZIP verification failed")
    (destination / (ARCHIVE + ".sha256")).write_text(f"{digest(path)}  {ARCHIVE}\n")
    print(path, path.stat().st_size)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--package", action="store_true", help="Package an existing launcher for release")
    parser.add_argument("--player", type=Path, help="Directory containing the compiled ARM64 player")
    args = parser.parse_args()
    source = args.source.resolve(strict=True)
    destination = args.destination.resolve()
    if args.package:
        package(source, destination)
    else:
        if not args.player:
            parser.error("--player is required when building an app")
        build(source, destination, args.player.resolve(strict=True))
