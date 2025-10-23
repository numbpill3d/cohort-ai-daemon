"""
Configuration for Memory Module

This module provides configuration settings for the memory system,
including cleanup policies, compression settings, and reflection parameters.
"""

from typing import Dict, Any
import json
import os

class MemoryConfig:
    """Configuration class for memory management settings"""
    
    def __init__(self, config_file: str = "memory_config.json"):
        self.config_file = config_file
        self.config = self._load_config()
    
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from file or use defaults"""
        default_config = {
            "cleanup": {
                "max_age_days": 30,
                "min_importance_score": 3,
                "max_memories_per_cleanup": 1000,
                "auto_cleanup_enabled": True,
                "cleanup_schedule": "0 2 * * *"  # Daily at 2 AM
            },
            "compression": {
                "auto_compress_enabled": True,
                "compress_after_days": 14,
                "default_summary_format": "brief",
                "max_compression_batch_size": 50,
                "compression_schedule": "0 1 * * *"  # Daily at 1 AM
            },
            "reflection": {
                "auto_reflection_enabled": True,
                "daily_reflection_time": "0 9 * * *",  # Daily at 9 AM
                "weekly_reflection_day": 1,  # Monday
                "milestone_threshold": 100  # Number of memories for milestone
            },
            "importance_scoring": {
                "content_length_weight": 0.3,
                "keyword_weight": 0.3,
                "user_engagement_weight": 2.0,
                "emotional_significance_weight": 2.0,
                "recency_weight": 3.0
            },
            "storage": {
                "max_memory_size": 10000,  # Maximum memories per user
                "batch_operation_size": 100
            }
        }
        
        # Try to load from file
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r') as f:
                    file_config = json.load(f)
                    # Merge with defaults
                    return self._merge_configs(default_config, file_config)
            except Exception as e:
                print(f"Error loading config file: {e}, using defaults")
                return default_config
        else:
            # Create default config file
            self._save_config(default_config)
            return default_config
    
    def _merge_configs(self, default: Dict, override: Dict) -> Dict:
        """Recursively merge two configuration dictionaries"""
        merged = default.copy()
        for key, value in override.items():
            if key in merged and isinstance(merged[key], dict) and isinstance(value, dict):
                merged[key] = self._merge_configs(merged[key], value)
            else:
                merged[key] = value
        return merged
    
    def _save_config(self, config: Dict[str, Any]):
        """Save configuration to file"""
        try:
            with open(self.config_file, 'w') as f:
                json.dump(config, f, indent=2)
        except Exception as e:
            print(f"Error saving config file: {e}")
    
    def get(self, key_path: str, default=None):
        """
        Get configuration value using dot notation path.
        
        Args:
            key_path: Dot-separated path to configuration value (e.g., "cleanup.max_age_days")
            default: Default value if key not found
            
        Returns:
            Configuration value or default
        """
        keys = key_path.split('.')
        value = self.config
        
        try:
            for key in keys:
                value = value[key]
            return value
        except (KeyError, TypeError):
            return default
    
    def set(self, key_path: str, value):
        """
        Set configuration value using dot notation path.
        
        Args:
            key_path: Dot-separated path to configuration value
            value: Value to set
        """
        keys = key_path.split('.')
        config = self.config
        
        # Navigate to the parent of the target key
        for key in keys[:-1]:
            if key not in config:
                config[key] = {}
            config = config[key]
        
        # Set the value
        config[keys[-1]] = value
        
        # Save the updated configuration
        self._save_config(self.config)
    
    # Convenience methods for common configuration access
    def get_cleanup_config(self) -> Dict[str, Any]:
        """Get cleanup configuration"""
        return self.config.get("cleanup", {})
    
    def get_compression_config(self) -> Dict[str, Any]:
        """Get compression configuration"""
        return self.config.get("compression", {})
    
    def get_reflection_config(self) -> Dict[str, Any]:
        """Get reflection configuration"""
        return self.config.get("reflection", {})
    
    def get_importance_scoring_config(self) -> Dict[str, Any]:
        """Get importance scoring configuration"""
        return self.config.get("importance_scoring", {})
    
    def get_storage_config(self) -> Dict[str, Any]:
        """Get storage configuration"""
        return self.config.get("storage", {})

# Global configuration instance
memory_config = MemoryConfig()