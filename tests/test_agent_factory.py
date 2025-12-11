"""Tests for agent factory module."""

import pytest
from unittest.mock import Mock, patch, MagicMock, AsyncMock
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


@pytest.fixture
def simple_workflow():
    """Create a simple test workflow with a few nodes."""
    nodes = [
        NodeDefinition(
            id="node1",
            type="default",
            component_type="integration-email-poll",
            properties={"host": "imap.example.com"},
            position={"x": 0, "y": 0},
            label="Email Poll"
        ),
        NodeDefinition(
            id="node2",
            type="default",
            component_type="data-transform",
            properties={"expression": "input.toUpperCase()"},
            position={"x": 100, "y": 0},
            label="Transform"
        ),
        NodeDefinition(
            id="node3",
            type="default",
            component_type="llm-prompt",
            properties={"template": "Summarize: {input}"},
            position={"x": 200, "y": 0},
            label="LLM Prompt"
        )
    ]
    
    edges = [
        EdgeDefinition(
            id="edge1",
            source="node1",
            source_handle="output",
            target="node2",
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
    
    return WorkflowDefinition(
        id="test-workflow-1",
        name="Test Workflow",
        description="A test workflow for unit testing",
        status="active",
        nodes=nodes,
        edges=edges,
        team_id="test-team",
        version=1
    )


def test_agent_factory_initialization(llm_config):
    """Test that AgentFactory initializes correctly."""
    factory = AgentFactory(llm_config)
    
    assert factory.llm_config == llm_config
    assert factory.logger is not None


def test_executor_map_contains_all_types():
    """Test that executor map contains all expected node types."""
    expected_types = [
        "data-transform",
        "control-condition",
        "llm-prompt",
        "integration-email-poll",
        "integration-email-send",
        "integration-workday-fetch",
        "document-convert-pdf",
        "data-store"
    ]
    
    for node_type in expected_types:
        assert node_type in AgentFactory.EXECUTOR_MAP


@pytest.mark.asyncio
async def test_create_agent_basic(llm_config, simple_workflow):
    """Test basic agent creation from workflow."""
    factory = AgentFactory(llm_config)
    
    # Mock the LLM creation
    mock_llm = Mock()
    mock_agent = Mock()
    
    mock_tool = Mock()
    
    with patch('src.workflow_engine.agent_factory.ADK_AVAILABLE', True):
        with patch('src.workflow_engine.agent_factory.FunctionTool', return_value=mock_tool):
            with patch('src.workflow_engine.agent_factory.LLMFactory.create_llm', return_value=mock_llm):
                with patch('src.workflow_engine.agent_factory.LlmAgent', return_value=mock_agent) as mock_agent_class:
                    agent = await factory.create_agent(simple_workflow)
    
    # Verify LlmAgent was called with correct parameters
    mock_agent_class.assert_called_once()
    call_kwargs = mock_agent_class.call_args[1]
    
    assert call_kwargs['name'] == "Test_Workflow"
    assert call_kwargs['model'] == mock_llm
    assert call_kwargs['description'] == "A test workflow for unit testing"
    assert 'system_message' in call_kwargs
    assert 'tools' in call_kwargs
    assert 'before_agent_callback' in call_kwargs
    assert 'after_agent_callback' in call_kwargs
    
    assert agent == mock_agent


@pytest.mark.asyncio
async def test_create_agent_validates_workflow(llm_config):
    """Test that create_agent validates the workflow."""
    factory = AgentFactory(llm_config)
    
    # Create invalid workflow (missing required fields)
    invalid_workflow = WorkflowDefinition(
        id="",  # Invalid - empty ID
        name="Test",
        description="Test",
        status="active",
        nodes=[],
        edges=[],
        team_id="test",
        version=1
    )
    
    with patch('src.workflow_engine.agent_factory.ADK_AVAILABLE', True):
        with pytest.raises(ValueError, match="Workflow ID is required"):
            await factory.create_agent(invalid_workflow)


def test_create_tools_for_nodes(llm_config, simple_workflow):
    """Test tool creation for workflow nodes."""
    factory = AgentFactory(llm_config)
    
    # Mock ExecutionGraph
    mock_graph = Mock()
    mock_graph.get_input_mapping.return_value = {}
    
    # Mock FunctionTool
    mock_tool = Mock()
    mock_tool.name = "test_tool"
    
    with patch('src.workflow_engine.agent_factory.FunctionTool', return_value=mock_tool):
        tools = factory._create_tools_for_nodes(simple_workflow.nodes, mock_graph)
    
    # Should create tools for all nodes (all have supported types)
    assert len(tools) == 3
    
    # All tools should be the mocked tool
    assert all(tool == mock_tool for tool in tools)


def test_create_tools_skips_unsupported_types(llm_config):
    """Test that tool creation skips unsupported node types."""
    factory = AgentFactory(llm_config)
    
    nodes = [
        NodeDefinition(
            id="node1",
            type="default",
            component_type="unsupported-type",
            properties={},
            position={"x": 0, "y": 0}
        )
    ]
    
    mock_graph = Mock()
    tools = factory._create_tools_for_nodes(nodes, mock_graph)
    
    # Should skip unsupported type
    assert len(tools) == 0


def test_node_needs_tool(llm_config):
    """Test node_needs_tool logic."""
    factory = AgentFactory(llm_config)
    
    # Node with supported type
    supported_node = NodeDefinition(
        id="node1",
        type="default",
        component_type="data-transform",
        properties={},
        position={"x": 0, "y": 0}
    )
    assert factory._node_needs_tool(supported_node) is True
    
    # Node with unsupported type
    unsupported_node = NodeDefinition(
        id="node2",
        type="default",
        component_type="unknown-type",
        properties={},
        position={"x": 0, "y": 0}
    )
    assert factory._node_needs_tool(unsupported_node) is False


def test_get_tool_name(llm_config):
    """Test tool name generation."""
    factory = AgentFactory(llm_config)
    
    # Node with label
    node_with_label = NodeDefinition(
        id="node1",
        type="default",
        component_type="data-transform",
        properties={},
        position={"x": 0, "y": 0},
        label="My Transform Node"
    )
    assert factory._get_tool_name(node_with_label) == "node_My_Transform_Node"
    
    # Node without label (uses ID)
    node_without_label = NodeDefinition(
        id="transform-123",
        type="default",
        component_type="data-transform",
        properties={},
        position={"x": 0, "y": 0}
    )
    assert factory._get_tool_name(node_without_label) == "node_transform_123"


def test_get_tool_description(llm_config):
    """Test tool description generation."""
    factory = AgentFactory(llm_config)
    
    node = NodeDefinition(
        id="node1",
        type="default",
        component_type="data-transform",
        properties={},
        position={"x": 0, "y": 0},
        label="Transform Data"
    )
    
    description = factory._get_tool_description(node)
    assert "Transform Data" in description
    assert "Transform and process data" in description


def test_prepare_node_inputs_single_source(llm_config):
    """Test preparing node inputs with single source."""
    factory = AgentFactory(llm_config)
    
    # Mock execution graph
    mock_graph = Mock()
    mock_graph.get_input_mapping.return_value = {
        "input": [("node1", "output")]
    }
    
    # Mock session state
    session_state = {
        "node1.output": {"data": "test"}
    }
    
    inputs = factory._prepare_node_inputs("node2", mock_graph, session_state)
    
    assert inputs == {"input": {"data": "test"}}


def test_prepare_node_inputs_multiple_sources_dicts(llm_config):
    """Test preparing node inputs with multiple sources (dict merge)."""
    factory = AgentFactory(llm_config)
    
    # Mock execution graph
    mock_graph = Mock()
    mock_graph.get_input_mapping.return_value = {
        "input": [("node1", "output"), ("node2", "output")]
    }
    
    # Mock session state with dict values
    session_state = {
        "node1.output": {"key1": "value1"},
        "node2.output": {"key2": "value2"}
    }
    
    inputs = factory._prepare_node_inputs("node3", mock_graph, session_state)
    
    assert inputs == {"input": {"key1": "value1", "key2": "value2"}}


def test_prepare_node_inputs_multiple_sources_list(llm_config):
    """Test preparing node inputs with multiple sources (list)."""
    factory = AgentFactory(llm_config)
    
    # Mock execution graph
    mock_graph = Mock()
    mock_graph.get_input_mapping.return_value = {
        "input": [("node1", "output"), ("node2", "output")]
    }
    
    # Mock session state with non-dict values
    session_state = {
        "node1.output": "value1",
        "node2.output": "value2"
    }
    
    inputs = factory._prepare_node_inputs("node3", mock_graph, session_state)
    
    assert inputs == {"input": ["value1", "value2"]}


def test_store_node_outputs(llm_config):
    """Test storing node outputs in session state."""
    factory = AgentFactory(llm_config)
    
    session_state = {}
    outputs = {
        "output": {"result": "success"},
        "metadata": {"timestamp": "2024-01-01"}
    }
    
    factory._store_node_outputs("node1", outputs, session_state)
    
    assert session_state["node1.output"] == {"result": "success"}
    assert session_state["node1.metadata"] == {"timestamp": "2024-01-01"}


@pytest.mark.asyncio
async def test_create_callbacks(llm_config, simple_workflow):
    """Test callback creation."""
    factory = AgentFactory(llm_config)
    
    # Mock execution graph
    mock_graph = Mock()
    mock_graph.get_start_nodes.return_value = ["node1"]
    
    callbacks = factory._create_callbacks(simple_workflow, mock_graph)
    
    assert "before_agent_callback" in callbacks
    assert "after_agent_callback" in callbacks
    assert callable(callbacks["before_agent_callback"])
    assert callable(callbacks["after_agent_callback"])


@pytest.mark.asyncio
async def test_before_agent_callback_initializes_state(llm_config, simple_workflow):
    """Test that before_agent callback initializes workflow state."""
    factory = AgentFactory(llm_config)
    
    # Mock execution graph
    mock_graph = Mock()
    mock_graph.get_start_nodes.return_value = ["node1", "node2"]
    
    callbacks = factory._create_callbacks(simple_workflow, mock_graph)
    before_callback = callbacks["before_agent_callback"]
    
    # Mock callback context
    mock_context = Mock()
    mock_context.state = {}
    mock_context.invocation_id = "test-invocation-123"
    
    result = await before_callback(callback_context=mock_context, agent_input=None)
    
    # Should return None to allow agent to proceed
    assert result is None
    
    # Should initialize state
    assert mock_context.state["workflow_id"] == "test-workflow-1"
    assert mock_context.state["workflow_name"] == "Test Workflow"
    assert mock_context.state["execution_start"] == "test-invocation-123"
    assert mock_context.state["temp:start_nodes"] == ["node1", "node2"]


@pytest.mark.asyncio
async def test_after_agent_callback_logs_completion(llm_config, simple_workflow):
    """Test that after_agent callback logs completion."""
    factory = AgentFactory(llm_config)
    
    mock_graph = Mock()
    callbacks = factory._create_callbacks(simple_workflow, mock_graph)
    after_callback = callbacks["after_agent_callback"]
    
    # Mock callback context
    mock_context = Mock()
    mock_context.state = {
        "workflow_id": "test-workflow-1",
        "node1.output": "data"
    }
    mock_context.invocation_id = "test-invocation-123"
    
    mock_output = {"result": "success"}
    
    result = await after_callback(callback_context=mock_context, agent_output=mock_output)
    
    # Should return None to use agent's output as-is
    assert result is None


@pytest.mark.asyncio
async def test_tool_function_execution(llm_config):
    """Test that tool function executes node correctly."""
    factory = AgentFactory(llm_config)
    
    # Create a test node
    node = NodeDefinition(
        id="test-node",
        type="default",
        component_type="data-transform",
        properties={"expression": "test"},
        position={"x": 0, "y": 0}
    )
    
    # Mock executor
    mock_executor = Mock()
    mock_executor.execute = AsyncMock(return_value={"output": "result"})
    
    # Mock execution graph
    mock_graph = Mock()
    mock_graph.get_input_mapping.return_value = {}
    
    # Create tool function
    tool_function = factory._create_tool_function(node, mock_executor, mock_graph)
    
    # Mock tool context
    mock_context = Mock()
    mock_context.state = {}
    
    # Execute tool function
    result = await tool_function(mock_context)
    
    # Verify executor was called
    mock_executor.execute.assert_called_once()
    
    # Verify output was stored in state
    assert mock_context.state["test-node.output"] == "result"
    
    # Verify result was returned
    assert result == {"output": "result"}


@pytest.mark.asyncio
async def test_create_agent_with_llm_prompt_node(llm_config):
    """Test agent creation with LLM prompt node."""
    # Create workflow with LLM prompt node
    nodes = [
        NodeDefinition(
            id="llm-node",
            type="default",
            component_type="llm-prompt",
            properties={
                "template": "Answer: {question}",
                "temperature": 0.8,
                "maxTokens": 500
            },
            position={"x": 0, "y": 0},
            label="LLM Node"
        )
    ]
    
    workflow = WorkflowDefinition(
        id="llm-workflow",
        name="LLM Workflow",
        description="Workflow with LLM",
        status="active",
        nodes=nodes,
        edges=[],
        team_id="test-team",
        version=1
    )
    
    factory = AgentFactory(llm_config)
    
    # Mock the LLM creation
    mock_llm = Mock()
    mock_agent = Mock()
    
    mock_tool = Mock()
    
    with patch('src.workflow_engine.agent_factory.ADK_AVAILABLE', True):
        with patch('src.workflow_engine.agent_factory.FunctionTool', return_value=mock_tool):
            with patch('src.workflow_engine.agent_factory.LLMFactory.create_llm', return_value=mock_llm):
                with patch('src.workflow_engine.agent_factory.LlmAgent', return_value=mock_agent):
                    agent = await factory.create_agent(workflow)
    
    assert agent == mock_agent


@pytest.mark.asyncio
async def test_create_agent_with_callback_manager(llm_config, simple_workflow):
    """Test that CallbackManager callbacks are registered when provided."""
    from src.workflow_engine.callback_manager import CallbackManager, CallbackConfig
    
    # Create callback manager
    callback_config = CallbackConfig(
        content_filtering_enabled=True,
        argument_validation_enabled=True
    )
    
    with patch('src.workflow_engine.callback_manager.ADK_AVAILABLE', True):
        callback_manager = CallbackManager(callback_config)
    
    # Create factory with callback manager
    factory = AgentFactory(llm_config, callback_manager=callback_manager)
    
    # Mock the LLM creation
    mock_llm = Mock()
    mock_agent = Mock()
    mock_tool = Mock()
    
    with patch('src.workflow_engine.agent_factory.ADK_AVAILABLE', True):
        with patch('src.workflow_engine.agent_factory.FunctionTool', return_value=mock_tool):
            with patch('src.workflow_engine.agent_factory.LLMFactory.create_llm', return_value=mock_llm):
                with patch('src.workflow_engine.agent_factory.LlmAgent', return_value=mock_agent) as mock_agent_class:
                    agent = await factory.create_agent(simple_workflow)
    
    # Verify LlmAgent was called with callback manager callbacks
    call_kwargs = mock_agent_class.call_args[1]
    
    # Check that all callbacks are registered
    assert 'before_model_callback' in call_kwargs
    assert 'after_model_callback' in call_kwargs
    assert 'before_tool_callback' in call_kwargs
    assert 'after_tool_callback' in call_kwargs
    assert 'before_agent_callback' in call_kwargs
    assert 'after_agent_callback' in call_kwargs
    
    # Verify callbacks are from callback manager
    assert call_kwargs['before_model_callback'] == callback_manager.before_model_callback
    assert call_kwargs['after_model_callback'] == callback_manager.after_model_callback
    assert call_kwargs['before_tool_callback'] == callback_manager.before_tool_callback
    assert call_kwargs['after_tool_callback'] == callback_manager.after_tool_callback
    
    # Agent callbacks should be combined functions, not direct references
    assert call_kwargs['before_agent_callback'] != callback_manager.before_agent_callback
    assert call_kwargs['after_agent_callback'] != callback_manager.after_agent_callback
    
    assert agent == mock_agent


@pytest.mark.asyncio
async def test_create_agent_without_callback_manager(llm_config, simple_workflow):
    """Test that agent creation works without CallbackManager."""
    # Create factory without callback manager
    factory = AgentFactory(llm_config, callback_manager=None)
    
    # Mock the LLM creation
    mock_llm = Mock()
    mock_agent = Mock()
    mock_tool = Mock()
    
    with patch('src.workflow_engine.agent_factory.ADK_AVAILABLE', True):
        with patch('src.workflow_engine.agent_factory.FunctionTool', return_value=mock_tool):
            with patch('src.workflow_engine.agent_factory.LLMFactory.create_llm', return_value=mock_llm):
                with patch('src.workflow_engine.agent_factory.LlmAgent', return_value=mock_agent) as mock_agent_class:
                    agent = await factory.create_agent(simple_workflow)
    
    # Verify LlmAgent was called with only workflow callbacks
    call_kwargs = mock_agent_class.call_args[1]
    
    # Should have agent callbacks but not model/tool callbacks
    assert 'before_agent_callback' in call_kwargs
    assert 'after_agent_callback' in call_kwargs
    
    # Model and tool callbacks should not be registered
    assert 'before_model_callback' not in call_kwargs
    assert 'after_model_callback' not in call_kwargs
    assert 'before_tool_callback' not in call_kwargs
    assert 'after_tool_callback' not in call_kwargs
    
    assert agent == mock_agent


@pytest.mark.asyncio
async def test_combined_agent_callbacks_execution(llm_config, simple_workflow):
    """Test that combined agent callbacks execute both workflow and CallbackManager callbacks."""
    from src.workflow_engine.callback_manager import CallbackManager, CallbackConfig
    
    # Create callback manager
    callback_config = CallbackConfig()
    
    with patch('src.workflow_engine.callback_manager.ADK_AVAILABLE', True):
        callback_manager = CallbackManager(callback_config)
    
    # Create factory with callback manager
    factory = AgentFactory(llm_config, callback_manager=callback_manager)
    
    # Mock execution graph
    mock_graph = Mock()
    mock_graph.get_start_nodes.return_value = ["node1"]
    
    # Create callbacks
    callbacks = factory._create_callbacks(simple_workflow, mock_graph)
    
    # Get the original workflow callbacks
    original_before = callbacks["before_agent_callback"]
    original_after = callbacks["after_agent_callback"]
    
    # Now simulate what happens in create_agent
    async def combined_before_agent(callback_context, agent_input):
        """Combined before_agent callback."""
        if original_before:
            result = await original_before(callback_context=callback_context, agent_input=agent_input)
            if result is not None:
                agent_input = result
        
        result = await callback_manager.before_agent_callback(
            callback_context,
            agent_input
        )
        return result
    
    async def combined_after_agent(callback_context, agent_output):
        """Combined after_agent callback."""
        result = await callback_manager.after_agent_callback(
            callback_context,
            agent_output
        )
        if result is not None:
            agent_output = result
        
        if original_after:
            result = await original_after(callback_context=callback_context, agent_output=agent_output)
            if result is not None:
                agent_output = result
        
        return agent_output
    
    # Mock callback context
    mock_context = Mock()
    mock_context.state = {}
    mock_context.invocation_id = "test-invocation-123"
    
    # Test combined before callback
    result = await combined_before_agent(mock_context, None)
    assert result is None
    
    # Should have state from both callbacks
    assert "workflow_id" in mock_context.state  # From workflow callback
    assert "agent_execution_started" in mock_context.state  # From CallbackManager
    
    # Test combined after callback
    mock_output = {"result": "success"}
    result = await combined_after_agent(mock_context, mock_output)
    
    # Should have completion state from CallbackManager
    assert "agent_execution_completed" in mock_context.state
