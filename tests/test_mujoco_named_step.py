"""Named control and integration for an already authored MuJoCo scene."""

import importlib.util
import unittest

from frc_design_kernel.errors import DesignError
from frc_design_kernel.trials import mujoco_run


XML = """
<mujoco>
  <option gravity="0 0 0" timestep=".001"/>
  <worldbody>
    <body name="carrier" pos="0 0 0">
      <joint name="carry" type="slide" axis="1 0 0"/>
      <geom type="box" size=".1 .1 .1"/>
    </body>
    <body name="gate" pos="0 1 0">
      <joint name="open" type="slide" axis="1 0 0"/>
      <geom type="box" size=".1 .1 .1"/>
    </body>
  </worldbody>
  <actuator>
    <motor name="move-carrier" joint="carry" ctrllimited="true" ctrlrange="-2 2"/>
    <motor name="move-gate" joint="open" ctrllimited="true" ctrlrange="-1 1"/>
    <motor name="unbounded" joint="open" ctrllimited="false"/>
  </actuator>
</mujoco>
"""


@unittest.skipUnless(importlib.util.find_spec("mujoco") is not None, "MuJoCo is not installed (the optional extra)")
class NamedSceneStep(unittest.TestCase):
    def setUp(self):
        self.mj = mujoco_run.engine()
        self.model = self.mj.MjModel.from_xml_string(XML)
        self.data = self.mj.MjData(self.model)

    def test_command_moves_requested_body_in_a_scene_without_a_trial_piece(self):
        """Catches binding an actuator to the last or default body instead of the named actuator."""
        for _ in range(10):
            mujoco_run.integrate(self.mj, self.model, self.data, {"move-carrier": 1.0})
        self.mj.mj_fwdPosition(self.model, self.data)
        self.assertGreater(float(self.data.body("carrier").xpos[0]), 0.)
        self.assertEqual(float(self.data.body("gate").xpos[0]), 0.)
        self.assertAlmostEqual(float(self.data.time), .010)

    def test_invalid_batch_does_not_change_control_or_tick(self):
        """Catches unknown, unbounded or invalid values partially changing another actuator or starting a step."""
        for name, value in (("missing", 0), ("move-gate", 1.1), ("unbounded", 0.5),
                            ("move-gate", float("nan")), ("move-gate", True)):
            with self.subTest(name=name, value=value):
                with self.assertRaisesRegex(DesignError, name):
                    mujoco_run.integrate(self.mj, self.model, self.data, {"move-carrier": 1.0, name: value})
                self.assertEqual(self.data.ctrl.tolist(), [0., 0., 0.])
                self.assertEqual(float(self.data.time), 0.)
