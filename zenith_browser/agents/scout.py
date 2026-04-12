"""
Zenith Browser Agent — Deep Research Scout Agent (V2)
======================================================
Upgraded from V1 shallow search to V2 recursive Breadth × Depth.

Inspired by deep-research/:
  - Breadth: Generate N different search queries for the same topic
  - Depth: For each result, generate follow-up queries and dig deeper
  - Parallel: Run multiple searches at the same time
  - Time-aware: Inject current date into queries for recency filtering
  - Iterative: Each iteration's "learnings" feed into the next one

The Scout:
  1. Receives a research query + current date
  2. Generates BREADTH search queries (e.g., 3 different angles)
  3. For each result, generates DEPTH follow-up queries
  4. Accumulates "learnings" across iterations
  5. Can run in parallel with the Navigator
  6. Returns structured, deduplicated findings

User fixes addressed:
  - "allow parallel searching" → asyncio.gather for concurrent searches
  - "multi-stage search" → depth parameter controls how deep to go
  - "work on dates and time" → current date injected into every query
  - "get stuck at one answer" → breadth forces multiple angles
  - "interrupt to start new search" → can_interrupt flag
"""

import asyncio
from datetime import datetime
from typing import Optional, List, Dict, Any, Callable
from dataclasses import dataclass, field

from ..models.base import BaseModelAdapter
from ..state_memory import StateMemory, Finding


@dataclass
class ResearchConfig:
    """Configuration for a research session."""
    breadth: int = 3           # Number of parallel search angles
    depth: int = 2             # How many follow-up iterations per result
    max_findings: int = 20     # Stop after this many findings
    parallel: bool = True      # Run searches in parallel
    time_aware: bool = True    # Inject current date into queries
    timeout_per_query: float = 30.0  # Seconds before giving up on a query


