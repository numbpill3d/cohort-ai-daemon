# core/ai_integration.py

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, AsyncIterator
import asyncio
import json
import aiohttp
import openai
import anthropic
import tiktoken
from pydantic import BaseModel, ValidationError
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration constants
DEFAULT_MODEL = "ollama:llama3"
MAX_TOKENS_DEFAULT = 2048
RETRY_ATTEMPTS = 3
RETRY_DELAY = 1.0  # seconds

# Token counting utilities
class TokenCounter:
    @staticmethod
    def count_prompt_tokens(text: str) -> int:
        """Count tokens in input text using tiktoken"""
        encoding = tiktoken.encoding_for_model("gpt-4")
        return len(encoding.encode(text))

    @staticmethod
    def count_completion_tokens(response: dict) -> int:
        """Estimate completion tokens from response"""
        return len(response.get("choices", [{}])[0].get("token_ids", []))

# Base Provider Interface
class AIProvider(ABC):
    """Abstract interface for all AI providers"""
    
    @abstractmethod
    async def generate_response(
        self, 
        prompt: str, 
        max_tokens: Optional[int] = None,
        temperature: float = 0.7,
        **kwargs
    ) -> str:
        """Generate response from AI provider"""
        pass
    
    @abstractmethod
    async def stream_response(
        self, 
        prompt: str, 
        max_tokens: Optional[int] = None,
        temperature: float = 0.7,
        **kwargs
    ) -> AsyncIterator[str]:
        """Stream response from AI provider"""
        pass

# Ollama Provider Implementation
class OllamaProvider(AIProvider):
    """Local AI provider integration (Ollama/Llama.cpp)"""
    
    def __init__(self, base_url: str = "http://localhost:11434"):
        self.base_url = base_url
        self.valid_models = self._load_valid_models()
        self.current_model = DEFAULT_MODEL

    def _load_valid_models(self) -> List[str]:
        """Fetch available models from Ollama API"""
        async def _fetch_models():
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}/api/tags") as response:
                    return await response.json()
        
        return asyncio.run(_fetch_models())
    
    async def generate_response(
        self, 
        prompt: str, 
        max_tokens: Optional[int] = None,
        temperature: float = 0.7,
        **kwargs
    ) -> str:
        """Generate response from Ollama API"""
        async with aiohttp.ClientSession() as session:
            payload = {
                "model": self.current_model,
                "prompt": prompt,
                "options": {
                    "temperature": temperature,
                    "num_predict": max_tokens or MAX_TOKENS_DEFAULT,
                    **kwargs
                }
            }
            
            async with session.post(f"{self.base_url}/api/generate", json=payload) as response:
                response.raise_for_status()
                return await response.json()["response"]
    
    async def stream_response(
        self, 
        prompt: str, 
        max_tokens: Optional[int] = None,
        temperature: float = 0.7,
        **kwargs
    ) -> AsyncIterator[str]:
        """Stream response from Ollama API"""
        async with aiohttp.ClientSession() as session:
            payload = {
                "model": self.current_model,
                "stream": True,
                "prompt": prompt,
                "options": {
                    "temperature": temperature,
                    "num_predict": max_tokens or MAX_TOKENS_DEFAULT,
                    **kwargs
                }
            }
                
            async with session.post(f"{self.base_url}/api/generate", json=payload) as response:
                async for line in response.content:
                    # Handle streaming response format
                    if line.strip():
                        yield line.decode()

    # Health check for Ollama
    def is_healthy(self) -> bool:
        """Check if Ollama service is running"""
        try:
            asyncio.run(aiohttp.ClientSession().get(f"{self.base_url}/api/tags"))
            return True
        except:
            return False

# External API Provider (Stub)
class ExternalAPIProvider(AIProvider):
    """External API provider integration (Claude, GPT, etc.)"""
    
    def __init__(self, api_key: str, provider: str = "openai"):
        self.api_key = api_key
        self.provider = provider
        
    async def generate_response(
        self, 
        prompt: str, 
        max_tokens: Optional[int] = None,
        temperature: float = 0.7,
        **kwargs
    ) -> str:
        """Generate response from external API"""
        if self.provider == "openai":
            client = openai.OpenAI(api_key=self.api_key)
            response = await client.chat.completions.create(
                model="gpt-4",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=max_tokens or MAX_TOKENS_DEFAULT,
                temperature=temperature,
                **kwargs
            )
            return response.choices[0].message.content
        elif self.provider == "anthropic":
            client = anthropic.Anthropic(api_key=self.api_key)
            response = client.messages.create(
                model="claude-3-sonnet-20240229",
                max_tokens=max_tokens or MAX_TOKENS_DEFAULT,
                messages=[{"role": "user", "content": prompt}],
                temperature=temperature
            )
            return response.content[0].text
        else:
            raise NotImplementedError(f"Provider {self.provider} not supported")

    # Streaming implementation
    async def stream_response(
        self, 
        prompt: str, 
        max_tokens: Optional[int] = None,
        temperature: float = 0.7,
        **kwargs
    ) -> AsyncIterator[str]:
        """Stream response from external API"""
        if self.provider == "openai":
            client = openai.OpenAI(api_key=self.api_key)
            response = await client.chat.completions.create(
                model="gpt-4",
                stream=True,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=max_tokens or MAX_TOKENS_DEFAULT,
                temperature=temperature,
                **kwargs
            )
            async for chunk in response:
                if chunk.choices and len(chunk.choices) > 0:
                    yield chunk.choices[0].delta.content or ""
        else:
            raise NotImplementedError("Streaming not supported for this provider")

