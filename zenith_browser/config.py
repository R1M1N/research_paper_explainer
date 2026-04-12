"""
Zenith Browser Agent — Configuration
======================================
All model configs, paths, and settings in one place.
"""

import os
from dataclasses import dataclass, field
from typing import Optional, Dict, Any
from pathlib import Path

# Load environment variables
try:
    from dotenv import load_dotenv
    load_dotenv()  # Load .env
    load_dotenv(".env.keys", override=True)  # Load secrets
except ImportError:
    pass  # python-dotenv not installed, relying on system env vars


# ─── Base Paths ────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).parent.parent
ZENITH_DIR = Path(__file__).parent
OUTPUT_DIR = PROJECT_ROOT / "zenith_output"
SCREENSHOTS_DIR = OUTPUT_DIR / "screenshots"
PLANS_DIR = OUTPUT_DIR / "plans"
LOGS_DIR = OUTPUT_DIR / "logs"

for d in [OUTPUT_DIR, SCREENSHOTS_DIR, PLANS_DIR, LOGS_DIR]:
    d.mkdir(parents=True, exist_ok=True)


# ─── Model Configurations ─────────────────────────────────────────

@dataclass
class ModelConfig:
    """Configuration for a single model."""
    name: str
    model_id: str
    backend: str  # "ollama", "huggingface", "vllm"
    role: str     # "planner", "navigator", "validator", "scout"
    temperature: float = 0.7
    max_tokens: int = 2048
    quantization: Optional[str] = None  # "4bit", "8bit", None
    force_cpu: bool = False  # Set to True to save VRAM for models that are text-only
    extra: Dict[str, Any] = field(default_factory=dict)


# Model definitions optimized for Zenith OS v3.0 (2026)
MODELS = {
    # ─── NAVIGATORS (Pilots) ──────────────────────────────────
    "fara": ModelConfig(
        name="Zenith-Navigator-Primary",
        model_id="microsoft/Fara-7B",
        backend="huggingface",
        role="navigator",
        temperature=0.2,
        max_tokens=1024,
        quantization="4bit"
    ),
    "venus": ModelConfig(
        name="Zenith-Navigator-Alt1",
        model_id="inclusionAI/UI-Venus-1.5-8B",
        backend="huggingface",
        role="navigator",
        temperature=0.2,
        max_tokens=1024,
        quantization="4bit"
    ),
    "mai_ui": ModelConfig(
        name="Zenith-Navigator-Alt2",
        model_id="Tongyi-MAI/MAI-UI-8B", # Using Microsoft ID as it's the 2026 successor
        backend="huggingface",
        role="navigator",
        temperature=0.2,
        max_tokens=1024,
        quantization="4bit"
    ),
    "toolmind": ModelConfig(
        name="Zenith-Navigator-Alt3",
        model_id="Nanbeige/ToolMind-Web-3B",
        backend="huggingface",
        role="navigator",
        temperature=0.2,
        max_tokens=1024,
        quantization="4bit",
        extra={"use_safetensors": False}
    ),
    
    # ─── PLANNERS (Agent Masters) ─────────────────────────────
    "agentcpm_explore": ModelConfig(
        name="Zenith-Planner-Primary",
        model_id="openbmb/AgentCPM-Explore",
        backend="huggingface",
        role="planner",
        temperature=0.7,
        max_tokens=4096,
        # quantization="4bit"
    ),
    "intern_s1": ModelConfig(
        name="Zenith-Planner-Alt1",
        model_id="internlm/Intern-S1-mini", # Fixed ID to match cache
        backend="huggingface",
        role="planner",
        temperature=0.7,
        max_tokens=4096,
        quantization="4bit"
    ),
    "nemotron": ModelConfig(
        name="Zenith-Planner-Alt2",
        model_id="nvidia/Nemotron-Cascade-8B-Thinking",
        backend="huggingface",
        role="planner",
        temperature=0.7,
        max_tokens=4096,
        quantization="4bit"
    ),
    "nemotron_14b": ModelConfig(
        name="Zenith-Planner-Alt2-XL",
        model_id="nvidia/Nemotron-Cascade-14B-Thinking",
        backend="huggingface",
        role="planner",
        temperature=0.7,
        max_tokens=4096,
        quantization="4bit"
    ),

    # ─── VERIFIERS (The Eye) ──────────────────────────────────
    "minicpm_o": ModelConfig(
        name="Zenith-Verifier-Primary",
        model_id="openbmb/MiniCPM-o-4.5",
        backend="huggingface",
        role="validator",
        temperature=0.0,
        max_tokens=512,
        quantization="4bit"
    ),
    "zwz": ModelConfig(
        name="Zenith-Verifier-Alt1",
        model_id="inclusionAI/ZwZ-8B",
        backend="huggingface",
        role="validator",
        temperature=0.0,
        max_tokens=512,
        quantization="4bit"
    ),
    "step3_vl": ModelConfig(
        name="Zenith-Verifier-Alt2",
        model_id="stepfun/Step3-VL-10B",
        backend="huggingface",
        role="validator",
        temperature=0.0,
        max_tokens=512,
        quantization="4bit"
    ),

    # ─── LINGUISTS (Parsers) ──────────────────────────────────
    "reader_lm": ModelConfig(
        name="Zenith-Linguist-Primary",
        model_id="jinaai/ReaderLM-v2",
        backend="huggingface",
        role="parser",
        temperature=0.1,
        max_tokens=4096,
    ),
    "schematron": ModelConfig(
        name="Zenith-Linguist-Alt1",
        model_id="inference-net/Schematron-3B",
        backend="huggingface",
        role="parser",
        temperature=0.0,
        max_tokens=4096,
        quantization="4bit"
    ),
    "schematron_8b": ModelConfig(
        name="Zenith-Linguist-Alt2",
        model_id="inference-net/Schematron-8B",
        backend="huggingface",
        role="parser",
        temperature=0.0,
        max_tokens=4096,
        quantization="4bit"
    ),
}


