"""
Main entry point for the workflow engine.

This module provides the CLI interface for running the workflow engine.
It handles:
- Command-line argument parsing
- Configuration loading from environment and files
- Signal handlers for graceful shutdown
- Engine startup and lifecycle management

Validates: Requirements 1.1, 1.2, 1.3, 1.4, 1.5
"""

import argparse
import asyncio
import logging
import sys
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

from .config import EngineConfig
from .workflow_engine import WorkflowEngine
from .error_handler import setup_logging


logger = logging.getLogger(__name__)


def parse_arguments() -> argparse.Namespace:
    """
    Parse command-line arguments.
    
    Returns:
        Parsed command-line arguments
    """
    parser = argparse.ArgumentParser(
        description="ADK Workflow Engine - Execute workflows using Google's Agent Development Kit",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run with default configuration from environment variables
  python -m workflow_engine
  
  # Run with custom .env file
  python -m workflow_engine --env-file /path/to/.env
  
  # Run with custom MongoDB URI
  python -m workflow_engine --mongo-uri mongodb://localhost:27017
  
  # Run with debug logging
  python -m workflow_engine --log-level DEBUG
  
  # Display current configuration
  python -m workflow_engine --show-config
        """
    )
    
    # Configuration options
    parser.add_argument(
        "--env-file",
        type=str,
        help="Path to .env file for configuration (default: .env in current directory)"
    )
    
    parser.add_argument(
        "--mongo-uri",
        type=str,
        help="MongoDB connection URI (overrides MONGO_URI env var)"
    )
    
    parser.add_argument(
        "--mongo-database",
        type=str,
        help="MongoDB database name (overrides MONGO_DATABASE env var)"
    )
    
    parser.add_argument(
        "--mongo-collection",
        type=str,
        default="workflows",
        help="MongoDB collection name (default: workflows)"
    )
    
    parser.add_argument(
        "--log-level",
        type=str,
        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        help="Logging level (overrides LOG_LEVEL env var)"
    )
    
    parser.add_argument(
        "--llm-provider",
        type=str,
        choices=["gemini", "openai", "openai-compatible"],
        help="LLM provider (overrides LLM_PROVIDER env var)"
    )
    
    parser.add_argument(
        "--llm-model",
        type=str,
        help="LLM model name (overrides LLM_MODEL env var)"
    )
    
    parser.add_argument(
        "--llm-base-url",
        type=str,
        help="LLM base URL for openai-compatible provider (overrides LLM_BASE_URL env var)"
    )
    
    parser.add_argument(
        "--max-concurrent-workflows",
        type=int,
        help="Maximum number of concurrent workflows (overrides MAX_CONCURRENT_WORKFLOWS env var)"
    )
    
    # Action options
    parser.add_argument(
        "--show-config",
        action="store_true",
        help="Display current configuration and exit"
    )
    
    parser.add_argument(
        "--version",
        action="store_true",
        help="Display version information and exit"
    )
    
    return parser.parse_args()


def load_configuration(args: argparse.Namespace) -> EngineConfig:
    """
    Load configuration from environment variables and command-line arguments.
    
    Command-line arguments take precedence over environment variables.
    
    Args:
        args: Parsed command-line arguments
        
    Returns:
        Engine configuration
        
    Raises:
        ValueError: If configuration is invalid
    """
    # Load .env file if specified
    if args.env_file:
        env_path = Path(args.env_file)
        if not env_path.exists():
            raise ValueError(f"Environment file not found: {args.env_file}")
        load_dotenv(env_path)
        logger.info(f"Loaded configuration from {args.env_file}")
    else:
        # Load default .env file if it exists
        load_dotenv()
    
    # Start with configuration from environment
    config = EngineConfig.from_env()
    
    # Override with command-line arguments
    if args.mongo_uri:
        config.mongo_uri = args.mongo_uri
    
    if args.mongo_database:
        config.mongo_database = args.mongo_database
    
    if args.mongo_collection:
        config.mongo_collection = args.mongo_collection
    
    if args.log_level:
        config.log_level = args.log_level
    
    if args.llm_provider:
        config.llm_config.provider = args.llm_provider
    
    if args.llm_model:
        config.llm_config.model = args.llm_model
    
    if args.llm_base_url:
        config.llm_config.base_url = args.llm_base_url
    
    if args.max_concurrent_workflows:
        config.max_concurrent_workflows = args.max_concurrent_workflows
    
    # Validate configuration
    config.validate()
    
    return config


def display_config(config: EngineConfig) -> None:
    """
    Display the current configuration.
    
    Args:
        config: Engine configuration to display
    """
    print("\n" + "=" * 60)
    print("ADK Workflow Engine Configuration")
    print("=" * 60)
    print("\nMongoDB Settings:")
    print(f"  URI:        {config.mongo_uri}")
    print(f"  Database:   {config.mongo_database}")
    print(f"  Collection: {config.mongo_collection}")
    print("\nLLM Settings:")
    print(f"  Provider:   {config.llm_config.provider}")
    print(f"  Model:      {config.llm_config.model}")
    if config.llm_config.base_url:
        print(f"  Base URL:   {config.llm_config.base_url}")
    if config.llm_config.api_key:
        print(f"  API Key:    {'*' * 8} (hidden)")
    print(f"  Temperature: {config.llm_config.temperature}")
    print(f"  Max Tokens:  {config.llm_config.max_tokens}")
    print("\nEngine Settings:")
    print(f"  Log Level:              {config.log_level}")
    print(f"  Max Concurrent Workflows: {config.max_concurrent_workflows}")
    print("=" * 60 + "\n")


def display_version() -> None:
    """Display version information."""
    from . import __version__
    print(f"ADK Workflow Engine v{__version__}")
    print("Built with Google Agent Development Kit (ADK)")


async def run_engine(config: EngineConfig) -> None:
    """
    Run the workflow engine.
    
    This function:
    1. Creates the workflow engine
    2. Sets up signal handlers for graceful shutdown
    3. Starts the engine
    4. Waits for shutdown signal
    5. Stops the engine gracefully
    
    Args:
        config: Engine configuration
    """
    # Create engine
    engine = WorkflowEngine(config)
    
    # Setup signal handlers for graceful shutdown
    # Note: Signal handlers must be set up in the main thread
    engine.setup_signal_handlers()
    
    try:
        # Start the engine
        await engine.start()
        
        # Display status
        status = engine.get_status()
        print("\n" + "=" * 60)
        print("Workflow Engine Started Successfully")
        print("=" * 60)
        print(f"\nProduction Workflows: {len(status['workflows'])}")
        for workflow_id, workflow_info in status['workflows'].items():
            print(f"  - {workflow_info['name']}")
            print(f"    ID: {workflow_id}")
            print(f"    Nodes: {workflow_info['node_count']}, Edges: {workflow_info['edge_count']}")
        print(f"\nActive Triggers: {len(status['triggers'])}")
        print("\nPress Ctrl+C to stop the engine")
        print("=" * 60 + "\n")
        
        # Wait for shutdown signal
        await engine.wait_for_shutdown()
        
    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt")
    except Exception as e:
        logger.critical(f"Engine error: {e}", exc_info=True)
        raise
    finally:
        # Ensure engine is stopped
        await engine.stop()


def main() -> int:
    """
    Main entry point for the workflow engine CLI.
    
    Returns:
        Exit code (0 for success, non-zero for error)
    """
    try:
        # Parse command-line arguments
        args = parse_arguments()
        
        # Handle version flag
        if args.version:
            display_version()
            return 0
        
        # Load configuration
        config = load_configuration(args)
        
        # Setup logging
        setup_logging(config.log_level)
        
        # Handle show-config flag
        if args.show_config:
            display_config(config)
            return 0
        
        # Run the engine
        logger.info("Starting ADK Workflow Engine...")
        asyncio.run(run_engine(config))
        
        logger.info("ADK Workflow Engine stopped")
        return 0
        
    except KeyboardInterrupt:
        print("\nShutdown requested by user")
        return 0
    except ValueError as e:
        print(f"Configuration error: {e}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"Fatal error: {e}", file=sys.stderr)
        logger.critical(f"Fatal error: {e}", exc_info=True)
        return 2


if __name__ == "__main__":
    sys.exit(main())
