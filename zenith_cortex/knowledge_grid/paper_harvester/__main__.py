#!/usr/bin/env python3
"""
🌾 Paper Harvester CLI
======================

Command-line interface for the Paper Harvester.

Usage:
    python -m paper_harvester harvest "transformer attention" --sources arxiv,huggingface
    python -m paper_harvester daily --categories cs.AI,cs.LG
    python -m paper_harvester get arxiv:2301.01234 --download --extract
    python -m paper_harvester stats
"""

import asyncio
import logging
import sys
from pathlib import Path
from typing import List, Optional

import click
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.panel import Panel
from rich.logging import RichHandler

from . import PaperHarvester, CategoryFilter, SourceType
from .config import get_default_config

console = Console()


def setup_logging(verbose: bool):
    """Setup logging with Rich handler."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(message)s",
        handlers=[RichHandler(console=console, show_path=False)],
    )


@click.group()
@click.option("-v", "--verbose", is_flag=True, help="Enable verbose output")
@click.pass_context
def cli(ctx, verbose: bool):
    """🌾 ZenithOS Paper Harvester - Academic paper acquisition tool."""
    setup_logging(verbose)
    ctx.ensure_object(dict)
    ctx.obj["verbose"] = verbose


@cli.command()
@click.argument("query")
@click.option(
    "--sources", "-s",
    default="arxiv,huggingface,semantic_scholar",
    help="Comma-separated list of sources"
)
@click.option(
    "--max-papers", "-n",
    default=50,
    help="Maximum papers to harvest"
)
@click.option(
    "--categories", "-c",
    default=None,
    help="Comma-separated arXiv categories (e.g., cs.AI,cs.LG)"
)
@click.option(
    "--download/--no-download",
    default=False,
    help="Download PDFs"
)
@click.option(
    "--extract/--no-extract",
    default=False,
    help="Extract text from PDFs"
)
@click.option(
    "--days", "-d",
    default=None,
    type=int,
    help="Only get papers from last N days"
)
def harvest(
    query: str,
    sources: str,
    max_papers: int,
    categories: Optional[str],
    download: bool,
    extract: bool,
    days: Optional[int],
):
    """Search and harvest papers matching a query.
    
    Examples:
        paper_harvester harvest "vision language models"
        paper_harvester harvest "agentic AI" -s arxiv -n 100 --download
    """
    console.print(Panel(
        f"[bold blue]Harvesting papers for:[/] {query}",
        title="🌾 Paper Harvester"
    ))
    
    source_list = [s.strip() for s in sources.split(",")]
    
    cat_list = None
    if categories:
        cat_list = []
        for c in categories.split(","):
            try:
                cat_list.append(CategoryFilter(c.strip()))
            except ValueError:
                console.print(f"[yellow]Warning: Unknown category {c}[/]")
    
    async def run():
        async with PaperHarvester() as harvester:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                progress.add_task("Harvesting...", total=None)
                
                result = await harvester.harvest(
                    query=query,
                    sources=source_list,
                    categories=cat_list,
                    max_papers=max_papers,
                    download_pdfs=download,
                    extract_text=extract,
                    days_back=days,
                )
            
            # Display results
            console.print()
            console.print(f"[green]✓[/] Found [bold]{result.total_found}[/] papers")
            if download:
                console.print(f"[green]✓[/] Downloaded [bold]{result.total_downloaded}[/] PDFs")
            console.print(f"[dim]Duration: {result.duration_seconds:.1f}s[/]")
            
            if result.errors:
                console.print(f"\n[yellow]⚠ {len(result.errors)} errors occurred[/]")
            
            # Show top papers
            if result.papers:
                console.print("\n[bold]Top Papers:[/]")
                table = Table(show_header=True)
                table.add_column("Title", max_width=60)
                table.add_column("Authors")
                table.add_column("Source")
                table.add_column("Citations")
                
                for paper in result.papers[:10]:
                    authors = ", ".join([a.name for a in paper.authors[:2]])
                    if len(paper.authors) > 2:
                        authors += " et al."
                    
                    table.add_row(
                        paper.title[:60] + "..." if len(paper.title) > 60 else paper.title,
                        authors,
                        paper.metadata.source.value if paper.metadata.source else "-",
                        str(paper.metadata.citation_count) if paper.metadata.citation_count else "-",
                    )
                
                console.print(table)
    
    asyncio.run(run())


@cli.command()
@click.option(
    "--categories", "-c",
    default=None,
    help="Comma-separated arXiv categories"
)
@click.option(
    "--download/--no-download",
    default=False,
    help="Download PDFs"
)
def daily(categories: Optional[str], download: bool):
    """Get papers from the last 24 hours via RSS feeds.
    
    Examples:
        paper_harvester daily
        paper_harvester daily -c cs.AI,cs.CV --download
    """
    console.print(Panel(
        "[bold blue]Fetching daily papers from RSS feeds[/]",
        title="🌾 Daily Papers"
    ))
    
    cat_list = None
    if categories:
        cat_list = []
        for c in categories.split(","):
            try:
                cat_list.append(CategoryFilter(c.strip()))
            except ValueError:
                pass
    
    async def run():
        async with PaperHarvester() as harvester:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                progress.add_task("Fetching RSS feeds...", total=None)
                
                papers = await harvester.get_daily_papers(
                    categories=cat_list,
                    download_pdfs=download,
                )
            
            console.print(f"\n[green]✓[/] Got [bold]{len(papers)}[/] papers from today")
            
            if papers:
                table = Table(show_header=True)
                table.add_column("Title", max_width=50)
                table.add_column("Category")
                table.add_column("arXiv ID")
                
                for paper in papers[:15]:
                    table.add_row(
                        paper.title[:50] + "..." if len(paper.title) > 50 else paper.title,
                        paper.metadata.primary_category or "-",
                        paper.metadata.arxiv_id or "-",
                    )
                
                console.print(table)
    
    asyncio.run(run())


@cli.command()
@click.argument("paper_id")
@click.option("--download/--no-download", default=True, help="Download PDF")
@click.option("--extract/--no-extract", default=True, help="Extract text")
@click.option("--citations/--no-citations", default=False, help="Build citation graph")
@click.option("--depth", default=1, help="Citation graph depth")
def get(
    paper_id: str,
    download: bool,
    extract: bool,
    citations: bool,
    depth: int,
):
    """Get and process a specific paper.
    
    Examples:
        paper_harvester get 2301.01234
        paper_harvester get arxiv:2301.01234 --citations --depth 2
    """
    console.print(Panel(
        f"[bold blue]Processing paper:[/] {paper_id}",
        title="🌾 Get Paper"
    ))
    
    # Parse paper ID
    arxiv_id = None
    doi = None
    
    if paper_id.startswith("arxiv:"):
        arxiv_id = paper_id.split(":", 1)[1]
    elif paper_id.startswith("10."):
        doi = paper_id
    else:
        # Assume arXiv ID
        arxiv_id = paper_id
    
    async def run():
        async with PaperHarvester() as harvester:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                progress.add_task("Processing...", total=None)
                
                paper = await harvester.get_and_process(
                    arxiv_id=arxiv_id,
                    doi=doi,
                    download_pdf=download,
                    extract_text=extract,
                    build_citations=citations,
                    citation_depth=depth,
                )
            
            if not paper:
                console.print("[red]✗ Paper not found[/]")
                return
            
            console.print(f"\n[green]✓[/] Paper processed successfully")
            console.print()
            
            # Display paper info
            console.print(f"[bold]Title:[/] {paper.title}")
            console.print(f"[bold]Authors:[/] {', '.join([a.name for a in paper.authors])}")
            
            if paper.metadata.arxiv_id:
                console.print(f"[bold]arXiv:[/] {paper.metadata.arxiv_id}")
            if paper.metadata.doi:
                console.print(f"[bold]DOI:[/] {paper.metadata.doi}")
            if paper.metadata.citation_count:
                console.print(f"[bold]Citations:[/] {paper.metadata.citation_count}")
            if paper.metadata.has_code:
                console.print(f"[bold]Code:[/] {paper.metadata.code_urls[0] if paper.metadata.code_urls else 'Available'}")
            
            console.print(f"[bold]Status:[/] {paper.status.value}")
            
            if paper.pdf_path:
                console.print(f"[bold]PDF:[/] {paper.pdf_path}")
            
            if paper.full_text:
                word_count = len(paper.full_text.split())
                console.print(f"[bold]Text:[/] {word_count} words extracted")
            
            if paper.abstract:
                console.print(f"\n[bold]Abstract:[/]")
                console.print(paper.abstract[:500] + "..." if len(paper.abstract) > 500 else paper.abstract)
    
    asyncio.run(run())


@cli.command()
@click.argument("query")
@click.option("--limit", "-n", default=20, help="Maximum results")
def search(query: str, limit: int):
    """Search papers in local store.
    
    Examples:
        paper_harvester search "attention mechanism"
    """
    harvester = PaperHarvester()
    papers = harvester.search_local(query, limit=limit)
    
    if not papers:
        console.print("[yellow]No papers found[/]")
        return
    
    console.print(f"[green]Found {len(papers)} papers[/]\n")
    
    table = Table(show_header=True)
    table.add_column("ID", max_width=20)
    table.add_column("Title", max_width=50)
    table.add_column("Status")
    table.add_column("Citations")
    
    for paper in papers:
        table.add_row(
            paper.id[:20],
            paper.title[:50] + "..." if len(paper.title) > 50 else paper.title,
            paper.status.value,
            str(paper.metadata.citation_count) if paper.metadata.citation_count else "-",
        )
    
    console.print(table)


@cli.command()
def stats():
    """Show harvester statistics."""
    harvester = PaperHarvester()
    stats = harvester.get_stats()
    
    console.print(Panel("[bold]Paper Harvester Statistics[/]", title="📊 Stats"))
    
    # Store stats
    store = stats["store"]
    console.print("\n[bold]Storage:[/]")
    console.print(f"  Total papers: {store['total_papers']}")
    console.print(f"  With full text: {store['with_full_text']}")
    console.print(f"  With PDF: {store['with_pdf']}")
    
    # Size
    db_size_mb = store['db_size_bytes'] / 1024 / 1024
    pdf_size_mb = store['pdf_size_bytes'] / 1024 / 1024
    console.print(f"  Database size: {db_size_mb:.1f} MB")
    console.print(f"  PDF storage: {pdf_size_mb:.1f} MB")
    
    # Status breakdown
    console.print("\n[bold]By Status:[/]")
    for status, count in store.get('status_counts', {}).items():
        console.print(f"  {status}: {count}")
    
    # Citation graph
    graph = stats["citation_graph"]
    console.print("\n[bold]Citation Graph:[/]")
    console.print(f"  Papers: {graph['num_papers']}")
    console.print(f"  Citations: {graph['num_citations']}")
    console.print(f"  Density: {graph['density']:.4f}")
    
    # Config
    config = stats["config"]
    console.print("\n[bold]Configuration:[/]")
    console.print(f"  Enabled sources: {', '.join(config['enabled_sources'])}")
    console.print(f"  RSS feeds: {config['rss_feeds']}")


@cli.command()
@click.option("--source", "-s", default="papers_with_code", help="Source for trending")
@click.option("--limit", "-n", default=20, help="Number of papers")
def trending(source: str, limit: int):
    """Get trending papers.
    
    Examples:
        paper_harvester trending
        paper_harvester trending -s huggingface -n 30
    """
    console.print(Panel(
        f"[bold blue]Fetching trending papers from {source}[/]",
        title="📈 Trending"
    ))
    
    try:
        source_type = SourceType(source.lower())
    except ValueError:
        console.print(f"[red]Unknown source: {source}[/]")
        return
    
    async def run():
        async with PaperHarvester() as harvester:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                progress.add_task("Fetching...", total=None)
                
                result = await harvester.harvest_trending(
                    source=source_type,
                    limit=limit,
                )
            
            console.print(f"\n[green]✓[/] Got {len(result.papers)} trending papers\n")
            
            table = Table(show_header=True)
            table.add_column("#", width=3)
            table.add_column("Title", max_width=50)
            table.add_column("Code")
            table.add_column("Stars")
            
            for i, paper in enumerate(result.papers[:limit], 1):
                stars = getattr(paper, '_github_stars', '-')
                table.add_row(
                    str(i),
                    paper.title[:50] + "..." if len(paper.title) > 50 else paper.title,
                    "✓" if paper.metadata.has_code else "-",
                    str(stars) if stars != '-' else "-",
                )
            
            console.print(table)
    
    asyncio.run(run())


def main():
    """Main entry point."""
    cli()


if __name__ == "__main__":
    main()
