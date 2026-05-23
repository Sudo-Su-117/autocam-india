import math
from .config_manager import ConfigManager

class FeedsSpeedsCalculator:
    def __init__(self, config_mgr: ConfigManager):
        self.config_mgr = config_mgr

    def calculate_spindle_speed(self, vc: float, diameter_mm: float, max_rpm: int) -> int:
        """
        Calculates spindle RPM from cutting speed (Vc) and workpiece diameter (D).
        RPM = (Vc * 1000) / (pi * D)
        """
        if diameter_mm <= 0:
            return 100
        
        rpm = (vc * 1000.0) / (math.pi * diameter_mm)
        # Round to nearest 50 RPM as standard practice
        rounded_rpm = int(round(rpm / 50.0) * 50)
        # Clamp to machine hardware limits
        clamped_rpm = min(max_rpm, max(100, rounded_rpm))
        return clamped_rpm

    def get_machining_params(self, material_name: str, operation_type: str, diameter_mm: float, machine_name: str) -> dict:
        """
        Looks up materials DB and returns RPM, feed rate, and DOC for an operation.
        """
        # operation_type can be 'roughing', 'finishing', 'grooving', 'threading'
        ops = self.config_mgr.get_material_ops(material_name)
        
        # Fallback to standard if operation type is missing
        params = ops.get(operation_type, ops.get("roughing", {"vc": 100.0, "feed": 0.2, "doc": 1.5}))
        
        machine_specs = self.config_mgr.get_machine_specs(machine_name)
        max_rpm = machine_specs.get("max_rpm", 3000)
        
        rpm = self.calculate_spindle_speed(params["vc"], diameter_mm, max_rpm)
        
        return {
            "rpm": rpm,
            "feed": params["feed"],
            "doc": params["doc"],
            "vc": params["vc"]
        }
