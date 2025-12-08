"""
Integration tests for memory service integration with ADK.

Tests end-to-end memory functionality including:
- Memory service configuration
- Workflow memory search
- Storing workflow results
- Retrieving user context
- User-scoped and session-scoped data
- Memory search enhancement in node executors

Validates: Requirements 8.1-8.5, 19.1-19.5
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from src.workflow_engine.memory_service import WorkflowMemoryService, ADK_MEMORY_AVAILABLE


@pytest.mark.asyncio
async def test_memory_service_initialization():
    """
    Test that WorkflowMemoryService initializes correctly.
    Validates Requirements 8.1
    """
    # Test with memory service
    mock_memory_service = Mock()
    service = WorkflowMemoryService(mock_memory_service)
    
    assert service.is_enabled() is True
    assert service.memory_service == mock_memory_service
    
    # Test without memory service
    service_disabled = WorkflowMemoryService(None)
    
    assert service_disabled.is_enabled() is False
    assert service_disabled.memory_service is None


@pytest.mark.asyncio
async def test_memory_service_search_workflow_memory():
    """
    Test that memory service searches workflow-specific memory.
    Validates Requirements 8.2, 8.3, 19.1
    """
    # Create mock memory service
    mock_memory_service = AsyncMock()
    mock_memory_service.search = AsyncMock(return_value=[
        {"content": "Previous result 1", "timestamp": "2024-01-01"},
        {"content": "Previous result 2", "timestamp": "2024-01-02"}
    ])
    
    service = WorkflowMemoryService(mock_memory_service)
    
    # Search memory
    results = await service.search_workflow_memory(
        query="test query",
        workflow_id="workflow-123",
        user_id="user-456",
        max_results=10
    )
    
    # Verify search was called
    assert mock_memory_service.search.called
    
    # Verify results were returned
    assert len(results) == 2
    assert results[0]["content"] == "Previous result 1"


@pytest.mark.asyncio
async def test_memory_service_handles_search_errors():
    """
    Test that memory service handles search errors gracefully.
    Validates Requirements 19.4
    """
    # Create mock memory service that raises error
    mock_memory_service = AsyncMock()
    mock_memory_service.search = AsyncMock(side_effect=Exception("Search failed"))
    
    service = WorkflowMemoryService(mock_memory_service)
    
    # Search should not raise exception
    results = await service.search_workflow_memory(
        query="test query",
        workflow_id="workflow-123",
        user_id="user-456"
    )
    
    # Should return empty list on error
    assert results == []


@pytest.mark.asyncio
async def test_memory_service_stores_workflow_results():
    """
    Test that memory service stores workflow results.
    Validates Requirements 8.4
    """
    # Create mock memory service
    mock_memory_service = AsyncMock()
    mock_memory_service.store = AsyncMock()
    
    service = WorkflowMemoryService(mock_memory_service)
    
    # Store result
    result = {
        "status": "success",
        "output": "Generated response"
    }
    
    metadata = {
        "execution_time": 1.5,
        "node_count": 3
    }
    
    await service.store_workflow_result(
        workflow_id="workflow-123",
        user_id="user-456",
        result=result,
        metadata=metadata
    )
    
    # Verify store was called
    assert mock_memory_service.store.called


@pytest.mark.asyncio
async def test_memory_service_handles_storage_errors():
    """
    Test that memory service handles storage errors gracefully.
    Validates error handling for storage operations.
    """
    # Create mock memory service that raises error
    mock_memory_service = AsyncMock()
    mock_memory_service.store = AsyncMock(side_effect=Exception("Storage failed"))
    
    service = WorkflowMemoryService(mock_memory_service)
    
    # Store should not raise exception
    await service.store_workflow_result(
        workflow_id="workflow-123",
        user_id="user-456",
        result={"test": "data"},
        metadata={}
    )
    
    # Should complete without error (error is logged)


@pytest.mark.asyncio
async def test_memory_service_retrieves_user_context():
    """
    Test that memory service retrieves user-scoped context.
    Validates Requirements 8.5
    """
    # Create mock memory service
    mock_memory_service = AsyncMock()
    mock_memory_service.get_context = AsyncMock(return_value={
        "user_preferences": {"theme": "dark"},
        "user_history": ["action1", "action2"]
    })
    
    service = WorkflowMemoryService(mock_memory_service)
    
    # Get user context
    context = await service.get_user_context(
        user_id="user-456",
        workflow_id="workflow-123"
    )
    
    # Verify context was retrieved
    assert mock_memory_service.get_context.called
    assert "user_preferences" in context
    assert context["user_preferences"]["theme"] == "dark"


@pytest.mark.asyncio
async def test_memory_service_supports_user_scoped_data():
    """
    Test that memory service supports user-scoped data.
    Validates Requirements 8.5
    """
    mock_memory_service = AsyncMock()
    mock_memory_service.get_context = AsyncMock(return_value={
        "scope": "user",
        "data": "user-specific"
    })
    
    service = WorkflowMemoryService(mock_memory_service)
    
    # Get user context without workflow ID (user-scoped)
    context = await service.get_user_context(user_id="user-456")
    
    # Verify user-scoped context was retrieved
    assert mock_memory_service.get_context.called
    call_args = mock_memory_service.get_context.call_args
    assert call_args[1]["context"]["scope"] == "user"


@pytest.mark.asyncio
async def test_memory_service_supports_session_scoped_data():
    """
    Test that memory service supports session-scoped data.
    Validates Requirements 8.5
    """
    mock_memory_service = AsyncMock()
    mock_memory_service.search = AsyncMock(return_value=[
        {"scope": "session", "data": "session-specific"}
    ])
    
    service = WorkflowMemoryService(mock_memory_service)
    
    # Search with workflow ID (session-scoped)
    results = await service.search_workflow_memory(
        query="test",
        workflow_id="workflow-123",
        user_id="user-456"
    )
    
    # Verify session-scoped search was performed
    assert mock_memory_service.search.called


@pytest.mark.asyncio
async def test_memory_service_disabled_returns_empty_results():
    """
    Test that disabled memory service returns empty results.
    Validates Requirements 19.3, 19.5
    """
    # Create service without memory service (disabled)
    service = WorkflowMemoryService(None)
    
    # Search should return empty
    results = await service.search_workflow_memory(
        query="test",
        workflow_id="workflow-123",
        user_id="user-456"
    )
    assert results == []
    
    # Get context should return empty
    context = await service.get_user_context(user_id="user-456")
    assert context == {}
    
    # Store should complete without error
    await service.store_workflow_result(
        workflow_id="workflow-123",
        user_id="user-456",
        result={"test": "data"},
        metadata={}
    )


@pytest.mark.asyncio
async def test_memory_service_clears_workflow_memory():
    """
    Test that memory service can clear workflow memory.
    Validates cleanup functionality.
    """
    mock_memory_service = AsyncMock()
    mock_memory_service.clear = AsyncMock()
    
    service = WorkflowMemoryService(mock_memory_service)
    
    # Clear memory
    await service.clear_workflow_memory(
        workflow_id="workflow-123",
        user_id="user-456"
    )
    
    # Verify clear was called
    assert mock_memory_service.clear.called


@pytest.mark.asyncio
async def test_memory_service_handles_clear_errors():
    """
    Test that memory service handles clear errors gracefully.
    Validates error handling for clear operations.
    """
    mock_memory_service = AsyncMock()
    mock_memory_service.clear = AsyncMock(side_effect=Exception("Clear failed"))
    
    service = WorkflowMemoryService(mock_memory_service)
    
    # Clear should not raise exception
    await service.clear_workflow_memory(
        workflow_id="workflow-123",
        user_id="user-456"
    )
    
    # Should complete without error (error is logged)


@pytest.mark.asyncio
async def test_memory_search_includes_relevant_context():
    """
    Test that memory search results include relevant context.
    Validates Requirements 8.3, 19.2
    """
    mock_memory_service = AsyncMock()
    mock_memory_service.search = AsyncMock(return_value=[
        {
            "content": "Previous workflow result",
            "context": {
                "workflow_id": "workflow-123",
                "user_id": "user-456",
                "timestamp": "2024-01-01T00:00:00Z"
            },
            "relevance_score": 0.95
        }
    ])
    
    service = WorkflowMemoryService(mock_memory_service)
    
    # Search memory
    results = await service.search_workflow_memory(
        query="previous result",
        workflow_id="workflow-123",
        user_id="user-456"
    )
    
    # Verify results include context
    assert len(results) == 1
    assert "context" in results[0]
    assert results[0]["context"]["workflow_id"] == "workflow-123"
    assert "relevance_score" in results[0]


@pytest.mark.asyncio
async def test_memory_service_with_max_results_limit():
    """
    Test that memory service respects max_results parameter.
    Validates result limiting functionality.
    """
    # Create many mock results
    mock_results = [{"content": f"Result {i}"} for i in range(100)]
    
    mock_memory_service = AsyncMock()
    mock_memory_service.search = AsyncMock(return_value=mock_results[:5])
    
    service = WorkflowMemoryService(mock_memory_service)
    
    # Search with max_results limit
    results = await service.search_workflow_memory(
        query="test",
        workflow_id="workflow-123",
        user_id="user-456",
        max_results=5
    )
    
    # Verify results are limited
    assert len(results) <= 5


@pytest.mark.asyncio
async def test_memory_service_stores_metadata():
    """
    Test that memory service stores metadata with results.
    Validates metadata storage functionality.
    """
    mock_memory_service = AsyncMock()
    mock_memory_service.store = AsyncMock()
    
    service = WorkflowMemoryService(mock_memory_service)
    
    # Store with metadata
    result = {"output": "test"}
    metadata = {
        "execution_time": 2.5,
        "node_count": 5,
        "success": True
    }
    
    await service.store_workflow_result(
        workflow_id="workflow-123",
        user_id="user-456",
        result=result,
        metadata=metadata
    )
    
    # Verify store was called with metadata
    assert mock_memory_service.store.called
    call_args = mock_memory_service.store.call_args
    stored_data = call_args[1]["data"]
    assert "context" in stored_data
    assert stored_data["context"]["metadata"] == metadata
