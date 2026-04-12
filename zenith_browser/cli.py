"""
Zenith Browser Agent — CLI Interface
======================================
Command-line entry point for running tasks.

Usage:
    python -m zenith_browser "Find image-to-3d models on HuggingFace by Facebook"
    python -m zenith_browser --no-planner --no-scout "Navigate to google.com"
    python -m zenith_browser --navigator-only "Search for PyTorch tutorials"
"""

import asyncio
import argparse
import sys

from .config import ZenithConfig, get_default_config
from .orchestrator import ZenithOrchestrator
from .reporter import Reporter
from .state_memory import StateMemory


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="zenith_browser",
        description="🚀 Zenith Browser Agent — Multi-Model Autonomous Browser Agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s "Find image-to-3d models on HuggingFace by Facebook"
  %(prog)s --no-planner "Navigate to arxiv.org and search for LLM papers"
  %(prog)s --navigator-only "Search DuckDuckGo for Python tutorials"
  %(prog)s --scout-only "Find recent papers about vision transformers"
        """,
    )
    
    parser.add_argument(
        "task",
        type=str,
        help="Task description for the agent",
    )
    
    # Agent configuration
    agent_group = parser.add_argument_group("Agent Configuration")
    agent_group.add_argument(
        "--no-planner",
        action="store_true",
        help="Disable the Planner agent (Qwen3-VL)",
    )
    agent_group.add_argument(
        "--no-validator",
        action="store_true",
        help="Disable the Validator agent (GELab)",
    )
    agent_group.add_argument(
        "--no-scout",
        action="store_true",
        help="Disable the API Scout agent (AgentCPM)",
    )
    agent_group.add_argument(
        "--navigator-only",
        action="store_true",
        help="Use only the Navigator (MAI-UI), no Planner/Validator/Scout",
    )
    agent_group.add_argument(
        "--scout-only",
        action="store_true",
        help="Run only the API Scout (no browser)",
    )
    
    # Browser configuration
    browser_group = parser.add_argument_group("Browser Configuration")
    browser_group.add_argument(
        "--headless",
        action="store_true",
        help="Run browser in headless mode",
    )
    browser_group.add_argument(
        "--start-url",
        type=str,
        default=None,
        help="Starting URL (default: duckduckgo.com)",
    )
    
    # Safety configuration
    safety_group = parser.add_argument_group("Safety Configuration")
    safety_group.add_argument(
        "--max-steps",
        type=int,
        default=30,
        help="Maximum steps before stopping (default: 30)",
    )
    
    # Output
    output_group = parser.add_argument_group("Output")
    output_group.add_argument(
        "--no-report",
        action="store_true",
        help="Don't save a report file",
    )
    output_group.add_argument(
        "--quiet",
        action="store_true",
        help="Minimal console output",
    )
    
    return parser


async def async_main(args):
    """Async main function."""
    config = get_default_config()
    
    # Apply CLI overrides
    if args.navigator_only:
        config.agent.use_planner = False
        config.agent.use_validator = False
        config.agent.use_scout = False
    else:
        if args.no_planner:
            config.agent.use_planner = False
        if args.no_validator:
            config.agent.use_validator = False
        if args.no_scout:
            config.agent.use_scout = False
    
    if args.headless:
        config.browser.headless = True
    if args.start_url:
        config.browser.start_url = args.start_url
    if args.max_steps:
        config.safety.max_steps = args.max_steps
    if args.quiet:
        config.verbose = False
    
    # Scout-only mode
    if args.scout_only:
        return await _scout_only(args.task, config)
    
    # Full agent run
    orchestrator = ZenithOrchestrator(config)
    result = await orchestrator.run(args.task)
    
    # Generate report
    if not args.no_report:
        report = Reporter.generate(
            task=args.task,
            result=result,
            memory=orchestrator.memory,
        )
        if not args.quiet:
            print(f"\n{report}")
    
    return result


async def _scout_only(task: str, config: ZenithConfig):
    """Run only the API Scout without a browser."""
    from .models.agentcpm import AgentCPMAdapter
    from .agents.scout import ScoutAgent
    from .tools import huggingface, arxiv, github_api
    
    memory = StateMemory()
    model = AgentCPMAdapter(config.models.get("agentcpm"))
    model.load()
    
    scout = ScoutAgent(model=model, memory=memory)
    scout.register_tool("huggingface_search", huggingface.search_models)
    scout.register_tool("arxiv_search", arxiv.search_papers)
    scout.register_tool("github_search", github_api.search_repos)
    
    print(f"🔍 Scout-only mode: {task}")
    findings = await scout.research(task)
    
    print(f"\n📊 Results ({len(findings)} findings):")
    for i, f in enumerate(findings, 1):
        print(f"  {i}. {f.title}")
        if f.url:
            print(f"     URL: {f.url}")
        print(f"     Source: {f.source}")
    
    return {"success": bool(findings), "findings": findings}


def main():
    """CLI entry point."""
    parser = build_parser()
    args = parser.parse_args()
    
    if not args.task:
        parser.print_help()
        sys.exit(1)
    
    result = asyncio.run(async_main(args))
    
    if not result.get("success"):
        sys.exit(1)


if __name__ == "__main__":
    main()
