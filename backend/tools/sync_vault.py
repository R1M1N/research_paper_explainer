import logging
import sys
from pathlib import Path

# Set up paths
PROJECT_ROOT = Path("/home/siya/Documents/native/linux/projects/research_paper_explainer")
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.tools.evidence_vault import EvidenceVault

logging.basicConfig(level=logging.INFO, format='%(asctime)s - 🏛️  VAULT-SYNC - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def sync_vault():
    logger.info("Starting Evidence Vault Synchronization...")
    
    vault = EvidenceVault(vault_root=PROJECT_ROOT / "zenith_output")
    
    # Force a rebuild of the manifest
    logger.info(f"Current manifest has {len(vault._manifest)} records.")
    logger.info("Scanning filesystem and rebuilding manifest...")
    
    vault._rebuild_manifest()
    
    logger.info(f"Sync complete. New manifest has {len(vault._manifest)} records (matched to files on disk).")

if __name__ == "__main__":
    sync_vault()
