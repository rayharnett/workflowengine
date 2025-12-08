"""Simple verification script to check project structure."""

import os
import sys

def verify_structure():
    """Verify the project structure is correct."""
    checks = []
    
    # Check directories
    checks.append(("src/workflow_engine directory", os.path.isdir("src/workflow_engine")))
    checks.append(("tests directory", os.path.isdir("tests")))
    
    # Check files
    checks.append(("src/workflow_engine/__init__.py", os.path.isfile("src/workflow_engine/__init__.py")))
    checks.append(("src/workflow_engine/config.py", os.path.isfile("src/workflow_engine/config.py")))
    checks.append(("requirements.txt", os.path.isfile("requirements.txt")))
    checks.append((".env.example", os.path.isfile(".env.example")))
    checks.append(("tests/__init__.py", os.path.isfile("tests/__init__.py")))
    checks.append(("tests/test_config.py", os.path.isfile("tests/test_config.py")))
    
    # Check config.py content
    with open("src/workflow_engine/config.py", "r") as f:
        config_content = f.read()
        checks.append(("LLMConfig class defined", "class LLMConfig" in config_content))
        checks.append(("EngineConfig class defined", "class EngineConfig" in config_content))
        checks.append(("from_env method in LLMConfig", "def from_env" in config_content))
        checks.append(("validate method in LLMConfig", "def validate" in config_content))
    
    # Check requirements.txt content
    with open("requirements.txt", "r") as f:
        req_content = f.read()
        checks.append(("google-adk in requirements", "google-adk" in req_content))
        checks.append(("pymongo in requirements", "pymongo" in req_content))
        checks.append(("motor in requirements", "motor" in req_content))
        checks.append(("python-dotenv in requirements", "python-dotenv" in req_content))
        checks.append(("pydantic in requirements", "pydantic" in req_content))
        checks.append(("pytest in requirements", "pytest" in req_content))
        checks.append(("hypothesis in requirements", "hypothesis" in req_content))
    
    print("Project Structure Verification")
    print("=" * 50)
    
    all_passed = True
    for check_name, result in checks:
        status = "✓" if result else "✗"
        print(f"{status} {check_name}")
        if not result:
            all_passed = False
    
    print("=" * 50)
    if all_passed:
        print("All checks passed!")
        return 0
    else:
        print("Some checks failed!")
        return 1

if __name__ == "__main__":
    sys.exit(verify_structure())
