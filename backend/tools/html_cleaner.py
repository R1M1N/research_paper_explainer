"""
HTML Cleaner — Shared Pre-Processing Utility

Used by both ReaderLM (HTML→Markdown) and Schematron (HTML→JSON).
Provides two cleaning strategies:
  1. regex_clean()  — Lightweight, matches ReaderLM-v2 training data
  2. lxml_clean()   — Heavy, matches Schematron training data (uses lxml)
  3. clean_html()   — Auto-selects the best strategy

References:
  - ReaderLM-v2:  https://huggingface.co/jinaai/ReaderLM-v2
  - Schematron-3B: https://huggingface.co/inference-net/Schematron-3B
"""

import re
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# ─── Regex Patterns (from ReaderLM-v2 official docs) ─────────────────────
SCRIPT_PATTERN = r"<[ ]*script.*?\/[ ]*script[ ]*>"
STYLE_PATTERN = r"<[ ]*style.*?\/[ ]*style[ ]*>"
META_PATTERN = r"<[ ]*meta.*?>"
COMMENT_PATTERN = r"<[ ]*!--.*?--[ ]*>"
LINK_PATTERN = r"<[ ]*link.*?>"
BASE64_IMG_PATTERN = r'<img[^>]+src="data:image/[^;]+;base64,[^"]+\"[^>]*>'
SVG_PATTERN = r"(<svg[^>]*>)(.*?)(</svg>)"
NOSCRIPT_PATTERN = r"<[ ]*noscript.*?\/[ ]*noscript[ ]*>"
HEADER_PATTERN = r"<[ ]*header.*?\/[ ]*header[ ]*>"
FOOTER_PATTERN = r"<[ ]*footer.*?\/[ ]*footer[ ]*>"
NAV_PATTERN = r"<[ ]*nav.*?\/[ ]*nav[ ]*>"

# Additional noise patterns
EMPTY_LINES_PATTERN = r"\n\s*\n\s*\n+"  # Collapse 3+ empty lines to 2


def replace_svg(html: str, new_content: str = "this is a placeholder") -> str:
    """Replace SVG content with placeholder text (keeps the <svg> tags)."""
    return re.sub(
        SVG_PATTERN,
        lambda match: f"{match.group(1)}{new_content}{match.group(3)}",
        html,
        flags=re.DOTALL,
    )


def replace_base64_images(html: str, new_image_src: str = "#") -> str:
    """Replace base64-encoded images with simple placeholders."""
    return re.sub(BASE64_IMG_PATTERN, f'<img src="{new_image_src}"/>', html)


def regex_clean(
    html: str,
    clean_svg: bool = True,
    clean_base64: bool = True,
    clean_nav: bool = False,
    clean_header_footer: bool = False,
) -> str:
    """
    Lightweight regex-based HTML cleaning.
    Matches the ReaderLM-v2 training data preprocessing.

    Removes: scripts, styles, meta tags, comments, link tags.
    Optionally removes: SVGs, base64 images, nav, header/footer.

    Args:
        html: Raw HTML string
        clean_svg: Replace SVG content with placeholder
        clean_base64: Replace base64 images with placeholder
        clean_nav: Remove <nav> elements
        clean_header_footer: Remove <header> and <footer> elements

    Returns:
        Cleaned HTML string
    """
    if not html or not html.strip():
        return ""

    flags = re.IGNORECASE | re.MULTILINE | re.DOTALL

    # Core cleaning (always applied)
    html = re.sub(SCRIPT_PATTERN, "", html, flags=flags)
    html = re.sub(STYLE_PATTERN, "", html, flags=flags)
    html = re.sub(META_PATTERN, "", html, flags=flags)
    html = re.sub(COMMENT_PATTERN, "", html, flags=flags)
    html = re.sub(LINK_PATTERN, "", html, flags=flags)
    html = re.sub(NOSCRIPT_PATTERN, "", html, flags=flags)

    # Optional cleaning
    if clean_svg:
        html = replace_svg(html)
    if clean_base64:
        html = replace_base64_images(html)
    if clean_nav:
        html = re.sub(NAV_PATTERN, "", html, flags=flags)
    if clean_header_footer:
        html = re.sub(HEADER_PATTERN, "", html, flags=flags)
        html = re.sub(FOOTER_PATTERN, "", html, flags=flags)

    # Collapse excessive whitespace
    html = re.sub(EMPTY_LINES_PATTERN, "\n\n", html)

    return html.strip()


