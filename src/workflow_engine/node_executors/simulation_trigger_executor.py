"""
Simulation trigger executor - fires immediately for testing and development.
"""
from typing import Any, Dict
from . import BaseNodeExecutor


class SimulationTriggerExecutor(BaseNodeExecutor):
    """Executor for simulation/testing triggers."""
    
    async def execute(
        self,
        tool_context: Any,
        inputs: Dict[str, Any],
        properties: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Execute simulation trigger - just passes through initial data.
        
        Args:
            tool_context: Tool execution context
            inputs: Input data
            properties: Node properties
            
        Returns:
            Dictionary with trigger data
        """
        self._log_execution_start(inputs, properties, tool_context)
        
        result = {
            "triggered": True,
            "trigger_type": "simulation",
            "data": inputs,
            "message": "Simulation trigger fired successfully"
        }
        
        self._log_execution_complete(result, tool_context)
        return result
