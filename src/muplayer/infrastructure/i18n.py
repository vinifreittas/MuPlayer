"""
Lightweight i18n module for MuPlayer. (DT-25)

Design decisions:
- Two supported locales: "en" (English, default) and "pt" (Portuguese).
- Strings are stored as plain dicts — no external dependency needed.
- Access pattern: `t("key")` returns the translated string for the active locale.
- `set_locale(language_code)` updates the active locale at runtime.
"""

from functools import lru_cache
from typing import Any

_TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": {
        # Playback
        "no_active_song": "No song is currently selected.",
        "playback_engine_error": "Failed to start playback in the audio engine.",
        "playback_missing_url": "Invalid or missing song URL.",
        "no_track_playing": "No track playing",
        "queue_ended": "End of queue.",
        # Playlist
        "no_playlist_selected": "No playlist selected.",
        "playlist_name_empty": "Playlist name cannot be empty.",
        "playlist_invalid_name": "Invalid playlist name.",
        "playlist_already_exists": "Playlist '{playlist}' already exists.",
        "playlist_created": "Playlist '{playlist}' created successfully.",
        "playlist_create_failed": "Failed to create playlist '{playlist}'.",
        "playlist_deleted": "Playlist '{playlist}' deleted successfully.",
        "playlist_delete_failed": "Playlist '{playlist}' not found or failed to delete.",
        "song_added_to_playlist": "'{title}' added to '{playlist}'.",
        "song_already_in_playlist": "This track is already in '{playlist}'.",
        "song_add_failed": "Failed to add song to '{playlist}'.",
        "song_removed_from_playlist": "Song removed from '{playlist}'.",
        "song_remove_failed": "Failed to remove song at index {index} from '{playlist}'.",
        # Search
        "search_no_results": "No results found for '{query}'.",
        "search_empty_state": "No results found.",
        "search_network_error": "Network error while searching for '{query}'. Check your connection.",
        # Header Widget
        "search_placeholder": "🔍 Search for songs, artists, podcasts...",
        "settings_btn": "⚙️ Settings",
        # Sidebar Widget
        "sidebar_menu": "MENU",
        "sidebar_home": "🏠 Home",
        "sidebar_discover": "🔍 Discover",
        "sidebar_history": "⏳ History",
        "sidebar_library": "LIBRARY",
        "sidebar_playlists": "PLAYLISTS",
        "coming_soon": "Coming soon! 🚀",
        # Home View
        "home_welcome_title": "Welcome to MuPlayer 🎵",
        "home_welcome_subtitle": "Your lightweight terminal music player",
        # SongList Widget
        "songs_title": "Songs",
        "play_all_btn": "▶ Play All",
        "delete_playlist_btn": "🗑 Delete",
        # ConfirmModal
        "confirm_delete_playlist_title": "Delete Playlist",
        "confirm_delete_playlist_msg": "Are you sure you want to delete '{name}'?",
        "confirm_btn_delete": "Delete",
        # Configurations Screen
        "config_title": "Application Settings",
        "config_search_limit": "Max Search Results:",
        "config_language": "Language / Idioma:",
        "config_theme": "Theme:",
        "config_check_updates": "Check for updates on startup:",
        "config_close": "Close",
        # SelectPlaylistModal
        "modal_add_title": "🎵 Add to Playlist",
        "modal_existing_playlists": "Select an existing playlist:",
        "modal_no_playlists": "No playlists yet. Create one below.",
        "modal_create_new": "Or create a new playlist:",
        "modal_new_placeholder": "New playlist name...",
        "modal_btn_add": "Add",
        "modal_btn_cancel": "Cancel",
        # TerminalTooSmallScreen
        "terminal_too_small_title": "⚠  Terminal Too Small ",
        "terminal_too_small_current": "Current size: {width}x{height}",
        "terminal_too_small_required": "Minimum required: {min_width}x{min_height}",
        "terminal_too_small_hint": "\nPlease enlarge your terminal window.",
        # HelpModal
        "help_modal_title": "⌨ Keyboard Shortcuts",
        "help_section_playback": "Playback",
        "help_section_navigation": "Navigation",
        "help_section_lists": "Lists & Playlists",
        "help_section_modals": "Modals",
        "help_key_play_pause": "Play / Pause",
        "help_key_volume": "Volume +5% / -5%",
        "help_key_prev_next": "Previous / Next track",
        "help_key_shuffle": "Toggle Shuffle",
        "help_key_repeat": "Toggle Repeat",
        "help_key_open_queue": "Open Playback Queue",
        "help_key_tab": "Move focus between panels",
        "help_key_search": "Focus search bar",
        "help_key_home": "Go to Home",
        "help_key_settings": "Open Settings",
        "help_key_help": "Open this Help",
        "help_key_back_search": "Return from Search to Dashboard",
        "help_key_list_nav": "Navigate list / Select item",
        "help_key_add_playlist": "Add selected or playing track",
        "help_key_play_next": "Play highlighted song next",
        "help_key_add_queue": "Add highlighted song to queue",
        "help_key_remove_song": "Remove highlighted song from playlist",
        "help_key_close_modal": "Close open modal",
        "help_btn_close": "Close",
        # Queue
        "queue_title": "Playback Queue",
        "queue_empty": "The playback queue is empty.",
        "queue_clear_btn": "Clear Upcoming",
        "queue_close_btn": "Close",
        "queue_move_up": "Up",
        "queue_move_down": "Down",
        "queue_remove": "Remove",
        "queue_added_next": "Playing next: '{title}'",
        "queue_added_end": "Added to queue: '{title}'",
        "queue_cleared": "Upcoming queue cleared.",
        "queue_no_song_selected": "Select a song first.",
        "binding_queue": "Queue",
        "binding_play_next": "Play Next",
        "binding_add_to_queue": "Add Queue",
        # General
        "update_outside_venv": (
            "Warning: You are not running inside a virtual environment.\n"
            "It is strongly recommended to run updates inside a venv."
        ),
        "update_available_notification": "New update available ({latest}). Run 'muplayer update' to update.",
    },
    "pt": {
        # Playback
        "no_active_song": "Nenhuma música selecionada.",
        "playback_engine_error": "Falha ao iniciar reprodução no engine de áudio.",
        "playback_missing_url": "URL da música inválida ou ausente.",
        "no_track_playing": "Nenhuma música tocando",
        "queue_ended": "Fim da fila.",
        # Playlist
        "no_playlist_selected": "Nenhuma playlist selecionada.",
        "playlist_name_empty": "Nome da playlist não pode ser vazio.",
        "playlist_invalid_name": "Nome de playlist inválido.",
        "playlist_already_exists": "Playlist '{playlist}' já existe.",
        "playlist_created": "Playlist '{playlist}' criada com sucesso.",
        "playlist_create_failed": "Falha ao criar playlist '{playlist}'.",
        "playlist_deleted": "Playlist '{playlist}' removida com sucesso.",
        "playlist_delete_failed": "Playlist '{playlist}' não encontrada ou falha ao remover.",
        "song_added_to_playlist": "'{title}' adicionada a '{playlist}'.",
        "song_already_in_playlist": "Esta faixa já está em '{playlist}'.",
        "song_add_failed": "Falha ao adicionar música a '{playlist}'.",
        "song_removed_from_playlist": "Música removida da playlist '{playlist}'.",
        "song_remove_failed": "Falha ao remover música no índice {index} da playlist '{playlist}'.",
        # Search
        "search_no_results": "Nenhum resultado encontrado para '{query}'.",
        "search_empty_state": "Nenhum resultado encontrado.",
        "search_network_error": "Erro de rede ao buscar '{query}'. Verifique sua conexão.",
        # Header Widget
        "search_placeholder": "🔍 Buscar músicas, artistas, podcasts...",
        "settings_btn": "⚙️ Configurações",
        # Sidebar Widget
        "sidebar_menu": "MENU",
        "sidebar_home": "🏠 Início",
        "sidebar_discover": "🔍 Descobrir",
        "sidebar_history": "⏳ Histórico",
        "sidebar_library": "BIBLIOTECA",
        "sidebar_playlists": "PLAYLISTS",
        "coming_soon": "Em breve! 🚀",
        # Home View
        "home_welcome_title": "Bem-vindo ao MuPlayer 🎵",
        "home_welcome_subtitle": "Seu player de música leve para o terminal",
        # SongList Widget
        "songs_title": "Músicas",
        "play_all_btn": "▶ Tocar Todas",
        "delete_playlist_btn": "🗑 Deletar",
        # ConfirmModal
        "confirm_delete_playlist_title": "Deletar Playlist",
        "confirm_delete_playlist_msg": "Tem certeza que deseja deletar '{name}'?",
        "confirm_btn_delete": "Deletar",
        # Configurations Screen
        "config_title": "Configurações do Aplicativo",
        "config_search_limit": "Limite de Busca:",
        "config_language": "Idioma / Language:",
        "config_theme": "Tema:",
        "config_check_updates": "Verificar atualizações ao iniciar:",
        "config_close": "Fechar",
        # SelectPlaylistModal
        "modal_add_title": "🎵 Adicionar à Playlist",
        "modal_existing_playlists": "Selecione uma playlist existente:",
        "modal_no_playlists": "Nenhuma playlist. Crie uma abaixo.",
        "modal_create_new": "Ou crie uma nova playlist:",
        "modal_new_placeholder": "Nome da nova playlist...",
        "modal_btn_add": "Adicionar",
        "modal_btn_cancel": "Cancelar",
        # TerminalTooSmallScreen
        "terminal_too_small_title": "⚠  Terminal Muito Pequeno ",
        "terminal_too_small_current": "Tamanho atual: {width}x{height}",
        "terminal_too_small_required": "Mínimo necessário: {min_width}x{min_height}",
        "terminal_too_small_hint": "\nPor favor, aumente a janela do terminal.",
        # HelpModal
        "help_modal_title": "⌨ Atalhos de Teclado",
        "help_section_playback": "Reprodução",
        "help_section_navigation": "Navegação",
        "help_section_lists": "Listas e Playlists",
        "help_section_modals": "Modais",
        "help_key_play_pause": "Tocar / Pausar",
        "help_key_volume": "Volume +5% / -5%",
        "help_key_prev_next": "Faixa anterior / Próxima",
        "help_key_shuffle": "Alternar Aleatório (Shuffle)",
        "help_key_repeat": "Alternar Repetir (Repeat)",
        "help_key_open_queue": "Abrir Fila de Reprodução",
        "help_key_tab": "Alternar foco entre painéis",
        "help_key_search": "Focar barra de busca",
        "help_key_home": "Ir para Início",
        "help_key_settings": "Abrir Configurações",
        "help_key_help": "Abrir esta Ajuda",
        "help_key_back_search": "Voltar da Busca ao Dashboard",
        "help_key_list_nav": "Navegar na lista / Selecionar item",
        "help_key_add_playlist": "Adicionar faixa selecionada/tocando",
        "help_key_play_next": "Tocar música destacada em seguida",
        "help_key_add_queue": "Adicionar música destacada à fila",
        "help_key_remove_song": "Remover música destacada da playlist",
        "help_key_close_modal": "Fechar modal aberto",
        "help_btn_close": "Fechar",
        # Queue
        "queue_title": "Fila de Reprodução",
        "queue_empty": "A fila de reprodução está vazia.",
        "queue_clear_btn": "Limpar Próximas",
        "queue_close_btn": "Fechar",
        "queue_move_up": "Subir",
        "queue_move_down": "Descer",
        "queue_remove": "Remover",
        "queue_added_next": "Tocar em seguida: '{title}'",
        "queue_added_end": "Adicionada à fila: '{title}'",
        "queue_cleared": "Próximas faixas da fila limpas.",
        "queue_no_song_selected": "Selecione uma música primeiro.",
        "binding_queue": "Fila",
        "binding_play_next": "Tocar Seg.",
        "binding_add_to_queue": "Add Fila",
        # General
        "update_outside_venv": (
            "Atenção: Você não está dentro de um ambiente virtual (venv).\n"
            "É altamente recomendado executar atualizações dentro de um venv."
        ),
        "update_available_notification": "Nova atualização disponível ({latest}). Execute 'muplayer update' para atualizar.",
    },
}

_active_locale: str = "en"


@lru_cache(maxsize=512)
def _get_raw_translation(key: str, locale: str) -> str:
    strings = _TRANSLATIONS.get(locale, _TRANSLATIONS["en"])
    return strings.get(key) or _TRANSLATIONS["en"].get(key) or key


def set_locale(language_code: str) -> None:
    """
    Set the active translation locale. Falls back to 'en' for unsupported codes.
    """
    global _active_locale
    _active_locale = language_code if language_code in _TRANSLATIONS else "en"


def t(key: str, **kwargs: Any) -> str:
    """
    Return the translated string for the given key in the active locale.

    - Falls back to English if the key is missing in the active locale.
    - Falls back to the raw key string if missing in both.
    - Supports str.format_map for named placeholders, e.g. t("song_added", title="X", playlist="Y").
    - Accepts any value type for interpolation (int, float, str, etc.).
    """
    raw = _get_raw_translation(key, _active_locale)
    if kwargs:
        try:
            return raw.format_map(kwargs)
        except KeyError:
            return raw
    return raw
