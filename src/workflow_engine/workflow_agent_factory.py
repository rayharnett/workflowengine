"""
Workflow Agent Factory module for creating ADK workflow agents.
Transforms workflow definitions into appropriate ADK workflow agents
(SequentialAgent, ParallelAgent, LoopAgent) based on workflow structure.
"""

from typing import Any, Dict, List, Optional, Union, Callable
from enum import Enum
import logging

# Import ADK modules with error handling
try:
    from google.adk.agents import LlmAgent, SequentialAgent, ParallelAgent, LoopAgent
    from google.adk.tools import AgentTool, FunctionTool
    ADK_AVAILABLE = True
except ImportError:
    # ADK not available - will be handled at runtime
    LlmAgent = None
    SequentialAgent = None
    ParallelAgent = None
    LoopAgent = None
    AgentTool = None
    FunctionTool = None
    ADK_AVAILABLE = False

from .workflow_definition import WorkflowDefinition, NodeDefinition
from .config import LLMConfig
from .agent_factory import AgentFactory
from .flow_controller import ExecutionGraph


logger = logging.getLogger(__name__)


class WorkflowType(Enum):
    """Enumeration of workflow execution patterns."""
    
    SEQUENTIAL = "sequential"  # Linear node execution
    PARALLEL = "parallel"      # Multiple parallel branches
    LOOP = "loop"              # Iterative with condition
    HYBRID = "hybrid"          # Mix of patterns
    SIMPLE = "simple"          # Single agent workflow


