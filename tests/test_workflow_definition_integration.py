"""
Integration tests for workflow definition with realistic data.
"""

import json
from src.workflow_engine.workflow_definition import WorkflowDefinition


def test_parse_realistic_workflow():
    """Test parsing a realistic workflow structure similar to MongoDB format."""
    workflow_json = {
        "_id": "507f1f77bcf86cd799439011",
        "name": "Email Processing Workflow",
        "description": "Process incoming emails and generate responses",
        "status": "active",
        "teamId": "507f191e810c19729de860ea",
        "version": 1,
        "nodes": [
            {
                "id": "email-poll-1",
                "type": "default",
                "position": {"x": 100, "y": 100},
                "data": {
                    "label": "Poll Email Inbox",
                    "componentType": "integration-email-poll",
                    "properties": {
                        "host": "imap.gmail.com",
                        "port": 993,
                        "username": "test@example.com",
                        "password": "${EMAIL_PASSWORD}",
                        "pollInterval": 300
                    }
                }
            },
            {
                "id": "transform-1",
                "type": "default",
                "position": {"x": 400, "y": 100},
                "data": {
                    "label": "Extract Data",
                    "componentType": "data-transform",
                    "properties": {
                        "transformType": "javascript",
                        "expression": "return { subject: input.subject };"
                    }
                }
            },
            {
                "id": "llm-1",
                "type": "default",
                "position": {"x": 700, "y": 100},
                "data": {
                    "label": "Generate Response",
                    "componentType": "llm-prompt",
                    "properties": {
                        "prompt": "Generate a response to: {{subject}}",
                        "temperature": 0.7,
                        "maxTokens": 500
                    }
                }
            }
        ],
        "edges": [
            {
                "id": "e1",
                "source": "email-poll-1",
                "sourceHandle": "selectedEmail",
                "target": "transform-1",
                "targetHandle": "input"
            },
            {
                "id": "e2",
                "source": "transform-1",
                "sourceHandle": "output",
                "target": "llm-1",
                "targetHandle": "input"
            }
        ],
        "createdBy": "507f191e810c19729de860eb",
        "createdAt": "2024-01-01T00:00:00Z"
    }
    
    # Parse the workflow
    workflow = WorkflowDefinition.from_dict(workflow_json)
    
    # Verify basic properties
    assert workflow.name == "Email Processing Workflow"
    assert workflow.status == "active"
    assert workflow.version == 1
    
    # Verify nodes
    assert len(workflow.nodes) == 3
    assert workflow.nodes[0].id == "email-poll-1"
    assert workflow.nodes[0].component_type == "integration-email-poll"
    assert workflow.nodes[0].properties["host"] == "imap.gmail.com"
    assert workflow.nodes[0].properties["password"] == "${EMAIL_PASSWORD}"
    
    # Verify edges
    assert len(workflow.edges) == 2
    assert workflow.edges[0].source == "email-poll-1"
    assert workflow.edges[0].target == "transform-1"
    
    # Validate the workflow
    workflow.validate()
    
    # Test round-trip serialization
    json_str = workflow.to_json()
    parsed_workflow = WorkflowDefinition.from_json(json_str)
    
    assert parsed_workflow.name == workflow.name
    assert len(parsed_workflow.nodes) == len(workflow.nodes)
    assert len(parsed_workflow.edges) == len(workflow.edges)


def test_workflow_with_missing_optional_fields():
    """Test that workflows parse correctly even with missing optional fields."""
    minimal_workflow = {
        "_id": "123",
        "name": "Minimal Workflow",
        "description": "A minimal workflow",
        "status": "active",
        "teamId": "456",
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
        "edges": []
    }
    
    workflow = WorkflowDefinition.from_dict(minimal_workflow)
    
    assert workflow.name == "Minimal Workflow"
    assert workflow.created_by is None
    assert workflow.created_at is None
    assert len(workflow.nodes) == 1
    assert workflow.nodes[0].label is None


def test_workflow_validation_catches_invalid_edge_references():
    """Test that validation catches edges referencing non-existent nodes."""
    invalid_workflow = {
        "_id": "123",
        "name": "Invalid Workflow",
        "description": "Has invalid edge",
        "status": "active",
        "teamId": "456",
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
                "target": "node-999",  # Non-existent
                "targetHandle": "input"
            }
        ]
    }
    
    workflow = WorkflowDefinition.from_dict(invalid_workflow)
    
    try:
        workflow.validate()
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "non-existent target node" in str(e)
