# Task 02: environment layer of SoRoGym, modelled on Evolution Gym and SoftZoo

Put this file in `docs/tasks/` of the sorogym repository and tell Claude Code:
"Read CLAUDE.md, then do docs/tasks/TASK_02_environment_layer.md."

All rules of `CLAUDE.md` still hold (ask before anything big, no commits or
pushes by Claude, never delete code, report only what was run).

## Part 0: corrections to CLAUDE.md (do first)

1. Section 2 has the rule "`backends/varflexi/` is read-only ...", and section 8 says
   "Nothing in the VarFlExI repository ... is changed from SoRoGym". Neither is what
   the user said. Replace both with this text, word for word:

   > SoRoGym is built from VarFlExI step by step, not all at once. The copy in
   > `backends/varflexi/` may be changed, one part at a time, after the user approves
   > that change. Each change is logged in the update log and in
   > `docs/CHANGES_REPORT.md` with the files touched and why. The separate VarFlExI
   > repository is changed only when the user asks for it.

2. Add an update-log entry at the top saying that these two rules were corrected and why.

## Part 1: get the reference repositories (read only)

Ask the user where they cloned them. If they are not cloned yet, ask the user to run:

```bash
git clone https://github.com/zswang666/softzoo.git
git clone https://github.com/EvolutionGym/evogym.git
```

Keep both **outside** the sorogym repository (for example next to it). Do not
vendor them and do not add them as dependencies. Both are MIT-licensed: any file
adapted from them keeps the original copyright line and the MIT notice at the
top, with a line saying what was changed.

What to take from each, and what not to:

