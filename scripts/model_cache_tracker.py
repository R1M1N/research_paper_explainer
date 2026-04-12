#!/usr/bin/env python3
import subprocess
import json
import os
import datetime
import logging
from typing import Dict, Any

# --- Configuration ---
CACHE_DIR = os.path.expanduser("~/.cache/model_tracker")
INVENTORY_FILE = os.path.join(CACHE_DIR, "inventory.json")
HISTORY_LOG = os.path.join(CACHE_DIR, "history.log")
LOG_FILE = os.path.join(CACHE_DIR, "tracker_debug.log")

# Setup logging
logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

def run_command(command):
    """Run a shell command and return stdout."""
    try:
        result = subprocess.run(
            command, 
            shell=True, 
            check=True, 
            stdout=subprocess.PIPE, 
            stderr=subprocess.PIPE,
            text=True
        )
        return result.stdout.strip()
    except subprocess.CalledProcessError as e:
        logging.error(f"Command failed: {command}\nError: {e.stderr}")
        return ""

def get_ollama_models() -> Dict[str, Any]:
    """Parse 'ollama list' output."""
    models = {}
    output = run_command("ollama list")
    if not output:
        return models
    
    lines = output.split('\n')
    # Skip header if present (NAME ID SIZE MODIFIED)
    if lines and "NAME" in lines[0] and "ID" in lines[0]:
        lines = lines[1:]
        
    for line in lines:
        parts = line.split()
        if len(parts) >= 3:
            name = parts[0]
            model_id = parts[1]
            size = parts[2]
            models[name] = {"id": model_id, "size": size, "source": "ollama"}
    return models

def get_hf_models() -> Dict[str, Any]:
    """Parse output from hf/huggingface-cli cache commands."""
    models = {}
    
    # List of commands to try in order
    commands_to_try = [
        "/home/siya/miniconda3/bin/hf cache ls",  # Absolute path (most reliable for cron)
        "hf cache ls",                            # Standard alias
        "huggingface-cli scan-cache",             # New CLI standard
        "hf cache scan",                          # Alternative alias
    ]
    
    output = ""
    success_command = ""
    
    for cmd in commands_to_try:
        if "/home/siya/miniconda3/bin/hf" in cmd and not os.path.exists("/home/siya/miniconda3/bin/hf"):
            continue
            
        logging.info(f"Trying HF command: {cmd}")
        output = run_command(cmd)
        if output:
            success_command = cmd
            break
            
    if not output:
        # CRITICAL: If all commands fail, assume ERROR rather than empty inventory.
        logging.error("All HF cache commands failed - skipping HF update to prevent false deletions")
        return models  # Return empty dict but log error - consider raising exception if strict

    lines = output.split('\n')
    start_parsing = False
    
    # Parsing logic adapts slightly depending on command output
    # 'hf cache ls' and 'scan-cache' usually share similar table text format or JSON
    # For now, we assume the table format which is common to 'ls' and 'scan' in text mode
    
    for line in lines:
        if not line.strip():
            continue
        if "ID" in line and "SIZE" in line: # Header
            start_parsing = True
            continue
        if "Found" in line and "repo(s)" in line: # Footer summary
            break
            
        if start_parsing:
            parts = line.split()
            if len(parts) >= 2:
                repo_id = parts[0]
                size = parts[1]
                if repo_id == "NAME" or repo_id.startswith("-") or repo_id == "REPO":
                    continue
                    
                models[repo_id] = {"size": size, "source": "huggingface"}
                
    return models

def log_history(message):
    """Append a message to the history log with timestamp."""
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(HISTORY_LOG, "a") as f:
        f.write(f"[{timestamp}] {message}\n")
    print(message) # Also print to stdout for manual runs

def main():
    logging.info("Starting model cache tracker...")
    
    # 1. Gather current state
    current_inventory = {}
    
    try:
        ollama_models = get_ollama_models()
        current_inventory.update(ollama_models)
    except Exception as e:
        logging.error(f"Failed to get Ollama models: {e}")

    try:
        hf_models = get_hf_models()
        current_inventory.update(hf_models)
    except Exception as e:
        logging.error(f"Failed to get HF models: {e}")

    # 2. Load previous state
    previous_inventory = {}
    if os.path.exists(INVENTORY_FILE):
        try:
            with open(INVENTORY_FILE, "r") as f:
                previous_inventory = json.load(f)
        except json.JSONDecodeError:
            logging.warning("Inventory file corrupted, starting fresh.")

    # 3. Compare
    added = []
    removed = []
    
    # Check for additions
    for name, data in current_inventory.items():
        if name not in previous_inventory:
            added.append((name, data))
            
    # 4. Log changes
    if added:
        logging.info(f"Changes detected: {len(added)} added.")
        
        for name, data in added:
            msg = f"ADDED: {data['source'].upper()} model '{name}' ({data['size']})"
            log_history(msg)
    else:
        logging.info("No new models detected.")

    # 5. Save new state
    with open(INVENTORY_FILE, "w") as f:
        json.dump(current_inventory, f, indent=2)

if __name__ == "__main__":
    main()
