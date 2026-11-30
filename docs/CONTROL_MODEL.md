# Sampled control engineering specification

## Scope and architecture

The plant is the existing reduced nonlinear dynamic MESH model. See
DYNAMIC_MODEL.md for governing balances, VLE, energy references and limitations.
No steady-state snapshots or linear responses replace the transient plant.

CV order: drum liquid inventory M0 [kmol], kettle M21 [kmol], distillate benzene
xD [mol/mol], bottoms toluene 1-xB [mol/mol]. MV order: D, B, reflux L0 [kmol/h],
reboiler QR [kW]. PID uses these four fixed pairings. D/B act directly (increasing
inventory increases withdrawal); L0/QR reverse (positive purity error increases
input). Positive composition sensitivity was checked using a local step model;
full 4×4 finite-horizon sensitivity is exported with tuning. Cross-coupling is
strong: pairing signs do not imply decoupled behavior.

In manual mode all four MVs follow explicit operator targets subject to the same
bounds and slew limits. In PID four loops operate. In MPC all four loops are
coordinated by one optimizer; there are no competing regulatory writers. The PID
states track actual outputs in the background and provide the fallback when MPC
fails, exceeds its local validity radius, or cannot model feed-temperature input.
Missing measurements hold all four actuators (not an industrial safety system).
Pressure and condenser duty cannot be assigned to controllers.

## PID equations and tuning

For error e=r-y and signed gain K:

- I[k] = I[k-1] + K e[k] Ts/Ti
- d[k] = (Tf d[k-1] + y[k]-y[k-1])/(Tf+Ts)
- u_raw[k] = K e[k] + I[k] - K Td d[k] (Td term absent in PI)
- u[k] = projection of demand onto amplitude AND slew-rate bounds
- I[k] += u[k]-u_raw[k] (external-reset anti-windup, including rate limits)

Derivative is on measurement, avoiding setpoint derivative kick. Mode transfer
initializes I=u_actual-Ke and derivative to zero; first control sample tracks
actual actuator outputs. Later samples obey rate limits. Manual-to-auto,
auto-to-manual and PID-to-MPC transitions are recorded. Reset reconstructs the
activation configuration, seed, controller state and initial plant. Later manual
mode/setpoint edits do not modify that saved reset configuration.

Default inventory PI tuning uses integrating gain -1/3600 (kmol/s)/(kmol/h),
IMC lambda=120 s, signed K=-3600/(2 lambda)=-15, Ti=4 lambda=480 s.
Composition defaults are **model-derived initial tunings**, not plant tunings:
central finite differences of the actual RHS, local linear step responses sampled
at 30 s through 3600 s with proportional inventory stabilization, bounded FOPDT
least-squares fit, then K=tau/[Kprocess(lambda+delay)], Ti=tau and
lambda=max(300,tau,3 delay). Fits with normalized RMS >0.2 or wrong gain signs
are rejected. Fitted time constants may exceed the identification window; this
is explicitly extrapolative and conservative, not independent identification.

For all proposed gains, the augmented sampled linear PID matrix (including
integral and filtered derivative states) is checked: spectral radius above
1+1e-7 rejects activation. This is a **local ideal-sensor unsaturated stability
screen**, not a global proof with delays, saturation or nonlinearities. Physical
trajectory gates remain active. Custom PI/PID gains and action are schema-checked;
unsupported pairing signs are rejected. Nonlinear scenarios accompany the tuning.

## Linear MPC

Linearize the 44 physical states at the numerically accepted steady solution:
A=df/dx, B=df/du and E=df/dd for d=(F,zF), C=dh/dx. Use central differences,
state increment 1e-6, input increments [50,50,100,1300]×1e-5, disturbance
increments [1e-3,1e-5]. The matrix exponential of the augmented continuous model
provides exact zero-order-hold discrete A,B,E. Linear prediction is checked
against a small nonlinear input step in tests.

The optimizer receives the simulator's exact internal states (explicit ideal
full-state feedback). Delayed/noisy output measurements give a constant horizon
output-bias correction. This is **not an estimator of unmeasured plant states**.
Future measured feed disturbances are held constant; there is no future-event
preview. Feed-temperature modeling is not implemented in MPC and invokes PID
fallback. Model validity guard: maximum absolute deviation of normalized physical
states from the linearization point must not exceed configurable radius 0.3.
That radius is an illustrative safeguard, not an experimentally certified region.

Default sample 5 s, prediction horizon 24 steps (120 s), move horizon 4 (20 s).
Last optimized absolute input is held after the move horizon. Cost is weighted
squared output error plus weighted squared input increments plus 1e4 times a
shared output-bound slack squared. Output scales [5,5,.005,.005]; input scales
[50,50,100,1300]. Default CV weights [2,2,1,1], move penalties [.1,.1,.2,.2].
These are editable design choices, not energy optimization or fitted physical data.

