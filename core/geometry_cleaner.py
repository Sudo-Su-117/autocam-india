import math
from .geometry_model import Point2D, LineSegment, ArcSegment, PartProfile

class GeometryCleaner:
    def __init__(self, raw_geometry, tolerance=0.05):
        self.raw_lines = raw_geometry.get('lines', [])
        self.raw_arcs = raw_geometry.get('arcs', [])
        self.tolerance = tolerance
        self.cleaned_segments = []
        self.warnings = []
        self.errors = []

    def clean_and_chain(self) -> PartProfile:
        """
        Processes raw line/arc segments:
        1. Filters out segments entirely below the centerline (X < -0.01) to ignore duplicate symmetry paths.
        2. Snaps coincident endpoints.
        3. Chains them continuously from right to left (largest Z to smallest Z).
        """
        all_segments = []
        
        # 1. Filter out entities below X centerline and very tiny entities
        for line in self.raw_lines:
            if line.start.x < -0.1 or line.end.x < -0.1:
                continue
            if line.length < self.tolerance:
                continue
            all_segments.append(line)

        for arc in self.raw_arcs:
            if arc.center.x < -0.1:
                continue
            if arc.radius < self.tolerance:
                continue
            all_segments.append(arc)

        if not all_segments:
            self.errors.append("No valid geometric segments found in the upper half of the workpiece centerline.")
            return PartProfile()

        # 2. Duplicate detection
        unique_segments = []
        for s in all_segments:
            duplicate = False
            for existing in unique_segments:
                if self._are_segments_identical(s, existing):
                    duplicate = True
                    break
            if not duplicate:
                unique_segments.append(s)

        if not unique_segments:
            self.errors.append("All segments were filtered out as duplicates.")
            return PartProfile()

        # 3. Chaining: Find start point near the face (Z = max_Z).
        # Lathe turning typically starts at the rightmost face (high Z), often at X = 0 (or close to 0).
        # We'll locate the segment containing the maximum Z coordinate.
        max_z_val = -999999.0
        start_seg = None
        start_is_reversed = False
        
        for seg in unique_segments:
            if seg.start.z > max_z_val:
                max_z_val = seg.start.z
                start_seg = seg
                start_is_reversed = False
            if seg.end.z > max_z_val:
                max_z_val = seg.end.z
                start_seg = seg
                start_is_reversed = True

        if not start_seg:
            self.errors.append("Could not identify the rightmost start face profile segment.")
            return PartProfile()

        # Align start segment so it moves from right to left
        chain = []
        remaining = list(unique_segments)
        remaining.remove(start_seg)
        
        current_seg = start_seg
        if start_is_reversed:
            current_seg = self._reverse_segment(current_seg)
        chain.append(current_seg)

        # 4. Chain segments sequentially matching end point -> start point
        while remaining:
            end_pt = current_seg.end
            next_seg = None
            reverse_next = False
            best_dist = self.tolerance
            
            for candidate in remaining:
                d_start = end_pt.distance_to(candidate.start)
                d_end = end_pt.distance_to(candidate.end)
                
                if d_start < best_dist:
                    best_dist = d_start
                    next_seg = candidate
                    reverse_next = False
                elif d_end < best_dist:
                    best_dist = d_end
                    next_seg = candidate
                    reverse_next = True
            
            if next_seg is None:
                # Chain has broken. Let's issue a warning.
                self.warnings.append(f"Profile chain gap detected at Z={end_pt.z:.2f}, X={end_pt.x:.2f} mm.")
                break
            
            remaining.remove(next_seg)
            if reverse_next:
                next_seg = self._reverse_segment(next_seg)
            
            # Snap endpoints together exactly
            next_seg.start.x = end_pt.x
            next_seg.start.z = end_pt.z
            
            chain.append(next_seg)
            current_seg = next_seg

        profile = PartProfile()
        profile.segments = chain
        return profile

    def _are_segments_identical(self, s1, s2) -> bool:
        """Determines if two segments are geometrically duplicate."""
        if type(s1) != type(s2):
            return False
            
        d_direct_s = s1.start.distance_to(s2.start)
        d_direct_e = s1.end.distance_to(s2.end)
        d_rev_s = s1.start.distance_to(s2.end)
        d_rev_e = s1.end.distance_to(s2.start)
        
        match = (d_direct_s < self.tolerance and d_direct_e < self.tolerance) or \
                (d_rev_s < self.tolerance and d_rev_e < self.tolerance)
                
        if match and isinstance(s1, ArcSegment):
            # Check radius and center
            return abs(s1.radius - s2.radius) < self.tolerance and \
                   s1.center.distance_to(s2.center) < self.tolerance
        return match

    def _reverse_segment(self, segment):
        """Reverses start/end coordinate references of a segment."""
        if isinstance(segment, LineSegment):
            return LineSegment(segment.end, segment.start)
        elif isinstance(segment, ArcSegment):
            # For Arc, flip endpoints and start/end angles
            return ArcSegment(
                segment.center,
                segment.radius,
                segment.end_angle,
                segment.start_angle,
                start=segment.end,
                end=segment.start
            )
        return segment
