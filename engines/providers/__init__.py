"""Provider implementations wrapping CLI platforms and external Model APIs."""

from engines.providers.antigravity import AntigravityEngineAdapter
from engines.providers.gemini import GoogleGeminiAdapter
from engines.providers.http_adapters import (
    AnthropicMessagesAdapter,
    DiscoveredModel,
    ModelDiscoveryResult,
    OpenAICompatibleAdapter,
    build_default_http_adapters,
    discover_provider_models,
)

__all__ = [
    "AnthropicMessagesAdapter",
    "AntigravityEngineAdapter",
    "DiscoveredModel",
    "GoogleGeminiAdapter",
    "ModelDiscoveryResult",
    "OpenAICompatibleAdapter",
    "build_default_http_adapters",
    "discover_provider_models",
]
