#!/usr/bin/env python3
"""
Script to load example workflows into MongoDB.

Usage:
    python scripts/load_examples.py
    python scripts/load_examples.py --mongo-uri mongodb://localhost:27017
"""

import argparse
import json
import os
import sys
from pathlib import Path
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, OperationFailure


def load_workflows(mongo_uri: str, database: str, collection: str, examples_dir: str):
    """Load all example workflow JSON files into MongoDB."""
    
    print(f"Connecting to MongoDB at {mongo_uri}...")
    try:
        client = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
        # Test connection
        client.admin.command('ping')
        print("✓ Connected to MongoDB successfully")
    except ConnectionFailure as e:
        print(f"✗ Failed to connect to MongoDB: {e}")
        return False
    
    db = client[database]
    workflows_collection = db[collection]
    
    # Find all JSON files in examples directory
    examples_path = Path(examples_dir)
    if not examples_path.exists():
        print(f"✗ Examples directory not found: {examples_dir}")
        return False
    
    json_files = list(examples_path.glob("*.json"))
    if not json_files:
        print(f"✗ No JSON files found in {examples_dir}")
        return False
    
    print(f"\nFound {len(json_files)} workflow files:")
    for file in json_files:
        print(f"  - {file.name}")
    
    print("\nLoading workflows...")
    loaded_count = 0
    
    for json_file in json_files:
        try:
            with open(json_file, 'r', encoding='utf-8') as f:
                workflow = json.load(f)
            
            # Check if workflow already exists
            existing = workflows_collection.find_one({"name": workflow.get("name")})
            
            if existing:
                print(f"  ⚠ Workflow '{workflow['name']}' already exists, skipping...")
                continue
            
            # Insert workflow
            result = workflows_collection.insert_one(workflow)
            print(f"  ✓ Loaded '{workflow['name']}' (ID: {result.inserted_id})")
            loaded_count += 1
            
        except json.JSONDecodeError as e:
            print(f"  ✗ Failed to parse {json_file.name}: {e}")
        except Exception as e:
            print(f"  ✗ Failed to load {json_file.name}: {e}")
    
    print(f"\n{'='*60}")
    print(f"Summary: Loaded {loaded_count} new workflows")
    print(f"Total workflows in collection: {workflows_collection.count_documents({})}")
    print(f"Production workflows: {workflows_collection.count_documents({'status': 'production'})}")
    print(f"{'='*60}")
    
    return True


def main():
    parser = argparse.ArgumentParser(
        description="Load example workflows into MongoDB",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python scripts/load_examples.py
  python scripts/load_examples.py --mongo-uri mongodb://localhost:27017
  python scripts/load_examples.py --database mydb --collection myworkflows
        """
    )
    
    parser.add_argument(
        '--mongo-uri',
        default='mongodb://localhost:27017',
        help='MongoDB connection URI (default: mongodb://localhost:27017)'
    )
    
    parser.add_argument(
        '--database',
        default='hrassist',
        help='Database name (default: hrassist)'
    )
    
    parser.add_argument(
        '--collection',
        default='workflows',
        help='Collection name (default: workflows)'
    )
    
    parser.add_argument(
        '--examples-dir',
        default='examples',
        help='Directory containing example JSON files (default: examples)'
    )
    
    args = parser.parse_args()
    
    print("="*60)
    print("ADK Workflow Engine - Example Workflow Loader")
    print("="*60)
    
    success = load_workflows(
        mongo_uri=args.mongo_uri,
        database=args.database,
        collection=args.collection,
        examples_dir=args.examples_dir
    )
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
