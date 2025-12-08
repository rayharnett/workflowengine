"""
Workflow definition data models.
Represents the structure of workflows loaded from MongoDB.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
import json


@dataclass
class WorkflowConfiguration:
    """Configuration options for workflow execution."""
    
    streaming_enabled: bool = False
    content_filtering_enabled: bool = True
    memory_enabled: bool = False
    authentication_required: bool = False
    callback_config: Optional[Dict[str, Any]] = None
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "WorkflowConfiguration":
        """Create a WorkflowConfiguration from a dictionary."""
        return cls(
            streaming_enabled=data.get("streaming_enabled", False),
            content_filtering_enabled=data.get("content_filtering_enabled", True),
            memory_enabled=data.get("memory_enabled", False),
            authentication_required=data.get("authentication_required", False),
            callback_config=data.get("callback_config")
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert WorkflowConfiguration to a dictionary."""
        result = {
            "streaming_enabled": self.streaming_enabled,
            "content_filtering_enabled": self.content_filtering_enabled,
            "memory_enabled": self.memory_enabled,
            "authentication_required": self.authentication_required
        }
        if self.callback_config is not None:
            result["callback_config"] = self.callback_config
        return result


@dataclass
class NodeDefinition:
    """Represents a single node in a workflow."""
    
    id: str
    type: str
    component_type: str
    properties: Dict[str, Any]
    position: Dict[str, float]
    label: Optional[str] = None
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "NodeDefinition":
        """Create a NodeDefinition from a dictionary (MongoDB document)."""
        # Extract from nested 'data' field if present (MongoDB format)
        if "data" in data:
            node_data = data["data"]
            return cls(
                id=data.get("id", ""),
                type=data.get("type", "default"),
                component_type=node_data.get("componentType", ""),
                properties=node_data.get("properties", {}),
                position=data.get("position", {"x": 0, "y": 0}),
                label=node_data.get("label")
            )
        else:
            # Direct format
            return cls(
                id=data.get("id", ""),
                type=data.get("type", "default"),
                component_type=data.get("component_type", ""),
                properties=data.get("properties", {}),
                position=data.get("position", {"x": 0, "y": 0}),
                label=data.get("label")
            )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert NodeDefinition to a dictionary."""
        result = {
            "id": self.id,
            "type": self.type,
            "component_type": self.component_type,
            "properties": self.properties,
            "position": self.position
        }
        if self.label:
            result["label"] = self.label
        return result
    
    def validate(self) -> None:
        """Validate required fields."""
        if not self.id:
            raise ValueError("Node ID is required")
        if not self.type:
            raise ValueError("Node type is required")
        if not self.component_type:
            raise ValueError("Node component_type is required")
        if not isinstance(self.properties, dict):
            raise ValueError("Node properties must be a dictionary")
        if not isinstance(self.position, dict):
            raise ValueError("Node position must be a dictionary")


@dataclass
class EdgeDefinition:
    """Represents a connection between two nodes in a workflow."""
    
    id: str
    source: str
    source_handle: str
    target: str
    target_handle: str
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EdgeDefinition":
        """Create an EdgeDefinition from a dictionary (MongoDB document)."""
        return cls(
            id=data.get("id", ""),
            source=data.get("source", ""),
            source_handle=data.get("sourceHandle", ""),
            target=data.get("target", ""),
            target_handle=data.get("targetHandle", "")
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert EdgeDefinition to a dictionary."""
        return {
            "id": self.id,
            "source": self.source,
            "sourceHandle": self.source_handle,
            "target": self.target,
            "targetHandle": self.target_handle
        }
    
    def validate(self) -> None:
        """Validate required fields."""
        if not self.id:
            raise ValueError("Edge ID is required")
        if not self.source:
            raise ValueError("Edge source is required")
        if not self.source_handle:
            raise ValueError("Edge source_handle is required")
        if not self.target:
            raise ValueError("Edge target is required")
        if not self.target_handle:
            raise ValueError("Edge target_handle is required")


