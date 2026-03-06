"""Tests for the JsonRenderer and json_models."""

import json
from typing import Any as TypingAny

from nortl.core.engine import CoreEngine
from nortl.core.operations import All, Any, Concat, Const, IfThenElse
from nortl.renderer.json_models import (
    AddExpr,
    BitAndExpr,
    ConstExpr,
    EngineModel,
    IteExpr,
    ParameterExpr,
    SignalExpr,
    SignalSliceExpr,
    UnconditionalAssignmentModel,
)
from nortl.renderer.json_renderer import JsonRenderer

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_engine(name: str = 'test_module') -> CoreEngine:
    return CoreEngine(name)


def render(engine: CoreEngine) -> dict[str, TypingAny]:
    return JsonRenderer(engine).render_dict()


# ---------------------------------------------------------------------------
# Basic structure
# ---------------------------------------------------------------------------


def test_empty_engine_structure() -> None:
    d = render(make_engine('empty'))
    assert d['module'] == 'empty'
    assert d['parameters'] == []
    assert d['signals'] == []
    assert d['combinationals'] == []
    assert 'main' in d['workers']


def test_render_returns_valid_json() -> None:
    engine = make_engine('json_check')
    result = JsonRenderer(engine).render()
    parsed = json.loads(result)
    assert parsed['module'] == 'json_check'


def test_render_dict_and_render_consistent() -> None:
    engine = make_engine('consistency')
    renderer = JsonRenderer(engine)
    assert renderer.render_dict() == json.loads(renderer.render())


# ---------------------------------------------------------------------------
# Parameters
# ---------------------------------------------------------------------------


def test_parameter_serialized() -> None:
    engine = make_engine()
    engine.define_parameter('DATA_WIDTH', default_value=8)
    d = render(engine)
    params = d['parameters']
    assert len(params) == 1
    assert params[0]['name'] == 'DATA_WIDTH'
    assert params[0]['default'] == 8


# ---------------------------------------------------------------------------
# Signals
# ---------------------------------------------------------------------------


def test_input_signal_serialized() -> None:
    engine = make_engine()
    engine.define_input('in_data', width=8)
    d = render(engine)
    sig = next(s for s in d['signals'] if s['name'] == 'in_data')
    assert sig['type'] == 'input'
    assert sig['width'] == 8
    assert 'hardware_type' not in sig


def test_output_signal_serialized() -> None:
    engine = make_engine()
    engine.define_output('out_data', width=4)
    d = render(engine)
    sig = next(s for s in d['signals'] if s['name'] == 'out_data')
    assert sig['type'] == 'output'
    assert sig['width'] == 4


def test_local_signal_serialized() -> None:
    engine = make_engine()
    engine.define_local('counter', width=3)
    d = render(engine)
    sig = next(s for s in d['signals'] if s['name'] == 'counter')
    assert sig['type'] == 'local'
    assert sig['width'] == 3


def test_internal_signals_excluded() -> None:
    """Internal signals (e.g. state registers) should not appear in the output."""
    engine = make_engine()
    d = render(engine)
    for sig in d['signals']:
        assert sig['type'] != 'internal'


# ---------------------------------------------------------------------------
# States and transitions
# ---------------------------------------------------------------------------


def test_reset_state_present() -> None:
    engine = make_engine()
    d = render(engine)
    worker = d['workers']['main']
    assert worker['reset_state'] == 'IDLE'
    state_names = [s['name'] for s in worker['states']]
    assert 'IDLE' in state_names


def test_custom_reset_state_name() -> None:
    engine = CoreEngine('mod', reset_state_name='RESET')
    d = render(engine)
    assert d['workers']['main']['reset_state'] == 'RESET'


def test_state_transition_serialized() -> None:
    engine = make_engine()
    s1 = engine.create_state('S1')
    s2 = engine.create_state('S2')
    cond = engine.define_input('go')
    s1._add_transition(cond, s2)

    d = render(engine)
    states = {s['name']: s for s in d['workers']['main']['states']}
    trans = states['S1']['transitions']
    assert len(trans) == 1
    assert trans[0]['next_state'] == 'S2'
    assert trans[0]['condition'] == {'type': 'signal', 'name': 'go'}


# ---------------------------------------------------------------------------
# Assignments
# ---------------------------------------------------------------------------


