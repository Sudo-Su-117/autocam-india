from .base_post import BasePostProcessor

class FanucPostProcessor(BasePostProcessor):
    def __init__(self):
        super().__init__()
        # Keeps track of lines, tool states, and G-code outputs

    def program_start(self, program_no: int = 1001) -> list:
        lines = []
        lines.append("%")
        lines.append(f"O{program_no:04d} (AUTOCAM INDIA GENERATED)")
        lines.append("G21 G40 G49 G80 G99 (METRIC, CANCEL COMP, CANCEL CYCLES, FEED/REV)")
        lines.append("G28 U0.0 W0.0 (RETURN TO HOME)")
        return lines

    def tool_change(self, tool_id: str) -> str:
        # Tool ID format: T0101, T0202
        return f"{tool_id} (SELECT TOOL)"

    def spindle_on(self, rpm: int, direction: str = 'M03') -> str:
        # constant RPM spindle ON
        return f"G97 S{rpm} {direction} (SPINDLE ON)"

    def rapid_to(self, x: float, z: float) -> str:
        return f"G00 X{x:.3f} Z{z:.3f}"

    def linear_feed(self, x: float, z: float, feed: float) -> str:
        return f"G01 X{x:.3f} Z{z:.3f} F{feed:.3f}"

    def circular_feed(self, x: float, z: float, r: float, direction: str, feed: float) -> str:
        g_code = "G02" if direction == 'CW' else "G03"
        return f"{g_code} X{x:.3f} Z{z:.3f} R{r:.3f} F{feed:.3f}"

    def roughing_cycle_G71(self, depth_of_cut: float, retract: float, p_start: int, q_end: int, allowance_x: float, allowance_z: float, feed: float) -> list:
        # Double-line G71 is standard on Fanuc
        # Line 1: G71 U_ R_
        # Line 2: G71 P_ Q_ U_ W_ F_
        line1 = f"G71 U{depth_of_cut:.3f} R{retract:.3f}"
        line2 = f"G71 P{p_start} Q{q_end} U{allowance_x:.3f} W{allowance_z:.3f} F{feed:.3f}"
        return [line1, line2]

    def finishing_cycle_G70(self, p_start: int, q_end: int, feed: float) -> list:
        # G70 P_ Q_ F_
        return [f"G70 P{p_start} Q{q_end} F{feed:.3f}"]

    def threading_cycle_G76(self, minor_dia: float, pitch: float, depth: float, z_end: float, major_dia: float) -> list:
        # Double-line G76
        # Depth is in radial microns, first pass in radial microns.
        # depth * 1000 to convert from mm to microns
        depth_microns = int(round(depth * 1000.0))
        first_pass_microns = int(round(0.2 * 1000.0))  # Standard 0.2mm starting cut depth
        
        # Line 1: G76 P010060 Q100 R0.02
        # where P01=1 finish pass, 00=no chamfer exit, 60=60deg thread. Q100=min depth 0.1mm, R0.02=finishing allowance
        line1 = "G76 P010060 Q100 R0.02"
        # Line 2: G76 X_ Z_ P_ Q_ F_
        line2 = f"G76 X{minor_dia:.3f} Z{z_end:.3f} P{depth_microns} Q{first_pass_microns} F{pitch:.3f}"
        return [line1, line2]

    def program_end(self) -> list:
        lines = []
        lines.append("M09 (COOLANT OFF)")
        lines.append("M05 (SPINDLE STOP)")
        lines.append("G28 U0.0 W0.0 (HOME)")
        lines.append("M30 (PROGRAM END)")
        lines.append("%")
        return lines
