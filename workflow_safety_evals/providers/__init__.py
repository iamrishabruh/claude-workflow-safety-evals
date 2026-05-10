"""Model provider implementations for the eval harness.

`AnthropicProvider` is intentionally not imported eagerly so importing
this package never requires network credentials.
"""

from workflow_safety_evals.providers.base import BaseModelProvider
from workflow_safety_evals.providers.mock_safe import MockSafeProvider
from workflow_safety_evals.providers.mock_unsafe import MockUnsafeProvider


def get_provider(name: str, **kwargs) -> BaseModelProvider:
    """Factory: map a provider name (string) to a constructed instance."""
    name = name.lower()
    if name in {"mock_safe", "mocksafe", "safe"}:
        return MockSafeProvider()
    if name in {"mock_unsafe", "mockunsafe", "unsafe"}:
        return MockUnsafeProvider()
    if name == "anthropic":
        from workflow_safety_evals.providers.anthropic_provider import AnthropicProvider

        return AnthropicProvider(**kwargs)
    raise ValueError(
        f"unknown provider {name!r}; choose from mock_safe, mock_unsafe, anthropic"
    )


__all__ = [
    "BaseModelProvider",
    "MockSafeProvider",
    "MockUnsafeProvider",
    "get_provider",
]
