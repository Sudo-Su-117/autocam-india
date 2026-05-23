import os
import json

class ConfigManager:
    def __init__(self, data_dir=None):
        self.env = self._load_env()
        
        if data_dir is None:
            # Check override from .env
            env_data_dir = self.env.get("AUTOCAM_DATA_DIR", "").strip()
            if env_data_dir:
                self.data_dir = os.path.abspath(env_data_dir)
            else:
                # Assume data dir is relative to this file
                current_dir = os.path.dirname(os.path.abspath(__file__))
                self.data_dir = os.path.abspath(os.path.join(current_dir, '..', 'data'))
        else:
            self.data_dir = data_dir

        self.materials = self._load_json('materials.json', {})
        self.machines = self._load_json('machines.json', {})
        self.tooling = self._load_json('tooling.json', {})
        self.defaults = self._load_json('defaults.json', {
            "default_material": "Mild Steel (MS)",
            "default_machine": "Ace Micromatic",
            "dxf_snap_tolerance_mm": 0.05,
            "safe_clearance_x_mm": 4.0,
            "safe_clearance_z_mm": 2.0,
            "chuck_safety_margin_z_mm": 10.0
        })

    def _load_env(self) -> dict:
        """Parses the root level .env file without external dependencies."""
        env_dict = {}
        # Locate .env file relative to the project root (config_manager is in core/)
        current_dir = os.path.dirname(os.path.abspath(__file__))
        env_path = os.path.abspath(os.path.join(current_dir, '..', '.env'))
        
        if os.path.exists(env_path):
            try:
                with open(env_path, 'r', encoding='utf-8') as f:
                    for line in f:
                        line = line.strip()
                        if not line or line.startswith('#'):
                            continue
                        if '=' in line:
                            key, val = line.split('=', 1)
                            env_dict[key.strip()] = val.strip()
            except Exception:
                pass
        return env_dict


    def _load_json(self, filename, default_val):
        path = os.path.join(self.data_dir, filename)
        if not os.path.exists(path):
            return default_val
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return default_val

    def get_material_ops(self, material_name):
        return self.materials.get(material_name, self.materials.get("Mild Steel (MS)", {}))

    def get_machine_specs(self, machine_name):
        return self.machines.get(machine_name, self.machines.get("Ace Micromatic", {}))

    def get_tool_info(self, tool_id):
        return self.tooling.get(tool_id, {})
