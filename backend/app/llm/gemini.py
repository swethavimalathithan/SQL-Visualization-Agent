"""
Google Gemini API client for LLM interactions.
"""

import json
from typing import Optional, Type, TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel

from app.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

T = TypeVar("T", bound=BaseModel)


class GeminiClient:
    """
    Async wrapper for Google Gemini API.

    Provides:
    - Text generation
    - Structured output generation (JSON mode)
    - Configurable temperature and token limits
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
    ):
        """
        Initialize Gemini client.

        Args:
            api_key: Gemini API key. If not provided, uses settings.
            model: Model name. If not provided, uses settings.
        """
        settings = get_settings()
        self._api_key = api_key or settings.gemini_api_key.get_secret_value()
        self._model = model or settings.gemini_model

        if not self._api_key:
            raise ValueError("Gemini API key is required")

        self._client = genai.Client(api_key=self._api_key)
        logger.info(f"Initialized Gemini client with model: {self._model}")

    async def generate(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> str:
        """
        Generate text completion.

        Args:
            prompt: The prompt to send
            system_instruction: Optional system instruction
            temperature: Sampling temperature (0.0-1.0)
            max_tokens: Maximum tokens in response

        Returns:
            Generated text
        """
        logger.debug(f"Generating text with temperature={temperature}")

        try:
            response = await self._client.aio.models.generate_content(
                model=self._model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=temperature,
                    max_output_tokens=max_tokens,
                ),
            )
            return response.text or ""
        except Exception as e:
            logger.error(f"Gemini generation failed: {e}")
            raise

    async def generate_structured(
        self,
        prompt: str,
        response_model: Type[T],
        system_instruction: Optional[str] = None,
        temperature: float = 0.3,
        max_tokens: int = 4096,
    ) -> T:
        """
        Generate structured output matching a Pydantic model.

        Args:
            prompt: The prompt to send
            response_model: Pydantic model class for response
            system_instruction: Optional system instruction
            temperature: Sampling temperature (lower for structured)
            max_tokens: Maximum tokens in response

        Returns:
            Instance of response_model

        Raises:
            ValueError: If response cannot be parsed
        """
        logger.debug(f"Generating structured output for {response_model.__name__}")

        # Build schema from Pydantic model
        schema = response_model.model_json_schema()

        # Enhanced system instruction for JSON output
        json_instruction = (
            f"{system_instruction or ''}\n\n"
            "You must respond with valid JSON that matches the required schema. "
            "Do not include any text outside the JSON object."
        ).strip()

        try:
            response = await self._client.aio.models.generate_content(
                model=self._model,
                contents=f"{prompt}\n\nRespond with JSON matching this schema:\n{json.dumps(schema, indent=2)}",
                config=types.GenerateContentConfig(
                    system_instruction=json_instruction,
                    temperature=temperature,
                    max_output_tokens=max_tokens,
                    response_mime_type="application/json",
                ),
            )

            # Parse response as JSON
            response_text = response.text or "{}"

            # Clean up response if it has markdown code blocks
            if response_text.startswith("```"):
                lines = response_text.split("\n")
                # Remove first and last lines if they're code block markers
                if lines[0].startswith("```"):
                    lines = lines[1:]
                if lines and lines[-1].strip() == "```":
                    lines = lines[:-1]
                response_text = "\n".join(lines)

            # Parse and validate
            data = json.loads(response_text)
            return response_model.model_validate(data)

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {e}")
            raise ValueError(f"Invalid JSON response from LLM: {e}")
        except Exception as e:
            logger.error(f"Structured generation failed: {e}")
            raise

    async def generate_with_retry(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        max_retries: int = 3,
    ) -> str:
        """
        Generate text with automatic retry on failure.

        Args:
            prompt: The prompt to send
            system_instruction: Optional system instruction
            temperature: Sampling temperature
            max_tokens: Maximum tokens in response
            max_retries: Maximum retry attempts

        Returns:
            Generated text
        """
        last_error = None
        for attempt in range(max_retries):
            try:
                return await self.generate(
                    prompt=prompt,
                    system_instruction=system_instruction,
                    temperature=temperature,
                    max_tokens=max_tokens,
                )
            except Exception as e:
                last_error = e
                logger.warning(f"Generation attempt {attempt + 1} failed: {e}")
                if attempt < max_retries - 1:
                    # Exponential backoff could be added here
                    pass

        raise last_error or Exception("Generation failed after retries")


# Singleton instance
_gemini_client: Optional[GeminiClient] = None


def get_gemini_client() -> GeminiClient:
    """Get the singleton Gemini client."""
    global _gemini_client
    if _gemini_client is None:
        _gemini_client = GeminiClient()
    return _gemini_client
