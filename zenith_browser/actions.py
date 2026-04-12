"""
Zenith Browser Agent — Unified Action System
=============================================
Parses model output (any format) into standardized actions,
then executes them on the browser. Handles MAI-UI, GELab,
Qwen3-VL, and Fara output formats.
"""

import re
import json
from dataclasses import dataclass
from typing import Optional, List, Tuple
from enum import Enum


class ActionType(Enum):
    CLICK = "click"
    TYPE = "type"
    SCROLL = "scroll"
    WAIT = "wait"
    GOTO = "goto"
    GO_BACK = "go_back"
    PRESS_KEY = "press_key"
    COMPLETE = "complete"
    ANSWER = "answer"
    UNKNOWN = "unknown"


@dataclass
class ParsedAction:
    """A standardized action parsed from any model output."""
    action_type: ActionType
    coordinates: Optional[Tuple[float, float]] = None  # Normalized 0-1000
    text: Optional[str] = None
    direction: Optional[str] = None  # "up" or "down"
    url: Optional[str] = None
    key: Optional[str] = None
    element_index: Optional[int] = None  # DOM element index for click-by-index
    raw_output: str = ""
    confidence: float = 1.0

    def __repr__(self):
        parts = [f"Action({self.action_type.value}"]
        if self.coordinates:
            parts.append(f" coords={self.coordinates}")
        if self.text:
            parts.append(f" text='{self.text[:50]}'")
        if self.direction:
            parts.append(f" dir={self.direction}")
        if self.url:
            parts.append(f" url={self.url[:50]}")
        parts.append(")")
        return "".join(parts)


