# UMD / INI modding

The repacking workflow (UMDModTemplate, size rules, deploy, conventions) is in [reference/umd-modding-workflow.md](reference/umd-modding-workflow.md). To change INI keys without repacking, use ConvictionINI ([ini-overrides.md](ini-overrides.md)).

## Conviction.umd

- Location: `src\system\UMDS\Conviction.umd`. Retail backup: `bak\Conviction.umd` (4,031,069 bytes, md5 1878DB71F2C73B95E633BD9179651CDF).
- The container is EPCK, tag `PC_CODE_423`.
- Retail layout:
  - a zlib-compressed page table
  - an XMem-framed LZX payload (128 KiB window), XOR 0xB7
  - 140 pages, 18,307,541 bytes decompressed
- The game also accepts the **uncompressed XOR'd form**; a UMD repacked with UMDModTemplate is in that form.
- **Every file must keep its exact original byte size** when repacking. The template's `conform.py` pads or trims `//` comment lines to make this work. Keep edits size-neutral, or leave comment lines spare for it to remove.
- `scripts/renderer-re/umddiff.py` / `umddiff2.py` unpack two UMDs and diff their contents; `inidiff.py` produces a semantic, key-level INI diff.

Page format and decoding cost of the EPCK archives in general: [archive-loading.md](archive-loading.md).

## Loose overrides

`src\system\update\` holds loose INI overrides, which load without repacking: `weapontuning.ini`, `actionscheme.ini`, `blacklist.ini`, `convictionsettings.ini`.

These come from **Fusion Fix**:
- `update\weapontuning.ini` disables the unlimited ammo; delete it to restore the original behaviour.
- `update\convictionsettings.ini` raises the co-op frame-rate cap to 60 (`SyncMaxStepFrequency`).
- Fusion Fix's "Loose files" option goes further and loads unpacked files from disk in general.

## Retail backups in `bak\`

| File | Contains |
|---|---|
| `Conviction.umd` | retail UMD |
| `Conviction_game.exe.bak` | retail exe (1.04, PE timestamp 0x4BF6EA5E) |

## Other encrypted assets

- Localisation and menu `.ass` files use **EPCK v2** (flag 0x82 vs 0xA2) with XOR 0xB7. `scripts/rpc-re/epck.py` reads them.
- The Flash UI `.gfx` files (Scaleform) reference external `.dds` files. `scripts/rpc-re/gfx_bitmaps.py` lists them; JPEXS ffdec opens the `.gfx`.
- Loading videos: `data\Videos\*.bik`, 1040×576.

## Ubisoft Connect 2015

The Ubisoft install's `UMDS\Conviction.umd` is a **different build of the archive**. The container format is the same, the contents and layout are not, so don't drop a retail-based repack (or the retail UMD) into a Ubisoft install, or the other way round.

| | retail | Ubisoft Connect 2015 |
|---|---|---|
| size | 4,031,069 bytes | 4,030,771 bytes |
| md5 | 1878DB71F2C73B95E633BD9179651CDF | B89D7BC8FE8734631454854E40F577D1 |
| tag | `PC_CODE_423` | `PC_CODE_455` (the Ubisoft exe holds this string) |
| pages / decoded | 140 / 18,307,541 bytes | 139 / 18,203,416 bytes (the header's u32 at +8) |

- The Ubisoft payload, once decoded, holds the tag and a compact file count. Then, per file: a u32 hash, the name, the path and a compact size. The plain files follow in directory order from 0x60000, XOR 0xB7. Packages are listed with their full sizes but stored elsewhere.
- Loose's offline test parses the linear table as 327 entries, 1330 records and 32170 chunks, with data at 0x60000 (retail: 32169 chunks).
- `animations\movemgr.bin` has the same size (4,977,011) and the same 16 McIF ranges, so NonLethal's segregate table serves both builds.
- For UMD mods: repack from the Ubisoft UMD and keep each file's Ubisoft size (the size rule above applies per build). ConvictionINI overrides need no repack and work on both builds ([ini-overrides.md](ini-overrides.md)). The Ubisoft install has no `bak\` and no `update\` folder.