def test_unconditional_assignment() -> None:
    engine = make_engine()
    out = engine.define_output('out', width=1)
    # IDLE already has the reset assignment (0); add our assignment to S1 instead
    s1 = engine.create_state('S1')
    s1.add_assignment(out, Const(1))

    d = render(engine)
    states = {s['name']: s for s in d['workers']['main']['states']}
    assignments = states['S1']['assignments']
    assert any(
        a['type'] == 'unconditional' and a['signal'] == 'out' and a['value'] == {'type': 'const', 'value': 1, 'width': None} for a in assignments
    )


def test_conditional_assignment() -> None:
    engine = make_engine()
    go = engine.define_input('go')
    out = engine.define_output('out', width=1)
    s1 = engine.create_state('S1')
    s1.add_assignment(out, Const(1), condition=go)

    d = render(engine)
    states = {s['name']: s for s in d['workers']['main']['states']}
    assignments = states['S1']['assignments']
    cond_assignments = [a for a in assignments if a['type'] == 'conditional']
    assert len(cond_assignments) == 1
    a = cond_assignments[0]
    assert a['signal'] == 'out'
    assert a['condition'] == {'type': 'signal', 'name': 'go'}
    assert a['value'] == {'type': 'const', 'value': 1, 'width': None}


# ---------------------------------------------------------------------------
# Expression serialization
# ---------------------------------------------------------------------------


def _make_s1(engine: CoreEngine) -> TypingAny:
    """Create a fresh S1 state in the engine for use in assignment tests."""
    return engine.create_state('S1')


def test_expr_const_with_width() -> None:
    engine = make_engine()
    out = engine.define_output('out', width=8)
    s1 = _make_s1(engine)
    s1.add_assignment(out, Const(42, width=8))

    d = render(engine)
    states = {s['name']: s for s in d['workers']['main']['states']}
    a = next(a for a in states['S1']['assignments'] if a['signal'] == 'out')
    assert a['value'] == {'type': 'const', 'value': 42, 'width': 8}


def test_expr_binary_add() -> None:
    engine = make_engine()
    a_sig = engine.define_input('a', width=8)
    b_sig = engine.define_input('b', width=8)
    out = engine.define_output('out', width=8)
    s1 = _make_s1(engine)
    s1.add_assignment(out, a_sig + b_sig)

    d = render(engine)
    states = {s['name']: s for s in d['workers']['main']['states']}
    val = next(a for a in states['S1']['assignments'] if a['signal'] == 'out')['value']
    assert val['type'] == 'add'
    assert val['left'] == {'type': 'signal', 'name': 'a'}
    assert val['right'] == {'type': 'signal', 'name': 'b'}


def test_expr_comparison_eq() -> None:
    engine = make_engine()
    x = engine.define_input('x', width=4)
    out = engine.define_output('out', width=1)
    s1 = _make_s1(engine)
    s1.add_assignment(out, x == Const(0, width=4))

    d = render(engine)
    states = {s['name']: s for s in d['workers']['main']['states']}
    val = next(a for a in states['S1']['assignments'] if a['signal'] == 'out')['value']
    assert val['type'] == 'eq'


def test_expr_bitwise_and() -> None:
    engine = make_engine()
    a = engine.define_input('a', width=4)
    b = engine.define_input('b', width=4)
    out = engine.define_output('out', width=4)
    s1 = _make_s1(engine)
    s1.add_assignment(out, a & b)

    d = render(engine)
    states = {s['name']: s for s in d['workers']['main']['states']}
    val = next(a for a in states['S1']['assignments'] if a['signal'] == 'out')['value']
    assert val['type'] == 'bitand'


def test_expr_bitnot() -> None:
    engine = make_engine()
    a = engine.define_input('a', width=4)
    out = engine.define_output('out', width=4)
    s1 = _make_s1(engine)
    s1.add_assignment(out, ~a)

    d = render(engine)
    states = {s['name']: s for s in d['workers']['main']['states']}
    val = next(a for a in states['S1']['assignments'] if a['signal'] == 'out')['value']
    assert val['type'] == 'bitnot'
    assert val['value'] == {'type': 'signal', 'name': 'a'}


def test_expr_signal_slice() -> None:
    engine = make_engine()
    wide = engine.define_input('wide', width=8)
    out = engine.define_output('out', width=4)
    s1 = _make_s1(engine)
    s1.add_assignment(out, wide[3:0])

    d = render(engine)
    states = {s['name']: s for s in d['workers']['main']['states']}
    val = next(a for a in states['S1']['assignments'] if a['signal'] == 'out')['value']
    assert val['type'] == 'signal_slice'
    assert val['name'] == 'wide'
    assert val['start'] == 3
    assert val['stop'] == 0


