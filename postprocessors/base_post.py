class BasePostProcessor:
    def __init__(self):
        self.gcode_lines = []
        self.block_number = 10

    def add_line(self, line: str, comment: str = None):
        """Adds a line of G-code, optionally formatting with comments."""
        if comment:
            # Indian machine operators prefer uppercase clean comments
            fmt_comment = comment.strip().upper()
            self.gcode_lines.append(f"{line:<30} ; {fmt_comment}")
        else:
            self.gcode_lines.append(line)

    def next_block(self) -> int:
        n = self.block_number
        self.block_number += 10
        return n

    def program_start(self, program_no: int = 1001) -> list:
        raise NotImplementedError

    def tool_change(self, tool_id: str) -> str:
        raise NotImplementedError

    def spindle_on(self, rpm: int, direction: str = 'M03') -> str:
        raise NotImplementedError

    def rapid_to(self, x: float, z: float) -> str:
        raise NotImplementedError

    def linear_feed(self, x: float, z: float, feed: float) -> str:
        raise NotImplementedError

    def circular_feed(self, x: float, z: float, r: float, direction: str, feed: float) -> str:
        raise NotImplementedError

    def roughing_cycle_G71(self, depth_of_cut: float, retract: float, p_start: int, q_end: int, allowance_x: float, allowance_z: float, feed: float) -> list:
        raise NotImplementedError

    def finishing_cycle_G70(self, p_start: int, q_end: int, feed: float) -> list:
        raise NotImplementedError

    def threading_cycle_G76(self, minor_dia: float, pitch: float, depth: float, z_end: float, major_dia: float) -> list:
        raise NotImplementedError

    def program_end(self) -> list:
        raise NotImplementedError
