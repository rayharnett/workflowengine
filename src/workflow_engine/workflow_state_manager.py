"""
Workflow State Manager module for enhanced state management.

This module implements comprehensive workflow state management including:
- State transition tracking between nodes
- Validation of proper workflow execution order
- State consistency checks
- Workflow execution state monitoring
- State history and audit trail

Validates: Requirements 1.2, 1.3, 1.4
"""

import logging
from typing import Any, Dict, List, Optional, Set, Tuple
from datetime import datetime, timezone
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


class WorkflowExecutionState(Enum):
    """Enumeration of possible workflow execution states."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    PAUSED = "paused"


class NodeExecutionState(Enum):
    """Enumeration of possible node execution states."""
    PENDING = "pending"
    READY = "ready"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class StateTransition:
    """
    Represents a state transition in the workflow execution.
    
    Tracks when nodes change state and provides audit trail for
    workflow execution order validation.
    """
    node_id: str
    from_state: NodeExecutionState
    to_state: NodeExecutionState
    timestamp: datetime
    trigger_event: str  # What caused this transition
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert transition to dictionary for logging/storage."""
        return {
            "node_id": self.node_id,
            "from_state": self.from_state.value,
            "to_state": self.to_state.value,
            "timestamp": self.timestamp.isoformat(),
            "trigger_event": self.trigger_event,
            "metadata": self.metadata
        }


@dataclass
class NodeExecutionInfo:
    """
    Information about a node's execution state and history.
    
    Tracks the current state, execution order, dependencies,
    and state transition history for each node.
    """
    node_id: str
    current_state: NodeExecutionState
    execution_order: Optional[int] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    dependencies: Set[str] = field(default_factory=set)
    dependents: Set[str] = field(default_factory=set)
    state_history: List[StateTransition] = field(default_factory=list)
    execution_metadata: Dict[str, Any] = field(default_factory=dict)
    
    def add_transition(self, transition: StateTransition) -> None:
        """Add a state transition to the history."""
        self.state_history.append(transition)
        self.current_state = transition.to_state
        
        # Update timing information
        if transition.to_state == NodeExecutionState.RUNNING and not self.start_time:
            self.start_time = transition.timestamp
        elif transition.to_state in [NodeExecutionState.COMPLETED, NodeExecutionState.FAILED, NodeExecutionState.SKIPPED]:
            self.end_time = transition.timestamp
    
    def get_execution_duration(self) -> Optional[float]:
        """Get execution duration in seconds, if available."""
        if self.start_time and self.end_time:
            return (self.end_time - self.start_time).total_seconds()
        return None


