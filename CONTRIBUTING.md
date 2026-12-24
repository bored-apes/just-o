# Contributing

```sh
git clone https://github.com/bored-apes/just-o.git && cd just-o
python3 -m unittest discover tests
bin/o setup      # use this checkout as your own o
```

- **A command:** add a function with `@command(...)` in `lib/just_o/system.py`. Help and completion pick it up.
  Mark it `safe=True` only if it changes nothing. If it can't be undone, call `confirm()` first.
- **A plugin:** `plugins/<name>/<name>.plugin.zsh`. The first line, a comment, is its description.
- **A theme:** `themes/<name>.zsh-theme`.
- Tests never run commands that delete, stop or power off. Use `-n` and test the rule as a function.
- Python 3.9, no dependencies.