class ActionParser:
    """
    Universal action parser. Handles output from:
    - MAI-UI: <tool_call>{"name":"action","arguments":{"action":"click","coordinate":[x,y]}}</tool_call>
    - GELab:  action:CLICK\tpoint:x,y
    - Qwen3-VL: ACTION: CLICK: (x, y) or SCROLL: down
    - Fara:   left_click(x, y) or type("text") or scroll(direction)
    """

    @staticmethod
    def parse(raw_output: str) -> ParsedAction:
        """Parse model output into a standardized ParsedAction."""
        raw = raw_output.strip()

        # Try each format in order of specificity
        result = (
            ActionParser._parse_mai_ui(raw) or
            ActionParser._parse_gelab(raw) or
            ActionParser._parse_fara(raw) or
            ActionParser._parse_qwen3(raw) or
            ActionParser._parse_generic(raw)
        )
        
        if result:
            result.raw_output = raw
            return result

        return ParsedAction(
            action_type=ActionType.UNKNOWN,
            raw_output=raw,
            confidence=0.0,
        )

    # ─── MAI-UI Format ─────────────────────────────────────────

    @staticmethod
    def _parse_mai_ui(raw: str) -> Optional[ParsedAction]:
        """Parse MAI-UI <tool_call> JSON format."""
        if "<tool_call>" not in raw:
            return None

        try:
            tool_json_str = raw.split("<tool_call>")[1].split("</tool_call>")[0].strip()
            # Remove markdown code fences if present
            tool_json_str = re.sub(r'^```json\n?', '', tool_json_str)
            tool_json_str = re.sub(r'\n?```$', '', tool_json_str)
            
            tool_data = json.loads(tool_json_str)
            args = tool_data.get("arguments", {})
            action = args.get("action", "").lower()

            if action in ("click", "left_click"):
                # Check for index first
                if "element_index" in args:
                    return ParsedAction(
                        action_type=ActionType.CLICK,
                        element_index=int(args["element_index"]),
                    )
                # Check for coordinate or point
                coords = args.get("coordinate") or args.get("point") or [500, 500]
                return ParsedAction(
                    action_type=ActionType.CLICK,
                    coordinates=(float(coords[0]), float(coords[1])),
                )
            elif action == "type":
                res = ParsedAction(
                    action_type=ActionType.TYPE,
                    text=args.get("text", ""),
                )
                if "element_index" in args:
                    res.element_index = int(args["element_index"])
                elif "coordinate" in args or "point" in args:
                    coords = args.get("coordinate") or args.get("point")
                    res.coordinates = (float(coords[0]), float(coords[1]))
                return res
            elif action in ("swipe", "scroll"):
                return ParsedAction(
                    action_type=ActionType.SCROLL,
                    direction=args.get("direction", "down"),
                )
            elif action in ("goto", "visit_url", "web_search", "navigate"):
                url = args.get("url") or args.get("query") or args.get("text")
                return ParsedAction(
                    action_type=ActionType.GOTO,
                    url=url,
                )
            elif action == "wait":
                return ParsedAction(action_type=ActionType.WAIT)
            elif action == "terminate":
                return ParsedAction(
                    action_type=ActionType.COMPLETE,
                    text=args.get("status") or args.get("text") or "completed",
                )
            elif action == "answer":
                return ParsedAction(
                    action_type=ActionType.ANSWER,
                    text=args.get("text", ""),
                )
            elif action == "key":
                return ParsedAction(
                    action_type=ActionType.PRESS_KEY,
                    key=args.get("key", "Enter"),
                )
        except (json.JSONDecodeError, IndexError, KeyError):
            pass
        return None

    # ─── GELab Format ──────────────────────────────────────────

    @staticmethod
    def _parse_gelab(raw: str) -> Optional[ParsedAction]:
        """Parse GELab action:TYPE\tpoint:x,y format."""
        if "action:" not in raw or "\t" not in raw:
            return None

        try:
            # Extract action type
            action_match = re.search(r'action:(\w+)', raw)
            if not action_match:
                return None
            action = action_match.group(1).upper()

            if action == "CLICK":
                # Check for index: action:CLICK\tindex:5
                idx_match = re.search(r'index:(\d+)', raw)
                if idx_match:
                    return ParsedAction(
                        action_type=ActionType.CLICK,
                        element_index=int(idx_match.group(1)),
                    )
                point_match = re.search(r'point:(\d+),(\d+)', raw)
                if point_match:
                    return ParsedAction(
                        action_type=ActionType.CLICK,
                        coordinates=(float(point_match.group(1)), float(point_match.group(2))),
                    )
            elif action == "TYPE":
                val_match = re.search(r'value:(.*?)(?:\t|$)', raw)
                idx_match = re.search(r'index:(\d+)', raw)
                point_match = re.search(r'point:(\d+),(\d+)', raw)
                text = val_match.group(1) if val_match else ""
                
                res = ParsedAction(action_type=ActionType.TYPE, text=text)
                if idx_match:
                    res.element_index = int(idx_match.group(1))
                elif point_match:
                    res.coordinates = (float(point_match.group(1)), float(point_match.group(2)))
                return res
            elif action == "SCROLL":
                dir_match = re.search(r'direction:(\w+)', raw)
                return ParsedAction(
                    action_type=ActionType.SCROLL,
                    direction=dir_match.group(1) if dir_match else "down",
                )
            elif action == "COMPLETE":
                ret_match = re.search(r'return:(.*?)$', raw)
                return ParsedAction(
                    action_type=ActionType.COMPLETE,
                    text=ret_match.group(1) if ret_match else "",
                )
        except Exception:
            pass
        return None

    # ─── Fara Format ───────────────────────────────────────────

    @staticmethod
    def _parse_fara(raw: str) -> Optional[ParsedAction]:
        """Parse Fara left_click(x, y) / type("text") / scroll(dir) format."""
        
        # left_click(x, y)
        click_match = re.search(r'left_click\(\s*(\d+)\s*,\s*(\d+)\s*\)', raw)
        if click_match:
            return ParsedAction(
                action_type=ActionType.CLICK,
                coordinates=(float(click_match.group(1)), float(click_match.group(2))),
            )
        
        # type("text")
        type_match = re.search(r'type\(\s*["\'](.+?)["\']\s*\)', raw)
        if type_match:
            return ParsedAction(
                action_type=ActionType.TYPE,
                text=type_match.group(1),
            )
        
        # scroll(direction="down")
        scroll_match = re.search(r'scroll\(\s*(?:direction\s*=\s*)?["\']?(\w+)["\']?\s*\)', raw)
        if scroll_match:
            return ParsedAction(
                action_type=ActionType.SCROLL,
                direction=scroll_match.group(1),
            )
        
        # visit_url("url")
        url_match = re.search(r'visit_url\(\s*["\'](.+?)["\']\s*\)', raw)
        if url_match:
            return ParsedAction(
                action_type=ActionType.GOTO,
                url=url_match.group(1),
            )
        
        # history_back()
        if "history_back" in raw:
            return ParsedAction(action_type=ActionType.GO_BACK)
        
        # key("Escape")
        key_match = re.search(r'key\(\s*["\'](.+?)["\']\s*\)', raw)
        if key_match:
            return ParsedAction(
                action_type=ActionType.PRESS_KEY,
                key=key_match.group(1),
            )
        
        return None

    # ─── Qwen3-VL Format ──────────────────────────────────────

    @staticmethod
    def _parse_qwen3(raw: str) -> Optional[ParsedAction]:
        """Parse Qwen3-VL ACTION: CLICK: (x, y) format."""
        
        # CLICK: [5] or CLICK: index=5
        idx_match = re.search(r'CLICK[:\s]*\[?(\d+)\]?', raw, re.IGNORECASE)
        if idx_match and "point" not in raw.lower():
            return ParsedAction(
                action_type=ActionType.CLICK,
                element_index=int(idx_match.group(1)),
            )

        # Original qwen click
        click_match = re.search(r'(?:ACTION:\s*)?CLICK[:\s]*\(\s*(\d+)\s*,\s*(\d+)\s*\)', raw, re.IGNORECASE)
        if click_match:
            return ParsedAction(
                action_type=ActionType.CLICK,
                coordinates=(float(click_match.group(1)), float(click_match.group(2))),
            )
        
        # TYPE: [5] "text"
        type_idx_match = re.search(r'TYPE[:\s]*\[?(\d+)\]?\s*["\']?(.+?)["\']?$', raw, re.IGNORECASE)
        if type_idx_match:
            return ParsedAction(
                action_type=ActionType.TYPE,
                element_index=int(type_idx_match.group(1)),
                text=type_idx_match.group(2).strip(),
            )
        
        # TYPE: (x, y) "text"
        type_match = re.search(
            r'(?:ACTION:\s*)?TYPE[:\s]*(?:\(\s*\d+\s*,\s*\d+\s*\)\s*)?["\']?(.+?)["\']?$',
            raw, re.IGNORECASE | re.MULTILINE
        )
        if type_match and "CLICK" not in raw.upper().split("TYPE")[0]:
            return ParsedAction(
                action_type=ActionType.TYPE,
                text=type_match.group(1).strip(),
            )
        
        # SCROLL: down/up
        scroll_match = re.search(r'(?:ACTION:\s*)?SCROLL[:\s]*(\w+)', raw, re.IGNORECASE)
        if scroll_match:
            return ParsedAction(
                action_type=ActionType.SCROLL,
                direction=scroll_match.group(1).lower(),
            )
        
        # COMPLETE or DONE
        if re.search(r'\b(COMPLETE|DONE|FINISHED)\b', raw, re.IGNORECASE):
            return ParsedAction(
                action_type=ActionType.COMPLETE,
                text=raw,
            )
        
        return None

    # ─── Generic Fallback ──────────────────────────────────────

    @staticmethod
    def _parse_generic(raw: str) -> Optional[ParsedAction]:
        """Last-resort pattern matching for simplified outputs like '[5]'."""
        raw_lower = raw.lower().strip()
        
        # Bare index: [5] -> Click element 5
        bare_idx = re.match(r'^\[(\d+)\]$', raw)
        if bare_idx:
            return ParsedAction(
                action_type=ActionType.CLICK,
                element_index=int(bare_idx.group(1)),
                confidence=0.8,
            )

        # "click element 5"
        click_msg = re.search(r'click\s+(?:element\s+)?(?:#|\[)?(\d+)\]?', raw_lower)
        if click_msg:
            return ParsedAction(
                action_type=ActionType.CLICK,
                element_index=int(click_msg.group(1)),
                confidence=0.8,
            )
        
        # Traditional coordinate fallback
        coord_match = re.search(r'\(\s*(\d+)\s*,\s*(\d+)\s*\)', raw)
        if coord_match and ("click" in raw_lower or "tap" in raw_lower):
            return ParsedAction(
                action_type=ActionType.CLICK,
                coordinates=(float(coord_match.group(1)), float(coord_match.group(2))),
                confidence=0.5,
            )
        
        # "scroll down" or "scroll up"
        if "scroll" in raw_lower:
            direction = "up" if "up" in raw_lower else "down"
            return ParsedAction(
                action_type=ActionType.SCROLL,
                direction=direction,
                confidence=0.5,
            )
        
        return None


