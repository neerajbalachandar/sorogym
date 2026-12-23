"""Observed order of the lift slope under lattice refinement (Task 05 Part 3 test 3).

Reads output/refinement.csv written by run_refinement.jl and uses verification/convergence.py.
There is no exact lift slope for the finite plate, so the error measure of level k is the
change to the next finer level, |Q_k - Q_(k+1)|, with the refinement scale of level k
(1/N_c, 1/N_s, or 1/N_s for the "both" series, where N_c = N_s/8). Pairwise orders are then
log(d_k / d_(k+1)) / log 2 for successive changes.

Run from the repository root:
    .venv/bin/python verification/steady_lift_slope/analyze_refinement.py
Output: output/refinement_orders.csv, output/refinement_orders.txt, output/refinement_<series>.png/.pdf
"""

from __future__ import annotations

import csv
import io
import sys
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import convergence  # noqa: E402  (verification/convergence.py, copied from VarFlExI)

OUTPUT = HERE / "output"


def main() -> None:
    rows = list(csv.DictReader(open(OUTPUT / "refinement.csv", encoding="utf-8")))
    report = io.StringIO()
    table_rows = []
    with redirect_stdout(report):
        print("Lift slope of a flat plate, aspect ratio 16, 2 degrees: observed orders under refinement")
        print("error measure: change of the lift slope to the next finer level")
        for series, scale_name, panels_key in (("both", "1/spanwise panels", "spanwise_panels"),
                                               ("chordwise", "1/chordwise panels", "chordwise_panels"),
                                               ("spanwise", "1/spanwise panels", "spanwise_panels")):
            levels = [r for r in rows if r["series"] == series]
            slopes = [float(r["lift_slope_per_radian"]) for r in levels]
            centres = [float(r["centre_of_pressure_fraction_of_chord"]) for r in levels]
            scales = [1.0 / int(r[panels_key]) for r in levels]
            slope_changes = [abs(slopes[k] - slopes[k + 1]) for k in range(len(slopes) - 1)]
            centre_changes = [abs(centres[k] - centres[k + 1]) for k in range(len(centres) - 1)]
            columns = {"lift slope change": slope_changes, "centre of pressure change": centre_changes}
            convergence.print_table(f"series '{series}'", scale_name, scales[:-1], columns)
            orders = convergence.observed_orders(scales[:-1], slope_changes)
            centre_orders = convergence.observed_orders(scales[:-1], centre_changes)
            print(f"   lift slope: pairwise orders {orders['pairwise']}, least-squares slope {orders['least_squares']}")
            print(f"   centre of pressure: pairwise orders {centre_orders['pairwise']}, least-squares slope {centre_orders['least_squares']}")
            print(f"   finest lift slope {slopes[-1]!r} per radian")
            convergence.plot_convergence(OUTPUT / f"refinement_{series}", scales[:-1], columns, expected=1.0,
                                         xlabel=scale_name, ylabel="change to the next finer level",
                                         title=f"Flat plate, aspect ratio 16, 2 degrees: refinement series '{series}'")
            for k in range(len(slope_changes)):
                table_rows.append({
                    "series": series,
                    "chordwise_panels": levels[k]["chordwise_panels"],
                    "spanwise_panels": levels[k]["spanwise_panels"],
                    "scale": scales[k],
                    "lift_slope_change_to_next_level": slope_changes[k],
                    "order_lift_slope": "" if k == 0 or orders["pairwise"][k - 1] is None else orders["pairwise"][k - 1],
                    "centre_of_pressure_change_to_next_level": centre_changes[k],
                    "order_centre_of_pressure": "" if k == 0 or centre_orders["pairwise"][k - 1] is None
                    else centre_orders["pairwise"][k - 1],
                })
    text = report.getvalue()
    print(text)
    (OUTPUT / "refinement_orders.txt").write_text(text, encoding="utf-8")
    with open(OUTPUT / "refinement_orders.csv", "w", newline="", encoding="utf-8") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(table_rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(table_rows)


if __name__ == "__main__":
    main()
