"""Dark, glassy visual theme shared by the full and mini players."""

from __future__ import annotations

import re

FONT_STACK = '"Segoe UI", "Noto Sans Khmer", "Khmer UI", sans-serif'
FONT_SCALE = 1.0


def set_font_scale(scale: float) -> None:
    global FONT_SCALE
    FONT_SCALE = max(0.8, min(2.0, float(scale)))


def font_px(size: float) -> str:
    return f"{max(8, int(round(size * FONT_SCALE)))}px"

BG = "#0B0B12"
PANEL = "#131320"
PANEL_SOFT = "#191927"
TEXT = "#F4F3FA"
MUTED = "#9494AC"
ACCENT = "#8B5CF6"
ACCENT_2 = "#EC4899"
ACCENT_SOFT = "#A98BFF"


def stylesheet(font_family: str | None = None) -> str:
    family = font_family or FONT_STACK
    sheet = f"""
    * {{
        font-family: {family};
        color: {TEXT};
        outline: none;
    }}

    QWidget {{ background: transparent; }}

    #Root, #MiniRoot {{
        background: {BG};
        border: 1px solid rgba(255,255,255,0.08);
    }}

    #TitleBar {{
        background: rgba(16,16,26,0.86);
        border-bottom: 1px solid rgba(255,255,255,0.055);
    }}

    #AppTitle {{
        font-size: 15px;
        font-weight: 700;
        letter-spacing: 0.4px;
    }}

    #AppTagline {{
        font-size: 10px;
        color: {MUTED};
    }}

    #Panel {{
        background: rgba(255,255,255,0.028);
        border: 1px solid rgba(255,255,255,0.055);
        border-radius: 16px;
    }}

    #PanelHeader {{
        font-size: 12px;
        font-weight: 700;
        letter-spacing: 1px;
        color: #C9C7DC;
        padding: 4px 2px 2px 2px;
    }}

    #SectionCaption {{
        font-size: 11px;
        color: {MUTED};
    }}

    QLineEdit#SearchBox {{
        background: rgba(255,255,255,0.045);
        border: 1px solid rgba(255,255,255,0.07);
        border-radius: 10px;
        padding: 8px 12px;
        font-size: 12px;
        selection-background-color: {ACCENT};
    }}
    QLineEdit#SearchBox:focus {{
        border: 1px solid {ACCENT};
        background: rgba(139,92,246,0.09);
    }}

    QComboBox#FontCombo {{
        background: rgba(255,255,255,0.05);
        border: 1px solid rgba(255,255,255,0.09);
        border-radius: 9px;
        padding: 4px 6px 4px 9px;
        font-size: 11px;
        min-width: 74px;
    }}
    QComboBox#FontCombo:hover {{
        background: rgba(255,255,255,0.10);
        border: 1px solid rgba(169,139,255,0.35);
    }}
    QComboBox#FontCombo::drop-down {{ border: none; width: 14px; }}
    QComboBox#FontCombo QAbstractItemView {{
        background: #1A1A28;
        border: 1px solid rgba(255,255,255,0.10);
        border-radius: 9px;
        padding: 4px;
        selection-background-color: rgba(139,92,246,0.40);
    }}

    QListWidget#TrackList, QListWidget#QueueList {{
        background: transparent;
        border: none;
        padding: 2px;
    }}
    QListWidget#TrackList::item, QListWidget#QueueList::item {{
        border-radius: 10px;
        padding: 6px;
        margin: 1px 0px;
    }}
    QListWidget#TrackList::item:selected, QListWidget#QueueList::item:selected {{
        background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 rgba(139,92,246,0.32), stop:1 rgba(236,72,153,0.22));
        border: 1px solid rgba(169,139,255,0.45);
    }}
    QListWidget#TrackList::item:hover:!selected, QListWidget#QueueList::item:hover:!selected {{
        background: rgba(255,255,255,0.055);
    }}

    QLabel#HeroTitle {{
        font-size: 24px;
        font-weight: 700;
    }}
    QLabel#HeroArtist {{
        font-size: 14px;
        color: #C6C4D8;
    }}
    QLabel#HeroAlbum {{
        font-size: 12px;
        color: {MUTED};
    }}
    QLabel#TimeLabel {{
        font-size: 11px;
        color: {MUTED};
        min-width: 44px;
    }}
    QLabel#StatusLabel {{
        font-size: 11px;
        color: {MUTED};
    }}
    QLabel#EmptyHint {{
        font-size: 12px;
        color: {MUTED};
        qproperty-alignment: AlignCenter;
    }}

    QToolButton, QPushButton {{
        background: transparent;
        border: none;
        border-radius: 9px;
        padding: 6px;
        color: #D9D7E8;
    }}
    QToolButton:hover, QPushButton:hover {{
        background: rgba(255,255,255,0.09);
        color: #FFFFFF;
    }}
    QToolButton:pressed, QPushButton:pressed {{
        background: rgba(255,255,255,0.14);
    }}
    QToolButton:checked {{
        background: qlineargradient(x1:0,y1:0,x2:1,y2:1,
                    stop:0 rgba(139,92,246,0.40), stop:1 rgba(236,72,153,0.30));
        color: #FFFFFF;
    }}

    QToolButton#PlayButton {{
        background: qlineargradient(x1:0,y1:0,x2:1,y2:1,
                    stop:0 {ACCENT}, stop:1 {ACCENT_2});
        border-radius: 26px;
        color: white;
    }}
    QToolButton#PlayButton:hover {{
        background: qlineargradient(x1:0,y1:0,x2:1,y2:1,
                    stop:0 #9B6DFF, stop:1 #F45FB0);
    }}

    QPushButton#PrimaryButton {{
        background: rgba(139,92,246,0.16);
        border: 1px solid rgba(169,139,255,0.35);
        border-radius: 9px;
        padding: 7px 12px;
        font-size: 11px;
        font-weight: 600;
    }}
    QPushButton#PrimaryButton:hover {{
        background: rgba(139,92,246,0.30);
    }}

    QToolButton#LangButton {{
        background: rgba(255,255,255,0.05);
        border: 1px solid rgba(255,255,255,0.09);
        border-radius: 9px;
        padding: 4px 8px;
        font-size: 11px;
        font-weight: 600;
    }}
    QToolButton#LangButton:hover {{
        background: rgba(255,255,255,0.12);
        border: 1px solid rgba(169,139,255,0.4);
    }}
    QToolButton#WindowButton:hover {{
        background: rgba(255,255,255,0.10);
    }}
    QToolButton#CloseButton:hover {{
        background: #E81123;
        color: white;
    }}

    QSlider#SeekSlider {{
        background: transparent;
        height: 22px;
    }}
    QSlider#SeekSlider::groove:horizontal {{
        height: 5px;
        border-radius: 3px;
        background: rgba(255,255,255,0.11);
    }}
    QSlider#SeekSlider::sub-page:horizontal {{
        height: 5px;
        border-radius: 3px;
        background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 {ACCENT}, stop:1 {ACCENT_2});
    }}
    QSlider#SeekSlider::handle:horizontal {{
        width: 14px;
        height: 14px;
        margin: -5px 0px;
        border-radius: 7px;
        background: #FFFFFF;
        border: 2px solid {ACCENT};
    }}

    QSlider#VolumeSlider {{
        background: transparent;
        height: 18px;
    }}
    QSlider#VolumeSlider::groove:horizontal {{
        height: 4px;
        border-radius: 2px;
        background: rgba(255,255,255,0.12);
    }}
    QSlider#VolumeSlider::sub-page:horizontal {{
        height: 4px;
        border-radius: 2px;
        background: {ACCENT_SOFT};
    }}
    QSlider#VolumeSlider::handle:horizontal {{
        width: 11px;
        height: 11px;
        margin: -4px 0px;
        border-radius: 6px;
        background: #F2EEFF;
    }}

    QProgressBar#LoadProgress {{
        background: rgba(255,255,255,0.09);
        border: none;
        border-radius: 3px;
        height: 5px;
        margin: 0px;
    }}
    QProgressBar#LoadProgress::chunk {{
        border-radius: 3px;
        background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 {ACCENT}, stop:1 {ACCENT_2});
    }}

    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 4px 0px 4px 0px;
    }}
    QScrollBar::handle:vertical {{
        background: rgba(255,255,255,0.16);
        border-radius: 4px;
        min-height: 30px;
    }}
    QScrollBar::handle:vertical:hover {{ background: rgba(255,255,255,0.28); }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}

    QMenu {{
        background: #1A1A28;
        border: 1px solid rgba(255,255,255,0.10);
        border-radius: 10px;
        padding: 5px;
    }}
    QMenu::item {{ padding: 7px 22px; border-radius: 6px; }}
    QMenu::item:selected {{ background: rgba(139,92,246,0.35); }}
    QMenu::separator {{ height: 1px; background: rgba(255,255,255,0.08); margin: 4px 8px; }}

    QToolTip {{
        background: #222232;
        color: {TEXT};
        border: 1px solid rgba(255,255,255,0.12);
        border-radius: 7px;
        padding: 5px 8px;
    }}
    """

    if FONT_SCALE != 1.0:
        sheet = re.sub(
            r"font-size:\s*(\d+(?:\.\d+)?)px",
            lambda match: "font-size: " + font_px(float(match.group(1))),
            sheet,
        )
    return sheet
