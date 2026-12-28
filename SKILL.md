---
name: PLC_Programming
description: Use this skill for good PLC programming practices (Writing ST/SCL), including finite state machines and manufacturer based guidelines to programming styles. Ships with linters!
---

## Intro

When creating _state machines_ for _PLCs_, there are fixed implementation requirements and considerations to be taken.

_State machines_ may be designed for two purposes, each with examples given as subpoints:

- Control flow of a full system
    - A machine
    - A plant
    - A process
- Control flow of a component or a smaller, reusable system
    - Pneumatic and/or hydraulic cylinders
    - Motion control blocks
    - State tracking of external, auxiliary devices that do not offer transparent state communication over communication protocols (e.g. analog machinery offering only analog sensors and actuators)

A component or reusable system is in terms of coverage always a subset of a full system. However, information can become abstracted when passing to the superset.

## Design

Designing a state-machine is highly dependend on the implementation strategy. Each design offers differing qualities, advantages and disadvantages.

### Types of state machines

| Name                         | Change condition & architecture                                                                                     | Mathematical logic                                  |
| ---------------------------- | ------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------- |
| Moore Machine                | Current state only                                                                                                  | Sn(t) = f (Sp(t), X(t))<br>Y(t) = h (Sp(t))         |
| Mealy Machine                | Current state + input                                                                                               | Sn(t) = f( Sp(t),X(t))<br>Y(t) = h (Sp(t), X(t))    |
| Letcher Machine (not a typo) | Latches used for I,O and feedback(state), avoids ephemeral sensors changing results ad-hoc.<br>Uses a clock signal. | Sn(t+x) = f(Sp(t), X(t))<br>Y(t+x) = h(Sp(t), X(t)) |

### State machine encoding style

Describes the encoding style of the _state identifier_. The _state identifier_ is to be declared as `state` inside the implementation and is locally scoped. _State identifiers_ are to be always declared as an value pertaining to an `ENUM`.

| Encoding       | Description                                                                                                      | possible states                        |
| -------------- | ---------------------------------------------------------------------------------------------------------------- | -------------------------------------- |
| Binary         | Ordinary incrementation (default if value not defined)                                                           | 1 Byte has 256 states                  |
| One Hot        | Every bit represents one state, only one can be active at any given time                                         | 1 Byte has 8 states                    |
| Hamming 2 code | Distance between current and next state are two bits. Can detect 1 bit of error but cannot correct it            | A(n,d) -> A(8,2) = 128 possible states |
| Hamming 3 code | Distance between current and next state are three bits. Can detect 2 bits of error and can correct a 1 bit error | A(n,d) -> A(8,3) = 20 possible states  |

