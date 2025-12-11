"""
Document template loader executor - loads Word document templates from filesystem.
"""
import os
from typing import Any, Dict
from . import BaseNodeExecutor, NodeExecutionError


class DocumentTemplateLoaderExecutor(BaseNodeExecutor):
    """
    Executor for loading Word document templates from the filesystem.
    
    This executor reads Word document (.docx) files from the filesystem
    and provides the document content and metadata to downstream nodes.
    """
    
    async def execute(
        self,
        tool_context: Any,
        inputs: Dict[str, Any],
        properties: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Execute document template loading.
        
        Args:
            tool_context: Tool execution context
            inputs: Input data from upstream nodes
            properties: Node configuration properties containing templatePath
            
        Returns:
            Dictionary containing:
                - document_content: Raw document content (bytes)
                - template_metadata: Document metadata (filename, size, format)
                - memory_reference: Reference to document stored in session memory (if enabled)
                
        Raises:
            NodeExecutionError: If template loading fails
        """
        self._log_execution_start(inputs, properties, tool_context)
        
        # Verify input data integrity
        self._verify_input_integrity(inputs, properties, tool_context)
        
        try:
            # Get template path from properties
            template_path = self._get_property(
                properties, 
                "templatePath", 
                required=True
            )
            
            # Resolve and validate the template path
            resolved_path = self._resolve_template_path(template_path)
            
            # Load the document content
            document_content = self._load_document_content(resolved_path)
            
            # Extract metadata
            template_metadata = self._extract_metadata(resolved_path, document_content)
            
            # Get memory storage configuration
            store_in_memory = self._get_property(properties, "storeInMemory", default=True)
            memory_key_template = self._get_property(
                properties, 
                "memoryKey", 
                default="template_{{timestamp}}"
            )
            
            # Store in session memory if enabled
            memory_reference = None
            if store_in_memory:
                memory_reference = await self._store_in_session_memory(
                    tool_context,
                    document_content,
                    template_metadata,
                    memory_key_template
                )
            
            outputs = {
                "document_content": document_content,
                "template_metadata": template_metadata,
                "memory_reference": memory_reference
            }
            
            # Verify output data integrity
            execution_metadata = {
                "template_path": template_path,
                "document_size": len(document_content),
                "memory_storage_enabled": store_in_memory
            }
            self._verify_output_integrity(outputs, execution_metadata)
            
            self._log_execution_complete(outputs, tool_context)
            return outputs
            
        except Exception as error:
            self._log_execution_error(error, tool_context)
            raise NodeExecutionError(
                self.node_id,
                f"Failed to load document template: {error}",
                cause=error
            )
            
    async def _store_in_session_memory(
        self,
        tool_context: Any,
        document_content: bytes,
        template_metadata: Dict[str, Any],
        memory_key_template: str
    ) -> Dict[str, Any]:
        """
        Store loaded template in session memory.
        
        Args:
            tool_context: Tool execution context
            document_content: Raw document content
            template_metadata: Document metadata
            memory_key_template: Template for memory key
            
        Returns:
            Memory reference dictionary
        """
        try:
            # Generate memory key
            timestamp = 20251211  # Using a fixed date for now or import datetime
            from datetime import datetime
            timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
            memory_key = memory_key_template.replace("{{timestamp}}", timestamp_str)
            
            # Prepare data for storage
            storage_data = {
                "document_content": document_content,
                "template_metadata": template_metadata,
                "stored_at": timestamp_str,
                "type": "document_template"
            }
            
            # Store in session state (primary method for SequentialAgent)
            if hasattr(tool_context, 'state') and tool_context.state is not None:
                tool_context.state[memory_key] = storage_data
                self.logger.info(f"Stored template in session state: {memory_key}")
            
            # Create memory reference
            memory_reference = {
                "key": memory_key,
                "storage_type": "session_state",
                "retrieval_info": {
                    "expected_size": len(document_content),
                    "content_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                }
            }
            
            return memory_reference
            
        except Exception as error:
            self.logger.warning(f"Failed to store template in session memory: {error}")
            return None
    
    def _resolve_template_path(self, template_path: str) -> str:
        """
        Resolve and validate the template path.
        
        Args:
            template_path: Path to the template file (relative or absolute)
            
        Returns:
            Absolute path to the template file
            
        Raises:
            FileNotFoundError: If template file doesn't exist
            ValueError: If path is invalid
        """
        if not template_path:
            raise ValueError("Template path cannot be empty")
        
        # Convert to absolute path if relative
        if not os.path.isabs(template_path):
            # Find the workspace root (parent of src directory)
            current_dir = os.path.dirname(os.path.abspath(__file__))
            # Navigate up from src/workflow_engine/node_executors to workspace root
            workspace_root = os.path.dirname(os.path.dirname(os.path.dirname(current_dir)))
            template_path = os.path.join(workspace_root, template_path)
        
        # Validate file exists
        if not os.path.exists(template_path):
            raise FileNotFoundError(f"Template file not found: {template_path}")
        
        # Validate it's a file (not a directory)
        if not os.path.isfile(template_path):
            raise ValueError(f"Template path is not a file: {template_path}")
        
        # Validate file extension (should be .docx for Word documents)
        if not template_path.lower().endswith('.docx'):
            self.logger.warning(
                f"Template file does not have .docx extension: {template_path}"
            )
        
        return template_path
    
    def _load_document_content(self, file_path: str) -> bytes:
        """
        Load document content from filesystem with comprehensive error handling.
        
        Args:
            file_path: Absolute path to the document file
            
        Returns:
            Raw document content as bytes
            
        Raises:
            PermissionError: If file cannot be read due to permissions
            OSError: If file cannot be read due to other I/O issues
            ValueError: If file is empty or corrupted
        """
        try:
            with open(file_path, 'rb') as file:
                content = file.read()
            
            if not content:
                raise ValueError(f"Template file is empty: {file_path}")
            
            # Basic validation for Word document format
            self._validate_document_format(content, file_path)
            
            self.logger.info(
                f"Successfully loaded template: {file_path} ({len(content)} bytes)"
            )
            
            return content
            
        except PermissionError as error:
            error_msg = (
                f"Permission denied reading template file: {file_path}. "
                f"Please check file permissions and ensure the workflow engine "
                f"has read access to the file."
            )
            self.logger.error(error_msg)
            raise PermissionError(error_msg) from error
            
        except FileNotFoundError as error:
            error_msg = (
                f"Template file not found: {file_path}. "
                f"Please verify the file path is correct and the file exists."
            )
            self.logger.error(error_msg)
            raise FileNotFoundError(error_msg) from error
            
        except IsADirectoryError as error:
            error_msg = (
                f"Template path points to a directory, not a file: {file_path}. "
                f"Please specify the full path to the .docx template file."
            )
            self.logger.error(error_msg)
            raise ValueError(error_msg) from error
            
        except OSError as error:
            # Handle various I/O errors (disk full, network issues, etc.)
            error_msg = (
                f"I/O error reading template file: {file_path} - {error}. "
                f"This could be due to disk issues, network problems, or file corruption."
            )
            self.logger.error(error_msg)
            raise OSError(error_msg) from error
            
        except Exception as error:
            # Catch any other unexpected errors
            error_msg = (
                f"Unexpected error reading template file: {file_path} - {error}"
            )
            self.logger.error(error_msg)
            raise RuntimeError(error_msg) from error
    
    def _validate_document_format(self, content: bytes, file_path: str) -> None:
        """
        Perform basic validation of document format.
        
        Args:
            content: Raw document content
            file_path: Path to the document (for error messages)
            
        Raises:
            ValueError: If document appears to be corrupted or invalid
        """
        # Word documents (.docx) are ZIP files with specific structure
        # Check for ZIP file signature (PK header)
        if len(content) < 4:
            raise ValueError(
                f"Template file appears to be corrupted (too small): {file_path}"
            )
        
        # Check for ZIP file magic bytes (0x504B0304 or 0x504B0506)
        zip_signatures = [b'PK\x03\x04', b'PK\x05\x06', b'PK\x07\x08']
        if not any(content.startswith(sig) for sig in zip_signatures):
            self.logger.warning(
                f"Template file does not appear to be a valid ZIP/DOCX file: {file_path}. "
                f"This may cause issues during document processing."
            )
        
        # Additional size validation
        if len(content) > 100 * 1024 * 1024:  # 100MB limit
            self.logger.warning(
                f"Template file is very large ({len(content)} bytes): {file_path}. "
                f"This may cause memory or performance issues."
            )
    
    def _extract_metadata(self, file_path: str, content: bytes) -> Dict[str, Any]:
        """
        Extract metadata from the template file.
        
        Args:
            file_path: Path to the template file
            content: Raw document content
            
        Returns:
            Dictionary containing template metadata
        """
        try:
            stat_info = os.stat(file_path)
            
            metadata = {
                "filename": os.path.basename(file_path),
                "full_path": file_path,
                "size": len(content),
                "format": "docx",
                "last_modified": stat_info.st_mtime,
                "file_size_on_disk": stat_info.st_size
            }
            
            self.logger.debug(f"Extracted metadata: {metadata}")
            return metadata
            
        except OSError as error:
            # If we can't get file stats, provide basic metadata
            self.logger.warning(f"Could not extract file stats: {error}")
            return {
                "filename": os.path.basename(file_path),
                "full_path": file_path,
                "size": len(content),
                "format": "docx",
                "last_modified": None,
                "file_size_on_disk": None
            }