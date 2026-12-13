"""Command execution functions."""

import subprocess
import logging
from pathlib import Path
from typing import Optional, Tuple, Union

logger = logging.getLogger(__name__)

def run_command(command: Union[list, str], cwd: Optional[Path] = None) -> subprocess.CompletedProcess:
    """Run a command and return the result."""
    logger.info(f"Executing: {' '.join(command) if isinstance(command, list) else command}")
    try:
        result = subprocess.run(
            command, 
            shell=isinstance(command, str), 
            capture_output=True, 
            text=True, 
            cwd=str(cwd) if cwd else None
        )
        return result
    except Exception as e:
        logger.error(f"Error running command: {e}")
        raise

def check_nodejs() -> Tuple[bool, str]:
    """Check if Node.js is installed and meets the version requirement."""
    import re
    try:
        result = run_command(["node", "--version"])
        if result.returncode != 0:
            return False, "Node.js not found."
        
        version_match = re.search(r'v(\d+)\.', result.stdout)
        if version_match:
            major_version = int(version_match.group(1))
            if major_version < 16:
                return False, f"Node.js version {result.stdout.strip()} is too old. Requires >=16.13.0."
        return True, result.stdout.strip()
    except Exception as e:
        logger.error(f"Error checking Node.js: {e}")
        return False, f"Error checking Node.js: {e}"

def check_pinme() -> bool:
    """Check if PinMe CLI is installed, and install it if not."""
    try:
        result = run_command(["pinme", "--version"])
        if result.returncode == 0:
            version = result.stdout.strip()
            logger.info(f"PinMe CLI version: {version}")
            # Basic version check (optional)
            # You can add more detailed version checking if needed
            return True
        
        logger.info("PinMe not found, attempting to install...")
        # Try installing without sudo first
        install_result = run_command(["npm", "install", "-g", "pinme"])
        if install_result.returncode != 0:
            logger.error(f"Installation failed: {install_result.stderr}")
            logger.warning("Try running with sudo or using a local installation.")
            return False
        
        # Verify installation after install
        verify_result = run_command(["pinme", "--version"])
        if verify_result.returncode == 0:
            logger.info(f"PinMe installed successfully: {verify_result.stdout.strip()}")
            return True
        else:
            logger.error("Failed to verify PinMe installation.")
            return False
    except Exception as e:
        logger.error(f"Error checking/installing PinMe: {e}")
        return False

def build_project(project_path: Path) -> bool:
    """Build the project if a build script exists."""
    import json
    from pinme_deploy.config import load_config
    
    # Load configuration
    config = load_config(project_path)
    
    # Check if custom build command is configured
    custom_build_cmd = config.get("build_command")
    if custom_build_cmd:
        logger.info(f"Using custom build command: {custom_build_cmd}")
        try:
            # Split command if it contains spaces
            if isinstance(custom_build_cmd, str) and ' ' in custom_build_cmd:
                cmd = custom_build_cmd.split()
            else:
                cmd = [custom_build_cmd]
            
            result = run_command(cmd, cwd=project_path)
            if result.returncode != 0:
                logger.error(f"Build failed: {result.stderr}")
                return False
            logger.info("Build completed successfully.")
            return True
        except Exception as e:
            logger.error(f"Error running custom build command: {e}")
            return False
    
    # Fall back to package.json build script
    package_json = project_path / "package.json"
    if not package_json.exists():
        logger.debug("No package.json found, skipping build.")
        return False
    
    try:
        with open(package_json, 'r') as f:
            data = json.load(f)
            if "scripts" in data and "build" in data["scripts"]:
                logger.info("Building project...")
                # Try npm or yarn/pnpm if lockfiles exist
                if (project_path / "package-lock.json").exists():
                    cmd = ["npm", "run", "build"]
                elif (project_path / "yarn.lock").exists():
                    cmd = ["yarn", "build"]
                elif (project_path / "pnpm-lock.yaml").exists():
                    cmd = ["pnpm", "build"]
                else:
                    cmd = ["npm", "run", "build"]
                
                result = run_command(cmd, cwd=project_path)
                if result.returncode != 0:
                    logger.error(f"Build failed: {result.stderr}")
                    return False
                logger.info("Build completed successfully.")
                return True
    except json.JSONDecodeError as e:
        logger.error(f"Error parsing package.json: {e}")
    except Exception as e:
        logger.error(f"Error building project: {e}")
    return False
