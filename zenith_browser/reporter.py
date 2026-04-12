"""
Zenith Browser Agent — Report Generator
=========================================
Generates markdown reports from completed task sessions.
"""

import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional

from .config import OUTPUT_DIR
from .state_memory import StateMemory


class Reporter:
    """Generates markdown reports from session results."""

    @staticmethod
    def generate(
        task: str,
        result: Dict[str, Any],
        memory: StateMemory,
        save: bool = True,
    ) -> str:
        """
        Generate a markdown report.
        
        Args:
            task: Original task
            result: Result dict from orchestrator
            memory: Session state memory
            save: Whether to save to disk
            
        Returns:
            Markdown report string
        """
        summary = memory.get_summary()
        success = result.get("success", False)
        
        lines = [
            f"# 🔬 Zenith Browser Agent — Task Report",
            f"",
            f"**Task:** {task}",
            f"**Status:** {'✅ Success' if success else '❌ Incomplete'}",
            f"**Date:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"**Duration:** {result.get('elapsed_seconds', 0):.1f} seconds",
            f"**Steps:** {summary.get('steps', 0)}",
            f"",
            f"---",
            f"",
        ]
        
        # Answer
        if result.get("answer"):
            lines.extend([
                f"## 📝 Answer",
                f"",
                f"{result['answer']}",
                f"",
            ])
        
        # Findings
        findings = result.get("findings", [])
        if findings:
            lines.extend([
                f"## 🔍 Findings ({len(findings)})",
                f"",
            ])
            for i, f in enumerate(findings, 1):
                lines.append(f"### {i}. {f.get('title', 'Unknown')}")
                if f.get('url'):
                    lines.append(f"- **URL:** {f['url']}")
                if f.get('description'):
                    lines.append(f"- **Description:** {f['description'][:200]}")
                lines.append("")
        
        # Session Stats
        lines.extend([
            f"## 📊 Session Statistics",
            f"",
            f"| Metric | Value |",
            f"|--------|-------|",
            f"| Steps taken | {summary.get('steps', 0)} |",
            f"| Elapsed time | {result.get('elapsed_seconds', 0):.1f}s |",
            f"| Unique URLs | {summary.get('unique_urls_visited', 0)} |",
            f"| Queries tried | {summary.get('queries_tried', 0)} |",
            f"| Findings | {summary.get('findings_count', 0)} |",
            f"| Errors | {summary.get('errors_count', 0)} |",
            f"",
        ])
        
        # Error info
        if result.get("error"):
            lines.extend([
                f"## ❌ Error",
                f"",
                f"```",
                f"{result['error']}",
                f"```",
                f"",
            ])
        
        report = "\n".join(lines)
        
        # Save to disk
        if save:
            safe_task = "".join(
                c if c.isalnum() or c in " -_" else "_"
                for c in task[:50]
            ).strip().replace(" ", "_")
            filename = f"report_{int(time.time())}_{safe_task}.md"
            report_path = OUTPUT_DIR / filename
            with open(report_path, "w") as f:
                f.write(report)
            print(f"📄 Report saved: {report_path}")
        
        return report
