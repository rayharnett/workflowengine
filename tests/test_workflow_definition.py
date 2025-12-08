"""
Tests for workflow definition data models.
"""

import pytest
import json
from src.workflow_engine.workflow_definition import (
    NodeDefinition,
    EdgeDefinition,
    WorkflowDefinition,
    WorkflowConfiguration
)


class TestNodeDefinition:
    """Tests for NodeDefinition class."""
    
    def test_from_dict_mongodb_format(self):
        """Test parsing node from MongoDB format."""
        data = {
            "id": "node-1",
            "type": "default",
            "position": {"x": 100, "y": 200},
            "data": {
                "label": "Test Node",
                "componentType": "llm-prompt",
                "properties": {
                    "prompt": "Hello",
                    "temperature": 0.7
                }
            }
        }
        
        node = NodeDefinition.from_dict(data)
        
        assert node.id == "node-1"
        assert node.type == "default"
        assert node.component_type == "llm-prompt"
        assert node.label == "Test Node"
        assert node.properties["prompt"] == "Hello"
        assert node.position == {"x": 100, "y": 200}
    
    def test_from_dict_direct_format(self):
        """Test parsing node from direct format."""
        data = {
            "id": "node-2",
            "type": "custom",
            "component_type": "data-transform",
            "properties": {"expression": "x + 1"},
            "position": {"x": 50, "y": 75}
        }
        
        node = NodeDefinition.from_dict(data)
        
        assert node.id == "node-2"
        assert node.type == "custom"
        assert node.component_type == "data-transform"
        assert node.properties["expression"] == "x + 1"
    
    def test_to_dict(self):
        """Test converting node to dictionary."""
        node = NodeDefinition(
            id="node-3",
            type="default",
            component_type="integration-email-poll",
            properties={"host": "imap.gmail.com"},
            position={"x": 0, "y": 0},
            label="Email Poller"
        )
        
        result = node.to_dict()
        
        assert result["id"] == "node-3"
        assert result["component_type"] == "integration-email-poll"
        assert result["label"] == "Email Poller"
    
    def test_validate_success(self):
        """Test validation passes for valid node."""
        node = NodeDefinition(
            id="node-4",
            type="default",
            component_type="llm-prompt",
            properties={},
            position={"x": 0, "y": 0}
        )
        
        node.validate()  # Should not raise
    
    def test_validate_missing_id(self):
        """Test validation fails for missing ID."""
        node = NodeDefinition(
            id="",
            type="default",
            component_type="llm-prompt",
            properties={},
            position={"x": 0, "y": 0}
        )
        
        with pytest.raises(ValueError, match="Node ID is required"):
            node.validate()
    
    def test_validate_missing_component_type(self):
        """Test validation fails for missing component_type."""
        node = NodeDefinition(
            id="node-5",
            type="default",
            component_type="",
            properties={},
            position={"x": 0, "y": 0}
        )
        
        with pytest.raises(ValueError, match="Node component_type is required"):
            node.validate()


class TestEdgeDefinition:
    """Tests for EdgeDefinition class."""
    
    def test_from_dict(self):
        """Test parsing edge from dictionary."""
        data = {
            "id": "edge-1",
            "source": "node-1",
            "sourceHandle": "output",
            "target": "node-2",
            "targetHandle": "input"
        }
        
        edge = EdgeDefinition.from_dict(data)
        
        assert edge.id == "edge-1"
        assert edge.source == "node-1"
        assert edge.source_handle == "output"
        assert edge.target == "node-2"
        assert edge.target_handle == "input"
    
    def test_to_dict(self):
        """Test converting edge to dictionary."""
        edge = EdgeDefinition(
            id="edge-2",
            source="node-a",
            source_handle="out",
            target="node-b",
            target_handle="in"
        )
        
        result = edge.to_dict()
        
        assert result["id"] == "edge-2"
        assert result["source"] == "node-a"
        assert result["sourceHandle"] == "out"
    
    def test_validate_success(self):
        """Test validation passes for valid edge."""
        edge = EdgeDefinition(
            id="edge-3",
            source="node-1",
            source_handle="output",
            target="node-2",
            target_handle="input"
        )
        
        edge.validate()  # Should not raise
    
    def test_validate_missing_source(self):
        """Test validation fails for missing source."""
        edge = EdgeDefinition(
            id="edge-4",
            source="",
            source_handle="output",
            target="node-2",
            target_handle="input"
        )
        
        with pytest.raises(ValueError, match="Edge source is required"):
            edge.validate()


