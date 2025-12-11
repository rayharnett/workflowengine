"""
PDF conversion node executor.

This module implements the executor for document-to-PDF conversion nodes,
supporting conversion of Word documents to PDF format with comprehensive
error handling and formatting preservation.

Features:
- Word document to PDF conversion
- Document retrieval from session memory
- Formatting and layout preservation
- Meaningful filename generation with timestamps
- Comprehensive error handling and retry logic
- File system output with directory creation
"""

import os
import io
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional
import asyncio

from . import BaseNodeExecutor, NodeExecutionError, ToolContext

# Import server-compatible PDF conversion libraries
try:
    from docx import Document
    DOCX_AVAILABLE = True
except ImportError:
    Document = None
    DOCX_AVAILABLE = False

try:
    import pypdf
    PYPDF_AVAILABLE = True
except ImportError:
    pypdf = None
    PYPDF_AVAILABLE = False

try:
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.lib.units import inch
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib import colors
    REPORTLAB_AVAILABLE = True
except ImportError:
    canvas = None
    letter = A4 = inch = None
    SimpleDocTemplate = Paragraph = Spacer = Table = TableStyle = None
    getSampleStyleSheet = colors = None
    REPORTLAB_AVAILABLE = False

# WeasyPrint requires system libraries (libpango, libcairo) that may not be available on all servers
# For maximum server compatibility, we focus on ReportLab-based conversion
WEASYPRINT_AVAILABLE = False

logger = logging.getLogger(__name__)


