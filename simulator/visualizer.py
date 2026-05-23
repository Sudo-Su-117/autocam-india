class GCodeVisualizer:
    def __init__(self, axes):
        """
        Helper class to draw toolpaths, stock, and finished profile bounds on a Matplotlib Axes.
        """
        self.ax = axes

    def draw_setup(self, stock_dia: float, stock_len: float, chuck_z_limit: float = -120.0):
        """Draws background stock geometry and Chuck jaws boundary lines."""
        self.ax.clear()
        
        # 1. Draw Stock Outline (represented as a grey semi-transparent rectangle)
        # For a lathe, the centerline is X = 0. Upper stock is X = 0 to stock_dia / 2 (radius space).
        # We draw from Z = -stock_len to Z = 2.0 (length space)
        # Note: Visualizer operates in radius space (coordinates / 2) to match standard engineering views,
        # or diameter space. Let's plot in diameter space for easier user inspection (X axis shows diameter).
        import matplotlib.patches as patches
        
        # Grey Stock
        stock_rect = patches.Rectangle(
            (-stock_len, 0), stock_len, stock_dia,
            linewidth=1, edgecolor='#7f8c8d', facecolor='#bdc3c7', alpha=0.4, label='RAW STOCK'
        )
        self.ax.add_patch(stock_rect)

        # 2. Draw Spindle Centerline
        self.ax.axhline(0, color='#34495e', linestyle='-.', linewidth=1, alpha=0.8, label='CENTERLINE')

        # 3. Draw Chuck Jaw Area (red boundary representing dangerous zone)
        self.ax.axvline(chuck_z_limit, color='#c0392b', linestyle='--', linewidth=2, label='CHUCK BOUND')
        
        # Shade Chuck zone
        self.ax.axvspan(-stock_len - 20, chuck_z_limit, color='#e74c3c', alpha=0.1)

    def draw_profile(self, profile_points: list):
        """Draws the final finished component contour as a green solid outline."""
        if not profile_points:
            return
            
        zs = [p[1] for p in profile_points]
        xs = [p[0] * 2.0 for p in profile_points]  # Plot in diameter space
        
        self.ax.plot(zs, xs, color='#27ae60', linewidth=3, label='FINISHED PART')

    def draw_toolpath(self, motion_steps: list, current_step: int = -1):
        """
        Draws the toolpath motion steps.
        Rapid moves are plotted as dashed blue lines.
        Feed moves are plotted as solid red lines.
        If current_step is specified, animates/highlights up to that step.
        """
        if not motion_steps:
            return

        steps_to_draw = motion_steps if current_step == -1 else motion_steps[:current_step + 1]
        
        # Reconstruct path coordinates. Spindle center is diameter = 0.
        prev_pt = (2.0, 40.0) # initial tool position outside stock
        if motion_steps:
            prev_pt = (motion_steps[0].z, motion_steps[0].x)
            
        for step in steps_to_draw:
            start_z, start_x = prev_pt
            end_z, end_x = step.z, step.x
            
            color = '#3498db' if step.type == 'RAPID' else '#e74c3c'
            style = '--' if step.type == 'RAPID' else '-'
            width = 1.2 if step.type == 'RAPID' else 2.0
            
            self.ax.plot([start_z, end_z], [start_x, end_x], color=color, linestyle=style, linewidth=width)
            prev_pt = (end_z, end_x)
            
        # Draw current tool tip position as a gold triangle representing the cutting tool insert
        if steps_to_draw:
            tip_z, tip_x = prev_pt
            self.ax.plot(tip_z, tip_x, marker='^', markersize=8, color='#f1c40f', label='TOOL INDEX')

        # Clean axis labels and styling
        self.ax.set_title("AutoCAM India — 2D Toolpath Simulator / Visualizer", fontsize=11, color='#2c3e50', pad=10)
        self.ax.set_xlabel("Z-Axis (Length in mm)", fontsize=9)
        self.ax.set_ylabel("X-Axis (Diameter in mm)", fontsize=9)
        self.ax.grid(True, linestyle=':', alpha=0.6)
        self.ax.legend(loc='upper right', framealpha=0.9, fontsize=8)
        self.ax.set_aspect('equal', 'box')
        
        # Reset view limits dynamically based on stock dimensions
        self.ax.relim()
        self.ax.autoscale_view()
