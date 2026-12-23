"""Tasks of SoRoGym: observation, reward and end of episode, apart from the physics."""

from sorogym.tasks.base import Task
from sorogym.tasks.efficiency import EfficiencyTask
from sorogym.tasks.thrust import ThrustTask


def make_task(name: str, config: dict) -> Task:
    """Return the task named in the configuration ("efficiency" or "thrust")."""
    if name == "efficiency":
        return EfficiencyTask(config)
    if name == "thrust":
        return ThrustTask(config)
    raise ValueError(f"unknown task '{name}'")


__all__ = ["Task", "EfficiencyTask", "ThrustTask", "make_task"]
