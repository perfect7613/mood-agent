"""
Utility helper functions for the mood orchestration agent.
"""
import os
import requests
from pathlib import Path
from typing import Optional


def download_file(url: str, destination: Path) -> bool:
    """
    Download a file from a URL to a destination path.
    
    Args:
        url: URL to download from
        destination: Path to save the file
        
    Returns:
        True if successful, False otherwise
    """
    try:
        response = requests.get(url, stream=True, timeout=30)
        response.raise_for_status()
        
        destination.parent.mkdir(parents=True, exist_ok=True)
        
        with open(destination, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        
        return True
    except Exception as e:
        print(f"Error downloading file: {e}")
        return False


def ensure_dir(path: Path) -> Path:
    """
    Ensure a directory exists, create if it doesn't.
    
    Args:
        path: Directory path
        
    Returns:
        The path object
    """
    path.mkdir(parents=True, exist_ok=True)
    return path


def cleanup_temp_file(file_path: Path, ignore_errors: bool = True) -> None:
    """
    Clean up a temporary file.
    
    Args:
        file_path: Path to the file to delete
        ignore_errors: Whether to ignore errors during deletion
    """
    try:
        if file_path.exists():
            os.remove(file_path)
    except Exception as e:
        if not ignore_errors:
            raise e
