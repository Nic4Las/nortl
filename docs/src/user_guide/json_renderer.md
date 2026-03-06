# JSON Renderer

The `JsonRenderer` produces a language-agnostic JSON representation of a noRTL engine. Unlike the `VerilogRenderer`, it does not target any specific HDL. Its output is a structured description of the state machine suitable for further processing, code generation into other languages, visualization tools, or serialization for storage and transfer.

## Usage

```python
from nortl import Engine
from nortl.renderer.json_renderer import JsonRenderer

engine = Engine('my_module')
# ... build the engine ...

renderer = JsonRenderer(engine)

# Get a formatted JSON string
json_str = renderer.render()

# Or get a plain Python dict (useful when composing with other data)
data = renderer.render_dict()
```

## Top-Level Structure

The rendered output is a JSON object with the following top-level keys:

```json
{
  "module":             "<module name>",
  "parameters":         [ ... ],
  "signals":            [ ... ],
  "combinationals":     [ ... ],
  "module_definitions": [ ... ],
  "module_instances":   [ ... ],
  "workers":            { ... }
}
```

The sections are described in detail below.

---

## `parameters`

A list of engine-level parameters (equivalent to Verilog `parameter` declarations).

```json
{
  "name":    "DATA_WIDTH",
  "default": 8,
  "width":   null
}
```

| Field     | Type           | Description                                           |
| --------- | -------------- | ----------------------------------------------------- |
| `name`    | string         | Parameter name.                                       |
| `default` | integer        | Default integer value.                                |
| `width`   | integer / null | Optional explicit bit-width; `null` if not specified. |

---

## `signals`

A list of all non-internal signals (inputs, outputs, and locals). Signals that are generated purely for internal bookkeeping (e.g. state registers) are excluded.

```json
{
  "name":      "data_in",
  "type":      "input",
  "data_type": "logic",
  "pulsing":   false,
  "width":     8
}
```

