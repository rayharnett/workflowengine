"""
Flow controller for managing workflow execution.
Handles execution graph construction, node ordering, and data flow.
"""

from typing import Any, Dict, List, Optional, Set, Tuple
from dataclasses import dataclass, field
from collections import defaultdict
import logging

from .workflow_definition import EdgeDefinition, WorkflowDefinition


logger = logging.getLogger(__name__)


@dataclass
class ExecutionGraph:
    """
    Represents the execution graph of a workflow.
    Manages node dependencies, execution order, and data flow routing.
    """
    
    # Map from (source_node, source_handle) -> List[(target_node, target_handle)]
    _outgoing_edges: Dict[Tuple[str, str], List[Tuple[str, str]]] = field(default_factory=lambda: defaultdict(list))
    
    # Map from target_node -> List[(source_node, source_handle, target_handle)]
    _incoming_edges: Dict[str, List[Tuple[str, str, str]]] = field(default_factory=lambda: defaultdict(list))
    
    # Set of all node IDs in the graph
    _all_nodes: Set[str] = field(default_factory=set)
    
    # Set of nodes with no incoming edges (start nodes)
    _start_nodes: Set[str] = field(default_factory=set)
    
    def __init__(self, edges: List[EdgeDefinition]):
        """
        Build execution graph from edge definitions.
        
        Args:
            edges: List of edge definitions from workflow
        """
        self._outgoing_edges = defaultdict(list)
        self._incoming_edges = defaultdict(list)
        self._all_nodes = set()
        self._start_nodes = set()
        
        # Build the graph structure
        for edge in edges:
            # Add to outgoing edges map
            source_key = (edge.source, edge.source_handle)
            target_info = (edge.target, edge.target_handle)
            self._outgoing_edges[source_key].append(target_info)
            
            # Add to incoming edges map
            incoming_info = (edge.source, edge.source_handle, edge.target_handle)
            self._incoming_edges[edge.target].append(incoming_info)
            
            # Track all nodes
            self._all_nodes.add(edge.source)
            self._all_nodes.add(edge.target)
        
        # Identify start nodes (nodes with no incoming edges)
        self._start_nodes = {
            node for node in self._all_nodes 
            if node not in self._incoming_edges or len(self._incoming_edges[node]) == 0
        }
        
        logger.debug(f"Built execution graph with {len(self._all_nodes)} nodes, "
                    f"{len(edges)} edges, {len(self._start_nodes)} start nodes")
    
    def get_start_nodes(self) -> List[str]:
        """
        Get the list of start nodes (nodes with no incoming edges).
        These are the entry points for workflow execution.
        
        Returns:
            List of node IDs that are start nodes
        """
        return list(self._start_nodes)
    
    def get_next_nodes(self, current_node: str, output_handle: str) -> List[str]:
        """
        Get the list of nodes that should execute next after the current node
        completes with the specified output handle.
        
        Args:
            current_node: ID of the node that just completed
            output_handle: The output handle that was produced
            
        Returns:
            List of node IDs that should execute next
        """
        source_key = (current_node, output_handle)
        next_nodes = self._outgoing_edges.get(source_key, [])
        
        # Extract just the node IDs (first element of each tuple)
        return [target_node for target_node, _ in next_nodes]
    
    def get_input_mapping(self, node_id: str) -> Dict[str, List[Tuple[str, str]]]:
        """
        Get the input mapping for a specific node.
        Returns a dictionary mapping target input handles to their source(s).
        
        Args:
            node_id: ID of the node to get input mapping for
            
        Returns:
            Dictionary mapping target_handle -> List[(source_node, source_handle)]
            This allows handling multiple edges connecting to the same input.
        """
        incoming = self._incoming_edges.get(node_id, [])
        
        # Group by target handle to support multiple edges to same input
        mapping: Dict[str, List[Tuple[str, str]]] = defaultdict(list)
        for source_node, source_handle, target_handle in incoming:
            mapping[target_handle].append((source_node, source_handle))
        
        return dict(mapping)
    
    def get_all_nodes(self) -> Set[str]:
        """
        Get all node IDs in the graph.
        
        Returns:
            Set of all node IDs
        """
        return self._all_nodes.copy()
    
    def has_node(self, node_id: str) -> bool:
        """
        Check if a node exists in the graph.
        
        Args:
            node_id: ID of the node to check
            
        Returns:
            True if node exists, False otherwise
        """
        return node_id in self._all_nodes
    
    def get_dependencies(self, node_id: str) -> List[str]:
        """
        Get the list of nodes that must execute before this node.
        
        Args:
            node_id: ID of the node to get dependencies for
            
        Returns:
            List of node IDs that this node depends on
        """
        incoming = self._incoming_edges.get(node_id, [])
        # Extract unique source nodes
        return list(set(source_node for source_node, _, _ in incoming))


