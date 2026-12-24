"""Strict loader of SoRoGym's flat YAML configuration (CLAUDE.md section 2).

Every key must be in SCHEMA; unknown keys, missing keys, nested mappings and values of
the wrong type are errors. A value of None (YAML null) means "not set yet": loading
accepts it, and ``require`` stops with an error naming the key when code needs it.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

import yaml

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
BASE_CONFIG_PATH = REPOSITORY_ROOT / "configs" / "fin_base.yaml"

# Fin design parameters, in FinDesign field order.
DESIGN_KEYS = (
    "chord",
    "span",
    "pivot_position",
    "fin_mass",
    "first_moment_about_pivot",
    "moment_of_inertia_about_pivot",
    "joint_damping",
    "spring_stiffness_minimum",
    "spring_stiffness_maximum",
    "lesp_critical_value",
)

_NUMBER = "number"
_INTEGER = "integer"
_BOOLEAN = "boolean"
_STRING = "string"


def _vector(length: int) -> tuple[str, int]:
    return ("vector", length)


# key -> (kind, may be null, allowed strings or None)
SCHEMA: dict[str, tuple[Any, bool, tuple[str, ...] | None]] = {}
for _key in DESIGN_KEYS:
    SCHEMA[_key] = (_NUMBER, True, None)
    SCHEMA[f"{_key}_lower_bound"] = (_NUMBER, True, None)
    SCHEMA[f"{_key}_upper_bound"] = (_NUMBER, True, None)
SCHEMA.update(
    {
        "free_stream_speed": (_NUMBER, True, None),
        "heave_amplitude_minimum": (_NUMBER, True, None),
        "heave_amplitude_maximum": (_NUMBER, True, None),
        "frequency_minimum": (_NUMBER, True, None),
        "frequency_maximum": (_NUMBER, True, None),
        "freestream_gradient": (_vector(9), False, None),
        "freestream_oscillation_minimum": (_vector(3), False, None),
        "freestream_oscillation_maximum": (_vector(3), False, None),
        "freestream_wavenumber": (_vector(3), False, None),
        "freestream_frequency_minimum": (_NUMBER, False, None),
        "freestream_frequency_maximum": (_NUMBER, False, None),
        "freestream_reference": (_vector(3), False, None),
        "cycles_per_episode": (_INTEGER, False, None),
        "task": (_STRING, False, ("efficiency", "thrust")),
        "backend": (_STRING, False, ("julia_fin", "julia_test", "stub")),
        "render_fps": (_NUMBER, False, None),
        "render_trace_length": (_INTEGER, False, None),
        "write_vtk_during_evaluation": (_BOOLEAN, False, None),
        "seed": (_INTEGER, False, None),
        "sine_controller_type": (_STRING, False, ("pure", "basis")),
        "sine_controller_strength": (_NUMBER, False, None),
        "sine_controller_omega_multiplier": (_NUMBER, False, None),
        "sine_controller_number_of_waves": (_INTEGER, False, None),
        "sine_controller_omegas": (("list", None), False, None),
        "cmaes_generations": (_INTEGER, False, None),
        "cmaes_population": (_INTEGER, False, None),
        "cmaes_initial_step": (_NUMBER, False, None),
        "cmaes_episodes_per_candidate": (_INTEGER, False, None),
        "ppo_total_timesteps": (_INTEGER, False, None),
        "ppo_steps_per_update": (_INTEGER, False, None),
        "ppo_evaluation_episodes": (_INTEGER, False, None),
        "codesign_inner_loop": (_STRING, False, ("cmaes", "ppo")),
        "codesign_generations": (_INTEGER, False, None),
        "codesign_population": (_INTEGER, False, None),
        "codesign_initial_step": (_NUMBER, False, None),
        # Flow and numerical settings of the Julia solver (Task 06).
        "fluid_density": (_NUMBER, True, None),
        "lattice_chordwise_panels": (_INTEGER, True, None),
        "lattice_spanwise_panels": (_INTEGER, True, None),
        "steps_per_cycle": (_INTEGER, True, None),
        "ramp_cycles": (_NUMBER, True, None),
        "generalized_alpha_spectral_radius": (_NUMBER, True, None),
        # Used only by the julia_test backend (Task 06; test backend, not physics).
        "test_pitch_mode": (_STRING, True, ("prescribed", "oscillator")),
        "test_pitch_amplitude": (_NUMBER, True, None),
        "test_pitch_phase_lag": (_NUMBER, True, None),
        "test_wake_length_chords": (_NUMBER, True, None),
        # Animations (Task 07).
        "animation_frames_per_second": (_NUMBER, False, None),
        "animation_width_pixels": (_INTEGER, False, None),
        "animation_height_pixels": (_INTEGER, False, None),
        "animation_gif_scale": (_NUMBER, False, None),
    }
)

# Keys the julia_test backend needs set (besides the fin design and the action bounds).
JULIA_TEST_KEYS = (
    "free_stream_speed",
    "fluid_density",
    "lattice_chordwise_panels",
    "lattice_spanwise_panels",
    "steps_per_cycle",
    "ramp_cycles",
    "generalized_alpha_spectral_radius",
    "test_pitch_mode",
    "test_pitch_amplitude",
    "test_pitch_phase_lag",
    "test_wake_length_chords",
)


class ConfigError(ValueError):
    """A configuration file or override does not match SCHEMA."""


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _check_value(key: str, value: Any) -> Any:
    kind, nullable, allowed = SCHEMA[key]
    if value is None:
        if nullable:
            return None
        raise ConfigError(f"configuration key '{key}' may not be null")
    if kind == _NUMBER:
        if not _is_number(value):
            raise ConfigError(f"configuration key '{key}' must be a number, got {value!r}")
        return float(value)
    if kind == _INTEGER:
        if not isinstance(value, int) or isinstance(value, bool):
            raise ConfigError(f"configuration key '{key}' must be an integer, got {value!r}")
        return int(value)
    if kind == _BOOLEAN:
        if not isinstance(value, bool):
            raise ConfigError(f"configuration key '{key}' must be true or false, got {value!r}")
        return value
    if kind == _STRING:
        if not isinstance(value, str) or (allowed is not None and value not in allowed):
            raise ConfigError(f"configuration key '{key}' must be one of {allowed}, got {value!r}")
        return value
    # vector or list of numbers
    _, length = kind
    if not isinstance(value, list) or not all(_is_number(v) for v in value):
        raise ConfigError(f"configuration key '{key}' must be a list of numbers, got {value!r}")
    if length is not None and len(value) != length:
        raise ConfigError(f"configuration key '{key}' must have {length} values, got {len(value)}")
    if length is None and len(value) == 0:
        raise ConfigError(f"configuration key '{key}' must not be empty")
    return [float(v) for v in value]


def validate(raw: Mapping[str, Any], source: str = "configuration") -> dict[str, Any]:
    """Check a complete configuration mapping against SCHEMA and return a typed copy."""
    if not isinstance(raw, Mapping):
        raise ConfigError(f"{source}: the top level must be a mapping")
    unknown = sorted(set(raw) - set(SCHEMA))
    if unknown:
        raise ConfigError(f"{source}: unknown configuration keys {unknown}")
    missing = sorted(set(SCHEMA) - set(raw))
    if missing:
        raise ConfigError(f"{source}: missing configuration keys {missing}")
    return {key: _check_value(key, raw[key]) for key in SCHEMA}


def load_config(
    path: str | Path | None = None, overrides: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    """Load a flat YAML file (default configs/fin_base.yaml), apply overrides, validate.

    Overrides use the same strict rules: an unknown key is an error.
    """
    path = Path(path) if path is not None else BASE_CONFIG_PATH
    with open(path, encoding="utf-8") as handle:
        raw = yaml.safe_load(handle) or {}
    if not isinstance(raw, dict):
        raise ConfigError(f"{path}: the top level must be a mapping")
    merged = dict(raw)
    if overrides:
        unknown = sorted(set(overrides) - set(SCHEMA))
        if unknown:
            raise ConfigError(f"overrides: unknown configuration keys {unknown}")
        merged.update(overrides)
    return validate(merged, source=str(path))


def require(config: Mapping[str, Any], keys) -> None:
    """Stop with an error naming every key in ``keys`` that is still null."""
    unset = [key for key in keys if config.get(key) is None]
    if unset:
        raise ConfigError(
            "these configuration values are not set yet (marked '# to be set from "
            f"Zhong 2021 / the section's data' or '# to be set by the user'): {unset}"
        )
