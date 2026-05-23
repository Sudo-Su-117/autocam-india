import re
import math
from .geometry_model import PartProfile, LineSegment, ArcSegment, MachiningFeature

class FeatureRecognizer:
    def __init__(self, profile: PartProfile, texts: list):
        self.profile = profile
        self.texts = texts
        self.features = []
        self.warnings = []

    def recognize_features(self) -> list:
        """
        Traverses the profile chain and classifies segments into machining features.
        Double all X coordinates to convert from radius (DXF space) to diameter (G-code space).
        """
        if not self.profile or not self.profile.segments:
            return []

        segments = self.profile.segments
        i = 0
        n = len(segments)

        # Pre-parse text notes for thread annotations
        thread_specs = self._parse_thread_notes()

        while i < n:
            seg = segments[i]
            
            # Convert coordinate limits to diameters for the features list
            x_start_dia = seg.start.x * 2.0
            x_end_dia = seg.end.x * 2.0
            z_start = seg.start.z
            z_end = seg.end.z

            # 1. FACING Check: Starts at face (near Z=0) and moves vertically towards centerline
            # Or if it's a vertical segment at the very start of the profile
            if i == 0 and isinstance(seg, LineSegment) and seg.is_vertical:
                self.features.append(MachiningFeature(
                    feature_type='FACE',
                    z_start=z_start,
                    z_end=z_end,
                    x_start=x_start_dia,
                    x_end=x_end_dia
                ))
                i += 1
                continue

            # 2. GROOVE Check (Narrow plunge check):
            # A groove is typically drawn as: Plunge down (vertical line) -> Horizontal cut -> Retract/Plunge up (vertical line)
            # Or a narrow diagonal notch. Width (Z span) is usually < 6mm.
            if i <= n - 3 and \
               isinstance(segments[i], LineSegment) and segments[i].start.x > segments[i].end.x and \
               isinstance(segments[i+1], LineSegment) and segments[i+1].is_horizontal and \
               isinstance(segments[i+2], LineSegment) and segments[i+2].end.x > segments[i+2].start.x:
                
                # Check width of groove (difference in Z)
                width = abs(segments[i].start.z - segments[i+2].end.z)
                if width <= 6.0:
                    depth = abs(segments[i].start.x - segments[i].end.x) * 2.0
                    self.features.append(MachiningFeature(
                        feature_type='GROOVE',
                        z_start=segments[i].start.z,
                        z_end=segments[i+2].end.z,
                        x_start=segments[i].start.x * 2.0,
                        x_end=segments[i].end.x * 2.0,
                        extra={'width': width, 'depth': depth}
                    ))
                    i += 3  # Skip these 3 segments
                    continue

            # 3. ARC/FILLET Check
            if isinstance(seg, ArcSegment):
                self.features.append(MachiningFeature(
                    feature_type='ARC',
                    z_start=z_start,
                    z_end=z_end,
                    x_start=x_start_dia,
                    x_end=x_end_dia,
                    extra={
                        'center': (seg.center.x * 2.0, seg.center.z),
                        'radius': seg.radius,
                        'direction': seg.direction
                    }
                ))
                i += 1
                continue

            # 4. LINE Check: Horizontal, Diagonal, Taper, Chamfer
            if isinstance(seg, LineSegment):
                # Check if it is a chamfer: small diagonal at roughly 45 degrees, length < 5mm
                if not seg.is_horizontal and not seg.is_vertical:
                    length = seg.length
                    # Angle calculation relative to horizontal
                    dz = abs(seg.end.z - seg.start.z)
                    dx = abs(seg.end.x - seg.start.x)
                    angle = math.degrees(math.atan2(dx, dz))
                    
                    if length <= 5.0 and (35.0 <= angle <= 55.0):
                        self.features.append(MachiningFeature(
                            feature_type='CHAMFER',
                            z_start=z_start,
                            z_end=z_end,
                            x_start=x_start_dia,
                            x_end=x_end_dia,
                            extra={'angle': angle}
                        ))
                    else:
                        self.features.append(MachiningFeature(
                            feature_type='TAPER',
                            z_start=z_start,
                            z_end=z_end,
                            x_start=x_start_dia,
                            x_end=x_end_dia
                        ))
                elif seg.is_horizontal:
                    # Plain OD Turn segment.
                    # First, check if there is a matching thread specification for this diameter
                    matched_thread = None
                    for spec in thread_specs:
                        # If the segment diameter is very close to the thread size (e.g. within 1.0mm)
                        if abs(x_start_dia - spec['size']) <= 1.5:
                            matched_thread = spec
                            break
                    
                    if matched_thread:
                        self.features.append(MachiningFeature(
                            feature_type='THREAD',
                            z_start=z_start,
                            z_end=z_end,
                            x_start=x_start_dia,
                            x_end=x_start_dia,  # standard thread maintains OD
                            extra={'pitch': matched_thread['pitch'], 'nominal_dia': matched_thread['size']}
                        ))
                    else:
                        self.features.append(MachiningFeature(
                            feature_type='OD_TURN',
                            z_start=z_start,
                            z_end=z_end,
                            x_start=x_start_dia,
                            x_end=x_end_dia
                        ))
                elif seg.is_vertical:
                    # Vertical shoulder (facing action moving away from center, i.e., shoulder back up)
                    self.features.append(MachiningFeature(
                        feature_type='FACE',
                        z_start=z_start,
                        z_end=z_end,
                        x_start=x_start_dia,
                        x_end=x_end_dia
                    ))
            
            i += 1

        return self.features

    def _parse_thread_notes(self) -> list:
        """
        Scans all drawing TEXT/MTEXT labels for ISO thread callouts (e.g., M20x2.5 or M16).
        Returns a list of dicts: [{'size': 20.0, 'pitch': 2.5}]
        """
        thread_specs = []
        # Matches: M20x2.5, M16x1.5, M10, m12, etc.
        pattern = re.compile(r'[mM](\d+)(?:\s*[xX]\s*(\d+(?:\.\d+)?))?')
        
        for item in self.texts:
            content = item['content'].strip()
            match = pattern.search(content)
            if match:
                size = float(match.group(1))
                pitch_str = match.group(2)
                pitch = float(pitch_str) if pitch_str else self._get_standard_pitch(size)
                thread_specs.append({
                    'size': size,
                    'pitch': pitch
                })
        return thread_specs

    def _get_standard_pitch(self, diameter: float) -> float:
        """Fallback standard metric coarse pitch values for common thread sizes."""
        coarse_pitches = {
            3.0: 0.5, 4.0: 0.7, 5.0: 0.8, 6.0: 1.0, 8.0: 1.25,
            10.0: 1.5, 12.0: 1.75, 14.0: 2.0, 16.0: 2.0, 20.0: 2.5,
            24.0: 3.0, 30.0: 3.5, 36.0: 4.0, 42.0: 4.5, 48.0: 5.0
        }
        # Find closest standard pitch
        closest = min(coarse_pitches.keys(), key=lambda k: abs(k - diameter))
        return coarse_pitches[closest]
