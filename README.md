# TransOcean – The Shipping Company for macOS

An Apple silicon launcher for TransOcean with Steam Online Mode, a ten-language interface and optional Metal HUD. The wrapper is version **1.0.0**. The compatible PCNative player targets game version **2014_12_05_TransOcean**.

[Download the macOS launcher](https://github.com/ProfDrLuigi/MacRecomp_TransOcean/releases/download/v1.0.0/TransOcean-1.0.0-macos-arm64.zip) · [SHA-256](https://github.com/ProfDrLuigi/MacRecomp_TransOcean/releases/download/v1.0.0/TransOcean-1.0.0-macos-arm64.zip.sha256) · [Build guide](dev/README.md) · [Quiver](QUIVER.md)

![English launcher with language selection and Metal HUD enabled](screenshots/launcher.png)

## Requirements

- Apple silicon, macOS 26.6 or later and Metal 4 support.
- Steam for macOS signed in online with TransOcean in your library (app 289930).
- Your own local PCNative player for the German 2014_12_05_TransOcean edition. The release includes the ARM64 host, launcher and native dependencies. The player supplies the matching 64-bit modules and the Windows-format resources needed by the host. See the [build guide](dev/README.md) for assembling it locally.

## Start the game

1. Extract the ZIP and open **TransOcean - The Shipping Company.app**.
2. The launcher checks your Steam libraries using `appmanifest_289930.acf`. It reads the installed game files in place. The tested macOS Steam build is **490727**. A compatible Windows installation or a prepared PCNative app also works.
3. Choose the launcher language and optionally enable **Metal HUD**. Select **Play**. Set resolution and display mode in the game's options. The **Saves** button opens the save folder.

The launcher searches for the local player in Applications and the PCNative build locations. For a different location, use `--runtime` with the prepared app or its `Contents/Resources/GameData` directory. The launcher stores preferences and saves in `~/Library/Application Support/PCNative/TransOcean - The Shipping Company`.

The Steam Mac edition uses a different engine version from the PCNative player. The tested setup links 128 files directly from Steam, including the port scenes, distance tables, XML data and German language bundle. The other 97 files come from the local PCNative player. The profile stores symbolic links to these files. Keep both locations available.

## Languages

The launcher follows macOS on first use and falls back to English. A selection updates the interface immediately and is saved when you press **Play**. All ten interface languages listed by [Steam](https://store.steampowered.com/app/289930/TransOcean_The_Shipping_Company/) are available in the launcher.

English · Deutsch · Français · Italiano · Español · Magyar · Čeština · Polski · Русский · 繁體中文

The game uses the language delivered by Steam. The tested installation has the German game bundle. The language menu controls the launcher interface.

## Rendering and stability

- **3D objects and water.** The Direct3D 9 rendering path restores the ship, cargo and building materials, shadows and lighting. The water correction adjusts the dark Rotterdam and temperate harbour colours while retaining the original waves, reflections and wake.
- **Autosaves.** The runtime keeps Mono's generated code pages within range of one another. This fixes a crash when the game saves after a manual departure or a tug-assisted exit.
- **Performance.** The first profile uses 1400 × 900, full texture detail, low shadows, three pixel lights and a 60 FPS limit. The game stores subsequent display changes. The test on an M4 Max running macOS 27.3 averaged 60.0 FPS on the world map and in Stockholm and 59.6 FPS during the Rotterdam departure. Loading and some dialogs take longer.

The online test opened a saved voyage with 33 containers bound for Stockholm. The same player completed the delivery, saved and reloaded the voyage in a separate test. The Steamworks metadata check can log a warning, and the commission forecast can log an exception during selection. The tested order was accepted and delivered.

## Credits

TransOcean belongs to its original developers and publishers. This independent launcher uses [PCNative](https://github.com/ProfDrLuigi/PCNative), wintomac, DXVK, MoltenVK, SDL and FAudio. The release includes the dependency notices. See [LICENSE](LICENSE) and [third-party notices](dev/THIRD_PARTY_NOTICES.md).