class WorkflowStateManager:
    """
    Enhanced workflow state management system.
    
    This class provides comprehensive state management for workflow execution including:
    - State transition tracking between nodes
    - Validation of proper workflow execution order
    - State consistency checks
    - Workflow execution monitoring
    - State history and audit trail
    
    Validates: Requirements 1.2, 1.3, 1.4
    """
    
    def __init__(self, workflow_id: str, workflow_name: str):
        """
        Initialize the workflow state manager.
        
        Args:
            workflow_id: Unique identifier for the workflow
            workflow_name: Human-readable name of the workflow
        """
        self.workflow_id = workflow_id
        self.workflow_name = workflow_name
        self.workflow_state = WorkflowExecutionState.PENDING
        self.nodes: Dict[str, NodeExecutionInfo] = {}
        self.execution_order: List[str] = []
        self.state_transitions: List[StateTransition] = []
        self.workflow_start_time: Optional[datetime] = None
        self.workflow_end_time: Optional[datetime] = None
        self.execution_metadata: Dict[str, Any] = {}
        
        logger.info(f"Initialized WorkflowStateManager for workflow '{workflow_name}' (ID: {workflow_id})")
    
    def initialize_node(self, node_id: str, dependencies: Set[str] = None) -> None:
        """
        Initialize a node in the workflow state tracking.
        
        Args:
            node_id: Unique identifier for the node
            dependencies: Set of node IDs that this node depends on
        """
        if dependencies is None:
            dependencies = set()
        
        node_info = NodeExecutionInfo(
            node_id=node_id,
            current_state=NodeExecutionState.PENDING,
            dependencies=dependencies
        )
        
        self.nodes[node_id] = node_info
        
        # Update dependents for dependency nodes
        for dep_id in dependencies:
            if dep_id in self.nodes:
                self.nodes[dep_id].dependents.add(node_id)
        
        logger.debug(f"Initialized node '{node_id}' with dependencies: {dependencies}")
    
    def _set_workflow_state(self, new_state: WorkflowExecutionState) -> None:
        """
        Set the workflow state and update timing information.
        
        Args:
            new_state: New workflow state
        """
        old_state = self.workflow_state
        self.workflow_state = new_state
        
        current_time = datetime.now(timezone.utc)
        
        # Update timing based on state
        if new_state == WorkflowExecutionState.RUNNING and not self.workflow_start_time:
            self.workflow_start_time = current_time
        elif new_state in [WorkflowExecutionState.COMPLETED, WorkflowExecutionState.FAILED]:
            if not self.workflow_end_time:
                self.workflow_end_time = current_time
        
        if old_state != new_state:
            logger.info(
                f"Workflow '{self.workflow_name}' state changed: "
                f"{old_state.value} -> {new_state.value}"
            )
    
    def validate_execution_order(self) -> Tuple[bool, List[str]]:
        """
        Validate that nodes executed in proper dependency order.
        
        Returns:
            Tuple of (is_valid, list_of_violations)
        """
        violations = []
        
        for node_id, node_info in self.nodes.items():
            if node_info.execution_order is None:
                continue  # Node never executed
            
            # Check that all dependencies executed before this node
            for dep_id in node_info.dependencies:
                if dep_id not in self.nodes:
                    violations.append(
                        f"Node '{node_id}' depends on unknown node '{dep_id}'"
                    )
                    continue
                
                dep_info = self.nodes[dep_id]
                if dep_info.execution_order is None:
                    violations.append(
                        f"Node '{node_id}' executed but dependency '{dep_id}' never executed"
                    )
                elif dep_info.execution_order >= node_info.execution_order:
                    violations.append(
                        f"Node '{node_id}' executed before dependency '{dep_id}' "
                        f"(order: {node_info.execution_order} vs {dep_info.execution_order})"
                    )
        
        is_valid = len(violations) == 0
        return is_valid, violations
    
    def check_state_consistency(self) -> Tuple[bool, List[str]]:
        """
        Check for state consistency issues.
        
        Returns:
            Tuple of (is_consistent, list_of_issues)
        """
        issues = []
        
        # Check workflow state consistency
        node_states = [node.current_state for node in self.nodes.values()]
        
        if self.workflow_state == WorkflowExecutionState.COMPLETED:
            if not all(state in [NodeExecutionState.COMPLETED, NodeExecutionState.SKIPPED] 
                      for state in node_states):
                issues.append(
                    "Workflow marked as completed but not all nodes are completed/skipped"
                )
        
        is_consistent = len(issues) == 0
        return is_consistent, issues
    
    def get_execution_summary(self) -> Dict[str, Any]:
        """
        Get a comprehensive summary of workflow execution.
        
        Returns:
            Dictionary containing execution summary
        """
        # Calculate timing information
        total_duration = None
        if self.workflow_start_time and self.workflow_end_time:
            total_duration = (self.workflow_end_time - self.workflow_start_time).total_seconds()
        
        # Count nodes by state
        state_counts = {}
        for state in NodeExecutionState:
            state_counts[state.value] = sum(
                1 for node in self.nodes.values() 
                if node.current_state == state
            )
        
        # Get execution order validation
        order_valid, order_violations = self.validate_execution_order()
        
        # Get state consistency check
        state_consistent, consistency_issues = self.check_state_consistency()
        
        # Calculate node execution durations
        node_durations = {}
        for node_id, node_info in self.nodes.items():
            duration = node_info.get_execution_duration()
            if duration is not None:
                node_durations[node_id] = duration
        
        return {
            "workflow_id": self.workflow_id,
            "workflow_name": self.workflow_name,
            "workflow_state": self.workflow_state.value,
            "total_duration_seconds": total_duration,
            "start_time": self.workflow_start_time.isoformat() if self.workflow_start_time else None,
            "end_time": self.workflow_end_time.isoformat() if self.workflow_end_time else None,
            "node_count": len(self.nodes),
            "execution_order": self.execution_order,
            "state_counts": state_counts,
            "node_durations": node_durations,
            "validation": {
                "execution_order_valid": order_valid,
                "execution_order_violations": order_violations,
                "state_consistent": state_consistent,
                "consistency_issues": consistency_issues
            },
            "transition_count": len(self.state_transitions),
            "metadata": self.execution_metadata
        }
    
    def add_execution_metadata(self, key: str, value: Any) -> None:
        """
        Add metadata to the workflow execution.
        
        Args:
            key: Metadata key
            value: Metadata value
        """
        self.execution_metadata[key] = value
        logger.debug(f"Added execution metadata: {key} = {value}")


# Export public classes and enums
__all__ = [
    "WorkflowStateManager",
    "WorkflowExecutionState", 
    "NodeExecutionState",
    "StateTransition",
    "NodeExecutionInfo"
]