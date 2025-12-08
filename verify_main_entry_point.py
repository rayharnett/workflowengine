"""
Verification script for Task 17: Create main entry point and CLI

This script verifies that all requirements are met:
- Requirements 1.1: Python 3.10 or higher
- Requirements 1.2: Uses google-adk Python package
- Requirements 1.3: Uses pymongo library
- Requirements 1.4: Uses asyncio for async operations
- Requirements 1.5: Follows Python best practices
"""

import sys
import subprocess
import importlib.util


def check_python_version():
    """Verify Python 3.10 or higher (Requirement 1.1)."""
    print("Checking Python version (Requirement 1.1)...")
    version = sys.version_info
    if version.major >= 3 and version.minor >= 10:
        print(f"  ✓ Python {version.major}.{version.minor}.{version.micro} detected")
        return True
    else:
        print(f"  ✗ Python {version.major}.{version.minor}.{version.micro} detected (requires 3.10+)")
        return False


def check_module_exists(module_name):
    """Check if a module can be imported."""
    try:
        spec = importlib.util.find_spec(module_name)
        return spec is not None
    except (ImportError, ModuleNotFoundError, ValueError):
        return False


def check_dependencies():
    """Verify required dependencies (Requirements 1.2, 1.3, 1.4)."""
    print("\nChecking dependencies...")
    
    dependencies = {
        "google-adk": ("google.adk", "Requirement 1.2"),
        "pymongo": ("pymongo", "Requirement 1.3"),
        "asyncio": ("asyncio", "Requirement 1.4"),
        "motor": ("motor", "Requirement 1.3 (async MongoDB)"),
    }
    
    all_ok = True
    for package_name, (module_name, requirement) in dependencies.items():
        if check_module_exists(module_name):
            print(f"  ✓ {package_name} available ({requirement})")
        else:
            print(f"  ✗ {package_name} not available ({requirement})")
            all_ok = False
    
    return all_ok


def check_main_module():
    """Verify __main__.py exists and can be imported."""
    print("\nChecking main entry point...")
    
    try:
        import src.workflow_engine.__main__ as main_module
        print("  ✓ __main__.py exists and can be imported")
        
        # Check for required functions
        required_functions = [
            "parse_arguments",
            "load_configuration",
            "display_config",
            "display_version",
            "run_engine",
            "main"
        ]
        
        for func_name in required_functions:
            if hasattr(main_module, func_name):
                print(f"  ✓ Function '{func_name}' exists")
            else:
                print(f"  ✗ Function '{func_name}' missing")
                return False
        
        return True
        
    except ImportError as e:
        print(f"  ✗ Failed to import __main__.py: {e}")
        return False


def check_cli_functionality():
    """Verify CLI functionality."""
    print("\nChecking CLI functionality...")
    
    tests = [
        ([sys.executable, "-m", "src.workflow_engine", "--help"], "Help command"),
        ([sys.executable, "-m", "src.workflow_engine", "--version"], "Version command"),
        ([sys.executable, "-m", "src.workflow_engine", "--show-config"], "Show config command"),
    ]
    
    all_ok = True
    for cmd, description in tests:
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=5,
                shell=False
            )
            if result.returncode == 0:
                print(f"  ✓ {description} works")
            else:
                print(f"  ✗ {description} failed with exit code {result.returncode}")
                print(f"    stdout: {result.stdout[:100]}")
                print(f"    stderr: {result.stderr[:100]}")
                all_ok = False
        except Exception as e:
            print(f"  ✗ {description} failed: {e}")
            all_ok = False
    
    return all_ok


def check_signal_handlers():
    """Verify signal handlers can be set up."""
    print("\nChecking signal handlers...")
    
    try:
        from src.workflow_engine.config import EngineConfig
        from src.workflow_engine.workflow_engine import WorkflowEngine
        
        config = EngineConfig.from_env()
        engine = WorkflowEngine(config)
        engine.setup_signal_handlers()
        
        print("  ✓ Signal handlers can be set up")
        return True
        
    except Exception as e:
        print(f"  ✗ Failed to set up signal handlers: {e}")
        return False


def check_best_practices():
    """Verify Python best practices (Requirement 1.5)."""
    print("\nChecking Python best practices (Requirement 1.5)...")
    
    try:
        import src.workflow_engine.__main__ as main_module
        
        # Check for type hints
        import inspect
        functions = [
            main_module.parse_arguments,
            main_module.load_configuration,
            main_module.display_config,
            main_module.main
        ]
        
        has_type_hints = True
        for func in functions:
            sig = inspect.signature(func)
            if sig.return_annotation == inspect.Signature.empty:
                print(f"  ⚠ Function '{func.__name__}' missing return type hint")
                has_type_hints = False
        
        if has_type_hints:
            print("  ✓ Functions have type hints")
        
        # Check for docstrings
        has_docstrings = True
        for func in functions:
            if not func.__doc__:
                print(f"  ⚠ Function '{func.__name__}' missing docstring")
                has_docstrings = False
        
        if has_docstrings:
            print("  ✓ Functions have docstrings")
        
        # Check for error handling
        source = inspect.getsource(main_module.main)
        if "try:" in source and "except" in source:
            print("  ✓ Error handling implemented")
        else:
            print("  ⚠ Error handling may be missing")
        
        return True
        
    except Exception as e:
        print(f"  ✗ Failed to check best practices: {e}")
        return False


def main():
    """Run all verification checks."""
    print("=" * 70)
    print("Task 17 Verification: Create main entry point and CLI")
    print("=" * 70)
    
    checks = [
        ("Python version", check_python_version),
        ("Dependencies", check_dependencies),
        ("Main module", check_main_module),
        ("CLI functionality", check_cli_functionality),
        ("Signal handlers", check_signal_handlers),
        ("Best practices", check_best_practices),
    ]
    
    results = {}
    for name, check_func in checks:
        results[name] = check_func()
    
    print("\n" + "=" * 70)
    print("Verification Summary")
    print("=" * 70)
    
    for name, passed in results.items():
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"{status}: {name}")
    
    all_passed = all(results.values())
    
    print("\n" + "=" * 70)
    if all_passed:
        print("✓ All checks passed! Task 17 is complete.")
    else:
        print("✗ Some checks failed. Please review the output above.")
    print("=" * 70)
    
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
