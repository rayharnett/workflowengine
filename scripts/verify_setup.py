#!/usr/bin/env python3
"""
Script to verify the ADK Workflow Engine setup.

Checks:
- Python version
- Required packages
- MongoDB connection
- LM Studio connection (if configured)
- Environment variables

Usage:
    python scripts/verify_setup.py
"""

import sys
import os
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

def check_python_version():
    """Check Python version is 3.10+"""
    print("Checking Python version...")
    version = sys.version_info
    if version.major >= 3 and version.minor >= 10:
        print(f"  ✓ Python {version.major}.{version.minor}.{version.micro}")
        return True
    else:
        print(f"  ✗ Python {version.major}.{version.minor}.{version.micro} (requires 3.10+)")
        return False


def check_packages():
    """Check required packages are installed"""
    print("\nChecking required packages...")
    required = [
        'pymongo',
        'motor',
        'python-dotenv',
        'aiosmtplib',
        'aioimaplib',
        'jsonpath_ng'
    ]
    
    all_installed = True
    for package in required:
        try:
            __import__(package.replace('-', '_'))
            print(f"  ✓ {package}")
        except ImportError:
            print(f"  ✗ {package} (not installed)")
            all_installed = False
    
    return all_installed


def check_mongodb():
    """Check MongoDB connection"""
    print("\nChecking MongoDB connection...")
    try:
        from pymongo import MongoClient
        from dotenv import load_dotenv
        
        load_dotenv()
        mongo_uri = os.getenv('MONGO_URI', 'mongodb://localhost:27017')
        
        client = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
        client.admin.command('ping')
        
        print(f"  ✓ Connected to MongoDB at {mongo_uri}")
        
        # Check database and collection
        db_name = os.getenv('MONGO_DATABASE', 'hrassist')
        coll_name = os.getenv('MONGO_COLLECTION', 'workflows')
        
        db = client[db_name]
        collection = db[coll_name]
        count = collection.count_documents({})
        
        print(f"  ✓ Database: {db_name}")
        print(f"  ✓ Collection: {coll_name} ({count} workflows)")
        
        return True
    except Exception as e:
        print(f"  ✗ MongoDB connection failed: {e}")
        return False


def check_llm_studio():
    """Check LM Studio connection"""
    print("\nChecking LM Studio connection...")
    try:
        import requests
        from dotenv import load_dotenv
        
        load_dotenv()
        base_url = os.getenv('LLM_BASE_URL', 'http://localhost:1234/v1')
        
        response = requests.get(f"{base_url}/models", timeout=5)
        
        if response.status_code == 200:
            models = response.json()
            print(f"  ✓ Connected to LM Studio at {base_url}")
            if 'data' in models and len(models['data']) > 0:
                print(f"  ✓ Available models: {len(models['data'])}")
                for model in models['data'][:3]:  # Show first 3
                    print(f"    - {model.get('id', 'unknown')}")
            return True
        else:
            print(f"  ✗ LM Studio returned status {response.status_code}")
            return False
            
    except requests.exceptions.ConnectionError:
        print(f"  ⚠ LM Studio not running (optional for testing)")
        return True  # Not critical
    except Exception as e:
        print(f"  ⚠ Could not check LM Studio: {e}")
        return True  # Not critical


def check_env_vars():
    """Check environment variables"""
    print("\nChecking environment variables...")
    try:
        from dotenv import load_dotenv
        load_dotenv()
        
        required_vars = [
            'MONGO_URI',
            'MONGO_DATABASE',
            'MONGO_COLLECTION',
            'LLM_PROVIDER',
            'LLM_MODEL'
        ]
        
        optional_vars = [
            'EMAIL_PASSWORD',
            'SMTP_PASSWORD',
            'WORKDAY_USERNAME',
            'WORKDAY_PASSWORD'
        ]
        
        all_set = True
        for var in required_vars:
            value = os.getenv(var)
            if value:
                print(f"  ✓ {var}")
            else:
                print(f"  ✗ {var} (not set)")
                all_set = False
        
        print("\n  Optional variables:")
        for var in optional_vars:
            value = os.getenv(var)
            if value:
                print(f"  ✓ {var}")
            else:
                print(f"  ⚠ {var} (not set)")
        
        return all_set
    except Exception as e:
        print(f"  ✗ Error checking environment: {e}")
        return False


def main():
    print("="*60)
    print("ADK Workflow Engine - Setup Verification")
    print("="*60)
    
    checks = [
        ("Python Version", check_python_version),
        ("Required Packages", check_packages),
        ("MongoDB Connection", check_mongodb),
        ("LM Studio Connection", check_llm_studio),
        ("Environment Variables", check_env_vars)
    ]
    
    results = []
    for name, check_func in checks:
        try:
            result = check_func()
            results.append((name, result))
        except Exception as e:
            print(f"\n✗ Error during {name} check: {e}")
            results.append((name, False))
    
    print("\n" + "="*60)
    print("Summary:")
    print("="*60)
    
    for name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status:8} {name}")
    
    all_passed = all(result for _, result in results)
    
    if all_passed:
        print("\n✓ All checks passed! You're ready to run the workflow engine.")
        print("\nNext steps:")
        print("  1. Load example workflows: python scripts/load_examples.py")
        print("  2. Start the engine: python -m src.workflow_engine")
    else:
        print("\n✗ Some checks failed. Please fix the issues above.")
        print("\nRefer to docs/SETUP_GUIDE.md for detailed setup instructions.")
    
    sys.exit(0 if all_passed else 1)


if __name__ == '__main__':
    main()
