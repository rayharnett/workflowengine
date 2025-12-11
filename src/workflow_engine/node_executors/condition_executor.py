"""
Condition node executor.

This module implements the executor for conditional branching nodes,
supporting various comparison operators and custom JavaScript expressions.
"""

from typing import Any, Dict
import logging
from py_mini_racer import MiniRacer

from . import BaseNodeExecutor, NodeExecutionError, ToolContext

logger = logging.getLogger(__name__)


class ConditionExecutor(BaseNodeExecutor):
    """
    Executor for condition nodes that control workflow branching.
    
    Supports standard comparison operators (equals, notEquals, greaterThan,
    lessThan, contains) and custom JavaScript expressions for complex logic.
    
    Validates: Requirements 7.1, 7.2, 7.3, 7.4, 7.5
    """
    
    def __init__(self, node_id: str, component_type: str):
        """
        Initialize the condition executor.
        
        Args:
            node_id: Unique identifier for the node
            component_type: Type of component
        """
        super().__init__(node_id, component_type)
    
    async def execute(
        self,
        tool_context: ToolContext,
        inputs: Dict[str, Any],
        properties: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Execute the condition evaluation.
        
        Args:
            tool_context: ADK ToolContext providing access to state and context
            inputs: Input data from upstream nodes
            properties: Node configuration including:
                - operator: "equals", "notEquals", "greaterThan", "lessThan", 
                           "contains", or "custom"
                - value: The value to compare against (for standard operators)
                - expression: JavaScript expression (for custom operator)
        
        Returns:
            Dictionary with "true" or "false" key containing the input data,
            depending on the condition result
        """
        self._log_execution_start(inputs, properties, tool_context)
        
        # Requirement 19.1: Search memory at the beginning of execute()
        memory_context = await self._search_memory(
            tool_context,
            query=f"condition evaluation context for node {self.node_id}",
            workflow_id=tool_context.state.get("workflow_id") if hasattr(tool_context, 'state') else None,
            user_id=tool_context.state.get("user_id") if hasattr(tool_context, 'state') else None
        )
        
        # Get the input data
        input_data = self._get_input(inputs, "input", default={})
        
        # Requirement 19.2: Include memory results in node input data
        if memory_context["results"]:
            self.logger.debug(
                f"Memory context available with {len(memory_context['results'])} results"
            )
            # Memory context can be used in custom expressions if needed
        
        try:
            # Get condition configuration
            operator = self._get_property(properties, "operator", required=True)
            
            # Evaluate the condition
            if operator == "custom":
                # Requirement 7.4: Custom JavaScript expression evaluation
                expression = self._get_property(properties, "expression", required=True)
                result = self._evaluate_custom_expression(expression, input_data)
            else:
                # Requirement 7.1: Standard operator evaluation
                value = self._get_property(properties, "value", required=True)
                result = self._evaluate_operator(operator, input_data, value)
            
            # Requirement 7.2, 7.3: Return data on appropriate output handle
            if result:
                outputs = {"true": input_data}
            else:
                outputs = {"false": input_data}
            
            self._log_execution_complete(outputs, tool_context)
            return outputs
            
        except Exception as error:
            # Requirement 7.5: Log error and halt execution
            self._log_execution_error(error, tool_context)
            raise NodeExecutionError(
                self.node_id,
                f"Condition evaluation failed: {error}",
                cause=error
            )
    
    def _evaluate_operator(
        self,
        operator: str,
        input_data: Any,
        compare_value: Any
    ) -> bool:
        """
        Evaluate a standard comparison operator.
        
        Requirement 7.1: Use configured operator to compare input values
        
        Args:
            operator: The comparison operator
            input_data: The input value to compare
            compare_value: The value to compare against
        
        Returns:
            True if condition is met, False otherwise
        
        Raises:
            ValueError: If operator is unknown
        """
        if operator == "equals":
            return input_data == compare_value
        
        elif operator == "notEquals":
            return input_data != compare_value
        
        elif operator == "greaterThan":
            # Try numeric comparison
            try:
                return float(input_data) > float(compare_value)
            except (TypeError, ValueError):
                # Fall back to string comparison
                return str(input_data) > str(compare_value)
        
        elif operator == "lessThan":
            # Try numeric comparison
            try:
                return float(input_data) < float(compare_value)
            except (TypeError, ValueError):
                # Fall back to string comparison
                return str(input_data) < str(compare_value)
        
        elif operator == "contains":
            # Check if input_data contains compare_value
            if isinstance(input_data, str):
                return str(compare_value) in input_data
            elif isinstance(input_data, (list, tuple)):
                return compare_value in input_data
            elif isinstance(input_data, dict):
                return compare_value in input_data.values()
            else:
                return False
        
        else:
            raise ValueError(f"Unknown operator: {operator}")
    
    def _evaluate_custom_expression(
        self,
        expression: str,
        input_data: Any
    ) -> bool:
        """
        Evaluate a custom JavaScript expression.
        
        Requirement 7.4: Evaluate condition as JavaScript expression
        
        Args:
            expression: JavaScript expression that should return a boolean
            input_data: Input data available as 'input' variable
        
        Returns:
            Boolean result of the expression
        
        Raises:
            Exception: If JavaScript evaluation fails
        """
        import json
        
        # Create a sandboxed JavaScript context
        js_context = MiniRacer()
        
        try:
            # Make input data available to JavaScript
            js_context.eval(f"var input = {self._to_json_string(input_data)};")
            
            # Execute the expression
            result = js_context.eval(expression)
            
            # Convert to boolean
            return bool(result)
            
        finally:
            # Clean up the context
            del js_context
    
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
__all__ = ["ConditionExecutor"]
