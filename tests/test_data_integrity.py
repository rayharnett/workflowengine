"""
Tests for data integrity verification module.

This module tests the DataIntegrityChecker class and its integration
with workflow node executors to ensure data integrity is maintained
throughout workflow execution.
"""

import pytest
import json
from datetime import datetime, timezone
from unittest.mock import Mock, AsyncMock

from src.workflow_engine.data_integrity import DataIntegrityChecker, DataIntegrityCheckpoint
from src.workflow_engine.node_executors import BaseNodeExecutor


class TestDataIntegrityChecker:
    """Test cases for DataIntegrityChecker class."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.workflow_id = "test-workflow-123"
        self.workflow_name = "Test Workflow"
        self.checker = DataIntegrityChecker(self.workflow_id, self.workflow_name)
    
    def test_initialization(self):
        """Test DataIntegrityChecker initialization."""
        assert self.checker.workflow_id == self.workflow_id
        assert self.checker.workflow_name == self.workflow_name
        assert len(self.checker.checkpoints) == 0
        assert len(self.checker.data_flow_history) == 0
    
    def test_compute_checksum_bytes(self):
        """Test checksum computation for bytes data."""
        data = b"test data content"
        checksum1 = self.checker._compute_checksum(data)
        checksum2 = self.checker._compute_checksum(data)
        
        # Same data should produce same checksum
        assert checksum1 == checksum2
        assert len(checksum1) == 64  # SHA256 hex length
        
        # Different data should produce different checksum
        different_data = b"different content"
        checksum3 = self.checker._compute_checksum(different_data)
        assert checksum1 != checksum3
    
    def test_compute_checksum_string(self):
        """Test checksum computation for string data."""
        data = "test string content"
        checksum1 = self.checker._compute_checksum(data)
        checksum2 = self.checker._compute_checksum(data)
        
        assert checksum1 == checksum2
        assert len(checksum1) == 64
    
    def test_compute_checksum_dict(self):
        """Test checksum computation for dictionary data."""
        data = {"key1": "value1", "key2": 42, "key3": [1, 2, 3]}
        checksum1 = self.checker._compute_checksum(data)
        checksum2 = self.checker._compute_checksum(data)
        
        assert checksum1 == checksum2
        
        # Order shouldn't matter due to sort_keys=True
        reordered_data = {"key3": [1, 2, 3], "key1": "value1", "key2": 42}
        checksum3 = self.checker._compute_checksum(reordered_data)
        assert checksum1 == checksum3
    
    def test_compute_checksum_none(self):
        """Test checksum computation for None data."""
        checksum = self.checker._compute_checksum(None)
        assert len(checksum) == 64
        assert checksum == self.checker._compute_checksum(None)
    
    def test_get_data_type(self):
        """Test data type identification."""
        assert self.checker._get_data_type(None) == "null"
        assert self.checker._get_data_type("test") == "str"
        assert self.checker._get_data_type(42) == "int"
        assert self.checker._get_data_type(3.14) == "float"
        assert self.checker._get_data_type(True) == "bool"
        assert self.checker._get_data_type(b"bytes") == "bytes[5]"
        assert self.checker._get_data_type([1, 2, 3]) == "list[int]"
        assert self.checker._get_data_type([]) == "list[empty]"
        assert self.checker._get_data_type({"key": "value"}) == "dict[str:str]"
        assert self.checker._get_data_type({}) == "dict[empty]"
    
    def test_get_data_size(self):
        """Test data size calculation."""
        assert self.checker._get_data_size(None) == 0
        assert self.checker._get_data_size("test") == 4
        assert self.checker._get_data_size(b"bytes") == 5
        assert self.checker._get_data_size([1, 2, 3]) > 0
        assert self.checker._get_data_size({"key": "value"}) > 0
    
    def test_validate_data_integrity(self):
        """Test data integrity validation."""
        # Valid data should pass
        assert self.checker._validate_data_integrity("valid string", "test_key") == True
        assert self.checker._validate_data_integrity([1, 2, 3], "test_key") == True
        assert self.checker._validate_data_integrity({"key": "value"}, "test_key") == True
        assert self.checker._validate_data_integrity(None, "test_key") == True
        
        # Empty bytes should fail
        assert self.checker._validate_data_integrity(b"", "test_key") == False
        
        # Valid bytes should pass
        assert self.checker._validate_data_integrity(b"content", "test_key") == True
    
    def test_create_input_checkpoint(self):
        """Test input checkpoint creation."""
        inputs = {
            "text_data": "test content",
            "numeric_data": 42,
            "binary_data": b"binary content"
        }
        properties = {"prop1": "value1"}
        
        checkpoint = self.checker.create_input_checkpoint(
            node_id="test-node-1",
            inputs=inputs,
            properties=properties
        )
        
        assert checkpoint.node_id == "test-node-1"
        assert checkpoint.checkpoint_type == "input"
        assert len(checkpoint.data_checksums) == 3
        assert len(checkpoint.data_types) == 3
        assert len(checkpoint.data_sizes) == 3
        assert len(checkpoint.validation_results) == 3
        
        # All data should be valid
        assert all(checkpoint.validation_results.values())
        
        # Checkpoint should be stored
        assert len(self.checker.checkpoints) == 1
    
    def test_create_output_checkpoint(self):
        """Test output checkpoint creation."""
        outputs = {
            "result_data": "processed content",
            "metadata": {"status": "success"}
        }
        
        checkpoint = self.checker.create_output_checkpoint(
            node_id="test-node-1",
            outputs=outputs
        )
        
        assert checkpoint.node_id == "test-node-1"
        assert checkpoint.checkpoint_type == "output"
        assert len(checkpoint.data_checksums) == 2
        
        # Checkpoint should be stored
        assert len(self.checker.checkpoints) == 1
    
    def test_verify_data_transition_success(self):
        """Test successful data transition verification."""
        source_data = "test content"
        target_data = "test content"  # Same data
        
        result = self.checker.verify_data_transition(
            source_node_id="node-1",
            target_node_id="node-2",
            data_key="test_data",
            source_data=source_data,
            target_data=target_data
        )
        
        assert result == True
        assert len(self.checker.data_flow_history) == 1
        
        history_entry = self.checker.data_flow_history[0]
        assert history_entry["source_node"] == "node-1"
        assert history_entry["target_node"] == "node-2"
        assert history_entry["data_key"] == "test_data"
        assert history_entry["integrity_maintained"] == True
    
    def test_verify_data_transition_failure(self):
        """Test failed data transition verification."""
        source_data = "original content"
        target_data = "modified content"  # Different data
        
        result = self.checker.verify_data_transition(
            source_node_id="node-1",
            target_node_id="node-2",
            data_key="test_data",
            source_data=source_data,
            target_data=target_data
        )
        
        assert result == False
        assert len(self.checker.data_flow_history) == 1
        
        history_entry = self.checker.data_flow_history[0]
        assert history_entry["integrity_maintained"] == False
    
    def test_get_integrity_report(self):
        """Test integrity report generation."""
        # Create some checkpoints and transitions
        inputs = {"data": "test"}
        outputs = {"result": "processed"}
        
        self.checker.create_input_checkpoint("node-1", inputs, {})
        self.checker.create_output_checkpoint("node-1", outputs)
        
        self.checker.verify_data_transition(
            "node-1", "node-2", "data", "test", "test"
        )
        
        report = self.checker.get_integrity_report()
        
        assert report["workflow_id"] == self.workflow_id
        assert report["workflow_name"] == self.workflow_name
        assert report["checkpoints"]["total"] == 2
        assert report["checkpoints"]["by_type"]["input"] == 1
        assert report["checkpoints"]["by_type"]["output"] == 1
        assert report["transitions"]["total"] == 1
        assert report["transitions"]["successful"] == 1
        assert report["transitions"]["failed"] == 0
        assert report["transitions"]["success_rate"] == 1.0
    
    def test_clear_history(self):
        """Test history clearing."""
        # Create some data
        self.checker.create_input_checkpoint("node-1", {"data": "test"}, {})
        self.checker.verify_data_transition("node-1", "node-2", "data", "test", "test")
        
        assert len(self.checker.checkpoints) > 0
        assert len(self.checker.data_flow_history) > 0
        
        self.checker.clear_history()
        
        assert len(self.checker.checkpoints) == 0
        assert len(self.checker.data_flow_history) == 0


class MockNodeExecutor(BaseNodeExecutor):
    """Mock node executor for testing."""
    
    async def execute(self, tool_context, inputs, properties):
        """Mock execute method."""
        return {"result": "mock_output"}


class TestNodeExecutorIntegration:
    """Test integration of data integrity checking with node executors."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.workflow_id = "test-workflow"
        self.workflow_name = "Test Workflow"
        self.checker = DataIntegrityChecker(self.workflow_id, self.workflow_name)
        
        # Create a mock node executor
        self.executor = MockNodeExecutor("test-node", "test-component")
        self.executor.set_data_integrity_checker(self.checker)
    
    def test_set_data_integrity_checker(self):
        """Test setting data integrity checker on node executor."""
        executor = MockNodeExecutor("test-node", "test-component")
        assert executor.data_integrity_checker is None
        
        executor.set_data_integrity_checker(self.checker)
        assert executor.data_integrity_checker is self.checker
        
        executor.set_data_integrity_checker(None)
        assert executor.data_integrity_checker is None
    
    def test_verify_input_integrity(self):
        """Test input integrity verification in node executor."""
        inputs = {"test_data": "content"}
        properties = {"prop": "value"}
        
        # Should not raise exception
        self.executor._verify_input_integrity(inputs, properties)
        
        # Should create checkpoint
        assert len(self.checker.checkpoints) == 1
        checkpoint = self.checker.checkpoints[0]
        assert checkpoint.checkpoint_type == "input"
        assert checkpoint.node_id == "test-node"
    
    def test_verify_output_integrity(self):
        """Test output integrity verification in node executor."""
        outputs = {"result": "processed"}
        metadata = {"execution_time": 1.5}
        
        # Should not raise exception
        self.executor._verify_output_integrity(outputs, metadata)
        
        # Should create checkpoint
        assert len(self.checker.checkpoints) == 1
        checkpoint = self.checker.checkpoints[0]
        assert checkpoint.checkpoint_type == "output"
        assert checkpoint.node_id == "test-node"
    
    def test_verify_data_transition(self):
        """Test data transition verification in node executor."""
        source_data = "original"
        received_data = "original"
        
        result = self.executor._verify_data_transition(
            "source-node", "test_key", source_data, received_data
        )
        
        assert result == True
        assert len(self.checker.data_flow_history) == 1
    
    def test_integrity_checking_disabled(self):
        """Test behavior when integrity checking is disabled."""
        executor = MockNodeExecutor("test-node", "test-component")
        # No integrity checker set
        
        # Should not raise exceptions
        executor._verify_input_integrity({"data": "test"}, {})
        executor._verify_output_integrity({"result": "test"})
        
        # Should return True for transitions (assume integrity)
        result = executor._verify_data_transition(
            "source", "key", "data1", "data2"
        )
        assert result == True


class TestDataIntegrityCheckpoint:
    """Test cases for DataIntegrityCheckpoint dataclass."""
    
    def test_checkpoint_creation(self):
        """Test checkpoint creation and serialization."""
        timestamp = datetime.now(timezone.utc)
        
        checkpoint = DataIntegrityCheckpoint(
            node_id="test-node",
            checkpoint_type="input",
            timestamp=timestamp,
            data_checksums={"key1": "checksum1"},
            data_types={"key1": "str"},
            data_sizes={"key1": 10},
            validation_results={"key1": True},
            metadata={"test": "value"}
        )
        
        assert checkpoint.node_id == "test-node"
        assert checkpoint.checkpoint_type == "input"
        assert checkpoint.timestamp == timestamp
        
        # Test serialization
        checkpoint_dict = checkpoint.to_dict()
        assert checkpoint_dict["node_id"] == "test-node"
        assert checkpoint_dict["checkpoint_type"] == "input"
        assert isinstance(checkpoint_dict["timestamp"], str)
        assert checkpoint_dict["data_checksums"] == {"key1": "checksum1"}


if __name__ == "__main__":
    pytest.main([__file__])