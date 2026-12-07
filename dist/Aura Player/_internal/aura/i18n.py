"""Bilingual (English / Khmer) string catalogue for Aura Player."""

from __future__ import annotations

LANGUAGES = ("en", "km")

_STRINGS: dict[str, dict[str, str]] = {
    "en": {
        "app_name": "Aura Player",
        "tagline": "Music & Video, beautifully simple",

        # title bar
        "mini_mode": "Mini player",
        "full_mode": "Full player",
        "always_top": "Always on top",
        "language": "Language",
        "font_size": "Font size",
        "font_default": "Default",
        "font_large": "Large",
        "font_extra": "Extra",
        "collapse_all": "Collapse all groups",
        "expand_all": "Expand all groups",
        "minimize": "Minimize",
        "maximize": "Maximize",
        "close": "Close",

        # side panels / headers
        "library": "My Library",
        "now_playing": "Now Playing",
        "up_next": "Up Next",
        "queue_hint": "Right-click a track to queue it",
        "search_placeholder": "Search title, artist, album…",
        "add_files": "Add files",
        "add_folder": "Add folder",
        "clear_list": "Clear playlist",
        "clear_queue": "Clear queue",
        "tracks_count": "{n} tracks",
        "no_tracks": "Your library is empty.\nDrag & drop files, folders, ZIP or RAR here.",
        "folder_group": "Folder",
        "archive_group": "Archive",
        "loose_group": "Location",
        "play_group": "Play group",
        "queue_group": "Add group to queue",
        "collapse_group": "Collapse group",
        "expand_group": "Expand group",

        # track / context menu
        "play_now": "Play now",
        "play_next": "Play next",
        "add_to_queue": "Add to queue",
        "remove_from_list": "Remove from list",
        "open_location": "Open file location",
        "unknown_title": "Unknown title",
        "unknown_artist": "Unknown artist",
        "unknown_album": "Unknown album",
        "various_artists": "Various Artists",

        # transport
        "play": "Play",
        "pause": "Pause",
        "previous": "Previous",
        "next": "Next",
        "stop": "Stop",
        "mute": "Mute",
        "unmute": "Unmute",
        "volume": "Volume",
        "repeat_off": "Repeat off",
        "repeat_all": "Repeat all",
        "repeat_one": "Repeat one",
        "shuffle": "Shuffle",

        # drag overlay
        "drop_title": "Drop to add to playlist",
        "drop_subtitle": "Audio · Video · Folder · ZIP · RAR",
        "drop_unsupported": "Only supported media files will be added",

        # notifications
        "added_files": "Added {n} track(s) · skipped {m}",
        "no_supported": "No supported media files found",
        "archive_error": "Could not open archive: {name}",
        "empty_search": "No matching tracks",

        # tray
        "tray_show": "Show Aura Player",
        "tray_hide": "Hide Aura Player",
        "tray_quit": "Quit",
        "confirm_exit_title": "Exit Aura Player?",
        "confirm_exit_text": "Music is still playing. Do you want to exit anyway?",

        # misc
        "video_mode": "Video",
        "audio_mode": "Audio",
        "loading": "Loading…",
        "loading_progress": "{done}/{total} · {percent}%",
        "error_playback": "This file could not be played",
    },
    "km": {
        "app_name": "Aura Player",
        "tagline": "តន្ត្រី និងវីដេអូ ងាយៗ និងស្រស់ស្អាត",

        # title bar
        "mini_mode": "អ្នកលេងតូច",
        "full_mode": "អ្នកលេងពេញ",
        "always_top": "នៅលើគេជានិច្ច",
        "language": "ភាសា",
        "font_size": "ទំហំអក្សរ",
        "font_default": "ធម្មតា",
        "font_large": "ធំ",
        "font_extra": "ធំជាង",
        "collapse_all": "បត់គ្រប់ក្រុម",
        "expand_all": "ពង្រីកគ្រប់ក្រុម",
        "minimize": "បង្រួម",
        "maximize": "ពង្រីក",
        "close": "បិទ",

        # side panels / headers
        "library": "បណ្ណាល័យរបស់ខ្ញុំ",
        "now_playing": "កំពុងលេង",
        "up_next": "បទបន្ទាប់",
        "queue_hint": "ចុចកណ្ដុរស្ដាំលើបទ ដើម្បីដាក់ក្នុងជួរ",
        "search_placeholder": "ស្វែងរកចំណងជើង អ្នកច្រៀង អាល់ប៊ុម…",
        "add_files": "បន្ថែមឯកសារ",
        "add_folder": "បន្ថែមថត",
        "clear_list": "សម្អាតបញ្ជីបទ",
        "clear_queue": "សម្អាតជួរ",
        "tracks_count": "{n} បទ",
        "no_tracks": "បណ្ណាល័យនៅទំនេរ។\nទម្លាក់ឯកសារ ថត ZIP ឬ RAR មកទីនេះ។",
        "folder_group": "ថត",
        "archive_group": "ឯកសារ Zip",
        "loose_group": "ទីតាំង",
        "play_group": "លេងក្រុមនេះ",
        "queue_group": "ដាក់ក្រុមនេះក្នុងជួរ",
        "collapse_group": "បត់ក្រុមនេះ",
        "expand_group": "ពង្រីកក្រុមនេះ",

        # track / context menu
        "play_now": "លេងឥឡូវ",
        "play_next": "លេងបន្ទាប់",
        "add_to_queue": "ដាក់ក្នុងជួរ",
        "remove_from_list": "ដកចេញពីបញ្ជី",
        "open_location": "បើកទីតាំងឯកសារ",
        "unknown_title": "ចំណងជើងមិនស្គាល់",
        "unknown_artist": "អ្នកច្រៀងមិនស្គាល់",
        "unknown_album": "អាល់ប៊ុមមិនស្គាល់",
        "various_artists": "អ្នកច្រៀងច្រើន",

        # transport
        "play": "លេង",
        "pause": "ផ្អាក",
        "previous": "បទមុន",
        "next": "បទបន្ទាប់",
        "stop": "ឈប់",
        "mute": "បិទសំឡេង",
        "unmute": "បើកសំឡេង",
        "volume": "កម្រិតសំឡេង",
        "repeat_off": "មិនលើកឡើងវិញ",
        "repeat_all": "លើកឡើងវិញទាំងអស់",
        "repeat_one": "លើកឡើងវិញមួយបទ",
        "shuffle": "លាយបទ",

        # drag overlay
        "drop_title": "ទម្លាក់ ដើម្បីបន្ថែមទៅបញ្ជីបទ",
        "drop_subtitle": "សំឡេង · វីដេអូ · ថត · ZIP · RAR",
        "drop_unsupported": "មានតែឯកសារដែលគាំទ្រប៉ុណ្ណោះដែលនឹងត្រូវបន្ថែម",

        # notifications
        "added_files": "បានបន្ថែម {n} បទ · រំលង {m}",
        "no_supported": "រកមិនឃើញឯកសារដែលគាំទ្រ",
        "archive_error": "មិនអាចបើកឯកសារ៖ {name}",
        "empty_search": "រកមិនឃើញបទដែលត្រូវគ្នា",

        # tray
        "tray_show": "បង្ហាញ Aura Player",
        "tray_hide": "លាក់ Aura Player",
        "tray_quit": "ចាកចេញ",
        "confirm_exit_title": "ចាកចេញពី Aura Player?",
        "confirm_exit_text": "តន្ត្រីកំពុងលេងនៅឡើយ។ តើអ្នកចង់ចាកចេញមែនទេ?",

        # misc
        "video_mode": "វីដេអូ",
        "audio_mode": "សំឡេង",
        "loading": "កំពុងផ្ទុក…",
        "loading_progress": "កំពុងផ្ទុក {done}/{total} · {percent}%",
        "error_playback": "មិនអាចលេងឯកសារនេះបានទេ",
    },
}


class Translator:
    """Small translator with Qt-free API so it can be used anywhere."""

    def __init__(self, language: str = "en") -> None:
        self.language = language if language in LANGUAGES else "en"

    def set_language(self, language: str) -> None:
        self.language = language if language in LANGUAGES else "en"

    def toggle(self) -> str:
        self.language = "km" if self.language == "en" else "en"
        return self.language

    def tr(self, key: str, **kwargs: object) -> str:
        table = _STRINGS.get(self.language, _STRINGS["en"])
        text = table.get(key, _STRINGS["en"].get(key, key))
        if kwargs:
            try:
                text = text.format(**kwargs)
            except (KeyError, ValueError):
                pass
        return text

    @property
    def is_khmer(self) -> bool:
        return self.language == "km"
