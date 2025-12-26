from __future__ import annotations
import os
import re
import math
from datetime import datetime
from dateutil import parser as dateparser
import pytz

# calculator tools which will agent use
def calculator_tool(query: str) -> str:
    """
    Evaluate a math expression using Python's math (no builtins).
    Examples:
      2*(3+4)
      math.sqrt(16)
      (3**4)/6
    """
    allowed = {k: getattr(math, k) for k in dir(math) if not k.startswith("_")}
    allowed["__builtins__"] = {}
    try:
        value = eval(query, allowed, {})
        return str(value)
    except Exception as e:
        return f"Calculator error: {e}"

# Websearch tools
def web_search_tool(query: str, max_results: int = 5) -> str:
    """
    Use Tavily for quick web search results (title + URL + snippet).
    Set TAVILY_API_KEY in env.
    """
    from tavily import TavilyClient
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        return "WebSearch error: TAVILY_API_KEY not set."
    client = TavilyClient(api_key=api_key)
    try:
        res = client.search(query=query, max_results=max_results)
    except Exception as e:
        return f"WebSearch error: {e}"
    items = res.get("results", [])
    lines = []
    for i, it in enumerate(items, 1):
        title = it.get("title") or "Result"
        url = it.get("url") or ""
        snip = (it.get("content") or "").strip()
        if len(snip) > 280:
            snip = snip[:277] + "..."
        lines.append(f"{i}. {title}\n{url}\n{snip}")
    return "Web search results:\n" + ("\n\n".join(lines) if lines else "No results.")

# wekipedia tool
def wikipedia_tool(topic: str, sentences: int = 3) -> str:
    """
    Fetch a brief summary from Wikipedia.
    """
    import wikipedia
    try:
        summary = wikipedia.summary(topic, sentences=sentences, auto_suggest=True, redirect=True)
        return f"Wikipedia: {topic}\n{summary}"
    except Exception as e:
        return f"Wikipedia error: {e}"

# unit converter tool
def unit_converter_tool(query: str) -> str:
    """
    Convert common units. Examples:
      '38C to F', '100 F to C', '5 miles to km', '10 km to miles'
    """
    q = query.strip().lower().replace("°", "")
    m = re.match(r"([\-0-9\.]+)\s*([a-z]+)\s+to\s+([a-z]+)", q)
    if not m:
        return "Converter usage: '<value><unit> to <unit>' e.g., '38C to F', '5 miles to km'."
    val = float(m.group(1))
    src = m.group(2)
    dst = m.group(3)

    # temperature
    if src in ["c", "celsius"] and dst in ["f", "fahrenheit"]:
        return f"{val} °C = {val*9/5+32:.2f} °F"
    if src in ["f", "fahrenheit"] and dst in ["c", "celsius"]:
        return f"{val} °F = {(val-32)*5/9:.2f} °C"

    # distance
    if src in ["km", "kilometer", "kilometers"] and dst in ["miles", "mile", "mi"]:
        return f"{val} km = {val*0.621371:.4f} miles"
    if src in ["miles", "mile", "mi"] and dst in ["km", "kilometer", "kilometers"]:
        return f"{val} miles = {val/0.621371:.4f} km"

    return "Converter error: unsupported units."

# --- Date/Time helper ---
def datetime_tool(query: str = "", tz_name: str = "Asia/Kolkata") -> str:
    """
    Current date/time and simple countdown.
    Examples:
      ''  -> now in tz
      'days until 2025-12-01'
    """
    try:
        tz = pytz.timezone(tz_name)
    except Exception:
        tz = pytz.utc

    now = datetime.now(tz)
    q = (query or "").strip().lower()

    if q.startswith("days until"):
        # days until <date>
        try:
            target_str = q.replace("days until", "", 1).strip()
            target = dateparser.parse(target_str)
            target = tz.localize(target) if target.tzinfo is None else target.astimezone(tz)
            delta = target - now
            days = delta.total_seconds() / 86400
            return f"Days until {target.strftime('%Y-%m-%d %H:%M %Z')}: {days:.2f}"
        except Exception as e:
            return f"Date calc error: {e}"

    return f"Now: {now.strftime('%Y-%m-%d %H:%M:%S %Z')}"

# ----------------------------------------------------------------
# Simple helper to run tools by prefixes before LLM call
# ----------------------------------------------------------------
def run_prefixed_tools_if_any(user_text: str) -> list[str]:
    """
    Detect tool prefixes and return a list of 'system notes' to inject into history.
    Supported prefixes:
      calc: <expr>
      search: <query>
      wiki: <topic>
      convert: <expr>
      time: <query>   (or: date: / now:)
    """
    notes = []
    text = user_text.strip()

    def after(prefix: str) -> str | None:
        if text.lower().startswith(prefix):
            return text.split(":", 1)[1].strip() if ":" in text else ""
        return None

    expr = after("calc:")
    if expr is not None:
        notes.append(f"[Calculator]\n{expr} = {calculator_tool(expr)}")

    q = after("search:")
    if q is not None:
        notes.append(f"[WebSearch]\nQuery: {q}\n{web_search_tool(q)}")

    t = after("wiki:")
    if t is not None:
        notes.append(f"[Wikipedia]\nTopic: {t}\n{wikipedia_tool(t)}")

    conv = after("convert:")
    if conv is not None:
        notes.append(f"[Converter]\n{unit_converter_tool(conv)}")

    tm = after("time:") or after("date:") or after("now:")
    if tm is not None:
        notes.append(f"[Time]\n{datetime_tool(tm)}")

    return notes