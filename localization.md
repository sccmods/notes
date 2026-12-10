# Localization

The mod manager and every mod's settings text come in 12 languages. Logs stay English.

## Languages

| Code | Language | Flag (flag-icons) | Windows primary LANGID |
|---|---|---|---|
| en | English | us | 0x09 (and any language not listed) |
| fr | Français | fr | 0x0C |
| it | Italiano | it | 0x10 |
| de | Deutsch | de | 0x07 |
| es | Español | es | 0x0A |
| nb | Norsk (bokmål) | no | 0x14 (bokmål and nynorsk) |
| nl | Nederlands | nl | 0x13 |
| sv | Svenska | se | 0x1D |
| da | Dansk | dk | 0x06 |
| ru | Русский | ru | 0x19 |
| uk | Українська | ua | 0x22 |
| zh | 简体中文 | cn | 0x04 with sublanguage 0x02 (PRC) or 0x04 (Singapore); traditional Chinese falls back to English |

English uses the US flag. Arabic was offered and then dropped; the right-to-left code below stays, switched off (`i18n::RTL` is empty). The order above is the code order everywhere (`manager/src/i18n.rs` `CODES`, `common/scc.h` `kLangCodes`).

The default is Windows' display language (`GetUserDefaultUILanguage`), shown as SYSTEM in the picker. The picker (flag button next to SAVES) can override it: the choice is kept in `SCCModManager.ini` `[Manager] Language=<code>` (empty or missing = follow Windows) and copied to `<system>\.sccmodmanager\language` (deleted when following Windows) so the mods use the same language. `scc::Language()` reads that file once, else Windows, else English.

## Manager text

`manager/lang/manager.lang` holds every UI string. build.rs deflates it into the binary; it is inflated once on first use. The source keeps the English inline and looks it up by its English:

- `tr("NO MATCH")`: a `&'static str` in the current language.
- `trf("{0} MODS", &[&n])`: with placeholders filled in.
- `mark("...")`: a no-op for consts; the string is translated where it is shown (`tr(value)`).

Missing text falls back to English. Changing language rescans the mods and rebuilds the page; nothing is read while drawing.

## Mod text: `<stem>.lang`

The INIs are not touched: they stay Latin-1, English, byte-exact. Each mod has `Conviction<Mod>.lang` beside its INI (UTF-8, CRLF), holding a translation for every English `;@` text that the manager shows (mod title and tip, section titles, labels, tips, choices, zero text, units with words, preset names and tips):

```text
# comment
en=RELOADING
fr=RECHARGEMENT
it=RICARICA
...
ar=...
```

One group per English text; the group starts with `en=`, then one line per other language, any order. A text is looked up by its exact English, so the same English inside one mod is translated once. When an INI's English changes, its group goes stale and the English shows until it is translated again.

Checks (`check-ini`, `schema::check_lang`, also run by `cargo test` on every source INI):

- the .lang exists and is UTF-8;
- every line is `code=text` with a known code, no blank text, no blanks at either end, no repeats;
- every shown English text has a group with all 12 other languages;
- no group for English the INI no longer has.

