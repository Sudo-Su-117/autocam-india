import sys
from PyQt6.QtWidgets import QApplication
from ui.main_window import AutoCAMMainWindow

def main():
    # 1. Enable High-DPI scaling rules for clean typography on 4K shop-floor monitors
    # (standard on modern laptops)
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    
    # 2. Boot main application
    window = AutoCAMMainWindow()
    window.show()
    
    # 3. Handle shutdown safely
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