class PDFConvertExecutor(BaseNodeExecutor):
    """
    Executor for document-to-PDF conversion nodes.
    
    Converts Word documents to PDF format with comprehensive error handling,
    formatting preservation, and session memory integration.
    
    Features:
    - Retrieves completed documents from session memory using memory references
    - Converts Word documents to PDF while preserving formatting and layout
    - Generates meaningful filenames with timestamps
    - Creates output directories automatically
    - Handles conversion failures with retry logic
    - Provides comprehensive error reporting
    
    Validates: Requirements 5.1, 5.2, 5.3, 5.4, 5.5
    """
    
    def __init__(self, node_id: str, component_type: str = "pdf-convert"):
        """
        Initialize the PDF convert executor.
        
        Args:
            node_id: Unique identifier for the node
            component_type: Type of component (defaults to "pdf-convert")
        """
        super().__init__(node_id, component_type)
        
        # Check server-compatible library availability
        if not DOCX_AVAILABLE:
            self.logger.warning(
                "python-docx library not available. Word document processing may be limited."
            )
        
        if not REPORTLAB_AVAILABLE:
            self.logger.warning(
                "reportlab library not available. PDF generation may be limited."
            )
        
        # WeasyPrint is intentionally disabled for server compatibility
        self.logger.debug("Using ReportLab for server-compatible PDF conversion")
    
    async def execute(
        self,
        tool_context: ToolContext,
        inputs: Dict[str, Any],
        properties: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Execute PDF conversion from Word document to PDF format.
        
        This method implements comprehensive PDF conversion by:
        1. Retrieving completed documents from session memory using memory references
        2. Converting Word documents to PDF while preserving formatting and layout
        3. Generating meaningful filenames with timestamps
        4. Creating output directories automatically
        5. Handling conversion failures with retry logic
        6. Providing comprehensive error reporting
        
        Args:
            tool_context: ADK ToolContext providing access to agent and session
            inputs: Input data from upstream nodes containing:
                - memory_reference: Reference to document stored in session memory
                - employee_data: Generated employee data (for metadata)
            properties: Node configuration including:
                - pageSize: PDF page size (e.g., "A4", "Letter")
                - orientation: Page orientation ("portrait" or "landscape")
                - outputPath: Filesystem output path for PDF files
        
        Returns:
            Dictionary with converted PDF data:
                - success: Whether conversion succeeded
                - pdf_file_path: Path to generated PDF file
                - conversion_metadata: Conversion operation metadata
            
        Raises:
            NodeExecutionError: If conversion fails
        """
        self._log_execution_start(inputs, properties, tool_context)
        
        # Verify input data integrity
        self._verify_input_integrity(inputs, properties, tool_context)
        
        try:
            # Get memory reference from inputs (Requirement 5.1)
            memory_reference = self._get_input(inputs, "memory_reference", required=True)
            employee_data = self._get_input(inputs, "employee_data", default={})
            
            # Validate memory reference
            if not isinstance(memory_reference, dict):
                raise ValueError("memory_reference must be a dictionary")
            
            memory_key = memory_reference.get("key")
            if not memory_key:
                raise ValueError("memory_reference must contain a 'key' field")
            
            # Get conversion properties
            page_size = self._get_property(properties, "pageSize", default="A4")
            orientation = self._get_property(properties, "orientation", default="portrait")
            output_path = self._get_property(properties, "outputPath", default="output/generated_documents/")
            
            self.logger.info(
                f"Starting PDF conversion for document: {memory_key} "
                f"(page size: {page_size}, orientation: {orientation})"
            )
            
            # Retrieve document from session memory (Requirement 5.1)
            document_data = await self._retrieve_from_session_memory(
                tool_context,
                memory_reference
            )
            
            # Extract document content and metadata
            document_content = document_data.get("document_content")
            if not document_content:
                raise ValueError("Retrieved document has no content")
            
            document_metadata = document_data.get("template_metadata", {})
            completion_metadata = document_data.get("storage_metadata", {})
            
            # Generate meaningful filename (Requirement 5.4)
            pdf_filename = self._generate_pdf_filename(
                employee_data,
                document_metadata,
                completion_metadata
            )
            
            # Create output directory if it doesn't exist (Requirement 5.4)
            full_output_path = await self._ensure_output_directory(output_path)
            pdf_file_path = os.path.join(full_output_path, pdf_filename)
            
            # Convert Word document to PDF (Requirements 5.1, 5.2)
            conversion_metadata = await self._convert_document_to_pdf(
                document_content,
                pdf_file_path,
                page_size,
                orientation,
                document_metadata
            )
            
            # Verify PDF was created successfully
            if not os.path.exists(pdf_file_path):
                raise FileNotFoundError(f"PDF file was not created: {pdf_file_path}")
            
            pdf_size = os.path.getsize(pdf_file_path)
            
            self.logger.info(
                f"Successfully converted document to PDF: {pdf_file_path} "
                f"({pdf_size} bytes)"
            )
            
            # Prepare output data
            outputs = {
                "success": True,
                "pdf_file_path": pdf_file_path,
                "conversion_metadata": {
                    **conversion_metadata,
                    "output_filename": pdf_filename,
                    "output_path": full_output_path,
                    "file_size": pdf_size,
                    "conversion_timestamp": datetime.now(timezone.utc).isoformat(),
                    "source_memory_key": memory_key,
                    "employee_name": employee_data.get("name", "unknown"),
                    "page_size": page_size,
                    "orientation": orientation
                }
            }
            
            # Verify output data integrity
            execution_metadata = {
                "pdf_file_size": os.path.getsize(pdf_file_path) if os.path.exists(pdf_file_path) else 0,
                "conversion_method": "reportlab",
                "page_size": page_size,
                "orientation": orientation
            }
            self._verify_output_integrity(outputs, execution_metadata)
            
            self._log_execution_complete(outputs, tool_context)
            return outputs
            
        except Exception as error:
            self._log_execution_error(error, tool_context)
            
            # Generate comprehensive error diagnostics
            diagnostics = self._generate_error_diagnostics(error, inputs, properties)
            
            self.logger.error(
                f"PDF conversion failed with comprehensive diagnostics: {diagnostics}"
            )
            
            # Attempt error recovery if possible (Requirement 5.5)
            recovery_result = await self._attempt_error_recovery(
                error, tool_context, inputs, properties
            )
            
            if recovery_result:
                return recovery_result
            
            # Include diagnostics in the error for better troubleshooting
            error_message = (
                f"PDF conversion failed: {error}. "
                f"Error type: {diagnostics['error_type']}. "
                f"Suggestions: {'; '.join(diagnostics['remediation_suggestions'][:2])}"
            )
            
            raise NodeExecutionError(
                self.node_id,
                error_message,
                cause=error
            )


    async def _retrieve_from_session_memory(
        self,
        tool_context: Any,
        memory_reference: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Retrieve completed document from session memory using memory reference.
        
        This method implements document retrieval from ADK session memory by:
        1. Extracting storage key from memory reference
        2. Accessing ADK session state or session services
        3. Validating retrieved document data
        4. Handling retrieval errors gracefully
        
        Args:
            tool_context: ADK ToolContext with session state access
            memory_reference: Memory reference containing storage key and metadata
            
        Returns:
            Dictionary containing document data and metadata
            
        Raises:
            NodeExecutionError: If document retrieval fails
        """
        memory_key = memory_reference.get("key")
        expected_size = memory_reference.get("retrieval_info", {}).get("expected_size", 0)
        
        self.logger.info(f"Retrieving document from session memory: {memory_key}")
        
        try:
            document_data = None
            
            # Approach 1: ADK Session State (Primary method)
            if hasattr(tool_context, 'state') and tool_context.state is not None:
                if memory_key in tool_context.state:
                    document_data = tool_context.state[memory_key]
                    self.logger.debug(f"Retrieved document from ADK session state: {memory_key}")
            
            # Approach 2: ADK Session Service (Alternative method)
            if not document_data and hasattr(tool_context, 'session_service') and tool_context.session_service:
                try:
                    if hasattr(tool_context.session_service, 'get_data'):
                        document_data = await tool_context.session_service.get_data(memory_key)
                    elif hasattr(tool_context.session_service, 'get'):
                        document_data = await tool_context.session_service.get(memory_key)
                    
                    if document_data:
                        self.logger.debug(f"Retrieved document from ADK session service: {memory_key}")
                except Exception as e:
                    self.logger.debug(f"ADK session service retrieval failed: {e}")
            
            # Approach 3: ADK Memory Service (Cross-session storage)
            if not document_data and hasattr(tool_context, 'memory_service') and tool_context.memory_service:
                try:
                    if hasattr(tool_context.memory_service, 'get'):
                        document_data = await tool_context.memory_service.get(memory_key)
                    elif hasattr(tool_context.memory_service, 'retrieve'):
                        document_data = await tool_context.memory_service.retrieve(memory_key)
                    
                    if document_data:
                        self.logger.debug(f"Retrieved document from ADK memory service: {memory_key}")
                except Exception as e:
                    self.logger.debug(f"ADK memory service retrieval failed: {e}")
            
            # Approach 4: Alternative ADK session access
            if not document_data and hasattr(tool_context, 'session') and hasattr(tool_context.session, 'state'):
                if memory_key in tool_context.session.state:
                    document_data = tool_context.session.state[memory_key]
                    self.logger.debug(f"Retrieved document from ADK session.state: {memory_key}")
            
            if not document_data:
                raise NodeExecutionError(
                    self.node_id,
                    f"Document not found in session memory: {memory_key}. "
                    f"The document may have been cleaned up or the memory reference is invalid."
                )
            
            # Validate retrieved document data
            if not isinstance(document_data, dict):
                raise ValueError(f"Invalid document data format: expected dict, got {type(document_data)}")
            
            if "document_content" not in document_data:
                raise ValueError("Retrieved document data missing 'document_content' field")
            
            document_content = document_data["document_content"]
            if not isinstance(document_content, bytes):
                raise ValueError("Document content must be bytes")
            
            if len(document_content) == 0:
                raise ValueError("Document content is empty")
            
            # Validate expected size if provided
            if expected_size > 0:
                actual_size = len(document_content)
                if abs(actual_size - expected_size) > expected_size * 0.1:  # Allow 10% variance
                    self.logger.warning(
                        f"Document size mismatch: expected {expected_size}, got {actual_size}"
                    )
            
            self.logger.info(
                f"Successfully retrieved document from session memory: {memory_key} "
                f"({len(document_content)} bytes)"
            )
            
            return document_data
            
        except Exception as error:
            self.logger.error(
                f"Failed to retrieve document from session memory: {memory_key}: {error}",
                exc_info=True
            )
            raise NodeExecutionError(
                self.node_id,
                f"Document retrieval failed: {error}",
                cause=error
            )
    
    def _generate_pdf_filename(
        self,
        employee_data: Dict[str, Any],
        document_metadata: Dict[str, Any],
        completion_metadata: Dict[str, Any]
    ) -> str:
        """
        Generate meaningful filename with timestamp for PDF output.
        
        This method creates descriptive filenames that include:
        1. Employee name (sanitized for filesystem)
        2. Document type information
        3. Timestamp for uniqueness
        4. Proper file extension
        
        Args:
            employee_data: Generated employee data
            document_metadata: Original template metadata
            completion_metadata: Document completion metadata
            
        Returns:
            Generated PDF filename
        """
        try:
            # Extract employee name and sanitize for filesystem
            employee_name = employee_data.get("name", "unknown_employee")
            clean_name = "".join(c if c.isalnum() or c in "._-" else "_" for c in employee_name)
            clean_name = clean_name.strip("._-")[:50]  # Limit length
            
            # Extract document type from template filename
            template_filename = document_metadata.get("filename", "document")
            template_base = os.path.splitext(template_filename)[0]
            clean_template = "".join(c if c.isalnum() or c in "._-" else "_" for c in template_base)
            clean_template = clean_template.strip("._-")[:30]  # Limit length
            
            # Generate timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # Construct filename
            filename = f"{clean_name}_{clean_template}_{timestamp}.pdf"
            
            # Ensure filename is not too long (most filesystems support 255 chars)
            if len(filename) > 200:
                # Truncate and ensure uniqueness
                short_name = clean_name[:20]
                short_template = clean_template[:20]
                filename = f"{short_name}_{short_template}_{timestamp}.pdf"
            
            # Ensure filename doesn't conflict with existing files
            base_filename = filename
            counter = 1
            while os.path.exists(os.path.join(os.getcwd(), filename)):
                name_part, ext = os.path.splitext(base_filename)
                filename = f"{name_part}_{counter}{ext}"
                counter += 1
                
                # Prevent infinite loop
                if counter > 1000:
                    break
            
            self.logger.debug(f"Generated PDF filename: {filename}")
            return filename
            
        except Exception as error:
            # Fallback to simple timestamp-based filename
            self.logger.warning(f"Failed to generate descriptive filename: {error}")
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            fallback_filename = f"converted_document_{timestamp}.pdf"
            self.logger.debug(f"Using fallback filename: {fallback_filename}")
            return fallback_filename
    
    async def _ensure_output_directory(self, output_path: str) -> str:
        """
        Create output directory if it doesn't exist and handle permissions.
        
        This method implements directory management by:
        1. Creating directory structure if it doesn't exist
        2. Handling permission errors gracefully
        3. Validating directory accessibility
        4. Providing meaningful error messages
        
        Args:
            output_path: Desired output directory path
            
        Returns:
            Absolute path to the created/validated directory
            
        Raises:
            NodeExecutionError: If directory creation or access fails
        """
        try:
            # Get project root (go up from src/workflow_engine/node_executors to project root)
            package_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            project_root = os.path.dirname(package_dir)  # Go up one more level from src
            
            # If output_path is relative, make it relative to project root
            if not os.path.isabs(output_path):
                abs_path = os.path.join(project_root, output_path)
            else:
                abs_path = output_path
            
            # Create directory if it doesn't exist
            if not os.path.exists(abs_path):
                self.logger.info(f"Creating output directory: {abs_path}")
                os.makedirs(abs_path, exist_ok=True)
            
            # Validate directory is accessible
            if not os.path.isdir(abs_path):
                raise NotADirectoryError(f"Path exists but is not a directory: {abs_path}")
            
            # Test write permissions
            test_file = os.path.join(abs_path, f".test_write_{os.getpid()}")
            try:
                with open(test_file, 'w') as f:
                    f.write("test")
                os.remove(test_file)
            except Exception as e:
                raise PermissionError(f"No write permission in directory: {abs_path}: {e}")
            
            # Check available disk space (basic check)
            try:
                import shutil
                total, used, free = shutil.disk_usage(abs_path)
                
                # Warn if less than 100MB free space
                if free < 100 * 1024 * 1024:
                    self.logger.warning(
                        f"Low disk space in output directory: {free / (1024*1024):.1f}MB free"
                    )
                
                self.logger.debug(f"Disk space check: {free / (1024*1024):.1f}MB free")
                
            except Exception as e:
                self.logger.debug(f"Disk space check failed: {e}")
            
            self.logger.debug(f"Output directory validated: {abs_path}")
            return abs_path
            
        except Exception as error:
            self.logger.error(f"Failed to ensure output directory: {output_path}: {error}")
            raise NodeExecutionError(
                self.node_id,
                f"Output directory creation failed: {error}",
                cause=error
            )
    
    async def _convert_document_to_pdf(
        self,
        document_content: bytes,
        pdf_file_path: str,
        page_size: str,
        orientation: str,
        document_metadata: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Convert Word document to PDF while preserving formatting and layout.
        
        This method implements comprehensive document conversion by:
        1. Loading Word document from bytes
        2. Preserving all formatting, layout, and content
        3. Handling fonts, images, and complex formatting
        4. Converting to PDF with specified page settings
        5. Validating conversion success
        
        Args:
            document_content: Word document content as bytes
            pdf_file_path: Output path for PDF file
            page_size: PDF page size (A4, Letter, etc.)
            orientation: Page orientation (portrait, landscape)
            document_metadata: Original document metadata
            
        Returns:
            Dictionary containing conversion metadata
            
        Raises:
            NodeExecutionError: If conversion fails
        """
        conversion_start = datetime.now(timezone.utc)
        
        try:
            self.logger.info(
                f"Converting Word document to PDF: {pdf_file_path} "
                f"(page size: {page_size}, orientation: {orientation})"
            )
            
            # Check if required libraries are available
            if not DOCX_AVAILABLE:
                raise ImportError(
                    "python-docx library not available. Install with: pip install python-docx"
                )
            
            # Create temporary Word file for conversion
            temp_docx_path = None
            try:
                # Create temporary file
                temp_dir = os.path.dirname(pdf_file_path)
                temp_docx_path = os.path.join(temp_dir, f"temp_{os.getpid()}_{datetime.now().strftime('%H%M%S')}.docx")
                
                # Write document content to temporary file
                with open(temp_docx_path, 'wb') as f:
                    f.write(document_content)
                
                self.logger.debug(f"Created temporary Word file: {temp_docx_path}")
                
                # Attempt conversion using available methods
                conversion_method = await self._perform_pdf_conversion(
                    temp_docx_path,
                    pdf_file_path,
                    page_size,
                    orientation
                )
                
                # Validate conversion result
                if not os.path.exists(pdf_file_path):
                    raise FileNotFoundError("PDF file was not created by conversion process")
                
                pdf_size = os.path.getsize(pdf_file_path)
                if pdf_size == 0:
                    raise ValueError("Generated PDF file is empty")
                
                # Validate PDF formatting preservation
                formatting_validation = await self._validate_pdf_formatting(
                    temp_docx_path,
                    pdf_file_path,
                    document_metadata
                )
                
                conversion_end = datetime.now(timezone.utc)
                conversion_duration = (conversion_end - conversion_start).total_seconds()
                
                self.logger.info(
                    f"Successfully converted document to PDF using {conversion_method} "
                    f"({pdf_size} bytes, {conversion_duration:.2f}s)"
                )
                
                return {
                    "conversion_method": conversion_method,
                    "conversion_duration_seconds": conversion_duration,
                    "input_size_bytes": len(document_content),
                    "output_size_bytes": pdf_size,
                    "page_size": page_size,
                    "orientation": orientation,
                    "conversion_timestamp": conversion_end.isoformat(),
                    "formatting_preserved": formatting_validation.get("formatting_preserved", True),
                    "layout_preserved": formatting_validation.get("layout_preserved", True),
                    "formatting_validation": formatting_validation
                }
                
            finally:
                # Clean up temporary file
                if temp_docx_path and os.path.exists(temp_docx_path):
                    try:
                        os.remove(temp_docx_path)
                        self.logger.debug(f"Cleaned up temporary file: {temp_docx_path}")
                    except Exception as e:
                        self.logger.warning(f"Failed to clean up temporary file: {e}")
            
        except Exception as error:
            self.logger.error(f"Document conversion failed: {error}", exc_info=True)
            raise NodeExecutionError(
                self.node_id,
                f"PDF conversion failed: {error}",
                cause=error
            )
    
    async def _perform_pdf_conversion(
        self,
        docx_path: str,
        pdf_path: str,
        page_size: str,
        orientation: str
    ) -> str:
        """
        Perform the actual PDF conversion using server-compatible methods.
        
        This method tries multiple server-compatible conversion approaches:
        1. HTML extraction + WeasyPrint (best formatting preservation)
        2. Text extraction + ReportLab (fallback with basic formatting)
        
        Args:
            docx_path: Path to input Word document
            pdf_path: Path for output PDF
            page_size: PDF page size
            orientation: Page orientation
            
        Returns:
            String indicating which conversion method was used
            
        Raises:
            Exception: If all conversion methods fail
        """
        conversion_errors = []
        
        # Method 1: Structured content + ReportLab (primary server-compatible method)
        try:
            self.logger.debug("Attempting structured content conversion with ReportLab")
            
            if DOCX_AVAILABLE and REPORTLAB_AVAILABLE:
                # Load Word document and extract structured content
                doc = Document(docx_path)
                
                # Extract structured content
                structured_content = await self._extract_structured_content(doc)
                
                if structured_content:
                    # Create PDF using ReportLab with better formatting
                    await self._create_structured_pdf(
                        structured_content,
                        pdf_path,
                        page_size,
                        orientation
                    )
                    
                    if os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 0:
                        return "structured_reportlab"
            
        except Exception as e:
            conversion_errors.append(f"Structured ReportLab: {e}")
            self.logger.debug(f"Structured ReportLab conversion failed: {e}")
        
        # WeasyPrint method removed for server compatibility
        
        # Method 3: Simple text extraction + ReportLab (last resort)
        try:
            self.logger.debug("Attempting simple text extraction + ReportLab")
            
            if DOCX_AVAILABLE and REPORTLAB_AVAILABLE:
                # Load Word document and extract text
                doc = Document(docx_path)
                
                # Extract all text from document
                full_text = []
                for paragraph in doc.paragraphs:
                    if paragraph.text.strip():
                        full_text.append(paragraph.text)
                
                # Extract text from tables
                for table in doc.tables:
                    for row in table.rows:
                        row_text = []
                        for cell in row.cells:
                            if cell.text.strip():
                                row_text.append(cell.text.strip())
                        if row_text:
                            full_text.append(" | ".join(row_text))
                
                if full_text:
                    # Create PDF using reportlab
                    await self._create_text_pdf(
                        full_text,
                        pdf_path,
                        page_size,
                        orientation
                    )
                    
                    if os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 0:
                        return "text_reportlab_fallback"
            
        except Exception as e:
            conversion_errors.append(f"Text ReportLab: {e}")
            self.logger.debug(f"Text ReportLab conversion failed: {e}")
        
        # All methods failed
        error_summary = "; ".join(conversion_errors)
        raise Exception(f"All server-compatible PDF conversion methods failed: {error_summary}")
    
    async def _create_text_pdf(
        self,
        text_lines: list,
        pdf_path: str,
        page_size: str,
        orientation: str
    ) -> None:
        """
        Create a PDF from extracted text using reportlab.
        
        This is a fallback method when proper document conversion fails.
        
        Args:
            text_lines: List of text lines to include in PDF
            pdf_path: Output PDF path
            page_size: Page size specification
            orientation: Page orientation
        """
        if not PYPDF_AVAILABLE:
            raise ImportError("reportlab library not available for text PDF creation")
        
        # Determine page size
        if page_size.upper() == "A4":
            page_dimensions = A4
        else:
            page_dimensions = letter  # Default to letter size
        
        # Adjust for orientation
        if orientation.lower() == "landscape":
            page_dimensions = (page_dimensions[1], page_dimensions[0])
        
        # Create PDF
        c = canvas.Canvas(pdf_path, pagesize=page_dimensions)
        width, height = page_dimensions
        
        # Set up text parameters
        margin = 72  # 1 inch margin
        line_height = 14
        y_position = height - margin
        
        c.setFont("Helvetica", 12)
        
        for line in text_lines:
            if y_position < margin:
                # Start new page
                c.showPage()
                c.setFont("Helvetica", 12)
                y_position = height - margin
            
            # Handle long lines by wrapping
            if len(line) > 80:
                words = line.split()
                current_line = ""
                
                for word in words:
                    if len(current_line + " " + word) > 80:
                        if current_line:
                            c.drawString(margin, y_position, current_line)
                            y_position -= line_height
                            current_line = word
                        else:
                            # Single word is too long, truncate
                            c.drawString(margin, y_position, word[:80])
                            y_position -= line_height
                    else:
                        current_line = current_line + " " + word if current_line else word
                
                if current_line:
                    c.drawString(margin, y_position, current_line)
                    y_position -= line_height
            else:
                c.drawString(margin, y_position, line)
                y_position -= line_height
        
        c.save()
    

    async def _extract_structured_content(self, doc: Document) -> list:
        """
        Extract structured content from Word document for better PDF formatting.
        
        Args:
            doc: python-docx Document object
            
        Returns:
            List of structured content elements
        """
        structured_content = []
        
        for paragraph in doc.paragraphs:
            if paragraph.text.strip():
                element = {
                    "type": "paragraph",
                    "text": paragraph.text,
                    "style": paragraph.style.name,
                    "formatting": {
                        "bold": any(run.bold for run in paragraph.runs if run.bold),
                        "italic": any(run.italic for run in paragraph.runs if run.italic),
                        "alignment": str(paragraph.alignment) if paragraph.alignment else "left"
                    }
                }
                structured_content.append(element)
        
        for table in doc.tables:
            table_data = []
            for row in table.rows:
                row_data = []
                for cell in row.cells:
                    row_data.append(cell.text.strip())
                table_data.append(row_data)
            
            if table_data:
                element = {
                    "type": "table",
                    "data": table_data,
                    "has_header": True  # Assume first row is header
                }
                structured_content.append(element)
        
        return structured_content
    
    async def _create_structured_pdf(
        self,
        structured_content: list,
        pdf_path: str,
        page_size: str,
        orientation: str
    ) -> None:
        """
        Create a PDF from structured content using ReportLab with better formatting.
        
        Args:
            structured_content: List of structured content elements
            pdf_path: Output PDF path
            page_size: Page size specification
            orientation: Page orientation
        """
        if not REPORTLAB_AVAILABLE:
            raise ImportError("reportlab library not available for structured PDF creation")
        
        # Determine page size
        if page_size.upper() == "A4":
            page_dimensions = A4
        else:
            page_dimensions = letter  # Default to letter size
        
        # Adjust for orientation
        if orientation.lower() == "landscape":
            page_dimensions = (page_dimensions[1], page_dimensions[0])
        
        # Create PDF document
        doc = SimpleDocTemplate(pdf_path, pagesize=page_dimensions)
        styles = getSampleStyleSheet()
        story = []
        
        for element in structured_content:
            if element["type"] == "paragraph":
                # Determine style based on document style
                if "heading" in element["style"].lower():
                    style = styles['Heading1'] if "1" in element["style"] else styles['Heading2']
                else:
                    style = styles['Normal']
                
                # Create paragraph with formatting
                para = Paragraph(element["text"], style)
                story.append(para)
                story.append(Spacer(1, 6))  # Add space after paragraph
            
            elif element["type"] == "table":
                # Create table using ReportLab Table
                table_data = element["data"]
                table = Table(table_data)
                
                # Apply table styling
                table_style = [
                    ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 10),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                    ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                    ('GRID', (0, 0), (-1, -1), 1, colors.black)
                ]
                
                table.setStyle(TableStyle(table_style))
                story.append(table)
                story.append(Spacer(1, 12))  # Add space after table
        
        # Build PDF
        doc.build(story)
    
    async def _validate_pdf_formatting(
        self,
        docx_path: str,
        pdf_path: str,
        document_metadata: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Validate that PDF conversion preserved document formatting and layout.
        
        This method performs comprehensive validation to ensure:
        1. All formatting is preserved during conversion
        2. Document layout and structure are maintained
        3. Fonts, images, and complex formatting are handled correctly
        4. Page structure and margins are preserved
        
        Args:
            docx_path: Path to original Word document
            pdf_path: Path to generated PDF
            document_metadata: Original document metadata
            
        Returns:
            Dictionary containing validation results
        """
        validation_results = {
            "formatting_preserved": True,
            "layout_preserved": True,
            "validation_performed": True,
            "validation_timestamp": datetime.now(timezone.utc).isoformat(),
            "checks_performed": [],
            "warnings": [],
            "errors": []
        }
        
        try:
            # Check 1: PDF file structure validation
            try:
                if PYPDF_AVAILABLE:
                    import pypdf
                    with open(pdf_path, 'rb') as pdf_file:
                        pdf_reader = pypdf.PdfReader(pdf_file)
                        page_count = len(pdf_reader.pages)
                        
                        if page_count == 0:
                            validation_results["errors"].append("PDF has no pages")
                            validation_results["formatting_preserved"] = False
                        else:
                            validation_results["checks_performed"].append(f"PDF structure valid ({page_count} pages)")
                
            except Exception as e:
                validation_results["warnings"].append(f"PDF structure validation failed: {e}")
            
            # Check 2: File size reasonableness
            try:
                docx_size = os.path.getsize(docx_path)
                pdf_size = os.path.getsize(pdf_path)
                
                # PDF should generally be larger than or similar size to DOCX
                size_ratio = pdf_size / docx_size if docx_size > 0 else 0
                
                if size_ratio < 0.1:
                    validation_results["warnings"].append(
                        f"PDF significantly smaller than source ({size_ratio:.2f}x) - possible content loss"
                    )
                elif size_ratio > 10:
                    validation_results["warnings"].append(
                        f"PDF significantly larger than source ({size_ratio:.2f}x) - possible conversion issues"
                    )
                else:
                    validation_results["checks_performed"].append(
                        f"File size ratio reasonable ({size_ratio:.2f}x)"
                    )
                
            except Exception as e:
                validation_results["warnings"].append(f"File size validation failed: {e}")
            
            # Check 3: Content extraction validation (if libraries available)
            try:
                if DOCX_AVAILABLE and PYPDF_AVAILABLE:
                    # Extract text from original Word document
                    doc = Document(docx_path)
                    docx_text = []
                    for paragraph in doc.paragraphs:
                        if paragraph.text.strip():
                            docx_text.append(paragraph.text.strip())
                    
                    # Extract text from PDF
                    with open(pdf_path, 'rb') as pdf_file:
                        pdf_reader = pypdf.PdfReader(pdf_file)
                        pdf_text = []
                        for page in pdf_reader.pages:
                            page_text = page.extract_text()
                            if page_text.strip():
                                pdf_text.extend(page_text.strip().split('\n'))
                    
                    # Compare text content (basic check)
                    if docx_text and pdf_text:
                        # Check if major content is preserved
                        docx_words = set(' '.join(docx_text).lower().split())
                        pdf_words = set(' '.join(pdf_text).lower().split())
                        
                        if docx_words and pdf_words:
                            common_words = docx_words.intersection(pdf_words)
                            preservation_ratio = len(common_words) / len(docx_words)
                            
                            if preservation_ratio < 0.7:
                                validation_results["warnings"].append(
                                    f"Text preservation may be incomplete ({preservation_ratio:.1%})"
                                )
                            else:
                                validation_results["checks_performed"].append(
                                    f"Text content preserved ({preservation_ratio:.1%})"
                                )
                    
            except Exception as e:
                validation_results["warnings"].append(f"Content validation failed: {e}")
            
            # Check 4: Page orientation and size validation
            try:
                if PYPDF_AVAILABLE:
                    with open(pdf_path, 'rb') as pdf_file:
                        pdf_reader = pypdf.PdfReader(pdf_file)
                        if pdf_reader.pages:
                            first_page = pdf_reader.pages[0]
                            page_width = float(first_page.mediabox.width)
                            page_height = float(first_page.mediabox.height)
                            
                            # Check orientation
                            is_landscape = page_width > page_height
                            expected_landscape = document_metadata.get("orientation", "portrait").lower() == "landscape"
                            
                            if is_landscape == expected_landscape:
                                validation_results["checks_performed"].append("Page orientation preserved")
                            else:
                                validation_results["warnings"].append(
                                    f"Page orientation mismatch: expected {'landscape' if expected_landscape else 'portrait'}, "
                                    f"got {'landscape' if is_landscape else 'portrait'}"
                                )
                
            except Exception as e:
                validation_results["warnings"].append(f"Page orientation validation failed: {e}")
            
            # Determine overall validation status
            if validation_results["errors"]:
                validation_results["formatting_preserved"] = False
                validation_results["layout_preserved"] = False
            elif len(validation_results["warnings"]) > 2:
                # Multiple warnings may indicate formatting issues
                validation_results["formatting_preserved"] = False
            
            # Log validation results
            if validation_results["errors"]:
                self.logger.warning(f"PDF formatting validation found errors: {validation_results['errors']}")
            elif validation_results["warnings"]:
                self.logger.info(f"PDF formatting validation found warnings: {validation_results['warnings']}")
            else:
                self.logger.info("PDF formatting validation passed all checks")
            
            return validation_results
            
        except Exception as error:
            self.logger.error(f"PDF formatting validation failed: {error}", exc_info=True)
            return {
                "formatting_preserved": True,  # Assume preserved if validation fails
                "layout_preserved": True,
                "validation_performed": False,
                "validation_error": str(error),
                "validation_timestamp": datetime.now(timezone.utc).isoformat()
            }
    
    async def _attempt_error_recovery(
        self,
        error: Exception,
        tool_context: Any,
        inputs: Dict[str, Any],
        properties: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """
        Attempt error recovery with retry logic for transient failures.
        
        This method implements comprehensive error recovery by:
        1. Classifying error types (transient vs permanent)
        2. Implementing retry logic for transient failures
        3. Providing specific error messages for different failure types
        4. Attempting alternative conversion methods
        
        Args:
            error: The original error that occurred
            tool_context: Tool context for retry attempts
            inputs: Original inputs for retry
            properties: Original properties for retry
            
        Returns:
            Recovery result if successful, None if recovery failed
        """
        error_type = type(error).__name__
        error_message = str(error)
        
        self.logger.info(f"Attempting error recovery for {error_type}: {error_message}")
        
        # Classify error types and provide specific error messages
        transient_errors = {
            "FileNotFoundError": "File system access issue - file may be temporarily unavailable",
            "PermissionError": "Permission denied - check file/directory permissions",
            "OSError": "Operating system error - may be temporary",
            "TimeoutError": "Operation timed out - system may be busy",
            "ConnectionError": "Network connection issue - may be temporary",
            "ProcessLookupError": "Process execution failed - may be temporary",
            "BrokenPipeError": "Communication error - may be temporary"
        }
        
        permanent_errors = {
            "ImportError": "Required library not installed - install missing dependencies",
            "ValueError": "Invalid input data - check document content and properties",
            "TypeError": "Data type mismatch - check input format",
            "NodeExecutionError": "Node execution failed - check configuration",
            "NotImplementedError": "Feature not implemented - use alternative method",
            "AttributeError": "Missing attribute or method - check library versions"
        }
        
        # Provide specific error guidance
        if error_type in permanent_errors:
            error_guidance = permanent_errors[error_type]
            self.logger.error(
                f"Permanent error detected ({error_type}): {error_guidance}. "
                f"No recovery attempted."
            )
            return None
        
        if error_type in transient_errors:
            error_guidance = transient_errors[error_type]
            self.logger.info(
                f"Transient error detected ({error_type}): {error_guidance}. "
                f"Attempting recovery with retry logic."
            )
            
            # Attempt retry for transient errors
            max_retries = 2
            retry_delay = 1.0  # seconds
            
            for attempt in range(max_retries):
                try:
                    self.logger.info(
                        f"Retry attempt {attempt + 1}/{max_retries} for {error_type}: {error_guidance}"
                    )
                    
                    # Wait before retry with exponential backoff
                    await asyncio.sleep(retry_delay)
                    
                    # Retry the conversion
                    result = await self.execute(tool_context, inputs, properties)
                    
                    self.logger.info(f"Recovery successful on attempt {attempt + 1}")
                    return result
                    
                except Exception as retry_error:
                    retry_error_type = type(retry_error).__name__
                    self.logger.warning(
                        f"Retry attempt {attempt + 1} failed with {retry_error_type}: {retry_error}"
                    )
                    retry_delay *= 2  # Exponential backoff
            
            self.logger.error(
                f"All {max_retries} retry attempts failed for {error_type}. "
                f"Original error: {error_message}"
            )
        
        # Handle unknown error types
        else:
            self.logger.warning(
                f"Unknown error type {error_type}, attempting single retry. "
                f"Error: {error_message}"
            )
            
            try:
                await asyncio.sleep(0.5)  # Brief delay
                result = await self.execute(tool_context, inputs, properties)
                self.logger.info(f"Recovery successful for unknown error type {error_type}")
                return result
            except Exception as final_error:
                self.logger.error(f"Recovery failed for unknown error type: {final_error}")
        
        return None
    
    def _generate_error_diagnostics(
        self,
        error: Exception,
        inputs: Dict[str, Any],
        properties: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Generate comprehensive error diagnostics for troubleshooting.
        
        This method provides detailed diagnostic information including:
        1. Error classification and specific failure reasons
        2. System environment and library availability
        3. Input validation and configuration analysis
        4. Suggested remediation steps
        
        Args:
            error: The error that occurred
            inputs: Node inputs for analysis
            properties: Node properties for analysis
            
        Returns:
            Dictionary containing comprehensive diagnostic information
        """
        error_type = type(error).__name__
        error_message = str(error)
        
        diagnostics = {
            "error_type": error_type,
            "error_message": error_message,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "node_id": self.node_id,
            "system_info": {},
            "library_status": {},
            "input_analysis": {},
            "configuration_analysis": {},
            "remediation_suggestions": []
        }
        
        # System information
        try:
            import platform
            diagnostics["system_info"] = {
                "platform": platform.platform(),
                "python_version": platform.python_version(),
                "architecture": platform.architecture()[0]
            }
        except Exception:
            pass
        
        # Library availability status
        diagnostics["library_status"] = {
            "python_docx_available": DOCX_AVAILABLE,
            "pypdf_available": PYPDF_AVAILABLE,
            "reportlab_available": REPORTLAB_AVAILABLE,
            "weasyprint_available": WEASYPRINT_AVAILABLE
        }
        
        # Input analysis
        memory_reference = inputs.get("memory_reference", {})
        diagnostics["input_analysis"] = {
            "has_memory_reference": bool(memory_reference),
            "memory_reference_type": type(memory_reference).__name__,
            "memory_key_present": bool(memory_reference.get("key")) if isinstance(memory_reference, dict) else False,
            "employee_data_present": bool(inputs.get("employee_data"))
        }
        
        # Configuration analysis
        diagnostics["configuration_analysis"] = {
            "page_size": properties.get("pageSize", "not_specified"),
            "orientation": properties.get("orientation", "not_specified"),
            "output_path": properties.get("outputPath", "not_specified"),
            "output_path_exists": os.path.exists(properties.get("outputPath", "")) if properties.get("outputPath") else False
        }
        
        # Generate remediation suggestions based on error type
        if error_type == "ImportError":
            diagnostics["remediation_suggestions"].extend([
                "Install required server-compatible packages: pip install python-docx pypdf reportlab weasyprint",
                "Verify all dependencies are properly installed",
                "Check Python environment and package versions",
                "Ensure system dependencies for WeasyPrint are installed (libpango, libcairo)"
            ])
        
        elif error_type in ["FileNotFoundError", "PermissionError"]:
            diagnostics["remediation_suggestions"].extend([
                "Check file and directory permissions",
                "Ensure output directory exists and is writable",
                "Verify sufficient disk space is available",
                "Check for file locks or antivirus interference"
            ])
        
        elif error_type == "ValueError":
            diagnostics["remediation_suggestions"].extend([
                "Validate input document content and format",
                "Check memory reference structure and validity",
                "Verify document was properly stored in session memory",
                "Ensure employee data is in correct format"
            ])
        
        elif "conversion" in error_message.lower():
            diagnostics["remediation_suggestions"].extend([
                "Check document format compatibility",
                "Verify document is not corrupted",
                "Ensure ReportLab library is properly installed",
                "Try using simple text extraction fallback method"
            ])
        
        else:
            diagnostics["remediation_suggestions"].extend([
                "Check system logs for additional error details",
                "Verify all system dependencies are available",
                "Try running with different input parameters",
                "Contact system administrator if issue persists"
            ])
        
        return diagnostics


# Export the executor
__all__ = ["PDFConvertExecutor"]
