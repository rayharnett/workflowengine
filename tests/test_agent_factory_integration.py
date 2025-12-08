"""Integration tests for agent factory."""

import pytest
from unittest.mock import Mock, patch
from src.workflow_engine.agent_factory import AgentFactory
from src.workflow_engine.config import LLMConfig
from src.workflow_engine.workflow_definition import (
    WorkflowDefinition,
    NodeDefinition,
    EdgeDefinition
)


@pytest.fixture
def llm_config():
    """Create a test LLM configuration."""
    return LLMConfig(
        provider="openai-compatible",
        model="test-model",
        base_url="http://localhost:1234/v1",
        temperature=0.7,
        max_tokens=1000
    )


@pytest.mark.asyncio
async def test_agent_factory_creates_agent_with_correct_metadata(llm_config):
    """
    Test that agent factory creates an agent with correct metadata.
    Validates Requirements 3.1, 3.2, 3.3
    """
    # Create a workflow
    workflow = WorkflowDefinition(
        id="test-workflow",
        name="Test Workflow Name",
        description="Test Workflow Description",
        status="active",
        nodes=[],
        edges=[],
        team_id="test-team",
        version=1
    )
    
    factory = AgentFactory(llm_config)
    
    # Mock dependencies
    mock_llm = Mock()
    mock_agent = Mock()
    
    with patch('src.workflow_engine.agent_factory.ADK_AVAILABLE', True):
        with patch('src.workflow_engine.agent_factory.LLMFactory.create_llm', return_value=mock_llm):
            with patch('src.workflow_engine.agent_factory.LlmAgent', return_value=mock_agent) as mock_agent_class:
                agent = await factory.create_agent(workflow)
    
    # Verify agent was created with correct metadata
    call_kwargs = mock_agent_class.call_args[1]
    assert call_kwargs['name'] == "Test Workflow Name"
    assert call_kwargs['description'] == "Test Workflow Description"
    assert call_kwargs['model'] == mock_llm


@pytest.mark.asyncio
async def test_agent_factory_registers_tools_for_all_node_types(llm_config):
    """
    Test that agent factory registers tools for all supported node types.
    Validates Requirements 3.5, 4.1, 4.2, 4.3, 4.5
    """
    # Create workflow with various node types
    nodes = [
        NodeDefinition(
            id="email-poll",
            type="default",
            component_type="integration-email-poll",
            properties={"host": "imap.example.com"},
            position={"x": 0, "y": 0}
        ),
        NodeDefinition(
            id="transform",
            type="default",
            component_type="data-transform",
            properties={"expression": "input.toUpperCase()"},
            position={"x": 100, "y": 0}
        ),
        NodeDefinition(
            id="llm",
            type="default",
            component_type="llm-prompt",
            properties={"template": "Summarize: {input}"},
            position={"x": 200, "y": 0}
        ),
        NodeDefinition(
            id="condition",
            type="default",
            component_type="control-condition",
            properties={"operator": "equals"},
            position={"x": 300, "y": 0}
        ),
        NodeDefinition(
            id="email-send",
            type="default",
            component_type="integration-email-send",
            properties={"to": "test@example.com"},
            position={"x": 400, "y": 0}
        )
    ]
    
    workflow = WorkflowDefinition(
        id="test-workflow",
        name="Multi-Node Workflow",
        description="Workflow with multiple node types",
        status="active",
        nodes=nodes,
        edges=[],
        team_id="test-team",
        version=1
    )
    
    factory = AgentFactory(llm_config)
    
    # Mock dependencies
    mock_llm = Mock()
    mock_agent = Mock()
    mock_tool = Mock()
    
    with patch('src.workflow_engine.agent_factory.ADK_AVAILABLE', True):
        with patch('src.workflow_engine.agent_factory.FunctionTool', return_value=mock_tool):
            with patch('src.workflow_engine.agent_factory.LLMFactory.create_llm', return_value=mock_llm):
                with patch('src.workflow_engine.agent_factory.LlmAgent', return_value=mock_agent) as mock_agent_class:
                    agent = await factory.create_agent(workflow)
    
    # Verify tools were registered
    call_kwargs = mock_agent_class.call_args[1]
    tools = call_kwargs['tools']
    
    # Should have 5 tools (one for each node)
    assert len(tools) == 5


