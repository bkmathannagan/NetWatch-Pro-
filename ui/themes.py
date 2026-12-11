def get_stylesheet(theme="dark"):
    """
    Returns the compiled QSS stylesheet for the application.
    Supports "dark" and "light" themes.
    """
    if theme == "dark":
        colors = {
            "bg": "#121212",
            "sidebar_bg": "#1E1E1E",
            "card_bg": "#242424",
            "input_bg": "#2D2D2D",
            "primary": "#00C853",      # Neon Green
            "accent": "#00B0FF",       # Neon Blue
            "warning": "#FFC107",      # Warning Yellow
            "danger": "#F44336",       # Danger Red
            "text": "#FFFFFF",
            "text_muted": "#B0B0B0",
            "border": "#3A3A3A",
            "border_input": "#555555",
            "placeholder": "#888888",
            "scrollbar_track": "#1E1E1E",
            "scrollbar_thumb": "#3D3D3D",
            "sidebar_hover": "#2A2A2A"
        }
    else:
        colors = {
            "bg": "#F5F6F8",
            "sidebar_bg": "#EAECEF",
            "card_bg": "#FFFFFF",
            "input_bg": "#FFFFFF",
            "primary": "#00C853",      # Bright Green
            "accent": "#007BFF",       # Ocean Blue
            "warning": "#FF9800",      # Warning Orange
            "danger": "#D32F2F",       # Fire Red
            "text": "#212529",
            "text_muted": "#6C757D",
            "border": "#DEE2E6",
            "border_input": "#CCCCCC",
            "placeholder": "#888888",
            "scrollbar_track": "#F1F1F1",
            "scrollbar_thumb": "#C1C1C1",
            "sidebar_hover": "#D8DBE0"
        }

    return f"""
    /* Global Styles */
    QWidget {{
        background-color: {colors["bg"]};
        color: {colors["text"]};
        font-family: "Segoe UI", "Arial", sans-serif;
        font-size: 13px;
    }}

    QLabel {{
        background-color: transparent;
    }}
    
    QLabel#titleLabel {{
        font-size: 18px;
        font-weight: bold;
        color: {colors["text"]};
    }}
    
    QLabel#subtitleLabel {{
        color: {colors["text_muted"]};
        font-size: 12px;
    }}

    /* Main Window & Layouts */
    QMainWindow {{
        background-color: {colors["bg"]};
    }}

    /* Sidebar Styles */
    QFrame#sidebarFrame {{
        background-color: {colors["sidebar_bg"]};
        border-right: 1px solid {colors["border"]};
    }}

    QListWidget#sidebarMenu {{
        background-color: transparent;
        border: none;
        outline: none;
    }}

    QListWidget#sidebarMenu::item {{
        background-color: transparent;
        color: {colors["text"]};
        padding: 10px 15px;
        margin: 4px 8px;
        border-radius: 6px;
    }}

    QListWidget#sidebarMenu::item:hover {{
        background-color: {colors["sidebar_hover"]};
    }}

    QListWidget#sidebarMenu::item:selected {{
        background-color: {colors["primary"]};
        color: #FFFFFF;
        font-weight: bold;
    }}

    /* Card Panels */
    QFrame#cardFrame, QFrame#dashboardCard {{
        background-color: {colors["card_bg"]};
        border: 1px solid {colors["border"]};
        border-radius: 8px;
    }}

    QFrame#alertCard {{
        background-color: {colors["card_bg"]};
        border: 1px solid {colors["danger"]}33; /* transparent danger border */
        border-radius: 8px;
    }}

    /* Inputs & Form Fields */
    QLineEdit, QTextEdit, QComboBox {{
        background-color: {colors["input_bg"]};
        border: 1px solid {colors["border_input"]};
        border-radius: 4px;
        padding: 6px 12px;
        color: {colors["text"]};
        placeholder-text-color: {colors["placeholder"]};
    }}

    QLineEdit:focus, QTextEdit:focus, QComboBox:focus {{
        border: 1px solid {colors["accent"]};
    }}

    /* Push Buttons */
    QPushButton {{
        background-color: {colors["accent"]};
        color: #FFFFFF;
        border: none;
        border-radius: 4px;
        padding: 8px 16px;
        font-weight: bold;
    }}

    QPushButton:hover {{
        background-color: {colors["accent"]}EE;
    }}

    QPushButton:pressed {{
        background-color: {colors["accent"]}CC;
    }}

    QPushButton#primaryButton {{
        background-color: {colors["primary"]};
    }}

    QPushButton#primaryButton:hover {{
        background-color: #00B248;
    }}

    QPushButton#dangerButton {{
        background-color: {colors["danger"]};
    }}

    QPushButton#dangerButton:hover {{
        background-color: #E53935;
    }}

    /* Tables */
    QTableWidget, QTreeView {{
        background-color: {colors["card_bg"]};
        border: 1px solid {colors["border"]};
        border-radius: 6px;
        gridline-color: {colors["border"]}55;
    }}

    QHeaderView::section {{
        background-color: {colors["sidebar_bg"]};
        color: {colors["text"]};
        padding: 8px;
        border: none;
        border-bottom: 2px solid {colors["border"]};
        font-weight: bold;
    }}

    QTableWidget::item {{
        padding: 8px;
    }}

    QTableWidget::item:selected {{
        background-color: {colors["accent"]}33;
        color: {colors["text"]};
    }}

    /* Scrollbars */
    QScrollBar:vertical {{
        background-color: {colors["scrollbar_track"]};
        width: 10px;
        margin: 0px;
    }}

    QScrollBar::handle:vertical {{
        background-color: {colors["scrollbar_thumb"]};
        min-height: 20px;
        border-radius: 5px;
    }}

    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}

    QScrollBar:horizontal {{
        background-color: {colors["scrollbar_track"]};
        height: 10px;
        margin: 0px;
    }}

    QScrollBar::handle:horizontal {{
        background-color: {colors["scrollbar_thumb"]};
        min-width: 20px;
        border-radius: 5px;
    }}

    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0px;
    }}

    /* Progress Bars */
    QProgressBar {{
        background-color: {colors["input_bg"]};
        border: 1px solid {colors["border"]};
        border-radius: 10px;
        text-align: center;
        color: {colors["text"]};
        font-weight: bold;
    }}

    QProgressBar::chunk {{
        background-color: {colors["primary"]};
        border-radius: 9px;
    }}

    /* Tab Widgets */
    QTabWidget::pane {{
        border: 1px solid {colors["border"]};
        background-color: {colors["card_bg"]};
        border-radius: 6px;
    }}

    QTabBar::tab {{
        background-color: {colors["sidebar_bg"]};
        color: {colors["text_muted"]};
        border: 1px solid {colors["border"]};
        border-bottom: none;
        border-top-left-radius: 4px;
        border-top-right-radius: 4px;
        padding: 8px 16px;
        margin-right: 2px;
    }}

    QTabBar::tab:hover {{
        background-color: {colors["sidebar_hover"]};
    }}

    QTabBar::tab:selected {{
        background-color: {colors["card_bg"]};
        color: {colors["primary"]};
        border-bottom: 2px solid {colors["primary"]};
        font-weight: bold;
    }}
    """
