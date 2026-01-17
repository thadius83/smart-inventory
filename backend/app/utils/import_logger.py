"""
Import Logger - Comprehensive logging for web upload imports
Captures all stages: PDF → AI → Preview → Execution
"""
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional


class ImportLogger:
    """Logger for tracking import operations with detailed diagnostics"""
    
    def __init__(self, log_dir: str = "data/logs/imports"):
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        
        # Create timestamped log file
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.log_file = self.log_dir / f"import_{timestamp}.json"
        
        # Initialize log structure
        self.log_data = {
            "timestamp": datetime.now().isoformat(),
            "stages": [],
            "errors": [],
            "warnings": []
        }
        
        # Setup Python logger
        self.logger = logging.getLogger(f"import_{timestamp}")
        self.logger.setLevel(logging.DEBUG)
        
        # File handler
        file_handler = logging.FileHandler(self.log_dir / f"import_{timestamp}.log")
        file_handler.setLevel(logging.DEBUG)
        formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
        file_handler.setFormatter(formatter)
        self.logger.addHandler(file_handler)
    
    def log_stage(self, stage: str, data: Dict[str, Any], success: bool = True):
        """Log a processing stage"""
        stage_entry = {
            "stage": stage,
            "timestamp": datetime.now().isoformat(),
            "success": success,
            "data": data
        }
        self.log_data["stages"].append(stage_entry)
        self.logger.info(f"Stage: {stage} - Success: {success}")
        self._save()
    
    def log_error(self, error: str, details: Optional[Dict] = None):
        """Log an error"""
        error_entry = {
            "timestamp": datetime.now().isoformat(),
            "error": error,
            "details": details or {}
        }
        self.log_data["errors"].append(error_entry)
        self.logger.error(f"Error: {error} - Details: {json.dumps(details)}")
        self._save()
    
    def log_warning(self, warning: str, details: Optional[Dict] = None):
        """Log a warning"""
        warning_entry = {
            "timestamp": datetime.now().isoformat(),
            "warning": warning,
            "details": details or {}
        }
        self.log_data["warnings"].append(warning_entry)
        self.logger.warning(f"Warning: {warning} - Details: {json.dumps(details)}")
        self._save()
    
    def log_date_parsing(self, raw_date: str, parsed_date: Optional[datetime], method: str, success: bool):
        """Log date parsing attempts"""
        self.log_stage("date_parsing", {
            "raw_date": raw_date,
            "parsed_date": parsed_date.isoformat() if parsed_date else None,
            "parsing_method": method,
            "success": success
        }, success=success)
    
    def _save(self):
        """Save log data to JSON file"""
        with open(self.log_file, 'w') as f:
            json.dump(self.log_data, f, indent=2, default=str)
    
    def get_log_path(self) -> str:
        """Get the path to the current log file"""
        return str(self.log_file)