class TestWorkflowDefinition:
    """Tests for WorkflowDefinition class."""
    
    def test_from_dict_complete(self):
        """Test parsing complete workflow from dictionary."""
        data = {
            "_id": "workflow-123",
            "name": "Test Workflow",
            "description": "A test workflow",
            "status": "active",
            "teamId": "team-456",
            "version": 1,
            "nodes": [
                {
                    "id": "node-1",
                    "type": "default",
                    "position": {"x": 0, "y": 0},
                    "data": {
                        "componentType": "llm-prompt",
                        "properties": {}
                    }
                }
            ],
            "edges": [
                {
                    "id": "edge-1",
                    "source": "node-1",
                    "sourceHandle": "output",
                    "target": "node-2",
                    "targetHandle": "input"
                }
            ]
        }
        
        workflow = WorkflowDefinition.from_dict(data)
        
        assert workflow.id == "workflow-123"
        assert workflow.name == "Test Workflow"
        assert workflow.status == "active"
        assert len(workflow.nodes) == 1
        assert len(workflow.edges) == 1
        assert workflow.team_id == "team-456"
    
    def test_to_dict(self):
        """Test converting workflow to dictionary."""
        node = NodeDefinition(
            id="node-1",
            type="default",
            component_type="llm-prompt",
            properties={},
            position={"x": 0, "y": 0}
        )
        
        edge = EdgeDefinition(
            id="edge-1",
            source="node-1",
            source_handle="output",
            target="node-2",
            target_handle="input"
        )
        
        workflow = WorkflowDefinition(
            id="wf-1",
            name="Test",
            description="Test workflow",
            status="active",
            nodes=[node],
            edges=[edge],
            team_id="team-1",
            version=1
        )
        
        result = workflow.to_dict()
        
        assert result["id"] == "wf-1"
        assert result["name"] == "Test"
        assert len(result["nodes"]) == 1
        assert len(result["edges"]) == 1
    
    def test_to_json_and_from_json(self):
        """Test JSON serialization round-trip."""
        node = NodeDefinition(
            id="node-1",
            type="default",
            component_type="llm-prompt",
            properties={"prompt": "Hello"},
            position={"x": 0, "y": 0}
        )
        
        workflow = WorkflowDefinition(
            id="wf-1",
            name="Test",
            description="Test workflow",
            status="active",
            nodes=[node],
            edges=[],
            team_id="team-1",
            version=1
        )
        
        json_str = workflow.to_json()
        parsed_workflow = WorkflowDefinition.from_json(json_str)
        
        assert parsed_workflow.id == workflow.id
        assert parsed_workflow.name == workflow.name
        assert len(parsed_workflow.nodes) == 1
        assert parsed_workflow.nodes[0].properties["prompt"] == "Hello"
    
    def test_validate_success(self):
        """Test validation passes for valid workflow."""
        node = NodeDefinition(
            id="node-1",
            type="default",
            component_type="llm-prompt",
            properties={},
            position={"x": 0, "y": 0}
        )
        
        edge = EdgeDefinition(
            id="edge-1",
            source="node-1",
            source_handle="output",
            target="node-1",
            target_handle="input"
        )
        
        workflow = WorkflowDefinition(
            id="wf-1",
            name="Test",
            description="Test workflow",
            status="active",
            nodes=[node],
            edges=[edge],
            team_id="team-1",
            version=1
        )
        
        workflow.validate()  # Should not raise
    
    def test_validate_missing_name(self):
        """Test validation fails for missing name."""
        workflow = WorkflowDefinition(
            id="wf-1",
            name="",
            description="Test",
            status="active",
            nodes=[],
            edges=[],
            team_id="team-1",
            version=1
        )
        
        with pytest.raises(ValueError, match="Workflow name is required"):
            workflow.validate()
    
    def test_validate_invalid_version(self):
        """Test validation fails for invalid version."""
        workflow = WorkflowDefinition(
            id="wf-1",
            name="Test",
            description="Test",
            status="active",
            nodes=[],
            edges=[],
            team_id="team-1",
            version=0
        )
        
        with pytest.raises(ValueError, match="Workflow version must be a positive integer"):
            workflow.validate()
    
    def test_validate_edge_references_nonexistent_node(self):
        """Test validation fails when edge references non-existent node."""
        node = NodeDefinition(
            id="node-1",
            type="default",
            component_type="llm-prompt",
            properties={},
            position={"x": 0, "y": 0}
        )
        
        edge = EdgeDefinition(
            id="edge-1",
            source="node-1",
            source_handle="output",
            target="node-999",  # Non-existent
            target_handle="input"
        )
        
        workflow = WorkflowDefinition(
            id="wf-1",
            name="Test",
            description="Test",
            status="active",
            nodes=[node],
            edges=[edge],
            team_id="team-1",
            version=1
        )
        
        with pytest.raises(ValueError, match="references non-existent target node"):
            workflow.validate()
    
    def test_from_dict_handles_invalid_nodes(self):
        """Test that invalid nodes are skipped with warning."""
        data = {
            "_id": "wf-1",
            "name": "Test",
            "description": "Test",
            "status": "active",
            "teamId": "team-1",
            "version": 1,
            "nodes": [
                {
                    "id": "node-1",
                    "type": "default",
                    "position": {"x": 0, "y": 0},
                    "data": {
                        "componentType": "llm-prompt",
                        "properties": {}
                    }
                },
                {
                    # Invalid node - missing required fields
                    "id": "",
                    "data": {}
                }
            ],
            "edges": []
        }
        
        workflow = WorkflowDefinition.from_dict(data)
        
        # Should have parsed the valid node
        assert len(workflow.nodes) == 1
        assert workflow.nodes[0].id == "node-1"


