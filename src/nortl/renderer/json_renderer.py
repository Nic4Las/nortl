"""JSON renderer for nortl engines.

Produces a language-agnostic JSON AST of the engine including signals, parameters,
states, assignments and transitions. Expressions are serialized as recursive JSON
objects distinguished by a 'type' field (e.g. 'add', 'bitand', 'signal', 'const').
"""

from typing import Any, Dict, List, Union

from nortl.core.operations import (
    All,
    Concat,
    Const,
    IfThenElse,
    RawText,
    SingleOperation,
    SliceOperation,
    TwoSideOperation,
    Var,
)
from nortl.core.operations import (
    Any as AnyOp,
)
from nortl.core.parameter import Parameter
from nortl.core.protocols import EngineProto, Renderable
from nortl.core.renderers.operations import (
    Addition,
    And,
    Division,
    Equality,
    ExclusiveOr,
    Greater,
    GreaterOrEqual,
    Inversion,
    LeftShift,
    Less,
    LessOrEqual,
    Modulo,
    Multiplication,
    Negative,
    Or,
    Positive,
    RightShift,
    Substraction,
    Unequality,
)
from nortl.core.signal import Signal, SignalSlice
from nortl.core.state import Assignment, ConditionalAssignment, SelectorAssignment
from nortl.renderer.json_models import (
    # Binary ops
    AddExpr,
    # Compound ops
    AllExpr,
    AnyExpr,
    BitAndExpr,
    # Unary ops
    BitNotExpr,
    BitOrExpr,
    BitXorExpr,
    # Top-level sections
    CombinationalModel,
    ConcatExpr,
    # Assignments
    ConditionalAssignmentModel,
    # Primitives
    ConstExpr,
    DivExpr,
    EngineModel,
    EqExpr,
    GeExpr,
    GtExpr,
    IteExpr,
    LeExpr,
    LtExpr,
    ModExpr,
    ModuleDefinitionModel,
    ModuleInstanceModel,
    MulExpr,
    NeExpr,
    NegExpr,
    NestedSelectorModel,
    OpaqueExpr,
    ParameterExpr,
    ParameterModel,
    PosExpr,
    RawExpr,
    SelectorAssignmentModel,
    SelectorCaseModel,
    ShlExpr,
    ShrExpr,
    SignalExpr,
    SignalModel,
    SignalSliceExpr,
    SliceExpr,
    # State machine
    StateModel,
    SubExpr,
    TransitionModel,
    UnconditionalAssignmentModel,
    VarExpr,
    WorkerModel,
)

__all__ = ['JsonRenderer']

_TWO_SIDE_OP_MODELS: Dict[type, Any] = {
    Addition: AddExpr,
    Substraction: SubExpr,
    Multiplication: MulExpr,
    Division: DivExpr,
    Modulo: ModExpr,
    Equality: EqExpr,
    Unequality: NeExpr,
    Less: LtExpr,
    LessOrEqual: LeExpr,
    Greater: GtExpr,
    GreaterOrEqual: GeExpr,
    And: BitAndExpr,
    Or: BitOrExpr,
    ExclusiveOr: BitXorExpr,
    LeftShift: ShlExpr,
    RightShift: ShrExpr,
}

_SINGLE_OP_MODELS: Dict[type, Any] = {
    Inversion: BitNotExpr,
    Negative: NegExpr,
    Positive: PosExpr,
}


