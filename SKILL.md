
> A _state machine_ in _PLC_ programming is also commonly known as a _"finite state machine"_
> Utilizing the S(-tructure)S(-ystem)C(-omponent) approach.

## Intro

When creating _state machines_ for _PLCs_,there are fixed implementation requirements and considerations to be taken.

_State machines_ may be designed for two purposes, each with examples given as subpoints:

- Control flow of a full system
    - A machine
    - A plant
    - A process
- Control flow of a component or a smaller, reusable system
    - Pneumatic and/or hydraulic cylinders
    - Motion control blocks
    - State tracking of external, auxilliary devices that do not offer transparent state commnication over communication protocols (analog machinery offering only analog sensors and actuators)

A component or reusable system is in terms of coverage always a subset of a full system. However, information can become abstracted when passing to the superset.

## Design

Designing a state-machine is highly dependend on the implementation strategy. Each design offers differing qualities, advantages and disadvantages.

### Types of state machines

| Name            | Change condition & architecture                                                                                     | Mathematical logic                                  |
| --------------- | ------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------- |
| Moore Machine   | Current state only                                                                                                  | Sn(t) = f (Sp(t), X(t))<br>Y(t) = h (Sp(t))         |
| Mealy Machine   | Current state + input                                                                                               | Sn(t) = f( Sp(t),X(t))<br>Y(t) = h (Sp(t), X(t))    |
| Letcher Machine | Latches used for I,O and feedback(state), avoids ephemeral sensors changing results ad-hoc.<br>Uses a clock signal. | Sn(t+x) = f(Sp(t), X(t))<br>Y(t+x) = h(Sp(t), X(t)) |

### State machine encoding style

Describes the encoding style of the _state identifier_. The _state identifier_ is to be declared as `state` inside the implementation and is locally scoped. _State identifiers_ are to be always declared as an value pertaining to an `ENUM`.

| Encoding       | Description                                                                                                      | possible states                        |
| -------------- | ---------------------------------------------------------------------------------------------------------------- | -------------------------------------- |
| Binary         | Ordinary incrementation (default if value not defined)                                                           | 1 Byte has 256 states                  |
| One Hot        | Every bit represents one state, only one can be active at any given time                                         | 1 Byte has 8 states                    |
| Hamming 2 code | Distance between current and next state are two bits. Can detect 1 bit of error but cannot correct it            | A(n,d) -> A(8,2) = 128 possible states |
| Hamming 3 code | Distance between current and next state are three bits. Can detect 2 bits of error and can correct a 1 bit error | A(n,d) -> A(8,3) = 20 possible states  |
## Required assets

The following structures and _POUs_ will be needed.
- `FB` named appropriately, in accordance with [[#Naming conventions]]
- `ENUM` named after its owning `FB`; apply the prefix/casing from
  [[#Naming conventions]] for the target vendor (there is no universal
  `enum` prefix)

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
