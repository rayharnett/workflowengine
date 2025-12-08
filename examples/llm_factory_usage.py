"""
Example usage of the LLM Factory.

This demonstrates how to create different types of LLM instances
using the LLMFactory class.
"""

from src.workflow_engine import LLMConfig, LLMFactory


def example_gemini_llm():
    """Example: Create a Gemini LLM instance."""
    config = LLMConfig(
        provider="gemini",
        model="gemini-1.5-pro",
        api_key="your-api-key-here",
        temperature=0.7,
        max_tokens=1000
    )
    
    # Validate configuration
    config.validate()
    
    # Create LLM instance
    llm = LLMFactory.create_llm(config)
    print(f"Created Gemini LLM: {llm}")
    return llm


def example_openai_llm():
    """Example: Create an OpenAI LLM instance."""
    config = LLMConfig(
        provider="openai",
        model="gpt-4",
        api_key="your-openai-api-key",
        temperature=0.7,
        max_tokens=1000
    )
    
    # Validate configuration
    config.validate()
    
    # Create LLM instance
    llm = LLMFactory.create_llm(config)
    print(f"Created OpenAI LLM: {llm}")
    return llm


def example_lm_studio_llm():
    """Example: Create an LM Studio (OpenAI-compatible) LLM instance."""
    config = LLMConfig(
        provider="openai-compatible",
        model="mistralai/ministral-3-3b",
        base_url="http://localhost:1234/v1",  # Default LM Studio URL
        api_key=None,  # Optional for local LM Studio
        temperature=0.7,
        max_tokens=1000
    )
    
    # Validate configuration
    config.validate()
    
    # Create LLM instance
    llm = LLMFactory.create_llm(config)
    print(f"Created LM Studio LLM: {llm}")
    return llm


def example_custom_openai_compatible():
    """Example: Create a custom OpenAI-compatible endpoint."""
    config = LLMConfig(
        provider="openai-compatible",
        model="custom-model-name",
        base_url="http://custom-server:8080/v1",
        api_key="custom-api-key",
        temperature=0.5,
        max_tokens=2000
    )
    
    # Validate configuration
    config.validate()
    
    # Create LLM instance
    llm = LLMFactory.create_llm(config)
    print(f"Created custom OpenAI-compatible LLM: {llm}")
    return llm


def example_from_environment():
    """Example: Create LLM from environment variables."""
    # Set these environment variables:
    # LLM_PROVIDER=openai-compatible
    # LLM_MODEL=mistralai/ministral-3-3b
    # LLM_BASE_URL=http://localhost:1234/v1
    # LLM_TEMPERATURE=0.7
    # LLM_MAX_TOKENS=1000
    
    config = LLMConfig.from_env()
    
    # Validate configuration
    config.validate()
    
    # Create LLM instance
    llm = LLMFactory.create_llm(config)
    print(f"Created LLM from environment: {llm}")
    return llm


if __name__ == "__main__":
    print("LLM Factory Usage Examples")
    print("=" * 50)
    
    # Note: These examples will fail if google-adk is not installed
    # or if the actual LLM services are not available.
    # They are provided for demonstration purposes.
    
    print("\n1. LM Studio (Local) Example:")
    print("   This is the recommended setup for local development")
    try:
        example_lm_studio_llm()
    except Exception as e:
        print(f"   Error: {e}")
    
    print("\n2. Environment Variables Example:")
    try:
        example_from_environment()
    except Exception as e:
        print(f"   Error: {e}")
