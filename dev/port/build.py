"""Compile the native player and generate the renderer for the Mac Steam build."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

PORT = Path(__file__).resolve().parent
REPO = Path(os.environ["PCNATIVE_ROOT"]).resolve(strict=True)
DEPS = Path(os.environ["PCNATIVE_DEPS_ROOT"]).resolve(strict=True)
PROFILE = json.loads((PORT / "inputs.json").read_text())
DXVK = DEPS / "dxvk/dxvk-macos-v3.1.1-macos.3-x86_64/dxvk-macos-v3.1.1-macos.3-x86_64/x86_64-windows"
MONO_BASE = 0x1F480000000


def verify(path, expected):
    with path.open("rb") as stream:
        if path.is_symlink() or hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"Unrecognized player input: {path}")


def stage(steam, windows, player, sdk, moltenvk, build):
    from renderer import generate

    images = {
        "TransOcean.exe": player / "player_win.exe",
        "mono.dll": player / "Data/Mono/mono.dll",
        "CSteamworks.dll": sdk / "x86_64/CSteamworks.dll",
        "d3d9.dll": DXVK / "d3d9.dll",
        "dxgi.dll": DXVK / "dxgi.dll",
        "steam_api64.dll": sdk / "Steamworks.NET/redist/steam_api64.dll",
    }
    for name, path in images.items():
        expected = PROFILE["images"].get(name) or PROFILE["metadata"][name]
        verify(path, expected)
    verify(moltenvk, PROFILE["moltenvk"])
    game = build / "GameData"
    game.mkdir(parents=True, exist_ok=False)
    for name, path in images.items():
        shutil.copyfile(path, game / name)
    frameworks = build / "Frameworks"
    frameworks.mkdir(exist_ok=True)
    shutil.copy2(moltenvk, frameworks / "libMoltenVK.dylib")
    generate(steam / "Data", windows / "TransOcean_Data", build / "renderer.inc", PROFILE)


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
    args.extend(["--msvc-setjmp", "TransOcean.exe=0x5bd010"])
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
    for name in ("steam", "windows", "player", "sdk", "moltenvk", "build"):
        parser.add_argument(name, type=Path)
    parser.add_argument("-j", type=int, default=10)
    args = parser.parse_args()
    build = args.build.resolve()
    steam = args.steam.resolve(strict=True)
    windows = args.windows.resolve(strict=True)
    if build.is_relative_to(steam) or build.is_relative_to(windows) or " " in str(build):
        parser.error("Use a space-free build directory outside the installations")
    stage(steam, windows, args.player.resolve(strict=True), args.sdk.resolve(strict=True),
          args.moltenvk.resolve(strict=True), build)
    translate(build, args.j)
    import build_host
    build_host.link(build, args.j)


if __name__ == "__main__":
    main()
