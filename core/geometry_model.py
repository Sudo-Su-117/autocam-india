import math

class Point2D:
    def __init__(self, x: float, z: float):
        # In turned drawings:
        # X represents the radius (mm) from center line.
        # Z represents the length (mm) along spindle axis.
        self.x = float(x)
        self.z = float(z)

    def to_tuple(self):
        return (self.x, self.z)

    def __repr__(self):
        return f"Point2D(X={self.x:.3f}, Z={self.z:.3f})"

    def distance_to(self, other):
        return math.hypot(self.x - other.x, self.z - other.z)


class LineSegment:
    def __init__(self, start: Point2D, end: Point2D):
        self.start = start
        self.end = end

    @property
    def length(self):
        return self.start.distance_to(self.end)

    @property
    def is_horizontal(self):
        # constant X
        return abs(self.start.x - self.end.x) < 1e-4

    @property
    def is_vertical(self):
        # constant Z
        return abs(self.start.z - self.end.z) < 1e-4

    def __repr__(self):
        return f"LineSegment({self.start} -> {self.end})"


class ArcSegment:
    def __init__(self, center: Point2D, radius: float, start_angle: float, end_angle: float, start: Point2D = None, end: Point2D = None):
        self.center = center
        self.radius = float(radius)
        self.start_angle = float(start_angle)  # in degrees
        self.end_angle = float(end_angle)      # in degrees
        # Optional explicit starts/ends to maintain floating point consistency
        self.start = start if start else Point2D(
            center.x + radius * math.sin(math.radians(start_angle)),
            center.z + radius * math.cos(math.radians(start_angle))
        )
        self.end = end if end else Point2D(
            center.x + radius * math.sin(math.radians(end_angle)),
            center.z + radius * math.cos(math.radians(end_angle))
        )

    @property
    def direction(self):
        # Determine CW or CCW. In X-Z plane, standard G02 is CW, G03 is CCW.
        # If moving right-to-left, we'll classify based on angle progression
        diff = (self.end_angle - self.start_angle) % 360
        return "CCW" if diff < 180 else "CW"

    def __repr__(self):
        return f"ArcSegment(Center={self.center}, Radius={self.radius:.3f}, {self.start} -> {self.end})"


class PartProfile:
    def __init__(self):
        self.segments = []  # Ordered list of LineSegment or ArcSegment

    def add_segment(self, segment):
        self.segments.append(segment)

    @property
    def bounds(self):
        if not self.segments:
            return {'xmin': 0.0, 'xmax': 0.0, 'ymin': 0.0, 'ymax': 0.0, 'zmin': 0.0, 'zmax': 0.0}
        
        xs = []
        zs = []
        for s in self.segments:
            xs.extend([s.start.x, s.end.x])
            zs.extend([s.start.z, s.end.z])
            if isinstance(s, ArcSegment):
                # Also include arc center +/- radius for bounding box
                xs.extend([s.center.x - s.radius, s.center.x + s.radius])
                zs.extend([s.center.z - s.radius, s.center.z + s.radius])
        return {
            'xmin': min(xs), 'xmax': max(xs),
            'zmin': min(zs), 'zmax': max(zs)
        }

    def __repr__(self):
        return f"PartProfile(Segments={len(self.segments)})"


class MachiningFeature:
    def __init__(self, feature_type: str, z_start: float, z_end: float, x_start: float, x_end: float, extra: dict = None):
        self.type = feature_type  # OD_TURN, FACE, TAPER, CHAMFER, ARC, GROOVE, THREAD
        self.z_start = float(z_start)
        self.z_end = float(z_end)
        self.x_start = float(x_start)  # Note: DXF gives radius, but feature double it for DIAMETER representation
        self.x_end = float(x_end)      # Diameter representation
        self.extra = extra if extra else {}

    def __repr__(self):
        return f"MachiningFeature(Type={self.type}, Z_Start={self.z_start:.3f}, Z_End={self.z_end:.3f}, X_Start={self.x_start:.3f}, X_End={self.x_end:.3f}, Extra={self.extra})"
