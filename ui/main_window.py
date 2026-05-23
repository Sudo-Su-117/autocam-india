import os
from PyQt6.QtWidgets import (QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, 
                             QPushButton, QLabel, QFileDialog, QComboBox, 
                             QTabWidget, QTextEdit, QListWidget, QListWidgetItem,
                             QDoubleSpinBox, QGroupBox, QMessageBox, QFrame)
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QFont, QIcon, QColor

from core.config_manager import ConfigManager
from core.dxf_parser import DXFParser
from core.geometry_cleaner import GeometryCleaner
from core.feature_recognizer import FeatureRecognizer
from core.machining_planner import MachiningPlanner
from core.toolpath_generator import ToolpathGenerator
from core.gcode_generator import GCodeGenerator
from core.validator import GCodeValidator
from simulator.parser import GCodeSimulatorParser

from ui.viewer import CADViewerWidget
from ui.simulator_view import GCodeSimulatorWidget

class AutoCAMMainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AutoCAM India — From Drawing to G-Code / ड्रॉइंग से जी-कोड")
        self.setMinimumSize(1200, 750)
        
        # Load configuration manager
        self.config_mgr = ConfigManager()
        
        self.selected_file = None
        self.parsed_geometry = None
        self.cleaned_profile = None
        self.generated_gcode = ""
        
        self._setup_style()
        self._init_ui()

    def _setup_style(self):
        """Applies a premium, high-contrast, modern dark-accented industrial stylesheet."""
        self.setStyleSheet("""
            QMainWindow {
                background-color: #f8f9fa;
            }
            QWidget {
                font-family: 'Segoe UI', Arial, sans-serif;
                font-size: 13px;
                color: #2c3e50;
            }
            QLabel {
                font-weight: 500;
            }
            QGroupBox {
                font-weight: bold;
                border: 1px solid #dcdde1;
                border-radius: 6px;
                margin-top: 12px;
                padding-top: 12px;
                background-color: #ffffff;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 8px;
                padding: 0 4px;
                color: #34495e;
            }
            QPushButton {
                background-color: #34495e;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 8px 16px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #2c3e50;
            }
            QPushButton:pressed {
                background-color: #1a252f;
            }
            QPushButton:disabled {
                background-color: #bdc3c7;
                color: #7f8c8d;
            }
            QComboBox, QDoubleSpinBox {
                border: 1px solid #ccc;
                border-radius: 4px;
                padding: 4px 8px;
                background-color: white;
                min-height: 25px;
            }
            QComboBox:focus, QDoubleSpinBox:focus {
                border-color: #3498db;
            }
            QTabWidget::pane {
                border: 1px solid #dcdde1;
                background-color: white;
                border-radius: 6px;
            }
            QTabBar::tab {
                background: #f1f2f6;
                border: 1px solid #dcdde1;
                padding: 8px 16px;
                font-weight: bold;
            }
            QTabBar::tab:selected {
                background: white;
                border-bottom-color: white;
            }
            QTextEdit {
                border: 1px solid #dcdde1;
                border-radius: 6px;
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 13px;
                background-color: #2f3640;
                color: #f5f6fa;
            }
            QListWidget {
                border: 1px solid #dcdde1;
                border-radius: 6px;
                background-color: white;
            }
        """)

    def _init_ui(self):
        # Master Layout
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(15, 15, 15, 15)
        main_layout.setSpacing(15)

        # ==========================================
        # 1. LEFT PANEL: STEP-BY-STEP WIZARD (300px)
        # ==========================================
        left_panel = QFrame()
        left_panel.setFixedWidth(300)
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(10)

        # Title Banner
        app_title = QLabel("AutoCAM India 🇮🇳")
        app_title.setStyleSheet("font-size: 20px; font-weight: bold; color: #2c3e50;")
        app_subtitle = QLabel("CNC turning automation / लेथ ऑटोमेशन")
        app_subtitle.setStyleSheet("font-size: 11px; color: #7f8c8d; font-style: italic;")
        left_layout.addWidget(app_title)
        left_layout.addWidget(app_subtitle)

        # Step 1: Upload DXF
        grp_step1 = QGroupBox("Step 1: Upload Drawing / ड्रॉइंग अपलोड")
        s1_layout = QVBoxLayout(grp_step1)
        self.lbl_filename = QLabel("No file selected / फ़ाइल चुनें")
        self.lbl_filename.setStyleSheet("color: #7f8c8d; font-size: 11px;")
        self.lbl_filename.setWordWrap(True)
        self.btn_browse = QPushButton("📁 Browse DXF / फ़ाइल ढूंढें")
        self.btn_browse.setStyleSheet("background-color: #3498db;")
        self.btn_browse.clicked.connect(self._on_browse_file)
        s1_layout.addWidget(self.btn_browse)
        s1_layout.addWidget(self.lbl_filename)
        left_layout.addWidget(grp_step1)

        # Step 2: Material & Parameters
        grp_step2 = QGroupBox("Step 2: Setup / सेटअप")
        s2_layout = QVBoxLayout(grp_step2)
        
        s2_layout.addWidget(QLabel("Material / कच्चा माल:"))
        self.combo_material = QComboBox()
        self.combo_material.addItems(list(self.config_mgr.materials.keys()))
        s2_layout.addWidget(self.combo_material)

        s2_layout.addWidget(QLabel("Machine Model / मशीन:"))
        self.combo_machine = QComboBox()
        self.combo_machine.addItems(list(self.config_mgr.machines.keys()))
        s2_layout.addWidget(self.combo_machine)

        # Stock parameter inputs
        s2_layout.addWidget(QLabel("Stock Diameter / स्टॉक व्यास (Ø mm):"))
        self.spin_stock_dia = QDoubleSpinBox()
        self.spin_stock_dia.setRange(5.0, 200.0)
        self.spin_stock_dia.setValue(50.0)
        s2_layout.addWidget(self.spin_stock_dia)

        s2_layout.addWidget(QLabel("Stock Length / स्टॉक लंबाई (L mm):"))
        self.spin_stock_len = QDoubleSpinBox()
        self.spin_stock_len.setRange(10.0, 500.0)
        self.spin_stock_len.setValue(100.0)
        s2_layout.addWidget(self.spin_stock_len)
        
        left_layout.addWidget(grp_step2)

        # Steps 3-5 Action Group
        grp_actions = QGroupBox("Actions / कार्यवाही")
        act_layout = QVBoxLayout(grp_actions)
        
        self.btn_generate = QPushButton("⚡ GENERATE G-CODE\nजी-कोड बनाएं")
        self.btn_generate.setStyleSheet("""
            background-color: #27ae60;
            font-size: 15px;
            padding: 12px;
            border-radius: 6px;
        """)
        self.btn_generate.setEnabled(False)
        self.btn_generate.clicked.connect(self._on_generate)
        
        self.btn_download = QPushButton("💾 DOWNLOAD .NC FILE\nजी-कोड डाउनलोड करें")
        self.btn_download.setStyleSheet("""
            background-color: #8e44ad;
            font-size: 13px;
            padding: 10px;
        """)
        self.btn_download.setEnabled(False)
        self.btn_download.clicked.connect(self._on_download)
        
        act_layout.addWidget(self.btn_generate)
        act_layout.addWidget(self.btn_download)
        left_layout.addWidget(grp_actions)

        left_layout.addStretch()
        main_layout.addWidget(left_panel)

        # ==========================================
        # 2. CENTER PANEL: 2D PLOTTERS / VIEWER (600px)
        # ==========================================
        center_panel = QFrame()
        center_layout = QVBoxLayout(center_panel)
        center_layout.setContentsMargins(0, 0, 0, 0)
        
        self.tabs = QTabWidget()
        self.cad_viewer = CADViewerWidget()
        self.sim_viewer = GCodeSimulatorWidget()
        
        self.tabs.addTab(self.cad_viewer, "📐 2D Drawing Sketch / स्केच देखें")
        self.tabs.addTab(self.sim_viewer, "🎬 2D Toolpath Simulator / सिम्युलेटर")
        
        center_layout.addWidget(self.tabs)
        main_layout.addWidget(center_panel, stretch=2)

        # ==========================================
        # 3. RIGHT PANEL: G-CODE PREVIEW & SAFETY DIAGS
        # ==========================================
        right_panel = QFrame()
        right_panel.setFixedWidth(300)
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(10)

        # G-Code preview window
        grp_preview = QGroupBox("G-Code Program / जी-कोड प्रोग्राम")
        preview_lay = QVBoxLayout(grp_preview)
        self.txt_gcode = QTextEdit()
        self.txt_gcode.setReadOnly(True)
        preview_lay.addWidget(self.txt_gcode)
        right_layout.addWidget(grp_preview, stretch=3)

        # Safety checking diagnostics
        grp_safety = QGroupBox("Safety Check / सुरक्षा जांच")
        safety_lay = QVBoxLayout(grp_safety)
        self.diag_list = QListWidget()
        safety_lay.addWidget(self.diag_list)
        right_layout.addWidget(grp_safety, stretch=2)

        main_layout.addWidget(right_panel)

    def _on_browse_file(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Open DXF CAD File", "", "DXF AutoCAD Drawings (*.dxf)"
        )
        if not file_path:
            return

        self.selected_file = file_path
        filename = os.path.basename(file_path)
        self.lbl_filename.setText(f"Loaded: {filename}")
        self.lbl_filename.setStyleSheet("color: #27ae60; font-weight: bold;")
        
        try:
            # Stage 1: Parse raw geometry
            parser = DXFParser(file_path)
            self.parsed_geometry = parser.parse()

            # Stage 2: Preprocess cleaner pipeline
            cleaner = GeometryCleaner(self.parsed_geometry)
            self.cleaned_profile = cleaner.clean_and_chain()
            
            # Reset and show on viewer tab
            self.cad_viewer.plot_profile(self.cleaned_profile)
            self.tabs.setCurrentIndex(0)
            
            self.btn_generate.setEnabled(True)
            self.diag_list.clear()
            
            # Show cleaner warnings if any
            for warn in cleaner.warnings:
                item = QListWidgetItem(f"⚠️ Gap: {warn}")
                item.setForeground(QColor("#d35400"))
                self.diag_list.addItem(item)
                
            for err in cleaner.errors:
                item = QListWidgetItem(f"🛑 Error: {err}")
                item.setForeground(QColor("#c0392b"))
                self.diag_list.addItem(item)

        except Exception as e:
            QMessageBox.critical(self, "DXF Load Error", f"Failed to load drawing cleanly:\n{str(e)}")
            self.btn_generate.setEnabled(False)

    def _on_generate(self):
        if not self.cleaned_profile:
            return

        self.diag_list.clear()

        try:
            material = self.combo_material.currentText()
            machine = self.combo_machine.currentText()
            stock_dia = self.spin_stock_dia.value()
            stock_len = self.spin_stock_len.value()

            # Step 1: Run feature recognition
            recognizer = FeatureRecognizer(self.cleaned_profile, self.parsed_geometry.get('texts', []))
            features = recognizer.recognize_features()

            # Step 2: Machining strategy planning
            planner = MachiningPlanner(features, material, machine, self.config_mgr)
            operations = planner.plan_operations(stock_dia)

            # Step 3: Compute raw toolpath blocks
            toolpath_gen = ToolpathGenerator(operations, stock_dia, stock_len)
            toolpaths = toolpath_gen.generate_toolpaths()

            # Step 4: Output G-code through Post-Processor
            generator = GCodeGenerator(toolpaths, machine)
            self.generated_gcode = generator.generate()

            # Preview code
            self.txt_gcode.setText(self.generated_gcode)
            self.btn_download.setEnabled(True)

            # Step 5: Perform safety checks
            validator = GCodeValidator(self.generated_gcode)
            results = validator.validate()

            # Print diagnostic entries
            if results['safe']:
                item = QListWidgetItem("✅ Safe G-Code Generated Successfully!")
                item.setForeground(QColor("#27ae60"))
                item.setFont(QFont("Segoe UI", weight=QFont.Weight.Bold))
                self.diag_list.addItem(item)
            else:
                item = QListWidgetItem("🛑 Collision/Risk Detected!")
                item.setForeground(QColor("#c0392b"))
                item.setFont(QFont("Segoe UI", weight=QFont.Weight.Bold))
                self.diag_list.addItem(item)

            for warn in results['warnings']:
                item = QListWidgetItem(f"⚠️ L{warn['line']}: {warn['message']}")
                item.setForeground(QColor("#d35400"))
                self.diag_list.addItem(item)

            for err in results['errors']:
                item = QListWidgetItem(f"❌ L{err['line']}: {err['message']}")
                item.setForeground(QColor("#c0392b"))
                self.diag_list.addItem(item)

            # Step 6: Feed simulation
            sim_parser = GCodeSimulatorParser(self.generated_gcode)
            motion_steps = sim_parser.parse()
            
            # Convert profile points for the simulator's finished outline drawing
            profile_points = []
            for s in self.cleaned_profile.segments:
                profile_points.append((s.start.x, s.start.z))
            if self.cleaned_profile.segments:
                profile_points.append((self.cleaned_profile.segments[-1].end.x, self.cleaned_profile.segments[-1].end.z))
            
            self.sim_viewer.load_toolpath(motion_steps, stock_dia, stock_len, profile_points)
            self.tabs.setCurrentIndex(1)  # switch to simulator view

        except Exception as e:
            QMessageBox.critical(self, "G-Code Generation Error", f"An internal error occurred:\n{str(e)}")
            self.btn_download.setEnabled(False)

    def _on_download(self):
        if not self.generated_gcode:
            return

        file_path, _ = QFileDialog.getSaveFileName(
            self, "Save CNC G-Code", "program.nc", "NC Tape Files (*.nc)"
        )
        if not file_path:
            return

        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(self.generated_gcode)
            QMessageBox.information(self, "Download Successful", "NC G-code saved cleanly to file!")
        except Exception as e:
            QMessageBox.critical(self, "Save Error", f"Failed to save G-code:\n{str(e)}")
