"""
Data integrity verification module for workflow engine.

This module implements comprehensive data integrity checks between workflow nodes
to detect data corruption, ensure proper state transitions, and maintain data
consistency throughout workflow execution.

Validates: Requirements 6.5
"""

import hashlib
import json
import logging
from typing import Any, Dict, List, Optional, Tuple, Union
from datetime import datetime, timezone
from dataclasses import dataclass, asdict


logger = logging.getLogger(__name__)


@dataclass
class DataIntegrityCheckpoint:
    """
    Represents a data integrity checkpoint for a specific node transition.
    
    This checkpoint captures the state of data as it flows between nodes,
    including checksums, metadata, and validation results.
    """
    node_id: str
    checkpoint_type: str  # "input", "output", "transition"
    timestamp: datetime
    data_checksums: Dict[str, str]  # key -> checksum
    data_types: Dict[str, str]      # key -> type name
    data_sizes: Dict[str, int]      # key -> size in bytes
    validation_results: Dict[str, bool]  # key -> is_valid
    metadata: Dict[str, Any]        # additional context
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert checkpoint to dictionary for logging/storage."""
        result = asdict(self)
        result['timestamp'] = self.timestamp.isoformat()
        return result


class DataIntegrityChecker:
    """
    Comprehensive data integrity checker for workflow node transitions.
    
    This class provides methods to:
    - Compute checksums for various data types
    - Validate data integrity between node transitions
    - Detect data corruption or unexpected modifications
    - Log integrity verification results
    - Generate integrity reports
    
    Validates: Requirements 6.5
    """
    
    def __init__(self, workflow_id: str, workflow_name: str):
        """
        Initialize the data integrity checker.
        
        Args:
            workflow_id: ID of the workflow being monitored
            workflow_name: Name of the workflow being monitored
        """
        self.workflow_id = workflow_id
        self.workflow_name = workflow_name
        self.logger = logging.getLogger(f"{__name__}.DataIntegrityChecker")
        
        # Store checkpoints for integrity verification
        self.checkpoints: List[DataIntegrityCheckpoint] = []
        
        # Track data flow between nodes
        self.data_flow_history: List[Dict[str, Any]] = []
        
        # Configuration
        self.max_checkpoints = 1000  # Prevent memory growth
        self.enable_detailed_logging = True
        
        self.logger.info(
            f"Initialized data integrity checker for workflow '{workflow_name}' "
            f"(ID: {workflow_id})"
        )
    
    def create_input_checkpoint(
        self,
        node_id: str,
        inputs: Dict[str, Any],
        properties: Dict[str, Any],
        additional_metadata: Optional[Dict[str, Any]] = None
    ) -> DataIntegrityCheckpoint:
        """
        Create an integrity checkpoint for node inputs.
        
        This method captures the state of data as it enters a node,
        computing checksums and validating data integrity.
        
        Args:
            node_id: ID of the node receiving inputs
            inputs: Input data dictionary
            properties: Node properties
            additional_metadata: Optional additional context
            
        Returns:
            DataIntegrityCheckpoint for the node inputs
        """
        self.logger.debug(f"Creating input checkpoint for node {node_id}")
        
        # Compute checksums for all input data
        data_checksums = {}
        data_types = {}
        data_sizes = {}
        validation_results = {}
        
        for key, value in inputs.items():
            try:
                checksum = self._compute_checksum(value)
                data_type = self._get_data_type(value)
                data_size = self._get_data_size(value)
                is_valid = self._validate_data_integrity(value, key)
                
                data_checksums[key] = checksum
                data_types[key] = data_type
                data_sizes[key] = data_size
                validation_results[key] = is_valid
                
            except Exception as error:
                self.logger.error(
                    f"Failed to process input '{key}' for node {node_id}: {error}",
                    exc_info=True
                )
                data_checksums[key] = "ERROR"
                data_types[key] = "unknown"
                data_sizes[key] = 0
                validation_results[key] = False
        
        # Create metadata
        metadata = {
            "input_count": len(inputs),
            "properties_count": len(properties),
            "workflow_id": self.workflow_id,
            "workflow_name": self.workflow_name
        }
        
        if additional_metadata:
            metadata.update(additional_metadata)
        
        # Create checkpoint
        checkpoint = DataIntegrityCheckpoint(
            node_id=node_id,
            checkpoint_type="input",
            timestamp=datetime.now(timezone.utc),
            data_checksums=data_checksums,
            data_types=data_types,
            data_sizes=data_sizes,
            validation_results=validation_results,
            metadata=metadata
        )
        
        # Store checkpoint
        self._store_checkpoint(checkpoint)
        
        # Log integrity verification
        self._log_checkpoint(checkpoint)
        
        return checkpoint
    
    def create_output_checkpoint(
        self,
        node_id: str,
        outputs: Dict[str, Any],
        execution_metadata: Optional[Dict[str, Any]] = None
    ) -> DataIntegrityCheckpoint:
        """
        Create an integrity checkpoint for node outputs.
        
        This method captures the state of data as it exits a node,
        computing checksums and validating data integrity.
        
        Args:
            node_id: ID of the node producing outputs
            outputs: Output data dictionary
            execution_metadata: Optional execution context
            
        Returns:
            DataIntegrityCheckpoint for the node outputs
        """
        self.logger.debug(f"Creating output checkpoint for node {node_id}")
        
        # Compute checksums for all output data
        data_checksums = {}
        data_types = {}
        data_sizes = {}
        validation_results = {}
        
        for key, value in outputs.items():
            try:
                checksum = self._compute_checksum(value)
                data_type = self._get_data_type(value)
                data_size = self._get_data_size(value)
                is_valid = self._validate_data_integrity(value, key)
                
                data_checksums[key] = checksum
                data_types[key] = data_type
                data_sizes[key] = data_size
                validation_results[key] = is_valid
                
            except Exception as error:
                self.logger.error(
                    f"Failed to process output '{key}' for node {node_id}: {error}",
                    exc_info=True
                )
                data_checksums[key] = "ERROR"
                data_types[key] = "unknown"
                data_sizes[key] = 0
                validation_results[key] = False
        
        # Create metadata
        metadata = {
            "output_count": len(outputs),
            "workflow_id": self.workflow_id,
            "workflow_name": self.workflow_name
        }
        
        if execution_metadata:
            metadata.update(execution_metadata)
        
        # Create checkpoint
        checkpoint = DataIntegrityCheckpoint(
            node_id=node_id,
            checkpoint_type="output",
            timestamp=datetime.now(timezone.utc),
            data_checksums=data_checksums,
            data_types=data_types,
            data_sizes=data_sizes,
            validation_results=validation_results,
            metadata=metadata
        )
        
        # Store checkpoint
        self._store_checkpoint(checkpoint)
        
        # Log integrity verification
        self._log_checkpoint(checkpoint)
        
        return checkpoint
    
    def verify_data_transition(
        self,
        source_node_id: str,
        target_node_id: str,
        data_key: str,
        source_data: Any,
        target_data: Any
    ) -> bool:
        """
        Verify data integrity during transition between nodes.
        
        This method compares data as it flows from one node to another,
        ensuring that data has not been corrupted or unexpectedly modified.
        
        Args:
            source_node_id: ID of the source node
            target_node_id: ID of the target node
            data_key: Key identifying the data being transferred
            source_data: Data from the source node
            target_data: Data received by the target node
            
        Returns:
            True if data integrity is maintained, False otherwise
        """
        self.logger.debug(
            f"Verifying data transition: {source_node_id} -> {target_node_id} "
            f"(key: {data_key})"
        )
        
        try:
            # Compute checksums for both data values
            source_checksum = self._compute_checksum(source_data)
            target_checksum = self._compute_checksum(target_data)
            
            # Compare checksums
            integrity_maintained = source_checksum == target_checksum
            
            # Get additional metadata for logging
            source_type = self._get_data_type(source_data)
            target_type = self._get_data_type(target_data)
            source_size = self._get_data_size(source_data)
            target_size = self._get_data_size(target_data)
            
            # Log transition verification
            transition_context = {
                "source_node": source_node_id,
                "target_node": target_node_id,
                "data_key": data_key,
                "source_checksum": source_checksum,
                "target_checksum": target_checksum,
                "source_type": source_type,
                "target_type": target_type,
                "source_size": source_size,
                "target_size": target_size,
                "integrity_maintained": integrity_maintained
            }
            
            if integrity_maintained:
                self.logger.info(
                    f"Data integrity verified for transition "
                    f"{source_node_id} -> {target_node_id} (key: {data_key})",
                    extra=transition_context
                )
            else:
                self.logger.error(
                    f"Data integrity violation detected for transition "
                    f"{source_node_id} -> {target_node_id} (key: {data_key}). "
                    f"Source checksum: {source_checksum}, "
                    f"Target checksum: {target_checksum}",
                    extra=transition_context
                )
            
            # Record transition in history
            self.data_flow_history.append({
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "source_node": source_node_id,
                "target_node": target_node_id,
                "data_key": data_key,
                "integrity_maintained": integrity_maintained,
                **transition_context
            })
            
            return integrity_maintained
            
        except Exception as error:
            self.logger.error(
                f"Error verifying data transition "
                f"{source_node_id} -> {target_node_id} (key: {data_key}): {error}",
                exc_info=True
            )
            return False
    
    def _compute_checksum(self, data: Any) -> str:
        """
        Compute a checksum for the given data.
        
        This method handles various data types and computes a consistent
        checksum that can be used for integrity verification.
        
        Args:
            data: Data to compute checksum for
            
        Returns:
            Hexadecimal checksum string
        """
        try:
            if data is None:
                return hashlib.sha256(b"null").hexdigest()
            
            elif isinstance(data, bytes):
                return hashlib.sha256(data).hexdigest()
            
            elif isinstance(data, str):
                return hashlib.sha256(data.encode('utf-8')).hexdigest()
            
            elif isinstance(data, (int, float, bool)):
                return hashlib.sha256(str(data).encode('utf-8')).hexdigest()
            
            elif isinstance(data, (dict, list, tuple)):
                # Serialize to JSON for consistent hashing
                json_str = json.dumps(data, sort_keys=True, default=str)
                return hashlib.sha256(json_str.encode('utf-8')).hexdigest()
            
            else:
                # Fallback: convert to string
                return hashlib.sha256(str(data).encode('utf-8')).hexdigest()
                
        except Exception as error:
            self.logger.warning(f"Failed to compute checksum: {error}")
            return "CHECKSUM_ERROR"
    
    def _get_data_type(self, data: Any) -> str:
        """
        Get a string representation of the data type.
        
        Args:
            data: Data to analyze
            
        Returns:
            String representation of the data type
        """
        if data is None:
            return "null"
        
        data_type = type(data).__name__
        
        # Add additional type information for complex types
        if isinstance(data, (list, tuple)):
            if data:
                element_type = type(data[0]).__name__
                return f"{data_type}[{element_type}]"
            else:
                return f"{data_type}[empty]"
        
        elif isinstance(data, dict):
            if data:
                key_type = type(next(iter(data.keys()))).__name__
                value_type = type(next(iter(data.values()))).__name__
                return f"{data_type}[{key_type}:{value_type}]"
            else:
                return f"{data_type}[empty]"
        
        elif isinstance(data, bytes):
            return f"{data_type}[{len(data)}]"
        
        return data_type
    
    def _get_data_size(self, data: Any) -> int:
        """
        Get the size of the data in bytes.
        
        Args:
            data: Data to measure
            
        Returns:
            Size in bytes (approximate for complex types)
        """
        try:
            if data is None:
                return 0
            
            elif isinstance(data, bytes):
                return len(data)
            
            elif isinstance(data, str):
                return len(data.encode('utf-8'))
            
            elif isinstance(data, (int, float, bool)):
                return len(str(data).encode('utf-8'))
            
            elif isinstance(data, (dict, list, tuple)):
                # Approximate size using JSON serialization
                json_str = json.dumps(data, default=str)
                return len(json_str.encode('utf-8'))
            
            else:
                # Fallback: string representation size
                return len(str(data).encode('utf-8'))
                
        except Exception:
            return 0
    
    def _validate_data_integrity(self, data: Any, data_key: str) -> bool:
        """
        Validate the integrity of a data value.
        
        This method performs basic validation to ensure data is not
        corrupted or in an invalid state.
        
        Args:
            data: Data to validate
            data_key: Key identifying the data
            
        Returns:
            True if data appears to be valid, False otherwise
        """
        try:
            # Basic null/empty checks
            if data is None:
                return True  # Null is valid
            
            # Check for empty containers that should have content
            if isinstance(data, (list, tuple, dict)) and len(data) == 0:
                # Empty containers are generally valid, but log for awareness
                self.logger.debug(f"Empty container detected for key '{data_key}'")
                return True
            
            # Check for empty strings in contexts where they might be invalid
            if isinstance(data, str) and len(data) == 0:
                # Empty strings might be valid depending on context
                return True
            
            # Check for empty bytes
            if isinstance(data, bytes) and len(data) == 0:
                self.logger.warning(f"Empty bytes detected for key '{data_key}'")
                return False
            
            # Validate JSON-serializable data
            if isinstance(data, (dict, list)):
                try:
                    json.dumps(data, default=str)
                    return True
                except (TypeError, ValueError) as error:
                    self.logger.warning(
                        f"Data for key '{data_key}' is not JSON-serializable: {error}"
                    )
                    return False
            
            # If we get here, data appears valid
            return True
            
        except Exception as error:
            self.logger.warning(
                f"Error validating data integrity for key '{data_key}': {error}"
            )
            return False
    
    def _store_checkpoint(self, checkpoint: DataIntegrityCheckpoint) -> None:
        """
        Store a checkpoint in the internal history.
        
        Args:
            checkpoint: Checkpoint to store
        """
        self.checkpoints.append(checkpoint)
        
        # Prevent memory growth by limiting checkpoint history
        if len(self.checkpoints) > self.max_checkpoints:
            # Remove oldest checkpoints
            self.checkpoints = self.checkpoints[-self.max_checkpoints:]
            self.logger.debug(
                f"Trimmed checkpoint history to {self.max_checkpoints} entries"
            )
    
    def _log_checkpoint(self, checkpoint: DataIntegrityCheckpoint) -> None:
        """
        Log a checkpoint for monitoring and debugging.
        
        Args:
            checkpoint: Checkpoint to log
        """
        if not self.enable_detailed_logging:
            return
        
        # Count valid vs invalid data items
        valid_count = sum(1 for valid in checkpoint.validation_results.values() if valid)
        total_count = len(checkpoint.validation_results)
        invalid_count = total_count - valid_count
        
        # Create logging context
        log_context = {
            "node_id": checkpoint.node_id,
            "checkpoint_type": checkpoint.checkpoint_type,
            "timestamp": checkpoint.timestamp.isoformat(),
            "data_items": total_count,
            "valid_items": valid_count,
            "invalid_items": invalid_count,
            "workflow_id": self.workflow_id,
            "workflow_name": self.workflow_name
        }
        
        if invalid_count > 0:
            # Log as warning if there are integrity issues
            invalid_keys = [
                key for key, valid in checkpoint.validation_results.items()
                if not valid
            ]
            self.logger.warning(
                f"Data integrity checkpoint for node {checkpoint.node_id} "
                f"({checkpoint.checkpoint_type}) has {invalid_count} invalid item(s): "
                f"{invalid_keys}",
                extra=log_context
            )
        else:
            # Log as info for successful verification
            self.logger.info(
                f"Data integrity checkpoint for node {checkpoint.node_id} "
                f"({checkpoint.checkpoint_type}): {valid_count}/{total_count} items valid",
                extra=log_context
            )
    
    def get_integrity_report(self) -> Dict[str, Any]:
        """
        Generate a comprehensive data integrity report.
        
        Returns:
            Dictionary containing integrity statistics and findings
        """
        total_checkpoints = len(self.checkpoints)
        total_transitions = len(self.data_flow_history)
        
        # Analyze checkpoints
        checkpoint_stats = {
            "input": 0,
            "output": 0,
            "transition": 0
        }
        
        validation_stats = {
            "total_items": 0,
            "valid_items": 0,
            "invalid_items": 0
        }
        
        for checkpoint in self.checkpoints:
            checkpoint_stats[checkpoint.checkpoint_type] += 1
            
            valid_count = sum(1 for valid in checkpoint.validation_results.values() if valid)
            total_count = len(checkpoint.validation_results)
            
            validation_stats["total_items"] += total_count
            validation_stats["valid_items"] += valid_count
            validation_stats["invalid_items"] += (total_count - valid_count)
        
        # Analyze transitions
        successful_transitions = sum(
            1 for transition in self.data_flow_history
            if transition.get("integrity_maintained", False)
        )
        
        failed_transitions = total_transitions - successful_transitions
        
        return {
            "workflow_id": self.workflow_id,
            "workflow_name": self.workflow_name,
            "report_timestamp": datetime.now(timezone.utc).isoformat(),
            "checkpoints": {
                "total": total_checkpoints,
                "by_type": checkpoint_stats
            },
            "validation": validation_stats,
            "transitions": {
                "total": total_transitions,
                "successful": successful_transitions,
                "failed": failed_transitions,
                "success_rate": successful_transitions / total_transitions if total_transitions > 0 else 1.0
            },
            "integrity_score": validation_stats["valid_items"] / validation_stats["total_items"] if validation_stats["total_items"] > 0 else 1.0
        }
    
    def clear_history(self) -> None:
        """
        Clear checkpoint and transition history to free memory.
        """
        checkpoint_count = len(self.checkpoints)
        transition_count = len(self.data_flow_history)
        
        self.checkpoints.clear()
        self.data_flow_history.clear()
        
        self.logger.info(
            f"Cleared data integrity history: {checkpoint_count} checkpoints, "
            f"{transition_count} transitions"
        )