@dataclass
class WorkflowDefinition:
    """Represents a complete workflow definition."""
    
    id: str
    name: str
    description: str
    status: str
    nodes: List[NodeDefinition]
    edges: List[EdgeDefinition]
    team_id: str
    version: int
    created_by: Optional[str] = None
    created_at: Optional[str] = None
    last_modified_by: Optional[str] = None
    last_modified_at: Optional[str] = None
    configuration: WorkflowConfiguration = field(default_factory=WorkflowConfiguration)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "WorkflowDefinition":
        """Create a WorkflowDefinition from a dictionary (MongoDB document)."""
        # Parse nodes
        nodes = []
        for node_data in data.get("nodes", []):
            try:
                node = NodeDefinition.from_dict(node_data)
                # Validate the node before adding
                node.validate()
                nodes.append(node)
            except Exception as e:
                # Log warning but continue parsing other nodes
                print(f"Warning: Failed to parse node {node_data.get('id', 'unknown')}: {e}")
        
        # Parse edges
        edges = []
        for edge_data in data.get("edges", []):
            try:
                edge = EdgeDefinition.from_dict(edge_data)
                # Validate the edge before adding
                edge.validate()
                edges.append(edge)
            except Exception as e:
                # Log warning but continue parsing other edges
                print(f"Warning: Failed to parse edge {edge_data.get('id', 'unknown')}: {e}")
        
        # Handle MongoDB ObjectId conversion to string
        workflow_id = str(data.get("_id", data.get("id", "")))
        team_id = str(data.get("teamId", data.get("team_id", "")))
        created_by = str(data.get("createdBy", "")) if data.get("createdBy") else None
        last_modified_by = str(data.get("lastModifiedBy", "")) if data.get("lastModifiedBy") else None
        
        # Handle datetime conversion to string
        created_at = str(data.get("createdAt", "")) if data.get("createdAt") else None
        last_modified_at = str(data.get("lastModifiedAt", "")) if data.get("lastModifiedAt") else None
        
        # Parse configuration
        configuration = WorkflowConfiguration()
        if "configuration" in data:
            configuration = WorkflowConfiguration.from_dict(data["configuration"])
        
        return cls(
            id=workflow_id,
            name=data.get("name", ""),
            description=data.get("description", ""),
            status=data.get("status", ""),
            nodes=nodes,
            edges=edges,
            team_id=team_id,
            version=data.get("version", 1),
            created_by=created_by,
            created_at=created_at,
            last_modified_by=last_modified_by,
            last_modified_at=last_modified_at,
            configuration=configuration
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert WorkflowDefinition to a dictionary."""
        result = {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "status": self.status,
            "nodes": [node.to_dict() for node in self.nodes],
            "edges": [edge.to_dict() for edge in self.edges],
            "team_id": self.team_id,
            "version": self.version,
            "configuration": self.configuration.to_dict()
        }
        
        if self.created_by:
            result["created_by"] = self.created_by
        if self.created_at:
            result["created_at"] = self.created_at
        if self.last_modified_by:
            result["last_modified_by"] = self.last_modified_by
        if self.last_modified_at:
            result["last_modified_at"] = self.last_modified_at
        
        return result
    
    def to_json(self) -> str:
        """Convert WorkflowDefinition to JSON string."""
        return json.dumps(self.to_dict(), indent=2)
    
    @classmethod
    def from_json(cls, json_str: str) -> "WorkflowDefinition":
        """Create a WorkflowDefinition from a JSON string."""
        data = json.loads(json_str)
        return cls.from_dict(data)
    
    def validate(self) -> None:
        """Validate required fields and nested objects."""
        if not self.id:
            raise ValueError("Workflow ID is required")
        if not self.name:
            raise ValueError("Workflow name is required")
        if not self.description:
            raise ValueError("Workflow description is required")
        if not self.status:
            raise ValueError("Workflow status is required")
        if not isinstance(self.nodes, list):
            raise ValueError("Workflow nodes must be a list")
        if not isinstance(self.edges, list):
            raise ValueError("Workflow edges must be a list")
        if not self.team_id:
            raise ValueError("Workflow team_id is required")
        if not isinstance(self.version, int) or self.version < 1:
            raise ValueError("Workflow version must be a positive integer")
        
        # Validate all nodes
        for node in self.nodes:
            node.validate()
        
        # Validate all edges
        for edge in self.edges:
            edge.validate()
        
        # Validate edge references
        node_ids = {node.id for node in self.nodes}
        for edge in self.edges:
            if edge.source not in node_ids:
                raise ValueError(f"Edge {edge.id} references non-existent source node {edge.source}")
            if edge.target not in node_ids:
                raise ValueError(f"Edge {edge.id} references non-existent target node {edge.target}")