`check-ini --texts <ini>` prints the list of English texts the .lang must cover (JSON). build.bat packages `<stem>.lang` next to the INI; the manager installs whatever files a release has, so the .lang lands beside the INI in `scripts\`.

The release manifest (`check-ini --manifest`) gives each mod a `"tr": {"fr": [title, tip], ...}` so the download list shows translated names before a mod is installed.

Builtin rules (keys the manager knows without `;@`, such as the shared Hotkeys / Co-op keys) are part of the manager's own table.

## Text a mod shows

Text the game draws (HUD, menus, subtitles) uses the game's own localization, which the player picks in the game; its fonts cover only the game's languages. Mods do not draw their own text in game. The only mod text players see outside the logs is Discord Rich Presence (ConvictionRPC): its details/state strings are in `mods/RPC/src/text.h` for all 13 languages, picked with `scc::Pick` (the manager's language). Map and mode names follow the game's official wording where the game has the language. A difficulty name set in the INI is used as written unless it is still the English default. Discord lays out Arabic itself, so the RPC strings stay in logical order.

## Fonts

gpui on Windows draws through DirectWrite, whose system font fallback finds a font for any script the primary font lacks: Cyrillic, CJK (Microsoft YaHei UI) and Arabic (Segoe UI) render without bundling fonts. Checked by screenshot (below).

## Right-to-left (built for Arabic, now unused)

gpui 0.2.2 shapes Arabic through DirectWrite (`IDWriteTextAnalyzer`) but its glyph-run drawing ignores the bidi level and places every run's glyphs left to right in logical order, so Arabic shows with its letters reversed (seen in a scratch app). Taffy (the layout) has no RTL either.

What the manager does instead:

- **Text.** When a table loads, each Arabic string is turned into display order (`i18n::bidi::visual`): letters become their Presentation Forms-B shapes (isolated / initial / medial / final, lam-alef ligatures), the line is reversed with Latin, digits, `{0}`, `25%` kept as left-to-right runs, brackets mirrored, and the result wrapped in U+202D LRO … U+202C PDF so DirectWrite doesn't reorder it again. Placeholders are filled after this, so a filled-in number or name stays readable.
- **Layout.** With Arabic chosen, text is right-aligned and rows are mirrored with `flex_row_reverse` (`Mirror::mirror()` on each structural row: header, list, settings rows, live page, co-op card, footer), page padding swaps sides, the language menu opens from the button's right edge. Sliders fill from the right and drag the other way, Left/Right keys swap, and the row fades run right to left.
- **Not mirrored.** Chevrons, the play icon and the checkbox/radio marks keep their shapes. Truncation with an ellipsis cuts the visual end, which in Arabic is the logical start (titles are short enough not to hit it). The mod list is sorted by the shown string, so Arabic order follows display order, not alphabetical order.

gpui 0.2.2 also loads SVG images with red and blue swapped (its SVG path skips the RGBA→BGRA step the PNG path does); `app/lang.rs` swaps them back in the flag SVGs' colours before loading.

## Title widths

The mod list has a fixed column: about 262 px for a title, 220 px beside the CO-OP tag (Zekton 20 px). Translated titles were shortened to fit; the full title still shows as the section heading and the tip says what the mod does. Two English titles (STASH-ONLY ATTACHMENTS, GUARD CONVERSATIONS) are themselves cut beside the tag.

## Translation

Every language was translated, then reviewed by a separate pass (accuracy, naturalness, length, consistency with the game's own terms). zh and uk have no official game localization, so their game terms are the translators' choice; ru official names were not checked against the Russian release.

## Credits

Flags: [lipis/flag-icons](https://github.com/lipis/flag-icons) v7.6.0, MIT, © 2013 Panayiotis Lipiridis. The 12 SVGs used are bundled (`manager/assets/flags/`, licence beside them). gpui rasterizes an SVG image at its own size, so `app/lang.rs` gives each flag a width/height in device pixels for the current display scale (sharp at 4K / 200%).

In-game terms (mode names, difficulty names, Mark & Execute, map names) for fr, de, it, es, nl, nb, sv, da were taken from the game's own localization so the manager and Discord use the wording players see in the game.

## Status

- Tests: every manager text and every catalog package has all 12 languages with matching placeholders; every source INI passes check-ini (including its .lang) and reads back byte for byte.
- Screenshots of the manager against a scratch game folder (en, de, ru, zh; ar while it was offered): Cyrillic and CJK fall back correctly, Arabic was shaped, ordered and mirrored, flags have the right colours. Switching language live redraws everything and writes both language files.
- Not run in game: the mods reading `.sccmodmanager\language`, Discord presence in other languages, and an install of a release with .lang files.
