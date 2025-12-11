"""Tests for workflow agent factory module."""

import pytest
from unittest.mock import Mock, patch, AsyncMock
from src.workflow_engine.workflow_agent_factory import (
    WorkflowAgentFactory,
    WorkflowType
)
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
def agent_factory(llm_config):
    """Create a test agent factory."""
    return AgentFactory(llm_config)


@pytest.fixture
def sequential_workflow():
    """Create a sequential workflow for testing."""
    nodes = [
        NodeDefinition(
            id="node1",
            type="default",
            component_type="data-transform",
            properties={},
            position={"x": 0, "y": 0},
            label="Node 1"
        ),
        NodeDefinition(
            id="node2",
            type="default",
            component_type="data-transform",
            properties={},
            position={"x": 100, "y": 0},
            label="Node 2"
        ),
        NodeDefinition(
            id="node3",
            type="default",
            component_type="data-transform",
            properties={},
            position={"x": 200, "y": 0},
            label="Node 3"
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
        id="sequential-workflow",
        name="Sequential Workflow",
        description="A sequential test workflow",
        status="active",
        nodes=nodes,
        edges=edges,
        team_id="test-team",
        version=1
    )


@pytest.fixture
def parallel_workflow():
    """Create a parallel workflow for testing."""
    nodes = [
        NodeDefinition(
            id="node1",
            type="default",
            component_type="data-transform",
            properties={},
            position={"x": 0, "y": 0},
            label="Start"
        ),
        NodeDefinition(
            id="node2",
            type="default",
            component_type="data-transform",
            properties={},
            position={"x": 100, "y": -50},
            label="Branch 1"
        ),
        NodeDefinition(
            id="node3",
            type="default",
            component_type="data-transform",
            properties={},
            position={"x": 100, "y": 0},
            label="Branch 2"
        ),
        NodeDefinition(
            id="node4",
            type="default",
            component_type="data-transform",
            properties={},
            position={"x": 100, "y": 50},
            label="Branch 3"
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
            source="node1",
            source_handle="result",
            target="node3",
            target_handle="input"
        ),
        EdgeDefinition(
            id="edge3",
            source="node1",
            source_handle="success",
            target="node4",
            target_handle="input"
        )
    ]
    
    return WorkflowDefinition(
        id="parallel-workflow",
        name="Parallel Workflow",
        description="A parallel test workflow",
        status="active",
        nodes=nodes,
        edges=edges,
        team_id="test-team",
        version=1
    )


@pytest.fixture
def loop_workflow():
    """Create a loop workflow for testing."""
    nodes = [
        NodeDefinition(
            id="node1",
            type="default",
            component_type="control-condition",
            properties={"condition": "count < 10"},
            position={"x": 0, "y": 0},
            label="Condition"
        ),
        NodeDefinition(
            id="node2",
            type="default",
            component_type="data-transform",
            properties={},
            position={"x": 100, "y": 0},
            label="Process"
        )
    ]
    
    edges = [
        EdgeDefinition(
            id="edge1",
            source="node1",
            source_handle="true",
            target="node2",
            target_handle="input"
        ),
        EdgeDefinition(
            id="edge2",
            source="node2",
            source_handle="output",
            target="node1",
            target_handle="input"
        )
    ]
    
    return WorkflowDefinition(
        id="loop-workflow",
        name="Loop Workflow",
        description="A loop test workflow",
        status="active",
        nodes=nodes,
        edges=edges,
        team_id="test-team",
        version=1
    )


def test_workflow_agent_factory_initialization(llm_config, agent_factory):
    """Test that WorkflowAgentFactory initializes correctly."""
    with patch('src.workflow_engine.workflow_agent_factory.ADK_AVAILABLE', True):
        factory = WorkflowAgentFactory(llm_config, agent_factory)
        
        assert factory.llm_config == llm_config
        assert factory.agent_factory == agent_factory
        assert factory.logger is not None


def test_workflow_agent_factory_requires_adk():
    """Test that WorkflowAgentFactory requires ADK."""
    llm_config = LLMConfig(
        provider="openai-compatible",
        model="test-model",
        base_url="http://localhost:1234/v1"
    )
    agent_factory = Mock()
    
    with patch('src.workflow_engine.workflow_agent_factory.ADK_AVAILABLE', False):
        with pytest.raises(ImportError, match="google-adk package is required"):
            WorkflowAgentFactory(llm_config, agent_factory)


def test_analyze_workflow_structure_sequential(llm_config, agent_factory, sequential_workflow):
    """Test workflow structure analysis for sequential workflow."""
    with patch('src.workflow_engine.workflow_agent_factory.ADK_AVAILABLE', True):
        factory = WorkflowAgentFactory(llm_config, agent_factory)
        
        workflow_type = factory._analyze_workflow_structure(sequential_workflow)
        
        assert workflow_type == WorkflowType.SEQUENTIAL


def test_analyze_workflow_structure_parallel(llm_config, agent_factory, parallel_workflow):
    """Test workflow structure analysis for parallel workflow."""
    with patch('src.workflow_engine.workflow_agent_factory.ADK_AVAILABLE', True):
        factory = WorkflowAgentFactory(llm_config, agent_factory)
        
        workflow_type = factory._analyze_workflow_structure(parallel_workflow)
        
        assert workflow_type == WorkflowType.PARALLEL


def test_analyze_workflow_structure_loop(llm_config, agent_factory, loop_workflow):
    """Test workflow structure analysis for loop workflow."""
    with patch('src.workflow_engine.workflow_agent_factory.ADK_AVAILABLE', True):
        factory = WorkflowAgentFactory(llm_config, agent_factory)
        
        workflow_type = factory._analyze_workflow_structure(loop_workflow)
        
        assert workflow_type == WorkflowType.LOOP


def test_analyze_workflow_structure_simple(llm_config, agent_factory):
    """Test workflow structure analysis for simple workflow."""
    simple_workflow = WorkflowDefinition(
        id="simple-workflow",
        name="Simple Workflow",
        description="A simple workflow",
        status="active",
        nodes=[
            NodeDefinition(
                id="node1",
                type="default",
                component_type="data-transform",
                properties={},
                position={"x": 0, "y": 0}
            )
        ],
        edges=[],
        team_id="test-team",
        version=1
    )
    
    with patch('src.workflow_engine.workflow_agent_factory.ADK_AVAILABLE', True):
        factory = WorkflowAgentFactory(llm_config, agent_factory)
        
        workflow_type = factory._analyze_workflow_structure(simple_workflow)
        
        assert workflow_type == WorkflowType.SIMPLE


def test_analyze_workflow_structure_empty_raises_error(llm_config, agent_factory):
    """Test that empty workflow raises error."""
    empty_workflow = WorkflowDefinition(
        id="empty-workflow",
        name="Empty Workflow",
        description="An empty workflow",
        status="active",
        nodes=[],
        edges=[],
        team_id="test-team",
        version=1
    )
    
    with patch('src.workflow_engine.workflow_agent_factory.ADK_AVAILABLE', True):
        factory = WorkflowAgentFactory(llm_config, agent_factory)
        
        with pytest.raises(ValueError, match="Workflow has no nodes"):
            factory._analyze_workflow_structure(empty_workflow)


@pytest.mark.asyncio
async def test_create_workflow_agent_sequential(llm_config, agent_factory, sequential_workflow):
    """Test creating workflow agent for sequential workflow."""
    with patch('src.workflow_engine.workflow_agent_factory.ADK_AVAILABLE', True):
        factory = WorkflowAgentFactory(llm_config, agent_factory)
        
        # Mock SequentialAgent
        mock_sequential_agent = Mock()
        
        with patch('src.workflow_engine.workflow_agent_factory.SequentialAgent', return_value=mock_sequential_agent):
            with patch.object(factory, '_create_node_agent', new_callable=AsyncMock) as mock_create_node:
                mock_create_node.return_value = Mock()
                
                agent = await factory.create_workflow_agent(sequential_workflow)
                
                assert agent == mock_sequential_agent
                # Should create node agents for each node
                assert mock_create_node.call_count == 3


@pytest.mark.asyncio
async def test_create_workflow_agent_parallel(llm_config, agent_factory, parallel_workflow):
    """Test creating workflow agent for parallel workflow."""
    with patch('src.workflow_engine.workflow_agent_factory.ADK_AVAILABLE', True):
        factory = WorkflowAgentFactory(llm_config, agent_factory)
        
        # Mock ParallelAgent
        mock_parallel_agent = Mock()
        
        with patch('src.workflow_engine.workflow_agent_factory.ParallelAgent', return_value=mock_parallel_agent):
            with patch.object(factory, '_create_node_agent', new_callable=AsyncMock) as mock_create_node:
                mock_create_node.return_value = Mock()
                
                agent = await factory.create_workflow_agent(parallel_workflow)
                
                assert agent == mock_parallel_agent
                # Should create node agents for each node
                assert mock_create_node.call_count == 4


@pytest.mark.asyncio
async def test_create_workflow_agent_loop(llm_config, agent_factory, loop_workflow):
    """Test creating workflow agent for loop workflow."""
    with patch('src.workflow_engine.workflow_agent_factory.ADK_AVAILABLE', True):
        factory = WorkflowAgentFactory(llm_config, agent_factory)
        
        # Mock LoopAgent
        mock_loop_agent = Mock()
        
        with patch('src.workflow_engine.workflow_agent_factory.LoopAgent', return_value=mock_loop_agent):
            with patch.object(factory, '_create_sequential_agent', new_callable=AsyncMock) as mock_create_seq:
                mock_create_seq.return_value = Mock()
                
                agent = await factory.create_workflow_agent(loop_workflow)
                
                assert agent == mock_loop_agent
                # Should create sequential agent for loop body
                mock_create_seq.assert_called_once()


@pytest.mark.asyncio
async def test_create_node_agent(llm_config, agent_factory):
    """Test creating NodeAgent for a single node."""
    node = NodeDefinition(
        id="test-node",
        type="default",
        component_type="data-transform",
        properties={},
        position={"x": 0, "y": 0},
        label="Test Node"
    )
    
    workflow = WorkflowDefinition(
        id="test-workflow",
        name="Test Workflow",
        description="Test",
        status="active",
        nodes=[node],
        edges=[],
        team_id="test-team",
        version=1
    )
    
    with patch('src.workflow_engine.workflow_agent_factory.ADK_AVAILABLE', True):
        factory = WorkflowAgentFactory(llm_config, agent_factory)
        
        # Create a mock NodeAgent
        mock_node_agent = Mock()
        
        # Patch where NodeAgent is imported - in the node_agent module
        with patch('src.workflow_engine.node_agent.NodeAgent', return_value=mock_node_agent) as mock_node_agent_class:
            agent = await factory._create_node_agent(node, workflow)
            
            # Verify NodeAgent was created (not LlmAgent)
            assert agent == mock_node_agent
            mock_node_agent_class.assert_called_once()
            
            # Verify correct parameters were passed
            call_kwargs = mock_node_agent_class.call_args[1]
            assert 'test_node_agent' in call_kwargs['name']
            assert call_kwargs['node_id'] == 'test-node'
            assert call_kwargs['node_type'] == 'data-transform'
            assert call_kwargs['output_key'] == 'test_node_output'


@pytest.mark.asyncio
async def test_wrap_subworkflow_as_agent_tool(llm_config, agent_factory):
    """Test wrapping sub-workflow as AgentTool."""
    node = NodeDefinition(
        id="subworkflow-node",
        type="default",
        component_type="subworkflow",
        properties={},
        position={"x": 0, "y": 0},
        label="Sub-workflow"
    )
    
    subworkflow = WorkflowDefinition(
        id="sub-workflow",
        name="Sub Workflow",
        description="A sub-workflow",
        status="active",
        nodes=[
            NodeDefinition(
                id="sub-node",
                type="default",
                component_type="data-transform",
                properties={},
                position={"x": 0, "y": 0}
            )
        ],
        edges=[],
        team_id="test-team",
        version=1
    )
    
    with patch('src.workflow_engine.workflow_agent_factory.ADK_AVAILABLE', True):
        factory = WorkflowAgentFactory(llm_config, agent_factory)
        
        # Mock agent and tool creation
        mock_agent = Mock()
        mock_agent_tool = Mock()
        
        with patch.object(factory, 'create_workflow_agent', new_callable=AsyncMock) as mock_create:
            mock_create.return_value = mock_agent
            
            with patch('src.workflow_engine.workflow_agent_factory.AgentTool', return_value=mock_agent_tool):
                agent_tool = await factory._wrap_subworkflow_as_agent_tool(node, subworkflow)
                
                assert agent_tool == mock_agent_tool
                mock_create.assert_called_once_with(subworkflow)


def test_detect_loop_with_cycle(llm_config, agent_factory, loop_workflow):
    """Test loop detection with actual cycle."""
    with patch('src.workflow_engine.workflow_agent_factory.ADK_AVAILABLE', True):
        factory = WorkflowAgentFactory(llm_config, agent_factory)
        
        from src.workflow_engine.flow_controller import ExecutionGraph
        graph = ExecutionGraph(loop_workflow.edges)
        
        has_loop = factory._detect_loop(loop_workflow, graph)
        
        assert has_loop is True


def test_detect_loop_without_cycle(llm_config, agent_factory, sequential_workflow):
    """Test loop detection without cycle."""
    with patch('src.workflow_engine.workflow_agent_factory.ADK_AVAILABLE', True):
        factory = WorkflowAgentFactory(llm_config, agent_factory)
        
        from src.workflow_engine.flow_controller import ExecutionGraph
        graph = ExecutionGraph(sequential_workflow.edges)
        
        has_loop = factory._detect_loop(sequential_workflow, graph)
        
        assert has_loop is False


def test_is_sequential_true(llm_config, agent_factory, sequential_workflow):
    """Test sequential detection for sequential workflow."""
    with patch('src.workflow_engine.workflow_agent_factory.ADK_AVAILABLE', True):
        factory = WorkflowAgentFactory(llm_config, agent_factory)
        
        from src.workflow_engine.flow_controller import ExecutionGraph
        graph = ExecutionGraph(sequential_workflow.edges)
        
        is_seq = factory._is_sequential(sequential_workflow, graph)
        
        assert is_seq is True


def test_is_sequential_false(llm_config, agent_factory, parallel_workflow):
    """Test sequential detection for parallel workflow."""
    with patch('src.workflow_engine.workflow_agent_factory.ADK_AVAILABLE', True):
        factory = WorkflowAgentFactory(llm_config, agent_factory)
        
        from src.workflow_engine.flow_controller import ExecutionGraph
        graph = ExecutionGraph(parallel_workflow.edges)
        
        is_seq = factory._is_sequential(parallel_workflow, graph)
        
        assert is_seq is False