def test_expr_slice_single_bit() -> None:
    engine = make_engine()
    wide = engine.define_input('wide', width=8)
    out = engine.define_output('out', width=1)
    s1 = _make_s1(engine)
    s1.add_assignment(out, wide[2])

    d = render(engine)
    states = {s['name']: s for s in d['workers']['main']['states']}
    val = next(a for a in states['S1']['assignments'] if a['signal'] == 'out')['value']
    assert val['type'] == 'signal_slice'
    assert val['bit'] == 2


def test_expr_concat() -> None:
    engine = make_engine()
    a = engine.define_input('a', width=4)
    b = engine.define_input('b', width=4)
    out = engine.define_output('out', width=8)
    s1 = _make_s1(engine)
    s1.add_assignment(out, Concat(a, b))

    d = render(engine)
    states = {s['name']: s for s in d['workers']['main']['states']}
    val = next(a for a in states['S1']['assignments'] if a['signal'] == 'out')['value']
    assert val['type'] == 'concat'
    assert len(val['parts']) == 2


def test_expr_ite() -> None:
    engine = make_engine()
    cond = engine.define_input('cond')
    out = engine.define_output('out', width=4)
    s1 = _make_s1(engine)
    s1.add_assignment(out, IfThenElse(cond, Const(1, width=4), Const(0, width=4)))

    d = render(engine)
    states = {s['name']: s for s in d['workers']['main']['states']}
    val = next(a for a in states['S1']['assignments'] if a['signal'] == 'out')['value']
    assert val['type'] == 'ite'
    assert 'condition' in val
    assert 'true' in val
    assert 'false' in val


def test_expr_all_any() -> None:
    engine = make_engine()
    a = engine.define_input('a')
    b = engine.define_input('b')
    out_all = engine.define_output('out_all', width=1)
    out_any = engine.define_output('out_any', width=1)
    s1 = _make_s1(engine)
    s1.add_assignment(out_all, All(a, b))
    s1.add_assignment(out_any, Any(a, b))

    d = render(engine)
    states = {s['name']: s for s in d['workers']['main']['states']}
    assignments = {a['signal']: a['value'] for a in states['S1']['assignments']}
    assert assignments['out_all']['type'] == 'all'
    assert assignments['out_any']['type'] == 'any'


def test_expr_nested_binary_tree() -> None:
    engine = make_engine()
    a = engine.define_input('a', width=4)
    b = engine.define_input('b', width=4)
    c = engine.define_input('c', width=4)
    out = engine.define_output('out', width=4)
    s1 = _make_s1(engine)
    s1.add_assignment(out, (a + b) - c)

    d = render(engine)
    states = {s['name']: s for s in d['workers']['main']['states']}
    val = next(a for a in states['S1']['assignments'] if a['signal'] == 'out')['value']
    assert val['type'] == 'sub'
    assert val['left']['type'] == 'add'
    assert val['right'] == {'type': 'signal', 'name': 'c'}


# ---------------------------------------------------------------------------
# Combinationals
# ---------------------------------------------------------------------------


def test_combinational_signal() -> None:
    engine = make_engine()
    src = engine.define_input('src', width=4)
    _out = engine.define_local('out', width=4, value=src)

    d = render(engine)
    assert len(d['combinationals']) == 1
    comb = d['combinationals'][0]
    assert comb['signal'] == 'out'
    assert comb['expression'] == {'type': 'signal', 'name': 'src'}


# ---------------------------------------------------------------------------
# Module definitions and instances
# ---------------------------------------------------------------------------


def _make_adder_module(engine: CoreEngine) -> TypingAny:
    """Define a simple two-port adder module and return it."""
    mod = engine.define_module('my_adder')
    mod.add_port('A')
    mod.add_port('B')
    mod.add_port('OUT')
    mod.add_parameter('DATA_WIDTH', 8)
    return mod


def test_empty_engine_has_empty_module_sections() -> None:
    d = render(make_engine())
    assert d['module_definitions'] == []
    assert d['module_instances'] == []


def test_module_definition_serialized() -> None:
    engine = make_engine()
    _make_adder_module(engine)

    d = render(engine)
    assert len(d['module_definitions']) == 1
    defn = d['module_definitions'][0]
    assert defn['name'] == 'my_adder'
    assert defn['ports'] == ['A', 'B', 'OUT']
    assert defn['parameters'] == {'DATA_WIDTH': 8}
    assert defn['has_hdl_code'] is False


