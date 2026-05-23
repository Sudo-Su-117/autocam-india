from PyQt6.QtWidgets import QWidget, QVBoxLayout
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

class CADViewerWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # Create matplotlib Figure and Canvas
        self.figure = Figure(figsize=(6, 4), dpi=100)
        self.canvas = FigureCanvas(self.figure)
        self.ax = self.figure.add_subplot(111)
        
        layout.addWidget(self.canvas)
        self.reset_axes()

    def reset_axes(self):
        self.ax.clear()
        self.ax.set_title("AutoCAM India — 2D CAD Drawing Viewer", fontsize=11, color='#2c3e50', pad=10)
        self.ax.set_xlabel("Z-Axis (Length in mm)")
        self.ax.set_ylabel("X-Axis (Radius in mm)")
        self.ax.grid(True, linestyle=':', alpha=0.6)
        self.canvas.draw()

    def plot_profile(self, profile):
        """Plots the chained geometry profile on the canvas."""
        self.ax.clear()
        
        if not profile or not profile.segments:
            self.reset_axes()
            return

        # Plot centerline
        self.ax.axhline(0, color='#34495e', linestyle='-.', alpha=0.5)

        for s in profile.segments:
            # We plot Z as horizontal, X as vertical
            z_coords = [s.start.z, s.end.z]
            x_coords = [s.start.x, s.end.x]
            
            # Highlight different types of elements (Lines vs Arcs)
            color = '#2980b9' if type(s).__name__ == 'LineSegment' else '#e67e22'
            label = 'Lines' if type(s).__name__ == 'LineSegment' else 'Fillets/Radii'
            self.ax.plot(z_coords, x_coords, color=color, linewidth=2.5)

        self.ax.set_title("AutoCAM India — 2D CAD Drawing Viewer", fontsize=11, color='#2c3e50', pad=10)
        self.ax.set_xlabel("Z-Axis (Length in mm)", fontsize=9)
        self.ax.set_ylabel("X-Axis (Radius in mm)", fontsize=9)
        self.ax.grid(True, linestyle=':', alpha=0.6)
        self.ax.set_aspect('equal', 'box')
        self.canvas.draw()
