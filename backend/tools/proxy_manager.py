"""
Proxy Manager - IP Rotation for Web Scraping

Provides proxy rotation to avoid IP bans during scraping.

Three proxy sources:
  1. ProtonVPN CLI — via SOCKS5 (if installed and authenticated)
  2. Free proxy list — scraped from public lists (unreliable but free)
  3. Direct connection — no proxy (fallback)

Usage:
    manager = ProxyManager()
    proxy = manager.get_proxy()  # Returns best available proxy
    
    # In requests:
    requests.get(url, proxies=proxy)
    
    # In Playwright:
    browser.new_context(proxy={"server": proxy["http"]})
"""

import logging
import os
import subprocess
import random
import time
import requests
from typing import Optional, Dict, List
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class ProxyInfo:
    """Information about a proxy."""
    protocol: str       # "http", "socks5"
    host: str
    port: int
    source: str         # "protonvpn", "free_list", "direct"
    last_tested: float = 0.0
    is_working: bool = True
    fail_count: int = 0
    
    @property
    def url(self) -> str:
        return f"{self.protocol}://{self.host}:{self.port}"
    
    def as_requests_proxy(self) -> Dict[str, str]:
        """Format for requests library."""
        return {"http": self.url, "https": self.url}
    
    def as_playwright_proxy(self) -> Dict[str, str]:
        """Format for Playwright."""
        return {"server": self.url}