class ScoutAgent:
    """
    API-based research agent with recursive Breadth × Depth search.
    Pairs AgentCPM-Explore with HuggingFace, ArXiv, and GitHub APIs.
    """

    def __init__(
        self,
        model: BaseModelAdapter,
        memory: StateMemory,
        config: Optional[ResearchConfig] = None,
    ):
        self.model = model
        self.memory = memory
        self.config = config or ResearchConfig()
        self._tools: Dict[str, Callable] = {}
        self._interrupt_requested = False

        # Accumulated knowledge across iterations
        self._learnings: List[str] = []

    def register_tool(self, name: str, func: Callable):
        """Register an API tool (e.g., huggingface_search)."""
        self._tools[name] = func

    def interrupt(self):
        """Signal the Scout to stop and return what it has so far."""
        self._interrupt_requested = True

    # ─── Main Entry Point ──────────────────────────────────────

    async def research(self, query: str) -> List[Finding]:
        """
        Run a full Breadth × Depth research session.
        
        Phase 1: Generate BREADTH different search queries
        Phase 2: Execute all queries (parallel if enabled)
        Phase 3: For each result, go DEPTH levels deeper
        Phase 4: Deduplicate and return
        """
        self._interrupt_requested = False
        self._learnings = []
        all_findings: List[Finding] = []

        now = datetime.now()
        start_of_week = now - __import__('datetime').timedelta(days=now.weekday())
        start_of_month = now.replace(day=1)
        
        date_context = (
            f"Today is {now.strftime('%B %d, %Y')} ({now.strftime('%A')}). "
            f"RECENCY CONTEXT: 'this week' means {start_of_week.strftime('%B %d')} to {now.strftime('%B %d')}, "
            f"'this month' means {start_of_month.strftime('%B %d')} to {now.strftime('%B %d')}. "
            f"DO NOT search for dates in the future."
        ) if self.config.time_aware else ""

        print(f"\n🔬 Scout: Starting Breadth×Depth research")
        print(f"   Query: {query}")
        print(f"   Breadth: {self.config.breadth} angles | Depth: {self.config.depth} levels")
        if date_context:
            print(f"   📅 {date_context}")

        # ─── Phase 1: Generate breadth queries ─────────────
        breadth_queries = self._generate_breadth_queries(query, date_context)
        print(f"   Generated {len(breadth_queries)} search angles:")
        for i, q in enumerate(breadth_queries):
            print(f"     [{i+1}] {q}")

        # ─── Phase 2: Execute breadth queries ──────────────
        if self.config.parallel:
            results = await self._parallel_search(breadth_queries, query)
        else:
            results = await self._sequential_search(breadth_queries, query)

        for finding in results:
            if finding not in all_findings:
                all_findings.append(finding)
                self.memory.record_finding(finding)

        print(f"   📊 Breadth phase: {len(all_findings)} findings")

        for depth_level in range(self.config.depth):
            if self._interrupt_requested:
                print(f"   🛑 Interrupted at depth {depth_level}")
                break

            if len(all_findings) >= self.config.max_findings:
                print(f"   📊 Max findings ({self.config.max_findings}) reached")
                break

            # Generate follow-up queries from current learnings
            followup_queries = self._generate_followup_queries(
                original_query=query,
                current_findings=all_findings,
                depth_level=depth_level,
                date_context=date_context,
            )

            if not followup_queries:
                print(f"   📊 No more follow-ups at depth {depth_level + 1}")
                break

            print(f"\n   🔬 Depth level {depth_level + 1}: {len(followup_queries)} follow-ups")
            for i, q in enumerate(followup_queries):
                print(f"     [{i+1}] {q}")

            if self.config.parallel:
                depth_results = await self._parallel_search(followup_queries, query)
            else:
                depth_results = await self._sequential_search(followup_queries, query)

            new_count = 0
            for finding in depth_results:
                # RELEVANCE FILTER: Only keep if related to task
                if not self._is_relevant(finding, query):
                    continue

                if not self._is_duplicate(finding, all_findings):
                    all_findings.append(finding)
                    self.memory.record_finding(finding)
                    new_count += 1

            self._learnings.append(
                f"Depth {depth_level + 1}: Found {new_count} new results from {len(followup_queries)} queries"
            )
            print(f"   📊 Depth {depth_level + 1}: {new_count} new findings (total: {len(all_findings)})")

        print(f"\n✅ Scout complete: {len(all_findings)} total findings")
        return all_findings

    # ─── Query Generation ──────────────────────────────────────

    def _generate_breadth_queries(self, query: str, date_context: str) -> List[str]:
        """
        Generate multiple search angles for the same topic.
        Uses the LLM to rephrase the query from different perspectives.
        """
        system_prompt = (
            f"You are a elite search query optimizer. Output ONLY raw queries.\n"
            f"FORMAT:\nOne query per line.\nNO numbering.\nNO quotes.\nNO conversational filler.\n"
            f"Output ONLY the queries."
        )
        user_prompt = (
            f"CONTEXT:\n{date_context}\n"
            f"TOPIC: \"{query}\"\n\n"
            f"MISSION: Generate exactly {self.config.breadth} search queries. "
            f"Vary the angles (e.g., specific organizations, technical terms, specific dates)."
        )

        try:
            # Pass system prompt explicitly
            response = self.model.get_text_response(user_prompt, system_prompt=system_prompt)
            lines = [l.strip() for l in response.strip().split("\n") if l.strip()]
            
            cleaned = []
            # Strict Keywords to REJECT
            reject_starts = (
                "here are", "sure", "okay", "i will", "first", "second", "third", "this", 
                "each", "potential", "let's", "lets", "step", "plan", "generated", "based on",
                "but", "however", "we need", "query", "[", "(", "1.", "2.", "3.", "-"
            )
            
            for line in lines:
                lower_line = line.lower().strip()
                
                # 1. Reject conversational starts
                if lower_line.startswith(reject_starts): continue
                
                # 2. Reject lines that look like reasoning
                if "step by step" in lower_line: continue
                if "need to" in lower_line: continue
                if "ensure" in lower_line: continue
                
                # Clean leading chars
                line = line.lstrip("0123456789.-*•) ").strip('"\'')
                
                # 3. Must be a valid length
                if len(line) > 8 and len(line) < 150:
                    cleaned.append(line)

            # Always include the original query as a fallback if nothing else found
            if not cleaned:
                cleaned.append(query)

            return cleaned[:self.config.breadth + 1]
        except Exception as e:
            print(f"   ⚠️ Query generation failed: {e}")
            return [query]  # Fallback to original

    def _generate_followup_queries(
        self,
        original_query: str,
        current_findings: List[Finding],
        depth_level: int,
        date_context: str,
    ) -> List[str]:
        """Generate follow-up queries based on current findings."""
        # Summarize what we've found so far
        findings_summary = "\n".join(
            f"- {f.title}: {f.description[:80]}" for f in current_findings[-10:]
        )

        prompt = (
            f"{date_context}\n"
            f"Original research question: \"{original_query}\"\n\n"
            f"What we've found so far:\n{findings_summary}\n\n"
            f"Generate 2-3 follow-up search queries to:\n"
            f"1. Verify these findings (check dates, authors, versions)\n"
            f"2. Find things we might have missed\n"
            f"3. Go deeper into the most promising results"
        )
        system_prompt = "You are a search optimizer. Output ONLY raw queries. One per line. NO numbering. NO quotes. NO reasoning."

        try:
            response = self.model.get_text_response(prompt, system_prompt=system_prompt)
            lines = [l.strip() for l in response.strip().split("\n") if l.strip()]
            
            cleaned = []
            reject_starts = ("here", "sure", "okay", "i will", "let's", "step", "plan", "generated", "based", "1.", "2.", "3.", "-")
            
            for line in lines:
                lower = line.lower()
                if lower.startswith(reject_starts): continue
                if "step by step" in lower: continue
                
                line = line.lstrip("0123456789.-) ").strip('"\'')
                if len(line) > 5 and len(line) < 150:
                    cleaned.append(line)
                    
            return cleaned[:3]
        except Exception as e:
            print(f"   ⚠️ Follow-up generation failed: {e}")
            return []

    # ─── Search Execution ──────────────────────────────────────

    async def _parallel_search(self, queries: List[str], original_query: str) -> List[Finding]:
        """Execute multiple searches in parallel."""
        tasks = [self._single_search(q) for q in queries]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        findings = []
        for result in results:
            if isinstance(result, list):
                # Apply relevance filter
                for f in result:
                    if self._is_relevant(f, original_query):
                        findings.append(f)
            elif isinstance(result, Exception):
                print(f"   ⚠️ Parallel search error: {result}")

        return findings

    async def _sequential_search(self, queries: List[str], original_query: str) -> List[Finding]:
        """Execute searches one by one."""
        findings = []
        for query in queries:
            if self._interrupt_requested:
                break
            results = await self._single_search(query)
            # Apply relevance filter immediately
            for f in results:
                if self._is_relevant(f, original_query):
                    findings.append(f)
        return findings

    def _is_relevant(self, finding: Finding, original_query: str) -> bool:
        """
        Check if a finding is actually related to the task.
        Prevents broad API searches (like ArXiv) from dumping garbage.
        """
        text = (finding.title + " " + finding.description).lower()
        
        # Generic relevance check:
        # 1. Tokenize query (remove stop words)
        # 2. Check overlap with title/description
        
        stop_words = {"the", "a", "an", "and", "or", "of", "in", "on", "at", "to", "for", "with", "by"}
        query_tokens = {t for t in original_query.lower().split() if t not in stop_words and len(t) > 2}
        
        text_tokens = set(text.lower().split())
        
        # Calculate overlap
        overlap = query_tokens.intersection(text_tokens)
        
        # Critical: If query has specific entities (capitalized in original), boost their importance
        # But here we only have lower case. 
        # Let's just require at least 1 significant token match OR the title contains the full query phrase
        
        if original_query.lower() in text.lower():
            return True
            
        if len(overlap) >= 1:
            return True
            
        return False

    async def _single_search(self, query: str) -> List[Finding]:
        """Execute a single search query across all registered tools."""
        findings = []

        for tool_name, tool_func in self._tools.items():
            try:
                result = tool_func(query=query)
                if asyncio.iscoroutine(result):
                    result = await asyncio.wait_for(
                        result, timeout=self.config.timeout_per_query
                    )

                if isinstance(result, list):
                    for item in result:
                        findings.append(Finding(
                            title=str(item.get("title", item.get("id", "Unknown"))),
                            url=str(item.get("url", "")),
                            description=str(item.get("description", item))[:300],
                            source=f"api:{tool_name}",
                        ))
                elif isinstance(result, dict):
                    findings.append(Finding(
                        title=str(result.get("title", "Unknown")),
                        url=str(result.get("url", "")),
                        description=str(result)[:300],
                        source=f"api:{tool_name}",
                    ))
            except asyncio.TimeoutError:
                print(f"   ⏰ {tool_name} timed out for: {query[:40]}...")
            except Exception as e:
                print(f"   ⚠️ {tool_name} error: {e}")

        return findings

    # ─── Deduplication ─────────────────────────────────────────

    def _is_duplicate(self, finding: Finding, existing: List[Finding]) -> bool:
        """Check if a finding is a duplicate of an existing one."""
        for ef in existing:
            # Same URL = definitely duplicate
            if finding.url and ef.url and finding.url.rstrip("/") == ef.url.rstrip("/"):
                return True
            # Same title (case-insensitive) = probably duplicate
            if finding.title.lower().strip() == ef.title.lower().strip():
                return True
        return False
