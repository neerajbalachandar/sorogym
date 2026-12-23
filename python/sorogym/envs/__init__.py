# Registration pattern adapted from Evolution Gym, evogym/envs/__init__.py
# (https://github.com/EvolutionGym/evogym, commit f63c649).
# Copyright (c) 2022 jagdeepsb
#
# MIT License
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
#
# Changed for SoRoGym: SoRoGym's two fin environments under the "sorogym/" namespace,
# with max_episode_steps read from configs/fin_base.yaml instead of a fixed number;
# registration is skipped when the id is already registered.
"""Gymnasium registration of the SoRoGym environments (importing sorogym registers them)."""

from gymnasium.envs.registration import register, registry

from sorogym.config import load_config
from sorogym.envs.fin_env import FinEnv

_CYCLES_PER_EPISODE = load_config()["cycles_per_episode"]

for _id, _entry_point in (
    ("sorogym/FinEfficiency-v0", "sorogym.envs.fin_env:make_fin_efficiency_env"),
    ("sorogym/FinThrust-v0", "sorogym.envs.fin_env:make_fin_thrust_env"),
):
    if _id not in registry:
        register(id=_id, entry_point=_entry_point, max_episode_steps=_CYCLES_PER_EPISODE)

__all__ = ["FinEnv"]
