import os
import logging
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)

def ensure_directory_exists(directory_path: str) -> bool:
    """
    Ensure that a directory exists, creating it if necessary
    
    Args:
        directory_path: Path to the directory
        
    Returns:
        True if the directory exists or was created, False otherwise
    """
    try:
        if not os.path.exists(directory_path):
            os.makedirs(directory_path, exist_ok=True)
            logger.info(f"Created directory: {directory_path}")
        return True
    except Exception as e:
        logger.error(f"Error creating directory {directory_path}: {str(e)}")
        return False

def is_technical_question(query: str) -> bool:
    """
    Determine if a query is related to technical topics
    
    Args:
        query: User query
        
    Returns:
        True if the query is technical, False otherwise
    """
    technical_keywords = [
        "react", "reactjs", "next", "nextjs", "javascript", "js", 
        "typescript", "ts", "tailwind", "tailwindcss", "css",
        "fastapi", "flask", "python", "api", "component", "jsx", "tsx",
        "hook", "state", "props", "router", "routing", "redux", "context",
        "function", "class", "interface", "type", "module", "import", "export",
        "async", "await", "promise", "callback", "middleware", "endpoint",
        "request", "response", "http", "rest", "graphql", "database", "query"
    ]
    
    # Convert query to lowercase for case-insensitive matching
    query_lower = query.lower()
    
    # Check if any technical keyword is in the query
    for keyword in technical_keywords:
        if keyword in query_lower:
            return True
    
    return False 