class WorkflowAgentFactory:
    """
    Factory class for creating ADK workflow agents from workflow definitions.
    
    Analyzes workflow structure and creates appropriate workflow agents:
    - SequentialAgent for linear workflows
    - ParallelAgent for concurrent execution
    - LoopAgent for iterative workflows
    - AgentTool for sub-workflows
    """
    
    def __init__(
        self,
        llm_config: LLMConfig,
        agent_factory: AgentFactory
    ):
        """
        Initialize the workflow agent factory.
        
        Args:
            llm_config: Configuration for the LLM provider
            agent_factory: AgentFactory instance for creating child agents
        """
        if not ADK_AVAILABLE:
            raise ImportError(
                "google-adk package is required for workflow agent creation. "
                "Install it with: pip install google-adk"
            )
        
        self.llm_config = llm_config
        self.agent_factory = agent_factory
        self.logger = logging.getLogger(f"{__name__}.WorkflowAgentFactory")
    
    async def create_workflow_agent(
        self,
        workflow: WorkflowDefinition
    ) -> Union[SequentialAgent, ParallelAgent, LoopAgent, LlmAgent]:
        """
        Create appropriate workflow agent based on workflow structure.
        
        Analyzes the workflow to determine its type and creates the
        corresponding ADK workflow agent.
        
        Args:
            workflow: The workflow definition to convert into an agent
            
        Returns:
            Configured workflow agent (SequentialAgent, ParallelAgent, 
            LoopAgent, or LlmAgent for simple workflows)
            
        Raises:
            ValueError: If workflow is invalid or unsupported
            ImportError: If google-adk is not installed
        """
        self.logger.info(
            f"Creating workflow agent for: {workflow.name} (ID: {workflow.id})"
        )
        
        # Validate workflow
        workflow.validate()
        
        # Analyze workflow structure to determine type
        workflow_type = self._analyze_workflow_structure(workflow)
        
        self.logger.info(f"Detected workflow type: {workflow_type.value}")
        
        # Create appropriate agent based on type
        if workflow_type == WorkflowType.SEQUENTIAL:
            return await self._create_sequential_agent(workflow)
        elif workflow_type == WorkflowType.PARALLEL:
            return await self._create_parallel_agent(workflow)
        elif workflow_type == WorkflowType.LOOP:
            return await self._create_loop_agent(workflow)
        elif workflow_type == WorkflowType.SIMPLE:
            # For simple workflows, use standard LlmAgent
            return await self.agent_factory.create_agent(workflow)
        else:  # HYBRID
            # For hybrid workflows, default to sequential with nested agents
            self.logger.warning(
                f"Hybrid workflow detected. Using sequential agent with "
                f"nested workflow agents for complex sections."
            )
            return await self._create_sequential_agent(workflow)
    
    def _analyze_workflow_structure(
        self,
        workflow: WorkflowDefinition
    ) -> WorkflowType:
        """
        Analyze workflow structure to determine workflow type.
        
        Examines the workflow graph to identify:
        - Sequential: Linear chain of nodes
        - Parallel: Multiple branches from a single node
        - Loop: Cycles in the graph (edges pointing back)
        - Hybrid: Mix of patterns
        - Simple: Single node or very simple structure
        
        Args:
            workflow: Workflow definition to analyze
            
        Returns:
            WorkflowType enum indicating the detected pattern
        """
        if len(workflow.nodes) == 0:
            raise ValueError("Workflow has no nodes")
        
        if len(workflow.nodes) == 1:
            return WorkflowType.SIMPLE
        
        # Build execution graph for analysis
        graph = ExecutionGraph(workflow.edges)
        
        # Check for loops (cycles in the graph)
        has_loop = self._detect_loop(workflow, graph)
        if has_loop:
            return WorkflowType.LOOP
        
        # Check for parallel branches
        has_parallel = self._detect_parallel_branches(workflow, graph)
        
        # Check if workflow is purely sequential
        is_sequential = self._is_sequential(workflow, graph)
        
        if is_sequential and not has_parallel:
            return WorkflowType.SEQUENTIAL
        elif has_parallel and not is_sequential:
            return WorkflowType.PARALLEL
        else:
            return WorkflowType.HYBRID
    
    def _detect_loop(
        self,
        workflow: WorkflowDefinition,
        graph: ExecutionGraph
    ) -> bool:
        """
        Detect if workflow contains loops (cycles).
        
        Uses DFS to detect back edges which indicate cycles.
        
        Args:
            workflow: Workflow definition
            graph: Execution graph
            
        Returns:
            True if loops detected, False otherwise
        """
        visited = set()
        rec_stack = set()
        
        def has_cycle(node_id: str) -> bool:
            """DFS helper to detect cycles."""
            visited.add(node_id)
            rec_stack.add(node_id)
            
            # Check all neighbors by examining all edges from this node
            for edge in workflow.edges:
                if edge.source == node_id:
                    next_node = edge.target
                    if next_node not in visited:
                        if has_cycle(next_node):
                            return True
                    elif next_node in rec_stack:
                        # Back edge found - cycle detected
                        return True
            
            rec_stack.remove(node_id)
            return False
        
        # Check from all nodes (not just start nodes, to catch disconnected cycles)
        for node in workflow.nodes:
            if node.id not in visited:
                if has_cycle(node.id):
                    return True
        
        return False
    
    def _detect_parallel_branches(
        self,
        workflow: WorkflowDefinition,
        graph: ExecutionGraph
    ) -> bool:
        """
        Detect if workflow has parallel branches.
        
        A parallel branch exists when a node has multiple outgoing edges
        to different nodes (not just conditional branches).
        
        Args:
            workflow: Workflow definition
            graph: Execution graph
            
        Returns:
            True if parallel branches detected, False otherwise
        """
        for node in workflow.nodes:
            # Count unique target nodes from this node
            target_nodes = set()
            
            # Check all possible output handles
            for output_handle in ["output", "true", "false", "result", "success", "error"]:
                next_nodes = graph.get_next_nodes(node.id, output_handle)
                target_nodes.update(next_nodes)
            
            # If a node has more than 2 targets, it's likely parallel
            # (2 targets could be conditional branching)
            if len(target_nodes) > 2:
                return True
            
            # Also check if multiple edges go to same target (parallel paths)
            if len(target_nodes) == 2:
                # Check if this is a condition node (has true/false outputs)
                is_condition = node.component_type == "control-condition"
                if not is_condition:
                    # Non-condition node with 2+ outputs suggests parallel
                    return True
        
        return False
    
    def _is_sequential(
        self,
        workflow: WorkflowDefinition,
        graph: ExecutionGraph
    ) -> bool:
        """
        Check if workflow is purely sequential (linear chain).
        
        A sequential workflow has:
        - Each node (except last) has exactly one successor
        - Each node (except first) has exactly one predecessor
        
        Args:
            workflow: Workflow definition
            graph: Execution graph
            
        Returns:
            True if workflow is sequential, False otherwise
        """
        for node in workflow.nodes:
            # Count predecessors
            dependencies = graph.get_dependencies(node.id)
            
            # Count successors
            successors = set()
            for output_handle in ["output", "true", "false", "result", "success", "error"]:
                next_nodes = graph.get_next_nodes(node.id, output_handle)
                successors.update(next_nodes)
            
            # Check if node has multiple predecessors or successors
            # (allowing for start/end nodes)
            if len(dependencies) > 1 or len(successors) > 1:
                return False
        
        return True
    
    async def _create_sequential_agent(
        self,
        workflow: WorkflowDefinition
    ) -> SequentialAgent:
        """
        Create SequentialAgent for linear workflows.
        
        Creates child agents for each node and orchestrates them
        in sequence using SequentialAgent.
        
        Args:
            workflow: Workflow definition
            
        Returns:
            Configured SequentialAgent
        """
        self.logger.info(f"Creating SequentialAgent for workflow: {workflow.name}")
        
        # Build execution graph to determine order
        graph = ExecutionGraph(workflow.edges)
        
        # Get topological order for sequential execution
        try:
            from .flow_controller import FlowController
            flow_controller = FlowController(workflow)
            execution_order = flow_controller.get_execution_order()
        except ValueError as e:
            self.logger.error(f"Failed to determine execution order: {e}")
            # Fallback: use nodes in definition order
            execution_order = [node.id for node in workflow.nodes]
        
        # Create child agents for each node
        child_agents = []
        for node_id in execution_order:
            node = next((n for n in workflow.nodes if n.id == node_id), None)
            if not node:
                continue
            
            # Create a mini-workflow for this node
            child_agent = await self._create_node_agent(node, workflow)
            child_agents.append(child_agent)
        
        # Create SequentialAgent
        # Sanitize the name to be a valid Python identifier
        sanitized_name = self.agent_factory._sanitize_agent_name(f"{workflow.name}_sequential")
        sequential_agent = SequentialAgent(
            name=sanitized_name,
            description=f"Sequential execution of workflow: {workflow.description}",
            sub_agents=child_agents
        )
        
        self.logger.info(
            f"Created SequentialAgent with {len(child_agents)} child agents"
        )
        
        return sequential_agent
    
    async def _create_parallel_agent(
        self,
        workflow: WorkflowDefinition
    ) -> ParallelAgent:
        """
        Create ParallelAgent for concurrent workflows.
        
        Identifies parallel branches and creates child agents
        that can execute concurrently.
        
        Args:
            workflow: Workflow definition
            
        Returns:
            Configured ParallelAgent
        """
        self.logger.info(f"Creating ParallelAgent for workflow: {workflow.name}")
        
        # Create child agents for each node
        # In a true parallel workflow, all nodes could potentially run concurrently
        child_agents = []
        for node in workflow.nodes:
            child_agent = await self._create_node_agent(node, workflow)
            child_agents.append(child_agent)
        
        # Create ParallelAgent
        # Sanitize the name to be a valid Python identifier
        sanitized_name = self.agent_factory._sanitize_agent_name(f"{workflow.name}_parallel")
        
        parallel_agent = ParallelAgent(
            name=sanitized_name,
            description=f"Parallel execution of workflow: {workflow.description}",
            sub_agents=child_agents
        )
        
        self.logger.info(
            f"Created ParallelAgent with {len(child_agents)} child agents"
        )
        
        return parallel_agent
    
    async def _create_loop_agent(
        self,
        workflow: WorkflowDefinition
    ) -> LoopAgent:
        """
        Create LoopAgent for iterative workflows.
        
        Creates a loop agent that repeats execution based on
        workflow conditions.
        
        Args:
            workflow: Workflow definition
            
        Returns:
            Configured LoopAgent
        """
        self.logger.info(f"Creating LoopAgent for workflow: {workflow.name}")
        
        # Find condition nodes that control the loop
        condition_nodes = [
            node for node in workflow.nodes
            if node.component_type == "control-condition"
        ]
        
        # Create child agent for the loop body
        # For now, create a sequential agent for all nodes
        child_agent = await self._create_sequential_agent(workflow)
        
        # Define loop condition function
        def loop_condition(state: Dict[str, Any]) -> bool:
            """
            Determine if loop should continue.
            
            Checks state for loop control variables set by condition nodes.
            """
            # Check if any condition node set a "continue_loop" flag
            for node in condition_nodes:
                continue_key = f"{node.id}.continue_loop"
                if continue_key in state:
                    return state[continue_key]
            
            # Default: check for iteration count
            iteration_count = state.get("loop_iteration", 0)
            max_iterations = state.get("max_iterations", 10)
            
            return iteration_count < max_iterations
        
        # Create LoopAgent
        loop_agent = LoopAgent(
            name=f"{workflow.name}_loop",
            description=f"Iterative execution of workflow: {workflow.description}",
            agent=child_agent,
            condition=loop_condition
        )
        
        self.logger.info("Created LoopAgent with condition function")
        
        return loop_agent
    
    async def _create_node_agent(
        self,
        node: NodeDefinition,
        workflow: WorkflowDefinition
    ) -> LlmAgent:
        """
        Create an LlmAgent for a single workflow node.
        
        This creates a mini-agent that can execute the node's logic
        as part of a larger workflow agent.
        
        Args:
            node: Node definition
            workflow: Parent workflow definition
            
        Returns:
            Configured LlmAgent for the node
        """
        # Create a mini-workflow with just this node
        from .workflow_definition import WorkflowDefinition
        
        mini_workflow = WorkflowDefinition(
            id=f"{workflow.id}_{node.id}",
            name=f"{workflow.name}_{node.id}",
            description=node.label or f"Node {node.id}",
            status="active",
            nodes=[node],
            edges=[],  # No edges for single node
            team_id=workflow.team_id,
            version=workflow.version,
            configuration=workflow.configuration
        )
        
        # Use AgentFactory to create agent for this mini-workflow
        agent = await self.agent_factory.create_agent(mini_workflow)
        
        return agent
    
    async def _wrap_subworkflow_as_agent_tool(
        self,
        node: NodeDefinition,
        subworkflow: WorkflowDefinition
    ) -> AgentTool:
        """
        Wrap a sub-workflow as an AgentTool.
        
        This enables multi-agent systems where sub-workflows
        can be invoked as tools by parent agents.
        
        Args:
            node: Node definition representing the sub-workflow
            subworkflow: The sub-workflow definition
            
        Returns:
            AgentTool wrapping the sub-workflow agent
        """
        self.logger.info(
            f"Wrapping sub-workflow {subworkflow.name} as AgentTool for node {node.id}"
        )
        
        # Create agent for the sub-workflow
        subworkflow_agent = await self.create_workflow_agent(subworkflow)
        
        # Create AgentTool with the sub-workflow agent
        agent_tool = AgentTool(
            name=f"subworkflow_{node.id}",
            description=f"Execute sub-workflow: {subworkflow.description}",
            agent=subworkflow_agent
        )
        
        self.logger.info(f"Created AgentTool for sub-workflow {subworkflow.name}")
        
        return agent_tool
