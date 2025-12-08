"""
Tests for the WorkflowMemoryService class.
"""

import pytest
from unittest.mock import Mock, AsyncMock, MagicMock
from datetime import datetime, timezone

from src.workflow_engine.memory_service import WorkflowMemoryService


class TestWorkflowMemoryService:
    """Tests for WorkflowMemoryService class."""
    
    def test_memory_service_initialization_with_service(self):
        """Test memory service initialization with ADK MemoryService."""
        mock_memory_service = Mock()
        service = WorkflowMemoryService(mock_memory_service)
        
        assert service.memory_service == mock_memory_service
        assert service.is_enabled() is True
    
    def test_memory_service_initialization_without_service(self):
        """Test memory service initialization without ADK MemoryService."""
        service = WorkflowMemoryService(None)
        
        assert service.memory_service is None
        assert service.is_enabled() is False
    
    @pytest.mark.asyncio
    async def test_search_workflow_memory_disabled(self):
        """Test search returns empty list when memory is disabled."""
        service = WorkflowMemoryService(None)
        
        results = await service.search_workflow_memory(
            query="test query",
            workflow_id="workflow-1",
            user_id="user-1"
        )
        
        assert results == []
    
    @pytest.mark.asyncio
    async def test_search_workflow_memory_success(self):
        """Test successful memory search."""
        mock_memory_service = AsyncMock()
        mock_results = [
            {"content": "result 1", "score": 0.9},
            {"content": "result 2", "score": 0.8}
        ]
        mock_memory_service.search = AsyncMock(return_value=mock_results)
        
        service = WorkflowMemoryService(mock_memory_service)
        
        results = await service.search_workflow_memory(
            query="test query",
            workflow_id="workflow-1",
            user_id="user-1",
            max_results=10
        )
        
        assert results == mock_results
        mock_memory_service.search.assert_called_once()
        
        # Verify search was called with correct parameters
        call_args = mock_memory_service.search.call_args
        assert call_args.kwargs["query"] == "test query"
        assert call_args.kwargs["max_results"] == 10
        assert "workflow_id" in call_args.kwargs["context"]
        assert call_args.kwargs["context"]["workflow_id"] == "workflow-1"
        assert call_args.kwargs["context"]["user_id"] == "user-1"
    
    @pytest.mark.asyncio
    async def test_search_workflow_memory_error_handling(self):
        """Test memory search handles errors gracefully."""
        mock_memory_service = AsyncMock()
        mock_memory_service.search = AsyncMock(side_effect=Exception("Search failed"))
        
        service = WorkflowMemoryService(mock_memory_service)
        
        # Should not raise, should return empty list
        results = await service.search_workflow_memory(
            query="test query",
            workflow_id="workflow-1",
            user_id="user-1"
        )
        
        assert results == []
    
    @pytest.mark.asyncio
    async def test_store_workflow_result_disabled(self):
        """Test store does nothing when memory is disabled."""
        service = WorkflowMemoryService(None)
        
        # Should not raise
        await service.store_workflow_result(
            workflow_id="workflow-1",
            user_id="user-1",
            result={"output": "test"}
        )
    
    @pytest.mark.asyncio
    async def test_store_workflow_result_success(self):
        """Test successful workflow result storage."""
        mock_memory_service = AsyncMock()
        mock_memory_service.store = AsyncMock()
        
        service = WorkflowMemoryService(mock_memory_service)
        
        result = {"output": "test result", "status": "success"}
        metadata = {"execution_time": 1.5}
        
        await service.store_workflow_result(
            workflow_id="workflow-1",
            user_id="user-1",
            result=result,
            metadata=metadata
        )
        
        mock_memory_service.store.assert_called_once()
        
        # Verify store was called with correct structure
        call_args = mock_memory_service.store.call_args
        assert "result" in call_args.kwargs["data"]
        assert call_args.kwargs["data"]["result"] == result
        assert "context" in call_args.kwargs["data"]
        assert call_args.kwargs["data"]["context"]["workflow_id"] == "workflow-1"
        assert call_args.kwargs["data"]["context"]["user_id"] == "user-1"
        assert call_args.kwargs["data"]["context"]["metadata"] == metadata
    
    @pytest.mark.asyncio
    async def test_store_workflow_result_error_handling(self):
        """Test store handles errors gracefully."""
        mock_memory_service = AsyncMock()
        mock_memory_service.store = AsyncMock(side_effect=Exception("Store failed"))
        
        service = WorkflowMemoryService(mock_memory_service)
        
        # Should not raise
        await service.store_workflow_result(
            workflow_id="workflow-1",
            user_id="user-1",
            result={"output": "test"}
        )
    
    @pytest.mark.asyncio
    async def test_get_user_context_disabled(self):
        """Test get_user_context returns empty dict when memory is disabled."""
        service = WorkflowMemoryService(None)
        
        context = await service.get_user_context(user_id="user-1")
        
        assert context == {}
    
    @pytest.mark.asyncio
    async def test_get_user_context_success(self):
        """Test successful user context retrieval."""
        mock_memory_service = AsyncMock()
        mock_context = {"preferences": {"theme": "dark"}, "history": []}
        mock_memory_service.get_context = AsyncMock(return_value=mock_context)
        
        service = WorkflowMemoryService(mock_memory_service)
        
        context = await service.get_user_context(
            user_id="user-1",
            workflow_id="workflow-1"
        )
        
        assert context == mock_context
        mock_memory_service.get_context.assert_called_once()
        
        # Verify get_context was called with correct parameters
        call_args = mock_memory_service.get_context.call_args
        assert call_args.kwargs["user_id"] == "user-1"
        assert call_args.kwargs["context"]["user_id"] == "user-1"
        assert call_args.kwargs["context"]["scope"] == "user"
        assert call_args.kwargs["context"]["workflow_id"] == "workflow-1"
    
    @pytest.mark.asyncio
    async def test_get_user_context_error_handling(self):
        """Test get_user_context handles errors gracefully."""
        mock_memory_service = AsyncMock()
        mock_memory_service.get_context = AsyncMock(
            side_effect=Exception("Get context failed")
        )
        
        service = WorkflowMemoryService(mock_memory_service)
        
        # Should not raise, should return empty dict
        context = await service.get_user_context(user_id="user-1")
        
        assert context == {}
    
    @pytest.mark.asyncio
    async def test_clear_workflow_memory_disabled(self):
        """Test clear does nothing when memory is disabled."""
        service = WorkflowMemoryService(None)
        
        # Should not raise
        await service.clear_workflow_memory(
            workflow_id="workflow-1",
            user_id="user-1"
        )
    
    @pytest.mark.asyncio
    async def test_clear_workflow_memory_success(self):
        """Test successful workflow memory clearing."""
        mock_memory_service = AsyncMock()
        mock_memory_service.clear = AsyncMock()
        
        service = WorkflowMemoryService(mock_memory_service)
        
        await service.clear_workflow_memory(
            workflow_id="workflow-1",
            user_id="user-1"
        )
        
        mock_memory_service.clear.assert_called_once()
        
        # Verify clear was called with correct context
        call_args = mock_memory_service.clear.call_args
        assert call_args.kwargs["context"]["workflow_id"] == "workflow-1"
        assert call_args.kwargs["context"]["user_id"] == "user-1"
    
    @pytest.mark.asyncio
    async def test_clear_workflow_memory_error_handling(self):
        """Test clear handles errors gracefully."""
        mock_memory_service = AsyncMock()
        mock_memory_service.clear = AsyncMock(side_effect=Exception("Clear failed"))
        
        service = WorkflowMemoryService(mock_memory_service)
        
        # Should not raise
        await service.clear_workflow_memory(
            workflow_id="workflow-1",
            user_id="user-1"
        )
