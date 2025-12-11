"""
Data transformation node executor.

This module implements the executor for data transformation nodes,
supporting JavaScript expressions, template strings, and JSONPath queries.
"""

from typing import Any, Dict
import re
import logging
from py_mini_racer import MiniRacer
from jsonpath_ng import parse as jsonpath_parse

from . import BaseNodeExecutor, NodeExecutionError, ToolContext

logger = logging.getLogger(__name__)


class TransformExecutor(BaseNodeExecutor):
    """
    Executor for data transformation nodes.
    
    Supports three transformation types:
    - javascript: Execute JavaScript expressions in a sandboxed environment
    - template: Replace template variables with input data values
    - jsonPath: Extract data using JSONPath queries
    
    Validates: Requirements 8.1, 8.2, 8.3, 8.4, 8.5
    """
    
    def __init__(self, node_id: str, component_type: str):
        """
        Initialize the transform executor.
        
        Args:
            node_id: Unique identifier for the node
            component_type: Type of component
        """
        super().__init__(node_id, component_type)
        self._js_context = None
    
    async def execute(
        self,
        tool_context: ToolContext,
        inputs: Dict[str, Any],
        properties: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Execute the transformation.
        
        Args:
            tool_context: ADK ToolContext providing access to state and context
            inputs: Input data from upstream nodes
            properties: Node configuration including:
                - transformType: "javascript", "template", or "jsonPath"
                - expression: The transformation expression/template/query
        
        Returns:
            Dictionary with "output" key containing transformed data
        """
        self._log_execution_start(inputs, properties, tool_context)
        
        # Requirement 19.1: Search memory at the beginning of execute()
        memory_context = await self._search_memory(
            tool_context,
            query=f"transformation context for node {self.node_id}",
            workflow_id=tool_context.state.get("workflow_id") if hasattr(tool_context, 'state') else None,
            user_id=tool_context.state.get("user_id") if hasattr(tool_context, 'state') else None
        )
        
        # Get the input data (typically from "input" handle)
        input_data = self._get_input(inputs, "input", default={})
        
        # Requirement 19.2: Include memory results in node input data
        if memory_context["results"]:
            self.logger.debug(
                f"Enhancing input data with {len(memory_context['results'])} memory results"
            )
            # Add memory context to input data if it's a dictionary
            if isinstance(input_data, dict):
                input_data = {
                    **input_data,
                    "_memory_context": memory_context["results"]
                }
        
        try:
            # Get transformation configuration
            transform_type = self._get_property(properties, "transformType", required=True)
            expression = self._get_property(properties, "expression", required=True)
            
            # Execute transformation based on type
            if transform_type == "javascript":
                result = self._execute_javascript(expression, input_data)
            elif transform_type == "template":
                result = self._execute_template(expression, input_data)
            elif transform_type == "jsonPath":
                result = self._execute_jsonpath(expression, input_data)
            else:
                raise ValueError(f"Unknown transformation type: {transform_type}")
            
            outputs = {"output": result}
            self._log_execution_complete(outputs, tool_context)
            return outputs
            
        except Exception as error:
            # Requirement 8.5: On error, log and return original input
            self._log_execution_error(error, tool_context)
            self.logger.warning(
                f"Transformation failed for node {self.node_id}, "
                f"returning original input data"
            )
            return {"output": input_data}
    
    def _execute_javascript(self, expression: str, input_data: Any) -> Any:
        """
        Execute JavaScript expression in a sandboxed environment.
        
        Requirement 8.1: Sandboxed JavaScript execution
        Requirement 8.2: Execute javascript type transformations
        
        Args:
            expression: JavaScript code to execute
            input_data: Input data available as 'input' variable
        
        Returns:
            Result of the JavaScript expression
        """
        import json
        
        # Create a new sandboxed JavaScript context
        js_context = MiniRacer()
        
        try:
            # Make input data available to JavaScript
            js_context.eval(f"var input = {self._to_json_string(input_data)};")
            
            # Wrap expression in JSON.stringify to handle complex objects
            # This ensures JSObject types are properly converted to Python
            wrapped_expression = f"JSON.stringify({expression})"
            
            # Execute the expression
            result = js_context.eval(wrapped_expression)
            
            # Parse JSON string back to Python object
            if isinstance(result, str):
                try:
                    result = json.loads(result)
                except (json.JSONDecodeError, TypeError):
                    # If it's not valid JSON, return the string as-is
                    pass
            
            return result
            
        finally:
            # Clean up the context
            del js_context
    
    def _execute_template(self, template: str, input_data: Any) -> str:
        """
        Execute template string substitution.
        
        Requirement 8.3: Replace template variables with input data
        
        Supports ${variable} and ${variable.nested.path} syntax.
        
        Args:
            template: Template string with ${variable} placeholders
            input_data: Input data (typically a dictionary)
        
        Returns:
            String with variables replaced
        """
        # Pattern to match ${variable} or ${variable.path.to.value}
        pattern = r'\$\{([^}]+)\}'
        
        def replace_variable(match):
            var_path = match.group(1).strip()
            
            # Navigate nested paths (e.g., "user.name")
            value = input_data
            for key in var_path.split('.'):
                if isinstance(value, dict):
                    value = value.get(key)
                elif isinstance(value, list) and key.isdigit():
                    value = value[int(key)]
                else:
                    # Path not found, return placeholder unchanged
                    return match.group(0)
                
                if value is None:
                    return match.group(0)
            
            # Convert value to string
            return str(value)
        
        result = re.sub(pattern, replace_variable, template)
        return result
    
    def _execute_jsonpath(self, query: str, input_data: Any) -> Any:
        """
        Execute JSONPath query to extract data.
        
        Requirement 8.4: Extract data using JSONPath
        
        Args:
            query: JSONPath query string
            input_data: Input data to query
        
        Returns:
            Extracted data (single value or list of matches)
        """
        # Parse the JSONPath expression
        jsonpath_expr = jsonpath_parse(query)
        
        # Execute the query
        matches = jsonpath_expr.find(input_data)
        
        # Return results
        if not matches:
            return None
        elif len(matches) == 1:
            return matches[0].value
        else:
            return [match.value for match in matches]
    
    def _to_json_string(self, data: Any) -> str:
        """
        Convert Python data to JSON string for JavaScript context.
        
        Args:
            data: Python data structure
        
        Returns:
            JSON string representation
        """
        import json
        return json.dumps(data)


# Export the executor
__all__ = ["TransformExecutor"]
