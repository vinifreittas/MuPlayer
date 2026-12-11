<div align="center">

<h1>MuPlayer</h1>

<p><strong>A lightweight, keyboard-first terminal audio player for distraction-free YouTube streaming.</strong><br />Built for developers and terminal power users who want crisp audio without keeping a browser tab open.</p>

<p>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.12%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.12+" /></a>
  <a href="https://textual.textualize.io/"><img src="https://img.shields.io/badge/UI-Textual%20TUI-907AA9?style=flat-square" alt="Textual TUI" /></a>
  <a href="https://github.com/yt-dlp/yt-dlp"><img src="https://img.shields.io/badge/Stream-yt--dlp-EA9A97?style=flat-square&logo=youtube&logoColor=232136" alt="yt-dlp" /></a>
  <a href="#cli"><img src="https://img.shields.io/badge/Audio-libmpv-3E8FB0?style=flat-square" alt="libmpv" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-9CCFD8?style=flat-square" alt="MIT License" /></a>
</p>

<img src="./docs/assets/eq-rose-pine.svg" alt="" width="100%" />

<p>
  <a href="#gallery">Gallery</a> &nbsp;·&nbsp;
  <a href="#three-steps-to-flow">3-Step Flow</a> &nbsp;·&nbsp;
  <a href="#why-muplayer">Why MuPlayer</a> &nbsp;·&nbsp;
  <a href="#install">Install</a> &nbsp;·&nbsp;
  <a href="#controls">Controls</a> &nbsp;·&nbsp;
  <a href="#cli">CLI</a> &nbsp;·&nbsp;
  <a href="#roadmap">Roadmap</a>
</p>

</div>

---

<a id="gallery"></a>

## Live TUI Gallery

Four real views captured directly from MuPlayer — showcasing built-in Textual themes, live YouTube search, queue playback, and instant settings switching.

<table>
  <tr>
    <td width="50%" align="center" valign="top">
      <img src="./docs/assets/tui-main-rose-pine.svg" alt="MuPlayer in Rosé Pine Moon theme" width="100%" />
      <br />
      <sub><strong>Rosé Pine Moon</strong> <em>(Default)</em> — Custom Playlists &amp; MiniPlayer</sub>
    </td>
    <td width="50%" align="center" valign="top">
      <img src="./docs/assets/tui-search-results.svg" alt="MuPlayer YouTube search in Nord theme" width="100%" />
      <br />
      <sub><strong>Nord</strong> — Instant YouTube Search &amp; 5-min Query Cache</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center" valign="top">
      <img src="./docs/assets/tui-tokyo-night.svg" alt="MuPlayer queue and playback in Tokyo Night theme" width="100%" />
      <br />
      <sub><strong>Tokyo Night</strong> — Keyboard-First Queue &amp; Playback</sub>
    </td>
    <td width="50%" align="center" valign="top">
      <img src="./docs/assets/tui-settings-modal.svg" alt="MuPlayer live settings modal" width="100%" />
      <br />
      <sub><strong>Live Settings Modal</strong> — Switch Themes, <code>EN</code>/<code>PT</code> Language &amp; Search Limit</sub>
    </td>
  </tr>
</table>

---

<a id="three-steps-to-flow"></a>

## Three Steps to Flow

<table>
  <tr>
    <td width="33%" valign="top">
      <h3>01. Search</h3>
      <p>Query YouTube straight from the TUI via <code>yt-dlp</code>. Results are disk-cached for <strong>5 minutes</strong> so repeat lookups feel instantaneous.</p>
    </td>
    <td width="33%" valign="top">
      <h3>02. Stream In-Memory</h3>
      <p>Audio streams directly through repo-managed <strong>libmpv</strong> using <strong>1-hour</strong> cached stream URLs — zero local audio files left on disk.</p>
    </td>
    <td width="33%" valign="top">
      <h3>03. Curate Locally</h3>
      <p>Build custom playlists and track listening history in a local <strong>SQLite</strong> database — fast, private, and completely yours.</p>
    </td>
  </tr>
</table>

---

<a id="why-muplayer"></a>

## Browser YouTube vs. MuPlayer

| Dimension | Browser YouTube | MuPlayer |
| :--- | :--- | :--- |
| **RAM & CPU** | Heavy browser tabs, video decoding, and JS bloat | Lightweight TUI with native audio-only streaming |
| **Focus & Distractions** | Recommendations, thumbnails, comments, and autoplay traps | Clean terminal interface built for deep work |
| **Audio Delivery** | Downloads full video streams in the background | Pure in-memory audio streaming via `yt-dlp` + `libmpv` |
| **Keyboard Control** | Fragmented shortcuts requiring tab focus | Global, consistent TUI keybindings for playback, volume, queue, and modals |
| **Local Library** | Tied to cloud accounts and browser sessions | Local SQLite playlists & play history stored under XDG data directories |
| **Engine & Diagnostics** | Silent buffering issues with no built-in diagnostics | Repo-managed `libmpv` & `qjs` assets with `muplayer doctor` environment checks |

---

<a id="install"></a>

## Quick Start

Install MuPlayer in a single command. The installer sets up `muplayer` and automatically provisions the minimal `libmpv` audio engine and `qjs` JavaScript runtime inside MuPlayer's local data directory.

**macOS & Linux**