| Source | Take | Do not take |
| --- | --- | --- |
| EvoGym `evogym/envs/base.py`, `evogym/envs/walk.py`, `evogym/envs/__init__.py` | The Gymnasium pattern: the design (EvoGym's `body`) is passed to the environment's constructor; `action_space` and `observation_space` are built from the design; environments are registered with `gymnasium.envs.registration.register(id=..., entry_point=..., max_episode_steps=...)`; `render_mode` in `metadata`. | The C++ voxel simulator and the voxel design space. |
| EvoGym `examples/ga`, `examples/bo`, `examples/ppo` | The structure of the co-design outer loop: propose a design, train a controller for it, score it, keep the best. | Their PPO implementation (`examples/externals`); use stable-baselines3 instead. |
| SoftZoo `softzoo/envs/objectives/base.py` | The task split: a task class with `reset`, `get_obs`, `get_reward`, `get_done`, separate from the environment and from the physics. | Everything that imports `taichi` (`softzoo/engine`, `softzoo/envs/base_env.py`, `algorithms/cppn_neat/run.py`, `algorithms/diffsim`). |
| SoftZoo `algorithms/controllers/sinwave.py` (`PureSinWaveOpenLoop`, `SinWaveOpenLoop`) and `random.py` | The sine-basis open-loop controller parameterization (amplitude, frequency, phase per actuator; sum of sine bases). These are plain PyTorch and do not import Taichi. | Their `update(grad)` methods, which need a differentiable simulator. SoRoGym's solver is not differentiable; optimize these controllers with CMA-ES instead. Rewrite them in NumPy, so no PyTorch is needed for them. |
| SoftZoo `softzoo/envs/design_space/` | The idea of a design-representation class with a fixed parameter vector and bounds. | The voxel, point-cloud and mesh representations (Open3D, PyTorch3D). The fin's design is a short vector of physical parameters. |
| SoftZoo `algorithms/rl/` | Nothing; it is a fork of rl-baselines3-zoo on the old `gym` API. | All of it. |

## Part 2: files to create in `python/sorogym/`

Wait for the user's approval of the folder move in CLAUDE.md's update log
(`sorogym/` to `python/sorogym/`) before creating these.

```text
python/sorogym/
├── backends/
│   ├── base.py          SolverBackend protocol and CycleResult
│   ├── stub.py          test-only backend, no physics
│   └── julia_fin.py     placeholder that raises NotImplementedError until the Julia solver exists
├── design/
│   ├── base.py          DesignSpace base class
│   └── fin.py           FinDesign and FinDesignSpace
├── tasks/
│   ├── base.py          Task base class (from SoftZoo objectives/base.py)
│   ├── efficiency.py
│   └── thrust.py
├── envs/
│   ├── fin_env.py       FinEnv(gymnasium.Env)
│   ├── render.py        matplotlib rgb_array renderer
│   └── __init__.py      Gymnasium registration
├── controllers/
│   ├── sine.py          sine-basis open-loop controller (adapted from SoftZoo, NumPy)
│   └── random.py
└── algorithms/
    ├── ppo_train.py     PPO for a fixed design (stable-baselines3)
    ├── cmaes_control.py CMA-ES over sine-controller parameters, fixed design
    └── codesign_loop.py outer loop over designs, inner control optimization (EvoGym pattern)
```

### 2.1 `backends/base.py`

```python
class CycleResult:            # dataclass
    mean_thrust: float        # newton, upstream positive
    mean_input_power: float   # watt (heave actuator, plus tendon work if stiffness changes)
    pitch_amplitude: float    # radian
    pitch_phase_lag: float    # radian, pitch behind heave
    mean_pivot_moment: float  # newton metre
    energy_residual: float    # relative mismatch of the energy balance over the cycle
    unstable: bool

class SolverBackend(Protocol):
    def create(self, design: "FinDesign", config: dict) -> None: ...
    def reset(self, seed: int | None) -> None: ...
    def run_cycle(self, heave_amplitude: float, frequency: float,
                  spring_stiffness: float, gust: dict) -> CycleResult: ...
    def state_arrays(self) -> dict: ...  # fin outline, particle positions and strengths
```

The environment talks only to this protocol. The Julia solver of CLAUDE.md
section 4 is plugged in later as `julia_fin.py`, with no change to the
environment.

### 2.2 `backends/stub.py`

A backend used only by the tests, so the environment layer can be built and
tested before the Julia solver exists. It returns deterministic, smooth values
derived from the action (any simple closed form). Its module docstring and every
plot or log it produces say: "stub backend, not physics". Nothing reports a
result obtained with it as a physical result.

### 2.3 `design/fin.py`

`FinDesign` dataclass: chord, span, pivot position along the chord, fin mass,
first moment and moment of inertia about the pivot, joint damping, spring
stiffness range (minimum, maximum), LESP critical value. `FinDesignSpace` holds
bounds for each, and gives `sample(rng)`, `to_vector()`, `from_vector()` and
`clip()`. Default values are **not** invented: they come from
`configs/fin_base.yaml`, where they stay marked `# to be set from Zhong 2021 /
the section's data` until the user sets them.

### 2.4 `tasks/`

`Task` base with `reset()`, `get_obs(cycle_result)`, `get_reward(cycle_result)`,
`get_done(cycle_result)`, `observation_size`. `EfficiencyTask` rewards
thrust times free-stream speed over input power (zero when thrust is not
positive). `ThrustTask` rewards mean thrust. Both end the episode when
`unstable` is true.

### 2.5 `envs/fin_env.py`

`FinEnv(gymnasium.Env)`, constructed like EvoGym's environments:
`FinEnv(design: FinDesign, task: Task, config: dict, backend: SolverBackend,
render_mode: str | None = None)`.

- One `step` is one flapping cycle.
- Action: heave amplitude, frequency and spring stiffness for the next cycle, as
  a `Box` normalized to [-1, 1] and mapped to the design's bounds.
- Observation: from the task (pitch amplitude, phase lag, mean thrust, mean
  input power, mean pivot moment).
- Disturbance: gust parameters from the configuration, drawn per episode with the
  environment's random generator.
- `metadata = {"render_modes": ["rgb_array"], "render_fps": ...}`.
- Register in `envs/__init__.py`: `sorogym/FinEfficiency-v0` and
  `sorogym/FinThrust-v0`, with `max_episode_steps` from the configuration.

### 2.6 `envs/render.py`

As in CLAUDE.md section 4.2: side view of the fin outline and particles coloured
by strength, with short traces of thrust and pitch, returned as an RGB array.
Off by default. A configuration switch makes the backend write VTK files during
evaluation episodes.

### 2.7 `algorithms/`

- `ppo_train.py`: stable-baselines3 PPO on `FinEnv` for one fixed design.
- `cmaes_control.py`: CMA-ES (`cma` package) over the sine controller's
  parameters for one fixed design, each candidate scored by running episodes.
- `codesign_loop.py`: outer CMA-ES over `FinDesignSpace` vectors; for each
  design, the inner loop is `cmaes_control.py` or `ppo_train.py` (chosen in the
  configuration); records every design, its controller and its score.

These are baselines, in the same role as in EvoGym and SoftZoo. Do not add
other co-design methods.

## Part 3: tests (with the stub backend)

1. `gymnasium.utils.env_checker.check_env` and stable-baselines3's
   `check_env` pass on `FinEnv`.
2. `gymnasium.make("sorogym/FinEfficiency-v0", ...)` works.
3. `RecordVideo` wraps `FinEnv` with `render_mode="rgb_array"` and writes a video.
4. PPO runs for a few thousand steps without error; CMA-ES runs a few
   generations; the co-design loop runs two designs. These tests check that the
   code runs. They measure nothing physical.
5. The adapted sine controller gives the same outputs as SoftZoo's
   `PureSinWaveOpenLoop` for the same parameters (compare on a few inputs).

## Part 4: dependencies

Add to `requirements.txt` with pinned versions: `gymnasium`, `stable-baselines3`,
`cma`, `numpy`, `matplotlib`, `pyyaml`. PyTorch comes in through stable-baselines3
only. Ask the user which Python environment to install into.

## Part 5: report

Update `docs/CHANGES_REPORT.md` and the CLAUDE.md update log as section 7 of
CLAUDE.md says, including which files were adapted from SoftZoo or EvoGym and
what was changed in each.
