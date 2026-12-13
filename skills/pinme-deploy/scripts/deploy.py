import sys
import os
import logging
from pathlib import Path
from typing import Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Add the scripts directory to the path so we can import pinme_deploy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pinme_deploy.commands import check_nodejs, check_pinme
from pinme_deploy.deploy import deploy

def validate_project_path(path: str) -> Optional[Path]:
    """Validate the project path and return a resolved Path object."""
    try:
        # Resolve the path to absolute
        project_path = Path(path).resolve()
        
        # Check if path exists and is a directory
        if not project_path.exists():
            logger.error(f"Path does not exist: {project_path}")
            return None
        
        if not project_path.is_dir():
            logger.error(f"Path is not a directory: {project_path}")
            return None
        
        # Check for path traversal attempts
        # Ensure the path is within the current filesystem and not a symlink
        if project_path.is_symlink():
            logger.error(f"Symlinks are not allowed: {project_path}")
            return None
        
        # Check for write permissions in the directory
        if not os.access(project_path, os.W_OK):
            logger.error(f"No write permissions in directory: {project_path}")
            return None
        
        return project_path
    except Exception as e:
        logger.error(f"Error validating project path: {e}")
        return None

if __name__ == "__main__":
    try:
        path = sys.argv[1] if len(sys.argv) > 1 else "."
        project_path = validate_project_path(path)
        
        if not project_path:
            sys.exit(1)
        
        logger.info(f"Deploying project from: {project_path}")
        
        ok, msg = check_nodejs()
        if not ok:
            logger.error(msg)
            sys.exit(1)
            
        if not check_pinme():
            logger.error("Failed to ensure PinMe CLI is installed.")
            sys.exit(1)
            
        url = deploy(project_path)
        if url:
            logger.info(f"\nSUCCESS! Preview URL: {url}")
        else:
            logger.error("\nDeployment failed or URL not found in output.")
            sys.exit(1)
    except KeyboardInterrupt:
        logger.info("Deployment cancelled by user.")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        sys.exit(1)
