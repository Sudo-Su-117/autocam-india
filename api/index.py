import os
import shutil
import tempfile
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Import existing core modules
from core.config_manager import ConfigManager
from core.dxf_parser import DXFParser
from core.geometry_cleaner import GeometryCleaner
from core.feature_recognizer import FeatureRecognizer
from core.machining_planner import MachiningPlanner
from core.toolpath_generator import ToolpathGenerator
from core.gcode_generator import GCodeGenerator
from core.validator import GCodeValidator
from simulator.parser import GCodeSimulatorParser
from core.geometry_model import Point2D, LineSegment, PartProfile

app = FastAPI(title="AutoCAM India API", description="Serverless DXF to G-Code CNC Turning API")

# Enable CORS for clean frontend hosting integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

config_mgr = ConfigManager()

class GenerateRequest(BaseModel):
    profile_points: list  # list of [x, z] coordinate nodes
    texts: list           # list of {'content': str, 'point': [x, z]}
    material: str
    machine: str
    stock_dia: float
    stock_len: float


@app.get("/api/health")
def health_check():
    return {"status": "healthy", "engine": "AutoCAM India Core V1.0"}


@app.post("/api/upload")
async def upload_dxf(file: UploadFile = File(...)):
    """Receives the DXF file upload, parses, cleans, and returns geometry node paths."""
    if not file.filename.lower().endswith('.dxf'):
        raise HTTPException(status_code=400, detail="Only DXF vector formats supported.")

    # Write stream to a temporary file
    with tempfile.NamedTemporaryFile(delete=False, suffix=".dxf") as tmp:
        shutil.copyfileobj(file.file, tmp)
        tmp_path = tmp.name

    try:
        # 1. Parse DXF
        parser = DXFParser(tmp_path)
        parsed = parser.parse()

        # 2. Clean & chain
        cleaner = GeometryCleaner(parsed)
        profile = cleaner.clean_and_chain()

        # 3. Extract points sequence forming the chained profile for drawing
        points = []
        for s in profile.segments:
            points.append([s.start.x, s.start.z])
        if profile.segments:
            points.append([profile.segments[-1].end.x, profile.segments[-1].end.z])

        # Strip complex objects from texts for JSON serialization
        json_texts = []
        for item in parsed.get('texts', []):
            json_texts.append({
                'content': item['content'],
                'point': list(item['point'])
            })

        return {
            "success": True,
            "filename": file.filename,
            "profile_points": points,
            "texts": json_texts,
            "warnings": cleaner.warnings,
            "errors": cleaner.errors,
            "materials": list(config_mgr.materials.keys()),
            "machines": list(config_mgr.machines.keys()),
            "defaults": config_mgr.defaults
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"DXF Processing Error: {str(e)}")
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


@app.post("/api/generate")
def generate_gcode(req: GenerateRequest):
    """Processes profile coordinates and plans operations to generate and validate G-code."""
    try:
        # 1. Reconstruct PartProfile chain from incoming coordinates array
        profile = PartProfile()
        pts = req.profile_points
        if len(pts) < 2:
            raise HTTPException(status_code=400, detail="Invalid profile coordinate data.")

        for i in range(len(pts) - 1):
            p1 = Point2D(pts[i][0], pts[i][1])
            p2 = Point2D(pts[i+1][0], pts[i+1][1])
            profile.add_segment(LineSegment(p1, p2))

        # Reconstruct texts
        raw_texts = []
        for t in req.texts:
            raw_texts.append({
                'content': t['content'],
                'point': tuple(t['point'])
            })

        # 2. Run feature recognition
        recognizer = FeatureRecognizer(profile, raw_texts)
        features = recognizer.recognize_features()

        # 3. Run machining planner
        planner = MachiningPlanner(features, req.material, req.machine, config_mgr)
        operations = planner.plan_operations(req.stock_dia)

        # 4. Generate toolpath sequences
        toolpath_gen = ToolpathGenerator(operations, req.stock_dia, req.stock_len)
        toolpaths = toolpath_gen.generate_toolpaths()

        # 5. Output G-code
        gcode_gen = GCodeGenerator(toolpaths, req.machine)
        gcode = gcode_gen.generate()

        # 6. Safety validation
        validator = GCodeValidator(gcode)
        val_report = validator.validate()

        # 7. Simulator parsing (extract coordinates path)
        sim_parser = GCodeSimulatorParser(gcode)
        motion_steps = sim_parser.parse()

        json_steps = []
        for step in motion_steps:
            json_steps.append({
                'type': step.type,
                'x': step.x,
                'z': step.z,
                'line_no': step.line_no
            })

        return {
            "success": True,
            "gcode": gcode,
            "validation": {
                "safe": val_report["safe"],
                "errors": val_report["errors"],
                "warnings": val_report["warnings"]
            },
            "simulation_steps": json_steps
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"G-code Generation Failure: {str(e)}")


# Serve static web frontend files (HTML/CSS/JS) locally
from fastapi.responses import FileResponse

@app.get("/")
def read_index():
    current_dir = os.path.dirname(os.path.abspath(__file__))
    parent_dir = os.path.abspath(os.path.join(current_dir, ".."))
    return FileResponse(os.path.join(parent_dir, "index.html"))

@app.get("/style.css")
def read_style():
    current_dir = os.path.dirname(os.path.abspath(__file__))
    parent_dir = os.path.abspath(os.path.join(current_dir, ".."))
    return FileResponse(os.path.join(parent_dir, "style.css"), media_type="text/css")

@app.get("/script.js")
def read_script():
    current_dir = os.path.dirname(os.path.abspath(__file__))
    parent_dir = os.path.abspath(os.path.join(current_dir, ".."))
    return FileResponse(os.path.join(parent_dir, "script.js"), media_type="application/javascript")

