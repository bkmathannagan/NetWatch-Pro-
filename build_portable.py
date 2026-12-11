import os
import sys
import subprocess
from loguru import logger

def build_executable():
    logger.info("Initializing NetWatch Pro PyInstaller Compiler...")
    
    # Check if pyinstaller is installed
    try:
        import PyInstaller
        logger.info("PyInstaller check passed.")
    except ImportError:
        logger.error("PyInstaller is not installed in the current Python environment.")
        print("\nPlease run: pip install pyinstaller")
        return False
        
    # Standard PyInstaller build command
    # --onedir creates a folder containing the executable and all DLLs (portable folder)
    # --windowed tells Windows to hide the console window
    cmd = [
        "pyinstaller",
        "--noconfirm",
        "--onedir",
        "--windowed",
        "--name=NetWatchPro",
        # Include database and config directories in compilation
        "--add-data=config;config",
        "--add-data=database;database",
        "app.py"
    ]
    
    logger.info(f"Running command: {' '.join(cmd)}")
    
    try:
        res = subprocess.run(cmd, check=True)
        if res.returncode == 0:
            logger.info("=========================================")
            logger.info("Compilation completed successfully!")
            logger.info("Portable folder available at: ./dist/NetWatchPro/")
            logger.info("=========================================")
            return True
    except subprocess.CalledProcessError as e:
        logger.error(f"PyInstaller build failed: {e}")
        
    return False

if __name__ == '__main__':
    build_executable()
