# 🎵 MuPlayer

**MuPlayer** is a lightweight and efficient terminal-based audio player (TUI), turning YouTube into your personal streaming service. It is designed for developers and command-line enthusiasts who want to listen to music and podcasts without browser distractions or excessive memory usage.

It uses `yt-dlp` for search and stream URL extraction, `mpv` or `vlc` for continuous audio playback, the `Textual` framework for its rich TUI, and `SQLite` (via Tortoise ORM) for local library and playlist management.

---

## ✨ Main Features and Qualities

* **Lightweight and Fast:** Minimal CPU and RAM usage (without browser overhead).
* **Direct Streaming:** Instant audio playback streamed entirely in memory, with no prior download required.
* **Modern TUI:** Responsive interface built with Textual, media keyboard shortcuts, built-in themes (e.g., Rosé Pine Moon, Nord), and MiniPlayer.
* **Complete Local Library:** Management of custom playlists, saved/favorite tracks, and playback history through SQLite.
* **Fast Import:** Import public YouTube playlists directly from a link/URL.
* **Smart Diagnostics and Fallback:** Automatic dependency detection at startup and dynamic switching between audio engines (`mpv` and `vlc`).

---

## Quick start

A few options to get `muplayer` installed on your machine:

```bash
# curl
curl -fsSL https://vinifreittas.github.io/MuPlayer/install.sh | sh

# powershell
irm https://vinifreittas.github.io/MuPlayer/install.ps1 | iex
```

- Visit https://llama.app and follow the instructions
- Run with Docker - see our [Docker documentation](docs/docker.md)
- Build from source by cloning this repository - check out [our build guide](docs/build.md)

Once installed:

```sh
# Starts the player's main TUI.
muplayer

# Displays a complete system diagnosis (terminal, audio engines, JS runtime, and XDG directories).
muplayer doctor

# Displays saved system logs (`-d`/`--debug` includes debug records, `<index>` selects older logs).
muplayer log [index]

# Checks for and installs the latest MuPlayer version from the repository.
muplayer update

# Displays the current application version.
muplayer version
```

---

## ⌨️ Keyboard Controls

| Keybinding | Action | Description |
| :--- | :--- | :--- |
| `space` | Play / Pause | Toggle playback |
| `ctrl+up` / `ctrl+down` | Volume | Increase / Decrease volume (+/- 5%) |
| `ctrl+right` / `ctrl+left` | Navigation | Next track / Previous track |
| `s` | Shuffle | Toggle shuffle mode |
| `r` | Repeat | Toggle repeat mode |
| `a` | Add to Playlist | Open modal to add current track to a playlist |
| `esc` | Close / Dismiss | Close open modal or dialog |

---

## 📁 Storage and Configuration (XDG Standard)

MuPlayer data is stored in standard operating system directories managed by `platformdirs`:

* **Database and Configuration:** `~/.local/share/MuPlayer/` (`app_data.db`, `config.json`)
* **Search and URL Cache:** `~/.cache/MuPlayer/` (5-minute search cache and 1-hour stream URL cache)
* **System Logs:** `~/.local/state/MuPlayer/logs/`

---

## 🛠️ Technologies Used

* **[Textual](https://textualize.io):** Terminal user interface (TUI) framework.
* **[yt-dlp](https://github.com/yt-dlp/yt-dlp):** YouTube audio stream search and extraction.
* **[mpv](https://mpv.io) / [VLC](https://www.videolan.org):** High-fidelity audio playback engines.
* **[Tortoise ORM](https://tortoise.github.io) & [SQLite](https://www.sqlite.org):** Asynchronous persistence for the local library and playlists.
* **[Typer](https://typer.tiangolo.com) & [Rich](https://rich.readthedocs.io):** Command-line interface (CLI) framework and report formatting.

---

## 👨‍💻 Development

Clone the repository and run the setup script (`uv sync`, `pre-commit`, and local `libmpv`/`qjs`):

```bash
git clone https://github.com/vinifreittas/MuPlayer.git
cd MuPlayer
./scripts/dev-setup.sh   # Windows (PowerShell): .\scripts\dev-setup.ps1
```

Run from source with `uv run muplayer` or run tests with `uv run pytest`. See [AGENTS.md](AGENTS.md) for architecture and full development commands.
