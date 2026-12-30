# ✧ Claude Spinner

**Every Claude Code spinner verb, with an emoji — in Chinese, English, or both.**

Claude Code's working indicator picks a verb at random — `Baking`, `Cooking`,
`Smooshing`, `Razzle-dazzling`. This installer keeps every built-in verb and
gives it an emoji, with three display languages:

```
--lang zh    🥐 烘焙
--lang en    🥐 Baking
--lang both  🥐 烘焙 · Baking
```

[简体中文](README.zh-CN.md) · [Troubleshooting](#troubleshooting)

Ported from [Starfield Terminal](https://github.com/yimleunggggg/starfield-terminal),
reduced to the spinner and extended with bilingual verbs.

---

## What you get

- **An emoji for every native verb** — the list is rebuilt from the Claude Code
  binary you actually have installed, so verbs added by an upgrade appear the
  next time you run it.
- **Three display languages** — Chinese, English, or both at once.
- **Six extras** that are not in Claude Code's own list.
- **Only `spinnerVerbs` is changed.** Everything else in
  `~/.claude/settings.json` is preserved, and the old file is backed up first.
- **No greeting, statusline, shell hook, or fonts.** Just the spinner.

---

## Requirements

| | |
| --- | --- |
| Python | 3.8 or newer (`python3 -V`) |
| Claude Code | The CLI, installed (verb list verified against 2.1.358) |
| Terminal | Any terminal that renders emoji |

No pip packages, no network access.

---

## Install

```bash
git clone <repository-url> claude-spinner
cd claude-spinner
bash scripts/install.sh --lang zh
```

Choose the language with `--lang`:

```bash
bash scripts/install.sh --lang zh      # 中文
bash scripts/install.sh --lang en      # English
bash scripts/install.sh --lang both    # 中英
```

Aliases are accepted too: `--lang 中文`, `--lang cn`, `--lang english`,
`--lang 英文`, `--lang 中英`, `--lang bilingual`.

If `--lang` is omitted, a first install uses English and a re-install keeps the
language saved by the previous install:

```bash
bash scripts/install.sh                # first time: English
bash scripts/install.sh                # later: keep the saved language
bash scripts/install.sh --lang zh      # switch to Chinese
```

Restart Claude Code after installing or switching languages.

Prefer a ZIP? Download it from the green **Code** button, unzip, and run the
same command inside the folder.

### What it writes

- `~/.config/claude-spinner/claude-spinner.py` — a copy of the spinner script,
  used for `--install`, `--remove`, and re-installs.
- `spinnerVerbs` in `~/.claude/settings.json`, after a timestamped backup under
  `~/.config/claude-spinner/backups/`.
- `~/.config/claude-spinner/spinner-install-state.json` — the language and the
  installed list, so re-installs keep the language you chose.

It does not touch your shell startup files, greeting files, `config.json`, or
`statusLine`.

---

## Commands

```bash
bash scripts/install.sh --lang zh|en|both   # install or switch language
bash scripts/uninstall.sh                   # restore the previous settings
```

The installed copy has the same two actions:

```bash
python3 ~/.config/claude-spinner/claude-spinner.py --install --lang both
python3 ~/.config/claude-spinner/claude-spinner.py --remove
```

`--install` without `--lang` keeps the saved language.

### Why `replace`, not `append`

Claude Code's `append` mode joins your verbs onto the built-in list unchanged,
so built-in words can never get an emoji. `replace` is the only mode where every
verb shows an emoji — which also means the list is a snapshot. The script
rebuilds it from the installed binary on every run, so after a Claude Code
upgrade just run the installer again:

```bash
bash scripts/install.sh
```

The installer prints where the list came from. One of these three lines:

```
Source: 187 native verbs read from Claude Code 2.1.300 (/path/to/claude)
Source: 187 native verbs recovered from the Claude Code 2.1.358 packed string table (/path/to/claude); 13 confirmed by the bundled snapshot
Source: bundled snapshot of 187 verbs; /path/to/claude could not be inspected, so a newer built-in list may be missing
```

`read from` means the table was a plain quoted array in the binary. Newer
releases pack every string constant into one unquoted pool, so the verbs are
`recovered` by splitting that pool; a verb whose text also occurs inside another
string (`Working`, `Computing`) cannot be seen on its own and comes from the
snapshot. Verbs a newer release adds are still picked up.

The last line means your Claude Code install could not be read (unusual
layouts, some npm shims, some Windows installs). The spinner still works, but it
uses the built-in snapshot rather than that version's own list.

The bundled snapshot holds the 187 verbs of Claude Code 2.1.312. It was
re-checked against **Claude Code 2.1.358** on 2026-12-30: no verb had been
added or removed.

### New verbs without a translation

In `zh` and `both` mode, a native verb that is missing from the translation
table stays in English, and the installer prints a note. Extend `CHINESE` in
`claude-spinner.py` and run the installer again to fill the gap.

---

## Uninstall

```bash
python3 ~/.config/claude-spinner/claude-spinner.py --remove
# or, from the clone:
bash scripts/uninstall.sh
```

This restores the `spinnerVerbs` value that was there before the install, and
leaves it alone if you have changed it since.

---

## Windows

The spinner is a plain Python script. Run it directly from the clone:

```powershell
git clone <repository-url> claude-spinner
cd claude-spinner
python scripts\claude-spinner.py --lang zh
```

---

## Troubleshooting

**The spinner looks the same after installing or switching language.**
Restart Claude Code. The verb list is read at startup.

**`Source: bundled snapshot … could not be inspected`.**
The script could not find or read the real `claude` binary, so it used the
built-in snapshot. The spinner still works; a normal Claude Code install
usually resolves this.

**A Chinese verb is still English.**
That native verb has no entry in the `CHINESE` table (probably new in your
Claude Code version). Add one and run the installer again.

**Emoji or box characters look misaligned.**
That is a font issue — pick a terminal font with good emoji metrics. CJK verbs
also need a font with Chinese glyphs.

**I changed `spinnerVerbs` myself and `--remove` did nothing.**
That is deliberate: the script only restores its own value, never overwrites a
later change.

**Updating to a newer version.**
`cd` into your clone, `git pull`, then run `bash scripts/install.sh` again. Your
saved language is kept unless you pass `--lang`.

---

## Contributing

Bug reports and pull requests are welcome, especially translation fixes.

```bash
python3 -m unittest discover -s tests -v
```

The suite installs into temporary `HOME` directories, so it never touches your
real dotfiles. It also checks that every built-in verb has an emoji and a
Chinese translation.

Please never open an issue or PR containing your actual `~/.claude/settings.json`,
API keys, or private Git credentials.

---

## License

MIT — see [LICENSE](LICENSE).

No fonts are bundled. Claude Code and Starfield Terminal are independent
projects; this repository only writes `spinnerVerbs` in your Claude Code
settings.
