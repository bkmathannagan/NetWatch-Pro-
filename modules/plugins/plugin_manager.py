import os
import sys
import importlib.util
from loguru import logger
from modules.plugins.base import BasePlugin

class PluginManager:
    def __init__(self, db_manager, plugins_dir="plugins"):
        self.db = db_manager
        self.plugins_dir = plugins_dir
        self.loaded_plugins = []
        
        # Ensure plugins directory exists
        os.makedirs(self.plugins_dir, exist_ok=True)
        
        # Write an empty __init__.py inside plugins folder to allow package resolution
        init_file = os.path.join(self.plugins_dir, "__init__.py")
        if not os.path.exists(init_file):
            with open(init_file, "w") as f:
                f.write("# NetWatch Pro plugins folder\n")
                
        self.load_all_plugins()

    def load_all_plugins(self):
        self.loaded_plugins.clear()
        logger.info("Scanning for external plugins...")
        
        if not os.path.exists(self.plugins_dir):
            return
            
        for file in os.listdir(self.plugins_dir):
            if file.endswith(".py") and file != "__init__.py":
                file_path = os.path.join(self.plugins_dir, file)
                plugin_name = file[:-3] # remove .py extension
                
                try:
                    # Dynamically load the python module
                    spec = importlib.util.spec_from_file_location(plugin_name, file_path)
                    module = importlib.util.module_from_spec(spec)
                    # Add to sys.modules to prevent double imports issues
                    sys.modules[plugin_name] = module
                    spec.loader.exec_module(module)
                    
                    # Search for any class that extends BasePlugin
                    found_plugin_class = False
                    for attr_name in dir(module):
                        attr = getattr(module, attr_name)
                        if isinstance(attr, type) and issubclass(attr, BasePlugin) and attr is not BasePlugin:
                            # Instantiate plugin
                            instance = attr(self.db)
                            self.loaded_plugins.append(instance)
                            logger.info(f"Successfully loaded plugin: {instance.get_name()} ({file})")
                            found_plugin_class = True
                            break
                            
                    if not found_plugin_class:
                        logger.warning(f"No valid BasePlugin subclass found in {file}")
                except Exception as e:
                    logger.error(f"Failed to dynamically import plugin {file}: {e}")
                    
        logger.info(f"Plugin scan complete. Total loaded: {len(self.loaded_plugins)}")
        return self.loaded_plugins
