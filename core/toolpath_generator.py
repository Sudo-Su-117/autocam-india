class ToolpathBlock:
    def __init__(self, motion_type: str, x: float = None, z: float = None, feed: float = None, extra: dict = None):
        self.type = motion_type  # RAPID (G00), LINEAR (G01), CIRCULAR (G02/G03), ROUGH_CYCLE (G71), THREAD_CYCLE (G76), GROOVE_CYCLE
        self.x = x  # Diameter in mm
        self.z = z  # Z length in mm
        self.feed = feed  # Feed rate in mm/rev
        self.extra = extra if extra else {}

    def __repr__(self):
        return f"ToolpathBlock({self.type}, X={self.x}, Z={self.z}, F={self.feed}, Extra={self.extra})"


class ToolpathGenerator:
    def __init__(self, operations: list, stock_dia: float, stock_len: float):
        self.operations = operations
        self.stock_dia = stock_dia
        self.stock_len = stock_len
        self.safe_x = stock_dia + 4.0  # Safe clearance X
        self.safe_z = 2.0              # Safe clearance Z

    def generate_toolpaths(self) -> list:
        """
        Processes sequenced operations into an ordered sequence of ToolpathBlocks.
        """
        toolpath_sequence = []

        for op in self.operations:
            # First, select tool block
            toolpath_sequence.append(ToolpathBlock('TOOL_CHANGE', extra={'tool_id': op.tool_id}))
            toolpath_sequence.append(ToolpathBlock('SPINDLE_ON', extra={'rpm': op.rpm}))
            
            # Position tool to safe clearance boundary
            toolpath_sequence.append(ToolpathBlock('RAPID', x=self.safe_x, z=self.safe_z))
            
            if op.type == 'FACING':
                # Facing moves: rapid down slightly past centerline, plunge in, retract
                # Let's say we do a finish pass on the face
                for feat in op.features:
                    # Move to starting face coordinate (Z = Z of face, usually 0)
                    z_face = feat.z_start
                    # Rapid to stock diameter
                    toolpath_sequence.append(ToolpathBlock('RAPID', x=self.stock_dia + 2.0, z=self.safe_z))
                    toolpath_sequence.append(ToolpathBlock('RAPID', x=self.stock_dia + 2.0, z=z_face))
                    # Feed down past centerline to clean center (usually to X = -0.8 or -1.6 depending on tool nose)
                    toolpath_sequence.append(ToolpathBlock('LINEAR', x=-1.6, z=z_face, feed=op.feed))
                    # Retract to safe position
                    toolpath_sequence.append(ToolpathBlock('RAPID', x=self.safe_x, z=self.safe_z))

            elif op.type == 'OD_ROUGHING':
                # OD Roughing uses G71 canned cycle
                # We need to output the profile start/end coordinates for the cycle block
                profile_blocks = []
                
                # Order features right-to-left
                ordered_feats = sorted(op.features, key=lambda f: f.z_start, reverse=True)
                
                # Extract coordinates forming the contour
                for idx, feat in enumerate(ordered_feats):
                    # Start point of feature
                    if idx == 0:
                        profile_blocks.append(ToolpathBlock('RAPID_PROFILE', x=feat.x_start, z=feat.z_start))
                    
                    if feat.type == 'OD_TURN':
                        profile_blocks.append(ToolpathBlock('LINEAR', x=feat.x_end, z=feat.z_end, feed=op.feed))
                    elif feat.type == 'TAPER':
                        profile_blocks.append(ToolpathBlock('LINEAR', x=feat.x_end, z=feat.z_end, feed=op.feed))
                    elif feat.type == 'CHAMFER':
                        profile_blocks.append(ToolpathBlock('LINEAR', x=feat.x_end, z=feat.z_end, feed=op.feed))
                    elif feat.type == 'ARC':
                        # G02 / G03 circle coordinates
                        dir_code = 'CW' if feat.extra.get('direction') == 'CW' else 'CCW'
                        profile_blocks.append(ToolpathBlock(
                            'CIRCULAR', x=feat.x_end, z=feat.z_end, feed=op.feed,
                            extra={'direction': dir_code, 'radius': feat.extra.get('radius')}
                        ))
                
                # Add G71 Roughing block containing profile definition
                toolpath_sequence.append(ToolpathBlock(
                    'ROUGH_CYCLE', x=self.stock_dia, z=self.safe_z,
                    extra={
                        'doc': op.doc,
                        'retract': 0.5,
                        'finish_allowance_x': 0.3,
                        'finish_allowance_z': 0.1,
                        'feed': op.feed,
                        'profile': profile_blocks
                    }
                ))

            elif op.type == 'OD_FINISHING':
                # OD Finishing executes a G70 cycle to sweep the previously defined profile block
                # For G-code generation simplicity, G70 refers to same N10-N20 profile numbers.
                toolpath_sequence.append(ToolpathBlock(
                    'FINISH_CYCLE', x=self.safe_x, z=self.safe_z,
                    extra={'feed': op.feed}
                ))

            elif op.type == 'GROOVING':
                # Plunge grooving cycle
                for feat in op.features:
                    # Position tool at start of groove Z
                    # Groove feature is at Z_start, plunging to X_end (bottom of slot)
                    # Let's say grooving blade width is 3mm
                    g_width = feat.extra.get('width', 3.0)
                    g_depth_dia = feat.extra.get('depth', 5.0)
                    
                    z_groove = feat.z_start
                    x_groove_bottom = feat.x_end  # target diameter
                    x_groove_top = feat.x_start    # starting diameter
                    
                    # Position outside slot
                    toolpath_sequence.append(ToolpathBlock('RAPID', x=x_groove_top + 2.0, z=z_groove))
                    # Plunge in
                    toolpath_sequence.append(ToolpathBlock('LINEAR', x=x_groove_bottom, z=z_groove, feed=op.feed))
                    # Dwell for 1 sec to clean bottom
                    toolpath_sequence.append(ToolpathBlock('DWELL', extra={'seconds': 1.0}))
                    # Retract out
                    toolpath_sequence.append(ToolpathBlock('RAPID', x=self.safe_x, z=z_groove))

            elif op.type == 'THREADING':
                # Thread cycle blocks
                for feat in op.features:
                    nominal_dia = feat.extra.get('nominal_dia', feat.x_start)
                    pitch = feat.extra.get('pitch', 1.5)
                    z_length = feat.z_end
                    
                    # External threading formula: depth of thread is roughly 0.6134 * pitch
                    th_depth = 0.6134 * pitch
                    minor_dia = nominal_dia - 2.0 * th_depth
                    
                    toolpath_sequence.append(ToolpathBlock(
                        'THREAD_CYCLE', x=nominal_dia, z=z_length,
                        extra={
                            'pitch': pitch,
                            'minor_dia': minor_dia,
                            'depth': th_depth,
                            'first_pass': 0.2,
                            'num_passes': 8
                        }
                    ))

            # Turn off coolant, spindle, and home
            toolpath_sequence.append(ToolpathBlock('COOLANT_OFF'))
            toolpath_sequence.append(ToolpathBlock('HOME'))

        return toolpath_sequence
