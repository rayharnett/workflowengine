"""
Node Agent module for deterministic workflow step execution.

This module provides a custom BaseAgent subclass that executes node executors
exactly once, providing predictable and deterministic workflow step execution.
Unlike LlmAgent which uses LLM reasoning to decide tool execution, NodeAgent
executes its executor directly and yields a completion event.

Following the ADK Custom Agent pattern from the documentation:
- Inherits from BaseAgent
- Implements _run_async_impl() as an AsyncGenerator
- Yields events for completion signaling
- Uses session state for data passing between agents
"""

from typing import Any, Dict, Optional, AsyncGenerator
import logging

# Import ADK components with error handling
try:
    from google.adk.agents import BaseAgent
    from google.adk.agents.invocation_context import InvocationContext
    from google.adk.events import Event, EventActions
    from google.genai.types import Content, Part
    ADK_AVAILABLE = True
except ImportError:
    # ADK not available - will be handled at runtime
    BaseAgent = object
    InvocationContext = Any
    Event = Any
    EventActions = Any
    Content = Any
    Part = Any
    ADK_AVAILABLE = False

from .node_executors import BaseNodeExecutor


logger = logging.getLogger(__name__)


class ToolContextWrapper:
    """
    Wrapper to provide a ToolContext-like interface from InvocationContext.
    
    Node executors expect a ToolContext with `state` attribute for session state access.
    This wrapper adapts InvocationContext to provide that interface.
    """
    
    def __init__(self, ctx: InvocationContext):
        """Initialize wrapper with InvocationContext."""
        self.ctx = ctx
    
    @property
    def state(self) -> Dict[str, Any]:
        """
        Get session state dictionary with write-through support.
        
        Returns a direct reference to ctx.session.state so that writes
        are immediately visible to downstream agents in SequentialAgent workflows.
        This follows ADK best practices for state management in tool contexts.
        """
        if hasattr(self.ctx, 'session') and self.ctx.session and hasattr(self.ctx.session, 'state'):
            return self.ctx.session.state
        # Fallback to empty dict for testing scenarios without session
        return {}
    
    @property
    def invocation_id(self) -> Optional[str]:
        """Get invocation ID."""
        return getattr(self.ctx, 'invocation_id', None)
    
    @property
    def session_id(self) -> Optional[str]:
        """Get session ID."""
        if hasattr(self.ctx, 'session') and self.ctx.session:
            return getattr(self.ctx.session, 'id', None)
        return None
    
    async def save_artifact(self, filename: str, content: bytes, content_type: str = None) -> str:
        """Save artifact using ADK artifact service."""
        if hasattr(self.ctx, 'artifact_service') and self.ctx.artifact_service:
            # Use ADK artifact service if available
            return await self.ctx.artifact_service.save_artifact(
                filename=filename,
                content=content,
                content_type=content_type
            )
        # Fallback: return a mock artifact ID
        logger.warning("No artifact service available, artifact not saved")
        return f"mock_artifact_{filename}"
    
    async def load_artifact(self, artifact_id: str) -> Optional[bytes]:
        """Load artifact using ADK artifact service."""
        if hasattr(self.ctx, 'artifact_service') and self.ctx.artifact_service:
            return await self.ctx.artifact_service.load_artifact(artifact_id)
        return None
    
    async def list_artifacts(self) -> list:
        """List artifacts using ADK artifact service."""
        if hasattr(self.ctx, 'artifact_service') and self.ctx.artifact_service:
            return await self.ctx.artifact_service.list_artifacts()
        return []


