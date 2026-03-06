"""Pydantic models for the JSON renderer output schema.

These models provide a strongly-typed view of the JSON produced by
:class:`~nortl.renderer.json_renderer.JsonRenderer`.  They enable type-safe
consumption of the renderer output and can be used to export a machine-readable
JSON Schema::

    schema = EngineModel.model_json_schema()
"""

from __future__ import annotations

from typing import Annotated, Literal, Optional, Union

from pydantic import BaseModel, Field

__all__ = [  # noqa: RUF022
    # Top-level
    'EngineModel',
    # Section models
    'ParameterModel',
    'SignalModel',
    'CombinationalModel',
    'ModuleDefinitionModel',
    'ModuleInstanceModel',
    'WorkerModel',
    'StateModel',
    'TransitionModel',
    # Assignment models
    'UnconditionalAssignmentModel',
    'ConditionalAssignmentModel',
    'SelectorAssignmentModel',
    'SelectorCaseModel',
    'NestedSelectorModel',
    # Type aliases
    'Expr',
    'SelectorValue',
    'Assignment',
    # Expression node types
    'SignalExpr',
    'SignalSliceExpr',
    'ParameterExpr',
    'ConstExpr',
    'VarExpr',
    'RawExpr',
    'BitNotExpr',
    'NegExpr',
    'PosExpr',
    'AddExpr',
    'SubExpr',
    'MulExpr',
    'DivExpr',
    'ModExpr',
    'EqExpr',
    'NeExpr',
    'LtExpr',
    'LeExpr',
    'GtExpr',
    'GeExpr',
    'BitAndExpr',
    'BitOrExpr',
    'BitXorExpr',
    'ShlExpr',
    'ShrExpr',
    'ConcatExpr',
    'AllExpr',
    'AnyExpr',
    'IteExpr',
    'SliceExpr',
    'OpaqueExpr',
]

# ---------------------------------------------------------------------------
# Expression nodes — primitives
# ---------------------------------------------------------------------------


class SignalExpr(BaseModel):
    """Reference to a named signal."""

    type: Literal['signal'] = 'signal'
    name: str


class SignalSliceExpr(BaseModel):
    """Single-bit or range slice of a named signal.

    For a single-bit slice ``signal[n]``, only ``bit`` is set.
    For a range slice ``signal[start:stop]``, only ``start`` and ``stop`` are set.
    """

    type: Literal['signal_slice'] = 'signal_slice'
    name: str
    bit: Optional[int] = None
    start: Optional[int] = None
    stop: Optional[int] = None


class ParameterExpr(BaseModel):
    """Reference to an engine-level parameter."""

    type: Literal['parameter'] = 'parameter'
    name: str


class ConstExpr(BaseModel):
    """Integer constant.  ``width`` is ``None`` when no explicit bit-width was given."""

    type: Literal['const'] = 'const'
    value: int
    width: Optional[int] = None


class VarExpr(BaseModel):
    """Mutable constant (scratch manager and similar constructs)."""

    type: Literal['var'] = 'var'
    value: int
    width: Optional[int] = None


class RawExpr(BaseModel):
    """Opaque text literal injected via ``RawText``."""

    type: Literal['raw'] = 'raw'
    value: str


class OpaqueExpr(BaseModel):
    """Catch-all for expression types not yet explicitly serialized by the renderer."""

    type: Literal['opaque'] = 'opaque'
    raw: str


# ---------------------------------------------------------------------------
# Expression nodes — unary operations
# ---------------------------------------------------------------------------


class _UnaryBase(BaseModel):
    value: Expr


class BitNotExpr(_UnaryBase):
    """Bitwise NOT (``~x``)."""

    type: Literal['bitnot'] = 'bitnot'


class NegExpr(_UnaryBase):
    """Arithmetic negation (``-x``)."""

    type: Literal['neg'] = 'neg'


class PosExpr(_UnaryBase):
    """Unary plus (``+x``)."""

    type: Literal['pos'] = 'pos'


# ---------------------------------------------------------------------------
# Expression nodes — binary operations
# ---------------------------------------------------------------------------


class _BinaryBase(BaseModel):
    left: Expr
    right: Expr


class AddExpr(_BinaryBase):
    """Addition (``+``)."""

    type: Literal['add'] = 'add'


class SubExpr(_BinaryBase):
    """Subtraction (``-``)."""

    type: Literal['sub'] = 'sub'


class MulExpr(_BinaryBase):
    """Multiplication (``*``)."""

    type: Literal['mul'] = 'mul'


class DivExpr(_BinaryBase):
    """Division (``/``)."""

    type: Literal['div'] = 'div'