class ProxyManager:
    """
    Manages a pool of proxies with automatic rotation and health checking.
    
    Priority:
    1. ProtonVPN SOCKS5 (most reliable, if installed)
    2. Free proxy pool (unreliable, but no cost)
    3. No proxy / direct (fallback)
    """
    
    # Public free proxy list URLs
    FREE_PROXY_SOURCES = [
        "https://api.proxyscrape.com/v2/?request=displayproxies&protocol=http&timeout=5000&country=all&ssl=yes&anonymity=all",
        "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt",
    ]
    
    def __init__(
        self,
        protonvpn_enabled: bool = True,
        free_proxies_enabled: bool = True,
        proxy_test_url: str = "https://httpbin.org/ip",
        max_free_proxies: int = 20,
    ):
        self.protonvpn_enabled = protonvpn_enabled
        self.free_proxies_enabled = free_proxies_enabled
        self.proxy_test_url = proxy_test_url
        self.max_free_proxies = max_free_proxies
        
        self._proxy_pool: List[ProxyInfo] = []
        self._current_index = 0
        self._protonvpn_connected = False
        
    def get_proxy(self, force_refresh: bool = False) -> Optional[Dict[str, str]]:
        """
        Get the best available proxy.
        
        Returns:
            Dict formatted for requests library, or None for direct connection
        """
        if force_refresh or not self._proxy_pool:
            self._build_pool()
        
        # Filter to working proxies
        working = [p for p in self._proxy_pool if p.is_working]
        
        if not working:
            logger.warning("No working proxies available — using direct connection")
            return None
        
        # Round-robin selection
        proxy = working[self._current_index % len(working)]
        self._current_index += 1
        
        logger.info(f"Using proxy: {proxy.url} (source: {proxy.source})")
        return proxy.as_requests_proxy()
    
    def get_playwright_proxy(self) -> Optional[Dict[str, str]]:
        """Get proxy formatted for Playwright browser context."""
        proxy_dict = self.get_proxy()
        if proxy_dict:
            return {"server": proxy_dict.get("http", proxy_dict.get("https", ""))}
        return None
    
    def mark_failed(self, proxy_url: str):
        """Mark a proxy as failed (for automatic removal)."""
        for proxy in self._proxy_pool:
            if proxy.url == proxy_url:
                proxy.fail_count += 1
                if proxy.fail_count >= 3:
                    proxy.is_working = False
                    logger.info(f"Proxy disabled after 3 failures: {proxy.url}")
                break
    
    def _build_pool(self):
        """Build the proxy pool from all available sources."""
        self._proxy_pool = []
        
        # 1. ProtonVPN
        if self.protonvpn_enabled:
            vpn_proxy = self._get_protonvpn_proxy()
            if vpn_proxy:
                self._proxy_pool.append(vpn_proxy)
        
        # 2. Free proxy list
        if self.free_proxies_enabled:
            free_proxies = self._fetch_free_proxies()
            self._proxy_pool.extend(free_proxies[:self.max_free_proxies])
        
        logger.info(f"Proxy pool built: {len(self._proxy_pool)} proxies available")
    
    def _get_protonvpn_proxy(self) -> Optional[ProxyInfo]:
        """Check if ProtonVPN CLI is available and get SOCKS5 proxy."""
        try:
            # Check if protonvpn-cli is installed
            result = subprocess.run(
                ["protonvpn-cli", "status"],
                capture_output=True, text=True, timeout=5
            )
            
            if "Connected" in result.stdout:
                self._protonvpn_connected = True
                # ProtonVPN provides SOCKS5 on localhost:1080 when configured
                proxy = ProxyInfo(
                    protocol="socks5",
                    host="127.0.0.1",
                    port=1080,
                    source="protonvpn",
                    last_tested=time.time(),
                )
                logger.info("ProtonVPN SOCKS5 proxy available")
                return proxy
            else:
                logger.info("ProtonVPN not connected — skipping")
                return None
                
        except FileNotFoundError:
            logger.debug("ProtonVPN CLI not installed")
            return None
        except subprocess.TimeoutExpired:
            logger.debug("ProtonVPN CLI timed out")
            return None
        except Exception as e:
            logger.debug(f"ProtonVPN check failed: {e}")
            return None
    
    def _fetch_free_proxies(self) -> List[ProxyInfo]:
        """Fetch proxies from free public lists."""
        proxies = []
        
        for source_url in self.FREE_PROXY_SOURCES:
            try:
                resp = requests.get(source_url, timeout=10)
                if resp.status_code != 200:
                    continue
                
                for line in resp.text.strip().split('\n'):
                    line = line.strip()
                    if ':' in line:
                        parts = line.split(':')
                        if len(parts) == 2:
                            host, port_str = parts
                            try:
                                port = int(port_str)
                                proxies.append(ProxyInfo(
                                    protocol="http",
                                    host=host,
                                    port=port,
                                    source="free_list",
                                ))
                            except ValueError:
                                continue
                
                if proxies:
                    break  # Got enough from first source
                    
            except Exception as e:
                logger.debug(f"Free proxy fetch failed from {source_url}: {e}")
                continue
        
        # Shuffle for randomness
        random.shuffle(proxies)
        
        logger.info(f"Fetched {len(proxies)} free proxies")
        return proxies
    
    def test_proxy(self, proxy: ProxyInfo) -> bool:
        """Test if a proxy is working."""
        try:
            resp = requests.get(
                self.proxy_test_url,
                proxies=proxy.as_requests_proxy(),
                timeout=5,
            )
            if resp.status_code == 200:
                proxy.is_working = True
                proxy.last_tested = time.time()
                proxy.fail_count = 0
                return True
        except Exception:
            pass
        
        proxy.is_working = False
        proxy.fail_count += 1
        return False
    
    def test_all(self) -> Dict[str, int]:
        """Test all proxies in the pool and return stats."""
        if not self._proxy_pool:
            self._build_pool()
        
        working = 0
        failed = 0
        
        for proxy in self._proxy_pool:
            if self.test_proxy(proxy):
                working += 1
            else:
                failed += 1
        
        stats = {"working": working, "failed": failed, "total": len(self._proxy_pool)}
        logger.info(f"Proxy test results: {stats}")
        return stats
    
    def connect_protonvpn(self, server: str = "fastest") -> bool:
        """
        Connect to ProtonVPN.
        
        Args:
            server: "fastest", "random", or country code like "US", "NL"
            
        Returns:
            True if connection successful
        """
        try:
            cmd = ["protonvpn-cli", "connect"]
            if server == "fastest":
                cmd.append("--fastest")
            elif server == "random":
                cmd.append("--random")
            else:
                cmd.extend(["--cc", server])
            
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            
            if result.returncode == 0:
                self._protonvpn_connected = True
                logger.info(f"ProtonVPN connected: {server}")
                # Rebuild pool with new VPN proxy
                self._build_pool()
                return True
            else:
                logger.error(f"ProtonVPN connect failed: {result.stderr}")
                return False
                
        except Exception as e:
            logger.error(f"ProtonVPN connect error: {e}")
            return False
    
    def disconnect_protonvpn(self) -> bool:
        """Disconnect from ProtonVPN."""
        try:
            result = subprocess.run(
                ["protonvpn-cli", "disconnect"],
                capture_output=True, text=True, timeout=10
            )
            self._protonvpn_connected = False
            return result.returncode == 0
        except Exception as e:
            logger.error(f"ProtonVPN disconnect error: {e}")
            return False


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    manager = ProxyManager()
    
    # Test pool building
    proxy = manager.get_proxy()
    if proxy:
        print(f"Got proxy: {proxy}")
    else:
        print("No proxy available — direct connection")
    
    # Show stats
    stats = manager.test_all()
    print(f"Proxy stats: {stats}")
