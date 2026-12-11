from PySide6.QtWidgets import QWidget

class BasePlugin:
    def __init__(self, db_manager):
        """
        Base constructor for plugins. 
        Passes the active db_manager instance for database queries.
        """
        self.db = db_manager

    def get_name(self) -> str:
        """
        Returns the human-readable name of the plugin.
        Should be overridden by subclasses.
        """
        return "Base Plugin"

    def get_description(self) -> str:
        """
        Returns a short description of what this plugin does.
        Should be overridden by subclasses.
        """
        return "Template plugin description"

    def get_widget(self, parent=None) -> QWidget:
        """
        Returns a PySide6 QWidget representing the plugin interface canvas.
        Should be overridden by subclasses.
        """
        return None
