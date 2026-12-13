"""Deployment functions."""

import re
import logging
from pathlib import Path
from typing import Optional

from pinme_deploy.commands import run_command, build_project
from pinme_deploy.utils import find_static_dir
from pinme_deploy.config import load_config

logger = logging.getLogger(__name__)

def deploy(project_path: Path, target_dir: Optional[str] = None) -> Optional[str]:
    """Deploy the project to PinMe."""
    # Load configuration
    config = load_config(project_path)
    
    # Use static directory from config if provided
    if not target_dir:
        target_dir = config.get("static_dir")
        if not target_dir:
            target_dir = find_static_dir(project_path)
            if not target_dir:
                # Try building first
                if build_project(project_path):
                    target_dir = find_static_dir(project_path)
    
    if not target_dir:
        logger.error("No static directory (dist/build/out/public) with index.html found.")
        return None

    logger.info(f"Uploading {target_dir} to PinMe...")
    try:
        # Prepare pinme command
        cmd = ["pinme", "upload", target_dir]
        
        # Add app key if configured
        app_key = config.get("app_key")
        if app_key:
            cmd.extend(["--appkey", app_key])
        
        # Use --no-prompt or similar if supported
        # Some versions of pinme support --yes or --no-interactive
        cmd.extend(["--yes"])
        
        result = run_command(cmd, cwd=project_path)
        
        # Combined output to search for URL
        output = result.stdout + result.stderr
        logger.debug(f"PinMe output: {output}")
        
        # Look for preview URL: https://pinme.eth.limo/#/preview/*
        # More robust regex to handle different output formats
        url_patterns = [
            r'https://pinme\.eth\.limo/#/preview/[a-zA-Z0-9]+',
            r'Preview URL:\s*(https?://[^\s]+)',
            r'Deployed to:\s*(https?://[^\s]+)',
            r'URL:\s*(https?://[^\s]+)'
        ]
        
        for pattern in url_patterns:
            url_match = re.search(pattern, output)
            if url_match:
                url = url_match.group(1) if len(url_match.groups()) > 0 else url_match.group(0)
                logger.info(f"Deployment successful, preview URL: {url}")
                return url
        
        logger.error("Failed to find preview URL in PinMe output.")
        logger.debug(f"Full PinMe output: {output}")
        return None
    except Exception as e:
        logger.error(f"Error deploying to PinMe: {e}")
        return None
