import os
import re
import logging
import asyncio
from typing import List, Dict, Any, Optional, Union
from pathlib import Path

# Configure Cognee to use local models
os.environ["LLM_PROVIDER"] = "ollama"
os.environ["LLM_MODEL"] = "deepseek-r1:14b"
os.environ["LLM_ENDPOINT"] = "http://localhost:11434"
os.environ["LLM_API_KEY"] = "ollama"
os.environ["EMBEDDING_PROVIDER"] = "ollama"
os.environ["EMBEDDING_MODEL"] = "qwen3-embedding:0.6b"
os.environ["EMBEDDING_ENDPOINT"] = "http://localhost:11434"
os.environ["EMBEDDING_API_KEY"] = "ollama"
os.environ["EMBEDDING_DIMENSIONS"] = "1024"
os.environ["HUGGINGFACE_TOKENIZER"] = "Qwen/Qwen2.5-7B" # Common tokenizer compatible with Qwen

import cognee
from pydantic import BaseModel

logger = logging.getLogger(__name__)

class RepoMetadata(BaseModel):
    owner: str
    name: str
    description: str
    language: str
    score: int
    local_path: Optional[str] = None

class RepositoryMapper:
    """Parses worthy_repos.md and maps them to metadata objects."""
    
    def __init__(self, file_path: str):
        self.file_path = Path(file_path)
        self.repos: List[RepoMetadata] = []

    def parse(self) -> List[RepoMetadata]:
        if not self.file_path.exists():
            logger.error(f"Repos file not found: {self.file_path}")
            return []

        content = self.file_path.read_text()
        # Pattern match: ## owner / name (Score: X)\n**Desc:** ...\n**Lang:** ...
        # Updated regex to handle multiline descriptions and varying whitespace
        pattern = r"## (.*?) / (.*?) \(Score: (\d+)\)\s+\*\*Desc:\*\* (.*?)\s+\*\*Lang:\*\* (.*?)(?=\n##|\Z)"
        matches = re.finditer(pattern, content, re.MULTILINE | re.DOTALL)
        
        seen = set()
        for match in matches:
            owner, name, score, desc, lang = match.groups()
            repo_id = f"{owner}/{name}".strip()
            
            if repo_id in seen:
                continue
            seen.add(repo_id)
            
            self.repos.append(RepoMetadata(
                owner=owner.strip(),
                name=name.strip(),
                score=int(score),
                description=desc.strip(),
                language=lang.strip()
            ))
        
        logger.info(f"Parsed {len(self.repos)} unique repositories from {self.file_path.name}")
        return self.repos

class CodeArchaeologist:
    """Graph-RAG explorer for local repositories using Cognee."""
    
    def __init__(self, repos_file: str = "worthy_repos.md"):
        self.mapper = RepositoryMapper(repos_file)
        self.repos = self.mapper.parse()
        self.indexed_repos = set()
        
    async def index_metadata_only(self):
        """Build the high-level map by indexing repository descriptions."""
        logger.info("Building the Cognee Knowledge Map (Descriptions only)...")
        
        for repo in self.repos:
            text = f"Repository: {repo.owner}/{repo.name}\n"
            text += f"Language: {repo.language}\n"
            text += f"Description: {repo.description}\n"
            text += f"Implementation Score: {repo.score}"
            
            # Cognee add accepts raw strings
            await cognee.add(text, dataset_name="repo_map")
            
        await cognee.cognify(["repo_map"])
        logger.info("Cognee Knowledge Map built successfully.")

    async def search(self, query: str) -> List[Dict[str, Any]]:
        """Search across the knowledge graph."""
        try:
            # Cognee search returns results based on the graph
            results = await cognee.search(query)
            return results
        except Exception as e:
            logger.error(f"Cognee search failed: {e}")
            return []

    async def deep_scan_repo(self, repo_id: str, repo_path: str):
        """Lazy indexing: Perform deep Graph-RAG on a specific repo when needed."""
        if repo_id in self.indexed_repos:
            return
            
        logger.info(f"Deep Scanning repository: {repo_id} at {repo_path}")
        path = Path(repo_path)
        if not path.exists():
            logger.warning(f"Repo path does not exist: {repo_path}")
            return

        # Add all source files to cognee
        code_extensions = {".py", ".js", ".ts", ".go", ".c", ".cpp", ".h", ".rs"}
        
        files_to_add = []
        for file_path in path.rglob("*"):
            if file_path.suffix in code_extensions and "/." not in str(file_path):
                files_to_add.append(str(file_path))
        
        if files_to_add:
            dataset = f"repo_source_{repo_id.replace('/', '_')}"
            await cognee.add(files_to_add, dataset_name=dataset)
            await cognee.cognify([dataset])
            self.indexed_repos.add(repo_id)
            logger.info(f"Successfully cognified {len(files_to_add)} files for {repo_id}")

    async def get_implementation_details(self, concept: str) -> str:
        """Find implementation 'Ingredients' for a specific research concept."""
        # Querying the knowledge graph for concepts
        results = await self.search(concept)
        
        summary = f"Code-Archaeologist Insights for '{concept}':\n"
        if not results:
            return summary + "No direct implementation details found in local repositories."
            
        for i, res in enumerate(results[:5]):
            summary += f"{i+1}. {res}\n"
            
        return summary

if __name__ == "__main__":
    # Test run
    logging.basicConfig(level=logging.INFO)
    async def test():
        arch = CodeArchaeologist()
        await arch.index_metadata_only()
        results = await arch.search("Which repos mention MCTS?")
        print(f"Search Results: {results}")
        
    asyncio.run(test())