```bash
curl -fsSL https://vinifreittas.github.io/MuPlayer/install.sh | sh
```

**Windows (PowerShell)**

```powershell
irm https://vinifreittas.github.io/MuPlayer/install.ps1 | iex
```

**Launch the TUI**

```bash
muplayer
```

> MuPlayer adapts cleanly to terminal windows of at least **80×24** characters and supports `EN` / `PT` localization out of the box.

---

<a id="controls"></a>

## Visual Control Deck

<table>
  <tr>
    <th width="50%" align="left">Playback &amp; Queue</th>
    <th width="50%" align="left">Navigation, Lists &amp; Modals</th>
  </tr>
  <tr>
    <td valign="top">
      <p><kbd>Space</kbd> &nbsp; Toggle Play / Pause</p>
      <p><kbd>Ctrl</kbd> + <kbd>↑</kbd> / <kbd>↓</kbd> &nbsp; Volume (+5% / −5%)</p>
      <p><kbd>Ctrl</kbd> + <kbd>←</kbd> / <kbd>→</kbd> &nbsp; Previous / Next track</p>
      <p><kbd>Ctrl</kbd> + <kbd>S</kbd> &nbsp; Toggle Shuffle mode</p>
      <p><kbd>Ctrl</kbd> + <kbd>R</kbd> &nbsp; Toggle Repeat mode</p>
      <p><kbd>Ctrl</kbd> + <kbd>U</kbd> &nbsp; Open Queue modal (jump, reorder, remove, clear)</p>
      <p><kbd>Ctrl</kbd> + <kbd>N</kbd> / <kbd>E</kbd> &nbsp; Play next / Add to queue</p>
    </td>
    <td valign="top">
      <p><kbd>Ctrl</kbd> + <kbd>F</kbd> &nbsp; Focus search bar</p>
      <p><kbd>Ctrl</kbd> + <kbd>H</kbd> &nbsp; Go to Home view</p>
      <p><kbd>Ctrl</kbd> + <kbd>A</kbd> &nbsp; Add highlighted or active song to playlist</p>
      <p><kbd>Delete</kbd> &nbsp; Remove highlighted song from playlist</p>
      <p><kbd>Tab</kbd> / <kbd>Shift</kbd> + <kbd>Tab</kbd> &nbsp; Move focus across panels</p>
      <p><kbd>F1</kbd> / <kbd>F2</kbd> &nbsp; Open Help / Settings modal</p>
      <p><kbd>Esc</kbd> &nbsp; Return from Search or close active modal</p>
    </td>
  </tr>
</table>

---

<a id="cli"></a>

## CLI Utility Belt

Listening and queue management live 100% inside the TUI. The CLI focuses strictly on diagnostics and maintenance:

| Command | Description |
| :--- | :--- |
| `muplayer` | Launch the interactive Textual TUI |
| `muplayer doctor` | Inspect `libmpv` audio engine, `qjs` JS runtime, and terminal capabilities |
| `muplayer log [index]` | Inspect recent JSON-lines session logs (latest by default, or by index) |
| `muplayer update` | Update MuPlayer and sync official `libmpv`/`qjs` assets atomically |
| `muplayer uninstall` | Remove the package along with local data, engines, and cache |
| `muplayer version` | Print the installed MuPlayer version |

<details>
<summary><strong>XDG Storage &amp; Cache Layout</strong></summary>

MuPlayer follows standard XDG directories via `platformdirs` (Linux paths shown; macOS and Windows use native equivalents):

| Directory | Contents |
| :--- | :--- |
| `~/.local/share/MuPlayer/` | `app_data.db` (SQLite playlists & history), `config.json`, `bin/`, `libs/` |
| `~/.cache/MuPlayer/` | Disk cache for search queries (5 min TTL) and extracted stream URLs (1h TTL) |
| `~/.local/state/MuPlayer/log/` | Rotating JSON-lines logs (`app-<timestamp>.log`, last 5 kept; override with `APP_LOG_BACKUPS`) |

</details>

<details>
<summary><strong>Development Setup</strong></summary>

Clone the repository and bootstrap the local environment with `uv`:

```bash
git clone https://github.com/vinifreittas/MuPlayer.git
cd MuPlayer

# macOS / Linux
./scripts/dev-setup.sh

# Windows (PowerShell)
./scripts/dev-setup.ps1
```

Common developer commands:

```bash
uv run muplayer                 # Run the TUI from source
uv run pytest                   # Run the test suite
uv run ruff check src/ tests/   # Lint the codebase
```

See [AGENTS.md](AGENTS.md) for the full Clean Architecture overview, repository map, and contributor conventions.

</details>

---

<a id="roadmap"></a>

## Roadmap

> **Coming next to MuPlayer:**
> - **Public YouTube Playlist URL Import** — import entire public playlists directly into your local library
> - **Favorites** — one-key bookmarking for quick access to your go-to tracks
> - **Discover View** — curated recommendations and quick-start listening mixes inside the TUI

---

<div align="center">

<img src="./docs/assets/eq-rose-pine.svg" alt="" width="100%" />

<p>
  <strong>Built for those who can't live without a terminal and good music.</strong>
</p>

<p>
  Released under the <a href="LICENSE">MIT License</a> &nbsp;·&nbsp;
  <a href="https://github.com/vinifreittas/MuPlayer">vinifreittas/MuPlayer</a>
</p>

</div>