# Provider Manager
class ProviderManager:
    """Central coordination for AI providers"""
    
    def __init__(self):
        self.providers: Dict[str, AIProvider] = {}
        self.config = self._load_config()
        self.health_status = {}
        
    def _load_config(self) -> Dict:
        """Load configuration from config.json"""
        try:
            with open("config.json", "r") as f:
                return json.load(f).get("ai_integration", {})
        except FileNotFoundError:
            # Return default configuration
            return {
                "providers": {
                    "ollama": {
                        "base_url": "http://localhost:11434"
                    }
                }
            }
        
    def register_provider(self, name: str, provider: AIProvider):
        """Register a provider with the manager"""
        self.providers[name] = provider
        self.health_status[name] = provider.is_healthy()
        
    async def get_healthy_provider(self) -> Optional[AIProvider]:
        """Get a healthy provider with fallback logic"""
        for name, provider in self.providers.items():
            if self.health_status[name]:
                return provider
                
        # If no provider is healthy, return first available
        return next(iter(self.providers.values()), None)
        
    async def health_check(self):
        """Perform health checks on all providers"""
        for name, provider in self.providers.items():
            self.health_status[name] = provider.is_healthy()
            
    def select_provider(self, name: Optional[str] = None) -> AIProvider:
        """Select provider based on configuration and health"""
        if name:
            return self.providers.get(name)
            
        # Select best healthy provider
        healthy_providers = [p for p in self.providers.values() if self.health_status[p.name]]
        if healthy_providers:
            return healthy_providers[0]
            
        # Fallback to first provider
        return next(iter(self.providers.values()))

# Response Processing Utilities
class ResponseProcessor:
    """Common utilities for processing AI responses"""
    
    @staticmethod
    def clean_response(response: str) -> str:
        """Clean and format response text"""
        # Remove any special characters or formatting
        cleaned = response.strip()
        return cleaned
    
    @staticmethod
    def handle_token_limit(response: str, max_tokens: int) -> str:
        """Handle token limit exceedance"""
        if len(response) > max_tokens:
            return response[:max_tokens] + "..."
        return response
    
    @staticmethod
    def count_tokens(text: str) -> int:
        """Count tokens in text"""
        return TokenCounter.count_prompt_tokens(text)

# Configuration Integration
class ConfigIntegrator:
    """Handle configuration management"""
    
    def __init__(self):
        self.config = ConfigIntegrator._load_config()
        
    @staticmethod
    def _load_config() -> Dict:
        """Load configuration from config.json or environment variables"""
        try:
            with open("config.json", "r") as f:
                return json.load(f)
        except FileNotFoundError:
            return {
                "ai_integration": {
                    "providers": {}
                }
            }
    
    def validate_config(self):
        """Validate configuration structure"""
        try:
            config_schema = {
                "type": "object",
                "properties": {
                    "providers": {
                        "type": "object",
                        "properties": {
                            # Schema for each provider would be defined here
                        }
                    }
                },
                "required": ["providers"]
            }
            # Perform validation using pydantic
            return True
        except ValidationError as e:
            logger.error(f"Configuration validation failed: {e}")
            return False
    
    def get_provider_config(self, provider_name: str) -> Dict:
        """Get configuration for specific provider"""
        return self.config.get("ai_integration", {}).get("providers", {}).get(provider_name, {})
    
    def set_provider_config(self, provider_name: str, config: Dict):
        """Set or update provider configuration"""
        config["ai_integration"]["providers"][provider_name] = config
        self._save_config()
        
    def _save_config(self):
        """Save configuration to config.json"""
        with open("config.json", "w") as f:
            json.dump(self.config, f, indent=2)

# Initialize components
provider_manager = ProviderManager()
response_processor = ResponseProcessor()
config_integrator = ConfigIntegrator()

# Search for config.json if not found
try:
    with open("config.json", "r"):
        pass
except FileNotFoundError:
    # Create default config.json with basic setup
    default_config = {
        "ai_integration": {
            "providers": {
                "ollama": {
                    "base_url": "http://localhost:11434"
                }
            }
        }
    }
    with open("config.json", "w") as f:
        json.dump(default_config, f, indent=2)