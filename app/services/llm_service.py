import json
import logging
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


class LLMService:
    """Generic LLM service for text generation."""
    
    def __init__(self):
        self.groq_api_key = settings.groq_api_key
        self.api_url = "https://api.groq.com/openai/v1/chat/completions"
    
    def generate(self, prompt: str, temperature: float = 0.1) -> str:
        """Generate text using Groq LLM."""
        if not self.groq_api_key:
            logger.warning("Groq API key not configured")
            return ""
        
        try:
            with httpx.Client(timeout=60.0) as client:
                response = client.post(
                    self.api_url,
                    headers={
                        "Authorization": f"Bearer {self.groq_api_key}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": "openai/gpt-oss-120b",
                        "messages": [
                            {
                                "role": "system",
                                "content": "You are an expert assistant. Follow instructions precisely and return valid JSON when requested."
                            },
                            {
                                "role": "user",
                                "content": prompt
                            }
                        ],
                        "temperature": temperature,
                        "response_format": {"type": "json_object"}
                    }
                )
                
                if response.status_code != 200:
                    logger.error(f"Groq API error: {response.status_code} - {response.text}")
                    return ""
                
                result = response.json()
                content = result["choices"][0]["message"]["content"]
                
                logger.info("LLM generation successful")
                return content
                
        except Exception as e:
            logger.error(f"LLM generation failed: {e}", exc_info=True)
            return ""
