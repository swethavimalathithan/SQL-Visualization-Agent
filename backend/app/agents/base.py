"""
Base agent class with standard execution wrapper.
All agents inherit from this class.
"""

import time
from abc import ABC, abstractmethod
from typing import Generic, Type, TypeVar

from pydantic import BaseModel

from app.contracts.common import AgentError, AgentResult, AgentStatus
from app.core.logging import get_logger

TInput = TypeVar("TInput", bound=BaseModel)
TOutput = TypeVar("TOutput", bound=BaseModel)

logger = get_logger(__name__)


class BaseAgent(ABC, Generic[TInput, TOutput]):
    """
    Abstract base class for all agents.

    Provides:
    - Standard execution wrapper with timing
    - Consistent error handling
    - Logging integration
    - Input/output type validation
    """

    def __init__(self, name: str):
        """
        Initialize the agent.

        Args:
            name: Human-readable agent name for logging
        """
        self.name = name
        self._logger = get_logger(f"agent.{name}")

    @property
    @abstractmethod
    def input_schema(self) -> Type[TInput]:
        """Return the Pydantic model for input validation."""
        pass

    @property
    @abstractmethod
    def output_schema(self) -> Type[TOutput]:
        """Return the Pydantic model for output validation."""
        pass

    @abstractmethod
    async def _execute(self, input_data: TInput) -> TOutput:
        """
        Core execution logic - implemented by each agent.

        Args:
            input_data: Validated input data

        Returns:
            Agent-specific output

        Raises:
            Exception: Any execution errors
        """
        pass

    async def run(self, input_data: TInput) -> AgentResult[TOutput]:
        """
        Standard execution wrapper with timing and error handling.

        Args:
            input_data: Input data (will be validated)

        Returns:
            AgentResult wrapping the output or error
        """
        start_time = time.perf_counter()
        self._logger.info(f"Starting execution")

        try:
            # Validate input matches expected schema
            if not isinstance(input_data, self.input_schema):
                raise TypeError(
                    f"Expected input of type {self.input_schema.__name__}, "
                    f"got {type(input_data).__name__}"
                )

            # Execute core logic
            result = await self._execute(input_data)

            # Validate output matches expected schema
            if not isinstance(result, self.output_schema):
                raise TypeError(
                    f"Expected output of type {self.output_schema.__name__}, "
                    f"got {type(result).__name__}"
                )

            execution_time = (time.perf_counter() - start_time) * 1000
            self._logger.info(f"Completed successfully in {execution_time:.2f}ms")

            return AgentResult(
                status=AgentStatus.SUCCESS,
                data=result,
                execution_time_ms=execution_time,
                agent_name=self.name,
            )

        except Exception as e:
            execution_time = (time.perf_counter() - start_time) * 1000
            self._logger.error(f"Failed after {execution_time:.2f}ms: {e}")

            return AgentResult(
                status=AgentStatus.FAILURE,
                error=AgentError(
                    code=self._get_error_code(e),
                    message=str(e),
                    details={
                        "agent": self.name,
                        "exception_type": type(e).__name__,
                    },
                ),
                execution_time_ms=execution_time,
                agent_name=self.name,
            )

    def _get_error_code(self, exception: Exception) -> str:
        """
        Map exception types to error codes.

        Args:
            exception: The raised exception

        Returns:
            Error code string
        """
        error_map = {
            "TypeError": "INVALID_TYPE",
            "ValueError": "INVALID_VALUE",
            "KeyError": "MISSING_KEY",
            "AttributeError": "MISSING_ATTRIBUTE",
            "ConnectionError": "CONNECTION_ERROR",
            "TimeoutError": "TIMEOUT_ERROR",
        }
        return error_map.get(type(exception).__name__, "AGENT_ERROR")


class LLMAgent(BaseAgent[TInput, TOutput]):
    """
    Base class for agents that use LLM for processing.
    Provides LLM client integration.
    """

    def __init__(self, name: str, llm_client):
        """
        Initialize LLM agent.

        Args:
            name: Agent name
            llm_client: GeminiClient instance
        """
        super().__init__(name)
        self.llm = llm_client

    async def _generate_structured(
        self,
        prompt: str,
        response_model: Type[BaseModel],
        system_instruction: str | None = None,
        temperature: float = 0.3,
    ) -> BaseModel:
        """
        Generate structured output from LLM.

        Args:
            prompt: The prompt to send
            response_model: Pydantic model for response
            system_instruction: Optional system instruction
            temperature: LLM temperature

        Returns:
            Parsed Pydantic model instance
        """
        return await self.llm.generate_structured(
            prompt=prompt,
            response_model=response_model,
            system_instruction=system_instruction,
            temperature=temperature,
        )

    async def _generate_text(
        self,
        prompt: str,
        system_instruction: str | None = None,
        temperature: float = 0.7,
    ) -> str:
        """
        Generate text from LLM.

        Args:
            prompt: The prompt to send
            system_instruction: Optional system instruction
            temperature: LLM temperature

        Returns:
            Generated text
        """
        return await self.llm.generate(
            prompt=prompt,
            system_instruction=system_instruction,
            temperature=temperature,
        )
