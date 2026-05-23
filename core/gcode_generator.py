from postprocessors.fanuc import FanucPostProcessor
from .toolpath_generator import ToolpathBlock

class GCodeGenerator:
    def __init__(self, toolpath_sequence: list, machine_name: str):
        self.sequence = toolpath_sequence
        self.machine_name = machine_name
        
        # In Phase 1, only Fanuc is supported. Expand later for Siemens.
        self.post = FanucPostProcessor()

    def generate(self) -> str:
        """Converts ToolpathBlocks sequence into final G-code string."""
        self.post.gcode_lines = []
        
        # 1. Output Program Header
        for line in self.post.program_start(1001):
            self.post.add_line(line)

        # 2. Iterate and process each toolpath block
        # We need to manage profile canned cycle block numbering
        profile_count = 0
        
        for block in self.sequence:
            if block.type == 'TOOL_CHANGE':
                self.post.add_line(f"M06 {self.post.tool_change(block.extra['tool_id'])}")
            
            elif block.type == 'SPINDLE_ON':
                self.post.add_line(self.post.spindle_on(block.extra['rpm']))
                self.post.add_line("M08 (COOLANT ON)")
                
            elif block.type == 'RAPID':
                self.post.add_line(self.post.rapid_to(block.x, block.z))
                
            elif block.type == 'LINEAR':
                self.post.add_line(self.post.linear_feed(block.x, block.z, block.feed))
                
            elif block.type == 'DWELL':
                self.post.add_line(f"G04 P{int(block.extra['seconds'] * 1000)} (DWELL)")
                
            elif block.type == 'COOLANT_OFF':
                self.post.add_line("M09 (COOLANT OFF)")
                
            elif block.type == 'HOME':
                self.post.add_line("G28 U0.0 W0.0 (HOME)")
                
            elif block.type == 'ROUGH_CYCLE':
                # Generate double line G71 canned cycle
                profile_blocks = block.extra['profile']
                p_start = self.post.next_block()
                q_end = self.post.next_block()
                
                # Output standard Fanuc cycle headers
                cycle_lines = self.post.roughing_cycle_G71(
                    depth_of_cut=block.extra['doc'],
                    retract=block.extra['retract'],
                    p_start=p_start,
                    q_end=q_end,
                    allowance_x=block.extra['finish_allowance_x'],
                    allowance_z=block.extra['finish_allowance_z'],
                    feed=block.extra['feed']
                )
                for line in cycle_lines:
                    self.post.add_line(line)
                
                # Output profile contour blocks bounded between P and Q block numbers
                for idx, prof_blk in enumerate(profile_blocks):
                    n_num = p_start if idx == 0 else (q_end if idx == len(profile_blocks) - 1 else None)
                    prefix = f"N{n_num} " if n_num else ""
                    
                    if prof_blk.type == 'RAPID_PROFILE':
                        self.post.add_line(f"{prefix}G00 X{prof_blk.x:.3f} Z{prof_blk.z:.3f}")
                    elif prof_blk.type == 'LINEAR':
                        self.post.add_line(f"{prefix}G01 X{prof_blk.x:.3f} Z{prof_blk.z:.3f}")
                    elif prof_blk.type == 'CIRCULAR':
                        g_code = "G02" if prof_blk.extra['direction'] == 'CW' else "G03"
                        self.post.add_line(f"{prefix}{g_code} X{prof_blk.x:.3f} Z{prof_blk.z:.3f} R{prof_blk.extra['radius']:.3f}")
                        
                # Increment profile count for potential nested cycles
                profile_count += 1
                
            elif block.type == 'FINISH_CYCLE':
                # G70 refer back to standard block bounds (assumes P10 Q20 by default)
                # Let's map back to the last generated P and Q.
                p_ref = self.post.block_number - 20
                q_ref = self.post.block_number - 10
                cycle_lines = self.post.finishing_cycle_G70(p_ref, q_ref, block.extra['feed'])
                for line in cycle_lines:
                    self.post.add_line(line)

            elif block.type == 'THREAD_CYCLE':
                cycle_lines = self.post.threading_cycle_G76(
                    minor_dia=block.extra['minor_dia'],
                    pitch=block.extra['pitch'],
                    depth=block.extra['depth'],
                    z_end=block.z,
                    major_dia=block.x
                )
                for line in cycle_lines:
                    self.post.add_line(line)

        # 3. Output Program Footer
        for line in self.post.program_end():
            self.post.add_line(line)

        return "\n".join(self.post.gcode_lines)