def test_module_instance_serialized() -> None:
    engine = make_engine()
    _make_adder_module(engine)
    a = engine.define_input('a', width=8)
    b = engine.define_input('b', width=8)
    result = engine.define_local('result', width=8)

    engine.create_module_instance('my_adder', 'U_ADDER')
    engine.connect_module_port('U_ADDER', 'A', a)
    engine.connect_module_port('U_ADDER', 'B', b)
    engine.connect_module_port('U_ADDER', 'OUT', result)

    d = render(engine)
    assert len(d['module_instances']) == 1
    inst = d['module_instances'][0]
    assert inst['module'] == 'my_adder'
    assert inst['instance'] == 'U_ADDER'
    assert inst['connections']['A'] == {'type': 'signal', 'name': 'a'}
    assert inst['connections']['B'] == {'type': 'signal', 'name': 'b'}
    assert inst['connections']['OUT'] == {'type': 'signal', 'name': 'result'}


def test_module_instance_default_parameter() -> None:
    engine = make_engine()
    _make_adder_module(engine)
    engine.create_module_instance('my_adder', 'U_ADDER')

    d = render(engine)
    inst = d['module_instances'][0]
    # Default value (int) is wrapped as a const node
    assert inst['parameters']['DATA_WIDTH'] == {'type': 'const', 'value': 8, 'width': None}


def test_module_instance_overridden_parameter() -> None:
    engine = make_engine()
    _make_adder_module(engine)
    engine.create_module_instance('my_adder', 'U_ADDER')
    engine.override_module_parameter('U_ADDER', 'DATA_WIDTH', 16)

    d = render(engine)
    inst = d['module_instances'][0]
    assert inst['parameters']['DATA_WIDTH'] == {'type': 'const', 'value': 16, 'width': None}


def test_module_instance_parameter_overridden_by_engine_param() -> None:
    engine = make_engine()
    _make_adder_module(engine)
    width_param = engine.define_parameter('W', default_value=32)
    engine.create_module_instance('my_adder', 'U_ADDER')
    engine.override_module_parameter('U_ADDER', 'DATA_WIDTH', width_param)

    d = render(engine)
    inst = d['module_instances'][0]
    assert inst['parameters']['DATA_WIDTH'] == {'type': 'parameter', 'name': 'W'}


def test_module_instance_port_connection_with_slice() -> None:
    engine = make_engine()
    mod = engine.define_module('mux')
    mod.add_port('SEL')
    wide = engine.define_input('ctrl', width=8)

    engine.create_module_instance('mux', 'U_MUX')
    engine.connect_module_port('U_MUX', 'SEL', wide[3:0])

    d = render(engine)
    inst = d['module_instances'][0]
    conn = inst['connections']['SEL']
    assert conn['type'] == 'signal_slice'
    assert conn['name'] == 'ctrl'
    assert conn['start'] == 3
    assert conn['stop'] == 0


def test_multiple_instances_same_module() -> None:
    engine = make_engine()
    _make_adder_module(engine)
    engine.create_module_instance('my_adder', 'U_ADDER_0')
    engine.create_module_instance('my_adder', 'U_ADDER_1')

    d = render(engine)
    # One definition, two instances
    assert len(d['module_definitions']) == 1
    assert len(d['module_instances']) == 2
    instance_names = {inst['instance'] for inst in d['module_instances']}
    assert instance_names == {'U_ADDER_0', 'U_ADDER_1'}


# ---------------------------------------------------------------------------
# Pydantic models
# ---------------------------------------------------------------------------


def _render_model(engine: CoreEngine) -> EngineModel:
    return JsonRenderer(engine).render_model()


def test_render_model_returns_engine_model() -> None:
    engine = make_engine('pydantic_test')
    model = _render_model(engine)
    assert isinstance(model, EngineModel)
    assert model.module == 'pydantic_test'


def test_render_model_round_trip() -> None:
    """render_dict() and render_model().model_dump() must produce identical data."""
    engine = make_engine()
    engine.define_input('x', width=4)
    engine.define_output('y', width=4)
    renderer = JsonRenderer(engine)
    assert renderer.render_dict() == renderer.render_model().model_dump()


def test_render_model_signal_typed() -> None:
    engine = make_engine()
    engine.define_input('data', width=8)
    model = _render_model(engine)
    sig = next(s for s in model.signals if s.name == 'data')
    assert sig.type == 'input'
    assert sig.width == 8


def test_render_model_parameter_typed() -> None:
    engine = make_engine()
    engine.define_parameter('N', default_value=16)
    model = _render_model(engine)
    assert len(model.parameters) == 1
    assert model.parameters[0].name == 'N'
    assert model.parameters[0].default == 16


