import unittest
import sys
import os

# Add parent directory to path so tests can run easily
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from core.geometry_model import Point2D, LineSegment, ArcSegment, PartProfile
from core.geometry_cleaner import GeometryCleaner
from core.feature_recognizer import FeatureRecognizer
from core.machining_planner import MachiningPlanner
from core.toolpath_generator import ToolpathGenerator
from core.gcode_generator import GCodeGenerator
from core.validator import GCodeValidator
from core.config_manager import ConfigManager

class TestAutoCAMCorePipeline(unittest.TestCase):
    def setUp(self):
        self.config_mgr = ConfigManager()
        
        # Construct a mock geometry dictionary representing a stepped shaft with:
        # 1. Facing pass at Z=0 from X=0 to X=15
        # 2. Chamfer from (15, 0) to (18, -3)
        # 3. Small diameter turn at X=18 from Z=-3 to Z=-20
        # 4. Groove (slot) down to X=15 between Z=-20 and Z=-25
        # 5. Large diameter turn at X=24 from Z=-25 to Z=-50
        
        self.raw_geometry = {
            'lines': [
                LineSegment(Point2D(0.0, 0.0), Point2D(15.0, 0.0)),         # Facing profile line
                LineSegment(Point2D(15.0, 0.0), Point2D(18.0, -3.0)),       # Chamfer
                LineSegment(Point2D(18.0, -3.0), Point2D(18.0, -20.0)),     # Plain turn OD 1
                LineSegment(Point2D(18.0, -20.0), Point2D(15.0, -20.0)),    # Groove plunge down
                LineSegment(Point2D(15.0, -20.0), Point2D(15.0, -25.0)),    # Groove bottom horizontal
                LineSegment(Point2D(15.0, -25.0), Point2D(24.0, -25.0)),    # Groove retract/plunge up to larger OD
                LineSegment(Point2D(24.0, -25.0), Point2D(24.0, -50.0))     # Plain turn OD 2
            ],
            'arcs': [],
            'circles': [],
            'texts': [
                {'content': 'M36x2.0', 'point': (18.0, -10.0)}  # Thread note matching OD 1 diameter (36mm)
            ]
        }

    def test_geometry_cleaner(self):
        cleaner = GeometryCleaner(self.raw_geometry)
        profile = cleaner.clean_and_chain()
        
        self.assertEqual(len(cleaner.errors), 0, f"Geometry cleaner failed: {cleaner.errors}")
        self.assertEqual(len(profile.segments), 7, "Cleaned profile should have exactly 7 segments")
        
        # Verify right-to-left sorting (Z values should monotonically decrease)
        prev_z = profile.segments[0].start.z
        for s in profile.segments:
            self.assertTrue(s.start.z >= s.end.z, "Profile chain does not flow monotonically from right to left!")
            self.assertTrue(s.start.distance_to(s.start) == 0.0)

    def test_feature_recognition(self):
        cleaner = GeometryCleaner(self.raw_geometry)
        profile = cleaner.clean_and_chain()
        
        recognizer = FeatureRecognizer(profile, self.raw_geometry['texts'])
        features = recognizer.recognize_features()
        
        # Expecting: 1 Facing, 1 Chamfer, 1 Thread (overrides turning), 1 Groove, 1 OD turning
        feature_types = [f.type for f in features]
        
        self.assertIn('FACE', feature_types, "Failed to recognize FACE feature")
        self.assertIn('CHAMFER', feature_types, "Failed to recognize CHAMFER feature")
        self.assertIn('THREAD', feature_types, "Failed to recognize THREAD feature from M36 annotation")
        self.assertIn('GROOVE', feature_types, "Failed to recognize GROOVE feature")
        self.assertIn('OD_TURN', feature_types, "Failed to recognize OD_TURN feature")

    def test_machining_planning_and_gcode(self):
        cleaner = GeometryCleaner(self.raw_geometry)
        profile = cleaner.clean_and_chain()
        recognizer = FeatureRecognizer(profile, self.raw_geometry['texts'])
        features = recognizer.recognize_features()
        
        planner = MachiningPlanner(features, "Mild Steel (MS)", "Ace Micromatic", self.config_mgr)
        operations = planner.plan_operations(stock_dia=50.0)
        
        self.assertTrue(len(operations) >= 3, "Should schedule at least Facing, OD Roughing, and Finishing")
        
        # Generate toolpaths
        generator = ToolpathGenerator(operations, stock_dia=50.0, stock_len=100.0)
        toolpaths = generator.generate_toolpaths()
        self.assertTrue(len(toolpaths) > 0, "Toolpath generation returned an empty sequence")
        
        # Generate final Fanuc G-code program
        gcode_gen = GCodeGenerator(toolpaths, "Ace Micromatic")
        gcode = gcode_gen.generate()
        
        self.assertIn("G21", gcode, "G-code missing unit specification")
        self.assertIn("T0101", gcode, "G-code missing roughing tool assignment")
        self.assertIn("G71", gcode, "G-code missing G71 canned roughing cycles")
        self.assertIn("G76", gcode, "G-code missing G76 canned threading cycles")

    def test_safety_validator(self):
        # 1. Test Valid safe G-code
        cleaner = GeometryCleaner(self.raw_geometry)
        profile = cleaner.clean_and_chain()
        recognizer = FeatureRecognizer(profile, self.raw_geometry['texts'])
        features = recognizer.recognize_features()
        planner = MachiningPlanner(features, "Mild Steel (MS)", "Ace Micromatic", self.config_mgr)
        operations = planner.plan_operations(stock_dia=50.0)
        toolpaths = ToolpathGenerator(operations, stock_dia=50.0, stock_len=100.0).generate_toolpaths()
        gcode = GCodeGenerator(toolpaths, "Ace Micromatic").generate()
        
        validator = GCodeValidator(gcode, chuck_z_limit=-80.0)
        results = validator.validate()
        self.assertTrue(results['safe'], f"Valid program marked unsafe: {results['errors']}")
        
        # 2. Test dangerous collision triggers: coordinates beyond chuck face boundary
        bad_gcode = gcode + "\nG01 Z-95.0 F0.2 (DANGEROUS DEEP CUT)"
        bad_validator = GCodeValidator(bad_gcode, chuck_z_limit=-80.0)
        bad_results = bad_validator.validate()
        self.assertFalse(bad_results['safe'], "Validator failed to flag deep chuck zone violation!")
        self.assertTrue(any("chuck collision" in err['message'].lower() for err in bad_results['errors']))

if __name__ == "__main__":
    unittest.main()