def lxml_clean(html: str) -> str:
    """
    Heavy lxml-based HTML cleaning.
    Matches the Schematron training data preprocessing.

    Uses lxml.html.clean.Cleaner to strip scripts, javascript,
    styles, inline styles while preserving safe content structure.

    Falls back to regex_clean() if lxml is not installed.

    Args:
        html: Raw HTML string

    Returns:
        Cleaned HTML string
    """
    if not html or not html.strip():
        return ""

    try:
        from lxml.html.clean import Cleaner
        import lxml.html as LH

        cleaner = Cleaner(
            scripts=True,
            javascript=True,
            style=True,
            inline_style=True,
            safe_attrs_only=False,
        )

        doc = LH.fromstring(html)
        cleaned = cleaner.clean_html(doc)
        return LH.tostring(cleaned, encoding="unicode")

    except ImportError:
        logger.warning("lxml not installed — falling back to regex HTML cleaning")
        return regex_clean(html)
    except Exception as e:
        logger.warning(f"lxml cleaning failed ({e}) — falling back to regex")
        return regex_clean(html)


def clean_html(
    html: str,
    strategy: str = "auto",
    clean_svg: bool = True,
    clean_base64: bool = True,
    clean_nav: bool = False,
    clean_header_footer: bool = False,
) -> str:
    """
    Universal HTML cleaner — auto-selects the best strategy.

    Args:
        html: Raw HTML string
        strategy: 'auto', 'regex', or 'lxml'
            - 'auto': tries lxml first, falls back to regex
            - 'regex': lightweight regex-only (ReaderLM style)
            - 'lxml': heavy lxml-based (Schematron style)
        clean_svg: Replace SVG content
        clean_base64: Replace base64 images
        clean_nav: Remove <nav> elements
        clean_header_footer: Remove <header>/<footer> elements

    Returns:
        Cleaned HTML string
    """
    if not html or not html.strip():
        return ""

    if strategy == "regex":
        return regex_clean(html, clean_svg, clean_base64, clean_nav, clean_header_footer)
    elif strategy == "lxml":
        return lxml_clean(html)
    else:
        # Auto: try lxml, fallback to regex
        try:
            import lxml  # noqa: F401
            return lxml_clean(html)
        except ImportError:
            return regex_clean(html, clean_svg, clean_base64, clean_nav, clean_header_footer)


def truncate_html(html: str, max_tokens: int = 16000, chars_per_token: float = 3.5) -> str:
    """
    Truncate HTML to fit within a model's context window.

    ReaderLM-v2 supports ~256K tokens but in practice 16K-32K is optimal.
    Schematron works best under 8K tokens of HTML.

    Args:
        html: Cleaned HTML string
        max_tokens: Maximum token budget for the HTML content
        chars_per_token: Rough character-to-token ratio

    Returns:
        Truncated HTML string
    """
    max_chars = int(max_tokens * chars_per_token)
    if len(html) <= max_chars:
        return html

    logger.warning(
        f"HTML truncated from {len(html)} to {max_chars} chars "
        f"(~{max_tokens} tokens)"
    )
    return html[:max_chars]


def extract_body_content(html: str) -> str:
    """
    Extract only the <body> content from a full HTML document.
    Falls back to returning the full HTML if no <body> tag is found.

    Args:
        html: Full HTML document

    Returns:
        Body content string (without <body> tags themselves)
    """
    body_match = re.search(
        r"<body[^>]*>(.*)</body>",
        html,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if body_match:
        return body_match.group(1).strip()
    return html
