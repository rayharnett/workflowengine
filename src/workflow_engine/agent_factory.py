"""
Agent Factory module for creating ADK agents from workflow definitions.
Dynamically creates agents with tools, callbacks, and flow control.
"""

from typing import Any, Dict, List, Optional, Callable
import logging

# Import ADK modules with error handling
try:
    from google.adk.agents import LlmAgent
    from google.adk.tools import FunctionTool
    ADK_AVAILABLE = True
except ImportError:
    # ADK not available - will be handled at runtime
    LlmAgent = None
    FunctionTool = None
    ADK_AVAILABLE = False

from .workflow_definition import WorkflowDefinition, NodeDefinition
from .config import LLMConfig
from .llm_factory import LLMFactory
from .flow_controller import ExecutionGraph
from .callback_manager import CallbackManager, CallbackConfig
from .node_executors import (
    BaseNodeExecutor,
    TransformExecutor,
    ConditionExecutor,
    LLMPromptExecutor,
    EmailPollExecutor,
    EmailSendExecutor,
    WorkdayFetchExecutor,
    ManualTriggerExecutor,
    SimulationTriggerExecutor,
    PDFConvertExecutor,
    DataStoreExecutor,
    DocumentTemplateLoaderExecutor,
    DocumentCompletionExecutor,
)


logger = logging.getLogger(__name__)


