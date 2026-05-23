import os
import re
import ezdxf
from .geometry_model import Point2D, LineSegment, ArcSegment

class DXFParser:
    def __init__(self, filepath):
        self.filepath = filepath
        self.doc = None
        self.units = "mm"
        self.scale_factor = 1.0  # multiplier to convert to mm
        self.lines = []
        self.arcs = []
        self.circles = []
        self.texts = []
        self.bounds = {'xmin': 0.0, 'xmax': 0.0, 'zmin': 0.0, 'zmax': 0.0}

    def parse(self):
        """Loads and extracts raw geometric and textual entities from DXF."""
        if not os.path.exists(self.filepath):
            raise FileNotFoundError(f"DXF file not found: {self.filepath}")

        self.doc = ezdxf.readfile(self.filepath)
        self._determine_units()
        self._extract_entities()
        self._compute_raw_bounds()
        self._filter_out_borders()
        
        return {
            'lines': self.lines,
            'arcs': self.arcs,
            'circles': self.circles,
            'texts': self.texts,
            'bounds': self.bounds
        }

    def _determine_units(self):
        """Checks $INSUNITS and sets conversion scale factors to mm."""
        # $INSUNITS values: 1 = Inches, 4 = Millimeters, 5 = Centimeters, 6 = Meters
        try:
            insunits = self.doc.header.get('$INSUNITS', 4)
            if insunits == 1:
                self.units = "inches"
                self.scale_factor = 25.4
            elif insunits == 5:
                self.units = "cm"
                self.scale_factor = 10.0
            elif insunits == 6:
                self.units = "meters"
                self.scale_factor = 1000.0
            else:
                self.units = "mm"
                self.scale_factor = 1.0
        except Exception:
            self.units = "mm"
            self.scale_factor = 1.0

    def _extract_entities(self):
        msp = self.doc.modelspace()
        
        # 1. Parse LINE entities
        for line in msp.query('LINE'):
            start = line.dxf.start
            end = line.dxf.end
            
            # Map CAD X, Y to Lathe X, Z coordinates.
            # Usually, Z is the drawing's horizontal axis (Y=0 axis) and X is the vertical axis.
            # Let's map DXF X coordinate to Lathe Z (length), and DXF Y to Lathe X (radius).
            # This is the most common drawing standard where the spindle axis lies on horizontal X/Z.
            # Let's check which way is standard. The build guide says:
            # "Assume lathe part is always drawn in the XZ plane (X = radius, Z = length along axis)"
            # Wait, standard CAD draws along horizontal (X) and vertical (Y).
            # If standard CAD horizontal is X and vertical is Y:
            # Horizontal (DXF X) maps to Lathe Z (length).
            # Vertical (DXF Y) maps to Lathe X (radius).
            # Let's write the mapping clearly: Z = DXF_X * scale_factor, X = DXF_Y * scale_factor.
            # Let's check: "Z position where feature begins, X position where feature ends (radius, double it)"
            # That perfectly matches Z mapping to DXF X, and X mapping to DXF Y!
            # Let's do this mapping: Lathe X = DXF Y, Lathe Z = DXF X.
            z1 = start.x * self.scale_factor
            x1 = start.y * self.scale_factor
            z2 = end.x * self.scale_factor
            x2 = end.y * self.scale_factor
            
            self.lines.append(LineSegment(Point2D(x1, z1), Point2D(x2, z2)))

        # 2. Parse ARC entities
        for arc in msp.query('ARC'):
            cx = arc.dxf.center.y * self.scale_factor  # X is radius (Y in DXF)
            cz = arc.dxf.center.x * self.scale_factor  # Z is length (X in DXF)
            radius = arc.dxf.radius * self.scale_factor
            start_angle = arc.dxf.start_angle
            end_angle = arc.dxf.end_angle
            
            self.arcs.append(ArcSegment(Point2D(cx, cz), radius, start_angle, end_angle))

        # 3. Parse CIRCLE entities
        for circle in msp.query('CIRCLE'):
            cx = circle.dxf.center.y * self.scale_factor
            cz = circle.dxf.center.x * self.scale_factor
            radius = circle.dxf.radius * self.scale_factor
            self.circles.append({
                'center': (cx, cz),
                'radius': radius
            })

        # 4. Parse LWPOLYLINE / POLYLINE entities
        for poly in msp.query('LWPOLYLINE POLYLINE'):
            points = []
            for p in poly.get_points():
                # p can be (x, y, [start_width, end_width, bulge])
                z = p[0] * self.scale_factor
                x = p[1] * self.scale_factor
                points.append(Point2D(x, z))
                
            # Create lines from polyline points
            for i in range(len(points) - 1):
                self.lines.append(LineSegment(points[i], points[i+1]))
            if poly.is_closed and len(points) > 2:
                self.lines.append(LineSegment(points[-1], points[0]))

        # 5. Parse TEXT / MTEXT
        for text in msp.query('TEXT MTEXT'):
            content = text.dxf.text if hasattr(text.dxf, 'text') else ""
            if not content and hasattr(text, 'text'):
                content = text.text
            
            # Clean up rich text formatting codes in MTEXT (like \A1; \P etc.)
            content = re.sub(r'\\^[^\\]*\\', '', content)  # remove formatting
            content = re.sub(r'\\[A-Za-z0-9_]+;', '', content)
            content = content.replace('{', '').replace('}', '').strip()
            
            insert = text.dxf.insert
            tx = insert.y * self.scale_factor
            tz = insert.x * self.scale_factor
            self.texts.append({
                'content': content,
                'point': (tx, tz)
            })

    def _compute_raw_bounds(self):
        """Finds bounding box bounds of all loaded elements."""
        if not self.lines and not self.arcs:
            self.bounds = {'xmin': 0.0, 'xmax': 0.0, 'zmin': 0.0, 'zmax': 0.0}
            return
        
        xs = []
        zs = []
        for line in self.lines:
            xs.extend([line.start.x, line.end.x])
            zs.extend([line.start.z, line.end.z])
        for arc in self.arcs:
            xs.extend([arc.start.x, arc.end.x])
            zs.extend([arc.start.z, arc.end.z])
            
        self.bounds = {
            'xmin': min(xs), 'xmax': max(xs),
            'zmin': min(zs), 'zmax': max(zs)
        }

    def _filter_out_borders(self):
        """
        Filters out title block borders and far-away labels.
        Heuristic: Assumes lathe parts are relatively small and drawn close to (0,0).
        If an entity is extremely far (e.g. > 500mm radius or too long), we filter it out.
        """
        # Lathe parts typically have a max radius of 200mm and length within +/- 500mm
        filtered_lines = []
        for line in self.lines:
            if abs(line.start.x) < 300.0 and abs(line.end.x) < 300.0 and abs(line.start.z) < 1000.0 and abs(line.end.z) < 1000.0:
                filtered_lines.append(line)
        self.lines = filtered_lines
        
        filtered_arcs = []
        for arc in self.arcs:
            if abs(arc.center.x) < 300.0 and abs(arc.center.z) < 1000.0:
                filtered_arcs.append(arc)
        self.arcs = filtered_arcs
        
        self._compute_raw_bounds()