# ─── Browser Configuration ────────────────────────────────────────

@dataclass
class BrowserConfig:
    """Playwright browser settings."""
    headless: bool = False
    viewport_width: int = 1280
    viewport_height: int = 800
    default_timeout: int = 30000  # 30 seconds
    navigation_timeout: int = 60000  # 60 seconds
    wait_after_action: float = 2.0  # seconds
    wait_for_network_idle: bool = True
    user_agent: str = (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    )
    start_url: str = "https://duckduckgo.com/"


# ─── Safety Configuration ─────────────────────────────────────────

@dataclass
class SafetyConfig:
    """Loop detection and safety settings."""
    max_steps: int = 30
    max_consecutive_same_action: int = 3
    max_consecutive_scrolls: int = 4
    max_consecutive_same_url: int = 5
    screenshot_diff_threshold: float = 0.02  # 2% pixel change = "same"
    max_failed_actions: int = 5
    action_timeout: float = 10.0


# ─── Agent Configuration ──────────────────────────────────────────

@dataclass
class AgentConfig:
    """Multi-agent orchestration settings."""
    use_planner: bool = True       # Qwen3-VL plans first
    use_validator: bool = True     # GELab validates after each action
    use_scout: bool = True         # AgentCPM-Explore for API research
    scout_first: bool = True       # Run scout before browser agent
    max_plan_retries: int = 3      # Planner retries if Navigator fails
    parallel_scout: bool = True    # Run scout in parallel with browser
    save_plans: bool = True        # Save successful plans to gallery


# ─── API & Services Configuration ──────────────────────────────────

