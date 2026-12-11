# 🤖 AGENTS.md — Developer & Agent Guidelines for MuPlayer

This document provides architectural context, repository navigation, core contracts, and development commands to quickly situate developers and AI agents working on the **MuPlayer** repository.

---

## 📌 1. Project Overview & Product Vision

**MuPlayer** is a lightweight, efficient terminal-based audio player (TUI) streaming YouTube audio. It is designed specifically for developers and terminal power users who want a clean, fast, distraction-free listening experience without keeping a web browser open.

### Core Product Scope & Principles

* **Primary Scope:** Pure YouTube streaming via `yt-dlp` (search and stream URL extraction). Public playlist URL import is a planned feature and is **not implemented yet** (`yt-dlp` runs with `noplaylist`).
* **CLI vs TUI Boundary:** The CLI (Typer) is strictly for diagnostics and package maintenance (`doctor`, `log`, `update`, `uninstall`, `version`). The listening, queueing, and media playback UX is 100% contained inside the Textual TUI.
* **Local Library Scope:** SQLite persistence (Tortoise ORM) for user custom playlists and play history. (There is no favorites feature yet.)
* **Caching & Memory Policy:** Fast disk cache (`~/.cache/MuPlayer/`) for search queries (5 min TTL) and stream URLs (1h TTL). Audio is streamed in-memory via `libmpv` without downloading local audio files.

### Tech Stack

