"""The live picker: type to filter, arrows, Enter."""
import curses, locale, os
from urllib.parse import quote_plus

from .core import DEFAULTS, HOME, rank


def picker(items, usage, query="", keep_order=False):
    def ui(scr):
        nonlocal query
        curses.curs_set(1)
        curses.use_default_colors()
        curses.init_pair(1, curses.COLOR_CYAN, -1)
        sel = 0
        while True:
            hits = [h[0] for h in rank(query, items, usage)] if query or not keep_order else items[:200]
            if query:
                hits.append(("find", f'Search the entire Mac for "{query}"', query))
                hits.append(("web", f'Search the web for "{query}"',
                             DEFAULTS["g"].replace("{q}", quote_plus(query))))
            h, w = scr.getmaxyx()
            rows = max(1, h - 3)
            sel = max(0, min(sel, len(hits) - 1))
            top = max(0, sel - rows + 1)

            def put(y, x, text, attr=0):
                if y < h and x < w - 1:
                    try:
                        scr.addnstr(y, x, text, w - x - 1, attr)
                    except curses.error:
                        pass
            scr.erase()
            for i, (kind, name, target) in enumerate(hits[top:top + rows]):
                on = top + i == sel
                put(i + 2, 0, "❯ " if on else "  ", curses.color_pair(1))
                put(i + 2, 2, f"{kind:<10}", curses.A_DIM)
                put(i + 2, 12, name, curses.A_BOLD | curses.color_pair(1) if on else 0)
                if kind in ("file", "folder", "shortcut", "workspace", "command", "site"):
                    where = target if kind in ("shortcut", "command", "site") else os.path.dirname(target)
                    put(i + 2, 14 + len(name), where.replace(str(HOME), "~", 1), curses.A_DIM)
            put(h - 1, 0, "type to filter   ↑↓ move   enter open   esc quit", curses.A_DIM)
            put(0, 0, "o ❯ " + query, curses.A_BOLD)
            try:
                scr.move(0, min(w - 1, 4 + len(query)))
            except curses.error:
                pass
            try:
                k = scr.get_wch()
            except curses.error:
                continue
            if k in ("\x1b", "\x03"):
                return None
            if k in ("\n", "\r", curses.KEY_ENTER):
                return hits[sel] if hits else None
            if k in (curses.KEY_UP, "\x10"):
                sel -= 1
            elif k in (curses.KEY_DOWN, "\x0e", "\t"):
                sel += 1
            elif k in (curses.KEY_BACKSPACE, "\x7f", "\b"):
                query, sel = query[:-1], 0
            elif k == "\x15":
                query, sel = "", 0
            elif isinstance(k, str) and k.isprintable():
                query, sel = query + k, 0
    locale.setlocale(locale.LC_ALL, "")
    os.environ.setdefault("ESCDELAY", "25")
    try:
        return curses.wrapper(ui)
    except KeyboardInterrupt:
        return None
