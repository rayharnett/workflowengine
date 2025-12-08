"""
Tests for flow controller and execution graph.
"""

import pytest
from src.workflow_engine.flow_controller import ExecutionGraph, FlowController
from src.workflow_engine.workflow_definition import (
    WorkflowDefinition,
    NodeDefinition,
    EdgeDefinition
)


class TestExecutionGraph:
    """Tests for ExecutionGraph class."""
    
    def test_build_graph_from_edges(self):
        """Test building execution graph from edge definitions."""
        edges = [
            EdgeDefinition(
                id="e1",
                source="node1",
                source_handle="output",
                target="node2",
                target_handle="input"
            ),
            EdgeDefinition(
                id="e2",
                source="node2",
                source_handle="output",
                target="node3",
                target_handle="input"
            )
        ]
        
        graph = ExecutionGraph(edges)
        
        assert graph.has_node("node1")
        assert graph.has_node("node2")
        assert graph.has_node("node3")
        assert len(graph.get_all_nodes()) == 3
    
    def test_get_start_nodes(self):
        """Test identifying start nodes (no incoming edges)."""
        edges = [
            EdgeDefinition(
                id="e1",
                source="start",
                source_handle="output",
                target="middle",
                target_handle="input"
            ),
            EdgeDefinition(
                id="e2",
                source="middle",
                source_handle="output",
                target="end",
                target_handle="input"
            )
        ]
        
        graph = ExecutionGraph(edges)
        start_nodes = graph.get_start_nodes()
        
        assert len(start_nodes) == 1
        assert "start" in start_nodes
    
    def test_get_start_nodes_multiple(self):
        """Test identifying multiple start nodes."""
        edges = [
            EdgeDefinition(
                id="e1",
                source="start1",
                source_handle="output",
                target="end",
                target_handle="input1"
            ),
            EdgeDefinition(
                id="e2",
                source="start2",
                source_handle="output",
                target="end",
                target_handle="input2"
            )
        ]
        
        graph = ExecutionGraph(edges)
        start_nodes = graph.get_start_nodes()
        
        assert len(start_nodes) == 2
        assert "start1" in start_nodes
        assert "start2" in start_nodes
    
    def test_get_next_nodes(self):
        """Test getting next nodes based on output handle."""
        edges = [
            EdgeDefinition(
                id="e1",
                source="condition",
                source_handle="true",
                target="node_true",
                target_handle="input"
            ),
            EdgeDefinition(
                id="e2",
                source="condition",
                source_handle="false",
                target="node_false",
                target_handle="input"
            )
        ]
        
        graph = ExecutionGraph(edges)
        
        next_true = graph.get_next_nodes("condition", "true")
        next_false = graph.get_next_nodes("condition", "false")
        
        assert next_true == ["node_true"]
        assert next_false == ["node_false"]
    
    def test_get_next_nodes_multiple(self):
        """Test getting multiple next nodes from same output."""
        edges = [
            EdgeDefinition(
                id="e1",
                source="broadcast",
                source_handle="output",
                target="receiver1",
                target_handle="input"
            ),
            EdgeDefinition(
                id="e2",
                source="broadcast",
                source_handle="output",
                target="receiver2",
                target_handle="input"
            )
        ]
        
        graph = ExecutionGraph(edges)
        next_nodes = graph.get_next_nodes("broadcast", "output")
        
        assert len(next_nodes) == 2
        assert "receiver1" in next_nodes
        assert "receiver2" in next_nodes
    
    def test_get_input_mapping_single_source(self):
        """Test getting input mapping for node with single source."""
        edges = [
            EdgeDefinition(
                id="e1",
                source="node1",
                source_handle="output",
                target="node2",
                target_handle="input"
            )
        ]
        
        graph = ExecutionGraph(edges)
        mapping = graph.get_input_mapping("node2")
        
        assert "input" in mapping
        assert mapping["input"] == [("node1", "output")]
    
    def test_get_input_mapping_multiple_sources(self):
        """Test getting input mapping for node with multiple sources to same input."""
        edges = [
            EdgeDefinition(
                id="e1",
                source="node1",
                source_handle="output",
                target="merge",
                target_handle="input"
            ),
            EdgeDefinition(
                id="e2",
                source="node2",
                source_handle="output",
                target="merge",
                target_handle="input"
            )
        ]
        
        graph = ExecutionGraph(edges)
        mapping = graph.get_input_mapping("merge")
        
        assert "input" in mapping
        assert len(mapping["input"]) == 2
        assert ("node1", "output") in mapping["input"]
        assert ("node2", "output") in mapping["input"]
    
    def test_get_dependencies(self):
        """Test getting node dependencies."""
        edges = [
            EdgeDefinition(
                id="e1",
                source="node1",
                source_handle="output",
                target="node3",
                target_handle="input1"
            ),
            EdgeDefinition(
                id="e2",
                source="node2",
                source_handle="output",
                target="node3",
                target_handle="input2"
            )
        ]
        
        graph = ExecutionGraph(edges)
        deps = graph.get_dependencies("node3")
        
        assert len(deps) == 2
        assert "node1" in deps
        assert "node2" in deps


