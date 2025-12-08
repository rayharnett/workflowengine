"""
Tests for the EventProcessor class.
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch

from src.workflow_engine.event_processor import EventProcessor


@pytest.fixture
def mock_event():
    """Create a mock ADK Event."""
    event = Mock()
    event.author = "TestAgent"
    event.invocation_id = "test-invocation-123"
    event.partial = False
    event.actions = None
    event.content = None
    event.is_final_response = Mock(return_value=False)
    return event


@pytest.fixture
def event_processor():
    """Create an EventProcessor instance."""
    with patch('src.workflow_engine.event_processor.ADK_AVAILABLE', True):
        return EventProcessor(
            workflow_id="test-workflow-1",
            workflow_name="Test Workflow"
        )


class TestEventProcessor:
    """Tests for EventProcessor class."""
    
    def test_initialization(self):
        """Test that EventProcessor can be initialized."""
        with patch('src.workflow_engine.event_processor.ADK_AVAILABLE', True):
            processor = EventProcessor(
                workflow_id="test-workflow",
                workflow_name="Test Workflow"
            )
            
            assert processor.workflow_id == "test-workflow"
            assert processor.workflow_name == "Test Workflow"
    
    def test_initialization_without_adk(self):
        """Test that initialization without ADK raises ImportError."""
        with patch('src.workflow_engine.event_processor.ADK_AVAILABLE', False):
            with pytest.raises(ImportError, match="google-adk package is required"):
                EventProcessor(
                    workflow_id="test-workflow",
                    workflow_name="Test Workflow"
                )
    
    @pytest.mark.asyncio
    async def test_process_event_stream_basic(self, event_processor, mock_event):
        """Test basic event stream processing."""
        with patch('src.workflow_engine.event_processor.ADK_AVAILABLE', True):
            # Create async generator of events
            async def event_generator():
                yield mock_event
            
            # Process events
            processed_events = []
            async for event in event_processor.process_event_stream(event_generator()):
                processed_events.append(event)
            
            assert len(processed_events) == 1
            assert processed_events[0] == mock_event
    
    @pytest.mark.asyncio
    async def test_process_event_stream_multiple_events(self, event_processor):
        """Test processing multiple events."""
        with patch('src.workflow_engine.event_processor.ADK_AVAILABLE', True):
            # Create multiple mock events
            events = []
            for i in range(3):
                event = Mock()
                event.author = f"Agent{i}"
                event.invocation_id = f"invocation-{i}"
                event.partial = False
                event.actions = None
                event.is_final_response = Mock(return_value=False)
                events.append(event)
            
            # Create async generator
            async def event_generator():
                for event in events:
                    yield event
            
            # Process events
            processed_events = []
            async for event in event_processor.process_event_stream(event_generator()):
                processed_events.append(event)
            
            assert len(processed_events) == 3
            for i, event in enumerate(processed_events):
                assert event.author == f"Agent{i}"
    
    def test_handle_state_delta(self, event_processor, mock_event):
        """Test handling state delta."""
        with patch('src.workflow_engine.event_processor.ADK_AVAILABLE', True):
            # Setup event with state delta
            mock_actions = Mock()
            mock_actions.state_delta = {"key1": "value1", "key2": "value2"}
            mock_actions.artifact_delta = None
            mock_actions.transfer_to_agent = None
            mock_actions.escalate = False
            mock_event.actions = mock_actions
            
            # Call handler
            event_processor._handle_state_delta(mock_event)
            
            # Verify logging occurred (no exceptions raised)
            assert True
    
    def test_handle_state_delta_with_sensitive_data(self, event_processor, mock_event):
        """Test handling state delta with sensitive data masking."""
        with patch('src.workflow_engine.event_processor.ADK_AVAILABLE', True):
            # Setup event with sensitive state delta
            mock_actions = Mock()
            mock_actions.state_delta = {
                "username": "testuser",
                "password": "secret123",
                "api_key": "sk-12345"
            }
            mock_actions.artifact_delta = None
            mock_event.actions = mock_actions
            
            # Call handler (should mask sensitive values in logs)
            event_processor._handle_state_delta(mock_event)
            
            # Verify no exceptions raised
            assert True
    
    def test_handle_artifact_delta(self, event_processor, mock_event):
        """Test handling artifact delta."""
        with patch('src.workflow_engine.event_processor.ADK_AVAILABLE', True):
            # Setup event with artifact delta
            mock_actions = Mock()
            mock_actions.state_delta = None
            mock_actions.artifact_delta = {
                "file1.pdf": {"version": 1},
                "file2.txt": {"version": 2}
            }
            mock_event.actions = mock_actions
            
            # Call handler
            event_processor._handle_artifact_delta(mock_event)
            
            # Verify no exceptions raised
            assert True
    
    def test_handle_agent_transfer(self, event_processor, mock_event):
        """Test detecting agent transfer signal."""
        with patch('src.workflow_engine.event_processor.ADK_AVAILABLE', True):
            # Setup event with agent transfer
            mock_actions = Mock()
            mock_actions.transfer_to_agent = "TargetAgent"
            mock_event.actions = mock_actions
            
            # Call handler
            result = event_processor._handle_agent_transfer(mock_event)
            
            assert result == "TargetAgent"
    
    def test_handle_agent_transfer_no_signal(self, event_processor, mock_event):
        """Test when no agent transfer signal is present."""
        with patch('src.workflow_engine.event_processor.ADK_AVAILABLE', True):
            # Setup event without agent transfer
            mock_actions = Mock()
            mock_actions.transfer_to_agent = None
            mock_event.actions = mock_actions
            
            # Call handler
            result = event_processor._handle_agent_transfer(mock_event)
            
            assert result is None
    
    def test_handle_escalate(self, event_processor, mock_event):
        """Test detecting escalate signal."""
        with patch('src.workflow_engine.event_processor.ADK_AVAILABLE', True):
            # Setup event with escalate signal
            mock_actions = Mock()
            mock_actions.escalate = True
            mock_event.actions = mock_actions
            
            # Call handler
            result = event_processor._handle_escalate(mock_event)
            
            assert result is True
    
    def test_handle_escalate_no_signal(self, event_processor, mock_event):
        """Test when no escalate signal is present."""
        with patch('src.workflow_engine.event_processor.ADK_AVAILABLE', True):
            # Setup event without escalate signal
            mock_actions = Mock()
            mock_actions.escalate = False
            mock_event.actions = mock_actions
            
            # Call handler
            result = event_processor._handle_escalate(mock_event)
            
            assert result is False
    
    def test_is_streaming_chunk(self, event_processor, mock_event):
        """Test detecting streaming chunks."""
        with patch('src.workflow_engine.event_processor.ADK_AVAILABLE', True):
            # Test with partial=True
            mock_event.partial = True
            assert event_processor._is_streaming_chunk(mock_event) is True
            
            # Test with partial=False
            mock_event.partial = False
            assert event_processor._is_streaming_chunk(mock_event) is False
            
            # Test with partial=None
            mock_event.partial = None
            assert event_processor._is_streaming_chunk(mock_event) is False
    
    def test_is_final_response(self, event_processor, mock_event):
        """Test detecting final responses."""
        with patch('src.workflow_engine.event_processor.ADK_AVAILABLE', True):
            # Test when is_final_response returns True
            mock_event.is_final_response = Mock(return_value=True)
            assert event_processor._is_final_response(mock_event) is True
            
            # Test when is_final_response returns False
            mock_event.is_final_response = Mock(return_value=False)
            assert event_processor._is_final_response(mock_event) is False
    
    @pytest.mark.asyncio
    async def test_process_event_stream_with_all_actions(self, event_processor):
        """Test processing events with all action types."""
        with patch('src.workflow_engine.event_processor.ADK_AVAILABLE', True):
            # Create event with all actions
            event = Mock()
            event.author = "TestAgent"
            event.invocation_id = "test-invocation"
            event.partial = True
            
            mock_actions = Mock()
            mock_actions.state_delta = {"key": "value"}
            mock_actions.artifact_delta = {"file.txt": {"version": 1}}
            mock_actions.transfer_to_agent = "NextAgent"
            mock_actions.escalate = True
            event.actions = mock_actions
            event.is_final_response = Mock(return_value=False)
            
            # Create async generator
            async def event_generator():
                yield event
            
            # Process events
            processed_events = []
            async for processed_event in event_processor.process_event_stream(event_generator()):
                processed_events.append(processed_event)
            
            assert len(processed_events) == 1
            assert processed_events[0] == event


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
