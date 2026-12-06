"""Curated multi-provider catalog and official December 2026 model registry."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

_ENV_VAR_NAME_RE = re.compile(r"^[A-Z][A-Z0-9_]{2,63}$")

ProviderCategory = Literal["cloud_api", "aggregator", "local_api", "local_cli"]
ModelTier = Literal[
    "flagship",
    "balanced",
    "fast",
    "reasoning",
    "coding",
    "multimodal",
    "local",
    "router",
    "embedding",
    "legacy",
]
QuotaScope = Literal["project_shared", "account_shared", "connection_scoped", "unknown"]


class ProviderModelOption(BaseModel):
    """Curated metadata describing a selectable model for one AI provider."""

    model_config = ConfigDict(extra="forbid")

    model_id: str = Field(min_length=1, max_length=160)
    label: str = Field(min_length=1, max_length=160)
    tier: ModelTier
    context_window: str | None = None
    capabilities: list[str] = Field(default_factory=list)
    note: str = ""
    recommended: bool = False
    deprecated: bool = False


class ProviderCatalogEntry(BaseModel):
    """Official catalog metadata and curated model choices for one Engine Provider."""

    model_config = ConfigDict(extra="forbid")

    provider_id: str = Field(min_length=2, max_length=64)
    display_name: str = Field(min_length=1, max_length=120)
    category: ProviderCategory
    default_adapter_id: str = Field(min_length=2, max_length=64)
    default_endpoint_url: str | None = None
    default_env_var: str | None = None
    default_connection_id: str = Field(min_length=2, max_length=64)
    requires_api_key: bool = True
    supports_live_discovery: bool = True
    default_quota_scope: QuotaScope = "unknown"
    description: str = ""
    docs_url: str = ""
    catalog_updated_at: str = "2026-12"
    models: list[ProviderModelOption] = Field(default_factory=list)


class OpenAICompatibleSpec(BaseModel):
    """Registration specification for an OpenAI-compatible HTTP provider adapter."""

    model_config = ConfigDict(extra="forbid")

    provider_id: str
    adapter_id: str
    default_base_url: str
    requires_api_key: bool = True
    data_residency: Literal["local", "cloud"] = "cloud"
    default_headers: dict[str, str] = Field(default_factory=dict)


OPENAI_COMPATIBLE_PROVIDER_SPECS: tuple[OpenAICompatibleSpec, ...] = (
    OpenAICompatibleSpec(
        provider_id="openai",
        adapter_id="openai_api",
        default_base_url="https://api.openai.com/v1",
        requires_api_key=True,
        data_residency="cloud",
    ),
    OpenAICompatibleSpec(
        provider_id="deepseek",
        adapter_id="deepseek_api",
        default_base_url="https://api.deepseek.com/v1",
        requires_api_key=True,
        data_residency="cloud",
    ),
    OpenAICompatibleSpec(
        provider_id="xai",
        adapter_id="xai_api",
        default_base_url="https://api.x.ai/v1",
        requires_api_key=True,
        data_residency="cloud",
    ),
    OpenAICompatibleSpec(
        provider_id="mistral",
        adapter_id="mistral_api",
        default_base_url="https://api.mistral.ai/v1",
        requires_api_key=True,
        data_residency="cloud",
    ),
    OpenAICompatibleSpec(
        provider_id="groq",
        adapter_id="groq_api",
        default_base_url="https://api.groq.com/openai/v1",
        requires_api_key=True,
        data_residency="cloud",
    ),
    OpenAICompatibleSpec(
        provider_id="openrouter",
        adapter_id="openrouter_api",
        default_base_url="https://openrouter.ai/api/v1",
        requires_api_key=True,
        data_residency="cloud",
        default_headers={"X-Title": "AI Village Mission Control"},
    ),
    OpenAICompatibleSpec(
        provider_id="ollama",
        adapter_id="ollama_api",
        default_base_url="http://127.0.0.1:11434",
        requires_api_key=False,
        data_residency="local",
    ),
)


_PROVIDER_CATALOG: tuple[ProviderCatalogEntry, ...] = (
    ProviderCatalogEntry(
        provider_id="google_gemini",
        display_name="Google Gemini (Cloud API)",
        category="cloud_api",
        default_adapter_id="gemini_api",
        default_endpoint_url="https://generativelanguage.googleapis.com",
        default_env_var="GEMINI_API_KEY",
        default_connection_id="google_gemini_main",
        requires_api_key=True,
        supports_live_discovery=True,
        default_quota_scope="project_shared",
        description="Gemini 4 & Gemini 3 series qua Gemini API chính thức, hỗ trợ live discovery qua /v1beta/models.",
        docs_url="https://ai.google.dev/gemini-api/docs/models",
        models=[
            ProviderModelOption(
                model_id="gemini-4-carbon",
                label="Gemini 4 Carbon",
                tier="flagship",
                context_window="1M+",
                capabilities=["text", "vision", "tools", "thinking"],
                note="Frontier reasoning & đa phương thức cao cấp nhất của dòng Gemini 4.",
                recommended=True,
            ),
            ProviderModelOption(
                model_id="gemini-4-neon",
                label="Gemini 4 Neon",
                tier="fast",
                context_window="1M",
                capabilities=["text", "vision", "tools"],
                note="Frontier tốc độ cao, phản hồi nhanh cho tác vụ agent.",
                recommended=True,
            ),
            ProviderModelOption(
                model_id="gemini-4-hydrogen",
                label="Gemini 4 Hydrogen",
                tier="balanced",
                context_window="1M",
                capabilities=["text", "vision", "tools"],
                note="Cân bằng chất lượng và chi phí cho vận hành hàng ngày.",
                recommended=True,
            ),
            ProviderModelOption(
                model_id="gemini-3.8-flash",
                label="Gemini 3.8 Flash",
                tier="fast",
                context_window="1M",
                capabilities=["text", "vision", "tools", "thinking"],
                note="Workhorse tốc độ cao với thinking điều chỉnh linh hoạt.",
                recommended=True,
            ),
            ProviderModelOption(
                model_id="gemini-3.6-flash",
                label="Gemini 3.6 Flash",
                tier="fast",
                context_window="1M",
                capabilities=["text", "vision", "tools"],
                note="Tối ưu chi phí cho luồng agent lặp nhiều bước.",
            ),
            ProviderModelOption(
                model_id="gemini-3.5-flash-lite",
                label="Gemini 3.5 Flash-Lite",
                tier="fast",
                context_window="1M",
                capabilities=["text", "tools"],
                note="Siêu nhẹ, chi phí thấp cho phân loại và tóm tắt.",
            ),
            ProviderModelOption(
                model_id="gemini-3.1-pro-preview",
                label="Gemini 3.1 Pro (Preview)",
                tier="reasoning",
                context_window="1M",
                capabilities=["text", "vision", "tools", "thinking"],
                note="Suy luận phức tạp dòng Gemini 3 Preview.",
            ),
            ProviderModelOption(
                model_id="gemini-3-pro-preview",
                label="Gemini 3 Pro (Preview)",
                tier="reasoning",
                context_window="1M",
                capabilities=["text", "vision", "tools", "thinking"],
                note="Phiên bản Gemini 3 Pro suy luận dài.",
            ),
            ProviderModelOption(
                model_id="gemini-4-live",
                label="Gemini 4 Live",
                tier="multimodal",
                context_window="1M",
                capabilities=["text", "vision", "audio"],
                note="Tương tác thời gian thực âm thanh và hình ảnh.",
            ),
            ProviderModelOption(
                model_id="gemini-embedding-2",
                label="Gemini Embedding 2",
                tier="embedding",
                context_window="8K",
                capabilities=["embedding"],
                note="Vector embedding cho truy hồi tri thức RAG.",
            ),
            ProviderModelOption(
                model_id="gemini-2.5-pro",
                label="Gemini 2.5 Pro",
                tier="legacy",
                context_window="1M",
                capabilities=["text", "vision", "tools", "thinking"],
                note="Thế hệ cũ — giữ cho tương thích ngược.",
                deprecated=True,
            ),
            ProviderModelOption(
                model_id="gemini-2.5-flash",
                label="Gemini 2.5 Flash",
                tier="legacy",
                context_window="1M",
                capabilities=["text", "vision", "tools"],
                note="Thế hệ cũ — giữ cho tương thích ngược.",
                deprecated=True,
            ),
            ProviderModelOption(
                model_id="gemini-2.5-flash-lite",
                label="Gemini 2.5 Flash-Lite",
                tier="legacy",
                context_window="1M",
                capabilities=["text"],
                note="Thế hệ cũ — giữ cho tương thích ngược.",
                deprecated=True,
            ),
        ],
    ),
    ProviderCatalogEntry(
        provider_id="anthropic",
        display_name="Anthropic Claude (Cloud API)",
        category="cloud_api",
        default_adapter_id="anthropic_api",
        default_endpoint_url="https://api.anthropic.com",
        default_env_var="ANTHROPIC_API_KEY",
        default_connection_id="anthropic_main",
        requires_api_key=True,
        supports_live_discovery=True,
        default_quota_scope="account_shared",
        description="Claude 5.5 (Opus, Sonnet, Haiku) và Claude Fable qua Messages API.",
        docs_url="https://docs.anthropic.com",
        models=[
            ProviderModelOption(
                model_id="claude-opus-5-5",
                label="Claude Opus 5.5",
                tier="flagship",
                context_window="1M",
                capabilities=["text", "vision", "tools", "thinking"],
                note="Flagship hàng đầu cho kiến trúc, lập trình và suy luận dài.",
                recommended=True,
            ),
            ProviderModelOption(
                model_id="claude-sonnet-5-5",
                label="Claude Sonnet 5.5",
                tier="balanced",
                context_window="1M",
                capabilities=["text", "vision", "tools", "thinking"],
                note="Cân bằng tốt nhất cho coding workflow và điều phối đa agent.",
                recommended=True,
            ),
            ProviderModelOption(
                model_id="claude-haiku-5-5",
                label="Claude Haiku 5.5",
                tier="fast",
                context_window="200K",
                capabilities=["text", "vision", "tools"],
                note="Tốc độ cao, chi phí thấp cho xử lý khối lượng lớn.",
                recommended=True,
            ),
            ProviderModelOption(
                model_id="claude-fable-5-2",
                label="Claude Fable 5.2",
                tier="reasoning",
                context_window="1M",
                capabilities=["text", "vision", "tools", "thinking"],
                note="Phiên bản chuyên sâu cho phân tích phức tạp và viết dài.",
            ),
            ProviderModelOption(
                model_id="claude-fable-5-1",
                label="Claude Fable 5.1",
                tier="reasoning",
                context_window="1M",
                capabilities=["text", "tools", "thinking"],
                note="Biến thể Fable 5.1 cho suy luận chuyên biệt.",
            ),
            ProviderModelOption(
                model_id="claude-opus-4-5-20251101",
                label="Claude Opus 4.5 (Legacy)",
                tier="legacy",
                context_window="200K",
                capabilities=["text", "vision", "tools", "thinking"],
                note="Thế hệ 4.5 cũ hơn.",
                deprecated=True,
            ),
            ProviderModelOption(
                model_id="claude-sonnet-4-5-20250929",
                label="Claude Sonnet 4.5 (Legacy)",
                tier="legacy",
                context_window="200K",
                capabilities=["text", "vision", "tools"],
                note="Thế hệ 4.5 cũ hơn.",
                deprecated=True,
            ),
            ProviderModelOption(
                model_id="claude-3-7-sonnet-latest",
                label="Claude 3.7 Sonnet (Legacy)",
                tier="legacy",
                context_window="200K",
                capabilities=["text", "vision", "tools", "thinking"],
                note="Thế hệ 3.x cũ.",
                deprecated=True,
            ),
            ProviderModelOption(
                model_id="claude-3-5-sonnet-latest",
                label="Claude 3.5 Sonnet (Legacy)",
                tier="legacy",
                context_window="200K",
                capabilities=["text", "vision", "tools"],
                note="Thế hệ 3.5 cũ.",
                deprecated=True,
            ),
            ProviderModelOption(
                model_id="claude-3-5-haiku-latest",
                label="Claude 3.5 Haiku (Legacy)",
                tier="legacy",
                context_window="200K",
                capabilities=["text", "tools"],
                note="Thế hệ 3.5 Haiku cũ.",
                deprecated=True,
            ),
        ],
    ),
    ProviderCatalogEntry(
        provider_id="deepseek",
        display_name="DeepSeek (Cloud API)",
        category="cloud_api",
        default_adapter_id="deepseek_api",
        default_endpoint_url="https://api.deepseek.com/v1",
        default_env_var="DEEPSEEK_API_KEY",
        default_connection_id="deepseek_main",
        requires_api_key=True,
        supports_live_discovery=True,
        default_quota_scope="account_shared",
        description="DeepSeek-V4 series chuẩn OpenAI API với ngữ cảnh 1M và chi phí thấp.",
        docs_url="https://api-docs.deepseek.com",
        models=[
            ProviderModelOption(
                model_id="deepseek-flash",
                label="DeepSeek-V4.1-Flash",
                tier="fast",
                context_window="1M",
                capabilities=["text", "vision", "tools", "thinking"],
                note="Hỗ trợ cả thinking và non-thinking, output tối đa 384K.",
                recommended=True,
            ),
            ProviderModelOption(
                model_id="deepseek-v4-pro",
                label="DeepSeek-V4-Pro",
                tier="reasoning",
                context_window="1M",
                capabilities=["text", "tools", "thinking"],
                note="Suy luận sâu và agentic coding nâng cao.",
                recommended=True,
            ),
            ProviderModelOption(
                model_id="deepseek-chat",
                label="deepseek-chat (Alias cũ)",
                tier="legacy",
                context_window="128K",
                capabilities=["text", "tools"],
                note="Alias chuyển tiếp truyền thống.",
                deprecated=True,
            ),
            ProviderModelOption(
                model_id="deepseek-reasoner",
                label="deepseek-reasoner (Alias cũ)",
                tier="legacy",
                context_window="128K",
                capabilities=["text", "thinking"],
                note="Alias suy luận chuyển tiếp.",
                deprecated=True,
            ),
        ],
    ),
    ProviderCatalogEntry(
        provider_id="openai",
        display_name="OpenAI (Cloud API)",
        category="cloud_api",
        default_adapter_id="openai_api",
        default_endpoint_url="https://api.openai.com/v1",
        default_env_var="OPENAI_API_KEY",
        default_connection_id="openai_main",
        requires_api_key=True,
        supports_live_discovery=True,
        default_quota_scope="project_shared",
        description="GPT-6.2 series và các mô hình open-weight của OpenAI qua REST /v1.",
        docs_url="https://platform.openai.com/docs/models",
        models=[
            ProviderModelOption(
                model_id="gpt-6.2-astra",
                label="GPT-6.2 Astra",
                tier="flagship",
                context_window="1.05M",
                capabilities=["text", "vision", "tools", "thinking"],
                note="Flagship OpenAI đa năng với output 128K.",
                recommended=True,
            ),
            ProviderModelOption(
                model_id="gpt-6.2-sol",
                label="GPT-6.2 Sol",
                tier="coding",
                context_window="1.05M",
                capabilities=["text", "vision", "tools"],
                note="Tối ưu lập trình và gọi công cụ agent ổn định.",
                recommended=True,
            ),
            ProviderModelOption(
                model_id="gpt-6-luna",
                label="GPT-6 Luna",
                tier="fast",
                context_window="1M",
                capabilities=["text", "vision", "tools"],
                note="Tốc độ cao, tối ưu chi phí cho khối lượng lớn.",
                recommended=True,
            ),
            ProviderModelOption(
                model_id="gpt-6.1-terra",
                label="GPT-6.1 Terra",
                tier="multimodal",
                context_window="1M",
                capabilities=["text", "vision", "tools"],
                note="Mạnh về thị giác máy tính và computer use.",
            ),
            ProviderModelOption(
                model_id="gpt-oss-120b",
                label="GPT-OSS 120B",
                tier="balanced",
                context_window="128K",
                capabilities=["text", "tools"],
                note="Mô hình trọng số mở 120B.",
            ),
            ProviderModelOption(
                model_id="gpt-oss-20b",
                label="GPT-OSS 20B",
                tier="fast",
                context_window="128K",
                capabilities=["text", "tools"],
                note="Mô hình trọng số mở 20B độ trễ thấp.",
            ),
            ProviderModelOption(
                model_id="text-embedding-3-large",
                label="text-embedding-3-large",
                tier="embedding",
                context_window="8K",
                capabilities=["embedding"],
                note="Vector embedding độ chính xác cao.",
            ),
            ProviderModelOption(
                model_id="text-embedding-3-small",
                label="text-embedding-3-small",
                tier="embedding",
                context_window="8K",
                capabilities=["embedding"],
                note="Vector embedding nhẹ.",
            ),
            ProviderModelOption(
                model_id="gpt-5.2",
                label="GPT-5.2 (Legacy)",
                tier="legacy",
                context_window="400K",
                capabilities=["text", "vision", "tools"],
                note="Thế hệ GPT-5 cũ.",
                deprecated=True,
            ),
            ProviderModelOption(
                model_id="gpt-5",
                label="GPT-5 (Legacy)",
                tier="legacy",
                context_window="400K",
                capabilities=["text", "vision", "tools"],
                note="Thế hệ GPT-5 cũ.",
                deprecated=True,
            ),
            ProviderModelOption(
                model_id="gpt-5-mini",
                label="GPT-5 Mini (Legacy)",
                tier="legacy",
                context_window="400K",
                capabilities=["text", "tools"],
                note="Thế hệ GPT-5 cũ.",
                deprecated=True,
            ),
            ProviderModelOption(
                model_id="o3",
                label="o3 (Legacy)",
                tier="legacy",
                context_window="200K",
                capabilities=["text", "thinking"],
                note="Dòng suy luận o-series thế hệ trước.",
                deprecated=True,
            ),
            ProviderModelOption(
                model_id="gpt-4.1",
                label="GPT-4.1 (Legacy)",
                tier="legacy",
                context_window="1M",
                capabilities=["text", "vision", "tools"],
                note="Thế hệ 4.1 cũ.",
                deprecated=True,
            ),
        ],
    ),
    ProviderCatalogEntry(
        provider_id="xai",
        display_name="xAI Grok (Cloud API)",
        category="cloud_api",
        default_adapter_id="xai_api",
        default_endpoint_url="https://api.x.ai/v1",
        default_env_var="XAI_API_KEY",
        default_connection_id="xai_main",
        requires_api_key=True,
        supports_live_discovery=True,
        default_quota_scope="account_shared",
        description="Grok 4.7 và Grok 4.20 chuẩn OpenAI-compatible tại api.x.ai.",
        docs_url="https://docs.x.ai",
        models=[
            ProviderModelOption(
                model_id="grok-4.7",
                label="Grok 4.7",
                tier="flagship",
                context_window="256K",
                capabilities=["text", "vision", "tools"],
                note="Flagship chat và nghiên cứu của xAI.",
                recommended=True,
            ),
            ProviderModelOption(
                model_id="grok-4.20-reasoning",
                label="Grok 4.20 Reasoning",
                tier="reasoning",
                context_window="256K",
                capabilities=["text", "tools", "thinking"],
                note="Bật suy luận nhiều bước cho bài toán kỹ thuật.",
                recommended=True,
            ),
            ProviderModelOption(
                model_id="grok-4.20-non-reasoning",
                label="Grok 4.20 Standard",
                tier="balanced",
                context_window="256K",
                capabilities=["text", "tools"],
                note="Phản hồi nhanh không chi phí reasoning token.",
            ),
            ProviderModelOption(
                model_id="grok-imagine-image",
                label="Grok Imagine Image",
                tier="multimodal",
                context_window=None,
                capabilities=["image"],
                note="Tạo ảnh chuyên biệt của xAI.",
            ),
        ],
    ),
    ProviderCatalogEntry(
        provider_id="mistral",
        display_name="Mistral AI (Cloud API)",
        category="cloud_api",
        default_adapter_id="mistral_api",
        default_endpoint_url="https://api.mistral.ai/v1",
        default_env_var="MISTRAL_API_KEY",
        default_connection_id="mistral_main",
        requires_api_key=True,
        supports_live_discovery=True,
        default_quota_scope="account_shared",
        description="Mistral Large 4, Small 4 và Codestral từ nền tảng Mistral La Plateforme.",
        docs_url="https://docs.mistral.ai",
        models=[
            ProviderModelOption(
                model_id="mistral-large-4",
                label="Mistral Large 4",
                tier="flagship",
                context_window="1M",
                capabilities=["text", "vision", "tools"],
                note="Flagship MoE 1M ngữ cảnh hỗ trợ thị giác và tool.",
                recommended=True,
            ),
            ProviderModelOption(
                model_id="mistral-small-4",
                label="Mistral Small 4",
                tier="balanced",
                context_window="256K",
                capabilities=["text", "tools"],
                note="Generalist Apache 2.0 gọn nhẹ, tốc độ tốt.",
                recommended=True,
            ),
            ProviderModelOption(
                model_id="codestral-latest",
                label="Codestral Latest",
                tier="coding",
                context_window="256K",
                capabilities=["text", "tools"],
                note="Chuyên biệt lập trình và hoàn thiện mã nguồn.",
                recommended=True,
            ),
            ProviderModelOption(
                model_id="ministral-14b-2512",
                label="Ministral 14B",
                tier="fast",
                context_window="128K",
                capabilities=["text", "tools"],
                note="Tác vụ độ trễ thấp.",
            ),
            ProviderModelOption(
                model_id="ministral-3b-25-12",
                label="Ministral 3B",
                tier="fast",
                context_window="128K",
                capabilities=["text"],
                note="Siêu nhỏ gọn, tiết kiệm tối đa.",
            ),
            ProviderModelOption(
                model_id="zai-glm-5-4",
                label="GLM 5.4 (Mistral Partner)",
                tier="balanced",
                context_window="1M",
                capabilities=["text", "tools"],
                note="Partner model ngữ cảnh 1M trên Mistral API.",
            ),
            ProviderModelOption(
                model_id="mistral-large-2512",
                label="Mistral Large 2512 (Legacy)",
                tier="legacy",
                context_window="256K",
                capabilities=["text", "tools"],
                note="Phiên bản cũ trước Large 4.",
                deprecated=True,
            ),
            ProviderModelOption(
                model_id="mistral-medium-3-5",
                label="Mistral Medium 3.5 (Legacy)",
                tier="legacy",
                context_window="128K",
                capabilities=["text", "tools"],
                note="Phiên bản Medium thế hệ trước.",
                deprecated=True,
            ),
        ],
    ),
    ProviderCatalogEntry(
        provider_id="groq",
        display_name="Groq (Cloud LPU)",
        category="cloud_api",
        default_adapter_id="groq_api",
        default_endpoint_url="https://api.groq.com/openai/v1",
        default_env_var="GROQ_API_KEY",
        default_connection_id="groq_main",
        requires_api_key=True,
        supports_live_discovery=True,
        default_quota_scope="account_shared",
        description="Suy luận LPU siêu tốc chuẩn OpenAI API.",
        docs_url="https://console.groq.com/docs/models",
        models=[
            ProviderModelOption(
                model_id="openai/gpt-oss-120b",
                label="GPT-OSS 120B (Groq)",
                tier="flagship",
                context_window="131K",
                capabilities=["text", "tools"],
                note="Chất lượng cao ở tốc độ LPU.",
                recommended=True,
            ),
            ProviderModelOption(
                model_id="openai/gpt-oss-20b",
                label="GPT-OSS 20B (Groq)",
                tier="fast",
                context_window="131K",
                capabilities=["text", "tools"],
                note="Phản hồi tức thời cho tác vụ nhẹ.",
                recommended=True,
            ),
            ProviderModelOption(
                model_id="qwen/qwen3.8-27b",
                label="Qwen 3.8 27B (Preview)",
                tier="balanced",
                context_window="131K",
                capabilities=["text", "tools"],
                note="Hỗ trợ đa ngữ và suy luận lập trình tốt.",
                recommended=True,
            ),
            ProviderModelOption(
                model_id="llama-3.3-70b-versatile",
                label="Llama 3.3 70B Versatile",
                tier="balanced",
                context_window="128K",
                capabilities=["text", "tools"],
                note="Mô hình phổ biến ổn định trên Groq.",
            ),
            ProviderModelOption(
                model_id="llama-3.1-8b-instant",
                label="Llama 3.1 8B Instant",
                tier="fast",
                context_window="128K",
                capabilities=["text", "tools"],
                note="Độ trễ cực thấp.",
            ),
        ],
    ),
    ProviderCatalogEntry(
        provider_id="openrouter",
        display_name="OpenRouter (Multi-Model Aggregator)",
        category="aggregator",
        default_adapter_id="openrouter_api",
        default_endpoint_url="https://openrouter.ai/api/v1",
        default_env_var="OPENROUTER_API_KEY",
        default_connection_id="openrouter_main",
        requires_api_key=True,
        supports_live_discovery=True,
        default_quota_scope="account_shared",
        description="Một API key duy nhất truy cập hàng trăm model đa hãng và auto-routing.",
        docs_url="https://openrouter.ai/models",
        models=[
            ProviderModelOption(
                model_id="openrouter/auto",
                label="OpenRouter Auto Router",
                tier="router",
                context_window="1M",
                capabilities=["text", "vision", "tools"],
                note="Tự chọn model phù hợp nhất theo prompt.",
                recommended=True,
            ),
            ProviderModelOption(
                model_id="openrouter/free",
                label="OpenRouter Free Tier Router",
                tier="router",
                context_window="128K",
                capabilities=["text"],
                note="Tự động định tuyến tới model miễn phí sẵn có.",
                recommended=True,
            ),
            ProviderModelOption(
                model_id="anthropic/claude-opus-5-5",
                label="Anthropic: Claude Opus 5.5",
                tier="flagship",
                context_window="1M",
                capabilities=["text", "vision", "tools", "thinking"],
                note="Gọi Claude Opus 5.5 qua OpenRouter.",
            ),
            ProviderModelOption(
                model_id="anthropic/claude-sonnet-5-5",
                label="Anthropic: Claude Sonnet 5.5",
                tier="balanced",
                context_window="1M",
                capabilities=["text", "vision", "tools", "thinking"],
                note="Gọi Claude Sonnet 5.5 qua OpenRouter.",
                recommended=True,
            ),
            ProviderModelOption(
                model_id="anthropic/claude-haiku-5-5",
                label="Anthropic: Claude Haiku 5.5",
                tier="fast",
                context_window="200K",
                capabilities=["text", "vision", "tools"],
                note="Gọi Claude Haiku 5.5 qua OpenRouter.",
            ),
            ProviderModelOption(
                model_id="google/gemma-4-31b-it:free",
                label="Google: Gemma 4 31B (Free)",
                tier="balanced",
                context_window="128K",
                capabilities=["text", "vision"],
                note="Gemma 4 mã nguồn mở miễn phí trên OpenRouter.",
            ),
            ProviderModelOption(
                model_id="google/gemma-4-26b-a4b-it:free",
                label="Google: Gemma 4 26B A4B (Free)",
                tier="fast",
                context_window="128K",
                capabilities=["text"],
                note="Biến thể MoE nhẹ miễn phí trên OpenRouter.",
            ),
            ProviderModelOption(
                model_id="nvidia/nemotron-3.5-super-vl:free",
                label="NVIDIA: Nemotron 3.5 Super VL (Free)",
                tier="multimodal",
                context_window="128K",
                capabilities=["text", "vision"],
                note="Thị giác-ngôn ngữ miễn phí.",
            ),
        ],
    ),
    ProviderCatalogEntry(
        provider_id="ollama",
        display_name="Ollama (Local Machine)",
        category="local_api",
        default_adapter_id="ollama_api",
        default_endpoint_url="http://127.0.0.1:11434",
        default_env_var=None,
        default_connection_id="ollama_local",
        requires_api_key=False,
        supports_live_discovery=True,
        default_quota_scope="connection_scoped",
        description="Chạy model hoàn toàn cục bộ trên máy, hỗ trợ nút Tải model thật từ /api/tags.",
        docs_url="https://ollama.com/library",
        models=[
            ProviderModelOption(
                model_id="qwen3-coder:30b",
                label="Qwen3 Coder 30B",
                tier="coding",
                context_window="256K",
                capabilities=["text", "tools"],
                note="Coding agent cục bộ mạnh mẽ.",
                recommended=True,
            ),
            ProviderModelOption(
                model_id="qwen3.8:27b",
                label="Qwen 3.8 27B",
                tier="local",
                context_window="128K",
                capabilities=["text", "tools"],
                note="Generalist đa ngữ cục bộ.",
                recommended=True,
            ),
            ProviderModelOption(
                model_id="devstral:24b",
                label="Devstral 24B",
                tier="coding",
                context_window="128K",
                capabilities=["text", "tools"],
                note="Model lập trình từ Mistral chạy local.",
                recommended=True,
            ),
            ProviderModelOption(
                model_id="gpt-oss:20b",
                label="GPT-OSS 20B",
                tier="local",
                context_window="128K",
                capabilities=["text", "tools"],
                note="Open-weight 20B vừa VRAM tầm trung.",
            ),
            ProviderModelOption(
                model_id="deepseek-r1:14b",
                label="DeepSeek-R1 14B",
                tier="reasoning",
                context_window="128K",
                capabilities=["text", "thinking"],
                note="Suy luận local cỡ vừa.",
            ),
            ProviderModelOption(
                model_id="deepseek-r1:32b",
                label="DeepSeek-R1 32B",
                tier="reasoning",
                context_window="128K",
                capabilities=["text", "thinking"],
                note="Suy luận local chất lượng cao.",
            ),
            ProviderModelOption(
                model_id="deepseek-r1:8b",
                label="DeepSeek-R1 8B",
                tier="fast",
                context_window="128K",
                capabilities=["text", "thinking"],
                note="Chạy mượt trên laptop VRAM thấp.",
            ),
            ProviderModelOption(
                model_id="deepseek-r1:70b",
                label="DeepSeek-R1 70B",
                tier="reasoning",
                context_window="128K",
                capabilities=["text", "thinking"],
                note="Cần GPU VRAM lớn hoặc RAM hệ thống cao.",
            ),
        ],
    ),
    ProviderCatalogEntry(
        provider_id="antigravity",
        display_name="Antigravity CLI (Local Engine)",
        category="local_cli",
        default_adapter_id="antigravity_cli",
        default_endpoint_url=None,
        default_env_var=None,
        default_connection_id="default_antigravity",
        requires_api_key=False,
        supports_live_discovery=False,
        default_quota_scope="unknown",
        description="Engine thực thi cục bộ qua CLI; model được hồ sơ CLI nội bộ quản lý tự động.",
        docs_url="https://ai.google.dev",
        models=[],
    ),
)

_PROVIDER_CATALOG_BY_ID: dict[str, ProviderCatalogEntry] = {
    entry.provider_id: entry for entry in _PROVIDER_CATALOG
}


def list_provider_catalog() -> list[ProviderCatalogEntry]:
    """Return all supported providers with curated December 2026 model catalogs."""
    return [entry.model_copy(deep=True) for entry in _PROVIDER_CATALOG]


def get_provider_catalog_entry(provider_id: str) -> ProviderCatalogEntry | None:
    """Lookup one provider catalog entry by ``provider_id``."""
    entry = _PROVIDER_CATALOG_BY_ID.get(provider_id.strip())
    return entry.model_copy(deep=True) if entry is not None else None


def suggest_env_var_name(provider_id: str, connection_id: str) -> str:
    """Derive a deterministic, valid ``^[A-Z][A-Z0-9_]{2,63}$`` env var name for a BYOK key."""
    normalized_provider = provider_id.strip().lower()
    normalized_conn = connection_id.strip().lower()
    entry = _PROVIDER_CATALOG_BY_ID.get(normalized_provider)
    if entry and entry.default_env_var:
        default_names = {
            entry.default_connection_id,
            f"{normalized_provider}_main",
            f"{normalized_provider}_primary",
            f"{normalized_provider}_default",
            f"default_{normalized_provider}",
        }
        if normalized_conn in default_names:
            return entry.default_env_var

    raw_candidate = f"AIV_{normalized_provider}_{normalized_conn}_KEY".upper()
    sanitized = re.sub(r"[^A-Z0-9]+", "_", raw_candidate).strip("_")
    sanitized = re.sub(r"_+", "_", sanitized)
    if not sanitized or not sanitized[0].isalpha():
        sanitized = f"AIV_{sanitized}"
    if len(sanitized) > 64:
        sanitized = sanitized[:64].rstrip("_")
    while len(sanitized) < 3:
        sanitized = f"{sanitized}_K"
    if not _ENV_VAR_NAME_RE.fullmatch(sanitized):
        return "AIV_PROVIDER_API_KEY"
    return sanitized
