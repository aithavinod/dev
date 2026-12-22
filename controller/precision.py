import re
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Request:
    kind: str
    target: str
    direction: str = "down"


def number(s):
    if s.isdecimal():
        return int(s) if len(s) <= 7 else 0
    words = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
    if s in words:
        return words.index(s)
    first, _, rest = s.replace("-", " ").partition(" ")
    tens = "twenty thirty forty fifty sixty seventy eighty ninety".split()
    if first in tens and (not rest or rest in words[1:10]):
        return 10 * (2 + tens.index(first)) + (words.index(rest) if rest else 0)
    return 0


def parse_scroll(text):
    s = " ".join(text.strip(" .!?").split())
    m = re.fullmatch(
        r"(?:please )?(?:scroll|move|go|show)(?: (up|down))?(?: (?:until|to|me|till))* (?:the )?(?:line|row)(?: number)? ([\w -]+?)(?: is (?:fully )?(?:visible|shown|on screen))?",
        s,
        re.I,
    )
    if m:
        n = number(m[2].lower())
        if n:
            return Request("line", str(n))
        return None
    m = re.fullmatch(
        r"(?:scroll|move)(?: (up|down))? (?:until|to|till) (?:the (?:text|words?) )?(.+?)(?: is (?:fully )?(?:visible|shown|on screen))?",
        s,
        re.I,
    )
    if m:
        term = m[2].strip(' "“”')
        if 0 < len(term) <= 100 and term.isprintable():
            return Request("text", term, (m[1] or "down").lower())
    m = re.fullmatch(
        r"scroll (up|down)(?: (?:by )?([\w -]+?)(?: times| notches| steps| lines)?)?", s.lower()
    )
    if m:
        count = 1 if m[2] in (None, "once") else number(m[2])
        if 1 <= count <= 30:
            return Request("steps", str(count), m[1])
    return None


def read(app, req):
    args = [
        str(Path(__file__).resolve().parents[1] / "build" / "FreefallView.exe"),
        app,
        req.kind,
        req.target,
    ]
    try:
        r = subprocess.run(args, capture_output=True, timeout=8, check=True)
        tag, a, b, count = r.stdout.decode().split()
        return tag, int(a), int(b), int(count)
    except (OSError, ValueError, subprocess.SubprocessError):
        raise RuntimeError(
            "Cannot verify the view. Use one visible window with one supported text editor."
        )


def precision(app, req, move, observe=read):
    seen = set()
    previous = None
    limit = int(req.target) if req.kind == "steps" else 30
    for step in range(limit + 1):
        if req.kind == "steps":
            if step == limit:
                return True
            direction = req.direction
        else:
            view = observe(app, req)
            tag, a, b, count = view
            if not tag or (req.kind == "line" and (a < 1 or b < a)):
                raise RuntimeError("Invalid visible range.")
            if previous and previous[0] != tag:
                raise RuntimeError("Target window changed.")
            if req.kind == "line":
                n = int(req.target)
                print("Fully visible lines:", a, "to", b, flush=True)
                if count and n > count:
                    raise RuntimeError("Line exceeds document length.")
                done = a <= n <= b
                direction = "down" if n > b else "up"
            else:
                done = bool(b)
                direction = req.direction
            if done:
                print("Target visible. Stopped.", flush=True)
                return True
            if view in seen:
                raise RuntimeError("No progress or repeated position. Stopped.")
            seen.add(view)
            previous = view
        if step == limit:
            break
        if not move("scroll " + direction + " 1"):
            raise RuntimeError("Freefall stopped the scroll.")
        time.sleep(0.45)
    raise RuntimeError("Movement limit reached without confirming the target.")


def repeated_line(text):
    # Accept a repeated line command after filler, never a conflicting target.
    parts = [p.strip() for p in re.split(r"[,;.!?]+", text) if p.strip()]
    if len(parts) < 2:
        return None
    requests = [parse_scroll(p) for p in parts[-2:]]
    req = requests[0]
    if not req or req.kind != "line" or requests[1] != req:
        return None
    prefix = " ".join(parts[:-2])
    if re.search(
        r"(?i)\b(no|not|never|stop|cancel|avoid|ignore|skip|don|dont|instead|scroll|move|go|press|type|click|line|row)\b|[0-9]",
        prefix,
    ):
        return None
    return req