def test_render_model_const_expr_typed() -> None:
    engine = make_engine()
    out = engine.define_output('out', width=8)
    s1 = engine.create_state('S1')
    s1.add_assignment(out, Const(42, width=8))

    model = _render_model(engine)
    states = {s.name: s for s in model.workers['main'].states}
    a = next(a for a in states['S1'].assignments if a.signal == 'out')
    assert isinstance(a, UnconditionalAssignmentModel)
    assert isinstance(a.value, ConstExpr)
    assert a.value.value == 42
    assert a.value.width == 8


def test_render_model_binary_expr_typed() -> None:
    engine = make_engine()
    a_sig = engine.define_input('a', width=8)
    b_sig = engine.define_input('b', width=8)
    out = engine.define_output('out', width=8)
    s1 = engine.create_state('S1')
    s1.add_assignment(out, a_sig + b_sig)

    model = _render_model(engine)
    states = {s.name: s for s in model.workers['main'].states}
    assignment = next(a for a in states['S1'].assignments if a.signal == 'out')
    assert isinstance(assignment, UnconditionalAssignmentModel)
    assert isinstance(assignment.value, AddExpr)
    assert isinstance(assignment.value.left, SignalExpr)
    assert assignment.value.left.name == 'a'


def test_render_model_signal_slice_typed() -> None:
    engine = make_engine()
    wide = engine.define_input('wide', width=8)
    out = engine.define_output('out', width=4)
    s1 = engine.create_state('S1')
    s1.add_assignment(out, wide[3:0])

    model = _render_model(engine)
    states = {s.name: s for s in model.workers['main'].states}
    assignment = next(a for a in states['S1'].assignments if a.signal == 'out')
    assert isinstance(assignment, UnconditionalAssignmentModel)
    assert isinstance(assignment.value, SignalSliceExpr)
    assert assignment.value.start == 3
    assert assignment.value.stop == 0


def test_render_model_bitwise_expr_typed() -> None:
    engine = make_engine()
    a = engine.define_input('a', width=4)
    b = engine.define_input('b', width=4)
    out = engine.define_output('out', width=4)
    s1 = engine.create_state('S1')
    s1.add_assignment(out, a & b)

    model = _render_model(engine)
    states = {s.name: s for s in model.workers['main'].states}
    assignment = next(x for x in states['S1'].assignments if x.signal == 'out')
    assert isinstance(assignment, UnconditionalAssignmentModel)
    assert isinstance(assignment.value, BitAndExpr)


def test_render_model_ite_expr_typed() -> None:
    engine = make_engine()
    cond = engine.define_input('cond')
    out = engine.define_output('out', width=4)
    s1 = engine.create_state('S1')
    s1.add_assignment(out, IfThenElse(cond, Const(1, width=4), Const(0, width=4)))

    model = _render_model(engine)
    states = {s.name: s for s in model.workers['main'].states}
    assignment = next(a for a in states['S1'].assignments if a.signal == 'out')
    assert isinstance(assignment, UnconditionalAssignmentModel)
    assert isinstance(assignment.value, IteExpr)
    assert isinstance(assignment.value.condition, SignalExpr)
    assert isinstance(assignment.value.true, ConstExpr)
    assert isinstance(assignment.value.false, ConstExpr)


def test_render_model_parameter_width_typed() -> None:
    """A signal whose width depends on a parameter should parse as a ParameterExpr."""
    engine = make_engine()
    param = engine.define_parameter('W', default_value=8)
    engine.define_input('bus', width=param)

    model = _render_model(engine)
    sig = next(s for s in model.signals if s.name == 'bus')
    assert isinstance(sig.width, ParameterExpr)
    assert sig.width.name == 'W'


def test_render_model_module_instance_typed() -> None:
    engine = make_engine()
    _make_adder_module(engine)
    a = engine.define_input('a', width=8)
    engine.create_module_instance('my_adder', 'U_ADD')
    engine.connect_module_port('U_ADD', 'A', a)

    model = _render_model(engine)
    assert len(model.module_instances) == 1
    inst = model.module_instances[0]
    assert inst.instance == 'U_ADD'
    assert isinstance(inst.connections['A'], SignalExpr)


def test_engine_model_json_schema() -> None:
    """model_json_schema() should return a dict with $defs for expression nodes."""
    schema = EngineModel.model_json_schema()
    assert isinstance(schema, dict)
    assert '$defs' in schema
    defs = schema['$defs']
    # Key expression nodes must be present in the schema
    for expected in ('ConstExpr', 'SignalExpr', 'AddExpr', 'IteExpr'):
        assert expected in defs, f'{expected} missing from JSON Schema $defs'