* **Language:** Python >= 3.12 (managed via `uv`)
* **TUI Interface:** [Textual](https://textualize.io) (CSS-styled, reactive widgets, views, modals, built-in themes)
* **CLI Framework:** [Typer](https://typer.tiangolo.com) + [Rich](https://rich.readthedocs.io)
* **Audio Engine:** Repo-managed `libmpv` (`python-mpv`)
* **Streaming & Search:** `yt-dlp` (uses repo-managed `qjs` / QuickJS runtime)
* **Database & Cache:** `SQLite` via `Tortoise ORM` & `Aerich` migrations | `diskcache` for response caching
* **Tooling:** `ruff` (linter/formatter; rule sets `F E W I UP B SIM N RUF`, line length 120), `pre-commit`, `pytest` / `pytest-asyncio` / `pytest-cov` (testing), `deadcode`. Versioning via `hatch-vcs` (git tags).

### Standard XDG Directory Structure (`platformdirs`; Linux paths shown, macOS/Windows use native equivalents)

* **Data (DB, Config, Binaries, Libs):** `~/.local/share/MuPlayer/` (`app_data.db`, `config.json`, `bin/`, `libs/`)
* **Cache:** `~/.cache/MuPlayer/`
* **Logs:** `~/.local/state/MuPlayer/log/` (`app-<timestamp>.log`, JSON lines, last 5 kept — override with `APP_LOG_BACKUPS`)

---

## 🏗️ 2. Clean Architecture & System Data Flow

MuPlayer strictly follows **Layered Clean Architecture**:

```text
src/muplayer/
├── domain/           # Pure entities (Song, Playlist, AppConfig) & state (QueueState). No external dependencies.
├── application/      # Use case orchestrators (Playback, Search, Library, Config), Ports & Composition Root.
├── infrastructure/   # Adapters (Audio, Search, Database, System, Config, i18n, Logging).
└── interface/        # Presentation layer: CLI commands and Textual TUI (App, mixins, views, modals, widgets).
```

### ⚠️ The Golden Dependency Rule

```text
domain  ←  application  ←  infrastructure
                         ←  interface
```

* **Domain (`domain/`)**: Pure core models & state. CANNOT import from any other layer.
* **Application (`application/`)**: Orchestrates use cases & defines abstract ports. Imports ONLY from `domain`.
* **Infrastructure (`infrastructure/`)**: Concrete engine adapters. Imports from `domain` and `application`.
* **Interface (`interface/`)**: Presentation layer (TUI/CLI). Imports from `domain`, `application`, and `infrastructure` (via composition root).

### Data & Execution Flow Pattern

`User Input (TUI / CLI)` ➔ `Controller Mixin / Command` ➔ `Application Service` ➔ `Infrastructure Port` ➔ `Adapter Engine (MPV, yt-dlp, Tortoise)` ➔ `Reactive State` ➔ `Textual UI View`

---

## 🗺️ 3. Repository Directory Map

```text
src/muplayer/
├── main.py                          # Composition Root: Typer CLI, pre-flight checks, DI & TUI launcher
├── domain/                          # Pure business entities (no external dependencies)
│   ├── config.py                    # AppConfig Pydantic model (language, theme, volume, search_limit)
│   ├── models.py                    # Song, Playlist Pydantic models with validation
│   └── state.py                     # QueueState (tracks, index, active song, shuffle, repeat)
├── application/                     # Application orchestrators & use cases
│   ├── config_service.py            # Configuration & user preferences service
│   ├── library_service.py           # Playlists and play history service
│   ├── playback_service.py          # Playback & queue control logic with URL cache
│   ├── search_service.py            # Search orchestration service with query cache
│   └── ports/                       # Abstract protocols (AudioPort, ConfigPort, MediaPort, SearchPort, StoragePort)
├── infrastructure/                  # Infrastructure adapters
│   ├── mpv_player.py                # MPVPlayerAdapter (AudioPort implementation via python-mpv)
│   ├── database/                    # Tortoise ORM SQLite database adapter
│   │   ├── config.py                # Tortoise ORM configuration dict (Aerich support)
│   │   ├── manager.py               # TortoiseStorageAdapter async CRUD implementation
│   │   ├── tables.py                # ORM models (SongTable, PlaylistTable, PlaylistSongTable, HistoryTable)
│   │   └── migrations/              # Aerich migrations (models/: init, history schema update)
│   ├── system/                      # OS adapters & environment helpers
│   │   ├── environment_detector.py  # Audio engine, JS runtime, and terminal detector
│   │   ├── package_uninstaller.py   # `uv tool` removal + data/engine/cache cleanup
│   │   ├── package_updater.py       # Git/uv auto-updater
│   │   └── paths.py                 # Centralized XDG paths via platformdirs
│   ├── config_manager.py            # JSON-based ConfigPort implementation (ConfigManager)
│   ├── i18n.py                      # Multilingual localization support (t(), set_locale - en/pt)
│   ├── logging.py                   # Centralized logger setup (rotating file handler)
│   └── youtube.py                   # YouTubeMediaProvider (yt-dlp wrapper for search & audio extraction)
└── interface/                       # Presentation layer
    ├── cli/                         # Typer CLI framework
    │   └── commands/                # Subcommands: doctor, log, update, uninstall, version
    └── tui/                         # Textual TUI interface
        ├── app.py                   # MuPlayer main Textual App class & layout composition
        ├── helpers.py               # Time & formatting utilities
        ├── style.tcss               # Global application CSS stylesheet
        ├── mixins/                  # Controller mixins (NavigationMixin, PlaybackMixin, SearchMixin, base)
        ├── modals/                  # Modals & popup dialogs
        │   ├── configurations/      # Settings modal (search limit, language, theme)
        │   ├── confirm_modal/       # Generic confirmation dialog (delete playlist)
        │   ├── select_playlist/     # Add-to-playlist picker modal
        │   └── terminal_too_small/  # Responsive screen blocker for small windows (< 80x24)
        ├── views/                   # Main view panels (switched via ContentSwitcher)
        │   ├── home_view/           # Static welcome screen
        │   ├── discover_view/       # "Coming soon" placeholder
        │   └── search_view/         # YouTube search results view
        └── widgets/                 # Reusable UI components
            ├── header/              # Top application header widget
            ├── miniplayer/          # Bottom playback bar with progress slider & volume
            ├── sidebar/             # Left navigation & playlist list sidebar
            ├── song_item/           # Individual track row widget
            └── song_list/           # Scrollable track listing widget
```

### Key Navigation Links & Core Files

* **Composition Root / Entry point:** [main.py](src/muplayer/main.py)
* **Domain Models:** [models.py](src/muplayer/domain/models.py) | [state.py](src/muplayer/domain/state.py) | [config.py](src/muplayer/domain/config.py)
* **Application Services:** [playback_service.py](src/muplayer/application/playback_service.py) | [library_service.py](src/muplayer/application/library_service.py) | [search_service.py](src/muplayer/application/search_service.py) | [config_service.py](src/muplayer/application/config_service.py)
* **Adapters:** [mpv_player.py](src/muplayer/infrastructure/mpv_player.py) | [manager.py](src/muplayer/infrastructure/database/manager.py) | [youtube.py](src/muplayer/infrastructure/youtube.py) | [config_manager.py](src/muplayer/infrastructure/config_manager.py)
* **TUI App & Layout:** [app.py](src/muplayer/interface/tui/app.py) | [style.tcss](src/muplayer/interface/tui/style.tcss)

---

## ⌨️ 4. Default TUI Keybindings

| Keybinding | Action | Description |
| :--- | :--- | :--- |
| `space` | `toggle_play` | Toggle Play / Pause |
| `ctrl+up` | `volume_up` | Increase volume (+5%) |
| `ctrl+down` | `volume_down` | Decrease volume (-5%) |
| `ctrl+right` | `next_track` | Skip to next track in queue |
| `ctrl+left` | `prev_track` | Return to previous track or track start |
| `ctrl+s` | `toggle_shuffle` | Toggle Shuffle mode |
| `ctrl+r` | `toggle_repeat` | Toggle Repeat mode |
| `ctrl+a` | `add_to_playlist` | Add highlighted list song or active song to a playlist |
| `ctrl+f` | `focus_search` | Focus header search input |
| `ctrl+h` | `go_home` | Switch to Home view |
| `f1` | `show_help` | Open Help modal |
| `f2` | `open_settings` | Open Settings modal |
| `delete` | `remove_highlighted_song` | Remove highlighted track from playlist (`SongList`) |
| `escape` | `back_from_search` / `dismiss` | Return from Search to Dashboard, or close open modal |

---

## ⚙️ 5. Subsystems Overview

1. **Composition Root (`main.py`)**: Entry point defining the Typer CLI app. Validates system environment (audio engines, interactive terminal TTY/color capabilities, JavaScript runtime for `yt-dlp`), wires dependency injection, boots the Textual TUI app, and guarantees safe asynchronous resource teardown in `finally`.
2. **Audio Subsystem (`infrastructure/mpv_player.py`)**: `MPVPlayerAdapter` implements `AudioPort` directly via `python-mpv` using the repo-managed `libmpv` library in `get_libs_dir()`. Streams audio URLs in-memory without downloading media files.
3. **YouTube Media Subsystem (`infrastructure/youtube`)**: `YouTubeMediaProvider` implements `SearchPort` and `MediaPort` using `yt-dlp` and the repo-managed `qjs` (QuickJS) runtime in `get_bin_dir()`. Audio URL extraction uses a fast path without JS runtime first and automatically falls back to `qjs` when needed. Results are cached by `SearchService` (5 min TTL) and `PlaybackService` (1h TTL).
4. **Database & Persistence (`infrastructure/database`)**: `TortoiseStorageAdapter` manages async `Tortoise ORM` SQLite schema initialization and CRUD for songs (`SongTable`), custom playlists (`PlaylistTable`), track order (`PlaylistSongTable`), and listening history (`HistoryTable`) in `app_data.db`.
5. **Configuration Subsystem (`infrastructure/config_manager.py`, `application/config_service.py`)**: Manages `config.json` via Pydantic `AppConfig`. Synchronizes volume, active Textual theme (default `rose-pine-moon`), search limit (1–50, default 15), and runtime UI language (`en`, `pt`) via `set_locale()`.
6. **TUI Application (`interface/tui`)**: `MuPlayer` inherits from `PlaybackMixin`, `SearchMixin`, and `NavigationMixin`. Composed of views (`HomeView`, `DiscoverView` placeholder, `SearchView`), modals (`Configurations`, `SelectPlaylistModal`, `ConfirmModal`, `TerminalTooSmallScreen`), and widgets (`Header`, `MiniPlayer`, `Sidebar`, `SongList`, `SongItem`). Enforces minimum terminal size (80x24).
7. **System & Environment (`infrastructure/system`)**: Resolves repo-managed `libmpv` (`get_libs_dir()`) and `qjs` (`get_bin_dir()`), checks interactive TTY/ANSI terminal capabilities, resolves XDG paths via `platformdirs`, and performs package + official asset updates (atomic HTTPS downloads) and uninstalls via `uv`. Onboarding installation is handled externally by `scripts/install.sh` and `scripts/install.ps1` (published to GitHub Pages; they fetch minimal `libmpv`/`qjs` assets from GitHub Releases into `bin/` and `libs/`). Contributors use `scripts/dev-setup.sh` / `dev-setup.ps1`.

---

## 🛠️ 6. Development & Validation Commands

All commands MUST be executed using `uv`:

```bash
# Install dependencies

uv sync

# Run application (TUI)

uv run muplayer

# Run CLI subcommands

uv run muplayer doctor
uv run muplayer log
uv run muplayer update
uv run muplayer uninstall
uv run muplayer version

# Run linter and auto-fix code style

uv run ruff check --fix src/ tests/

# Format code

uv run ruff format src/ tests/

# Run test suite

uv run pytest

# Detect dead code

uv run deadcode src/

# Run all pre-commit hooks (ruff, uv-lock, hygiene)

uv run pre-commit run --all-files
```

---

## 📍 7. Quick Extension Guide

* **Add CLI Command:** Create `src/muplayer/interface/cli/commands/new_cmd.py` (a `typer.Typer()` named `app`) and register it in `register_commands()` in `src/muplayer/interface/cli/commands/__init__.py`.
* **Add TUI View:** Create `src/muplayer/interface/tui/views/new_view/` (`new_view.py` and `new_view.tcss`) and export it in `src/muplayer/interface/tui/views/__init__.py`.
* **Add TUI Modal:** Create `src/muplayer/interface/tui/modals/new_modal/` (`new_modal.py` and `new_modal.tcss`) and export it in `src/muplayer/interface/tui/modals/__init__.py`.
* **Add TUI Widget:** Create `src/muplayer/interface/tui/widgets/new_widget/` (`new_widget.py` and `new_widget.tcss`) and export it in `src/muplayer/interface/tui/widgets/__init__.py`.
* **Add TUI Mixin / Keybinding:** Add logic in `src/muplayer/interface/tui/mixins/` and bind the shortcut in `MuPlayer.BINDINGS` (`src/muplayer/interface/tui/app.py`).
* **Add Application Service / Port:** Define port protocol in `src/muplayer/application/ports/` and implement the use case service in `src/muplayer/application/`.
* **Add Infrastructure Module:** Create `src/muplayer/infrastructure/new_module/` with an `__init__.py` exporting public symbols.

---

## 🔄 8. Workflow & Project Skills

* Work follows **GitHub Flow**: branch from `main`, open a PR, and keep `uv run ruff check`, `uv run ruff format --check` and `uv run pytest` green (pre-commit enforces ruff).
* Design specs and implementation plans live in `docs/superpowers/specs/` and `docs/superpowers/plans/`.
* Project skill: `.agents/skills/textual-tui-guidelines/SKILL.md` — CSS, modal and emoji-width pitfalls for Textual widgets.
* Other top-level folders: `scripts/` (end-user installers `install.sh`/`install.ps1`, contributor `dev-setup.*`), `.github/workflows/` (`pages.yml` publishes installers, `release-assets.yml` builds minimal `libmpv`/`qjs`), `tests/` (pytest suite).
* New user-facing behavior must update `README.md`; architectural changes must update this file.
