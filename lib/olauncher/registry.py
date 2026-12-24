"""Command table. Each command declares its arguments, so help and completion write themselves."""
from collections import namedtuple

Command = namedtuple("Command", "name func args help group min max safe listed soft")
COMMANDS = {}


def command(name, args="", help="", group="", min=0, max=0, safe=False, listed=True, soft=False):
    """safe: changes nothing, so it also runs under --dry-run.
    soft: with the wrong number of arguments, treat the words as something to open."""
    def add(func):
        COMMANDS[name] = Command(name, func, args, help, group, min, max, safe, listed, soft or max == 0)
        return func
    return add