class NodeAgent(BaseAgent):
    """
    Custom agent for deterministic single execution of workflow nodes.
    
    Unlike LlmAgent which uses LLM reasoning to decide tool execution,
    NodeAgent executes its executor exactly once and yields a completion event.
    This provides predictable workflow step execution where each step runs
    exactly one time in sequence.
    
    Follows the ADK Custom Agent pattern:
    - Inherits from BaseAgent
    - Implements _run_async_impl() as an AsyncGenerator yielding Events
    - Uses ctx.session.state for data passing
    - Yields completion event with state_delta for output storage
    
    Attributes:
        executor: The node executor that performs the actual work
        node_id: Unique identifier for this workflow node
        node_type: Component type of the node (e.g., 'document-template-loader')
        properties: Node configuration properties from workflow definition
        output_key: Key used to store outputs in session state
        input_keys: List of state keys to read as inputs
    """
    
    # Pydantic model config to allow arbitrary types
    model_config = {"arbitrary_types_allowed": True}
    
    # Declare fields with proper Pydantic field types
    # Using Optional with defaults to avoid Pydantic assignment errors
    executor: Any = None  # BaseNodeExecutor type, but using Any for Pydantic
    node_id: str = ""
    node_type: str = ""
    properties: Dict[str, Any] = None
    workflow_name: str = ""
    output_key: str = ""
    input_keys: list = None
    
    def __init__(
        self,
        name: str,
        executor: BaseNodeExecutor,
        node_id: str,
        node_type: str,
        properties: Dict[str, Any],
        workflow_name: str,
        output_key: str,
        input_keys: Optional[list] = None,
        description: Optional[str] = None
    ):
        """
        Initialize the NodeAgent.
        
        Args:
            name: Agent name (used for identification and logging)
            executor: Node executor to run for this step
            node_id: Unique node identifier
            node_type: Component type of the node
            properties: Node configuration properties
            workflow_name: Name of the parent workflow
            output_key: Key to store outputs in session state
            input_keys: List of state keys to read as inputs
            description: Optional description for the agent
        """
        if not ADK_AVAILABLE:
            raise ImportError(
                "google-adk package is required for NodeAgent. "
                "Install it with: pip install google-adk"
            )
        
        # Initialize BaseAgent with fields including sub_agents (required for framework)
        # Following ADK pattern: Pydantic validates and assigns based on class annotations
        super().__init__(
            name=name,
            description=description or f"Execute {node_type} step: {node_id}",
            sub_agents=[],  # No sub-agents for NodeAgent - it directly executes
            executor=executor,
            node_id=node_id,
            node_type=node_type,
            properties=properties or {},
            workflow_name=workflow_name,
            output_key=output_key,
            input_keys=input_keys or []
        )
        
        # Log creation using module-level logger
        logger.info(
            f"Created NodeAgent for {node_id} (type: {node_type}, output_key: {output_key})"
        )
    
    def _prepare_inputs(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Prepare inputs for the executor from session state.
        
        Reads outputs from previous nodes stored in session state
        and prepares them as inputs for this node's executor.
        
        Args:
            state: Session state dictionary
            
        Returns:
            Dictionary of inputs for the executor
        """
        inputs = {}
        
        # Log state keys for debugging
        logger.debug(f"[{self.node_id}] Available state keys: {list(state.keys())}")
        logger.debug(f"[{self.node_id}] Input keys to look for: {self.input_keys}")
        
        # Read from specified input keys (these are output_keys from previous nodes)
        for key in self.input_keys:
            if key in state:
                data = state[key]
                logger.debug(f"[{self.node_id}] Found input key '{key}': type={type(data).__name__}")
                
                # If the data is a dict, merge its contents into inputs
                # This flattens the output from previous node into input for this node
                if isinstance(data, dict):
                    inputs.update(data)
                else:
                    # For non-dict data, use the key name without '_output' suffix
                    clean_key = key.replace('_output', '')
                    inputs[clean_key] = data
        
        # Also check for specific patterns based on node type (fallback)
        if self.node_type == "document-completion":
            # Need document_content - look for it directly or in template_loader output
            if "document_content" not in inputs:
                # Try to find template loader output
                for key in state.keys():
                    if "template_loader" in key and key.endswith("_output"):
                        data = state[key]
                        if isinstance(data, dict):
                            inputs.update(data)
                            logger.debug(f"[{self.node_id}] Found template loader output in '{key}'")
                            break
        
        elif self.node_type == "pdf-convert":
            # Need completed_document - look for it directly or in llm_completion output
            if "completed_document" not in inputs:
                # Try to find LLM completion output
                for key in state.keys():
                    if "llm_completion" in key and key.endswith("_output"):
                        data = state[key]
                        if isinstance(data, dict):
                            inputs.update(data)
                            logger.debug(f"[{self.node_id}] Found LLM completion output in '{key}'")
                            break
        
        logger.debug(f"[{self.node_id}] Prepared inputs: {list(inputs.keys())}")
        return inputs
    
    async def _run_async_impl(
        self, 
        ctx: InvocationContext
    ) -> AsyncGenerator[Event, None]:
        """
        Execute the node exactly once and yield completion event.
        
        This is the core method that provides deterministic single execution.
        Unlike LlmAgent which may call tools multiple times based on LLM reasoning,
        this method:
        1. Prepares inputs from session state
        2. Executes the node executor EXACTLY ONCE
        3. Stores outputs in session state
        4. Yields a completion event
        
        Args:
            ctx: ADK InvocationContext with session state and services
            
        Yields:
            Event signaling completion with outputs in state_delta
        """
        logger.critical(f"====== NODE AGENT {self.name} _run_async_impl() CALLED ======")
        logger.critical(f"====== Node ID: {self.node_id}, Type: {self.node_type} ======")
        logger.info(f"[{self.name}] Starting execution of node {self.node_id}")
        
        try:
            # Create ToolContext wrapper for executor compatibility
            tool_context = ToolContextWrapper(ctx)
            
            # Prepare inputs from session state
            inputs = self._prepare_inputs(ctx.session.state)
            
            logger.debug(
                f"[{self.name}] Executing {self.node_type} with inputs: {list(inputs.keys())}"
            )
            
            logger.critical(f"====== ABOUT TO CALL EXECUTOR for {self.name} ======")
            # Execute the node EXACTLY ONCE
            # This is the key difference from LlmAgent - no LLM decision loop
            outputs = await self.executor.execute(
                tool_context=tool_context,
                inputs=inputs,
                properties=self.properties
            )
            logger.critical(f"====== EXECUTOR RETURNED for {self.name} with outputs: {list(outputs.keys()) if outputs else 'None'} ======")
            
            logger.info(
                f"[{self.name}] Node {self.node_id} completed successfully"
            )
            logger.debug(f"[{self.name}] Outputs: {list(outputs.keys()) if outputs else 'None'}")
            
            # Store outputs in session state for next agent
            if outputs:
                ctx.session.state[self.output_key] = outputs
                
                # Also store with node_id pattern for edge-based lookup
                for key, value in outputs.items():
                    ctx.session.state[f"{self.node_id}.{key}"] = value
                
                # Log state update for debugging memory flow
                logger.debug(
                    f"[{self.name}] Updated session state with key '{self.output_key}'. "
                    f"Current state keys: {list(ctx.session.state.keys())}"
                )
            
            # Create completion summary
            summary = self._create_completion_summary(outputs)
            
            # Yield completion event
            # This signals to SequentialAgent that this step is done
            yield Event(
                author=self.name,
                content=Content(parts=[Part(text=summary)]),
                actions=EventActions(
                    state_delta={self.output_key: outputs} if outputs else None
                )
            )
            
            logger.info(f"[{self.name}] Workflow step complete for {self.node_id}")
            
        except Exception as e:
            logger.error(
                f"[{self.name}] Error executing node {self.node_id}: {e}",
                exc_info=True
            )
            
            # Yield error event
            error_message = f"Node {self.node_id} failed: {str(e)}"
            yield Event(
                author=self.name,
                content=Content(parts=[Part(text=error_message)]),
                actions=EventActions(
                    state_delta={"error": error_message, "failed_node": self.node_id}
                )
            )
            
            # Re-raise to signal failure to parent agent
            raise
    
    def _create_completion_summary(self, outputs: Dict[str, Any]) -> str:
        """
        Create a human-readable summary of the step completion.
        
        Args:
            outputs: Output data from the executor
            
        Returns:
            Summary string describing what was accomplished
        """
        if self.node_type == "trigger-simulation":
            return "Simulation trigger activated. Workflow execution started."
        
        elif self.node_type == "document-template-loader":
            if outputs:
                filename = outputs.get("template_metadata", {}).get("filename", "document")
                return f"Loaded document template: {filename}"
            return "Document template loaded successfully."
        
        elif self.node_type == "document-completion":
            if outputs:
                word_count = len(outputs.get("completed_document", "").split())
                return f"Document completed with AI-generated content ({word_count} words)."
            return "Document completed with AI-generated content."
        
        elif self.node_type == "pdf-convert":
            if outputs:
                output_path = outputs.get("output_path", outputs.get("pdf_path", "output.pdf"))
                return f"Document converted to PDF: {output_path}"
            return "Document converted to PDF format."
        
        else:
            return f"Completed {self.node_type} step: {self.node_id}"