class ActionExecutor:
    """Executes ParsedActions on a BrowserController."""

    def __init__(self, browser):
        """
        Args:
            browser: BrowserController instance
        """
        self.browser = browser

    async def execute(self, action: ParsedAction) -> bool:
        """
        Execute a parsed action. Returns True if successful.
        """
        try:
            # CLICK: Index or Coordinates
            if action.action_type == ActionType.CLICK:
                if action.element_index is not None:
                    return await self.browser.click_element(action.element_index)
                if action.coordinates:
                    await self.browser.click_normalized(*action.coordinates)
                    return True

            # TYPE: Index or Coordinates
            elif action.action_type == ActionType.TYPE:
                if action.element_index is not None:
                    return await self.browser.type_into_element(action.element_index, action.text or "")
                if action.coordinates:
                    await self.browser.click_normalized(*action.coordinates)
                if action.text:
                    await self.browser.type_text(action.text)
                    return True

            # SCROLL: up/down
            elif action.action_type == ActionType.SCROLL:
                direction = action.direction or "down"
                await self.browser.scroll(direction)
                return True

            # GOTO: URL or Search
            elif action.action_type == ActionType.GOTO:
                if action.url:
                    # If it's a raw query, use search_url
                    if not (action.url.startswith("http") or "." in action.url):
                        await self.browser.search_url(action.url)
                    else:
                        await self.browser.goto(action.url)
                    return True

            # GO_BACK
            elif action.action_type == ActionType.GO_BACK:
                await self.browser.go_back()
                return True

            # PRESS_KEY
            elif action.action_type == ActionType.PRESS_KEY:
                key = action.key or "Enter"
                await self.browser.press_key(key)
                return True

            # WAIT
            elif action.action_type == ActionType.WAIT:
                import asyncio
                await asyncio.sleep(3)
                return True

            # TERMINATE / ANSWER
            elif action.action_type in (ActionType.COMPLETE, ActionType.ANSWER):
                return True  # Signal to stop

            return False
        except Exception as e:
            print(f"❌ Action execution error: {e}")
            return False
