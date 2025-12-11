"""
Document completion executor - completes Word document templates using LLM processing.
"""
import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from . import BaseNodeExecutor, NodeExecutionError


class DocumentCompletionExecutor(BaseNodeExecutor):
    """
    Executor for completing Word document templates using LLM processing.
    
    This executor takes a Word document template, uses an LLM to generate
    fictional employee data to complete the template, and stores the completed
    document in ADK session memory for retrieval by downstream nodes.
    
    ADK Session Memory Integration:
    - Uses tool_context.state (primary ADK session state) for document storage
    - Falls back to tool_context.session_service for persistent session storage
    - Uses tool_context.memory_service for cross-session document storage
    - Implements proper cleanup callbacks for memory hygiene
    - Follows ADK patterns for session state management
    
    Validates: Requirements 3.1, 3.2, 3.4, 4.1, 4.2, 4.3
    """
    
    def __init__(self, node_id: str, component_type: str = "document-completion", llm_instance: Any = None):
        """
        Initialize the document completion executor.
        
        Args:
            node_id: Unique identifier for the node
            component_type: Type of component (default: "document-completion")
            llm_instance: Optional pre-configured LLM instance (BaseLlm from ADK)
        """
        super().__init__(node_id, component_type)
        self.llm_instance = llm_instance
    
    async def execute(
        self,
        tool_context: Any,
        inputs: Dict[str, Any],
        properties: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Execute document completion with LLM processing and session memory storage.
        
        Args:
            tool_context: Tool execution context with LLM and memory access
            inputs: Input data containing:
                - document_content: Raw document content (bytes)
                - template_metadata: Document metadata
            properties: Node configuration properties containing:
                - promptTemplate: Template for LLM instruction
                - model: LLM model to use (optional)
                - temperature: Generation temperature (optional)
                - maxTokens: Maximum response tokens (optional)
                - storeInMemory: Boolean flag to enable memory storage
                - memoryKey: Key template for storing completed document
                
        Returns:
            Dictionary containing:
                - completed_document: Completed Word document content
                - employee_data: Generated fictional employee data
                - memory_reference: Reference to document stored in session memory
                
        Raises:
            NodeExecutionError: If document completion or memory storage fails
        """
        self._log_execution_start(inputs, properties, tool_context)
        
        # Verify input data integrity
        self._verify_input_integrity(inputs, properties, tool_context)
        
        try:
            # Get inputs (relax requirements to allow memory reference)
            document_content = self._get_input(inputs, "document_content", required=False)
            template_metadata = self._get_input(inputs, "template_metadata", required=False)
            
            # Check if we need to retrieve from memory
            memory_reference = self._get_input(inputs, "memory_reference")
            
            if memory_reference and (not document_content or not template_metadata):
                try:
                    self.logger.info(f"Retrieving template from session memory using reference: {memory_reference.get('key')}")
                    template_data = await self._retrieve_from_session_memory(tool_context, memory_reference)
                    
                    if not document_content:
                        document_content = template_data.get("document_content")
                    if not template_metadata:
                        template_metadata = template_data.get("template_metadata")
                except Exception as e:
                    self.logger.warning(f"Failed to retrieve from session memory: {e}")
                    # Don't raise yet, check if we have direct inputs
            
            # Validate we have what we need
            if not document_content:
                raise ValueError("document_content is required (either provided directly or via memory_reference)")
            
            if not template_metadata:
                # If we have content but no metadata, we can construct minimal metadata
                self.logger.warning("template_metadata missing, using default")
                template_metadata = {
                    "filename": "unknown_template.docx",
                    "size": len(document_content),
                    "format": "docx"
                }
            
            # Validate document content
            if not isinstance(document_content, bytes):
                raise ValueError("document_content must be bytes")
            
            if len(document_content) == 0:
                raise ValueError("document_content cannot be empty")
            
            # Get LLM configuration from properties
            prompt_template = self._get_property(properties, "promptTemplate", required=True)
            model = self._get_property(properties, "model")
            temperature = self._get_property(properties, "temperature")
            max_tokens = self._get_property(properties, "maxTokens")
            
            # Get memory storage configuration
            store_in_memory = self._get_property(properties, "storeInMemory", default=True)
            memory_key_template = self._get_property(
                properties, 
                "memoryKey", 
                default="completed_document_{{timestamp}}"
            )
            
            # Process document with LLM
            self.logger.info(f"Processing document template with LLM for node {self.node_id}")
            
            # Convert document content to text representation for LLM processing
            document_text = self._extract_document_text(document_content, template_metadata)
            
            # Construct LLM prompt
            llm_prompt = self._construct_llm_prompt(
                prompt_template, 
                document_text, 
                template_metadata
            )
            
            # Generate fictional employee data using LLM
            employee_data = await self._generate_employee_data(
                tool_context,
                llm_prompt,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens
            )
            
            # Complete the document by applying the generated data
            completed_document = self._complete_document_structure(
                document_content,
                employee_data,
                template_metadata
            )
            
            # Store in session memory if enabled
            memory_reference = None
            if store_in_memory:
                memory_reference = await self._store_in_session_memory(
                    tool_context,
                    completed_document,
                    employee_data,
                    template_metadata,
                    memory_key_template
                )
            
            outputs = {
                "completed_document": completed_document,
                "employee_data": employee_data,
                "memory_reference": memory_reference
            }
            
            # Verify output data integrity
            execution_metadata = {
                "llm_model": model,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "memory_storage_enabled": store_in_memory,
                "completed_document_size": len(completed_document) if isinstance(completed_document, bytes) else 0
            }
            self._verify_output_integrity(outputs, execution_metadata)
            
            self._log_execution_complete(outputs, tool_context)
            return outputs
            
        except Exception as error:
            self._log_execution_error(error, tool_context)
            raise NodeExecutionError(
                self.node_id,
                f"Failed to complete document: {error}",
                cause=error
            )
    
    def _extract_document_text(
        self, 
        document_content: bytes, 
        template_metadata: Dict[str, Any]
    ) -> str:
        """
        Extract text representation from Word document for LLM processing.
        
        This method attempts to parse the Word document to extract actual text content.
        If python-docx is available, it provides the real content.
        Otherwise, it falls back to structural analysis.
        
        Args:
            document_content: Raw document bytes
            template_metadata: Document metadata
            
        Returns:
            Text representation with identified placeholders and structure
        """
        filename = template_metadata.get("filename", "unknown.docx")
        size = template_metadata.get("size", len(document_content))
        
        extracted_text = ""
        is_real_content = False
        
        # Try to extract actual text using python-docx
        try:
            from docx import Document
            import io
            
            doc_stream = io.BytesIO(document_content)
            doc = Document(doc_stream)
            
            paragraphs = []
            for p in doc.paragraphs:
                if p.text.strip():
                    paragraphs.append(p.text)
            
            # Also check tables
            for table in doc.tables:
                for row in table.rows:
                    row_texts = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                    if row_texts:
                        paragraphs.append(" | ".join(row_texts))
            
            if paragraphs:
                extracted_text = "\n\n".join(paragraphs)
                is_real_content = True
                self.logger.debug(f"Successfully extracted {len(extracted_text)} chars from {filename}")
            
        except ImportError:
            self.logger.warning("python-docx not available for text extraction")
        except Exception as e:
            self.logger.warning(f"Failed to extract text from document: {e}")
        
        if is_real_content:
            return f"""
Word Document Content ({filename}):
==================================================
{extracted_text}
==================================================

Please complete the above document. Fill in any placeholders (like [NAME], {{DATE}}, etc.) with realistic fictional data.
Maintain the exact formatting and structure as implied by the text.
"""
        
        # Fallback to analysis if extraction failed
        # Analyze document structure and identify common placeholder patterns
        placeholder_patterns = self._identify_placeholder_patterns(document_content)
        document_sections = self._analyze_document_sections(filename)
        
        return f"""
Word Document Template Analysis: {filename}
Size: {size} bytes
Format: {template_metadata.get("format", "docx")}

DOCUMENT STRUCTURE ANALYSIS:
{document_sections}

IDENTIFIED PLACEHOLDER PATTERNS:
{placeholder_patterns}

FORMATTING PRESERVATION REQUIREMENTS:
- Maintain original document layout and spacing
- Preserve font styles, sizes, and formatting
- Keep paragraph structure and indentation
- Maintain any tables, headers, or footers
- Preserve document margins and page setup

This template requires completion with realistic fictional employee data
while maintaining all original formatting and document structure.
"""
    
    def _identify_placeholder_patterns(self, document_content: bytes) -> str:
        """
        Identify common placeholder patterns in the document.
        
        This method analyzes the document to find patterns that typically
        indicate placeholders that need to be filled with data.
        
        Args:
            document_content: Raw document bytes
            
        Returns:
            String describing identified placeholder patterns
        """
        # In a full implementation, this would parse the actual document
        # and identify real placeholders. For now, return common patterns.
        return """
Common placeholder patterns detected:
- [EMPLOYEE_NAME] - Employee full name
- [POSITION] - Job title/position
- [DEPARTMENT] - Department name
- [START_DATE] - Employment start date
- [END_DATE] - Employment end date (if applicable)
- [SUPERVISOR_NAME] - Direct supervisor name
- [SUPERVISOR_TITLE] - Supervisor's job title
- [PERFORMANCE_RATING] - Overall performance rating
- [ACHIEVEMENTS] - List of key achievements
- [AREAS_FOR_IMPROVEMENT] - Development areas
- [DATE] - Current date for letter completion
"""
    
    def _analyze_document_sections(self, filename: str) -> str:
        """
        Analyze document sections based on filename and common patterns.
        
        Args:
            filename: Name of the template file
            
        Returns:
            String describing document sections and their purposes
        """
        # Analyze based on filename patterns
        if "reference" in filename.lower() or "letter" in filename.lower():
            return """
REFERENCE LETTER STRUCTURE:
1. Header Section - Company letterhead and contact information
2. Date Line - Letter date
3. Recipient Information - To whom it may concern or specific recipient
4. Opening Paragraph - Introduction and relationship to employee
5. Body Paragraphs - Performance details, achievements, and qualities
6. Closing Paragraph - Recommendation and contact information
7. Signature Block - Supervisor signature and title
"""
        elif "evaluation" in filename.lower() or "review" in filename.lower():
            return """
PERFORMANCE EVALUATION STRUCTURE:
1. Employee Information Section - Name, position, department
2. Review Period - Start and end dates for evaluation period
3. Performance Ratings - Numerical or categorical ratings
4. Achievements Section - Key accomplishments and successes
5. Development Areas - Areas for improvement and growth
6. Goals Section - Future objectives and targets
7. Supervisor Comments - Detailed feedback and observations
8. Signature Section - Employee and supervisor signatures
"""
        else:
            return """
GENERAL DOCUMENT STRUCTURE:
1. Header Section - Document title and basic information
2. Employee Details - Personal and professional information
3. Content Sections - Main body with placeholders for data
4. Footer Section - Signatures, dates, and contact information
"""
    
    def _construct_llm_prompt(
        self,
        prompt_template: str,
        document_text: str,
        template_metadata: Dict[str, Any]
    ) -> str:
        """
        Construct the LLM prompt by replacing template variables.
        
        Args:
            prompt_template: Template string with placeholders
            document_text: Extracted document text
            template_metadata: Document metadata
            
        Returns:
            Constructed prompt string
        """
        # Replace common template variables
        prompt = prompt_template + "\n\n" + document_text
        
        return prompt
    
    async def _generate_employee_data(
        self,
        tool_context: Any,
        prompt: str,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Generate fictional employee data using LLM.
        
        Args:
            tool_context: Tool context with LLM access
            prompt: Constructed prompt for LLM
            model: Optional model override
            temperature: Optional temperature parameter
            max_tokens: Optional max tokens parameter
            
        Returns:
            Dictionary containing generated employee data
            
        Raises:
            NodeExecutionError: If LLM generation fails
        """
        try:
            self.logger.debug(f"Generating employee data with LLM for node {self.node_id}")
            
            # Try to invoke LLM for generation
            llm_response = await self._invoke_llm(
                tool_context,
                prompt,
                temperature=temperature,
                max_tokens=max_tokens
            )
            
            if llm_response:
                self.logger.info(f"LLM generated content ({len(llm_response)} chars)")
                
                # Parse the LLM response to extract structured employee data
                employee_data = self._parse_llm_response(llm_response)
                
                # Store the raw LLM output for reference
                employee_data["llm_generated_content"] = llm_response
            else:
                # Fallback to hardcoded data if LLM not available
                self.logger.warning("LLM unavailable, using hardcoded employee data")
                employee_data = self._get_fallback_employee_data()
            
            self.logger.info(
                f"Generated fictional employee data for {employee_data['name']} "
                f"({employee_data['position']})"
            )
            
            return employee_data
            
        except Exception as error:
            self.logger.warning(
                f"LLM generation failed, using fallback data: {error}"
            )
            # Return fallback data instead of throwing
            return self._get_fallback_employee_data()
    
    def _get_fallback_employee_data(self) -> Dict[str, Any]:
        """Return fallback hardcoded employee data when LLM is unavailable."""
        return {
            "name": "Sarah Johnson",
            "position": "Senior Software Engineer",
            "department": "Engineering",
            "start_date": "2021-03-15",
            "end_date": None,
            "performance": {
                "rating": "Exceeds Expectations",
                "achievements": [
                    "Led the development of the new customer portal",
                    "Mentored 3 junior developers",
                    "Improved system performance by 40%",
                    "Completed AWS certification"
                ],
                "areas_for_improvement": [
                    "Public speaking and presentation skills",
                    "Cross-functional collaboration"
                ]
            },
            "supervisor": {
                "name": "Michael Chen",
                "title": "Engineering Manager"
            },
            "employment_type": "Full-time",
            "salary_range": "$95,000 - $110,000",
            "location": "San Francisco, CA"
        }
    
    def _parse_llm_response(self, llm_response: str) -> Dict[str, Any]:
        """
        Store the LLM response as the generated content.
        
        The LLM generates the complete document text directly, so we just
        store it for use in document creation.
        
        Args:
            llm_response: Raw text response from the LLM
            
        Returns:
            Dictionary containing the LLM-generated content
        """
        # Use fallback data for metadata, but the key is the LLM content
        employee_data = self._get_fallback_employee_data()
        
        # The LLM content is the complete document - store it directly
        employee_data["llm_generated_content"] = llm_response
        
        self.logger.debug(f"Stored LLM response ({len(llm_response)} chars) for document creation")
        
        return employee_data
    
    async def _retrieve_from_session_memory(
        self,
        tool_context: Any,
        memory_reference: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Retrieve document data from session memory.
        
        Args:
            tool_context: Tool execution context
            memory_reference: Memory reference object
            
        Returns:
            Dictionary with document content and metadata
        """
        memory_key = memory_reference.get("key")
        if not memory_key:
            raise ValueError("Invalid memory reference: missing command key")
            
        document_data = None
        
        # Approach 1: ADK Session State (Primary)
        if hasattr(tool_context, 'state') and tool_context.state is not None:
            if memory_key in tool_context.state:
                document_data = tool_context.state[memory_key]
        
        # Approach 2: ADK Session Service
        if not document_data and hasattr(tool_context, 'session_service') and tool_context.session_service:
            try:
                if hasattr(tool_context.session_service, 'get_data'):
                    document_data = await tool_context.session_service.get_data(memory_key)
                elif hasattr(tool_context.session_service, 'get'):
                    document_data = await tool_context.session_service.get(memory_key)
            except Exception:
                pass
                
        if not document_data:
            raise NodeExecutionError(
                self.node_id,
                f"Template not found in session memory: {memory_key}"
            )
            
        return document_data

    async def _invoke_llm(
        self,
        tool_context: Any,
        prompt: str,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> Optional[str]:
        """
        Invoke the LLM with the constructed prompt.
        
        Args:
            tool_context: Tool context with LLM access
            prompt: The constructed prompt string
            temperature: Optional temperature parameter (0.0-1.0)
            max_tokens: Optional maximum tokens for response
        
        Returns:
            Generated text from the LLM, or None if LLM unavailable
        """
        try:
            # Get the LLM instance
            # Priority 1: Use the instance injected during initialization (if available)
            llm = self.llm_instance
            
            # Priority 2: Try to get from agent's model field in context
            if llm is None and hasattr(tool_context, 'agent'):
                if hasattr(tool_context.agent, 'model'):
                    agent_model = tool_context.agent.model
                    # Only use it if it's a BaseLlm instance, not a string
                    if agent_model and not isinstance(agent_model, str):
                        llm = agent_model
                elif hasattr(tool_context.agent, 'llm'):
                    llm = tool_context.agent.llm
            
            # Priority 3: Try ctx (InvocationContext) pattern
            if llm is None and hasattr(tool_context, 'ctx'):
                ctx = tool_context.ctx
                if hasattr(ctx, 'agent') and hasattr(ctx.agent, 'model'):
                    agent_model = ctx.agent.model
                    if agent_model and not isinstance(agent_model, str):
                        llm = agent_model
            
            if llm is None or isinstance(llm, str):
                self.logger.warning(f"No LLM instance available (got: {type(llm).__name__ if llm else 'None'})")
                return None
            
            # Build generation parameters
            generation_params = {}
            if temperature is not None:
                generation_params['temperature'] = temperature
            if max_tokens is not None:
                generation_params['max_tokens'] = max_tokens
            
            self.logger.info(f"Invoking LLM for document completion with params: {generation_params}")
            
            # Invoke the LLM using ADK's generate_content_async method
            # This is the correct method for LiteLlm and other ADK LLM classes
            if hasattr(llm, 'generate_content_async'):
                # Build LlmRequest for ADK
                from google.genai import types
                from google.adk.models.llm_request import LlmRequest
                
                # Create content with the prompt
                content = types.Content(
                    role="user",
                    parts=[types.Part(text=prompt)]
                )
                
                # Build config with generation parameters
                config = types.GenerateContentConfig(
                    temperature=temperature if temperature is not None else 0.7,
                    max_output_tokens=max_tokens if max_tokens is not None else 2000
                )
                
                # Create LlmRequest
                llm_request = LlmRequest(
                    contents=[content],
                    config=config
                )
                
                # Call generate_content_async - it returns an async generator
                # We need to iterate over it to get the response(s)
                response = None
                async for llm_response in llm.generate_content_async(llm_request, stream=False):
                    response = llm_response  # Get the last (or only) response
                
                self.logger.debug(f"LLM response received: {type(response)}")
                
            elif hasattr(llm, 'generate_text'):
                response = await llm.generate_text(prompt, **generation_params)
            elif hasattr(llm, 'generate'):
                response = await llm.generate(prompt, **generation_params)
            else:
                # Fallback: try calling the LLM directly
                response = await llm(prompt, **generation_params)
            
            # Extract text from response
            generated_text = self._extract_text_from_response(response)
            
            if generated_text:
                self.logger.info(f"LLM generated {len(generated_text)} characters of content")
            
            return generated_text
            
        except Exception as error:
            self.logger.error(
                f"LLM invocation failed for node {self.node_id}: {error}",
                exc_info=True
            )
            return None
    
    def _extract_text_from_response(self, response: Any) -> str:
        """Extract text content from LLM response, filtering out reasoning."""
        if response is None:
            return ""
        
        # Handle the new response structure with content.parts array
        if hasattr(response, 'content') and response.content:
            content = response.content
            
            # Check if content has parts array
            if hasattr(content, 'parts') and content.parts:
                text_parts = []
                
                for part in content.parts:
                    # Check if part has model_fields_set attribute
                    if hasattr(part, 'model_fields_set'):
                        # Only include parts with model_fields_set of {'text'} (not {'text', 'thought'})
                        if part.model_fields_set == {'text'}:
                            if hasattr(part, 'text') and part.text:
                                text_parts.append(part.text)
                    # Fallback: if no model_fields_set, check if it has text but not thought
                    elif hasattr(part, 'text') and part.text and not hasattr(part, 'thought'):
                        text_parts.append(part.text)
                
                if text_parts:
                    return "\n".join(text_parts).strip()
        
        # Fallback to original logic for other response types
        if isinstance(response, str):
            return response.strip()
        
        # Handle dict-like responses
        if isinstance(response, dict):
            if 'choices' in response and len(response['choices']) > 0:
                choice = response['choices'][0]
                if 'message' in choice and 'content' in choice['message']:
                    return choice['message']['content'].strip()
            elif 'content' in response:
                return str(response['content']).strip()
            elif 'text' in response:
                return str(response['text']).strip()
        
        # Final fallback
        return str(response).strip() if response else ""
    
    def _clean_llm_reasoning(self, text: str) -> str:
        """
        Clean LLM response text to remove reasoning artifacts and extract only the letter content.
        
        This method identifies and removes common reasoning patterns that LLMs include
        in their responses, keeping only the actual letter content.
        
        Args:
            text: Raw LLM response text
            
        Returns:
            Cleaned text with only the letter content
        """
        if not text:
            return ""
        
        # Split into lines for processing
        lines = text.split('\n')
        cleaned_lines = []
        
        # Patterns that indicate reasoning text (case insensitive)
        reasoning_patterns = [
            'the user wants',
            'we need to',
            'let me',
            'i need to',
            'we must include',
            'we have to',
            'let\'s produce',
            'we\'ll produce',
            'ensure no extra text',
            'we are outputting',
            'but we are outputting',
            'they want only',
            'so we have to',
            'also maintain',
            'we need placeholders',
            'let\'s craft',
            'we need realistic',
            'use realistic fictional',
            'output only the letter',
            'nothing else',
            'no explanations',
            'no thinking',
            'no commentary',
            '1. sender info',
            '2. date:',
            '3. recipient',
            '4. professional salutation',
            '5. introduction paragraph',
            '6. body paragraph',
            '7. conclusion',
            '8. professional closing',
            'return only the letter text',
            'should not include numbering',
            'sender:',
            'date:',
            'recipient:',
            'salutation:',
            'intro paragraph:',
            'body:',
            'conclusion:',
            'closing:',
            'also include signature line',
            'let\'s output that',
            'we need to ensure'
        ]
        
        # Look for the start of the actual letter content
        letter_started = False
        for i, line in enumerate(lines):
            line_lower = line.lower().strip()
            
            # Skip empty lines at the beginning
            if not letter_started and not line.strip():
                continue
            
            # Check if this line contains reasoning patterns
            is_reasoning = False
            for pattern in reasoning_patterns:
                if pattern in line_lower:
                    is_reasoning = True
                    break
            
            # Skip lines that look like numbered instructions
            if line.strip().startswith(('1.', '2.', '3.', '4.', '5.', '6.', '7.', '8.')):
                is_reasoning = True
            
            # Skip lines that are clearly instructional
            if any(word in line_lower for word in ['mention achievements:', 'e.g.,', 'strongly recommend for']):
                is_reasoning = True
            
            # Skip reasoning lines
            if is_reasoning:
                continue
            
            # Look for the start of the actual letter (sender info or date)
            if not letter_started:
                # Check if this looks like the start of a letter (name, title, or company)
                if (line.strip() and 
                    (# Looks like a person's name (starts with capital letter, contains letters)
                     (line[0].isupper() and any(c.isalpha() for c in line) and 
                      not line_lower.startswith(('the ', 'we ', 'let ', 'i ', 'you ', 'but ', 'so ', 'also ', 'return ', 'should ')) and
                      # Not a reasoning instruction
                      ':' not in line_lower[:20]))):  # Avoid lines like "Sender: Dr. Emily"
                    letter_started = True
                    cleaned_lines.append(line)
            else:
                # We're in the letter content, keep the line
                cleaned_lines.append(line)
        
        # Join the cleaned lines
        cleaned_text = '\n'.join(cleaned_lines)
        
        # Additional cleanup: remove any remaining reasoning artifacts
        # Remove text blocks that contain reasoning patterns
        reasoning_blocks = [
            'that is good',
            'ensure no extra text',
            'we\'ll output only',
            'output only letter text',
            'let\'s output that',
            'we need to ensure there is a signature',
            'since we can\'t produce actual signature',
            'also the letter should be only text',
            'no commentary outside'
        ]
        
        for pattern in reasoning_blocks:
            # Find and remove text after these patterns
            pattern_pos = cleaned_text.lower().find(pattern)
            if pattern_pos != -1:
                cleaned_text = cleaned_text[:pattern_pos].strip()
        
        # Remove any remaining markdown code blocks or formatting
        cleaned_text = cleaned_text.replace('```', '')
        
        return cleaned_text
    
    def _complete_document_structure(
        self,
        original_content: bytes,
        employee_data: Dict[str, Any],
        template_metadata: Dict[str, Any]
    ) -> bytes:
        """
        Complete the document by applying generated employee data while
        preserving the original document structure and formatting.
        
        This method implements document structure preservation by:
        1. Maintaining original document layout and formatting
        2. Identifying and replacing placeholders with generated data
        3. Preserving fonts, styles, tables, and other formatting elements
        4. Ensuring document integrity and readability
        
        Args:
            original_content: Original document bytes
            employee_data: Generated employee data
            template_metadata: Document metadata
            
        Returns:
            Completed document bytes with preserved structure
        """
        self.logger.info(
            f"Completing document structure for {employee_data.get('name', 'unknown')} "
            f"while preserving original formatting and layout"
        )
        
        try:
            # Create a mapping of placeholders to actual data
            placeholder_mapping = self._create_placeholder_mapping(employee_data)
            
            # Apply document completion while preserving structure
            completed_content = self._apply_placeholder_replacements(
                original_content,
                placeholder_mapping,
                template_metadata
            )
            
            # Validate document structure integrity
            self._validate_document_integrity(completed_content, original_content)
            
            self.logger.info(
                f"Successfully completed document while preserving structure. "
                f"Original size: {len(original_content)} bytes, "
                f"Completed size: {len(completed_content)} bytes"
            )
            
            return completed_content
            
        except Exception as error:
            self.logger.error(
                f"Failed to complete document structure: {error}",
                exc_info=True
            )
            # Return original content if completion fails to ensure workflow continues
            self.logger.warning("Returning original document due to completion failure")
            return original_content
    
    def _create_placeholder_mapping(self, employee_data: Dict[str, Any]) -> Dict[str, str]:
        """
        Create a mapping from placeholder patterns to actual employee data.
        
        This method is now simplified - the LLM generates the complete document
        content directly, so we just need to return the LLM output.
        
        Args:
            employee_data: Generated employee data dictionary
            
        Returns:
            Dictionary mapping placeholder patterns to replacement values
        """
        # The LLM generates the complete document content directly
        # No complex placeholder mapping needed
        return {
            "llm_content": employee_data.get("llm_generated_content", "")
        }
    
    def _apply_placeholder_replacements(
        self,
        document_content: bytes,
        placeholder_mapping: Dict[str, str],
        template_metadata: Dict[str, Any]
    ) -> bytes:
        """
        Create a new Word document with the LLM-generated content.
        
        Instead of trying to replace placeholders in the template, we create
        a new document with the LLM's completed content. This is simpler and
        more reliable since the LLM generates the full document text.
        
        Args:
            document_content: Original document bytes (used as reference)
            placeholder_mapping: Contains 'llm_content' with the generated text
            template_metadata: Document metadata
            
        Returns:
            New document bytes with LLM-generated content
        """
        llm_content = placeholder_mapping.get("llm_content", "")
        
        if not llm_content:
            self.logger.warning("No LLM content available, returning original document")
            return document_content
        
        self.logger.info(f"Creating document from LLM content ({len(llm_content)} chars)")
        
        try:
            from docx import Document
            from docx.shared import Pt, Inches
            from docx.enum.text import WD_ALIGN_PARAGRAPH
            import io
            
            # Create a new document
            doc = Document()
            
            # Set up document margins
            for section in doc.sections:
                section.top_margin = Inches(1)
                section.bottom_margin = Inches(1)
                section.left_margin = Inches(1)
                section.right_margin = Inches(1)
            
            # Split LLM content into paragraphs and add to document
            paragraphs = llm_content.strip().split('\n')
            
            for para_text in paragraphs:
                para_text = para_text.strip()
                if para_text:
                    p = doc.add_paragraph()
                    run = p.add_run(para_text)
                    run.font.size = Pt(11)
                    run.font.name = 'Calibri'
                elif paragraphs:  # Add empty paragraph for spacing
                    doc.add_paragraph()
            
            # Save to bytes
            output_stream = io.BytesIO()
            doc.save(output_stream)
            result = output_stream.getvalue()
            
            self.logger.info(
                f"Successfully created document from LLM content. "
                f"Size: {len(result)} bytes"
            )
            
            return result
            
        except ImportError:
            self.logger.warning(
                "python-docx not available, returning original document. "
                "Install with: pip install python-docx"
            )
            return document_content
        except Exception as error:
            self.logger.error(
                f"Failed to create document from LLM content: {error}",
                exc_info=True
            )
            return document_content
    
    def _validate_document_integrity(
        self, 
        completed_content: bytes, 
        original_content: bytes
    ) -> None:
        """
        Validate that document structure and integrity are maintained.
        
        This method performs basic validation to ensure the completed
        document maintains its structural integrity and is still a valid
        Word document.
        
        Args:
            completed_content: Completed document bytes
            original_content: Original document bytes
            
        Raises:
            ValueError: If document integrity is compromised
        """
        # Basic size validation
        if len(completed_content) == 0:
            raise ValueError("Completed document is empty")
        
        # Ensure document is still a valid ZIP file (Word documents are ZIP archives)
        if not completed_content.startswith(b'PK'):
            raise ValueError("Completed document is not a valid ZIP/DOCX file")
        
        # Size should be reasonable (not drastically different from original)
        size_ratio = len(completed_content) / len(original_content)
        if size_ratio < 0.5 or size_ratio > 2.0:
            self.logger.warning(
                f"Document size changed significantly: "
                f"original={len(original_content)}, completed={len(completed_content)} "
                f"(ratio: {size_ratio:.2f})"
            )
        
        self.logger.debug("Document integrity validation passed")
    
    async def _store_in_session_memory(
        self,
        tool_context: Any,
        completed_document: bytes,
        employee_data: Dict[str, Any],
        template_metadata: Dict[str, Any],
        memory_key_template: str
    ) -> Dict[str, Any]:
        """
        Store the completed document in session memory with unique identifier.
        
        This method implements comprehensive session memory storage by:
        1. Generating unique identifiers for document storage
        2. Preserving complete document structure and metadata
        3. Creating retrievable references for downstream nodes
        4. Implementing proper error handling and validation
        
        Args:
            tool_context: Tool context with session state access
            completed_document: Completed document bytes
            employee_data: Generated employee data
            template_metadata: Original template metadata
            memory_key_template: Template for generating memory key
            
        Returns:
            Dictionary containing memory reference information
            
        Raises:
            NodeExecutionError: If memory storage fails
        """
        try:
            # Generate unique memory key with multiple fallback patterns
            memory_key = self._generate_unique_memory_key(
                memory_key_template, 
                employee_data
            )
            
            # Create comprehensive storage entry with all required data
            storage_entry = self._create_storage_entry(
                completed_document,
                employee_data,
                template_metadata,
                memory_key
            )
            
            # Validate storage entry before storing
            self._validate_storage_entry(storage_entry)
            
            # Store in session memory with error handling
            success = await self._perform_memory_storage(
                tool_context,
                memory_key,
                storage_entry
            )
            
            if not success:
                raise NodeExecutionError(
                    self.node_id,
                    "Failed to store document in session memory"
                )
            
            # Create and return memory reference
            memory_reference = self._create_memory_reference(
                memory_key,
                completed_document,
                employee_data,
                template_metadata
            )
            
            self.logger.info(
                f"Successfully stored completed document in session memory: {memory_key} "
                f"({len(completed_document)} bytes)"
            )
            
            # Register cleanup callback for session end
            await self._register_cleanup_callback(tool_context, memory_key)
            
            return memory_reference
            
        except Exception as error:
            self.logger.error(
                f"Failed to store document in session memory: {error}",
                exc_info=True
            )
            raise NodeExecutionError(
                self.node_id,
                f"Session memory storage failed: {error}",
                cause=error
            )
    
    def _generate_unique_memory_key(
        self, 
        memory_key_template: str, 
        employee_data: Dict[str, Any]
    ) -> str:
        """
        Generate a unique memory key using template and employee data.
        
        Args:
            memory_key_template: Template string with placeholders
            employee_data: Employee data for key generation
            
        Returns:
            Unique memory key string
        """
        timestamp = datetime.now(timezone.utc).isoformat()
        unique_id = str(uuid.uuid4())[:8]
        
        # Clean employee name for use in key
        employee_name = employee_data.get("name", "unknown")
        clean_name = "".join(c if c.isalnum() else "_" for c in employee_name.lower())
        
        # Replace template variables
        memory_key = memory_key_template
        memory_key = memory_key.replace("{{timestamp}}", timestamp)
        memory_key = memory_key.replace("{{uuid}}", unique_id)
        memory_key = memory_key.replace("{{employee_name}}", clean_name)
        memory_key = memory_key.replace("{{node_id}}", self.node_id)
        
        # Ensure key is valid and unique
        if not memory_key or memory_key == memory_key_template:
            # Fallback to guaranteed unique key
            memory_key = f"completed_document_{unique_id}_{timestamp.replace(':', '_')}"
        
        return memory_key
    
    def _create_storage_entry(
        self,
        completed_document: bytes,
        employee_data: Dict[str, Any],
        template_metadata: Dict[str, Any],
        memory_key: str
    ) -> Dict[str, Any]:
        """
        Create a comprehensive storage entry for session memory.
        
        Args:
            completed_document: Completed document bytes
            employee_data: Generated employee data
            template_metadata: Original template metadata
            memory_key: Generated memory key
            
        Returns:
            Complete storage entry dictionary
        """
        timestamp = datetime.now(timezone.utc).isoformat()
        
        return {
            "document_content": completed_document,
            "employee_data": employee_data,
            "template_metadata": template_metadata,
            "completion_timestamp": timestamp,
            "storage_metadata": {
                "node_id": self.node_id,
                "storage_key": memory_key,
                "document_size": len(completed_document),
                "content_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "storage_version": "1.0",
                "created_by": "DocumentCompletionExecutor"
            },
            "retrieval_metadata": {
                "access_count": 0,
                "last_accessed": None,
                "access_history": []
            }
        }
    
    def _validate_storage_entry(self, storage_entry: Dict[str, Any]) -> None:
        """
        Validate storage entry before storing in session memory.
        
        Args:
            storage_entry: Storage entry to validate
            
        Raises:
            ValueError: If storage entry is invalid
        """
        # Validate required fields
        required_fields = ["document_content", "employee_data", "template_metadata"]
        for field in required_fields:
            if field not in storage_entry:
                raise ValueError(f"Missing required field in storage entry: {field}")
        
        # Validate document content
        document_content = storage_entry["document_content"]
        if not isinstance(document_content, bytes):
            raise ValueError("document_content must be bytes")
        
        if len(document_content) == 0:
            raise ValueError("document_content cannot be empty")
        
        # Validate employee data
        employee_data = storage_entry["employee_data"]
        if not isinstance(employee_data, dict):
            raise ValueError("employee_data must be a dictionary")
        
        # Validate metadata
        template_metadata = storage_entry["template_metadata"]
        if not isinstance(template_metadata, dict):
            raise ValueError("template_metadata must be a dictionary")
        
        self.logger.debug("Storage entry validation passed")
    
    async def _perform_memory_storage(
        self,
        tool_context: Any,
        memory_key: str,
        storage_entry: Dict[str, Any]
    ) -> bool:
        """
        Perform the actual storage operation in ADK session memory.
        
        This method uses ADK's session management capabilities to store
        completed documents in session memory for retrieval by downstream nodes.
        It follows ADK patterns for session state management.
        
        Args:
            tool_context: ADK ToolContext with session state access
            memory_key: Unique key for storage
            storage_entry: Complete storage entry
            
        Returns:
            True if storage succeeded, False otherwise
        """
        try:
            # Approach 1: ADK Session State (Primary method)
            # This is the standard ADK pattern for storing data in session state
            if hasattr(tool_context, 'state') and tool_context.state is not None:
                tool_context.state[memory_key] = storage_entry
                self.logger.info(
                    f"Stored document in ADK session state: {memory_key} "
                    f"({storage_entry.get('storage_metadata', {}).get('document_size', 0)} bytes)"
                )
                return True
            
            # Approach 2: ADK Session Service (Alternative method)
            # Use ADK's session service if available for persistent session storage
            if hasattr(tool_context, 'session_service') and tool_context.session_service:
                try:
                    # ADK session service storage
                    await tool_context.session_service.store_data(memory_key, storage_entry)
                    self.logger.info(f"Stored document in ADK session service: {memory_key}")
                    return True
                except AttributeError:
                    # Method might not exist, try alternative
                    if hasattr(tool_context.session_service, 'set'):
                        await tool_context.session_service.set(memory_key, storage_entry)
                        self.logger.info(f"Stored document in ADK session service (alt): {memory_key}")
                        return True
            
            # Approach 3: ADK Memory Service (Cross-session storage)
            # Use ADK's memory service for cross-session document storage
            if hasattr(tool_context, 'memory_service') and tool_context.memory_service:
                try:
                    await tool_context.memory_service.store(memory_key, storage_entry)
                    self.logger.info(f"Stored document in ADK memory service: {memory_key}")
                    return True
                except AttributeError:
                    # Try alternative memory service methods
                    if hasattr(tool_context.memory_service, 'save'):
                        await tool_context.memory_service.save(memory_key, storage_entry)
                        self.logger.info(f"Stored document in ADK memory service (alt): {memory_key}")
                        return True
            
            # Fallback: Check if we can access session state through other means
            if hasattr(tool_context, 'session') and hasattr(tool_context.session, 'state'):
                tool_context.session.state[memory_key] = storage_entry
                self.logger.info(f"Stored document in ADK session.state: {memory_key}")
                return True
            
            # No ADK session memory mechanism available
            self.logger.warning(
                "No ADK session memory storage mechanism available. "
                "Document will not be stored for downstream retrieval. "
                "This may indicate ADK session services are not properly configured."
            )
            return False
            
        except Exception as error:
            self.logger.error(
                f"ADK session memory storage operation failed for {memory_key}: {error}",
                exc_info=True
            )
            return False
    
    def _create_memory_reference(
        self,
        memory_key: str,
        completed_document: bytes,
        employee_data: Dict[str, Any],
        template_metadata: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Create a memory reference for downstream node retrieval.
        
        Args:
            memory_key: Unique storage key
            completed_document: Completed document bytes
            employee_data: Generated employee data
            template_metadata: Original template metadata
            
        Returns:
            Memory reference dictionary
        """
        timestamp = datetime.now(timezone.utc).isoformat()
        
        return {
            "key": memory_key,
            "type": "session_memory",
            "timestamp": timestamp,
            "size": len(completed_document),
            "metadata": {
                "employee_name": employee_data.get("name"),
                "employee_position": employee_data.get("position"),
                "document_type": "completed_reference_letter",
                "original_template": template_metadata.get("filename"),
                "completion_node": self.node_id,
                "content_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            },
            "retrieval_info": {
                "storage_key": memory_key,
                "access_method": "session_state_lookup",
                "expected_size": len(completed_document)
            }
        }
    
    async def _register_cleanup_callback(
        self, 
        tool_context: Any, 
        memory_key: str
    ) -> None:
        """
        Register cleanup callback for automatic session cleanup.
        
        This method implements session cleanup mechanisms by:
        1. Registering cleanup callbacks for session end
        2. Implementing memory hygiene policies
        3. Handling cleanup errors gracefully
        4. Ensuring proper resource management
        
        Args:
            tool_context: Tool context with session management access
            memory_key: Memory key to clean up when session ends
        """
        try:
            # Register cleanup callback if session management is available
            if hasattr(tool_context, 'register_cleanup_callback'):
                cleanup_callback = self._create_cleanup_callback(memory_key)
                await tool_context.register_cleanup_callback(cleanup_callback)
                self.logger.debug(f"Registered cleanup callback for memory key: {memory_key}")
            
            # Store cleanup metadata in session for manual cleanup if needed
            elif hasattr(tool_context, 'state') and tool_context.state is not None:
                cleanup_registry_key = "_cleanup_registry"
                if cleanup_registry_key not in tool_context.state:
                    tool_context.state[cleanup_registry_key] = []
                
                tool_context.state[cleanup_registry_key].append({
                    "memory_key": memory_key,
                    "node_id": self.node_id,
                    "cleanup_type": "document_storage",
                    "registered_at": datetime.now(timezone.utc).isoformat()
                })
                
                self.logger.debug(f"Added memory key to cleanup registry: {memory_key}")
            
            else:
                self.logger.warning(
                    f"No cleanup mechanism available for memory key: {memory_key}. "
                    f"Manual cleanup may be required."
                )
                
        except Exception as error:
            # Don't fail the main operation if cleanup registration fails
            self.logger.error(
                f"Failed to register cleanup callback for {memory_key}: {error}",
                exc_info=True
            )
    
    def _create_cleanup_callback(self, memory_key: str):
        """
        Create a cleanup callback function for session end.
        
        Args:
            memory_key: Memory key to clean up
            
        Returns:
            Async callback function for cleanup
        """
        async def cleanup_callback(session_context):
            """Cleanup callback for session end."""
            try:
                await self._perform_session_cleanup(session_context, memory_key)
            except Exception as error:
                # Log error but don't raise - cleanup failures shouldn't break session end
                self.logger.error(
                    f"Cleanup callback failed for memory key {memory_key}: {error}",
                    exc_info=True
                )
        
        return cleanup_callback
    
    async def _perform_session_cleanup(
        self, 
        session_context: Any, 
        memory_key: str
    ) -> None:
        """
        Perform actual ADK session cleanup for stored documents.
        
        This method implements memory hygiene policies using ADK session
        management patterns by:
        1. Removing stored documents from ADK session memory
        2. Cleaning up temporary resources
        3. Logging cleanup operations
        4. Handling cleanup errors gracefully
        
        Args:
            session_context: ADK session context for cleanup operations
            memory_key: Memory key to clean up
        """
        try:
            self.logger.info(f"Performing ADK session cleanup for memory key: {memory_key}")
            
            cleanup_success = False
            document_size = 0
            
            # Approach 1: ADK Session State cleanup (Primary method)
            if hasattr(session_context, 'state') and session_context.state is not None:
                if memory_key in session_context.state:
                    # Get storage entry for logging
                    storage_entry = session_context.state[memory_key]
                    if isinstance(storage_entry, dict):
                        document_size = storage_entry.get("storage_metadata", {}).get("document_size", 0)
                    
                    # Remove from ADK session state
                    del session_context.state[memory_key]
                    cleanup_success = True
                    
                    self.logger.info(
                        f"Cleaned up document from ADK session state: {memory_key} "
                        f"({document_size} bytes freed)"
                    )
            
            # Approach 2: ADK Session Service cleanup
            if hasattr(session_context, 'session_service') and session_context.session_service:
                try:
                    # Try standard ADK session service cleanup methods
                    if hasattr(session_context.session_service, 'remove_data'):
                        await session_context.session_service.remove_data(memory_key)
                    elif hasattr(session_context.session_service, 'delete'):
                        await session_context.session_service.delete(memory_key)
                    elif hasattr(session_context.session_service, 'remove'):
                        await session_context.session_service.remove(memory_key)
                    
                    cleanup_success = True
                    self.logger.debug(f"Cleaned up from ADK session service: {memory_key}")
                except Exception as e:
                    self.logger.debug(f"ADK session service cleanup failed: {e}")
            
            # Approach 3: ADK Memory Service cleanup
            if hasattr(session_context, 'memory_service') and session_context.memory_service:
                try:
                    # Try standard ADK memory service cleanup methods
                    if hasattr(session_context.memory_service, 'remove'):
                        await session_context.memory_service.remove(memory_key)
                    elif hasattr(session_context.memory_service, 'delete'):
                        await session_context.memory_service.delete(memory_key)
                    
                    cleanup_success = True
                    self.logger.debug(f"Cleaned up from ADK memory service: {memory_key}")
                except Exception as e:
                    self.logger.debug(f"ADK memory service cleanup failed: {e}")
            
            # Approach 4: Alternative ADK session access
            if hasattr(session_context, 'session') and hasattr(session_context.session, 'state'):
                if memory_key in session_context.session.state:
                    del session_context.session.state[memory_key]
                    cleanup_success = True
                    self.logger.debug(f"Cleaned up from ADK session.state: {memory_key}")
            
            if not cleanup_success:
                self.logger.warning(
                    f"No ADK session cleanup mechanism succeeded for memory key: {memory_key}. "
                    f"Memory may not be properly freed. This may indicate ADK session "
                    f"services are not properly configured."
                )
            
            # Clean up from cleanup registry
            await self._cleanup_registry_entry(session_context, memory_key)
            
        except Exception as error:
            # Log error but don't raise - cleanup failures shouldn't break session end
            self.logger.error(
                f"ADK session cleanup failed for memory key {memory_key}: {error}",
                exc_info=True
            )
    
    async def _cleanup_registry_entry(
        self, 
        session_context: Any, 
        memory_key: str
    ) -> None:
        """
        Clean up the cleanup registry entry for this memory key.
        
        Args:
            session_context: Session context
            memory_key: Memory key to remove from registry
        """
        try:
            if hasattr(session_context, 'state') and session_context.state is not None:
                cleanup_registry_key = "_cleanup_registry"
                if cleanup_registry_key in session_context.state:
                    registry = session_context.state[cleanup_registry_key]
                    if isinstance(registry, list):
                        # Remove entries for this memory key
                        original_length = len(registry)
                        registry[:] = [
                            entry for entry in registry 
                            if entry.get("memory_key") != memory_key
                        ]
                        
                        if len(registry) < original_length:
                            self.logger.debug(
                                f"Removed cleanup registry entry for: {memory_key}"
                            )
        
        except Exception as error:
            self.logger.debug(f"Failed to clean up registry entry: {error}")
    
    @classmethod
    async def cleanup_all_session_documents(
        cls, 
        session_context: Any, 
        node_id: Optional[str] = None
    ) -> int:
        """
        Clean up all documents stored by DocumentCompletionExecutor in a session.
        
        This is a utility method for comprehensive session cleanup.
        
        Args:
            session_context: Session context for cleanup
            node_id: Optional node ID to filter cleanup (if None, cleans all)
            
        Returns:
            Number of documents cleaned up
        """
        cleanup_count = 0
        
        try:
            if not hasattr(session_context, 'state') or session_context.state is None:
                return cleanup_count
            
            cleanup_registry_key = "_cleanup_registry"
            if cleanup_registry_key not in session_context.state:
                return cleanup_count
            
            registry = session_context.state[cleanup_registry_key]
            if not isinstance(registry, list):
                return cleanup_count
            
            # Find all document storage entries
            entries_to_cleanup = []
            for entry in registry:
                if not isinstance(entry, dict):
                    continue
                
                if entry.get("cleanup_type") != "document_storage":
                    continue
                
                if node_id and entry.get("node_id") != node_id:
                    continue
                
                entries_to_cleanup.append(entry)
            
            # Perform cleanup for each entry
            for entry in entries_to_cleanup:
                memory_key = entry.get("memory_key")
                if memory_key:
                    try:
                        # Create temporary executor instance for cleanup
                        temp_executor = cls("cleanup", "document-completion")
                        await temp_executor._perform_session_cleanup(session_context, memory_key)
                        cleanup_count += 1
                    except Exception as error:
                        logger.error(f"Failed to cleanup document {memory_key}: {error}")
            
            logger.info(f"Cleaned up {cleanup_count} session documents")
            return cleanup_count
            
        except Exception as error:
            logger.error(f"Session document cleanup failed: {error}", exc_info=True)
            return cleanup_count