class FlowController:
    """
    Orchestrates workflow execution using the execution graph.
    Manages node execution order, data flow, and session state.
    """
    
    def __init__(self, workflow: WorkflowDefinition):
        """
        Initialize flow controller for a workflow.
        
        Args:
            workflow: The workflow definition to execute
        """
        self.workflow = workflow
        self.graph = ExecutionGraph(workflow.edges)
        self.logger = logging.getLogger(f"{__name__}.{workflow.name}")
    
    def get_execution_order(self) -> List[str]:
        """
        Compute a valid execution order for all nodes using topological sort.
        This is useful for validation and planning, though actual execution
        may be more dynamic based on conditions.
        
        Returns:
            List of node IDs in a valid execution order
            
        Raises:
            ValueError: If the workflow contains cycles
        """
        # Kahn's algorithm for topological sort
        in_degree = {node: 0 for node in self.graph.get_all_nodes()}
        
        # Calculate in-degrees
        for node_id in self.graph.get_all_nodes():
            deps = self.graph.get_dependencies(node_id)
            in_degree[node_id] = len(deps)
        
        # Queue of nodes with no dependencies
        queue = [node for node, degree in in_degree.items() if degree == 0]
        result = []
        
        while queue:
            # Process node with no remaining dependencies
            current = queue.pop(0)
            result.append(current)
            
            # Find the node definition to get output handles
            node_def = next((n for n in self.workflow.nodes if n.id == current), None)
            if not node_def:
                continue
            
            # For simplicity, assume a default output handle
            # In practice, we'd need to know all possible output handles
            for output_handle in ["output", "true", "false", "result"]:
                next_nodes = self.graph.get_next_nodes(current, output_handle)
                for next_node in next_nodes:
                    in_degree[next_node] -= 1
                    if in_degree[next_node] == 0 and next_node not in queue:
                        queue.append(next_node)
        
        # Check for cycles
        if len(result) != len(self.graph.get_all_nodes()):
            raise ValueError("Workflow contains cycles - cannot determine execution order")
        
        return result
    
    def prepare_node_inputs(
        self, 
        node_id: str, 
        session_state: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Prepare input data for a node by retrieving values from session state.
        Handles multiple edges connecting to the same input by merging data.
        
        Args:
            node_id: ID of the node to prepare inputs for
            session_state: Current session state containing node outputs
            
        Returns:
            Dictionary of input data for the node
            
        Raises:
            ValueError: If required input is missing from session state
        """
        input_mapping = self.graph.get_input_mapping(node_id)
        inputs = {}
        
        for target_handle, sources in input_mapping.items():
            if len(sources) == 1:
                # Single source - direct mapping
                source_node, source_handle = sources[0]
                state_key = f"{source_node}.{source_handle}"
                
                if state_key not in session_state:
                    self.logger.error(
                        f"Missing required input: {state_key} for node {node_id}, "
                        f"input handle {target_handle}"
                    )
                    raise ValueError(
                        f"Required input {state_key} not found in session state "
                        f"for node {node_id}"
                    )
                
                inputs[target_handle] = session_state[state_key]
            else:
                # Multiple sources - merge data
                merged_data = []
                for source_node, source_handle in sources:
                    state_key = f"{source_node}.{source_handle}"
                    
                    if state_key not in session_state:
                        self.logger.error(
                            f"Missing required input: {state_key} for node {node_id}, "
                            f"input handle {target_handle}"
                        )
                        raise ValueError(
                            f"Required input {state_key} not found in session state "
                            f"for node {node_id}"
                        )
                    
                    merged_data.append(session_state[state_key])
                
                # Merge strategy: if all are dicts, merge them; otherwise create list
                if all(isinstance(d, dict) for d in merged_data):
                    merged = {}
                    for d in merged_data:
                        merged.update(d)
                    inputs[target_handle] = merged
                else:
                    inputs[target_handle] = merged_data
        
        self.logger.debug(f"Prepared inputs for node {node_id}: {list(inputs.keys())}")
        return inputs
    
    def store_node_output(
        self,
        node_id: str,
        output_handle: str,
        output_data: Any,
        session_state: Dict[str, Any]
    ) -> None:
        """
        Store node output in session state for use by downstream nodes.
        
        Args:
            node_id: ID of the node that produced the output
            output_handle: The output handle name
            output_data: The data to store
            session_state: Session state dictionary to update
        """
        state_key = f"{node_id}.{output_handle}"
        session_state[state_key] = output_data
        self.logger.debug(f"Stored output: {state_key}")
    
    def validate_workflow(self) -> List[str]:
        """
        Validate the workflow structure and return any issues found.
        
        Returns:
            List of validation error messages (empty if valid)
        """
        errors = []
        
        # Check for start nodes
        start_nodes = self.graph.get_start_nodes()
        if not start_nodes:
            errors.append("Workflow has no start nodes (all nodes have incoming edges)")
        
        # Check for cycles
        try:
            self.get_execution_order()
        except ValueError as e:
            errors.append(str(e))
        
        # Check that all edge references are valid
        all_node_ids = {node.id for node in self.workflow.nodes}
        for edge in self.workflow.edges:
            if edge.source not in all_node_ids:
                errors.append(f"Edge {edge.id} references non-existent source node {edge.source}")
            if edge.target not in all_node_ids:
                errors.append(f"Edge {edge.id} references non-existent target node {edge.target}")
        
        return errors
