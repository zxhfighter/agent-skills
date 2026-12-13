"""Configuration management."""

import os
import json
import logging
from pathlib import Path
from typing import Dict, Optional, Any

logger = logging.getLogger(__name__)

class Config:
    """Configuration class for PinMe Deploy."""
    
    def __init__(self, config_path: Optional[Path] = None):
        """Initialize configuration."""
        self.config: Dict[str, Any] = {
            "build_command": None,
            "static_dir": None,
            "app_key": None,
            "timeout": 300,  # 5 minutes
            "verbose": False
        }
        
        # Load from config file if provided
        if config_path and config_path.exists():
            self.load_from_file(config_path)
        
        # Load from environment variables
        self.load_from_env()
    
    def load_from_file(self, config_path: Path) -> None:
        """Load configuration from a JSON file."""
        try:
            with open(config_path, 'r') as f:
                config_data = json.load(f)
                self.config.update(config_data)
            logger.info(f"Loaded configuration from: {config_path}")
        except json.JSONDecodeError as e:
            logger.error(f"Error parsing config file: {e}")
        except Exception as e:
            logger.error(f"Error loading config file: {e}")
    
    def load_from_env(self) -> None:
        """Load configuration from environment variables."""
        # App key from environment
        app_key = os.environ.get("PINME_APP_KEY")
        if app_key:
            self.config["app_key"] = app_key
            logger.info("Loaded PinMe AppKey from environment variable")
        
        # Build command from environment
        build_command = os.environ.get("PINME_BUILD_COMMAND")
        if build_command:
            self.config["build_command"] = build_command
            logger.info(f"Loaded build command from environment: {build_command}")
        
        # Static directory from environment
        static_dir = os.environ.get("PINME_STATIC_DIR")
        if static_dir:
            self.config["static_dir"] = static_dir
            logger.info(f"Loaded static directory from environment: {static_dir}")
        
        # Verbose mode from environment
        verbose = os.environ.get("PINME_VERBOSE")
        if verbose and verbose.lower() in ["true", "1", "yes"]:
            self.config["verbose"] = True
            logger.info("Enabled verbose mode from environment")
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get a configuration value."""
        return self.config.get(key, default)
    
    def set(self, key: str, value: Any) -> None:
        """Set a configuration value."""
        self.config[key] = value

def load_config(project_path: Path) -> Config:
    """Load configuration from project directory."""
    # Check for config files in the project directory
    config_paths = [
        project_path / ".pinme.json",
        project_path / "pinme.json",
        project_path / ".pinme.config.json"
    ]
    
    for config_path in config_paths:
        if config_path.exists():
            return Config(config_path)
    
    # No config file found, return default config
    return Config()