class TestWorkflowConfiguration:
    """Tests for WorkflowConfiguration class."""
    
    def test_default_values(self):
        """Test default configuration values."""
        config = WorkflowConfiguration()
        
        assert config.streaming_enabled is False
        assert config.content_filtering_enabled is True
        assert config.memory_enabled is False
        assert config.authentication_required is False
        assert config.callback_config is None
    
    def test_from_dict_with_all_fields(self):
        """Test parsing configuration with all fields."""
        data = {
            "streaming_enabled": True,
            "content_filtering_enabled": False,
            "memory_enabled": True,
            "authentication_required": True,
            "callback_config": {"timeout": 30}
        }
        
        config = WorkflowConfiguration.from_dict(data)
        
        assert config.streaming_enabled is True
        assert config.content_filtering_enabled is False
        assert config.memory_enabled is True
        assert config.authentication_required is True
        assert config.callback_config == {"timeout": 30}
    
    def test_from_dict_with_partial_fields(self):
        """Test parsing configuration with partial fields uses defaults."""
        data = {
            "streaming_enabled": True
        }
        
        config = WorkflowConfiguration.from_dict(data)
        
        assert config.streaming_enabled is True
        assert config.content_filtering_enabled is True  # Default
        assert config.memory_enabled is False  # Default
    
    def test_to_dict(self):
        """Test converting configuration to dictionary."""
        config = WorkflowConfiguration(
            streaming_enabled=True,
            content_filtering_enabled=False,
            memory_enabled=True,
            authentication_required=False,
            callback_config={"max_retries": 3}
        )
        
        result = config.to_dict()
        
        assert result["streaming_enabled"] is True
        assert result["content_filtering_enabled"] is False
        assert result["memory_enabled"] is True
        assert result["authentication_required"] is False
        assert result["callback_config"] == {"max_retries": 3}
    
    def test_to_dict_without_callback_config(self):
        """Test to_dict excludes None callback_config."""
        config = WorkflowConfiguration(streaming_enabled=True)
        
        result = config.to_dict()
        
        assert "callback_config" not in result
    
    def test_workflow_definition_includes_configuration(self):
        """Test that WorkflowDefinition includes configuration field."""
        node = NodeDefinition(
            id="node-1",
            type="default",
            component_type="llm-prompt",
            properties={},
            position={"x": 0, "y": 0}
        )
        
        workflow = WorkflowDefinition(
            id="wf-1",
            name="Test",
            description="Test workflow",
            status="active",
            nodes=[node],
            edges=[],
            team_id="team-1",
            version=1
        )
        
        # Should have default configuration
        assert workflow.configuration is not None
        assert isinstance(workflow.configuration, WorkflowConfiguration)
        assert workflow.configuration.streaming_enabled is False
    
    def test_workflow_definition_with_custom_configuration(self):
        """Test WorkflowDefinition with custom configuration."""
        node = NodeDefinition(
            id="node-1",
            type="default",
            component_type="llm-prompt",
            properties={},
            position={"x": 0, "y": 0}
        )
        
        config = WorkflowConfiguration(
            streaming_enabled=True,
            memory_enabled=True
        )
        
        workflow = WorkflowDefinition(
            id="wf-1",
            name="Test",
            description="Test workflow",
            status="active",
            nodes=[node],
            edges=[],
            team_id="team-1",
            version=1,
            configuration=config
        )
        
        assert workflow.configuration.streaming_enabled is True
        assert workflow.configuration.memory_enabled is True
    
    def test_workflow_from_dict_with_configuration(self):
        """Test parsing workflow with configuration from dictionary."""
        data = {
            "_id": "wf-1",
            "name": "Test",
            "description": "Test",
            "status": "active",
            "teamId": "team-1",
            "version": 1,
            "nodes": [],
            "edges": [],
            "configuration": {
                "streaming_enabled": True,
                "content_filtering_enabled": False,
                "memory_enabled": True
            }
        }
        
        workflow = WorkflowDefinition.from_dict(data)
        
        assert workflow.configuration.streaming_enabled is True
        assert workflow.configuration.content_filtering_enabled is False
        assert workflow.configuration.memory_enabled is True
    
    def test_workflow_from_dict_without_configuration(self):
        """Test parsing workflow without configuration uses defaults."""
        data = {
            "_id": "wf-1",
            "name": "Test",
            "description": "Test",
            "status": "active",
            "teamId": "team-1",
            "version": 1,
            "nodes": [],
            "edges": []
        }
        
        workflow = WorkflowDefinition.from_dict(data)
        
        # Should have default configuration
        assert workflow.configuration.streaming_enabled is False
        assert workflow.configuration.content_filtering_enabled is True
    
    def test_workflow_to_dict_includes_configuration(self):
        """Test that workflow to_dict includes configuration."""
        node = NodeDefinition(
            id="node-1",
            type="default",
            component_type="llm-prompt",
            properties={},
            position={"x": 0, "y": 0}
        )
        
        config = WorkflowConfiguration(streaming_enabled=True)
        
        workflow = WorkflowDefinition(
            id="wf-1",
            name="Test",
            description="Test",
            status="active",
            nodes=[node],
            edges=[],
            team_id="team-1",
            version=1,
            configuration=config
        )
        
        result = workflow.to_dict()
        
        assert "configuration" in result
        assert result["configuration"]["streaming_enabled"] is True
    
    def test_workflow_json_roundtrip_with_configuration(self):
        """Test JSON serialization round-trip preserves configuration."""
        node = NodeDefinition(
            id="node-1",
            type="default",
            component_type="llm-prompt",
            properties={},
            position={"x": 0, "y": 0}
        )
        
        config = WorkflowConfiguration(
            streaming_enabled=True,
            memory_enabled=True,
            callback_config={"timeout": 60}
        )
        
        workflow = WorkflowDefinition(
            id="wf-1",
            name="Test",
            description="Test",
            status="active",
            nodes=[node],
            edges=[],
            team_id="team-1",
            version=1,
            configuration=config
        )
        
        json_str = workflow.to_json()
        parsed_workflow = WorkflowDefinition.from_json(json_str)
        
        assert parsed_workflow.configuration.streaming_enabled is True
        assert parsed_workflow.configuration.memory_enabled is True
        assert parsed_workflow.configuration.callback_config == {"timeout": 60}
