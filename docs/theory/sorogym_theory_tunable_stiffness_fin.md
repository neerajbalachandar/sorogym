# SoRoGym theory: tunable-stiffness fin

Dec 22, 2026 · @Neeraj Balachandar

## Scope

The first SoRoGym robot is a rigid fin that pitches passively about a torsional spring at a pivot a distance x\_p behind its leading edge, while its pivot is heaved by an actuator in a uniform stream of water. It follows the tunable-stiffness tail of [Zhong 2021](https://doi.org/10.1126/scirobotics.abe4088), where a tendon sets the stiffness of the tail joint and the best tendon tension grows with swimming speed squared so that the fin stays at resonance.

The fin is a good first case for control co-design because one quantity, the spring stiffness, is a design variable when it is fixed and a control input when it is tuned. It is coupled to the flapping kinematics through the fluid-structure resonance, so neither can be chosen well without the other.

The solver must predict the thrust, the input power and the efficiency over the range where the best designs sit. [Quinn 2015](https://doi.org/10.1017/jfm.2015.35) found that the most efficient heave and pitch motions of a flexible panel lie at resonance and at the largest amplitude that keeps the flow attached. Zhong’s thin-airfoil model overpredicted the best tension above about 4 Hz, by 24 % at 6 Hz, which the authors attribute to a detached leading-edge vortex. The new solver therefore has to represent leading-edge separation, which VarFlExI does not.

| Quantity | Role | Symbol |
| --- | --- | --- |
| Spring stiffness | design variable, or control input when tuned during a run | k(t) |
| Fin chord, span and pivot position | design variables | c, b, x\_p |
| Heave amplitude and frequency at the pivot | control inputs | h\_0, f |
| Free-stream gust | disturbance | d(t) |
| Thrust, input power, pitch angle, pivot moment | outputs | T, P, θ, M\_p |

The chordwise sections of the fin stay rigid, which the lifting surface represents exactly. A fin that bends along its chord, like Quinn’s panel, is outside this first case.

All parts of the solver use one frame, the same as VarFlExI’s. The x axis points downstream, the y axis along the span, and the z axis across the stream in the plane of the heave. The heave h moves the pivot along z. The pitch angle θ turns the fin about the pivot line, which is parallel to y, and is positive nose up, so a positive θ moves the leading edge towards +z and the trailing edge towards −z. Setting x\_p = 0 puts the pivot at the leading edge, as in Zhong’s tail.

## Fluid model

The flow outside the fin and its wake is taken as incompressible and irrotational, so all vorticity sits either on the fin (bound) or in the wake (free). This is the same split as in VarFlExI. What changes is how the bound vorticity is represented.

VarFlExI carries one bound vortex per spanwise station at the quarter chord. That fixes the lift of each section but says nothing about how vorticity is spread along the chord, and leading-edge separation depends on exactly that spread. The fin’s mean surface is therefore divided into N\_c chordwise by N\_s spanwise panels, each carrying a vortex ring of strength Γ\_ij. Following the standard unsteady vortex-lattice method (Katz and Plotkin 2001), the front segment of each ring lies at the quarter of its panel and its control point at three quarters.

The fin must not let fluid through it. At every control point the normal component of the velocity relative to the fin is zero. The relative velocity is the free stream with its gust, the velocity induced by the bound rings and by the wake particles, minus the velocity of the fin surface.

```latex
\left( \bm{u}_\infty + \bm{u}_d + \bm{u}_b[\Gamma] + \bm{u}_w - \bm{v}_{\mathrm{fin}} \right) \cdot \bm{n} = 0
```

The bound term is linear in the ring strengths, so for a given fin position the condition is a dense linear system A Γ = r of size N\_c N\_s. The matrix A depends only on the fin’s shape and position, and the right-hand side carries the free stream, the wake and the fin motion.

The trailing edge sheds vorticity at every step. The last chordwise row of rings is released into the wake with the strength it has at the end of the step. Because a shed ring keeps that strength, the total circulation of fin and wake does not change, which is Kelvin’s theorem for the discrete system. The released segments are converted into rVPM particles and evolved by the rVPM equations and the fast multipole method already used in VarFlExI, with viscous core spreading.

Within one time step the wake particles do not move. The coupled step only needs their induced velocity at the N\_c N\_s control points, which is cheap to evaluate even when the fin position is updated during the iterations of that step. The particles are advanced once, after the step has converged.

## Leading-edge shedding

A thin section starts to shed a leading-edge vortex when the suction at its rounded leading edge can no longer be sustained. In thin-airfoil theory the bound vorticity of a section is a Fourier series in the angle φ, with the chordwise position x = (c/2)(1 − cos φ) measured from the leading edge.

```latex
\gamma(\phi) = 2U \left[ A_0 \, \frac{1 + \cos\phi}{\sin\phi} + \sum_{n \ge 1} A_n \sin n\phi \right]
```

Only the A\_0 term is singular at the leading edge, and the leading-edge suction grows with its square. [Ramesh 2014](https://doi.org/10.1017/jfm.2014.297) (not read in full) called A\_0 the leading-edge suction parameter (LESP). They showed that a section sheds a leading-edge vortex when the LESP exceeds a critical value that depends on the section shape and the Reynolds number but not on the motion. U is the free-stream speed.

The lattice gives A\_0 directly. In each spanwise strip, the bound vortex at the quarter of chordwise panel k has strength g\_k = Γ\_k − Γ\_{k−1}, the difference of neighbouring rings. The same quantity follows from the series by integrating γ over the panel, which can be done in closed form because dx = (c/2) sin φ dφ.

```latex
g_k = U c \left[ A_0 \left( \phi + \sin\phi \right) + \sum_{n \ge 1} A_n \int \sin n\phi \, \sin\phi \, \mathrm{d}\phi \right]_{\phi_k^-}^{\phi_k^+}
```

With fewer coefficients than chordwise panels, a least-squares fit of this relation to the N\_c panel strengths gives A\_0 and the next few coefficients for each strip. A flat plate at a steady angle of attack α has A\_0 = α and all other coefficients zero, which is the first check of the estimate.

The shedding rule follows Ramesh 2014. While |A\_0| stays below the critical value, nothing is shed from the leading edge. Once it is exceeded, a particle is released at the leading edge of that strip, with the strength that brings A\_0 back to the critical value with the sign of A\_0. The shed strength is then one more unknown of the coupled step, active only in strips where the limit is reached.

For a finite wing, the rule is applied strip by strip with the critical value of the two-dimensional section. An AFOSR report from the same group ([report AD1016222](https://apps.dtic.mil/sti/pdfs/AD1016222.pdf)) found that leading-edge vortex initiation on finite wings starts where the spanwise maximum of the suction parameter reaches the section’s critical value, and agrees with CFD across many planforms. It also found discrepancies at aspect ratio 2, where the unmodelled roll-up of the tip vortex matters. The journal versions are [Hirato 2019](https://doi.org/10.2514/1.c035124) (not read in full) and [Hirato 2021](https://doi.org/10.1017/jfm.2020.896) (not read in full). A low-aspect-ratio fin will therefore need its tip behaviour checked.

The critical value is an input set by the section and the Reynolds number, not something the solver computes. The criterion sits behind one function that receives a strip’s panel strengths, local velocity, chord and time step and returns whether to shed and the constraint on A\_0. LESP is the first implementation, and a better model replaces it without changes elsewhere.

## Loads and added mass

The load on the fin has two parts. The first comes from bound vorticity moving relative to the fluid, and the second from bound vorticity changing in time.

The first part is the Kutta–Joukowski force on every bound segment. A segment of strength g and vector l, seeing the local velocity relative to the fin u\_rel at its midpoint (without its own induced velocity), carries the force below. The transverse segments use the chordwise ring differences and the chordwise segments the spanwise differences.

```latex
\bm{F}_{\mathrm{KJ}} = \rho \, g \left( \bm{u}_{\mathrm{rel}} \times \bm{l} \right)
```

For an attached thin section this force is perpendicular to the local flow, so its component along the chord is the leading-edge suction that produces thrust. When the LESP is held at its critical value, the suction is capped as well, and the shed leading-edge vorticity changes the loads through its induced velocity. No separate drag correction is added.

The second part comes from the time derivative of the potential in the unsteady Bernoulli equation. It adds a normal force on each panel of area A\_k and normal n\_k.

```latex
\bm{F}_{k,\mathrm{unsteady}} = \rho \, A_k \, \frac{\mathrm{d}\Gamma_k}{\mathrm{d}t} \, \bm{n}_k
```

This term carries the added mass of the water around the fin, together with part of the unsteady circulatory lift. In VarFlExI it was switched off, because it had the wrong sign and about 2.5 times the correct size. The added mass was instead put into the plate as the strip value ρπc²/4, which covers heave only and gives twice the two-dimensional pitch inertia. For a fin whose main motion is pitch, that approximation is not acceptable.

The new solver keeps the unsteady term and evaluates it implicitly, with the ring strengths of the new time level. The added mass then follows from the fin’s actual shape, pivot and motion, and enters the coupled step without a separate model. Its sign and size are fixed by one check, the lift and moment of a high-aspect-ratio fin in small harmonic heave and pitch against Theodorsen’s solution, with both its circulatory and non-circulatory parts.

The pitching moment about the pivot is the moment of all segment and panel forces about the pivot line, positive nose up. It is the fluid load in the fin equation of the next section.

## Fin dynamics

The fin is rigid, so its motion has two coordinates, the heave h of the pivot, which the actuator prescribes, and the pitch angle θ about the pivot, which is free and positive nose up. For a tail beating sideways, heave is the lateral motion and gravity plays no part, so it is left out.

A point at distance x behind the pivot along the chord, negative for points ahead of it, sits at X = x cos θ downstream and Z = h − x sin θ across the stream. Integrating its kinetic energy over the fin, with mass m, first moment S\_p and moment of inertia I\_p about the pivot, gives

```latex
T = \tfrac{1}{2} I_p \dot\theta^2 + \tfrac{1}{2} m \dot h^2 - S_p \, \dot h \, \dot\theta \cos\theta
```

The spring stores the energy ½ k(t) θ², where the stiffness may change in time when it is tuned. Lagrange’s equation for θ, with a linear damping c in the joint and the fluid moment M\_p of the previous section as the generalized force, gives the equation of motion

```latex
I_p \ddot\theta + c \, \dot\theta + k(t) \, \theta = M_p + S_p \, \ddot h \cos\theta
```

The last term is the inertial forcing of the pitch by the heave of the pivot. It vanishes when the pivot is at the fin’s centre of mass. The equation holds for large pitch angles, which the fin needs near its best designs. Its added mass is not written here, because it is contained in M\_p through the unsteady term.

The same Lagrangian, written for h, gives the force F\_h that the heave actuator must supply, where F\_z is the fluid force across the stream.

```latex
F_h = m \ddot h - S_p \left( \ddot\theta \cos\theta - \dot\theta^2 \sin\theta \right) - F_z
```

The pitch equation is a single ordinary differential equation. It is advanced with the generalized-alpha method, using the coefficient file copied from VarFlExI, so the time integration of the body is second order as before.

## Coupled step

In water the added mass of a thin fin is several times its own mass. VarFlExI’s validation plates carried 7.2 and 4.9 times their mass in added water. A staggered scheme hands the fluid load to the body one exchange late. For added mass that lag gives an error that is multiplied by −m\_a/m\_s at every exchange, so it diverges whenever the added mass is larger than the body mass, whatever the time step ([Causin 2005](https://doi.org/10.1016/j.cma.2004.12.005)). VarFlExI avoided this by moving a strip added mass into the plate. The new solver avoids it by solving the fluid and the fin together in one step.

The unknowns of a step are the ring strengths at the new time level, the new pitch angle and, in strips where the LESP limit is active, the leading-edge shed strengths. The step has two useful properties. For a given pitch angle the fluid problem is linear in the ring strengths. The fin has one free coordinate, so the structural equation is a single scalar residual in θ.

The ring strengths’ time derivative is taken by a second-order backward difference, so the unsteady force, and with it the added mass, depends on the unknown new strengths. The added-mass load therefore sits on the same side of the equation as the fin’s own inertia, with no lag between them. This is why the step stays stable at any mass ratio.

One step proceeds as follows.

1. Predict the new pitch angle from the generalized-alpha predictor.
2. For the trial angle, place the fin, compute its surface velocity, and evaluate the wake’s induced velocity at the control points. The particles themselves do not move.
3. Solve the linear system for the ring strengths. In strips where |A\_0| exceeds the critical value, replace the no-shedding condition with the constraint on A\_0 and solve for the shed strength as well. Update this set of active strips until it stops changing.
4. Compute the loads, including the unsteady term, and the moment about the pivot.
5. Evaluate the residual of the fin equation and update the angle by Newton’s method. The derivative needs one extra fluid solve. Return to step 2 until the residual is below tolerance.
6. Release the trailing-edge row and any leading-edge vortices as particles, then advance all particles once with the rVPM equations and the fast multipole method.
7. Record the energy balance and the total circulation for the checks below.

Each Newton iteration costs one dense solve of size N\_c N\_s and one evaluation of the wake velocity at N\_c N\_s points. The expensive particle advance happens once per step, as in VarFlExI, so the implicit step costs little more than the staggered one. It also removes the first-order error of the staggered exchange.

Whether the generalized-alpha setting ρ∞ = 0 is still needed has to be checked. VarFlExI needed it to damp a plate mode that the staggered exchange amplified, and the rigid fin has no such mode.

## Performance and environment

The thrust is the upstream component of the total fluid force, averaged over a flapping cycle. The input power is what the heave actuator delivers, F\_h times the heave velocity, averaged over the same cycle. If the stiffness changes within a cycle, the tendon also does work at the rate ½ (dk/dt) θ², which is added to the input. The propulsive efficiency is then

```latex
\eta = \frac{\overline{T} \, U_\infty}{\overline{P}_{\mathrm{in}}}
```

Energy gives an independent check of these quantities. Over every step, the work of the actuators must equal the change in the fin’s kinetic and spring energy, plus the energy dissipated in the joint, plus the work done on the fluid by the fin surface. The work on the fluid is the negative of the fluid force times the velocity of the points where it acts. Any mismatch beyond the discretization error points to an error in the loads, most likely in the unsteady term.

The Gymnasium environment wraps the coupled solver, with one environment step covering one flapping cycle.

| Item | Content |
| --- | --- |
| Action | heave amplitude, frequency and spring stiffness for the next cycle, each within set bounds |
| Disturbance | a free-stream gust: mean flow, linear shear and a travelling sinusoid, ported from VarFlExI’s gust model |
| Observation | pitch amplitude and its phase behind the heave, cycle-mean thrust, input power and pivot moment |
| Reward | efficiency or thrust, chosen in the configuration |

The gust model is ported from VarFlExI unchanged. Each gust component varies along an axis across itself, the x component with y, the y component with z and the z component with x. This is what keeps the gust divergence-free, so it is a valid incompressible flow. The phase is 2πft + k x, so a positive wavenumber moves the gust upstream. A transverse gust carried downstream with the flow needs k\_x = −2πf/U∞. The linear shear term is incompressible only if its gradient matrix has zero trace. The gust is a prescribed velocity field. It enters the boundary condition and carries the wake particles, and its own vorticity is not represented by particles.

Rendering has two outputs, which both read the same solver state. A matplotlib frame of the fin outline, the wake particles and short thrust and pitch traces feeds Gymnasium’s rgb\_array mode and its video recorder. VTK files of the lattice, the particles and the fin, written every set number of steps, go to ParaView.

## Verification targets

The new solver has no results yet. The checks below are the targets it must pass, ordered so that each failure points to one part of the model. Each refinement study reports observed orders with the convergence script copied from VarFlExI.

| Check | What it tests | Pass condition |
| --- | --- | --- |
| Flat plate at a steady angle α | the A\_0 estimate from panel strengths | A\_0 → α and higher coefficients → 0 as N\_c grows |
| Steady high-aspect-ratio rectangular plate | lattice and Kutta–Joukowski loads | lift slope tends to 2π per radian as the aspect ratio grows |
| Impulsive start of a high-aspect-ratio plate | trailing-edge shedding and the wake | lift history follows Wagner’s function |
| Small harmonic heave and pitch, high aspect ratio | the unsteady term and the added mass | lift and moment amplitude and phase follow Theodorsen’s solution, both parts |
| Total circulation | Kelvin’s theorem in the discrete system | fin plus wake circulation constant to round-off |
| Energy balance per step and over a run | loads against fin motion | mismatch falls with the time step and the lattice size |
| Fin mass from 0.1 to 10 times its added mass | stability of the coupled step | the step converges at a fixed time step for every mass ratio |
| Refinement in N\_c, N\_s and the time step | consistency of the whole solver | observed orders approach the expected ones |
| Manufactured solution with a negative control | coupling of fin velocity into the boundary condition | converges with the fin velocity and stalls without it, as in VarFlExI |
| Tunable-stiffness fin of Zhong 2021 | validation of thrust, power and LESP together | trend of best stiffness with frequency, converted to tendon tension, and a pitch lag near 90° at resonance |

The last row is a validation against experiment, not a verification. It needs the fin geometry, mass, moment of inertia and the relation between tendon tension and joint stiffness. The main text of Zhong 2021 gives none of these as numbers. It reports tendon tensions, such as a best tension of 7 ± 0.3 N measured at 6 Hz, and leaves the tail geometry to fig. S2 and the constant of its scaled tension to section S2.1 of the supplementary materials. Shedding cases with published loads, such as the pitch-up flat plates in Ramesh 2014, need that paper’s full text, which I could not open.

## References

- [Zhong 2021](https://doi.org/10.1126/scirobotics.abe4088), Tunable stiffness enables fast and efficient swimming in fish-like robots, Science Robotics
- [Quinn 2015](https://doi.org/10.1017/jfm.2015.35), Maximizing the efficiency of a flexible propulsor using experimental optimization, Journal of Fluid Mechanics
- [Ramesh 2014](https://doi.org/10.1017/jfm.2014.297) (not read in full), Discrete-vortex method with novel shedding criterion for unsteady aerofoil flows with intermittent leading-edge vortex shedding, Journal of Fluid Mechanics
- [Hirato 2019](https://doi.org/10.2514/1.c035124) (not read in full), Vortex-sheet representation of leading-edge vortex shedding from finite wings, Journal of Aircraft
- [Hirato 2021](https://doi.org/10.1017/jfm.2020.896) (not read in full), Flow criticality governs leading-edge-vortex initiation on finite wings in unsteady flow, Journal of Fluid Mechanics
- [Gopalarathnam et al., AFOSR report AD1016222](https://apps.dtic.mil/sti/pdfs/AD1016222.pdf), extension of leading-edge suction to finite wings (first third read)
- [Causin 2005](https://doi.org/10.1016/j.cma.2004.12.005) (not read in full), Added-mass effect in the design of partitioned algorithms for fluid–structure problems, Computer Methods in Applied Mechanics and Engineering
- Katz and Plotkin 2001, Low-Speed Aerodynamics, 2nd edition, Cambridge University Press
- Theodorsen 1935, General theory of aerodynamic instability and the mechanism of flutter, NACA Report 496

Zhong 2021, Quinn 2015 and the AFOSR report were read as automatic summaries of their full text, so check any number from them against the paper before reuse.
