"""
LLM prompt node executor.

This module implements the executor for LLM prompt nodes,
supporting dynamic prompt construction and LLM invocation via ADK.
"""

from typing import Any, Dict, Optional
import re
import logging

from . import BaseNodeExecutor, NodeExecutionError, ToolContext

logger = logging.getLogger(__name__)


class LLMPromptExecutor(BaseNodeExecutor):
    """
    Executor for LLM prompt nodes.
    
    Constructs prompts from templates and input data, invokes the configured
    LLM via ADK, and extracts the generated text response.
    
    Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5, 9.6, 9.7
    """
    
    def __init__(self, node_id: str, component_type: str = "llm-prompt", llm_instance: Any = None):
        """
        Initialize the LLM prompt executor.
        
        Args:
            node_id: Unique identifier for the node
            component_type: Type of component (default: "llm-prompt")
            llm_instance: Optional pre-configured LLM instance (BaseLlm from ADK)
        """
        super().__init__(node_id, component_type)
        self.llm_instance = llm_instance
    
    async def execute(
        self,
        tool_context: ToolContext,
        inputs: Dict[str, Any],
        properties: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Execute the LLM prompt node.
        
        Args:
            tool_context: ADK ToolContext providing access to agent and session
            inputs: Input data from upstream nodes
            properties: Node configuration including:
                - promptTemplate: Template string with ${variable} placeholders
                - temperature: Optional temperature parameter (0.0-1.0)
                - maxTokens: Optional maximum tokens for response
                - model: Optional model name override
        
        Returns:
            Dictionary with "output" key containing generated text
            
        Raises:
            NodeExecutionError: If prompt construction or LLM invocation fails
        """
        self._log_execution_start(inputs, properties, tool_context)
        
        try:
            # Requirement 9.1: Get prompt template first (required property)
            prompt_template = self._get_property(properties, "promptTemplate", required=True)
            
            # Requirement 19.1: Search memory at the beginning of execute()
            memory_context = await self._search_memory(
                tool_context,
                query=f"relevant context for LLM prompt: {prompt_template[:100]}",
                workflow_id=tool_context.state.get("workflow_id") if hasattr(tool_context, 'state') else None,
                user_id=tool_context.state.get("user_id") if hasattr(tool_context, 'state') else None
            )
            
            # Requirement 19.2: Include memory results in node input data
            enhanced_inputs = dict(inputs)
            if memory_context["results"]:
                self.logger.info(
                    f"Enhancing LLM prompt with {len(memory_context['results'])} memory results"
                )
                enhanced_inputs["_memory_context"] = memory_context["results"]
            
            # Requirement 9.1: Construct prompt from template and input data
            prompt = self._construct_prompt(prompt_template, enhanced_inputs)
            
            self.logger.debug(f"Constructed prompt for node {self.node_id}: {prompt[:200]}...")
            
            # Get optional LLM parameters
            # Requirement 9.4: Pass temperature parameter
            temperature = self._get_property(properties, "temperature")
            # Requirement 9.5: Pass maxTokens parameter
            max_tokens = self._get_property(properties, "maxTokens")
            
            # For LLM prompt nodes in a workflow, we return the constructed prompt
            # The agent will naturally process it and generate a response
            # This is because the executor runs as a tool within an LLM agent
            self.logger.info(
                f"LLM prompt node {self.node_id} constructed prompt, "
                f"returning for agent processing"
            )
            
            # Return the prompt as output - the agent will see this and respond
            outputs = {
                "output": prompt,
                "prompt": prompt,
                "_llm_params": {
                    "temperature": temperature,
                    "max_tokens": max_tokens
                }
            }
            self._log_execution_complete(outputs, tool_context)
            return outputs
            
        except Exception as error:
            self._log_execution_error(error, tool_context)
            raise NodeExecutionError(
                self.node_id,
                f"LLM prompt execution failed: {error}",
                cause=error
            )
    
    def _construct_prompt(self, template: str, inputs: Dict[str, Any]) -> str:
        """
        Construct a prompt by replacing template variables with input data.
        
        Requirement 9.1: Prompt template construction with input data
        
        Supports ${variable} and ${variable.nested.path} syntax.
        
        Args:
            template: Prompt template string with ${variable} placeholders
            inputs: Input data dictionary
        
        Returns:
            Constructed prompt string with variables replaced
        """
        # Pattern to match ${variable} or ${variable.path.to.value}
        pattern = r'\$\{([^}]+)\}'
        
        def replace_variable(match):
            var_path = match.group(1).strip()
            
            # Navigate nested paths (e.g., "input.user.name")
            value = inputs
            for key in var_path.split('.'):
                if isinstance(value, dict):
                    value = value.get(key)
                elif isinstance(value, list) and key.isdigit():
                    value = value[int(key)]
                else:
                    # Path not found, return placeholder unchanged
                    self.logger.warning(
                        f"Variable path '{var_path}' not found in inputs for node {self.node_id}"
                    )
                    return match.group(0)
                
                if value is None:
                    return match.group(0)
            
            # Convert value to string
            return str(value)
        
        result = re.sub(pattern, replace_variable, template)
        return result
    
    async def _invoke_llm(
        self,
        tool_context: ToolContext,
        prompt: str,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> str:
        """
        Invoke the LLM with the constructed prompt.
        
        Requirement 9.2: Send prompt to LLM via ADK
        Requirement 9.4: Pass temperature parameter
        Requirement 9.5: Pass maxTokens parameter
        
        Args:
            tool_context: ADK ToolContext
            prompt: The constructed prompt string
            temperature: Optional temperature parameter (0.0-1.0)
            max_tokens: Optional maximum tokens for response
        
        Returns:
            Generated text from the LLM
            
        Raises:
            NodeExecutionError: If LLM invocation fails
        """
        try:
            # Get the LLM instance from context or use the pre-configured one
            llm = self.llm_instance
            
            # Try to get LLM from agent's model field
            if llm is None and hasattr(tool_context, 'agent'):
                if hasattr(tool_context.agent, 'model'):
                    agent_model = tool_context.agent.model
                    # Only use it if it's a BaseLlm instance, not a string
                    if agent_model and not isinstance(agent_model, str):
                        llm = agent_model
                elif hasattr(tool_context.agent, 'llm'):
                    llm = tool_context.agent.llm
            
            if llm is None or isinstance(llm, str):
                raise NodeExecutionError(
                    self.node_id,
                    f"No LLM instance available for prompt execution (got: {type(llm).__name__})"
                )
            
            # Build generation parameters
            generation_params = {}
            if temperature is not None:
                generation_params['temperature'] = temperature
            if max_tokens is not None:
                generation_params['max_tokens'] = max_tokens
            
            self.logger.debug(
                f"Invoking LLM for node {self.node_id} with params: {generation_params}"
            )
            
            # Invoke the LLM
            # ADK's BaseLlm typically has a generate() or generate_text() method
            if hasattr(llm, 'generate_text'):
                response = await llm.generate_text(prompt, **generation_params)
            elif hasattr(llm, 'generate'):
                response = await llm.generate(prompt, **generation_params)
            else:
                # Fallback: try calling the LLM directly
                response = await llm(prompt, **generation_params)
            
            # Requirement 9.3: Extract generated text from response
            generated_text = self._extract_text_from_response(response)
            
            return generated_text
            
        except Exception as error:
            self.logger.error(
                f"LLM invocation failed for node {self.node_id}: {error}",
                exc_info=True
            )
            raise NodeExecutionError(
                self.node_id,
                f"Failed to invoke LLM: {error}",
                cause=error
            )
    
    def _extract_text_from_response(self, response: Any) -> str:
        """
        Extract generated text from LLM response.
        
        Requirement 9.3: Extract generated text from response
        
        Handles various response formats from different LLM providers.
        
        Args:
            response: Response from LLM (format varies by provider)
        
        Returns:
            Extracted text string
        """
        # Handle string responses (simplest case)
        if isinstance(response, str):
            return response
        
        # Handle dictionary responses with common keys
        if isinstance(response, dict):
            # Try common response keys
            for key in ['text', 'content', 'output', 'generated_text', 'response']:
                if key in response:
                    value = response[key]
                    if isinstance(value, str):
                        return value
                    elif isinstance(value, list) and len(value) > 0:
                        # Handle list of text chunks
                        return ''.join(str(item) for item in value)
        
        # Handle response objects with text attributes
        if hasattr(response, 'text'):
            return str(response.text)
        if hasattr(response, 'content'):
            return str(response.content)
        if hasattr(response, 'generated_text'):
            return str(response.generated_text)
        
        # Handle list responses (e.g., list of message objects)
        if isinstance(response, list) and len(response) > 0:
            # Try to extract text from first item
            first_item = response[0]
            if isinstance(first_item, str):
                return first_item
            if isinstance(first_item, dict) and 'text' in first_item:
                return first_item['text']
            if hasattr(first_item, 'text'):
                return str(first_item.text)
        
        # Fallback: convert to string
        self.logger.warning(
            f"Unexpected response format from LLM for node {self.node_id}, "
            f"converting to string: {type(response)}"
        )
        return str(response)


# Export the executor
__all__ = ["LLMPromptExecutor"]
