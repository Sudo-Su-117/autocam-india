from .geometry_model import MachiningFeature
from .feeds_speeds import FeedsSpeedsCalculator
from .config_manager import ConfigManager

class MachiningOperation:
    def __init__(self, op_type: str, tool_id: str, rpm: int, feed: float, doc: float, features: list, extra: dict = None):
        self.type = op_type  # FACING, OD_ROUGHING, OD_FINISHING, GROOVING, THREADING
        self.tool_id = tool_id
        self.rpm = rpm
        self.feed = feed
        self.doc = doc
        self.features = features  # The subset of MachiningFeature objects handled in this operation
        self.extra = extra if extra else {}

    def __repr__(self):
        return f"MachiningOperation(Type={self.type}, Tool={self.tool_id}, RPM={self.rpm}, Feed={self.feed}, DOC={self.doc}, Features={len(self.features)})"


class MachiningPlanner:
    def __init__(self, features: list, material: str, machine: str, config_mgr: ConfigManager):
        self.features = features
        self.material = material
        self.machine = machine
        self.config_mgr = config_mgr
        self.calc = FeedsSpeedsCalculator(config_mgr)

    def plan_operations(self, stock_dia: float) -> list:
        """
        Groups recognized features into ordered lathe machining operations.
        Sequence: Facing -> Roughing (G71) -> Finishing (G70) -> Grooving -> Threading
        """
        operations = []
        
        # Split features by type
        facing_features = [f for f in self.features if f.type == 'FACE']
        od_turning_features = [f for f in self.features if f.type in ('OD_TURN', 'TAPER', 'CHAMFER', 'ARC')]
        groove_features = [f for f in self.features if f.type == 'GROOVE']
        thread_features = [f for f in self.features if f.type == 'THREAD']

        # 1. FACING OPERATION
        if facing_features:
            # Look up feeds/speeds for finishing cut on face
            params = self.calc.get_machining_params(self.material, 'finishing', stock_dia, self.machine)
            # Facing is often done using T0101 (roughing tool) or a specific T0505
            operations.append(MachiningOperation(
                op_type='FACING',
                tool_id='T0101',
                rpm=params['rpm'],
                feed=params['feed'],
                doc=params['doc'],
                features=facing_features
            ))

        # 2. OD ROUGHING OPERATION
        if od_turning_features:
            params = self.calc.get_machining_params(self.material, 'roughing', stock_dia, self.machine)
            operations.append(MachiningOperation(
                op_type='OD_ROUGHING',
                tool_id='T0101',  # CNMG Roughing Tool
                rpm=params['rpm'],
                feed=params['feed'],
                doc=params['doc'],
                features=od_turning_features
            ))

        # 3. OD FINISHING OPERATION
        if od_turning_features:
            params = self.calc.get_machining_params(self.material, 'finishing', stock_dia, self.machine)
            operations.append(MachiningOperation(
                op_type='OD_FINISHING',
                tool_id='T0202',  # DNMG Finishing Tool
                rpm=params['rpm'],
                feed=params['feed'],
                doc=params['doc'],
                features=od_turning_features
            ))

        # 4. GROOVING OPERATION
        if groove_features:
            # Process each groove as a separate step
            for idx, gf in enumerate(groove_features):
                # Grooving feed is usually slower
                params = self.calc.get_machining_params(self.material, 'grooving', gf.x_start, self.machine)
                operations.append(MachiningOperation(
                    op_type='GROOVING',
                    tool_id='T0303',  # 3mm Grooving blade
                    rpm=params['rpm'],
                    feed=params['feed'],
                    doc=params['doc'],
                    features=[gf],
                    extra={'index': idx + 1}
                ))

        # 5. THREADING OPERATION
        if thread_features:
            for idx, tf in enumerate(thread_features):
                params = self.calc.get_machining_params(self.material, 'threading', tf.x_start, self.machine)
                operations.append(MachiningOperation(
                    op_type='THREADING',
                    tool_id='T0404',  # 60deg Threading Tool
                    rpm=params['rpm'],
                    feed=params['feed'],
                    doc=params['doc'],
                    features=[tf],
                    extra={
                        'index': idx + 1,
                        'pitch': tf.extra.get('pitch', 1.5),
                        'nominal_dia': tf.extra.get('nominal_dia', tf.x_start)
                    }
                ))

        return operations
