"""
Manual trigger executor - fires immediately for testing.
"""
from typing import Any, Dict
from . import BaseNodeExecutor


class ManualTriggerExecutor(BaseNodeExecutor):
    """Executor for manual/immediate triggers."""
    
    async def execute(
        self,
        tool_context: Any,
        inputs: Dict[str, Any],
        properties: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Execute manual trigger - just passes through initial data.
        
        Args:
            tool_context: Tool execution context
            inputs: Input data
            properties: Node properties
            
        Returns:
            Dictionary with trigger data
        """
        return {
            "triggered": True,
            "trigger_type": "manual",
            "data": inputs
        }
