import re

class GCodeMotionStep:
    def __init__(self, motion_type: str, x: float, z: float, feed: float = 0.0, line_no: int = 0):
        self.type = motion_type  # RAPID, FEED, CIRCULAR_CW, CIRCULAR_CCW
        self.x = x  # Diameter in mm
        self.z = z  # Length in mm
        self.feed = feed
        self.line_no = line_no

    def __repr__(self):
        return f"Step({self.type}, X={self.x:.3f}, Z={self.z:.3f}, Line={self.line_no})"


class GCodeSimulatorParser:
    def __init__(self, gcode_text: str):
        self.gcode = gcode_text
        self.steps = []

    def parse(self) -> list:
        """
        Parses full G-code text and reconstructs the tool's absolute coordinate path.
        Handles modal state (retains previous coordinate if not redefined).
        """
        lines = self.gcode.split('\n')
        
        current_x = 0.0
        current_z = 0.0
        current_feed = 0.0
        motion_mode = 'RAPID'  # modal motion command (RAPID, FEED, etc.)
        
        x_pattern = re.compile(r'[xX](-?\d+(?:\.\d+)?)')
        z_pattern = re.compile(r'[zZ](-?\d+(?:\.\d+)?)')
        f_pattern = re.compile(r'[fF](\d+(?:\.\d+)?)')
        
        profile_blocks = {}  # Store profile lines indexed by block numbers
        in_profile_definition = False
        
        for idx, line in enumerate(lines):
            line_no = idx + 1
            clean_line = line.split(';')[0].strip().upper()
            if not clean_line:
                continue

            # Check if this line is part of profile N10-N20 bounds
            # In Fanuc, G71 profile is written in plain code. We parse it as movements,
            # but standard G71 lines aren't physically traveled immediately.
            # To draw the exact physical tool path, we simulate:
            # 1. Rapid moves (G00)
            # 2. Linear cuts (G01)
            # 3. Arcs (G02/G03)
            # 4. G71 canned profiles (we will draw the roughing passes, or simple overlay of the final profile)
            
            # Parse G-code commands
            if 'G00' in clean_line:
                motion_mode = 'RAPID'
            elif 'G01' in clean_line:
                motion_mode = 'FEED'
            elif 'G02' in clean_line:
                motion_mode = 'CIRCULAR_CW'
            elif 'G03' in clean_line:
                motion_mode = 'CIRCULAR_CCW'

            # Parse coordinates
            x_match = x_pattern.search(clean_line)
            z_match = z_pattern.search(clean_line)
            f_match = f_pattern.search(clean_line)

            coord_changed = False

            if x_match:
                current_x = float(x_match.group(1))
                coord_changed = True
            if z_match:
                current_z = float(z_match.group(1))
                coord_changed = True
            if f_match:
                current_feed = float(f_match.group(1))

            if coord_changed:
                self.steps.append(GCodeMotionStep(
                    motion_type=motion_mode,
                    x=current_x,
                    z=current_z,
                    feed=current_feed,
                    line_no=line_no
                ))

        return self.steps
