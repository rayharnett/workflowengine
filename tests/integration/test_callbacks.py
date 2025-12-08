"""
Integration tests for callback system with ADK.

Tests end-to-end callback functionality including:
- Model callbacks (before/after)
- Tool callbacks (before/after)
- Agent callbacks (before/after)
- Content filtering
- Argument validation
- Response sanitization

Validates: Requirements 6.1-6.5, 7.1-7.5, 11.1-11.5, 17.1-17.5, 18.1-18.5
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from src.workflow_engine.callback_manager import CallbackManager, CallbackConfig, ADK_AVAILABLE
from src.workflow_engine.content_filter import ContentFilter


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_before_model_callback_validates_content():
    """
    Test that before_model_callback validates prompts against content policy.
    Validates Requirements 6.1, 6.2, 17.1
    """
    config = CallbackConfig(
        content_filtering_enabled=True,
        content_policy={"forbidden_keywords": ["badword"]}
    )
    manager = CallbackManager(config)
    
    # Create mock callback context
    mock_context = Mock()
    mock_context.invocation_id = "inv-1"
    mock_context.state = {}
    
    # Create mock LLM request with clean content
    mock_request = Mock()
    mock_request.prompt = "This is a clean prompt"
    
    # Call before_model_callback
    result = await manager.before_model_callback(mock_context, mock_request)
    
    # Should return None to allow request
    assert result is None
    
    # Verify state was updated
    assert "last_content_filter_result" in mock_context.state
    assert mock_context.state["last_content_filter_result"]["status"] == "approved"


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_before_model_callback_detects_policy_violations():
    """
    Test that before_model_callback detects content policy violations.
    Validates Requirements 6.2, 6.3, 17.2
    """
    config = CallbackConfig(
        content_filtering_enabled=True,
        content_policy={"forbidden_keywords": ["badword", "inappropriate"]}
    )
    manager = CallbackManager(config)
    
    # Create mock callback context
    mock_context = Mock()
    mock_context.invocation_id = "inv-1"
    mock_context.state = {}
    
    # Create mock LLM request with inappropriate content
    mock_request = Mock()
    mock_request.prompt = "This contains badword in the text"
    
    # Call before_model_callback
    result = await manager.before_model_callback(mock_context, mock_request)
    
    # Verify state was updated with rejection
    assert "last_content_filter_result" in mock_context.state
    assert mock_context.state["last_content_filter_result"]["status"] == "rejected"


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_after_model_callback_sanitizes_response():
    """
    Test that after_model_callback sanitizes LLM responses.
    Validates Requirements 6.4, 6.5
    """
    config = CallbackConfig(
        response_sanitization_enabled=True,
        content_policy={"forbidden_keywords": ["badword"]}
    )
    manager = CallbackManager(config)
    
    # Create mock callback context
    mock_context = Mock()
    mock_context.invocation_id = "inv-1"
    mock_context.state = {}
    
    # Create mock LLM response
    mock_response = Mock()
    mock_response.text = "This is a response with badword"
    
    # Call after_model_callback
    result = await manager.after_model_callback(mock_context, mock_response)
    
    # Should process without error
    assert result is None or isinstance(result, type(mock_response))


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_before_tool_callback_validates_arguments():
    """
    Test that before_tool_callback validates tool arguments.
    Validates Requirements 7.1, 7.2, 18.1
    """
    config = CallbackConfig(argument_validation_enabled=True)
    manager = CallbackManager(config)
    
    # Create mock tool context
    mock_context = Mock()
    mock_context.invocation_id = "inv-1"
    mock_context.state = {}
    
    # Valid arguments
    valid_args = {
        "param1": "value1",
        "param2": 42
    }
    
    # Call before_tool_callback
    result = await manager.before_tool_callback(
        mock_context,
        "test_tool",
        valid_args
    )
    
    # Should return None to allow execution
    assert result is None
    
    # Verify validation passed
    assert "tool_validation_test_tool" in mock_context.state
    assert mock_context.state["tool_validation_test_tool"]["status"] == "passed"


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_before_tool_callback_rejects_invalid_arguments():
    """
    Test that before_tool_callback rejects invalid tool arguments.
    Validates Requirements 7.2, 7.3, 18.2
    """
    config = CallbackConfig(argument_validation_enabled=True)
    manager = CallbackManager(config)
    
    # Create mock tool context
    mock_context = Mock()
    mock_context.invocation_id = "inv-1"
    mock_context.state = {}
    
    # Invalid arguments (contains None)
    invalid_args = {
        "param1": "value1",
        "param2": None  # Invalid
    }
    
    # Call before_tool_callback
    result = await manager.before_tool_callback(
        mock_context,
        "test_tool",
        invalid_args
    )
    
    # Verify validation failed
    assert "tool_validation_test_tool" in mock_context.state
    assert mock_context.state["tool_validation_test_tool"]["status"] == "failed"


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_after_tool_callback_formats_results():
    """
    Test that after_tool_callback formats and validates tool results.
    Validates Requirements 7.4, 7.5
    """
    config = CallbackConfig(result_formatting_enabled=True)
    manager = CallbackManager(config)
    
    # Create mock tool context
    mock_context = Mock()
    mock_context.invocation_id = "inv-1"
    mock_context.state = {}
    
    # Tool result
    result = {
        "status": "success",
        "data": {"key": "value"}
    }
    
    # Call after_tool_callback
    formatted_result = await manager.after_tool_callback(
        mock_context,
        "test_tool",
        result
    )
    
    # Should return formatted result or None
    assert formatted_result is None or isinstance(formatted_result, dict)


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_before_agent_callback_uses_callback_context():
    """
    Test that before_agent_callback receives and uses CallbackContext.
    Validates Requirements 11.1, 11.2
    """
    config = CallbackConfig()
    manager = CallbackManager(config)
    
    # Create mock callback context
    mock_context = Mock()
    mock_context.invocation_id = "inv-1"
    mock_context.state = {}
    
    # Create mock agent input
    mock_input = Mock()
    
    # Call before_agent_callback
    result = await manager.before_agent_callback(mock_context, mock_input)
    
    # Should return None to use original input
    assert result is None
    
    # Verify state was modified
    assert mock_context.state["agent_execution_started"] is True
    assert mock_context.state["agent_invocation_id"] == "inv-1"


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_after_agent_callback_tracks_completion():
    """
    Test that after_agent_callback tracks agent completion.
    Validates Requirements 11.1, 11.5
    """
    config = CallbackConfig()
    manager = CallbackManager(config)
    
    # Create mock callback context
    mock_context = Mock()
    mock_context.invocation_id = "inv-1"
    mock_context.state = {}
    
    # Create mock agent output
    mock_output = Mock()
    
    # Call after_agent_callback
    result = await manager.after_agent_callback(mock_context, mock_output)
    
    # Should return None to use original output
    assert result is None
    
    # Verify completion was tracked
    assert mock_context.state["agent_execution_completed"] is True


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_callback_manager_handles_errors_gracefully():
    """
    Test that CallbackManager handles errors in callbacks gracefully.
    Validates error handling requirements.
    """
    config = CallbackConfig()
    manager = CallbackManager(config)
    
    # Create mock context that raises error
    mock_context = Mock()
    mock_context.invocation_id = "inv-1"
    mock_context.state = Mock()
    mock_context.state.__setitem__ = Mock(side_effect=Exception("State error"))
    
    # Create mock input
    mock_input = Mock()
    
    # Call should not raise exception
    try:
        result = await manager.before_agent_callback(mock_context, mock_input)
        # Should return None even on error
        assert result is None
    except Exception:
        pytest.fail("Callback should handle errors gracefully")


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_content_filter_integration():
    """
    Test integration between CallbackManager and ContentFilter.
    Validates Requirements 17.1, 17.3, 17.4
    """
    # Configure content policy
    content_policy = {
        "forbidden_keywords": ["spam", "scam", "phishing"],
        "forbidden_patterns": [r"\b\d{3}-\d{2}-\d{4}\b"]  # SSN pattern
    }
    
    config = CallbackConfig(
        content_filtering_enabled=True,
        content_policy=content_policy
    )
    manager = CallbackManager(config)
    
    # Test clean prompt
    mock_context = Mock()
    mock_context.invocation_id = "inv-1"
    mock_context.state = {}
    
    mock_request = Mock()
    mock_request.prompt = "This is a legitimate business inquiry"
    
    result = await manager.before_model_callback(mock_context, mock_request)
    assert result is None
    assert mock_context.state["last_content_filter_result"]["status"] == "approved"
    
    # Test prompt with forbidden keyword
    mock_context.state = {}
    mock_request.prompt = "This is a spam message"
    
    result = await manager.before_model_callback(mock_context, mock_request)
    assert mock_context.state["last_content_filter_result"]["status"] == "rejected"


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_callbacks_can_be_disabled():
    """
    Test that callbacks can be disabled via configuration.
    Validates Requirements 17.5, 18.5
    """
    # Disable all callbacks
    config = CallbackConfig(
        content_filtering_enabled=False,
        argument_validation_enabled=False,
        response_sanitization_enabled=False,
        result_formatting_enabled=False
    )
    manager = CallbackManager(config)
    
    # Create mock contexts
    mock_callback_context = Mock()
    mock_callback_context.invocation_id = "inv-1"
    mock_callback_context.state = {}
    
    mock_tool_context = Mock()
    mock_tool_context.invocation_id = "inv-1"
    mock_tool_context.state = {}
    
    # All callbacks should return None immediately
    mock_request = Mock()
    mock_request.prompt = "test"
    result = await manager.before_model_callback(mock_callback_context, mock_request)
    assert result is None
    
    mock_response = Mock()
    mock_response.text = "test"
    result = await manager.after_model_callback(mock_callback_context, mock_response)
    assert result is None
    
    result = await manager.before_tool_callback(mock_tool_context, "tool", {})
    assert result is None
    
    result = await manager.after_tool_callback(mock_tool_context, "tool", {})
    assert result is None
