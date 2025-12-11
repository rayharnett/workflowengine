"""
Tests for the WorkflowLoader class.
"""

import asyncio
import os
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError

from src.workflow_engine.workflow_loader import WorkflowLoader
from src.workflow_engine.workflow_definition import WorkflowDefinition


@pytest.fixture
def sample_workflow_doc():
    """Sample workflow document from MongoDB."""
    return {
        "_id": "507f1f77bcf86cd799439011",
        "name": "Test Workflow",
        "description": "A test workflow",
        "status": "active",
        "teamId": "507f1f77bcf86cd799439012",
        "version": 1,
        "nodes": [
            {
                "id": "node-1",
                "type": "default",
                "position": {"x": 100, "y": 100},
                "data": {
                    "label": "Email Poll",
                    "componentType": "integration-email-poll",
                    "properties": {
                        "host": "imap.gmail.com",
                        "port": 993,
                        "username": "${EMAIL_USERNAME}",
                        "password": "${EMAIL_PASSWORD}"
                    }
                }
            }
        ],
        "edges": []
    }


@pytest.fixture
def loader():
    """Create a WorkflowLoader instance."""
    return WorkflowLoader(
        mongo_uri="mongodb://localhost:27017",
        database="test_db",
        collection="workflows"
    )


class TestWorkflowLoader:
    """Test suite for WorkflowLoader."""
    
    @pytest.mark.asyncio
    async def test_connect_success(self, loader):
        """Test successful MongoDB connection."""
        mock_client = MagicMock()
        mock_client.admin.command = AsyncMock(return_value={"ok": 1})
        
        with patch('src.workflow_engine.workflow_loader.AsyncIOMotorClient', return_value=mock_client):
            await loader.connect()
            
            assert loader._client is not None
            assert loader._database is not None
            assert loader._collection is not None
    
    @pytest.mark.asyncio
    async def test_connect_retry_then_success(self, loader):
        """Test connection retry logic with eventual success."""
        mock_client = MagicMock()
        
        # First two attempts fail, third succeeds
        mock_client.admin.command = AsyncMock(
            side_effect=[
                ConnectionFailure("Connection failed"),
                ConnectionFailure("Connection failed"),
                {"ok": 1}
            ]
        )
        
        with patch('src.workflow_engine.workflow_loader.AsyncIOMotorClient', return_value=mock_client):
            await loader.connect()
            
            assert loader._client is not None
            # Should have called command 3 times
            assert mock_client.admin.command.call_count == 3
    
    @pytest.mark.asyncio
    async def test_connect_max_retries_exceeded(self, loader):
        """Test connection failure after max retries."""
        mock_client = MagicMock()
        mock_client.admin.command = AsyncMock(
            side_effect=ConnectionFailure("Connection failed")
        )
        
        with patch('src.workflow_engine.workflow_loader.AsyncIOMotorClient', return_value=mock_client):
            with pytest.raises(ConnectionFailure):
                await loader.connect()
            
            # Should have tried max_retries times
            assert mock_client.admin.command.call_count == loader.max_retries
    
    @pytest.mark.asyncio
    async def test_load_production_workflows(self, loader, sample_workflow_doc):
        """Test loading production workflows from MongoDB."""
        # Set environment variables for substitution
        os.environ["EMAIL_USERNAME"] = "test@example.com"
        os.environ["EMAIL_PASSWORD"] = "secret123"
        
        # Mock the collection with proper async iterator
        mock_collection = MagicMock()
        
        async def mock_cursor():
            for doc in [sample_workflow_doc]:
                yield doc
        
        mock_collection.find = MagicMock(return_value=mock_cursor())
        
        loader._collection = mock_collection
        
        workflows = await loader.load_production_workflows()
        
        assert len(workflows) == 1
        assert workflows[0].name == "Test Workflow"
        assert workflows[0].status == "active"
        
        # Check environment variable substitution
        node = workflows[0].nodes[0]
        assert node.properties["username"] == "test@example.com"
        assert node.properties["password"] == "secret123"
        
        # Cleanup
        del os.environ["EMAIL_USERNAME"]
        del os.environ["EMAIL_PASSWORD"]
    
    @pytest.mark.asyncio
    async def test_load_production_workflows_filters_by_status(self, loader):
        """Test that only production workflows are loaded."""
        mock_collection = MagicMock()
        
        async def mock_cursor():
            return
            yield  # Make it an async generator
        
        mock_collection.find = MagicMock(return_value=mock_cursor())
        
        loader._collection = mock_collection
        
        await loader.load_production_workflows()
        
        # Verify the query filters by status="production"
        mock_collection.find.assert_called_once_with({"status": "production"})
    
    @pytest.mark.asyncio
    async def test_load_production_workflows_skips_invalid(self, loader):
        """Test that invalid workflows are skipped with warning."""
        invalid_doc = {
            "_id": "507f1f77bcf86cd799439011",
            "name": "",  # Invalid: empty name
            "description": "Test",
            "status": "active",
            "nodes": [],
            "edges": []
        }
        
        mock_collection = MagicMock()
        
        async def mock_cursor():
            yield invalid_doc
        
        mock_collection.find = MagicMock(return_value=mock_cursor())
        
        loader._collection = mock_collection
        
        workflows = await loader.load_production_workflows()
        
        # Should skip invalid workflow
        assert len(workflows) == 0
    
    @pytest.mark.asyncio
    async def test_load_without_connection_raises_error(self, loader):
        """Test that loading without connection raises RuntimeError."""
        with pytest.raises(RuntimeError, match="Not connected to MongoDB"):
            await loader.load_production_workflows()
    
    def test_substitute_env_vars_string(self, loader):
        """Test environment variable substitution in strings."""
        os.environ["TEST_VAR"] = "test_value"
        
        result = loader._substitute_env_vars("Hello ${TEST_VAR}")
        assert result == "Hello test_value"
        
        del os.environ["TEST_VAR"]
    
    def test_substitute_env_vars_multiple(self, loader):
        """Test multiple environment variable substitutions."""
        os.environ["VAR1"] = "value1"
        os.environ["VAR2"] = "value2"
        
        result = loader._substitute_env_vars("${VAR1} and ${VAR2}")
        assert result == "value1 and value2"
        
        del os.environ["VAR1"]
        del os.environ["VAR2"]
    
    def test_substitute_env_vars_missing(self, loader):
        """Test that missing environment variables are left unchanged."""
        result = loader._substitute_env_vars("Hello ${NONEXISTENT_VAR}")
        assert result == "Hello ${NONEXISTENT_VAR}"
    
    def test_substitute_env_vars_dict(self, loader):
        """Test environment variable substitution in dictionaries."""
        os.environ["TEST_VAR"] = "test_value"
        
        data = {
            "key1": "${TEST_VAR}",
            "key2": "normal_value",
            "nested": {
                "key3": "${TEST_VAR}"
            }
        }
        
        result = loader._substitute_env_vars(data)
        
        assert result["key1"] == "test_value"
        assert result["key2"] == "normal_value"
        assert result["nested"]["key3"] == "test_value"
        
        del os.environ["TEST_VAR"]
    
    def test_substitute_env_vars_list(self, loader):
        """Test environment variable substitution in lists."""
        os.environ["TEST_VAR"] = "test_value"
        
        data = ["${TEST_VAR}", "normal", {"key": "${TEST_VAR}"}]
        
        result = loader._substitute_env_vars(data)
        
        assert result[0] == "test_value"
        assert result[1] == "normal"
        assert result[2]["key"] == "test_value"
        
        del os.environ["TEST_VAR"]
    
    @pytest.mark.asyncio
    async def test_close(self, loader):
        """Test closing the MongoDB connection."""
        mock_client = MagicMock()
        loader._client = mock_client
        
        await loader.close()
        
        mock_client.close.assert_called_once()
        assert loader._client is None
    
    @pytest.mark.asyncio
    async def test_watch_for_changes_not_implemented(self, loader):
        """Test that watch_for_changes raises NotImplementedError."""
        loader._collection = MagicMock()
        
        # watch_for_changes is an async generator, so we need to handle it properly
        with pytest.raises(NotImplementedError):
            async for _ in loader.watch_for_changes():
                pass
