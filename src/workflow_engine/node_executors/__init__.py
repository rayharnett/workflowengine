"""
Node executors for workflow engine.

This module provides the base interface and implementations for executing
different types of workflow nodes (integration, transformation, LLM, etc.).
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
import logging

# Import ADK ToolContext
try:
    from google.adk.tools import ToolContext
    TOOLCONTEXT_AVAILABLE = True
except ImportError:
    # Fallback for when ADK is not installed
    ToolContext = Any
    TOOLCONTEXT_AVAILABLE = False

# Import data integrity checker
from ..data_integrity import DataIntegrityChecker

# Set up logger for node executors
logger = logging.getLogger(__name__)


class BaseNodeExecutor(ABC):
    """
    Abstract base class for all node executors.
    
    Each node type in a workflow (email-poll, transform, llm-prompt, etc.)
    has a corresponding executor that implements the execution logic.
    
    Executors are designed to work with ADK's tool system, receiving
    context and inputs, and returning outputs that flow to downstream nodes.
    """
    
    def __init__(self, node_id: str, component_type: str):
        """
        Initialize the base node executor.
        
        Args:
            node_id: Unique identifier for the node
            component_type: Type of component (e.g., "integration-email-poll")
        """
        self.node_id = node_id
        self.component_type = component_type
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
        
        # Data integrity checker (will be set by workflow engine)
        self.data_integrity_checker: Optional[DataIntegrityChecker] = None
    
    @abstractmethod
    async def execute(
        self,
        tool_context: ToolContext,
        inputs: Dict[str, Any],
        properties: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Execute the node logic.
        
        Args:
            tool_context: ADK ToolContext providing access to session state,
                         agent information, artifact operations, and other runtime context
            inputs: Input data from upstream nodes, keyed by input handle name
            properties: Node configuration properties from the workflow definition
        
        Returns:
            Dictionary of outputs keyed by output handle name
            
        Raises:
            NodeExecutionError: If execution fails
        """
        pass
    
    def _log_execution_start(
        self, 
        inputs: Dict[str, Any], 
        properties: Dict[str, Any],
        tool_context: Optional[ToolContext] = None
    ) -> None:
        """
        Log the start of node execution.
        
        Args:
            inputs: Input data for the node
            properties: Node properties
            tool_context: Optional ToolContext for invocation_id logging
        """
        invocation_info = ""
        if tool_context and hasattr(tool_context, 'invocation_id'):
            invocation_info = f" [invocation_id: {tool_context.invocation_id}]"
        
        self.logger.info(
            f"Starting execution of node {self.node_id} "
            f"(type: {self.component_type}){invocation_info}"
        )
        self.logger.debug(f"Node {self.node_id} inputs: {inputs}")
        self.logger.debug(f"Node {self.node_id} properties: {self._sanitize_properties(properties)}")
    
    def _log_execution_complete(
        self, 
        outputs: Dict[str, Any],
        tool_context: Optional[ToolContext] = None
    ) -> None:
        """
        Log the completion of node execution.
        
        Args:
            outputs: Output data from the node
            tool_context: Optional ToolContext for invocation_id logging
        """
        invocation_info = ""
        if tool_context and hasattr(tool_context, 'invocation_id'):
            invocation_info = f" [invocation_id: {tool_context.invocation_id}]"
        
        self.logger.info(f"Completed execution of node {self.node_id}{invocation_info}")
        self.logger.debug(f"Node {self.node_id} outputs: {outputs}")
    
    def _log_execution_error(
        self, 
        error: Exception,
        tool_context: Optional[ToolContext] = None
    ) -> None:
        """
        Log an execution error.
        
        Args:
            error: The exception that occurred
            tool_context: Optional ToolContext for invocation_id logging
        """
        invocation_info = ""
        if tool_context and hasattr(tool_context, 'invocation_id'):
            invocation_info = f" [invocation_id: {tool_context.invocation_id}]"
        
        self.logger.error(
            f"Error executing node {self.node_id} "
            f"(type: {self.component_type}){invocation_info}: {error}",
            exc_info=True
        )
    
    def _sanitize_properties(self, properties: Dict[str, Any]) -> Dict[str, Any]:
        """
        Sanitize properties for logging by masking sensitive values.
        
        This prevents credentials and API keys from appearing in logs.
        
        Args:
            properties: Node properties to sanitize
            
        Returns:
            Sanitized copy of properties
        """
        sensitive_terms = {
            "password", "api_key", "apikey", "secret", "token",
            "credential", "credentials", "auth", "authorization"
        }
        
        sanitized = {}
        for key, value in properties.items():
            # Check if key contains sensitive terms (case-insensitive)
            key_lower = key.lower()
            if any(sensitive in key_lower for sensitive in sensitive_terms):
                sanitized[key] = "***REDACTED***"
            elif isinstance(value, dict):
                # Recursively sanitize nested dictionaries
                sanitized[key] = self._sanitize_properties(value)
            else:
                sanitized[key] = value
        
        return sanitized
    
    def _get_input(
        self,
        inputs: Dict[str, Any],
        key: str,
        default: Any = None,
        required: bool = False
    ) -> Any:
        """
        Safely retrieve an input value.
        
        Args:
            inputs: Input dictionary
            key: Key to retrieve
            default: Default value if key not found
            required: If True, raise error when key is missing
            
        Returns:
            The input value or default
            
        Raises:
            NodeExecutionError: If required input is missing
        """
        if key not in inputs:
            if required:
                raise NodeExecutionError(
                    self.node_id,
                    f"Required input '{key}' is missing"
                )
            return default
        
        return inputs[key]
    
    def _get_property(
        self,
        properties: Dict[str, Any],
        key: str,
        default: Any = None,
        required: bool = False
    ) -> Any:
        """
        Safely retrieve a property value.
        
        Args:
            properties: Properties dictionary
            key: Key to retrieve
            default: Default value if key not found
            required: If True, raise error when key is missing
            
        Returns:
            The property value or default
            
        Raises:
            NodeExecutionError: If required property is missing
        """
        if key not in properties:
            if required:
                raise NodeExecutionError(
                    self.node_id,
                    f"Required property '{key}' is missing"
                )
            return default
        
        return properties[key]
    
    async def _save_artifact(
        self,
        tool_context: ToolContext,
        filename: str,
        content: bytes,
        content_type: str = "application/octet-stream",
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Save binary data as an artifact using ToolContext.
        
        Requirement 1.3, 13.1: Use context.save_artifact() for binary data
        
        Args:
            tool_context: ADK ToolContext for artifact operations
            filename: Name for the artifact
            content: Binary content to save
            content_type: MIME type of the content
            metadata: Optional metadata dictionary
            
        Returns:
            Artifact ID
            
        Raises:
            NodeExecutionError: If save operation fails
        """
        try:
            self.logger.debug(
                f"Saving artifact: {filename} "
                f"({len(content)} bytes, type: {content_type})"
            )
            
            # ADK's save_artifact method signature may vary
            # Typically: save_artifact(filename, content, content_type=None, metadata=None)
            artifact_id = await tool_context.save_artifact(
                filename,
                content,
                content_type=content_type
            )
            
            self.logger.info(f"Saved artifact {filename} with ID: {artifact_id}")
            return artifact_id
            
        except Exception as error:
            self.logger.error(
                f"Failed to save artifact {filename}: {error}",
                exc_info=True
            )
            raise NodeExecutionError(
                self.node_id,
                f"Failed to save artifact {filename}: {error}",
                cause=error
            )
    
    async def _load_artifact(
        self,
        tool_context: ToolContext,
        artifact_id: str
    ) -> bytes:
        """
        Load binary data from an artifact using ToolContext.
        
        Requirement 1.4, 13.2: Use context.load_artifact() for loading artifacts
        
        Args:
            tool_context: ADK ToolContext for artifact operations
            artifact_id: ID of the artifact to load
            
        Returns:
            Binary content of the artifact
            
        Raises:
            NodeExecutionError: If load operation fails or artifact not found
        """
        try:
            self.logger.debug(f"Loading artifact: {artifact_id}")
            
            content = await tool_context.load_artifact(artifact_id)
            
            if content is None:
                raise NodeExecutionError(
                    self.node_id,
                    f"Artifact {artifact_id} not found or returned no content"
                )
            
            self.logger.info(
                f"Loaded artifact {artifact_id} ({len(content)} bytes)"
            )
            return content
            
        except NodeExecutionError:
            # Re-raise our own errors
            raise
        except Exception as error:
            self.logger.error(
                f"Failed to load artifact {artifact_id}: {error}",
                exc_info=True
            )
            raise NodeExecutionError(
                self.node_id,
                f"Failed to load artifact {artifact_id}: {error}",
                cause=error
            )
    
    async def _list_artifacts(
        self,
        tool_context: ToolContext,
        filter_pattern: Optional[str] = None
    ) -> list:
        """
        List available artifacts using ToolContext.
        
        Requirement 1.5, 13.3: Use context.list_artifacts() to discover artifacts
        
        Args:
            tool_context: ADK ToolContext for artifact operations
            filter_pattern: Optional pattern to filter artifacts
            
        Returns:
            List of artifact metadata dictionaries
            
        Raises:
            NodeExecutionError: If list operation fails
        """
        try:
            self.logger.debug("Listing artifacts")
            
            # ADK's list_artifacts method signature may vary
            artifacts = await tool_context.list_artifacts()
            
            # Apply filter if provided
            if filter_pattern and artifacts:
                import fnmatch
                artifacts = [
                    a for a in artifacts
                    if fnmatch.fnmatch(a.get("filename", ""), filter_pattern)
                ]
            
            self.logger.info(f"Found {len(artifacts)} artifacts")
            return artifacts
            
        except Exception as error:
            self.logger.error(
                f"Failed to list artifacts: {error}",
                exc_info=True
            )
            raise NodeExecutionError(
                self.node_id,
                f"Failed to list artifacts: {error}",
                cause=error
            )
    
    async def _search_memory(
        self,
        tool_context: ToolContext,
        query: str,
        workflow_id: Optional[str] = None,
        user_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Search memory for relevant context to enhance node execution.
        
        Requirement 8.2, 8.3, 19.1, 19.2, 19.3, 19.4, 19.5:
        - Check if memory is enabled
        - Search memory at the beginning of execute()
        - Include memory results in node input data
        - Handle memory search failures gracefully
        - Log memory search operations
        
        Args:
            tool_context: ADK ToolContext for memory operations
            query: Search query describing what context is needed
            workflow_id: Optional workflow ID for scoping
            user_id: Optional user ID for scoping
            
        Returns:
            Dictionary containing:
                - "enabled": Whether memory search was performed
                - "results": List of memory results (empty if disabled or failed)
                - "query": The query that was used
                - "error": Error message if search failed (None otherwise)
        """
        # Requirement 19.1: Check if memory is enabled
        memory_enabled = (
            hasattr(tool_context, 'memory_service') and 
            tool_context.memory_service is not None
        )
        
        if not memory_enabled:
            # Requirement 19.5: Skip memory search if disabled
            self.logger.debug(
                f"Memory service disabled for node {self.node_id}, skipping search"
            )
            return {
                "enabled": False,
                "results": [],
                "query": query,
                "error": None
            }
        
        try:
            # Requirement 19.1, 19.2: Log memory search operation
            self.logger.info(
                f"Searching memory for node {self.node_id}: query='{query}'"
            )
            
            # Requirement 8.2: Use context.search_memory() with a query
            # Note: The actual ADK API may vary, this follows the design doc
            if hasattr(tool_context, 'search_memory'):
                # Direct method on ToolContext
                results = await tool_context.search_memory(query)
            elif hasattr(tool_context.memory_service, 'search_workflow_memory'):
                # WorkflowMemoryService wrapper
                results = await tool_context.memory_service.search_workflow_memory(
                    query=query,
                    workflow_id=workflow_id or "unknown",
                    user_id=user_id or "unknown"
                )
            else:
                # Fallback: try generic search
                results = await tool_context.memory_service.search(query)
            
            # Requirement 19.3: Return results to include in node execution
            self.logger.info(
                f"Memory search for node {self.node_id} returned "
                f"{len(results) if results else 0} results"
            )
            
            return {
                "enabled": True,
                "results": results or [],
                "query": query,
                "error": None
            }
            
        except Exception as error:
            # Requirement 19.4: Handle memory search failures gracefully
            self.logger.error(
                f"Memory search failed for node {self.node_id}: {error}",
                exc_info=True
            )
            
            # Don't raise - continue execution without memory context
            return {
                "enabled": True,
                "results": [],
                "query": query,
                "error": str(error)
            }
    
    def set_data_integrity_checker(self, checker: Optional[DataIntegrityChecker]) -> None:
        """
        Set the data integrity checker for this node executor.
        
        Args:
            checker: DataIntegrityChecker instance or None to disable
        """
        self.data_integrity_checker = checker
        if checker:
            self.logger.debug(f"Data integrity checking enabled for node {self.node_id}")
        else:
            self.logger.debug(f"Data integrity checking disabled for node {self.node_id}")
    
    def _verify_input_integrity(
        self,
        inputs: Dict[str, Any],
        properties: Dict[str, Any],
        tool_context: Optional[ToolContext] = None
    ) -> None:
        """
        Verify the integrity of input data before node execution.
        
        This method creates an input checkpoint and validates data integrity
        to detect corruption or invalid data before processing begins.
        
        Args:
            inputs: Input data from upstream nodes
            properties: Node configuration properties
            tool_context: Optional ToolContext for additional metadata
        """
        if not self.data_integrity_checker:
            return
        
        try:
            # Create additional metadata from tool context
            additional_metadata = {}
            if tool_context:
                if hasattr(tool_context, 'invocation_id'):
                    additional_metadata['invocation_id'] = tool_context.invocation_id
                if hasattr(tool_context, 'session_id'):
                    additional_metadata['session_id'] = tool_context.session_id
            
            # Create input checkpoint
            checkpoint = self.data_integrity_checker.create_input_checkpoint(
                node_id=self.node_id,
                inputs=inputs,
                properties=properties,
                additional_metadata=additional_metadata
            )
            
            # Check for any integrity violations
            invalid_inputs = [
                key for key, valid in checkpoint.validation_results.items()
                if not valid
            ]
            
            if invalid_inputs:
                self.logger.warning(
                    f"Input integrity violations detected for node {self.node_id}: "
                    f"{invalid_inputs}"
                )
            
        except Exception as error:
            self.logger.error(
                f"Error during input integrity verification for node {self.node_id}: {error}",
                exc_info=True
            )
    
    def _verify_output_integrity(
        self,
        outputs: Dict[str, Any],
        execution_metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Verify the integrity of output data after node execution.
        
        This method creates an output checkpoint and validates data integrity
        to ensure the node produced valid, uncorrupted output data.
        
        Args:
            outputs: Output data produced by the node
            execution_metadata: Optional execution context metadata
        """
        if not self.data_integrity_checker:
            return
        
        try:
            # Create output checkpoint
            checkpoint = self.data_integrity_checker.create_output_checkpoint(
                node_id=self.node_id,
                outputs=outputs,
                execution_metadata=execution_metadata
            )
            
            # Check for any integrity violations
            invalid_outputs = [
                key for key, valid in checkpoint.validation_results.items()
                if not valid
            ]
            
            if invalid_outputs:
                self.logger.warning(
                    f"Output integrity violations detected for node {self.node_id}: "
                    f"{invalid_outputs}"
                )
            
        except Exception as error:
            self.logger.error(
                f"Error during output integrity verification for node {self.node_id}: {error}",
                exc_info=True
            )
    
    def _verify_data_transition(
        self,
        source_node_id: str,
        data_key: str,
        source_data: Any,
        received_data: Any
    ) -> bool:
        """
        Verify data integrity during transition from another node.
        
        This method compares data received from an upstream node with
        the expected data to detect corruption during data flow.
        
        Args:
            source_node_id: ID of the upstream node that produced the data
            data_key: Key identifying the data being transferred
            source_data: Original data from the source node
            received_data: Data received by this node
            
        Returns:
            True if data integrity is maintained, False otherwise
        """
        if not self.data_integrity_checker:
            return True  # Assume integrity if checking is disabled
        
        try:
            return self.data_integrity_checker.verify_data_transition(
                source_node_id=source_node_id,
                target_node_id=self.node_id,
                data_key=data_key,
                source_data=source_data,
                target_data=received_data
            )
        except Exception as error:
            self.logger.error(
                f"Error during data transition verification for node {self.node_id}: {error}",
                exc_info=True
            )
            return False


class NodeExecutionError(Exception):
    """
    Exception raised when node execution fails.
    
    This exception includes context about which node failed and why,
    enabling better error handling and logging.
    """
    
    def __init__(self, node_id: str, message: str, cause: Optional[Exception] = None):
        """
        Initialize the node execution error.
        
        Args:
            node_id: ID of the node that failed
            message: Error message describing the failure
            cause: Optional underlying exception that caused the failure
        """
        self.node_id = node_id
        self.message = message
        self.cause = cause
        
        full_message = f"Node {node_id} execution failed: {message}"
        if cause:
            full_message += f" (caused by: {cause})"
        
        super().__init__(full_message)


# Utility functions for common node operations

def merge_inputs(inputs: Dict[str, Any], merge_strategy: str = "last") -> Any:
    """
    Merge multiple inputs into a single value.
    
    This is used when multiple edges connect to the same input handle.
    
    Args:
        inputs: Dictionary of input values
        merge_strategy: Strategy for merging ("last", "first", "merge", "array")
            - "last": Use the last value
            - "first": Use the first value
            - "merge": Merge dictionaries (if all are dicts)
            - "array": Combine all values into an array
    
    Returns:
        Merged value
        
    Raises:
        ValueError: If merge strategy is invalid or incompatible with data
    """
    if not inputs:
        return None
    
    values = list(inputs.values())
    
    if merge_strategy == "last":
        return values[-1]
    elif merge_strategy == "first":
        return values[0]
    elif merge_strategy == "array":
        return values
    elif merge_strategy == "merge":
        # Only works if all values are dictionaries
        if not all(isinstance(v, dict) for v in values):
            raise ValueError("Cannot merge non-dictionary values")
        
        result = {}
        for value in values:
            result.update(value)
        return result
    else:
        raise ValueError(f"Unknown merge strategy: {merge_strategy}")


def extract_output_handle_data(
    session_state: Dict[str, Any],
    node_id: str,
    output_handle: str
) -> Any:
    """
    Extract data from session state for a specific node output.
    
    Session state keys follow the pattern "nodeId.outputHandle".
    
    Args:
        session_state: ADK session state dictionary
        node_id: ID of the source node
        output_handle: Name of the output handle
    
    Returns:
        The output data, or None if not found
    """
    key = f"{node_id}.{output_handle}"
    return session_state.get(key)


def store_output_handle_data(
    session_state: Dict[str, Any],
    node_id: str,
    output_handle: str,
    data: Any
) -> None:
    """
    Store data in session state for a specific node output.
    
    Session state keys follow the pattern "nodeId.outputHandle".
    
    Args:
        session_state: ADK session state dictionary
        node_id: ID of the node producing output
        output_handle: Name of the output handle
        data: Data to store
    """
    key = f"{node_id}.{output_handle}"
    session_state[key] = data


# Import executors
from .transform_executor import TransformExecutor
from .condition_executor import ConditionExecutor
from .llm_prompt_executor import LLMPromptExecutor
from .email_poll_executor import EmailPollExecutor
from .email_send_executor import EmailSendExecutor
from .workday_fetch_executor import WorkdayFetchExecutor
from .pdf_convert_executor import PDFConvertExecutor
from .data_store_executor import DataStoreExecutor
from .manual_trigger_executor import ManualTriggerExecutor
from .simulation_trigger_executor import SimulationTriggerExecutor
from .document_template_loader_executor import DocumentTemplateLoaderExecutor
from .document_completion_executor import DocumentCompletionExecutor
from .ocr_executor import OCRExecutor

# Export public API
__all__ = [
    "BaseNodeExecutor",
    "NodeExecutionError",
    "merge_inputs",
    "extract_output_handle_data",
    "store_output_handle_data",
    "TransformExecutor",
    "ConditionExecutor",
    "LLMPromptExecutor",
    "EmailPollExecutor",
    "EmailSendExecutor",
    "WorkdayFetchExecutor",
    "PDFConvertExecutor",
    "DataStoreExecutor",
    "ManualTriggerExecutor",
    "SimulationTriggerExecutor",
    "DocumentTemplateLoaderExecutor",
    "DocumentCompletionExecutor",
    "OCRExecutor",
]
