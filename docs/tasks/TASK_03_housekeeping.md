# Task 03: housekeeping before the Julia solver

Put this file in `docs/tasks/` and tell Claude Code: "Read CLAUDE.md, then do
docs/tasks/TASK_03_housekeeping.md." All rules of CLAUDE.md hold. This task writes no solver code.

The user's decisions on the open issues of `docs/CHANGES_REPORT.md` are below. If a line here and the user's
message disagree, follow the user's message.

## 1. Theory document

The user puts `sorogym_theory_tunable_stiffness_fin.md` in `docs/theory/`. Check that it is there and
that CLAUDE.md's references to "the theory document" point to
`docs/theory/sorogym_theory_tunable_stiffness_fin.md`. Update those references. Do not edit the
theory document itself; questions about it go to the user.

## 2. Open issues from Task 02

| Issue | Decision |
| --- | --- |
| 4. `Box2D`, `pygame-ce`, `swig` in `requirements.txt` | Ask the user whether any of their own code outside SoRoGym needs them. If not, remove the three lines. |
| 5. `pyproject.toml` | Add a minimal one (setuptools, package directory `python/sorogym`, dependencies read from `requirements.txt` or listed the same), so `pip install -e .` works. Keep `pytest.ini` working. |
| 6. Observation bounds | Leave unbounded for now. Revisit once the physical values are set. |
| 7. VarFlExI gust model | When `Disturbance.jl` is written later, port `freestream.jl` exactly as it is, axis mapping included, and add a test that compares the port against the Julia original on a few points. Record the axis mapping as an open question for the user in the report. Do not change it now. |

## 3. Tests that depend on a fixed path

`tests/test_sine_controller.py` skips the two SoftZoo comparison tests unless the clone is at
`/home/dysco/Neeraj/softzoo`. Read the path from an environment variable `SOFTZOO_PATH` instead, with
that path as the default, and say in the skip message which variable to set.

## 4. Check and report

Run the full test suite again and save the output to `docs/test_logs/task03_pytest.txt`. Update
`docs/CHANGES_REPORT.md` and the CLAUDE.md update log as section 7 says.
