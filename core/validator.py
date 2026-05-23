import re

class GCodeValidator:
    def __init__(self, gcode_text: str, chuck_z_limit: float = -150.0):
        self.gcode = gcode_text
        self.chuck_z_limit = chuck_z_limit  # Safe chuck jaw boundary Z limit (e.g., -150mm)
        self.errors = []
        self.warnings = []

    def validate(self) -> dict:
        """
        Validates generated G-code text for dangerous or out-of-bounds coordinates,
        missing spindle activations, or unsafe moves.
        """
        lines = self.gcode.split('\n')
        
        spindle_active = False
        tool_loaded = False
        coolant_active = False
        
        # Regex coordinates matching
        x_pattern = re.compile(r'[xX](-?\d+(?:\.\d+)?)')
        z_pattern = re.compile(r'[zZ](-?\d+(?:\.\d+)?)')
        s_pattern = re.compile(r'[sS](\d+)')
        t_pattern = re.compile(r'[tT](\d+)')
        
        for idx, line in enumerate(lines):
            line_no = idx + 1
            clean_line = line.split(';')[0].strip().upper()  # remove comments
            if not clean_line:
                continue

            # 1. Spindle checks
            if 'M03' in clean_line or 'M04' in clean_line:
                spindle_active = True
            if 'M05' in clean_line:
                spindle_active = False
                
            # 2. Tool checks
            if t_pattern.search(clean_line) and 'M06' in clean_line:
                tool_loaded = True
                
            # 3. Coolant checks
            if 'M08' in clean_line:
                coolant_active = True
            if 'M09' in clean_line:
                coolant_active = False

            # 4. Feed checks without active spindle or tool
            if ('G01' in clean_line or 'G02' in clean_line or 'G03' in clean_line or 'G71' in clean_line or 'G76' in clean_line or 'G70' in clean_line):
                if not spindle_active:
                    self.errors.append({
                        'line': line_no,
                        'content': line,
                        'message': "Spindle is not running during a cutting/feed movement. This will cause tool breakage!"
                    })
                if not tool_loaded:
                    self.warnings.append({
                        'line': line_no,
                        'content': line,
                        'message': "No active tool selection (Txx) detected prior to this cutting operation."
                    })

            # 5. Check coordinates
            x_match = x_pattern.search(clean_line)
            if x_match:
                x_val = float(x_match.group(1))
                # Latitude X diameter coordinate can be negative to clean centers (up to -1.6mm), but never more
                if x_val < -2.0:
                    self.errors.append({
                        'line': line_no,
                        'content': line,
                        'message': f"Negative X coordinate detected ({x_val:.3f} mm). Lathe diameter programming must be positive!"
                    })

            z_match = z_pattern.search(clean_line)
            if z_match:
                z_val = float(z_match.group(1))
                # Chuck collision guard
                if z_val <= self.chuck_z_limit:
                    self.errors.append({
                        'line': line_no,
                        'content': line,
                        'message': f"Tool coordinates ({z_val:.3f} mm) exceed chuck face safe boundary limit ({self.chuck_z_limit:.3f} mm). High risk of chuck collision!"
                    })
                elif z_val <= (self.chuck_z_limit + 10.0):
                    self.warnings.append({
                        'line': line_no,
                        'content': line,
                        'message': f"Tool path ({z_val:.3f} mm) is within 10mm of chuck safety margin. Exercise high caution."
                    })

            # 6. Check invalid code structures
            if 'G00' in clean_line and 'F' in clean_line:
                self.warnings.append({
                    'line': line_no,
                    'content': line,
                    'message': "Feed rate (F) specified on rapid movement (G00) is redundant and ignored."
                })

        return {
            'errors': self.errors,
            'warnings': self.warnings,
            'safe': len(self.errors) == 0
        }