class TestFlowController:
    """Tests for FlowController class."""
    
    def create_simple_workflow(self):
        """Create a simple linear workflow for testing."""
        nodes = [
            NodeDefinition(
                id="node1",
                type="default",
                component_type="data-transform",
                properties={},
                position={"x": 0, "y": 0}
            ),
            NodeDefinition(
                id="node2",
                type="default",
                component_type="data-transform",
                properties={},
                position={"x": 100, "y": 0}
            ),
            NodeDefinition(
                id="node3",
                type="default",
                component_type="data-transform",
                properties={},
                position={"x": 200, "y": 0}
            )
        ]
        
        edges = [
            EdgeDefinition(
                id="e1",
                source="node1",
                source_handle="output",
                target="node2",
                target_handle="input"
            ),
            EdgeDefinition(
                id="e2",
                source="node2",
                source_handle="output",
                target="node3",
                target_handle="input"
            )
        ]
        
        return WorkflowDefinition(
            id="test-workflow",
            name="Test Workflow",
            description="A test workflow",
            status="active",
            nodes=nodes,
            edges=edges,
            team_id="test-team",
            version=1
        )
    
    def test_flow_controller_initialization(self):
        """Test FlowController initialization."""
        workflow = self.create_simple_workflow()
        controller = FlowController(workflow)
        
        assert controller.workflow == workflow
        assert controller.graph is not None
    
    def test_get_execution_order(self):
        """Test computing execution order via topological sort."""
        workflow = self.create_simple_workflow()
        controller = FlowController(workflow)
        
        order = controller.get_execution_order()
        
        assert len(order) == 3
        assert order.index("node1") < order.index("node2")
        assert order.index("node2") < order.index("node3")
    
    def test_prepare_node_inputs_single_source(self):
        """Test preparing node inputs from session state."""
        workflow = self.create_simple_workflow()
        controller = FlowController(workflow)
        
        session_state = {
            "node1.output": {"data": "test"}
        }
        
        inputs = controller.prepare_node_inputs("node2", session_state)
        
        assert "input" in inputs
        assert inputs["input"] == {"data": "test"}
    
    def test_prepare_node_inputs_missing_raises_error(self):
        """Test that missing required input raises ValueError."""
        workflow = self.create_simple_workflow()
        controller = FlowController(workflow)
        
        session_state = {}  # Empty state
        
        with pytest.raises(ValueError, match="Required input.*not found"):
            controller.prepare_node_inputs("node2", session_state)
    
    def test_prepare_node_inputs_multiple_sources_dict_merge(self):
        """Test merging multiple dict inputs."""
        nodes = [
            NodeDefinition(
                id="node1",
                type="default",
                component_type="data-transform",
                properties={},
                position={"x": 0, "y": 0}
            ),
            NodeDefinition(
                id="node2",
                type="default",
                component_type="data-transform",
                properties={},
                position={"x": 0, "y": 100}
            ),
            NodeDefinition(
                id="merge",
                type="default",
                component_type="data-transform",
                properties={},
                position={"x": 100, "y": 50}
            )
        ]
        
        edges = [
            EdgeDefinition(
                id="e1",
                source="node1",
                source_handle="output",
                target="merge",
                target_handle="input"
            ),
            EdgeDefinition(
                id="e2",
                source="node2",
                source_handle="output",
                target="merge",
                target_handle="input"
            )
        ]
        
        workflow = WorkflowDefinition(
            id="test-workflow",
            name="Test Workflow",
            description="A test workflow",
            status="active",
            nodes=nodes,
            edges=edges,
            team_id="test-team",
            version=1
        )
        
        controller = FlowController(workflow)
        
        session_state = {
            "node1.output": {"key1": "value1"},
            "node2.output": {"key2": "value2"}
        }
        
        inputs = controller.prepare_node_inputs("merge", session_state)
        
        assert "input" in inputs
        assert inputs["input"]["key1"] == "value1"
        assert inputs["input"]["key2"] == "value2"
    
    def test_store_node_output(self):
        """Test storing node output in session state."""
        workflow = self.create_simple_workflow()
        controller = FlowController(workflow)
        
        session_state = {}
        output_data = {"result": "success"}
        
        controller.store_node_output("node1", "output", output_data, session_state)
        
        assert "node1.output" in session_state
        assert session_state["node1.output"] == output_data
    
    def test_validate_workflow_valid(self):
        """Test validating a valid workflow."""
        workflow = self.create_simple_workflow()
        controller = FlowController(workflow)
        
        errors = controller.validate_workflow()
        
        assert len(errors) == 0
    
    def test_validate_workflow_no_start_nodes(self):
        """Test validation catches workflow with no start nodes (cycle)."""
        nodes = [
            NodeDefinition(
                id="node1",
                type="default",
                component_type="data-transform",
                properties={},
                position={"x": 0, "y": 0}
            ),
            NodeDefinition(
                id="node2",
                type="default",
                component_type="data-transform",
                properties={},
                position={"x": 100, "y": 0}
            )
        ]
        
        edges = [
            EdgeDefinition(
                id="e1",
                source="node1",
                source_handle="output",
                target="node2",
                target_handle="input"
            ),
            EdgeDefinition(
                id="e2",
                source="node2",
                source_handle="output",
                target="node1",
                target_handle="input"
            )
        ]
        
        workflow = WorkflowDefinition(
            id="test-workflow",
            name="Test Workflow",
            description="A test workflow",
            status="active",
            nodes=nodes,
            edges=edges,
            team_id="test-team",
            version=1
        )
        
        controller = FlowController(workflow)
        errors = controller.validate_workflow()
        
        assert len(errors) > 0
        assert any("cycle" in error.lower() for error in errors)
