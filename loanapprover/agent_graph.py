"""LangGraph orchestration for the local application assistant.

The compiled graph is shared, but each invocation gets its own engine, client,
messages, observations, and trace. No checkpoint or external tracing is enabled.
"""
import json
import time
from functools import lru_cache
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langsmith import tracing_context
from .agent import AgentUnavailable, OllamaClient, GOALS, SYSTEM_PROMPT, TOOL_DESCRIPTIONS, TOOL_LABELS


class AgentState(TypedDict, total=False):
    engine: object
    client: object
    messages: list
    observations: dict
    trace: list
    message: dict
    turns: int
    structured: bool
    route: str
    report: dict
    started: float
    graph_steps: list


def call_model(state):
    engine = state['engine']
    if state['turns'] >= engine.MAX_TURNS:
        raise AgentUnavailable('The model did not finish within the agent turn limit')
    remaining = engine.remaining_seconds(state['started'])
    if remaining <= 0:
        raise AgentUnavailable('Agent time limit reached')
    available = [name for name in TOOL_DESCRIPTIONS if name not in state['observations']]
    message = state['client'].chat(state['messages'], available,
        structured=state['structured'], timeout=min(45, remaining))
    return {'message': message, 'turns': state['turns'] + 1,
            'graph_steps': state['graph_steps'] + ['model']}


def route_model(state):
    return 'tools' if state['message'].get('tool_calls') else 'validate'


def execute_tools(state):
    engine = state['engine']
    calls = state['message']['tool_calls']
    observations, trace = dict(state['observations']), list(state['trace'])
    available = [name for name in TOOL_DESCRIPTIONS if name not in observations]
    if state['structured'] or not isinstance(calls, list) or len(calls) > engine.MAX_TOOLS - len(trace):
        raise AgentUnavailable('Too many or invalid tool calls')
    validated = []
    for call in calls:
        function = call['function']
        name = function['name']
        if name not in available or name in validated:
            raise AgentUnavailable('Unsupported or repeated tool call')
        validated.append(name)
    messages = list(state['messages'])
    messages.append({'role': 'assistant', 'content': '', 'tool_calls': calls})
    if any(call['function'].get('arguments', {}) != {} for call in calls):
        # Reject the whole batch without execution. Let the model correct its
        # schema; never discard parameters and silently execute a different call.
        for name in validated:
            messages.append({'role': 'tool', 'tool_name': name, 'content': json.dumps({
                'error': 'No tools were executed. These tools take no arguments. Retry with arguments {}.'})})
        return {'messages': messages, 'graph_steps': state['graph_steps'] + ['rejected_arguments']}

    for name in validated:
        result = getattr(engine, name)()
        observations[name] = result
        trace.append({'tool': name, 'label': TOOL_LABELS[name]})
        messages.append({'role': 'tool', 'tool_name': name, 'content': json.dumps(result)})
    return {'messages': messages, 'observations': observations, 'trace': trace,
            'graph_steps': state['graph_steps'] + ['tools']}


def validate_answer(state):
    engine = state['engine']
    steps = state['graph_steps'] + ['validate']
    missing = engine._required_tools() - state['observations'].keys()
    if missing:
        messages = state['messages'] + [{'role': 'user', 'content':
            'You must get evidence from these tools before answering: ' + ', '.join(sorted(missing))}]
        return {'messages': messages, 'route': 'model', 'graph_steps': steps}
    engine.observations, engine.trace = state['observations'], state['trace']
    try:
        report = engine._final_report(state['message'].get('content', ''), state['client'].model)
    except (AgentUnavailable, ValueError, TypeError) as error:
        if state['structured']:
            raise AgentUnavailable('Model did not produce a valid report') from None
        messages = state['messages'] + [{'role': 'user', 'content':
            'Using the observed tool results, now return the final JSON summary and checklist. '
            'Do not invent currencies, rates, or lender decisions. '
            'Validation feedback: ' + (engine.output_policy_error(str(state['message'].get('content', ''))) or str(error))}]
        return {'messages': messages, 'structured': True, 'route': 'model', 'graph_steps': steps}
    report.update(orchestrator='langgraph', graph_steps=steps,
                  model_calls=state['turns'], tool_calls=len(state['trace']))
    return {'report': report, 'route': 'finish', 'graph_steps': steps}


@lru_cache(maxsize=1)
def application_graph():
    builder = StateGraph(AgentState)
    builder.add_node('model', call_model)
    builder.add_node('tools', execute_tools)
    builder.add_node('validate', validate_answer)
    builder.add_edge(START, 'model')
    builder.add_conditional_edges('model', route_model, {'tools': 'tools', 'validate': 'validate'})
    builder.add_edge('tools', 'model')
    builder.add_conditional_edges('validate', lambda state: state['route'], {'model': 'model', 'finish': END})
    return builder.compile()


def run_application_graph(engine):
    initial = {
        'engine': engine, 'client': OllamaClient(), 'observations': {}, 'trace': [],
        'turns': 0, 'structured': False, 'started': time.monotonic(), 'graph_steps': [],
        'messages': [{'role': 'system', 'content': SYSTEM_PROMPT},
                     {'role': 'user', 'content': GOALS[engine.goal] +
                      ('\nUser question: ' + engine.question if engine.question else '')}],
    }
    # Never upload financial context through environment-enabled LangSmith tracing.
    with tracing_context(enabled=False):
        result = application_graph().invoke(initial, config={
            'recursion_limit': engine.MAX_TURNS * 3 + 4, 'callbacks': []})
    return result['report']