class ModExpr(_BinaryBase):
    """Modulo (``%``)."""

    type: Literal['mod'] = 'mod'


class EqExpr(_BinaryBase):
    """Equality (``==``)."""

    type: Literal['eq'] = 'eq'


class NeExpr(_BinaryBase):
    """Inequality (``!=``)."""

    type: Literal['ne'] = 'ne'


class LtExpr(_BinaryBase):
    """Less than (``<``)."""

    type: Literal['lt'] = 'lt'


class LeExpr(_BinaryBase):
    """Less than or equal (``<=``)."""

    type: Literal['le'] = 'le'


class GtExpr(_BinaryBase):
    """Greater than (``>``)."""

    type: Literal['gt'] = 'gt'


class GeExpr(_BinaryBase):
    """Greater than or equal (``>=``)."""

    type: Literal['ge'] = 'ge'


class BitAndExpr(_BinaryBase):
    """Bitwise AND (``&``)."""

    type: Literal['bitand'] = 'bitand'


class BitOrExpr(_BinaryBase):
    """Bitwise OR (``|``)."""

    type: Literal['bitor'] = 'bitor'


class BitXorExpr(_BinaryBase):
    """Bitwise XOR (``^``)."""

    type: Literal['bitxor'] = 'bitxor'


class ShlExpr(_BinaryBase):
    """Left shift (``<<``)."""

    type: Literal['shl'] = 'shl'


class ShrExpr(_BinaryBase):
    """Right shift (``>>``)."""

    type: Literal['shr'] = 'shr'


# ---------------------------------------------------------------------------
# Expression nodes — compound operations
# ---------------------------------------------------------------------------


class ConcatExpr(BaseModel):
    """Bit-concatenation (``{a, b, c}``)."""

    type: Literal['concat'] = 'concat'
    parts: list[Expr]


class AllExpr(BaseModel):
    """Logical AND of 1-bit parts (``a && b && c``)."""

    type: Literal['all'] = 'all'
    parts: list[Expr]


class AnyExpr(BaseModel):
    """Logical OR of 1-bit parts (``a || b || c``)."""

    type: Literal['any'] = 'any'
    parts: list[Expr]


class IteExpr(BaseModel):
    """Ternary if-then-else (``condition ? true : false``)."""

    type: Literal['ite'] = 'ite'
    condition: Expr
    true: Expr
    false: Expr


class SliceExpr(BaseModel):
    """Bit-slice of a compound expression.

    For a single-bit slice, only ``bit`` is set.
    For a range slice, only ``start`` and ``stop`` are set.
    """

    type: Literal['slice'] = 'slice'
    value: Expr
    bit: Optional[int] = None
    start: Optional[int] = None
    stop: Optional[int] = None


# ---------------------------------------------------------------------------
# Expr — discriminated union of all expression node types
# ---------------------------------------------------------------------------

Expr = Annotated[
    Union[
        SignalExpr,
        SignalSliceExpr,
        ParameterExpr,
        ConstExpr,
        VarExpr,
        RawExpr,
        BitNotExpr,
        NegExpr,
        PosExpr,
        AddExpr,
        SubExpr,
        MulExpr,
        DivExpr,
        ModExpr,
        EqExpr,
        NeExpr,
        LtExpr,
        LeExpr,
        GtExpr,
        GeExpr,
        BitAndExpr,
        BitOrExpr,
        BitXorExpr,
        ShlExpr,
        ShrExpr,
        ConcatExpr,
        AllExpr,
        AnyExpr,
        IteExpr,
        SliceExpr,
        OpaqueExpr,
    ],
    Field(discriminator='type'),
]
"""A discriminated union of all expression node types, keyed on the ``type`` field."""

# ---------------------------------------------------------------------------
# Selector value — Expr extended with a nested selector type
# ---------------------------------------------------------------------------


class SelectorCaseModel(BaseModel):
    """A single condition/value pair in a selector assignment."""

    condition: Expr
    value: SelectorValue


class NestedSelectorModel(BaseModel):
    """A nested selector that appears as the value of an outer selector case."""

    type: Literal['nested_selector'] = 'nested_selector'
    priority: bool
    cases: list[SelectorCaseModel]
    default: Optional[SelectorValue] = None