| Field       | Type                                     | Description                                                                                                                   |
| ----------- | ---------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------- |
| `name`      | string                                   | Signal name.                                                                                                                  |
| `type`      | `"input"` / `"output"` / `"local"`       | Role of the signal in the module interface.                                                                                   |
| `data_type` | string                                   | HDL data type (e.g. `"logic"`).                                                                                               |
| `pulsing`   | boolean                                  | If `true`, the signal automatically resets to zero when not explicitly set in a state.                                        |
| `width`     | integer / [expr node](#expression-nodes) | Bit-width. An integer for fixed-width signals; an [expression node](#expression-nodes) when the width depends on a parameter. |

---

## `combinationals`

A list of continuous (combinational) signal assignments. These correspond to signals defined with `engine.define_local(..., value=expr)` or `engine.define_output(..., value=expr)`.

```json
{
  "signal":     "masked_data",
  "expression": { "type": "bitand", "left": { "type": "signal", "name": "data_in" },
                                    "right": { "type": "signal", "name": "mask" } }
}
```

| Field        | Type                           | Description                           |
| ------------ | ------------------------------ | ------------------------------------- |
| `signal`     | string                         | Name of the driven signal.            |
| `expression` | [expr node](#expression-nodes) | The continuously assigned expression. |

---

## `module_definitions`

A list of Verilog module templates that have been registered with the engine via `engine.define_module()` or `engine.add_module()`. Each definition describes the interface of a black-box module.

```json
{
  "name":         "my_fifo",
  "ports":        ["CLK_I", "RST_ASYNC_I", "WR_EN", "RD_EN", "DATA_IN", "DATA_OUT", "FULL", "EMPTY"],
  "parameters":   { "DATA_WIDTH": 8, "DEPTH": 16 },
  "has_hdl_code": false
}
```

| Field          | Type            | Description                                                                                                                                                                                     |
| -------------- | --------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `name`         | string          | Module name as it appears in the HDL.                                                                                                                                                           |
| `ports`        | list of strings | Ordered list of port names.                                                                                                                                                                     |
| `parameters`   | object          | Module-level parameter names and their default integer values.                                                                                                                                  |
| `has_hdl_code` | boolean         | `true` if inline HDL source code is embedded in the module definition. The raw HDL is not included in the JSON output — it is Verilog-specific and handled separately by the `VerilogRenderer`. |

---

## `module_instances`

A list of instantiated sub-modules. Each entry records the module being instantiated, the parameter values in effect for this instance, and which engine signals are wired to which ports.

```json
{
  "module":   "my_fifo",
  "instance": "U_FIFO_0",
  "parameters": {
    "DATA_WIDTH": { "type": "const", "value": 16, "width": null },
    "DEPTH":      { "type": "const", "value": 16, "width": null }
  },
  "connections": {
    "WR_EN":    { "type": "signal", "name": "fifo_wr" },
    "RD_EN":    { "type": "signal", "name": "fifo_rd" },
    "DATA_IN":  { "type": "signal", "name": "tx_data" },
    "DATA_OUT": { "type": "signal", "name": "rx_data" }
  }
}
```

| Field         | Type   | Description                                                                                                                                                                                |
| ------------- | ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `module`      | string | Name of the module definition being instantiated.                                                                                                                                          |
| `instance`    | string | Instance name.                                                                                                                                                                             |
| `parameters`  | object | Keys are parameter names; values are [expression nodes](#expression-nodes). If a parameter was not explicitly overridden, its default value is wrapped as a `const` node.                  |
| `connections` | object | Keys are port names; values are [expression nodes](#expression-nodes) (always `signal` or `signal_slice`). Only ports explicitly connected via `engine.connect_module_port()` appear here. |

!!! note "Clock and reset connections"
    The `VerilogRenderer` implicitly connects `CLK_I` and `RST_ASYNC_I` to every sub-module unless the module was defined with `_ignore_clk_rst_connection`. The `JsonRenderer` does **not** add these implicit connections — only explicitly wired ports appear in `connections`. A downstream consumer is free to apply its own clock/reset convention.

---

## `workers`

A dictionary of workers, keyed by worker name. Every engine has at least a `"main"` worker. Additional workers correspond to parallel sub-state-machines created via `engine.create_worker()`.

```json
{
  "main": {
    "reset_state": "IDLE",
    "states": [ ... ]
  }
}
```

### States

Each state in the `states` list has the following structure:

```json
{
  "name": "FETCH",
  "assignments": [ ... ],
  "transitions":  [ ... ]
}
```

#### Transitions

```json
{
  "condition":  { "type": "signal", "name": "valid" },
  "next_state": "DECODE"
}
```

| Field        | Type                           | Description                                          |
| ------------ | ------------------------------ | ---------------------------------------------------- |
| `condition`  | [expr node](#expression-nodes) | Condition that must be true to take this transition. |
| `next_state` | string                         | Name of the target state.                            |

#### Assignments

Each element in `assignments` is one of three types, distinguished by the `"type"` field.

**Unconditional assignment** — always applied when in this state:

```json
{
  "type":   "unconditional",
  "signal": "out_valid",
  "value":  { "type": "const", "value": 1, "width": null }
}
```

**Conditional assignment** — applied only when `condition` is true:

```json
{
  "type":      "conditional",
  "signal":    "out_data",
  "condition": { "type": "signal", "name": "en" },
  "value":     { "type": "signal", "name": "in_data" }
}
```

**Selector assignment** — a prioritised or non-prioritised multi-case assignment. The `value` of each case may itself be a [nested selector](#nested-selector) when the original `engine.set_when()` call contained a nested mapping:

```json
{
  "type":     "selector",
  "signal":   "state_out",
  "priority": true,
  "cases": [
    {
      "condition": { "type": "signal", "name": "req_a" },
      "value":     { "type": "const", "value": 1, "width": null }
    },
    {
      "condition": { "type": "signal", "name": "req_b" },
      "value":     { "type": "const", "value": 2, "width": null }
    }
  ],
  "default": { "type": "const", "value": 0, "width": null }
}
```

| Field      | Description                                                                                                |
| ---------- | ---------------------------------------------------------------------------------------------------------- |
| `priority` | `true` if the cases are evaluated in order (i.e. a `default` branch was present in the original selector). |
| `cases`    | Ordered list of `{ condition, value }` pairs.                                                              |
| `default`  | Fallback value when no case matches, or `null`.                                                            |

##### Nested selector

When a selector case itself contains another selector mapping, its `value` becomes a `nested_selector` node with the same `priority`, `cases`, and `default` fields as a top-level selector assignment.

---

## Expression Nodes

All expressions — in assignments, transitions, combinationals, and module connections — are represented as recursive JSON objects. Every node has a `"type"` field that identifies the node kind.

### Primitives

| `type`         | Fields                                                    | Description                                                                                                                            |
| -------------- | --------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| `signal`       | `name: string`                                            | Reference to a named signal.                                                                                                           |
| `signal_slice` | `name: string`, `bit: int` **or** `start: int, stop: int` | Single-bit or range slice of a signal. `start`/`stop` use Verilog-style inclusive bounds (e.g. `start=7, stop=0` means `signal[7:0]`). |
| `parameter`    | `name: string`                                            | Reference to an engine-level parameter.                                                                                                |
| `const`        | `value: int`, `width: int / null`                         | Integer constant. `width` is `null` when no explicit bit-width was given.                                                              |
| `var`          | `value: int`, `width: int / null`                         | Mutable constant (used internally by the scratch manager and other constructs).                                                        |
| `raw`          | `value: string`                                           | Opaque text literal injected via `RawText`. Treat as an uninterpreted string.                                                          |

### Unary operations

| `type`   | Fields        | Description                |
| -------- | ------------- | -------------------------- |
| `bitnot` | `value: node` | Bitwise NOT (`~x`)         |
| `neg`    | `value: node` | Arithmetic negation (`-x`) |
| `pos`    | `value: node` | Unary plus (`+x`)          |

### Binary operations

All binary nodes have the fields `left: node` and `right: node`.

| `type`   | Operator | Description             |
| -------- | -------- | ----------------------- |
| `add`    | `+`      | Addition                |
| `sub`    | `-`      | Subtraction             |
| `mul`    | `*`      | Multiplication          |
| `div`    | `/`      | Division                |
| `mod`    | `%`      | Modulo                  |
| `eq`     | `==`     | Equality (1-bit result) |
| `ne`     | `!=`     | Inequality              |
| `lt`     | `<`      | Less than               |
| `le`     | `<=`     | Less than or equal      |
| `gt`     | `>`      | Greater than            |
| `ge`     | `>=`     | Greater than or equal   |
| `bitand` | `&`      | Bitwise AND             |
| `bitor`  | `\|`     | Bitwise OR              |
| `bitxor` | `^`      | Bitwise XOR             |
| `shl`    | `<<`     | Left shift              |
| `shr`    | `>>`     | Right shift             |

### Compound operations

| `type`   | Fields                                                   | Description                                                                                                     |
| -------- | -------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------- |
| `concat` | `parts: list[node]`                                      | Bit-concatenation (`{a, b, c}`). Parts are in the same order as the `Concat(...)` call.                         |
| `all`    | `parts: list[node]`                                      | Logical AND of all 1-bit parts (`a && b && c`).                                                                 |
| `any`    | `parts: list[node]`                                      | Logical OR of all 1-bit parts (`a \|\| b \|\| c`).                                                              |
| `ite`    | `condition: node`, `true: node`, `false: node`           | Ternary if-then-else (`condition ? true : false`).                                                              |
| `slice`  | `value: node`, `bit: int` **or** `start: int, stop: int` | Bit-slice of a compound expression (e.g. the result of an operation). Same bounds convention as `signal_slice`. |

### Fallback

| `type`   | Fields        | Description                                                                                                                                                                     |
| -------- | ------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `opaque` | `raw: string` | Catch-all for expression types not yet covered by the renderer. The value is the Verilog string produced by `.render()`. If you encounter this node type, please open an issue. |
