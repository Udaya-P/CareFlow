"""The Adapter pattern: the agent's interface to a language model.

The agent knows only LLMAdapter. OllamaAdapter translates its two operations
into Ollama requests, and Ollama's answers and failures back into the types
below. See docs/design-patterns.md.
"""

import ipaddress
from abc import ABC, abstractmethod
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx
import ollama
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from pydantic import BaseModel, ValidationError

# Enough for the longest record allowed, its instructions and the answer.
CONTEXT_TOKENS = 8192
CHOICE_TOKENS = 100
# Frees several gigabytes of memory soon after the last request.
KEEP_ALIVE = "2m"
# The second name is how a Docker container reaches its own host.
LOCAL_HOSTS = {"localhost", "host.docker.internal"}


class LLMError(Exception):
    """Base class. Messages never contain prompts or answers."""


class LLMUnavailable(LLMError):
    """The server could not be reached."""


class LLMTimeout(LLMError):
    """The answer took too long."""


class LLMModelMissing(LLMError):
    """The server does not have the configured model."""


class LLMInvalidResponse(LLMError):
    """The answer does not have the requested structure."""


@dataclass(frozen=True)
class Tool:
    """Something the model may choose. It takes no arguments."""

    name: str
    description: str


class LLMAdapter(ABC):
    model_name: str

    @abstractmethod
    def generate_structured(
        self,
        system: str,
        prompt: str,
        schema: type[BaseModel],
        *,
        timeout: float,
        max_tokens: int,
    ) -> BaseModel:
        """Return an answer that is a valid instance of `schema`.

        Longer answers than `max_tokens` are refused, because a model can
        repeat itself without end.
        """

    @abstractmethod
    def choose_tool(
        self, system: str, prompt: str, tools: list[Tool], *, timeout: float
    ) -> str:
        """Return the name of one of `tools`."""


class OllamaAdapter(LLMAdapter):
    def __init__(self, base_url, model_name):
        _check_is_local(base_url, model_name)
        self.base_url = base_url
        self.model_name = model_name

    def generate_structured(self, system, prompt, schema, *, timeout, max_tokens):
        message = self._chat(
            system,
            prompt,
            timeout,
            max_tokens,
            # Ollama allows only tokens that fit the schema.
            format=schema.model_json_schema(),
        )
        try:
            return schema.model_validate_json(message.content or "")
        except ValidationError:
            # The original error contains the answer, so it is not chained.
            raise LLMInvalidResponse("The answer does not fit the schema.") from None

    def choose_tool(self, system, prompt, tools, *, timeout):
        message = self._chat(
            system,
            prompt,
            timeout,
            CHOICE_TOKENS,
            tools=[
                {
                    "type": "function",
                    "function": {
                        "name": tool.name,
                        "description": tool.description,
                        "parameters": {"type": "object", "properties": {}},
                    },
                }
                for tool in tools
            ],
        )
        chosen = [call.function.name for call in message.tool_calls or []]
        if len(chosen) != 1 or chosen[0] not in {tool.name for tool in tools}:
            raise LLMInvalidResponse("The answer is not one of the tools.")
        return chosen[0]

    def _chat(self, system, prompt, timeout, max_tokens, **request):
        try:
            # Proxies and redirects must not send a local request elsewhere.
            with ollama.Client(
                host=self.base_url,
                timeout=timeout,
                trust_env=False,
                follow_redirects=False,
            ) as client:
                response = client.chat(
                    model=self.model_name,
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": prompt},
                    ],
                    options={
                        "temperature": 0,
                        "num_ctx": CONTEXT_TOKENS,
                        "num_predict": max_tokens,
                    },
                    keep_alive=KEEP_ALIVE,
                    **request,
                )
        except httpx.TimeoutException:
            raise LLMTimeout("Ollama did not answer in time.") from None
        except (ConnectionError, httpx.TransportError):
            raise LLMUnavailable("Ollama could not be reached.") from None
        except ollama.ResponseError as error:
            if error.status_code == 404:
                raise LLMModelMissing("Ollama does not have the model.") from None
            raise LLMUnavailable(f"Ollama answered {error.status_code}.") from None
        except (ValueError, ollama.RequestError):
            raise LLMInvalidResponse("Ollama's answer was unreadable.") from None
        if response.done_reason == "length":
            raise LLMInvalidResponse("The answer was cut short.")
        return response.message


def _check_is_local(base_url, model_name):
    """Clinical data must not leave this computer."""
    host = urlsplit(base_url).hostname or ""
    try:
        is_local = ipaddress.ip_address(host).is_loopback
    except ValueError:
        is_local = host in LOCAL_HOSTS
    if not is_local:
        raise ImproperlyConfigured("OLLAMA_BASE_URL must be a local address.")
    # Ollama runs these on its own servers, even through a local address.
    if model_name.endswith(("-cloud", ":cloud")):
        raise ImproperlyConfigured("OLLAMA_MODEL must run locally.")


def get_adapter():
    return OllamaAdapter(settings.OLLAMA_BASE_URL, settings.OLLAMA_MODEL)
