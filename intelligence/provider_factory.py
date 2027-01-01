from __future__ import annotations

from .models import ProviderProtocol
from .providers.exa_web import ExaWebResearchProvider
from .providers.openai_compatible import OpenAICompatibleProvider
from .providers.openai_responses_web import OpenAIResponsesWebResearchProvider
from .providers.tavily_web import TavilyWebResearchProvider


_PROVIDER_CLASSES = {
    ProviderProtocol.OPENAI_COMPATIBLE: OpenAICompatibleProvider,
    ProviderProtocol.OPENAI_RESPONSES_WEB: OpenAIResponsesWebResearchProvider,
    ProviderProtocol.TAVILY_SEARCH: TavilyWebResearchProvider,
    ProviderProtocol.EXA_SEARCH: ExaWebResearchProvider,
}
_MODEL_PROTOCOLS = frozenset({ProviderProtocol.OPENAI_COMPATIBLE, ProviderProtocol.OPENAI_RESPONSES_WEB})


def configured_provider_capabilities(protocol):
    """Read only the capabilities of the existing configured adapter class."""
    provider = _PROVIDER_CLASSES.get(protocol)
    return provider.capabilities if provider else frozenset()


def configured_provider_requires_model(protocol):
    return protocol in _MODEL_PROTOCOLS


def build_configured_provider(*, connection, secret: str, model: str = ""):
    provider = _PROVIDER_CLASSES.get(connection.protocol)
    if provider is None:
        return None
    common = {
        "key": str(connection.pk),
        "base_url": connection.base_url,
        "api_key": secret,
        "timeout_seconds": connection.timeout_seconds,
    }
    if configured_provider_requires_model(connection.protocol):
        common["model"] = model
    return provider(**common)
