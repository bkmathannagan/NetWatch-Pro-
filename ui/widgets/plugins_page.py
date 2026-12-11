from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, QListWidget, QStackedWidget
)
from PySide6.QtCore import Qt, Slot
from loguru import logger

from modules.plugins.plugin_manager import PluginManager

class PluginsPage(QWidget):
    def __init__(self, db_manager, main_window):
        super().__init__(main_window)
        self.db = db_manager
        self.main_win = main_window
        self.plugin_mgr = PluginManager(self.db)
        
        self.setup_ui()
        self.load_plugins()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)
        
        # --- TITLE BLOCK ---
        header_layout = QHBoxLayout()
        title_widget = QWidget(self)
        title_layout = QVBoxLayout(title_widget)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(2)
        
        self.title_lbl = QLabel("Extensions & Plugins Manager", title_widget)
        self.title_lbl.setObjectName("titleLabel")
        
        self.subtitle_lbl = QLabel("Load and execute external network tools and custom administration plugins dynamically.", title_widget)
        self.subtitle_lbl.setObjectName("subtitleLabel")
        
        title_layout.addWidget(self.title_lbl)
        title_layout.addWidget(self.subtitle_lbl)
        header_layout.addWidget(title_widget)
        
        header_layout.addStretch()
        
        # Reload Button
        self.reload_btn = QPushButton("🔄 Reload Plugins List", self)
        self.reload_btn.clicked.connect(self.reload_plugins)
        header_layout.addWidget(self.reload_btn)
        
        layout.addLayout(header_layout)
        
        # --- BODY: MASTER DETAIL SPLIT ---
        body_layout = QHBoxLayout()
        body_layout.setSpacing(15)
        
        # Left Master: Plugins List
        list_card = QFrame(self)
        list_card.setObjectName("cardFrame")
        list_layout = QVBoxLayout(list_card)
        list_layout.setContentsMargins(10, 10, 10, 10)
        
        list_layout.addWidget(QLabel("Available Plugins:", list_card))
        
        self.plugins_list_widget = QListWidget(list_card)
        self.plugins_list_widget.currentRowChanged.connect(self.on_plugin_selected)
        list_layout.addWidget(self.plugins_list_widget)
        
        body_layout.addWidget(list_card, 3) # stretch 3
        
        # Right Detail: Loaded Plugin Canvas
        self.canvas_card = QFrame(self)
        self.canvas_card.setObjectName("cardFrame")
        self.canvas_layout = QVBoxLayout(self.canvas_card)
        self.canvas_layout.setContentsMargins(15, 15, 15, 15)
        
        self.no_plugin_lbl = QLabel(
            "Select an extension from the list on the left to activate it inside this workspace canvas.", 
            self.canvas_card
        )
        self.no_plugin_lbl.setAlignment(Qt.AlignCenter)
        self.no_plugin_lbl.setStyleSheet("color: #888888; font-size: 13px;")
        self.canvas_layout.addWidget(self.no_plugin_lbl)
        
        body_layout.addWidget(self.canvas_card, 7) # stretch 7
        
        layout.addLayout(body_layout)

    def load_plugins(self):
        self.plugins_list_widget.clear()
        
        # Scan and retrieve plugins
        plugins = self.plugin_mgr.loaded_plugins
        for p in plugins:
            self.plugins_list_widget.addItem(p.get_name())
            
        if not plugins:
            self.plugins_list_widget.addItem("No plugins found")
            self.plugins_list_widget.setEnabled(False)
        else:
            self.plugins_list_widget.setEnabled(True)

    @Slot()
    def reload_plugins(self):
        self.plugin_mgr.load_all_plugins()
        # Reset detail canvas
        self.clear_canvas()
        self.canvas_layout.addWidget(self.no_plugin_lbl)
        
        self.load_plugins()

    @Slot(int)
    def on_plugin_selected(self, index):
        if index < 0 or index >= len(self.plugin_mgr.loaded_plugins):
            return
            
        plugin = self.plugin_mgr.loaded_plugins[index]
        self.clear_canvas()
        
        try:
            widget = plugin.get_widget(self.canvas_card)
            if widget:
                self.canvas_layout.addWidget(widget)
                logger.info(f"Loaded GUI widget for plugin: {plugin.get_name()}")
            else:
                lbl = QLabel(
                    f"<h3>{plugin.get_name()}</h3><br>"
                    f"<p>{plugin.get_description()}</p><br>"
                    "<i>Note: This plugin does not provide an interactive GUI canvas.</i>",
                    self.canvas_card
                )
                lbl.setAlignment(Qt.AlignCenter)
                self.canvas_layout.addWidget(lbl)
        except Exception as e:
            logger.error(f"Error loading widget for plugin {plugin.get_name()}: {e}")
            err_lbl = QLabel(f"Failed to load plugin: {e}", self.canvas_card)
            err_lbl.setStyleSheet("color: #F44336; font-weight: bold;")
            self.canvas_layout.addWidget(err_lbl)

    def clear_canvas(self):
        # Remove all widgets from right side detail canvas
        while self.canvas_layout.count():
            item = self.canvas_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
