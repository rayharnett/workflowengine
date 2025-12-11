"""
Tests for the WorkflowEngine class.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch, MagicMock

from src.workflow_engine.workflow_engine import WorkflowEngine
from src.workflow_engine.config import EngineConfig, LLMConfig
from src.workflow_engine.workflow_definition import WorkflowDefinition, NodeDefinition, EdgeDefinition
from src.workflow_engine.error_handler import WorkflowExecutionError


@pytest.fixture
def llm_config():
    """Create a test LLM configuration."""
    return LLMConfig(
        provider="openai-compatible",
        model="test-model",
        base_url="http://localhost:1234/v1",
        api_key="test-key",
        temperature=0.7,
        max_tokens=1000
    )


@pytest.fixture
def engine_config(llm_config):
    """Create a test engine configuration."""
    return EngineConfig(
        mongo_uri="mongodb://localhost:27017",
        mongo_database="test_db",
        mongo_collection="test_workflows",
        llm_config=llm_config,
        log_level="INFO",
        max_concurrent_workflows=10
    )


@pytest.fixture
def sample_workflow():
    """Create a sample workflow definition."""
    return WorkflowDefinition(
        id="test-workflow-1",
        name="Test Workflow",
        description="A test workflow",
        status="active",
        nodes=[
            NodeDefinition(
                id="node-1",
                type="default",
                component_type="data-transform",
                properties={"expression": "input.value * 2"},
                position={"x": 0, "y": 0},
                label="Transform Node"
            )
        ],
        edges=[],
        team_id="test-team",
        version=1
    )


class TestWorkflowEngine:
    """Tests for WorkflowEngine class."""
    
    def test_engine_initialization(self, engine_config):
        """Test that engine can be initialized with valid config."""
        engine = WorkflowEngine(engine_config)
        
        assert engine.config == engine_config
        assert engine.workflows == {}
        assert engine.agents == {}
        assert engine.runners == {}
        assert not engine._shutdown_requested
    
    def test_engine_initialization_validates_config(self):
        """Test that engine validates configuration on initialization."""
        # Create invalid config (missing required fields)
        invalid_config = EngineConfig(
            mongo_uri="",  # Invalid: empty URI
            mongo_database="test_db",
            mongo_collection="test_workflows",
            llm_config=LLMConfig(
                provider="openai-compatible",
                model="test-model",
                base_url="http://localhost:1234/v1"
            )
        )
        
        with pytest.raises(ValueError, match="MongoDB URI must be specified"):
            WorkflowEngine(invalid_config)
    
    @pytest.mark.asyncio
    async def test_setup_adk_services(self, engine_config):
        """Test that ADK services are set up correctly."""
        engine = WorkflowEngine(engine_config)
        
        # Mock ADK availability
        with patch('src.workflow_engine.workflow_engine.ADK_AVAILABLE', True):
            with patch('src.workflow_engine.workflow_engine.InMemorySessionService') as mock_session:
                with patch('src.workflow_engine.workflow_engine.InMemoryArtifactService') as mock_artifact:
                    mock_session.return_value = Mock()
                    mock_artifact.return_value = Mock()
                    
                    await engine._setup_adk_services()
                    
                    assert engine.session_service is not None
                    assert engine.artifact_service is not None
                    mock_session.assert_called_once()
                    mock_artifact.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_connect_and_load_workflows(self, engine_config, sample_workflow):
        """Test connecting to MongoDB and loading workflows."""
        engine = WorkflowEngine(engine_config)
        
        # Mock WorkflowLoader
        with patch('src.workflow_engine.workflow_engine.WorkflowLoader') as mock_loader_class:
            mock_loader = AsyncMock()
            mock_loader.connect = AsyncMock()
            mock_loader.load_production_workflows = AsyncMock(return_value=[sample_workflow])
            mock_loader_class.return_value = mock_loader
            
            await engine._connect_and_load_workflows()
            
            assert len(engine.workflows) == 1
            assert sample_workflow.id in engine.workflows
            assert engine.workflows[sample_workflow.id] == sample_workflow
            mock_loader.connect.assert_called_once()
            mock_loader.load_production_workflows.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_create_agents(self, engine_config, sample_workflow):
        """Test creating agents for workflows using WorkflowAgentFactory."""
        engine = WorkflowEngine(engine_config)
        engine.workflows[sample_workflow.id] = sample_workflow
        
        # Mock AgentFactory, WorkflowAgentFactory, and Runner
        with patch('src.workflow_engine.workflow_engine.AgentFactory') as mock_agent_factory_class:
            with patch('src.workflow_engine.workflow_engine.WorkflowAgentFactory') as mock_workflow_factory_class:
                with patch('src.workflow_engine.workflow_engine.Runner') as mock_runner_class:
                    with patch('src.workflow_engine.workflow_engine.ADK_AVAILABLE', True):
                        mock_agent = Mock()
                        mock_runner = Mock()
                        
                        # Mock AgentFactory (used by WorkflowAgentFactory)
                        mock_agent_factory = Mock()
                        mock_agent_factory_class.return_value = mock_agent_factory
                        
                        # Mock WorkflowAgentFactory
                        mock_workflow_factory = Mock()
                        mock_workflow_factory.create_workflow_agent = AsyncMock(return_value=mock_agent)
                        mock_workflow_factory_class.return_value = mock_workflow_factory
                        
                        mock_runner_class.return_value = mock_runner
                        
                        # Setup services
                        engine.session_service = Mock()
                        engine.artifact_service = Mock()
                        
                        await engine._create_agents()
                        
                        assert len(engine.agents) == 1
                        assert sample_workflow.id in engine.agents
                        assert len(engine.runners) == 1
                        assert sample_workflow.id in engine.runners
                        
                        # Verify WorkflowAgentFactory was used instead of AgentFactory
                        mock_workflow_factory.create_workflow_agent.assert_called_once_with(sample_workflow)
                        mock_agent_factory_class.assert_called_once_with(engine_config.llm_config)
                        mock_workflow_factory_class.assert_called_once_with(
                            llm_config=engine_config.llm_config,
                            agent_factory=mock_agent_factory
                        )
    
    @pytest.mark.asyncio
    async def test_start_triggers(self, engine_config, sample_workflow):
        """Test starting triggers for workflows."""
        engine = WorkflowEngine(engine_config)
        engine.workflows[sample_workflow.id] = sample_workflow
        
        # Mock TriggerManager
        with patch('src.workflow_engine.workflow_engine.TriggerManager') as mock_manager_class:
            mock_manager = Mock()
            mock_manager.register_trigger = AsyncMock()
            mock_manager.start_all_triggers = AsyncMock()
            mock_manager.get_trigger_count = Mock(return_value=0)
            mock_manager_class.return_value = mock_manager
            
            await engine._start_triggers()
            
            assert engine.trigger_manager is not None
            mock_manager.register_trigger.assert_called_once()
            mock_manager.start_all_triggers.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_execute_workflow_not_found(self, engine_config):
        """Test executing a workflow that doesn't exist."""
        engine = WorkflowEngine(engine_config)
        
        with pytest.raises(WorkflowExecutionError, match="Workflow .* not found"):
            await engine._execute_workflow(
                workflow_id="nonexistent",
                initial_data={}
            )
    
    @pytest.mark.asyncio
    async def test_execute_workflow_success(self, engine_config, sample_workflow):
        """Test successful workflow execution with EventProcessor."""
        engine = WorkflowEngine(engine_config)
        engine.workflows[sample_workflow.id] = sample_workflow
        
        # Setup session service for testing
        from google.adk.sessions import InMemorySessionService
        engine.session_service = InMemorySessionService()
        
        # Mock event with final response
        mock_event = Mock()
        mock_event.partial = False
        mock_event.is_final_response = Mock(return_value=True)
        mock_event.content = "workflow result"
        mock_event.actions = Mock()
        mock_event.actions.state_delta = {}
        mock_event.actions.artifact_delta = {}
        mock_event.actions.transfer_to_agent = None
        mock_event.actions.escalate = False
        
        # Mock runner with async event stream
        async def mock_event_stream():
            yield mock_event
        
        mock_runner = Mock()
        mock_runner.run_async = Mock(return_value=mock_event_stream())
        engine.runners[sample_workflow.id] = mock_runner
        
        # Mock EventProcessor
        with patch('src.workflow_engine.workflow_engine.EventProcessor') as mock_processor_class:
            # Create mock processor instance
            mock_processor = Mock()
            
            # Mock process_event_stream to yield the mock event
            async def mock_process_stream(event_stream, error_aggregator):
                async for event in event_stream:
                    yield event
            
            mock_processor.process_event_stream = mock_process_stream
            mock_processor_class.return_value = mock_processor
            
            result = await engine._execute_workflow(
                workflow_id=sample_workflow.id,
                initial_data={"test": "data"}
            )
            
            assert result["workflow_id"] == sample_workflow.id
            assert result["workflow_name"] == sample_workflow.name
            assert result["status"] == "completed"
            assert "duration" in result
            assert result["result"] == "workflow result"
            assert result["agent_transfer"] is None
            assert result["escalated"] is False
            mock_runner.run_async.assert_called_once()
            mock_processor_class.assert_called_once_with(
                workflow_id=sample_workflow.id,
                workflow_name=sample_workflow.name
            )
    
    @pytest.mark.asyncio
    async def test_execute_workflow_with_agent_transfer(self, engine_config, sample_workflow):
        """Test workflow execution with agent transfer signal."""
        engine = WorkflowEngine(engine_config)
        engine.workflows[sample_workflow.id] = sample_workflow
        
        # Setup session service for testing
        from google.adk.sessions import InMemorySessionService
        engine.session_service = InMemorySessionService()
        
        # Mock event with agent transfer
        mock_event = Mock()
        mock_event.partial = False
        mock_event.is_final_response = Mock(return_value=True)
        mock_event.content = "workflow result"
        mock_event.actions = Mock()
        mock_event.actions.state_delta = {}
        mock_event.actions.artifact_delta = {}
        mock_event.actions.transfer_to_agent = "target_agent"
        mock_event.actions.escalate = False
        
        # Mock runner with async event stream
        async def mock_event_stream():
            yield mock_event
        
        mock_runner = Mock()
        mock_runner.run_async = Mock(return_value=mock_event_stream())
        engine.runners[sample_workflow.id] = mock_runner
        
        # Mock EventProcessor
        with patch('src.workflow_engine.workflow_engine.EventProcessor') as mock_processor_class:
            # Create mock processor instance
            mock_processor = Mock()
            
            # Mock process_event_stream to yield the mock event
            async def mock_process_stream(event_stream, error_aggregator):
                async for event in event_stream:
                    yield event
            
            mock_processor.process_event_stream = mock_process_stream
            mock_processor_class.return_value = mock_processor
            
            result = await engine._execute_workflow(
                workflow_id=sample_workflow.id,
                initial_data={"test": "data"}
            )
            
            assert result["agent_transfer"] == "target_agent"
            assert result["escalated"] is False
    
    @pytest.mark.asyncio
    async def test_execute_workflow_with_escalate(self, engine_config, sample_workflow):
        """Test workflow execution with escalate signal."""
        engine = WorkflowEngine(engine_config)
        engine.workflows[sample_workflow.id] = sample_workflow
        
        # Setup session service for testing
        from google.adk.sessions import InMemorySessionService
        engine.session_service = InMemorySessionService()
        
        # Mock event with escalate signal
        mock_event = Mock()
        mock_event.partial = False
        mock_event.is_final_response = Mock(return_value=False)
        mock_event.content = None
        mock_event.actions = Mock()
        mock_event.actions.state_delta = {}
        mock_event.actions.artifact_delta = {}
        mock_event.actions.transfer_to_agent = None
        mock_event.actions.escalate = True
        
        # Mock runner with async event stream
        async def mock_event_stream():
            yield mock_event
        
        mock_runner = Mock()
        mock_runner.run_async = Mock(return_value=mock_event_stream())
        engine.runners[sample_workflow.id] = mock_runner
        
        # Mock EventProcessor
        with patch('src.workflow_engine.workflow_engine.EventProcessor') as mock_processor_class:
            # Create mock processor instance
            mock_processor = Mock()
            
            # Mock process_event_stream to yield the mock event
            async def mock_process_stream(event_stream, error_aggregator):
                async for event in event_stream:
                    yield event
            
            mock_processor.process_event_stream = mock_process_stream
            mock_processor_class.return_value = mock_processor
            
            result = await engine._execute_workflow(
                workflow_id=sample_workflow.id,
                initial_data={"test": "data"}
            )
            
            assert result["escalated"] is True
            assert result["agent_transfer"] is None
    
    @pytest.mark.asyncio
    async def test_reload_workflows(self, engine_config, sample_workflow):
        """Test reloading workflows."""
        engine = WorkflowEngine(engine_config)
        
        # Setup initial state
        engine.workflows[sample_workflow.id] = sample_workflow
        engine.agents[sample_workflow.id] = Mock()
        engine.runners[sample_workflow.id] = Mock()
        
        # Mock trigger manager
        mock_trigger_manager = Mock()
        mock_trigger_manager.stop_all_triggers = AsyncMock()
        engine.trigger_manager = mock_trigger_manager
        
        # Mock the reload methods
        engine._connect_and_load_workflows = AsyncMock()
        engine._create_agents = AsyncMock()
        engine._start_triggers = AsyncMock()
        
        await engine.reload_workflows()
        
        # Verify workflows were cleared and reloaded
        mock_trigger_manager.stop_all_triggers.assert_called_once()
        engine._connect_and_load_workflows.assert_called_once()
        engine._create_agents.assert_called_once()
        engine._start_triggers.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_stop_engine(self, engine_config):
        """Test stopping the engine gracefully."""
        engine = WorkflowEngine(engine_config)
        
        # Mock components
        mock_trigger_manager = Mock()
        mock_trigger_manager.stop_all_triggers = AsyncMock()
        engine.trigger_manager = mock_trigger_manager
        
        mock_loader = Mock()
        mock_loader.close = AsyncMock()
        engine.workflow_loader = mock_loader
        
        await engine.stop()
        
        assert engine._shutdown_requested
        mock_trigger_manager.stop_all_triggers.assert_called_once()
        mock_loader.close.assert_called_once()
    
    def test_get_status(self, engine_config, sample_workflow):
        """Test getting engine status."""
        engine = WorkflowEngine(engine_config)
        engine.workflows[sample_workflow.id] = sample_workflow
        engine.agents[sample_workflow.id] = Mock()
        engine.runners[sample_workflow.id] = Mock()
        
        # Mock trigger manager
        mock_trigger_manager = Mock()
        mock_trigger_manager.get_trigger_status = Mock(return_value={})
        engine.trigger_manager = mock_trigger_manager
        
        status = engine.get_status()
        
        assert status["running"] is True
        assert sample_workflow.id in status["workflows"]
        assert status["workflows"][sample_workflow.id]["name"] == sample_workflow.name
        assert status["workflows"][sample_workflow.id]["has_agent"] is True
        assert status["workflows"][sample_workflow.id]["has_runner"] is True
        assert "config" in status
        assert status["config"]["llm_provider"] == "openai-compatible"
    
    @pytest.mark.asyncio
    async def test_start_without_adk(self, engine_config):
        """Test that starting without ADK raises ImportError."""
        engine = WorkflowEngine(engine_config)
        
        with patch('src.workflow_engine.workflow_engine.ADK_AVAILABLE', False):
            with pytest.raises(ImportError, match="google-adk package is required"):
                await engine.start()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
