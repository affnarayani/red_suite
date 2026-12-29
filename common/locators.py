"""Locator book: resolves locators as primary -> fallbacks.

Locator files live in locators/<name>.txt. Each line is:

    variable_name = <playwright expression> :: primary|fallback

The first line for a variable is the primary; following lines are fallbacks.
Blank lines and lines starting with '#' are ignored. The ":: primary|fallback"
marker is optional and used only for readability.
"""
import json
import re

from .config import CONFIG
from .paths import LOCATORS_DIR


def _read_locator_lines(file_path):
    if not file_path.exists():
        return []
    with open(file_path, "r", encoding="utf-8") as f:
        return f.readlines()


def _expr_from_line(line):
    """Return (variable, expression) for a locator line, else (None, None).

    Only a trailing ':: primary' / ':: fallback' marker is stripped, so '::'
    sequences inside expressions (for example XPath 'ancestor-or-self::') are
    preserved.
    """
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        return None, None
    marker = re.search(r"\s*::\s*(primary|fallback)\s*$", stripped, re.IGNORECASE)
    if marker:
        stripped = stripped[: marker.start()].strip()
    if "=" not in stripped:
        return None, None
    var, expr = stripped.split("=", 1)
    var = var.strip()
    expr = expr.strip()
    if not var or not expr:
        return None, None
    return var, expr


class LocatorBook:
    def __init__(self, name, page):
        self.name = name
        self.file_path = LOCATORS_DIR / f"{name}.txt"
        self.page = page
        self._map = self._load()
        self._last_index = None

    def _load(self):
        if not self.file_path.exists():
            raise FileNotFoundError(f"Locator file not found: {self.file_path}")
        mapping = {}
        for line in _read_locator_lines(self.file_path):
            var, expr = _expr_from_line(line)
            if var is None:
                continue
            mapping.setdefault(var, []).append(expr)
        return mapping

    def _eval(self, expr):
        return eval(expr, {"page": self.page, "re": re, "__builtins__": {}})

    # -- resolution --------------------------------------------------------
    def resolve_quick(self, var):
        """Instant check only (no waiting). Returns a visible Locator or None."""
        for i, expr in enumerate(self._map.get(var, [])):
            try:
                loc = self._eval(expr)
                if loc.count() > 0 and loc.first.is_visible():
                    self._last_index = i
                    return loc.first
            except Exception:
                continue
        return None

    def resolve(self, var, timeout_ms=None):
        """Return a visible Locator (primary first, then fallbacks) or None.

        Uses instant count()/is_visible() checks first, then a short visibility
        wait for dynamic elements. No long timeouts are spent per fallback.
        """
        if timeout_ms is None:
            timeout_ms = CONFIG.get("locator_check_timeout_ms", 1500)

        # Pass 1: instant checks (no waiting).
        loc = self.resolve_quick(var)
        if loc is not None:
            return loc

        # Pass 2: short visibility wait for dynamic elements.
        for i, expr in enumerate(self._map.get(var, [])):
            try:
                loc = self._eval(expr)
                if loc.count() == 0:
                    continue
                loc.first.wait_for(state="visible", timeout=timeout_ms)
                self._last_index = i
                return loc.first
            except Exception:
                continue
        return None

    # -- public actions ----------------------------------------------------
    def click(self, var, purpose):
        loc = self.resolve(var)
        if loc is not None:
            loc.click()
            return True
        print(f"[ERROR] Could not locate/click '{var}' ({purpose})", flush=True)
        raise RuntimeError(f"Locator action failed: click '{var}' ({purpose})")

    def fill(self, var, value, purpose):
        loc = self.resolve(var)
        if loc is not None:
            try:
                loc.click()
                self.page.keyboard.press("Control+A")
                self.page.keyboard.press("Delete")
                self.page.keyboard.insert_text(value)
                return True
            except Exception:
                # Never leak the filled value (prompt/history) in the console.
                print(f"[ERROR] Could not fill '{var}' ({purpose})", flush=True)
                raise RuntimeError(f"Locator action failed: fill '{var}' ({purpose})") from None
        print(f"[ERROR] Could not locate/fill '{var}' ({purpose})", flush=True)
        raise RuntimeError(f"Locator action failed: fill '{var}' ({purpose})")

    def type_human(self, var, text, purpose):
        from .browser import human_type

        loc = self.resolve(var)
        if loc is not None:
            loc.click()
            human_type(self.page, text)
            return True
        print(f"[ERROR] Could not locate/type into '{var}' ({purpose})", flush=True)
        raise RuntimeError(f"Locator action failed: type into '{var}' ({purpose})")

    def inner_text(self, var, purpose):
        loc = self.resolve(var)
        if loc is not None:
            return loc.inner_text()
        return ""

    def is_visible(self, var, purpose=None):
        loc = self.resolve(var)
        if loc is not None:
            return True
        return False

    def raw(self, var, index=0):
        """Return the unevaluated Locator for the primary/backup expression.

        Useful for generic scans (for example .all()) where the caller needs the
        full multi-match locator instead of a single resolved element.
        """
        exprs = self._map.get(var, [])
        if index >= len(exprs):
            return None
        try:
            return self._eval(exprs[index])
        except Exception:
            return None