@dataclass
class APIConfig:
    """External API keys and service endpoints."""
    # Search Engines
    tavily_key: Optional[str] = field(default_factory=lambda: os.getenv("TAVILY_API_KEY"))
    serper_key: Optional[str] = field(default_factory=lambda: os.getenv("SERPER_API_KEY"))
    jina_key: Optional[str] = field(default_factory=lambda: os.getenv("JINA_API_KEY"))
    exa_key: Optional[str] = field(default_factory=lambda: os.getenv("EXA_API_KEY"))
    google_cse_key: Optional[str] = field(default_factory=lambda: os.getenv("GOOGLE_CSE_API_KEY"))
    google_cse_id: Optional[str] = field(default_factory=lambda: os.getenv("GOOGLE_CSE_ID"))

    # LLM Providers
    openai_key: Optional[str] = field(default_factory=lambda: os.getenv("OPENAI_API_KEY"))
    anthropic_key: Optional[str] = field(default_factory=lambda: os.getenv("CLAUDE_API_KEY"))
    groq_key: Optional[str] = field(default_factory=lambda: os.getenv("GROQ_API_KEY"))
    deepseek_key: Optional[str] = field(default_factory=lambda: os.getenv("DEEPSEEK_API_KEY"))
    gemini_key: Optional[str] = field(default_factory=lambda: os.getenv("GEMINI_API_KEY"))
    ollama_key: Optional[str] = field(default_factory=lambda: os.getenv("OLLAMA_API_KEY"))

    # Social Media
    twitter_key: Optional[str] = field(default_factory=lambda: os.getenv("TWITTER_API_KEY"))
    twitter_bearer: Optional[str] = field(default_factory=lambda: os.getenv("TWITTER_BEARER_TOKEN"))
    linkedin_email: Optional[str] = field(default_factory=lambda: os.getenv("LINKEDIN_EMAIL"))
    linkedin_password: Optional[str] = field(default_factory=lambda: os.getenv("LINKEDIN_PASSWORD"))

    # Code & Dev
    hf_token: Optional[str] = field(default_factory=lambda: os.getenv("HF_TOKEN"))
    github_token: Optional[str] = field(default_factory=lambda: os.getenv("GITHUB_TOKEN"))
    kaggle_user: Optional[str] = field(default_factory=lambda: os.getenv("KAGGLE_USERNAME"))
    kaggle_key: Optional[str] = field(default_factory=lambda: os.getenv("KAGGLE_KEY"))
    google_script_url: Optional[str] = field(default_factory=lambda: os.getenv("GOOGLE_SCRIPT_URL"))

    # Financial & Data
    alpha_vantage_key: Optional[str] = field(default_factory=lambda: os.getenv("ALPHA_VANTAGE_KEY"))
    financial_datasets_key: Optional[str] = field(default_factory=lambda: os.getenv("FINANCIAL_DATASETS_KEY"))
    cryptopanic_key: Optional[str] = field(default_factory=lambda: os.getenv("CRYPTOPANIC_KEY"))

    # Self-Hosted Services
    searxng_url: str = field(default_factory=lambda: os.getenv("SEARXNG_URL", "http://localhost:8080"))
    firecrawl_url: str = field(default_factory=lambda: os.getenv("FIRECRAWL_URL", "http://localhost:3002"))
    ollama_url: str = field(default_factory=lambda: os.getenv("OLLAMA_URL", "http://localhost:11434"))


# ─── Master Config ─────────────────────────────────────────────────

@dataclass
class ZenithConfig:
    """Master configuration combining all subsystems."""
    browser: BrowserConfig = field(default_factory=BrowserConfig)
    safety: SafetyConfig = field(default_factory=SafetyConfig)
    agent: AgentConfig = field(default_factory=AgentConfig)
    api: APIConfig = field(default_factory=APIConfig)
    models: Dict[str, ModelConfig] = field(default_factory=lambda: MODELS.copy())
    
    # Paths (Propagated from constants for easier access)
    output_dir: Path = OUTPUT_DIR
    screenshots_dir: Path = SCREENSHOTS_DIR
    plans_dir: Path = PLANS_DIR
    logs_dir: Path = LOGS_DIR
    
    # Active model selection
    navigator_model: str = "fara"
    planner_model: str = "agentcpm_explore"  # Updated to default planner
    validator_model: str = "minicpm_o"
    linguist_model: str = "reader_lm"
    scout_model: str = "agentcpm_explore"
    
    # Logging
    verbose: bool = True
    save_screenshots: bool = True
    save_logs: bool = True


def get_default_config() -> ZenithConfig:
    """Return the default configuration."""
    return ZenithConfig()
