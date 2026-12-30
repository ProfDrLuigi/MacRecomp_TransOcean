# TransOcean – The Shipping Company for macOS

**Version 1.0.1 includes the Apple silicon player.** Install TransOcean in Steam for macOS, sign in, and open the app. The player runs natively on ARM64 without Rosetta or a separate PCNative installation.

[Download the app](https://github.com/ProfDrLuigi/MacRecomp_TransOcean/releases/download/v1.0.1/TransOcean-1.0.1-macos-arm64.zip) · [SHA-256](https://github.com/ProfDrLuigi/MacRecomp_TransOcean/releases/download/v1.0.1/TransOcean-1.0.1-macos-arm64.zip.sha256) · [Build guide](dev/README.md) · [Quiver](QUIVER.md)

![English launcher with language selection and Metal HUD enabled](screenshots/launcher.png)

## Requirements

- Apple silicon with Metal 4 support and macOS 26.6 or later.
- Steam for macOS in Online Mode with TransOcean installed (app 289930).
- The tested game is Steam Mac build **490727**, version **2014_12_09_TransOcean**. This release targets the Mac Steam files.

## Start the game

1. Extract the ZIP and open **TransOcean - The Shipping Company.app**.
2. The launcher finds the game through your Steam libraries. It reads the game scripts, scenes, textures, language files and audio in place. If automatic discovery fails, select the folder containing TransOcean.app.
3. Choose the launcher language, optionally enable **Metal HUD**, and press **Play**. Set the display mode and resolution in the game's options. The **Saves** button opens your save folder.

The player includes the ARM64 host, its graphics and audio libraries, and six runtime modules. The host reads the Windows-format player modules as data. The macOS Steam client handles login and the game's own entitlement check. The app creates profile links to the Steam installation under `~/Library/Application Support/PCNative/TransOcean - The Shipping Company`.

## Languages

The launcher follows macOS on first use and falls back to English. A selection updates the interface immediately and is saved when you press **Play**. All ten interface languages listed by [Steam](https://store.steampowered.com/app/289930/TransOcean_The_Shipping_Company/) are available in the launcher.

English · Deutsch · Français · Italiano · Español · Magyar · Čeština · Polski · Русский · 繁體中文

Steam supplies the game language. The test used the German game files. The language menu controls the launcher interface.

## Fixes and verification

- **Rendering.** The player supplies D3D9 programs for 63 shaders in six Steam files at read time. DXVK and MoltenVK render the materials, shadows, water, reflections and wake on Metal. The game files stay in Steam.
- **Harbours.** The player resolves the short paths used for harbour bundles. The tests loaded the world map and the 3D port of Rotterdam.
- **Saves.** The Mac game clears the engine cache when it loads a scene. The player redirects saved games outside that directory so the cleanup cannot delete them. The launcher opens the same folder the game uses.
- **Stability.** The player keeps Mono's generated code pages within range of one another to prevent a crash during autosave.
- **Performance.** The initial profile uses 1400 × 900, full texture detail, low shadows, three pixel lights and a 60 FPS limit. The game stores subsequent changes. On an M4 Max running macOS 27.3, the Rotterdam harbour averaged 60.0 FPS over 30 seconds after loading. Menus and transitions can run slower.

The online Steam test created a company, selected Rotterdam, saved the game and reopened the same company after restarting the player. The game used its single-player free play mode. The player and launcher are ad-hoc signed.

## Credits

TransOcean belongs to its original developers and publishers. This independent app uses [PCNative](https://github.com/ProfDrLuigi/PCNative), wintomac, Unity, Steamworks, DXVK, MoltenVK, SDL and FAudio. The release includes the dependency notices. See [LICENSE](LICENSE) and [third-party notices](dev/THIRD_PARTY_NOTICES.md).