class AgentFactory:
    """
    Factory class for creating ADK agents from workflow definitions.
    
    Transforms declarative workflow JSON into executable ADK agents with:
    - Tools for each node type
    - Callbacks for flow control
    - LLM model configuration
    """
    
    # Mapping of component types to executor classes
    EXECUTOR_MAP: Dict[str, type] = {
        "data-transform": TransformExecutor,
        "control-condition": ConditionExecutor,
        "llm-prompt": LLMPromptExecutor,
        "integration-email-poll": EmailPollExecutor,
        "integration-email-send": EmailSendExecutor,
        "integration-workday-fetch": WorkdayFetchExecutor,
        "trigger-manual": ManualTriggerExecutor,
        "trigger-simulation": SimulationTriggerExecutor,
        "pdf-convert": PDFConvertExecutor,
        "document-convert-pdf": PDFConvertExecutor,  # Alternative naming for PDF conversion
        "integration-pdf-convert": PDFConvertExecutor,  # Integration-style naming
        "data-store": DataStoreExecutor,
        "document-template-loader": DocumentTemplateLoaderExecutor,
        "document-completion": DocumentCompletionExecutor,
    }
    
    def __init__(
        self,
        llm_config: LLMConfig,
        callback_manager: Optional[CallbackManager] = None,
        data_integrity_checker: Optional[Any] = None
    ):
        """
        Initialize the agent factory.
        
        Args:
            llm_config: Configuration for the LLM provider
            callback_manager: Optional CallbackManager instance for registering callbacks
            data_integrity_checker: Optional DataIntegrityChecker for node executors
        """
        self.llm_config = llm_config
        self.callback_manager = callback_manager
        self.data_integrity_checker = data_integrity_checker
        self.logger = logging.getLogger(f"{__name__}.AgentFactory")
    
    async def create_agent(self, workflow: WorkflowDefinition):
        """
        Create an ADK agent from a workflow definition.
        
        This method:
        1. Creates an LLM instance based on configuration
        2. Builds tools for each workflow node
        3. Sets up callbacks for flow control
        4. Configures the agent with workflow metadata
        
        Args:
            workflow: The workflow definition to convert into an agent
            
        Returns:
            Configured LlmAgent instance ready for execution
            
        Raises:
            ValueError: If workflow is invalid or contains unsupported node types
            ImportError: If google-adk is not installed
        """
        if not ADK_AVAILABLE:
            raise ImportError(
                "google-adk package is required for agent creation. "
                "Install it with: pip install google-adk"
            )
        
        self.logger.info(f"Creating agent for workflow: {workflow.name} (ID: {workflow.id})")
        
        # Validate workflow before creating agent
        workflow.validate()
        
        # Create LLM instance
        llm = LLMFactory.create_llm(self.llm_config)
        
        # Build execution graph for flow control
        execution_graph = ExecutionGraph(workflow.edges)
        
        # Create tools for workflow nodes
        tools = self._create_tools_for_nodes(workflow.nodes, execution_graph)
        
        # Create callbacks for agent lifecycle
        callbacks = self._create_callbacks(workflow, execution_graph)
        
        # Register CallbackManager callbacks if available
        if self.callback_manager:
            self.logger.info("Registering CallbackManager callbacks")
            
            # Register model callbacks
            callbacks["before_model_callback"] = self.callback_manager.before_model_callback
            callbacks["after_model_callback"] = self.callback_manager.after_model_callback
            
            # Register tool callbacks
            callbacks["before_tool_callback"] = self.callback_manager.before_tool_callback
            callbacks["after_tool_callback"] = self.callback_manager.after_tool_callback
            
            # Override agent callbacks with CallbackManager versions
            # We'll wrap them to preserve workflow-specific logic
            original_before_agent = callbacks.get("before_agent_callback")
            original_after_agent = callbacks.get("after_agent_callback")
            
            async def combined_before_agent(callback_context, agent_input):
                """Combined before_agent callback."""
                # Run workflow-specific callback first
                if original_before_agent:
                    result = await original_before_agent(callback_context, agent_input)
                    if result is not None:
                        agent_input = result
                
                # Run CallbackManager callback
                result = await self.callback_manager.before_agent_callback(
                    callback_context,
                    agent_input
                )
                return result
            
            async def combined_after_agent(callback_context, agent_output):
                """Combined after_agent callback."""
                # Run CallbackManager callback first
                result = await self.callback_manager.after_agent_callback(
                    callback_context,
                    agent_output
                )
                if result is not None:
                    agent_output = result
                
                # Run workflow-specific callback
                if original_after_agent:
                    result = await original_after_agent(callback_context, agent_output)
                    if result is not None:
                        agent_output = result
                
                return agent_output
            
            callbacks["before_agent_callback"] = combined_before_agent
            callbacks["after_agent_callback"] = combined_after_agent
        
        # Generate workflow instructions
        system_instructions = self._create_workflow_instructions(
            workflow,
            execution_graph,
            tools
        )
        self.logger.debug(f"Generated system instructions: {system_instructions}")

        # Build the agent
        agent = LlmAgent(
            name=self._sanitize_agent_name(workflow.name),
            model=llm,
            description=workflow.description,
            instruction=system_instructions,
            tools=tools,
            **callbacks  # Unpack callback functions
        )
        
        self.logger.info(
            f"Successfully created agent '{workflow.name}' with "
            f"{len(tools)} tools and {len(callbacks)} callbacks"
        )
        
        return agent
    
    def _create_tools_for_nodes(
        self,
        nodes: List[NodeDefinition],
        execution_graph: ExecutionGraph
    ) -> List[FunctionTool]:
        """
        Create ADK tools for workflow nodes.
        
        Each node that requires tool execution (integration, transform, LLM)
        gets converted into a FunctionTool that can be called by the agent.
        
        Args:
            nodes: List of node definitions from the workflow
            execution_graph: Execution graph for data flow
            
        Returns:
            List of FunctionTool instances
        """
        tools = []
        
        for node in nodes:
            # Skip nodes that don't need tools (e.g., pure control flow)
            if not self._node_needs_tool(node):
                continue
            
            # Get the executor class for this node type
            executor_class = self.EXECUTOR_MAP.get(node.component_type)
            
            if not executor_class:
                self.logger.warning(
                    f"No executor found for node type '{node.component_type}' "
                    f"(node ID: {node.id}). Skipping tool creation."
                )
                continue
            
            # Create executor instance
            executor = executor_class(node.id, node.component_type)
            
            # Set data integrity checker if available
            if self.data_integrity_checker and hasattr(executor, 'set_data_integrity_checker'):
                executor.set_data_integrity_checker(self.data_integrity_checker)
            
            # Create tool function that wraps the executor
            tool_function = self._create_tool_function(node, executor, execution_graph)
            
            # Set function metadata for FunctionTool to extract
            tool_function.__name__ = self._get_tool_name(node)
            tool_function.__doc__ = self._get_tool_description(node)
            
            # Create FunctionTool (it extracts name and description from the function)
            tool = FunctionTool(func=tool_function)
            
            tools.append(tool)
            self.logger.debug(f"Created tool for node {node.id} ({node.component_type})")
        
        return tools
    
    def _node_needs_tool(self, node: NodeDefinition) -> bool:
        """
        Determine if a node requires a tool.
        
        Some nodes (like pure routing/control) may not need tools.
        
        Args:
            node: Node definition to check
            
        Returns:
            True if node needs a tool, False otherwise
        """
        # All nodes in our executor map need tools
        return node.component_type in self.EXECUTOR_MAP
    
    def _create_tool_function(
        self,
        node: NodeDefinition,
        executor: BaseNodeExecutor,
        execution_graph: ExecutionGraph
    ) -> Callable:
        """
        Create a tool function that wraps a node executor.
        
        The tool function:
        1. Retrieves inputs from session state based on edges
        2. Executes the node logic via the executor
        3. Stores outputs back to session state
        
        Args:
            node: Node definition
            executor: Executor instance for this node
            execution_graph: Execution graph for data flow
            
        Returns:
            Async function suitable for FunctionTool
        """
        async def tool_function(tool_context, **kwargs):
            """
            Tool function for node execution.
            
            Args:
                tool_context: ADK ToolContext with session state and services
                **kwargs: Additional arguments from LLM tool call
            """
            try:
                # Prepare inputs from session state based on edges
                inputs = self._prepare_node_inputs(
                    node.id,
                    execution_graph,
                    tool_context.state
                )
                
                # Debug logging
                self.logger.info(f"Node {node.id} prepared inputs: {list(inputs.keys())}")
                self.logger.info(f"Session state keys: {list(tool_context.state.keys()) if hasattr(tool_context.state, 'keys') else 'no keys method'}")
                
                # Execute the node
                outputs = await executor.execute(
                    tool_context=tool_context,
                    inputs=inputs,
                    properties=node.properties
                )
                
                # Store outputs in session state
                self._store_node_outputs(
                    node.id,
                    outputs,
                    tool_context.state
                )
                
                # Debug logging
                self.logger.info(f"Node {node.id} stored outputs: {list(outputs.keys())}")
                self.logger.info(f"Session state keys after storage: {list(tool_context.state.keys()) if hasattr(tool_context.state, 'keys') else 'no keys method'}")
                
                return outputs
                
            except Exception as e:
                self.logger.error(
                    f"Error executing tool for node {node.id}: {e}",
                    exc_info=True
                )
                raise
        
        return tool_function
    
    def _prepare_node_inputs(
        self,
        node_id: str,
        execution_graph: ExecutionGraph,
        session_state: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Prepare input data for a node from session state.
        
        Args:
            node_id: ID of the node to prepare inputs for
            execution_graph: Execution graph with edge mappings
            session_state: Current session state
            
        Returns:
            Dictionary of input data keyed by input handle
        """
        input_mapping = execution_graph.get_input_mapping(node_id)
        inputs = {}
        
        for target_handle, sources in input_mapping.items():
            if len(sources) == 1:
                # Single source - direct mapping
                source_node, source_handle = sources[0]
                state_key = f"{source_node}.{source_handle}"
                inputs[target_handle] = session_state.get(state_key)
            else:
                # Multiple sources - merge data
                merged_data = []
                for source_node, source_handle in sources:
                    state_key = f"{source_node}.{source_handle}"
                    if state_key in session_state:
                        merged_data.append(session_state[state_key])
                
                # Merge strategy: if all are dicts, merge them; otherwise create list
                if all(isinstance(d, dict) for d in merged_data):
                    merged = {}
                    for d in merged_data:
                        merged.update(d)
                    inputs[target_handle] = merged
                else:
                    inputs[target_handle] = merged_data
        
        return inputs
    
    def _store_node_outputs(
        self,
        node_id: str,
        outputs: Dict[str, Any],
        session_state: Dict[str, Any]
    ) -> None:
        """
        Store node outputs in session state.
        
        Args:
            node_id: ID of the node that produced outputs
            outputs: Dictionary of outputs keyed by output handle
            session_state: Session state to update
        """
        for output_handle, output_data in outputs.items():
            state_key = f"{node_id}.{output_handle}"
            session_state[state_key] = output_data
    
    def _sanitize_agent_name(self, name: str) -> str:
        """
        Sanitize a name to be a valid Python identifier for agent names.
        
        Agent names must start with a letter or underscore and contain only
        letters, digits, and underscores.
        
        Args:
            name: Original name
            
        Returns:
            Sanitized name that's a valid identifier
        """
        # Replace spaces and hyphens with underscores
        sanitized = name.replace(" ", "_").replace("-", "_")
        # Remove any other invalid characters
        sanitized = "".join(c if c.isalnum() or c == "_" else "_" for c in sanitized)
        # Ensure it starts with a letter or underscore
        if sanitized and not (sanitized[0].isalpha() or sanitized[0] == "_"):
            sanitized = f"agent_{sanitized}"
        # Ensure it's not empty
        if not sanitized:
            sanitized = "agent"
        return sanitized
    
    def _get_tool_name(self, node: NodeDefinition) -> str:
        """
        Generate a tool name for a node.
        
        Args:
            node: Node definition
            
        Returns:
            Tool name string
        """
        # Use node label if available, otherwise use ID
        base_name = node.label or node.id
        # Sanitize for tool name (alphanumeric and underscores)
        sanitized = "".join(c if c.isalnum() or c == "_" else "_" for c in base_name)
        return f"node_{sanitized}"
    
    def _get_tool_description(self, node: NodeDefinition) -> str:
        """
        Generate a tool description for a node.
        
        Args:
            node: Node definition
            
        Returns:
            Tool description string
        """
        label = node.label or node.id
        component_descriptions = {
            "trigger-simulation": "Trigger workflow execution for testing purposes",
            "document-template-loader": "Load a Word document template from filesystem and prepare it for processing",
            "document-completion": "Complete a document template using LLM by filling in placeholders with generated content",
            "pdf-convert": "Convert a completed Word document to PDF format",
            "llm-prompt": "Execute an LLM prompt with provided context",
            "data-transform": "Transform and process data between workflow steps"
        }
        
        specific_description = component_descriptions.get(node.component_type, f"Execute {node.component_type} operation")
        return f"{specific_description} (Node: {label})"
    
    def _create_workflow_instructions(
        self,
        workflow: WorkflowDefinition,
        execution_graph: ExecutionGraph,
        tools: List
    ) -> str:
        """
        Create comprehensive workflow orchestration instructions for the LLM agent.
        
        Args:
            workflow: Workflow definition
            execution_graph: Execution graph for dependencies
            tools: List of available tools
            
        Returns:
            System message with workflow orchestration instructions
        """
        # Handle single-node workflows (mini-workflows for individual nodes)
        if len(workflow.nodes) == 1:
            node = workflow.nodes[0]
            tool_name = tools[0].func.__name__ if tools and hasattr(tools[0], 'func') else 'unknown'
            
            instructions = f"""You are executing the "{workflow.name}" workflow.

You have one tool available: {tool_name}

TASK: Execute the tool ONCE and provide a summary of the results.

CRITICAL INSTRUCTIONS:
1. Call the tool {tool_name} EXACTLY ONCE with appropriate parameters
2. When the tool returns a result, summarize what was accomplished
3. Your response should be a brief summary of the tool execution results
4. Do NOT call the tool multiple times
5. Do NOT repeat the same action

Execute the tool once, then provide a summary of what was accomplished."""
            
            return instructions
        
        # Handle multi-node workflows (full workflow orchestration)
        # Get workflow execution order
        try:
            from .flow_controller import FlowController
            flow_controller = FlowController(workflow)
            execution_order = flow_controller.get_execution_order()
        except Exception:
            # Fallback to node order
            execution_order = [node.id for node in workflow.nodes]
        
        # Build tool mapping
        tool_mapping = {}
        for i, tool in enumerate(tools):
            if hasattr(tool, 'func') and hasattr(tool.func, '__name__'):
                tool_name = tool.func.__name__
                # Find corresponding node
                for node in workflow.nodes:
                    expected_tool_name = self._get_tool_name(node)
                    if tool_name == expected_tool_name:
                        tool_mapping[node.id] = tool_name
                        break
        
        # Create execution sequence description
        sequence_description = []
        for i, node_id in enumerate(execution_order):
            node = next((n for n in workflow.nodes if n.id == node_id), None)
            if node and node_id in tool_mapping:
                tool_name = tool_mapping[node_id]
                sequence_description.append(f"{i+1}. {tool_name}: {node.label or node_id}")
        
        # Build data flow description
        data_flow_description = []
        for edge in workflow.edges:
            source_node = next((n for n in workflow.nodes if n.id == edge.source), None)
            target_node = next((n for n in workflow.nodes if n.id == edge.target), None)
            if source_node and target_node:
                data_flow_description.append(
                    f"- {source_node.label or edge.source} → {target_node.label or edge.target}"
                )
        
        # Create a simple, direct instruction with explicit completion tracking
        tool_list = []
        for i, node_id in enumerate(execution_order):
            tool_name = tool_mapping.get(node_id, 'unknown')
            tool_list.append(f"{i+1}. {tool_name}")
        
        instructions = f"""You are executing the "{workflow.name}" workflow.

WORKFLOW STEPS (execute in exact order):
{chr(10).join(tool_list)}

EXECUTION PROTOCOL:
1. Execute step 1, then move to step 2
2. Execute step 2, then move to step 3  
3. Continue until all steps are complete
4. After the FINAL step, provide a summary and STOP

CRITICAL RULES:
- Execute each tool EXACTLY ONCE
- Do NOT repeat any tool calls
- Do NOT call the same tool multiple times
- Move to the next step immediately after each tool completes
- After completing ALL {len(tool_list)} steps, provide a final summary

BEGIN: Execute step 1 now."""

        return instructions
    
    def _create_callbacks(
        self,
        workflow: WorkflowDefinition,
        execution_graph: ExecutionGraph
    ) -> Dict[str, Callable]:
        """
        Create callback functions for agent lifecycle.
        
        Callbacks are used for:
        - Flow control (determining which nodes to execute next)
        - Logging and monitoring
        - State management
        
        Args:
            workflow: Workflow definition
            execution_graph: Execution graph for flow control
            
        Returns:
            Dictionary of callback functions keyed by callback type
        """
        callbacks = {}
        
        # Create before_agent callback for initialization
        async def before_agent_callback(*, callback_context, agent_input=None):
            """Initialize workflow execution."""
            self.logger.info(
                f"Starting workflow execution: {workflow.name} "
                f"(invocation: {callback_context.invocation_id})"
            )
            
            # Store workflow metadata in state
            callback_context.state["workflow_id"] = workflow.id
            callback_context.state["workflow_name"] = workflow.name
            callback_context.state["execution_start"] = callback_context.invocation_id
            
            # Identify start nodes
            start_nodes = execution_graph.get_start_nodes()
            callback_context.state["temp:start_nodes"] = start_nodes
            
            self.logger.debug(f"Workflow start nodes: {start_nodes}")
            
            return None  # Allow agent to proceed
        
        # Create after_agent callback for cleanup
        async def after_agent_callback(*, callback_context, agent_output=None):
            """Finalize workflow execution."""
            self.logger.info(
                f"Completed workflow execution: {workflow.name} "
                f"(invocation: {callback_context.invocation_id})"
            )
            
            # Log final state (sanitized)
            # State object may not have keys() method, try to access it safely
            try:
                if hasattr(callback_context.state, 'keys'):
                    final_state_keys = list(callback_context.state.keys())
                elif hasattr(callback_context.state, '__dict__'):
                    final_state_keys = list(callback_context.state.__dict__.keys())
                else:
                    final_state_keys = ["<state object>"]
                self.logger.debug(f"Final state keys: {final_state_keys}")
            except Exception as e:
                self.logger.debug(f"Could not log state keys: {e}")
            
            return None  # Use agent's output as-is
        
        callbacks["before_agent_callback"] = before_agent_callback
        callbacks["after_agent_callback"] = after_agent_callback
        
        return callbacks