SciPy SLSQP solves the convex quadratic objective under linear constraints with
analytic gradient, maximum 120 iterations and ftol=1e-8. Input amplitude and move
constraints are hard. Output bounds are soft via a nonnegative scaled slack.
The previous input sequence is shifted for warm starts. Success additionally
requires finite values and independently checked constraint error <1e-6.
Optimizer termination, iterations, constraint residual, slack and fallback are
recorded. A successful optimization is not plant feasibility or global stability.
The nonlinear plant's existing physical gates can still stop the trajectory.

## Sensors, actuators and sampled integration

Default sensors are ideal: zero noise/delay/filter, available, seed42. Gaussian
noise standard deviations use CV units; no clipping hides impossible readings.
Sample every N control intervals; delay_samples counts **sensor acquisitions**.
The initial measurement fills the delay buffer. First-order filter alpha is
sensor_period/(filter_time+sensor_period). Seeds and buffers are session-local.

Default illustrative input bounds: D/B 10–100 kmol/h, reflux50–180 kmol/h,
QR1000–1650 kW. Rates: [.5,.5,.5,5] input-units/s. Bounds must contain initial
actuators and fit the plant's operating limits. Conflicting rate/amplitude bounds
reject the trajectory; physical states are never clipped. A controller exclusively
owns these four MVs, so dynamic MV disturbance requests are rejected when attached.
Feed changes continue through the existing disturbance scheduler.

Integration advances to min(next report, feed event, control sample, final time).
At a control sample: evaluate measurements, compute demand, constrain actuator,
then continue the same nonlinear physical state with held inputs. The first
sample after activation/switch is a bumpless tracking sample. Reporting, numerical
max-step, controller sample, sensor sampling and wall pacing are distinct.
Failed action validation restores controller internals and retains last accepted
plant state. Control execution uses two extra **quadratures**, not physical
states, to integrate QR and |QC| in kWh along the physical RHS. This avoids using
trapezoids across discrete actuator changes for energy accounting.

## Metrics, comparisons and exports

IAE=integral |e|dt (CV-unit·s); ISE=integral e²dt (CV-unit²·s);
ITAE=integral (t-t_start)|e|dt (CV-unit·s²), trapezoidal on controller samples.
Settling: after last detected feed/setpoint event, first sample after which error
stays inside [.05 kmol,.05 kmol,.0005,.0005] for the rest of the observed horizon,
with at least30 s remaining. This finite observation is not asymptotic settling.
Rise10–90% and overshoot are only defined for one setpoint change; otherwise null.
Terminal error is reported separately. No asymptotic steady-state error is claimed.
Actuator movement=sum |du| in each input unit. Output violations and saturation
durations are left-held sample estimates, not continuous extremum guarantees.
Energy is obtained from physical integration quadratures. Metrics cover the common
retained observation window; older frames may have been discarded.

Four scenarios use independent plants with identical steady initialization,
holdups, tolerances, seed, horizon, limits and event time20 s:
A zF .5→.4; B F→1.1F; C feasible product targets obtained by an actual steady
MESH solve at 1.01× initial reflux ratio and unchanged D; D QR upper bound becomes
min(original upper,nominal QR+1 kW) with bottoms target+0.002 (capped .999).
D is an **illustrative equipment constraint**, not measured capacity. It does not
pretend all targets remain feasible. Any failed plant run invalidates comparison;
fallback counts and constraint violations must be read even when all runs finish.
MPC is not expected to dominate every metric.

CSV/Excel comparison export includes all actual CV, SP and MV samples; Excel's
second sheet stores reproducible configuration and complete metrics. JSON includes
plant frames, tuning, residuals and failure details. Same seed permits repeated
stochastic comparisons. UI uses actual API responses, never saved benchmark files
as live results. Shared plant snapshots continue to drive charts and the 3D twin.

## API and resource limits

/api/control/sessions/{id}/configure POST: complete ControlConfig, idle/paused.
GET /{id}: configuration, actions, transitions and bounded history.
POST /{id}/mode, /setpoints, /manual: checkpoint-safe changes.
GET /{id}/tuning, /metrics. Update tuning/MPC/sensors/bounds through configure.
POST /api/control/benchmarks starts an asynchronous comparison; GET
/benchmarks/{key} polls status/result; GET /benchmarks/{key}/export/{csv,xlsx,json}.
POST /benchmark is also available for synchronous programmatic use.

One concurrent benchmark; last two jobs kept, completed jobs expire on new-job
cleanup after30min. Maximum1800 s comparison, 80 prediction steps, 10 moves,
1000 control records/session and100 transitions; counters disclose truncation.
Existing maximum4 sessions and1000 plant frames remain. Local one-worker service;
no public authentication, shared multiworker state or durable session store.

## Sources

- SciPy SLSQP API: https://docs.scipy.org/doc/scipy/reference/optimize.minimize-slsqp.html
- APMonitor PID implementation concepts (measurement derivative and anti-windup):
  https://www.apmonitor.com/pdc/index.php/Main/ProportionalIntegralDerivative
- The local predictive model is derived from this repository's documented nonlinear
  equations. No external HYSYS or experimental controller benchmark is available.