@pytest.mark.asyncio
async def test_agent_factory_handles_data_flow_between_nodes(llm_config):
    """
    Test that agent factory correctly handles data flow between nodes.
    Validates Requirements 5.1, 5.2, 5.3
    """
    # Create workflow with connected nodes
    nodes = [
        NodeDefinition(
            id="node1",
            type="default",
            component_type="data-transform",
            properties={"expression": "input"},
            position={"x": 0, "y": 0}
        ),
        NodeDefinition(
            id="node2",
            type="default",
            component_type="data-transform",
            properties={"expression": "input"},
            position={"x": 100, "y": 0}
        )
    ]
    
    edges = [
        EdgeDefinition(
            id="edge1",
            source="node1",
            source_handle="output",
            target="node2",
            target_handle="input"
        )
    ]
    
    workflow = WorkflowDefinition(
        id="test-workflow",
        name="Data Flow Workflow",
        description="Workflow with data flow",
        status="active",
        nodes=nodes,
        edges=edges,
        team_id="test-team",
        version=1
    )
    
    factory = AgentFactory(llm_config)
    
    # Test input preparation
    session_state = {
        "node1.output": {"data": "test"}
    }
    
    # Mock execution graph
    from src.workflow_engine.flow_controller import ExecutionGraph
    graph = ExecutionGraph(edges)
    
    # Prepare inputs for node2
    inputs = factory._prepare_node_inputs("node2", graph, session_state)
    
    # Verify input was correctly retrieved from session state
    assert inputs == {"input": {"data": "test"}}
    
    # Test output storage
    outputs = {"output": {"result": "processed"}}
    factory._store_node_outputs("node2", outputs, session_state)
    
    # Verify output was stored in session state
    assert session_state["node2.output"] == {"result": "processed"}


@pytest.mark.asyncio
async def test_agent_factory_merges_multiple_inputs(llm_config):
    """
    Test that agent factory correctly merges multiple inputs.
    Validates Requirement 5.4
    """
    # Create workflow with multiple edges to same target
    nodes = [
        NodeDefinition(
            id="node1",
            type="default",
            component_type="data-transform",
            properties={},
            position={"x": 0, "y": 0}
        ),
        NodeDefinition(
            id="node2",
            type="default",
            component_type="data-transform",
            properties={},
            position={"x": 0, "y": 100}
        ),
        NodeDefinition(
            id="node3",
            type="default",
            component_type="data-transform",
            properties={},
            position={"x": 100, "y": 50}
        )
    ]
    
    edges = [
        EdgeDefinition(
            id="edge1",
            source="node1",
            source_handle="output",
            target="node3",
            target_handle="input"
        ),
        EdgeDefinition(
            id="edge2",
            source="node2",
            source_handle="output",
            target="node3",
            target_handle="input"
        )
    ]
    
    workflow = WorkflowDefinition(
        id="test-workflow",
        name="Merge Workflow",
        description="Workflow with merged inputs",
        status="active",
        nodes=nodes,
        edges=edges,
        team_id="test-team",
        version=1
    )
    
    factory = AgentFactory(llm_config)
    
    # Test merging dict inputs
    session_state = {
        "node1.output": {"key1": "value1"},
        "node2.output": {"key2": "value2"}
    }
    
    from src.workflow_engine.flow_controller import ExecutionGraph
    graph = ExecutionGraph(edges)
    
    inputs = factory._prepare_node_inputs("node3", graph, session_state)
    
    # Verify inputs were merged
    assert inputs == {"input": {"key1": "value1", "key2": "value2"}}


@pytest.mark.asyncio
async def test_agent_factory_creates_callbacks(llm_config):
    """
    Test that agent factory creates before and after callbacks.
    Validates callback creation for flow control.
    """
    workflow = WorkflowDefinition(
        id="test-workflow",
        name="Callback Test",
        description="Test callbacks",
        status="active",
        nodes=[],
        edges=[],
        team_id="test-team",
        version=1
    )
    
    factory = AgentFactory(llm_config)
    
    # Mock dependencies
    mock_llm = Mock()
    mock_agent = Mock()
    
    with patch('src.workflow_engine.agent_factory.ADK_AVAILABLE', True):
        with patch('src.workflow_engine.agent_factory.LLMFactory.create_llm', return_value=mock_llm):
            with patch('src.workflow_engine.agent_factory.LlmAgent', return_value=mock_agent) as mock_agent_class:
                agent = await factory.create_agent(workflow)
    
    # Verify callbacks were registered
    call_kwargs = mock_agent_class.call_args[1]
    assert 'before_agent_callback' in call_kwargs
    assert 'after_agent_callback' in call_kwargs
    assert callable(call_kwargs['before_agent_callback'])
    assert callable(call_kwargs['after_agent_callback'])
