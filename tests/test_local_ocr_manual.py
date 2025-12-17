
import asyncio
import os
import base64
import pytest
from typing import Any, Dict, List, Optional
from unittest.mock import MagicMock

# Import the executor
from workflow_engine.node_executors.ocr_executor import OCRExecutor, ToolContext

# We need the openai library
try:
    from openai import AsyncOpenAI
except ImportError:
    AsyncOpenAI = None

# Local LLM Configuration (from default or env)
BASE_URL = os.getenv("LLM_BASE_URL", "http://localhost:1234/v1")
API_KEY = os.getenv("LLM_API_KEY", "lm-studio") # LM Studio often ignores key or needs "lm-studio"
MODEL = os.getenv("LLM_MODEL", "model-identifier") # Usually auto-detected or specific

class LocalOpenAIWrapper:
    """
    Adapts OCRExecutor's generate_content call to OpenAI-compatible local LLM.
    """
    def __init__(self, base_url, api_key, model):
        self.client = AsyncOpenAI(base_url=base_url, api_key=api_key)
        self.model = model

    async def generate_content(self, contents: List[Dict[str, Any]]) -> Any:
        # OCRExecutor sends: 
        # contents=[{"role": "user", "parts": [{"text": ...}, {"inline_data": ...}]}]
        
        messages = []
        
        for content in contents:
            role = content.get("role", "user")
            parts = content.get("parts", [])
            
            message_content = []
            
            for part in parts:
                if "text" in part:
                    message_content.append({"type": "text", "text": part["text"]})
                elif "inline_data" in part:
                    # Convert raw bytes to base64 data URL
                    mime_type = part["inline_data"]["mime_type"]
                    data_bytes = part["inline_data"]["data"]
                    base64_str = base64.b64encode(data_bytes).decode("utf-8")
                    data_url = f"data:{mime_type};base64,{base64_str}"
                    
                    message_content.append({
                        "type": "image_url",
                        "image_url": {"url": data_url}
                    })
            
            messages.append({"role": role, "content": message_content})

        print(f"\n[Wrapper] Sending request to {self.client.base_url} model={self.model}...")
        
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=0.1,
            max_tokens=1000
        )
        
        # Return an object that has .text attribute or similar, as expected by Executor logic
        class ResponseValues:
            def __init__(self, text):
                self.text = text
        
        content_text = response.choices[0].message.content
        return ResponseValues(content_text)

async def create_test_image(filename: str):
    """Create a simple image with text using PIL"""
    try:
        from PIL import Image, ImageDraw, ImageFont
        
        # Create a white image
        img = Image.new('RGB', (800, 600), color='white')
        d = ImageDraw.Draw(img)
        
        # Add text - simulating a utility bill or id
        text_content = """
        ELECTRIC BILL
        
        Customer Name: Sarah Connor
        Service Address: 1984 Cyberdyne Ave, Los Angeles, CA 90001
        Account: 555-0199-22
        
        Charges: $120.50
        """
        
        # Default font
        d.text((50, 50), text_content, fill=(0, 0, 0))
        
        img.save(filename)
        return True
    except ImportError:
        print("PIL not installed, skipping image creation.")
        return False

async def run_test():
    image_path = "temp_test_ocr.png"
    
    if not await create_test_image(image_path):
        print("Could not create test image. Please install pillow: pip install pillow")
        return

    try:
        if not AsyncOpenAI:
            print("OpenAI library not installed. pip install openai")
            return

        # Initialize Wrapper
        llm = LocalOpenAIWrapper(BASE_URL, API_KEY, MODEL)
        
        # Initialize Executor
        executor = OCRExecutor("test-local-node", llm_instance=llm)
        
        # Mock Context
        context = MagicMock(spec=ToolContext)
        context.invocation_id = "local-test-run"
        
        # Inputs
        inputs = {"file_path": os.path.abspath(image_path)}
        properties = {
            "prompt": "Extract the customer name and service address."
        }
        
        print(f"Running OCR Executor on {image_path}...")
        results = await executor.execute(context, inputs, properties)
        
        print("\n=== Execution Result ===")
        print(f"Success: {results['success']}")
        print("Extracted Data:")
        import json
        print(json.dumps(results['extracted_data'], indent=2))
        
    except Exception as e:
        print(f"\n[ERROR] Test failed: {e}")
        import traceback
        traceback.print_exc()
    finally:
        if os.path.exists(image_path):
            os.remove(image_path)

if __name__ == "__main__":
    asyncio.run(run_test())
