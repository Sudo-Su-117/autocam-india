from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QSlider, QLabel
from PyQt6.QtCore import Qt
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from simulator.visualizer import GCodeVisualizer

class GCodeSimulatorWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.motion_steps = []
        self.stock_dia = 50.0
        self.stock_len = 100.0
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # Canvas
        self.figure = Figure(figsize=(6, 4), dpi=100)
        self.canvas = FigureCanvas(self.figure)
        self.ax = self.figure.add_subplot(111)
        self.vis = GCodeVisualizer(self.ax)
        
        layout.addWidget(self.canvas)
        
        # Playback Controls
        ctrl_layout = QHBoxLayout()
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setMinimum(0)
        self.slider.setMaximum(100)
        self.slider.setValue(0)
        self.slider.setEnabled(False)
        self.slider.valueChanged.connect(self._on_slider_changed)
        
        self.step_label = QLabel("Step: 0 / 0 / कदम")
        self.step_label.setStyleSheet("font-weight: bold; color: #2c3e50; font-size: 11px;")
        
        self.btn_prev = QPushButton("◀ Prev / पिछला")
        self.btn_prev.setEnabled(False)
        self.btn_prev.clicked.connect(self._on_prev)
        
        self.btn_next = QPushButton("Next / अगला ▶")
        self.btn_next.setEnabled(False)
        self.btn_next.clicked.connect(self._on_next)
        
        ctrl_layout.addWidget(self.btn_prev)
        ctrl_layout.addWidget(self.slider)
        ctrl_layout.addWidget(self.btn_next)
        ctrl_layout.addWidget(self.step_label)
        
        layout.addLayout(ctrl_layout)
        self.reset_sim()

    def reset_sim(self):
        self.ax.clear()
        self.vis.draw_setup(self.stock_dia, self.stock_len)
        self.canvas.draw()
        self.slider.setEnabled(False)
        self.btn_prev.setEnabled(False)
        self.btn_next.setEnabled(False)

    def load_toolpath(self, motion_steps, stock_dia, stock_len, profile_pts=None):
        self.motion_steps = motion_steps
        self.stock_dia = stock_dia
        self.stock_len = stock_len
        self.profile_pts = profile_pts
        
        if not motion_steps:
            self.reset_sim()
            return

        self.slider.setMaximum(len(motion_steps) - 1)
        self.slider.setValue(0)
        self.slider.setEnabled(True)
        self.btn_prev.setEnabled(True)
        self.btn_next.setEnabled(True)
        
        self._update_plot(0)

    def _update_plot(self, step_idx):
        if not self.motion_steps:
            return
        
        self.vis.draw_setup(self.stock_dia, self.stock_len)
        if hasattr(self, 'profile_pts') and self.profile_pts:
            self.vis.draw_profile(self.profile_pts)
            
        self.vis.draw_toolpath(self.motion_steps, step_idx)
        self.step_label.setText(f"Step: {step_idx + 1} / {len(self.motion_steps)} / कदम")
        self.canvas.draw()

    def _on_slider_changed(self, value):
        self._update_plot(value)

    def _on_prev(self):
        val = self.slider.value()
        if val > 0:
            self.slider.setValue(val - 1)

    def _on_next(self):
        val = self.slider.value()
        if val < len(self.motion_steps) - 1:
            self.slider.setValue(val + 1)