class JsonRenderer:
    """Renders a nortl engine to a language-agnostic JSON AST.

    The output captures the full state machine — signals, parameters, states,
    assignments, transitions, combinationals, and module instantiations — as a
    typed :class:`~nortl.renderer.json_models.EngineModel` (or its dict/JSON
    representations).  Expressions are serialized as recursive objects with a
    ``"type"`` discriminator field rather than opaque Verilog strings, making
    the result suitable for downstream code generation, visualization, or
    serialization.

    For a complete description of the JSON schema, including all expression node
    types, see the [JSON Renderer user guide](../user_guide/json_renderer.md).

    Args:
        engine: The noRTL engine to render.
    """

    def __init__(self, engine: EngineProto) -> None:
        self.engine = engine

    def render_model(self) -> EngineModel:
        """Render the engine to a typed :class:`~nortl.renderer.json_models.EngineModel`.

        This is the primary render method; :meth:`render_dict` and :meth:`render`
        both delegate to it.  Use :meth:`~pydantic.BaseModel.model_json_schema` on
        the returned (or on the class directly) to export a JSON Schema::

            schema = EngineModel.model_json_schema()
        """
        return EngineModel(
            module=self.engine.module_name,
            parameters=self._render_parameters(),
            signals=self._render_signals(),
            combinationals=self._render_combinationals(),
            module_definitions=self._render_module_definitions(),
            module_instances=self._render_module_instances(),
            workers=self._render_workers(),
        )

    def render_dict(self) -> Dict[str, Any]:
        """Render the engine to a plain Python dict."""
        return self.render_model().model_dump()

    def render(self) -> str:
        """Render the engine to a formatted JSON string."""
        return self.render_model().model_dump_json(indent=2)

    # -- Top-level sections --------------------------------------------------

    def _render_parameters(self) -> List[ParameterModel]:
        return [ParameterModel(name=name, default=param.default_value, width=param.width) for name, param in self.engine.parameters.items()]

    def _render_signals(self) -> List[SignalModel]:
        result = []
        for name, signal in self.engine.signals.items():
            if signal.type == 'internal':
                continue
            result.append(
                SignalModel(
                    name=name,
                    type=signal.type,  # type: ignore[arg-type]
                    data_type=signal.data_type,
                    pulsing=signal.pulsing,
                    width=self._render_width(signal.width),
                )
            )
        return result

    def _render_combinationals(self) -> List[CombinationalModel]:
        return [CombinationalModel(signal=signal.name, expression=self._render_expr(expr)) for signal, expr in self.engine.combinationals]

    def _render_module_definitions(self) -> List[ModuleDefinitionModel]:
        return [
            ModuleDefinitionModel(
                name=mod.name,
                ports=list(mod.ports),
                parameters=dict(mod.parameters),
                has_hdl_code=bool(mod.hdl_code),
            )
            for mod in self.engine.modules.values()
        ]

    def _render_module_instances(self) -> List[ModuleInstanceModel]:
        result = []
        for instance in self.engine.module_instances.values():
            # Parameters: use override if present, else fall back to module default
            params: Dict[str, Any] = {}
            for param_name, default_val in instance.module.parameters.items():
                if param_name in instance.parameter_overrides:
                    params[param_name] = self._render_expr(instance.parameter_overrides[param_name])
                else:
                    params[param_name] = ConstExpr(value=default_val, width=None)

            # Port connections (only explicitly connected ports; CLK_I/RST_ASYNC_I are
            # Verilog-specific implicit connections added by VerilogRenderer, not here)
            connections: Dict[str, Any] = {port: self._render_expr(signal) for port, signal in instance.port_connections.items()}

            result.append(
                ModuleInstanceModel(
                    module=instance.module.name,
                    instance=instance.name,
                    parameters=params,
                    connections=connections,
                )
            )
        return result

    def _render_workers(self) -> Dict[str, WorkerModel]:
        result: Dict[str, WorkerModel] = {}
        for worker_name, worker_states in self.engine.states.items():
            worker = self.engine.workers[worker_name]
            result[worker_name] = WorkerModel(
                reset_state=worker.reset_state.name,
                states=[self._render_state(state) for state in worker_states],
            )
        return result

    # -- State / assignment rendering ----------------------------------------

    def _render_state(self, state: Any) -> StateModel:
        return StateModel(
            name=state.name,
            assignments=[self._render_assignment(a) for a in state.assignments],
            transitions=[TransitionModel(condition=self._render_expr(cond), next_state=next_state.name) for cond, next_state in state.transitions],
        )

    def _render_assignment(self, assignment: Any) -> Any:
        signal_repr = assignment.signal.render()

        if isinstance(assignment, Assignment):
            return UnconditionalAssignmentModel(signal=signal_repr, value=self._render_expr(assignment.value))

        if isinstance(assignment, ConditionalAssignment):
            return ConditionalAssignmentModel(
                signal=signal_repr,
                condition=self._render_expr(assignment.condition),
                value=self._render_expr(assignment.value),
            )

        if isinstance(assignment, SelectorAssignment):
            return SelectorAssignmentModel(
                signal=signal_repr,
                priority=assignment.priority,
                cases=[
                    SelectorCaseModel(condition=self._render_expr(cond), value=self._render_selector_value(val)) for cond, val in assignment.cases
                ],
                default=self._render_selector_value(assignment.default) if assignment.default is not None else None,
            )

        raise RuntimeError(f'Unknown assignment type: {type(assignment)}')  # pragma: no cover

    def _render_selector_value(self, value: Any) -> Any:
        """Render the value branch of a selector case (may itself be a nested selector)."""
        if isinstance(value, SelectorAssignment):
            return NestedSelectorModel(
                priority=value.priority,
                cases=[SelectorCaseModel(condition=self._render_expr(cond), value=self._render_selector_value(val)) for cond, val in value.cases],
                default=self._render_selector_value(value.default) if value.default is not None else None,
            )
        return self._render_expr(value)

    # -- Expression serialization --------------------------------------------

    def _render_expr(self, expr: Renderable) -> Any:  # noqa: C901
        """Recursively serialize a Renderable expression to the matching model instance."""

        # Signal slice must be checked before Signal because SignalSlice IS-A signal name-holder
        if isinstance(expr, SignalSlice):
            index = expr.index
            if isinstance(index, int):
                return SignalSliceExpr(name=expr.name, bit=index)
            return SignalSliceExpr(name=expr.name, start=index.start, stop=index.stop)

        if isinstance(expr, Signal):
            return SignalExpr(name=expr.name)

        if isinstance(expr, Parameter):
            return ParameterExpr(name=expr.name)

        # Var before Const because Var is a subclass of LiteralValue just like Const
        if isinstance(expr, Var):
            return VarExpr(value=expr.value, width=expr.width)

        if isinstance(expr, Const):
            return ConstExpr(value=expr.value, width=expr.width)

        if isinstance(expr, RawText):
            return RawExpr(value=expr.value)

        # Sequence / explicit operations (check before their base SingleOperation / TwoSideOperation)
        if isinstance(expr, Concat):
            return ConcatExpr(parts=[self._render_expr(p) for p in expr.parts])

        if isinstance(expr, All):
            return AllExpr(parts=[self._render_expr(p) for p in expr.parts])

        if isinstance(expr, AnyOp):
            return AnyExpr(parts=[self._render_expr(p) for p in expr.parts])

        if isinstance(expr, IfThenElse):
            return IteExpr(
                condition=self._render_expr(expr.condition),
                true=self._render_expr(expr.true_value),
                false=self._render_expr(expr.false_value),
            )

        if isinstance(expr, SliceOperation):
            index = expr.index
            if isinstance(index, int):
                return SliceExpr(value=self._render_expr(expr.value), bit=index)
            return SliceExpr(value=self._render_expr(expr.value), start=index.start, stop=index.stop)

        if isinstance(expr, TwoSideOperation):
            op_cls = _TWO_SIDE_OP_MODELS.get(type(expr._renderer))
            if op_cls is not None:
                return op_cls(left=self._render_expr(expr.left), right=self._render_expr(expr.right))

        if isinstance(expr, SingleOperation):
            op_cls = _SINGLE_OP_MODELS.get(type(expr._renderer))
            if op_cls is not None:
                return op_cls(value=self._render_expr(expr.value))

        # Fallback: preserve as opaque Verilog string
        return OpaqueExpr(raw=expr.render())

    # -- Helpers -------------------------------------------------------------

    def _render_width(self, width: Any) -> Union[int, Any]:
        """Serialize a signal width (int, Parameter, or Renderable)."""
        if isinstance(width, int):
            return width
        if isinstance(width, Parameter):
            return ParameterExpr(name=width.name)
        return self._render_expr(width)