## Required assets
The following structures, behaviours and POUs will be needed.
- `FB` named appropriately, in accordance with [Naming conventions](#naming-conventions)
- `ENUM` named after its owning `FB`; apply the prefix/casing from
  [Naming conventions](#naming-conventions) for the target vendor (there is no universal
  `enum` prefix)
- A simulation setup, this setup can be triggered via a variable. Program execution stays the same. Only `FB` inputs will be edited. Simulation status of a machine or `FB` is latched and can only be reset via a power cycle or cold reset.
  `x_isSimulation := x_isSimulation OR x_isSimulationTrigger;`
- `Undefined` state — required. The machine's actual state is unknown at startup or after a cold reset, so execution begins here; it leaves only once a valid start condition has been accepted.
- `Error` state — required. Entered on fault detection; the fault latches until explicitly acknowledged (ACK), preventing silent continuation in an invalid condition.
- `Recovery` state — required. Reached after acknowledgment; it re-establishes a defined operating state (e.g. via re-homing or a controlled restart) before normal operation may resume.

## Implementation Considerations
### Boolean Preprocessing
> Source: https://www.nextgeniiot.com/tools/sensor-debounce-calculator

Boolean inputs need to be properly _debounced_ and preprocessed before reaching the internal logic. The following rule may be employed for evaluating _debouncing_ approaches.

$$
t_{proximity\_sensor} :=
\begin{cases}
	5ms,  & \text{fast sensor and non noisy environment} \newline
	20ms, & \text{slow sensor and noisy environment; near e.g. generators}
\end{cases}
$$
$$
t_{mechanical\_sensor} \in [20ms,100ms] \qquad \text{(depending on needed contact bounce mass and current)}
$$

$$
t_{scan\_time} := 3 * t_{PLC}
$$
$$
t_{noise} := 2.5 * T_{noise}
$$
$$
PT_{TON} := max(t_{proximity\_sensor},t_{mechanical\_sensor},t_{scan\_time},t_{noise})
$$

You are required to use either `TON` or `TOF` timers for debouncing.

### Analog Preprocessing
> Source: https://industrialmonitordirect.com/blogs/knowledgebase/smoothing-analog-signals-in-plcs-filter-methods-guide

Analog inputs require proper weighting. There are various options available:
#### 1. Exponential Moving Average (EMA) Filter
$$
Rate := -\frac{DT}{F_\tau}
$$
$$
K := EXP(Rate)
$$
$$
FILTERED_{OUT} := K \cdot FILTERED_{OUT} + (1-K)\cdot RAW_{INPUT}
$$

| Parameter | Description                      |
| --------- | -------------------------------- |
| `F_tau`   | Desired time constant \[s]       |
| `DT`      | Actual sampling interval \[s]    |
| `K`       | Smoothing coefficient (0.0–0.99) |
#### 2. Moving Average Filter
Requires the implementation of a ring buffer. Implementation is simply achieved via substitution of:
$$
K = \frac{1}{n}
$$
Where $n$ is the sample count (synonymous with ring-buffer size). A higher $n$ increases smoothing but also lag. It is advantageous to store $K$ as a `const REAL`, to avoid multiple division operations.
#### 3. First-Order Lag Filter
Use the OSCAT library. Often times already contained within the IDE of choice.
**FILTER_PT1**: PT1 (first-order lag) element.
Inputs:
- `IN: REAL` (input signal)
- `T: TIME` (time constant)
- `K: REAL` (multiplier)
Outputs:
- `OUT: REAL` (upper output limit)
#### 4. Linear regression filter
Advanced method that fits a first-order line $f(t) := a*t + b$ to recent samples, providing the most accurate filtered value at the current sample moment.
##### Advantages Over Moving Average
- Less lag at the current time point
- Better prediction of trend direction
- Effective for signals with underlying linear drift
##### Disadvantages
- Higher computational overhead
- Requires sufficient sample buffer (minimum 3 points)
- Overkill for simple random noise filtering
### Architectural considerations
Every `FB` of a similar type (e.g. axis, cylinders, strapping machines or handshake systems) have to be initialized and executed in type-similar _POUs_ and called externally and periodically from the main state machine. This means there may be 5 different servo axis running inside the program `AXIS`. They may have different configurations but are all based on the same IO structure and FB behind it.

The layout of state machines requires a conforming implementation to UML-behaviours: [stateMachine.drawio](stateMachine.drawio)

Every sub-machine is owned by its parent. However, any machine that deals with machine-exposed inputs or outputs are called asynchronously. Purely process oriented state machines are to be executed in call order (e.g. handshakes.).
When implementing handshakes for auxiliary machines that do not expose all the required parameters via the IO interface, it is imperative that _TIMERS_ are used as intermediary states to avoid skipping handshake steps due to one _PLC_ being so fast in cycle time to skip a handshake step.
**_TIMERS_ used inside of state machines must be evaluated outside the state machine (at the head of the `FB` or `PROGRAM`) and its IN(PUT) be logically coupled to the state:**
```SCL-declaration
PROGRAM MAIN
VAR
	fbWaitBusy : TON;
	nCurrentState : E_MachineState;
END_VAR
```
```SCL-body
fbWaitBusy( IN := x_bool AND nCurrentState = E_MachineState.WAIT_BUSY,
			PT := T#1500ms);
...
```

---
## Naming conventions

### PLCopen

See [`./PLCopen/namingConventions.md`](./PLCopen/namingConventions.md)

Check with the read-only linter: `python3 PLCopen/lint.py <file.st>` — reports
violations of this document to stdout (and optionally `--log FILE`); never
modifies the source. See `--list-rules` for the rule table.

### Beckhoff

See [`./Beckhoff/namingConventions.md`](./Beckhoff/namingConventions.md)

Check with the read-only linter: `python3 Beckhoff/lint.py <file.st>` — reports
violations of this document to stdout (and optionally `--log FILE`); never
modifies the source. See `--list-rules` for the rule table.

### Siemens

See [`./Siemens/namingConventions.md`](./Siemens/namingConventions.md)

Check with the read-only linter: `python3 Siemens/lint.py <file.st>` — reports
violations of this document to stdout (and optionally `--log FILE`); never
modifies the source. See `--list-rules` for the rule table. Note: the Siemens
rules are provisional and will be adjusted at a later date.