SelectorValue = Annotated[
    Union[
        NestedSelectorModel,
        SignalExpr,
        SignalSliceExpr,
        ParameterExpr,
        ConstExpr,
        VarExpr,
        RawExpr,
        BitNotExpr,
        NegExpr,
        PosExpr,
        AddExpr,
        SubExpr,
        MulExpr,
        DivExpr,
        ModExpr,
        EqExpr,
        NeExpr,
        LtExpr,
        LeExpr,
        GtExpr,
        GeExpr,
        BitAndExpr,
        BitOrExpr,
        BitXorExpr,
        ShlExpr,
        ShrExpr,
        ConcatExpr,
        AllExpr,
        AnyExpr,
        IteExpr,
        SliceExpr,
        OpaqueExpr,
    ],
    Field(discriminator='type'),
]
"""A discriminated union of expression nodes extended with ``nested_selector``."""

# ---------------------------------------------------------------------------
# Assignments
# ---------------------------------------------------------------------------


class UnconditionalAssignmentModel(BaseModel):
    """An assignment that is always applied when in the containing state."""

    type: Literal['unconditional'] = 'unconditional'
    signal: str
    value: Expr


class ConditionalAssignmentModel(BaseModel):
    """An assignment applied only when ``condition`` is true."""

    type: Literal['conditional'] = 'conditional'
    signal: str
    condition: Expr
    value: Expr


class SelectorAssignmentModel(BaseModel):
    """A prioritised or non-prioritised multi-case selector assignment."""

    type: Literal['selector'] = 'selector'
    signal: str
    priority: bool
    cases: list[SelectorCaseModel]
    default: Optional[SelectorValue] = None


Assignment = Annotated[
    Union[
        UnconditionalAssignmentModel,
        ConditionalAssignmentModel,
        SelectorAssignmentModel,
    ],
    Field(discriminator='type'),
]
"""A discriminated union of all assignment types, keyed on the ``type`` field."""

# ---------------------------------------------------------------------------
# State machine
# ---------------------------------------------------------------------------


class TransitionModel(BaseModel):
    """A guarded state transition."""

    condition: Expr
    next_state: str


class StateModel(BaseModel):
    """A single state in the state machine."""

    name: str
    assignments: list[Assignment]
    transitions: list[TransitionModel]


class WorkerModel(BaseModel):
    """A worker (state machine thread)."""

    reset_state: str
    states: list[StateModel]


# ---------------------------------------------------------------------------
# Top-level section models
# ---------------------------------------------------------------------------


class ParameterModel(BaseModel):
    """An engine-level parameter declaration."""

    name: str
    default: int
    width: Optional[int] = None


class SignalModel(BaseModel):
    """A non-internal signal (input, output, or local)."""

    name: str
    type: Literal['input', 'output', 'local']
    data_type: str
    pulsing: bool
    width: Union[int, Expr]


class CombinationalModel(BaseModel):
    """A continuously-assigned (combinational) signal."""

    signal: str
    expression: Expr


class ModuleDefinitionModel(BaseModel):
    """A black-box module template registered with the engine."""

    name: str
    ports: list[str]
    parameters: dict[str, int]
    has_hdl_code: bool


class ModuleInstanceModel(BaseModel):
    """An instantiated sub-module."""

    module: str
    instance: str
    parameters: dict[str, Expr]
    connections: dict[str, Expr]


# ---------------------------------------------------------------------------
# Top-level engine model
# ---------------------------------------------------------------------------


class EngineModel(BaseModel):
    """Complete language-agnostic representation of a noRTL engine.

    This is the top-level model returned by
    :meth:`~nortl.renderer.json_renderer.JsonRenderer.render_model`.

    Use :meth:`model_json_schema` to export a machine-readable JSON Schema::

        import json
        print(json.dumps(EngineModel.model_json_schema(), indent=2))
    """

    module: str
    parameters: list[ParameterModel]
    signals: list[SignalModel]
    combinationals: list[CombinationalModel]
    module_definitions: list[ModuleDefinitionModel]
    module_instances: list[ModuleInstanceModel]
    workers: dict[str, WorkerModel]


# ---------------------------------------------------------------------------
# Rebuild all models that contain forward references
# ---------------------------------------------------------------------------

for _cls in (
    _UnaryBase,
    BitNotExpr,
    NegExpr,
    PosExpr,
    _BinaryBase,
    AddExpr,
    SubExpr,
    MulExpr,
    DivExpr,
    ModExpr,
    EqExpr,
    NeExpr,
    LtExpr,
    LeExpr,
    GtExpr,
    GeExpr,
    BitAndExpr,
    BitOrExpr,
    BitXorExpr,
    ShlExpr,
    ShrExpr,
    ConcatExpr,
    AllExpr,
    AnyExpr,
    IteExpr,
    SliceExpr,
    SelectorCaseModel,
    NestedSelectorModel,
    SelectorAssignmentModel,
    SignalModel,
    ModuleInstanceModel,
    StateModel,
):
    _cls.model_rebuild()
