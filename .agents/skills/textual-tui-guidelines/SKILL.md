---
name: textual-tui-guidelines
description: Use when building, styling, or debugging Textual TUI widgets, modals, buttons, emojis, or layouts in MuPlayer. Covers CSS specificity pitfalls, ModalScreen transparency, terminal emoji width alignment, ListItem event isolation, and programmatic layout inspection.
---

# Textual TUI Styling & Debugging Guidelines (MuPlayer)

Apply these rules whenever creating or modifying Textual widgets, modals, or `.tcss` stylesheets in MuPlayer.

## 1. ModalScreen Transparency
`ModalScreen` inherits from `Screen`. Because `style.tcss` sets `Screen { background: $background; }`, any modal that omits an explicit background will paint the entire screen opaque instead of overlaying the main UI.
- Always set `background: transparent;` on the modal class selector (e.g., `ConfirmModal { align: center middle; background: transparent; }`).

## 2. Button CSS Specificity & Contrast
Textual's `Button.DEFAULT_CSS` defines `border-top: tall` and `border-bottom: tall`, as well as variant colors.
- **`border: none;` is not enough:** Always declare `border-top: none; border-bottom: none;` explicitly when creating flat or compact (`height: 1` or `height: 3`) buttons.
- **Always set explicit `background` and `color`:** Do not rely on `variant="error"` or `variant="default"` alone when overriding borders/sizing, as theme interactions can produce text matching the background color. Explicitly set both `background` and `color` (including `:focus` and `:hover` states), e.g.:
  - Primary/destructive action: `background: $error; color: $background; text-style: bold;`
  - Neutral action: `background: $surface-lighten-1; color: $text; text-style: bold;`
- **Increase selector specificity** when styling buttons inside containers (e.g., `SongItem Button.remove-song-btn` rather than `.remove-song-btn`).

## 3. Terminal Emoji Width Alignment
Rich (`rich.cells.cell_len`) and terminal emulators (`wcwidth`) can disagree on emoji width, causing 1-column shifts or notches in solid-background `Button`s or `ListItem` rows.
- **Avoid Variation Selector-16 (`0xfe0f`) on neutral-width codepoints** (e.g., `🗑️` = `0x1f5d1` + `0xfe0f`): Rich measures `cell_len == 2`, while many terminals draw 1 column, leaving a 1-column notch on the right side of colored buttons.
- **Safe choices:**
  - Single-codepoint `East_Asian_Width = 'W'` emojis (`🏠`, `🔍`, `⏳`, `🎵`, `🚀`, `❌`) → 2 columns in both Rich and terminals.
  - Single-codepoint 1-column glyphs without `0xfe0f` (`🗑`, `✕`) → 1 column in both Rich and terminals.
- When in doubt, verify with `rich.cells.cell_len(text)` and `unicodedata.east_asian_width(c)`.

## 4. Event Isolation Inside `ListItem`
When placing a clickable `Button` inside a `ListItem` (such as `SongItem`):
- Call `event.stop()` inside `@on(Button.Pressed, ...)` so the click does not bubble or trigger `ListView.Selected` (which would start playback on a delete click).
- For shared widgets (`SongList`, `SongItem`), gate edit/delete controls behind an explicit context property (e.g., `playlist_name: str | None`, `removable: bool = False`) and clear it when switching to read-only views like History.

## 5. Programmatic Visual Verification (`80x24`)
Before assuming a layout or CSS rule works, inspect it programmatically using `app.run_test(size=(80, 24))`:
- Check `widget.region` and `widget.styles.border` to catch unexpected wrapping (`content_size.height > 1`) or un-cleared `tall` borders.
- Check `[ (seg.text, seg.cell_length) for seg in widget.render_line(y) ]` to verify exact cell widths of buttons and labels.
