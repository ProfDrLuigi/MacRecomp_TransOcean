#!/usr/bin/env python3
"""Stage a private TransOcean installation and translate its matching x64 player."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

PORT = Path(__file__).resolve().parent
REPO = PORT.parents[1]
PROFILE = json.loads((PORT / "inputs.json").read_text())
DEPS = Path(os.environ.get("PCNATIVE_DEPS_ROOT", "/Volumes/Swap/Recomp-Stuff/PCNative"))
DXVK = DEPS / "dxvk/dxvk-macos-v3.1.1-macos.3-x86_64/dxvk-macos-v3.1.1-macos.3-x86_64/x86_64-windows"
DATA = "TransOcean_Data"
MONO_BASE = 0x1F480000000


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(path, expected):
    if path.is_symlink() or digest(path) != expected:
        raise ValueError(f"Unrecognized TransOcean input: {path}")


def stage(source, player, sdk, renderer, build):
    for name, expected in PROFILE["original"].items():
        verify(source / name, expected)
    if any(path.is_symlink() for path in (source / DATA).rglob("*")):
        raise ValueError("Linked game data")
    for relative in ("Data/Managed/UnityEngine.dll", "Data/Mono/mono.dll"):
        verify(player.parent / "win32_nondevelopment" / relative, PROFILE["original"][f"{DATA}/{relative[5:]}"])
    verify(sdk / "x86/CSteamworks.dll", PROFILE["original"][f"{DATA}/Plugins/CSteamworks.dll"])
    images = {
        "TransOcean.exe": player / "player_win.exe",
        "mono.dll": player / "Data/Mono/mono.dll",
        "CSteamworks.dll": sdk / "x86_64/CSteamworks.dll",
    }
    images.update({name: DXVK / name for name in ("d3d9.dll", "dxgi.dll")})
    verify(renderer, PROFILE["moltenvk"])
    for name, expected in PROFILE["images"].items():
        verify(images[name], expected)
    engine = player / "Data/Managed/UnityEngine.dll"
    steam = sdk / "Steamworks.NET/redist/steam_api64.dll"
    verify(engine, PROFILE["metadata"][engine.name])
    verify(steam, PROFILE["metadata"][steam.name])
    game = build / "GameData"
    game.mkdir(exist_ok=False)
    shutil.copytree(source / DATA, game / DATA, ignore=shutil.ignore_patterns(
        ".DS_Store", "output_log.txt", "mono.dll", "CSteamworks.dll", "UnityEngine.dll"))
    shutil.copyfile(engine, game / DATA / "Managed/UnityEngine.dll")
    shutil.copyfile(steam, game / steam.name)
    for name, source_file in images.items():
        shutil.copyfile(source_file, game / name)
    shutil.copyfile(images["mono.dll"], game / DATA / "Mono/mono.dll")
    shutil.copyfile(images["CSteamworks.dll"], game / DATA / "Plugins/CSteamworks.dll")
    frameworks = build / "Frameworks"
    frameworks.mkdir()
    shutil.copyfile(renderer, frameworks / "libMoltenVK.dylib")


def translate(build, jobs):
    game = build / "GameData"
    generated = build / "game.gen"
    env = os.environ | {
        "PCNATIVE_DEPS_ROOT": str(DEPS), "MACOSX_DEPLOYMENT_TARGET": "26.6",
        "WINTOMAC_JOBS": str(jobs), "CCACHE_DIR": str(DEPS / "ccache"),
        "CLANG_MODULE_CACHE_PATH": str(DEPS / "caches/clang-modules"),
    }
    images = [game / name for name in PROFILE["images"]]
    args = [sys.executable, "-B", "-m", "recomp", *images, "-o", generated, "-j", str(jobs)]
    args.extend(["--msvc-setjmp", "TransOcean.exe=0x5ac8e0"])
    args.extend(["--dll-base", f"mono.dll={MONO_BASE:#x}", "--dll-base", "d3d9.dll=0x3ed40000000",
                 "--dll-base", "dxgi.dll=0x10010000000"])
    subprocess.run(args, cwd=REPO, env=env, check=True)
    env["WINTOMAC_O0_UNITS"] = " ".join(
        path.name for path in generated.glob("recomp_*.c") if path.stat().st_size > 6500000)
    linker = shutil.which("ld64.lld")
    if not linker:
        raise ValueError("ld64.lld is required")
    flags = f"CFLAGS += -O1 -fno-global-isel\nLDFLAGS += --ld-path={linker}\n"
    subprocess.run(["make", f"-j{jobs}", "-f", "Makefile", "-f", "-", "PCNATIVE_STATIC_ONLY=0",
                    "link", f"GEN={generated}", f"OUT={build / 'transocean-base-arm64'}"],
                   cwd=REPO, env=env, input=flags, text=True, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "player", "sdk", "renderer", "build"):
        parser.add_argument(name, type=Path)
    parser.add_argument("-j", type=int, default=10)
    args = parser.parse_args()
    build = args.build.resolve()
    source = args.source.resolve(strict=True)
    if build.is_relative_to(source) or " " in str(build):
        parser.error("Use a space-free build directory outside the installation")
    stage(source, args.player.resolve(strict=True), args.sdk.resolve(strict=True),
          args.renderer.resolve(strict=True), build)
    translate(build, args.j)
    import build_host
    build_host.link(build, args.j)


if __name__ == "__main__":
    main()
