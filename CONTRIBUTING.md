# Contributing to ADK Workflow Engine

Thank you for your interest in contributing to the ADK Workflow Engine! This document provides guidelines and instructions for contributing.

## Getting Started

1. **Fork the repository** on GitHub
2. **Clone your fork** locally:
   ```bash
   git clone https://github.com/your-username/adk-workflow-engine.git
   cd adk-workflow-engine
   ```
3. **Set up development environment**:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # or .venv\Scripts\activate on Windows
   pip install -r requirements.txt
   ```
4. **Create a branch** for your changes:
   ```bash
   git checkout -b feature/your-feature-name
   ```

## Development Workflow

### 1. Make Your Changes

- Write clear, readable code
- Follow Python best practices (PEP 8)
- Add type hints to all functions
- Include docstrings for classes and functions

### 2. Write Tests

- Add tests for new functionality in `tests/`
- Ensure existing tests still pass
- Aim for high test coverage

Run tests:
```bash
pytest tests/ -v
```

Run with coverage:
```bash
pytest tests/ --cov=src.workflow_engine --cov-report=html
```

### 3. Update Documentation

- Update README.md if adding new features
- Add docstrings to new code
- Update relevant documentation in `docs/`

### 4. Commit Your Changes

Use clear, descriptive commit messages:
```bash
git add .
git commit -m "Add feature: description of what you added"
```

### 5. Push and Create Pull Request

```bash
git push origin feature/your-feature-name
```

Then create a Pull Request on GitHub.

## Code Style

### Python Style Guide

- Follow [PEP 8](https://pep8.org/)
- Use 4 spaces for indentation
- Maximum line length: 100 characters
- Use type hints for function parameters and return values

Example:
```python
from typing import Dict, Any, Optional

async def execute_node(
    node_id: str,
    inputs: Dict[str, Any],
    properties: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Execute a workflow node.
    
    Args:
        node_id: Unique identifier for the node
        inputs: Input data for the node
        properties: Optional node configuration
        
    Returns:
        Dictionary containing node execution results
    """
    # Implementation here
    pass
```

### Naming Conventions

- **Classes**: PascalCase (e.g., `WorkflowEngine`, `NodeExecutor`)
- **Functions/Methods**: snake_case (e.g., `execute_workflow`, `load_config`)
- **Constants**: UPPER_SNAKE_CASE (e.g., `MAX_RETRIES`, `DEFAULT_TIMEOUT`)
- **Private methods**: Prefix with underscore (e.g., `_internal_method`)

## Adding New Node Types

To add a new node executor:

1. **Create executor file** in `src/workflow_engine/node_executors/`:
   ```python
   # my_node_executor.py
   from typing import Dict, Any
   from . import BaseNodeExecutor
   
   class MyNodeExecutor(BaseNodeExecutor):
       async def execute(
           self,
           context: ToolContext,
           inputs: Dict[str, Any],
           properties: Dict[str, Any]
       ) -> Dict[str, Any]:
           # Implementation
           return {"output": result}
   ```

2. **Register in agent factory** (`agent_factory.py`):
   ```python
   from .node_executors.my_node_executor import MyNodeExecutor
   
   # In _create_tools_for_nodes method:
   elif node.component_type == "my-node-type":
       executor = MyNodeExecutor()
   ```

3. **Add tests** in `tests/test_node_executors.py`

4. **Update documentation** in README.md

## Testing Guidelines

### Unit Tests

- Test individual components in isolation
- Mock external dependencies (databases, APIs, etc.)
- Use descriptive test names

Example:
```python
def test_workflow_loader_connects_to_mongodb():
    """Test that WorkflowLoader successfully connects to MongoDB."""
    loader = WorkflowLoader(mongo_uri="mongodb://localhost:27017")
    # Test implementation
```

### Integration Tests

- Test component interactions
- Use test databases/services
- Clean up after tests

### Running Specific Tests

```bash
# Run specific test file
pytest tests/test_workflow_engine.py -v

# Run specific test
pytest tests/test_workflow_engine.py::test_engine_startup -v

# Run tests matching pattern
pytest tests/ -k "workflow" -v
```

## Documentation

### Docstring Format

Use Google-style docstrings:

```python
def process_data(data: Dict[str, Any], options: Optional[Dict] = None) -> str:
    """
    Process input data according to specified options.
    
    Args:
        data: Input data dictionary
        options: Optional processing configuration
        
    Returns:
        Processed data as string
        
    Raises:
        ValueError: If data is invalid
        ProcessingError: If processing fails
        
    Example:
        >>> process_data({"key": "value"})
        "processed: value"
    """
    pass
```

### README Updates

When adding features, update:
- Feature list
- Configuration section (if adding config options)
- Usage examples
- Troubleshooting section (if relevant)

## Pull Request Guidelines

### Before Submitting

- [ ] All tests pass
- [ ] Code follows style guidelines
- [ ] Documentation is updated
- [ ] Commit messages are clear
- [ ] Branch is up to date with main

### PR Description Template

```markdown
## Description
Brief description of changes

## Type of Change
- [ ] Bug fix
- [ ] New feature
- [ ] Breaking change
- [ ] Documentation update

## Testing
Describe testing performed

## Checklist
- [ ] Tests added/updated
- [ ] Documentation updated
- [ ] Code follows style guidelines
```

## Reporting Issues

### Bug Reports

Include:
- Clear description of the bug
- Steps to reproduce
- Expected vs actual behavior
- Environment details (OS, Python version, etc.)
- Relevant logs or error messages

### Feature Requests

Include:
- Clear description of the feature
- Use case / motivation
- Proposed implementation (if any)
- Examples of similar features elsewhere

## Questions?

- Open an issue for questions
- Check existing issues and documentation first
- Be respectful and constructive

## License

By contributing, you agree that your contributions will be licensed under the same license as the project.

Thank you for contributing! 🎉
