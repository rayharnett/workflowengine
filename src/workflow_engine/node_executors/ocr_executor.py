"""
OCR node executor using LLM.

This module implements the executor for OCR (Optical Character Recognition) nodes
that leverage Multimodal LLMs to extract information from documents.
"""

import os
import logging
import json
import base64
import mimetypes
from typing import Any, Dict, Optional, List, Union
import asyncio

from . import BaseNodeExecutor, NodeExecutionError, ToolContext

logger = logging.getLogger(__name__)

class OCRExecutor(BaseNodeExecutor):
    """
    Executor for LLM-based OCR nodes.
    
    Uses a Multimodal LLM to extract structured information (specifically user information)
    from images and documents.
    
    Features:
    - Ingests images (PNG, JPG, etc.) and PDFs
    - Uses LLM to "read" and extract data
    - targeted extraction of User Name and Address
    - Returns structured JSON
    """
    
    def __init__(self, node_id: str, component_type: str = "ocr-llm", llm_instance: Any = None):
        """
        Initialize the LLM OCR executor.
        
        Args:
            node_id: Unique identifier for the node
            component_type: Type of component (defaults to "ocr-llm")
            llm_instance: Optional pre-configured LLM instance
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
        Execute LLM OCR to extract text from a document or image.
        
        Args:
            tool_context: ADK ToolContext
            inputs: Input data containing:
                - file_path: Path to file (optional)
                - memory_reference: Reference to artifact in session memory (optional)
            properties: Node configuration:
                - prompt: Custom prompt instructions (optional)
                - extraction_schema: JSON schema for extraction (optional)
        
        Returns:
            Dictionary with extracted data:
                - extracted_data: The JSON object with name, address, etc.
                - raw_text: The raw LLM response
        """
        self._log_execution_start(inputs, properties, tool_context)
        
        try:
            # 1. Resolve Input File
            file_path = await self._resolve_file_path(tool_context, inputs)
            
            if not file_path or not os.path.exists(file_path):
                raise NodeExecutionError(self.node_id, f"File not found: {file_path}")

            # 2. Prepare content for LLM
            mime_type = self._get_mime_type(file_path)
            with open(file_path, "rb") as f:
                file_content = f.read()

            # 3. Construct Prompt
            base_prompt = properties.get("prompt", "")
            # Default instruction as requested by user
            extraction_instruction = (
                "Analyze this document and extract the User Information. "
                "Specifically look for the Name of the person and their Address. "
                "Return the result as a raw JSON object with keys: 'name', 'address', and any other relevant 'user_info'. "
                "Do not include markdown formatting (```json) in the response."
            )
            
            full_prompt = f"{extraction_instruction}\n\n{base_prompt}"

            # 4. Invoke LLM
            response_text = await self._invoke_multimodal_llm(
                tool_context, 
                full_prompt, 
                file_content, 
                mime_type
            )

            # 5. Parse JSON
            extracted_data = self._parse_json_response(response_text)

            # 6. Cleanup
            if "tmp" in file_path or "temp" in file_path:
                try:
                    # simplistic check to avoid deleting user files if we didn't create them, 
                    # but logic in _resolve_file_path generally implies we handle temp files if from memory.
                    pass 
                except: 
                    pass

            outputs = {
                "extracted_data": extracted_data,
                "raw_text": response_text,
                "success": True
            }
            
            self._log_execution_complete(outputs, tool_context)
            return outputs

        except Exception as e:
            self._log_execution_error(e, tool_context)
            raise NodeExecutionError(self.node_id, str(e), cause=e)

    async def _invoke_multimodal_llm(
        self,
        tool_context: ToolContext,
        prompt: str,
        content: bytes,
        mime_type: str
    ) -> str:
        """
        Helper to invoke the LLM with multimodal content.
        """
        llm = self.llm_instance
        
        # Try to retrieve LLM from context if not provided
        if not llm and hasattr(tool_context, 'agent'):
             if hasattr(tool_context.agent, 'model'):
                 llm = tool_context.agent.model
             elif hasattr(tool_context.agent, 'llm'):
                 llm = tool_context.agent.llm

        if not llm:
            raise NodeExecutionError(self.node_id, "No LLM instance available")

        self.logger.info(f"Invoking LLM with prompt: {prompt[:50]}... and media: {mime_type} ({len(content)} bytes)")

        # Attempt to use generate_content (ADK standard for multimodal)
        if hasattr(llm, "generate_content"):
            try:
                # Try to import specific types if they exist, but don't crash if they don't
                try:
                    from google.adk.model import Part, Content
                except ImportError:
                    Part = None
                    Content = None

                # Construct parts using dicts which are usually supported as well
                parts = [{"text": prompt}]
                
                # Check if we can send the content as an inline blob
                # This format is common for Vertex AI / Google Gen AI
                inline_data = {"mime_type": mime_type, "data": content}
                parts.append({"inline_data": inline_data})

                # Some SDKs expect a list of contents, others a single content with parts
                # We'll try the most common "contents=[...]" pattern for google-adk
                response = await llm.generate_content(
                    contents=[{"role": "user", "parts": parts}]
                )
            except Exception as e:
                # First attempt failed, try a simpler interface often found in other wrappers
                # simple list of [prompt, image_blob]
                try:
                    response = await llm.generate_content([prompt, {"mime_type": mime_type, "data": content}])
                except Exception as e2:
                     raise NodeExecutionError(self.node_id, f"Failed to call generate_content: {e}; {e2}")

        elif hasattr(llm, "generate"):
             # Fallback for older interfaces
             try:
                 response = await llm.generate([prompt, content])
             except:
                 raise NodeExecutionError(self.node_id, "LLM instance does not appear to support 'generate_content' or multimodal inputs.")
        else:
             # Try __call__
             try:
                 response = await llm(prompt) # This will likely fail to include image
                 self.logger.warning("LLM called with text only (multimodal not detected on interface)")
             except:
                 raise NodeExecutionError(self.node_id, "LLM instance interface unknown")

        # Extract text from response
        text = ""
        if hasattr(response, "text"):
            text = response.text
        elif isinstance(response, str):
            text = response
        elif isinstance(response, dict) and "text" in response:
            text = response["text"]
        elif hasattr(response, "content"):
            text = response.content
        else:
            text = str(response)
            
        return text

    def _parse_json_response(self, text: str) -> Dict[str, Any]:
        """
        Best-effort JSON parsing from LLM response.
        Handles markdown blocks and attempts to find regex JSON patterns.
        """
        import re
        
        # 1. Try to find JSON in markdown code blocks
        json_block_pattern = r"```(?:json)?\s*(\{.*?\})\s*```"
        match = re.search(json_block_pattern, text, re.DOTALL)
        if match:
            text_to_parse = match.group(1)
        else:
            # 2. Try to find the first '{' and last '}' to isolate JSON
            # This handles cases where the model outputs text/thinking before/after
            start = text.find('{')
            end = text.rfind('}')
            
            if start != -1 and end != -1 and end > start:
                text_to_parse = text[start : end + 1]
            else:
                text_to_parse = text

        try:
            return json.loads(text_to_parse)
        except json.JSONDecodeError:
            self.logger.warning(f"Failed to parse JSON from LLM response: {text[:100]}...")
            return {"raw_output": text, "error": "Failed to parse JSON"}

    async def _resolve_file_path(self, tool_context, inputs) -> str:
        file_path = inputs.get("file_path")
        memory_reference = inputs.get("memory_reference")
        
        if file_path:
            return file_path
            
        if memory_reference:
            # Logic to retrieve from memory (simplified from previous implementation)
             memory_key = memory_reference.get("key")
             if hasattr(tool_context, 'state') and tool_context.state:
                document_data = tool_context.state.get(memory_key)
                if document_data and "document_content" in document_data:
                    import tempfile
                    ext = ".tmp"
                    # Try to guess extension
                    if "metadata" in document_data:
                        ext = document_data["metadata"].get("extension", ".tmp")
                        if not ext.startswith("."): ext = "." + ext
                        
                    fd, path = tempfile.mkstemp(suffix=ext)
                    os.close(fd)
                    with open(path, "wb") as f:
                        f.write(document_data["document_content"])
                    return path
        return None

    def _get_mime_type(self, file_path: str) -> str:
        mime, _ = mimetypes.guess_type(file_path)
        return mime or "application/octet-stream"
