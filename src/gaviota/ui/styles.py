"""Calm, minimalist, modern dark stylesheet for Gaviota."""

APP_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #14161A;
    color: #E8ECF2;
    font-family: "Inter", "Segoe UI", "Ubuntu", "Cantarell", sans-serif;
    font-size: 13px;
}

/* Top bar */
QFrame#TopBar {
    background-color: #181B20;
    border-bottom: 1px solid #242933;
}

QLabel#AppTitle {
    font-size: 16px;
    font-weight: 600;
    letter-spacing: 0.4px;
    color: #F2F5FA;
    background: transparent;
}

QLabel#AppSubtitle {
    font-size: 11px;
    color: #7E8796;
    background: transparent;
}

/* Segmented Mode Switcher */
QFrame#ModeSwitcher {
    background-color: #121418;
    border: 1px solid #262B35;
    border-radius: 10px;
}

QPushButton[role="mode-tab"] {
    background-color: transparent;
    color: #9AA3B2;
    border: none;
    border-radius: 8px;
    padding: 7px 18px;
    font-weight: 500;
}

QPushButton[role="mode-tab"]:hover {
    color: #E8ECF2;
    background-color: #1D2129;
}

QPushButton[role="mode-tab"]:checked {
    background-color: #272D38;
    color: #F4F7FC;
    font-weight: 600;
}

/* Sidebar */
QFrame#Sidebar {
    background-color: #181B20;
    border-left: 1px solid #242933;
}

QScrollArea {
    border: none;
    background: transparent;
}

QScrollBar:vertical {
    background: transparent;
    width: 6px;
    margin: 4px 0;
}

QScrollBar::handle:vertical {
    background: #2D3340;
    border-radius: 3px;
    min-height: 28px;
}

QScrollBar::handle:vertical:hover {
    background: #3D4556;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

/* Section Labels */
QLabel[role="section"] {
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.9px;
    color: #7E8796;
    text-transform: uppercase;
    background: transparent;
}

QLabel[role="hint"] {
    font-size: 12px;
    color: #8C95A6;
    background: transparent;
}

QLabel[role="value"] {
    font-size: 12px;
    color: #B7C0CE;
    font-weight: 500;
    background: transparent;
}

/* Cards */
QFrame[role="card"] {
    background-color: #1E2229;
    border: 1px solid #272C36;
    border-radius: 12px;
}

/* Preset buttons */
QPushButton[role="preset"] {
    background-color: #1E2229;
    color: #B8C1CF;
    border: 1px solid #282E38;
    border-radius: 9px;
    padding: 8px 12px;
    text-align: left;
    font-weight: 500;
}

QPushButton[role="preset"]:hover {
    background-color: #242933;
    border-color: #353D4B;
    color: #F0F4F9;
}

QPushButton[role="preset"]:checked {
    background-color: #232F3E;
    border: 1px solid #6FA8DC;
    color: #F2F7FC;
    font-weight: 600;
}

/* Buttons */
QPushButton[role="primary"] {
    background-color: #6FA8DC;
    color: #0F1318;
    border: none;
    border-radius: 10px;
    padding: 10px 16px;
    font-weight: 600;
    font-size: 13px;
}

QPushButton[role="primary"]:hover {
    background-color: #82B6E4;
}

QPushButton[role="primary"]:pressed {
    background-color: #5E98CE;
}

QPushButton[role="primary"]:disabled {
    background-color: #272D37;
    color: #666F7E;
}

QPushButton[role="secondary"] {
    background-color: #22262E;
    color: #D7DEE8;
    border: 1px solid #2E3440;
    border-radius: 9px;
    padding: 8px 14px;
    font-weight: 500;
}

QPushButton[role="secondary"]:hover {
    background-color: #2A2F3A;
    border-color: #3C4454;
}

QPushButton[role="secondary"]:checked {
    background-color: #263344;
    border-color: #6FA8DC;
    color: #F0F5FA;
}

QPushButton[role="secondary"]:disabled {
    background-color: #1A1D23;
    color: #5B6370;
    border-color: #232730;
}

QPushButton[role="ghost"] {
    background-color: transparent;
    color: #9AA3B2;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 6px 10px;
}

QPushButton[role="ghost"]:hover {
    background-color: #22262E;
    color: #E8ECF2;
}

/* Sliders */
QSlider::groove:horizontal {
    height: 4px;
    background: #2A2F3A;
    border-radius: 2px;
}

QSlider::sub-page:horizontal {
    background: #6FA8DC;
    border-radius: 2px;
}

QSlider::handle:horizontal {
    background: #E8ECF2;
    border: 2px solid #6FA8DC;
    width: 14px;
    height: 14px;
    margin: -6px 0;
    border-radius: 8px;
}

QSlider::handle:horizontal:hover {
    background: #FFFFFF;
}

/* ComboBox */
QComboBox {
    background-color: #1E2229;
    color: #E8ECF2;
    border: 1px solid #2B313C;
    border-radius: 8px;
    padding: 7px 12px;
}

QComboBox:hover {
    border-color: #3B4352;
}

QComboBox::drop-down {
    border: none;
    width: 24px;
}

QComboBox QAbstractItemView {
    background-color: #1E2229;
    color: #E8ECF2;
    border: 1px solid #303744;
    selection-background-color: #283546;
    selection-color: #F4F7FC;
    outline: none;
    padding: 4px;
}

/* CheckBox */
QCheckBox {
    spacing: 8px;
    color: #CFD6E2;
    background: transparent;
}

QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 5px;
    border: 1px solid #394150;
    background-color: #1B1E24;
}

QCheckBox::indicator:checked {
    background-color: #6FA8DC;
    border-color: #6FA8DC;
}

/* ProgressBar */
QProgressBar {
    background-color: #22262E;
    border: none;
    border-radius: 4px;
    height: 6px;
    text-align: center;
}

QProgressBar::chunk {
    background-color: #6FA8DC;
    border-radius: 4px;
}

/* Status Pill */
QFrame#CanvasPill {
    background-color: rgba(24, 27, 32, 220);
    border: 1px solid #2A303B;
    border-radius: 16px;
}

QLabel#StatusText {
    color: #9AA3B2;
    font-size: 12px;
    background: transparent;
}
"""
