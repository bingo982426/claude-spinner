# ✧ Claude Spinner

**给 Claude Code 的每个加载动词配一个 emoji —— 中文、英文，或中英同时。**

Claude Code 等待时会随机显示一个动词：`Baking`、`Cooking`、`Smooshing`、
`Razzle-dazzling`。这个安装器保留所有内置动词并配上 emoji，支持三种展示语言：

```
--lang zh    🥐 烘焙
--lang en    🥐 Baking
--lang both  🥐 烘焙 · Baking
```

[English](README.md) · [遇到问题](#遇到问题)

从 [Starfield Terminal](https://github.com/yimleunggggg/starfield-terminal)
移植，只保留 spinner 部分，并加入中英双语。

---

## 你会得到

- **每个原生动词都有 emoji** —— 词表从你实际安装的 Claude Code 二进制里读取，
  Claude Code 升级后重跑一次就能看到新词。
- **三种展示语言** —— 中文、英文，或中英同时。
- **额外 6 个彩蛋词**，不在 Claude Code 自己的词表里。
- **只改 `spinnerVerbs`**。`~/.claude/settings.json` 里的其他设置原样保留，
  写入前会先备份旧文件。
- **不装欢迎画面、状态栏、shell 钩子或字体**，只装 spinner。

---

## 要求

| | |
| --- | --- |
| Python | 3.8 或更新（`python3 -V`） |
| Claude Code | 已安装 CLI（词表已核对 2.1.358） |
| 终端 | 能正常显示 emoji 和中文即可 |

没有 pip 依赖、没有网络请求。

---

## 安装

```bash
git clone <repository-url> claude-spinner
cd claude-spinner
bash scripts/install.sh --lang zh
```

用 `--lang` 选择语言：

```bash
bash scripts/install.sh --lang zh      # 中文
bash scripts/install.sh --lang en      # English
bash scripts/install.sh --lang both    # 中英
```

也接受别名：`--lang 中文`、`--lang cn`、`--lang english`、`--lang 英文`、
`--lang 中英`、`--lang bilingual`。

不传 `--lang` 时：第一次安装默认英文；之后的安装会沿用上次保存的语言：

```bash
bash scripts/install.sh                # 首次：英文
bash scripts/install.sh                # 再次：保持上次的语言
bash scripts/install.sh --lang zh      # 切换到中文
```

安装或切换语言后重启 Claude Code。

想用 ZIP？点绿色的 **Code** 按钮下载、解压，然后在文件夹里运行同样的命令。

### 它会写什么

- `~/.config/claude-spinner/claude-spinner.py` —— spinner 脚本的副本，
  用于后续 `--install`、`--remove` 和重新安装。
- `~/.claude/settings.json` 里的 `spinnerVerbs`，写入前先在
  `~/.config/claude-spinner/backups/` 做带时间戳的备份。
- `~/.config/claude-spinner/spinner-install-state.json` —— 记录当前语言，
  重新安装时沿用。

不会碰你的 shell 启动文件、欢迎画面文件、`config.json` 或 `statusLine`。

---

## 命令

```bash
bash scripts/install.sh --lang zh|en|both   # 安装或切换语言
bash scripts/uninstall.sh                   # 还原安装前的设置
```

已安装的副本也是同样两个动作：

```bash
python3 ~/.config/claude-spinner/claude-spinner.py --install --lang both
python3 ~/.config/claude-spinner/claude-spinner.py --remove
```

`--install` 不传 `--lang` 时保持已保存的语言。

### 为什么用 `replace` 而不是 `append`

Claude Code 的 `append` 模式只是把你的词拼到内置词库后面，内置词本身不会带上
emoji；只有 `replace` 能让每个动词都带 emoji，代价是列表变成一份快照。
脚本每次运行都会重新读取已安装的二进制，所以 Claude Code 升级后重新运行安装器
即可：

```bash
bash scripts/install.sh
```

安装器会明确告诉你词表从哪来，只会是下面三种之一：

```
Source: 187 native verbs read from Claude Code 2.1.300 (/path/to/claude)
Source: 187 native verbs recovered from the Claude Code 2.1.358 packed string table (/path/to/claude); 13 confirmed by the bundled snapshot
Source: bundled snapshot of 187 verbs; /path/to/claude could not be inspected, so a newer built-in list may be missing
```

`read from` 表示词表在二进制里是一份带引号的普通数组。较新的 Claude Code 会把所有
字符串常量压进一个不带引号的字符串池，`recovered` 表示从池里切分出来的结果；个别
词的文本与别的字符串共用（如 `Working`、`Computing`），无法单独看见，就用快照补上。
新版本新增的动词仍然会被读取到。

第三行表示没能读取你的 Claude Code（少见的安装布局、某些 npm shim、部分 Windows
安装）。spinner 仍能用，但用的是内置快照，不是你那个版本自己的词表。

内置快照记录的是 Claude Code 2.1.312 的 187 个动词。2026-12-30 已对照
**Claude Code 2.1.358** 重新核对：动词没有增删。

### 新动词没有翻译怎么办

在 `zh` 和 `both` 模式下，翻译表里没有的原生词会保持英文，安装器会打印提示。
在 `claude-spinner.py` 的 `CHINESE` 表中补上，再运行一次安装器即可。

---

## 卸载

```bash
python3 ~/.config/claude-spinner/claude-spinner.py --remove
# 或者，在克隆下来的文件夹里：
bash scripts/uninstall.sh
```

它只还原安装前的 `spinnerVerbs`；如果你之后自己改过，就保持不动。

---

## Windows

spinner 是纯 Python 脚本，直接在克隆下来的文件夹里运行：

```powershell
git clone <repository-url> claude-spinner
cd claude-spinner
python scripts\claude-spinner.py --lang zh
```

---

## 遇到问题

**安装或切换语言后 spinner 看起来没变。**
重启 Claude Code。动词表在启动时读取。

**出现 `Source: bundled snapshot … could not be inspected`。**
脚本没能找到或读取真实的 `claude` 二进制，于是使用了内置快照。spinner 仍能用；
正常的 Claude Code 安装一般不会遇到。

**中文动词仍然显示英文。**
这个原生词在 `CHINESE` 表里还没有翻译（可能是新版本新增的词）。补一条并重新
运行安装器即可。

**emoji 或框线字符错位。**
这是字体问题 —— 换一款 emoji 显示正常的终端字体；中文动词还需要字体包含中文字形。

**我自己改过 `spinnerVerbs`，`--remove` 没反应。**
这是故意的：脚本只还原自己写入的值，不会覆盖你后来的改动。

**更新到新版本。**
进到克隆下来的文件夹 `git pull`，再运行一次 `bash scripts/install.sh`。
不传 `--lang` 时会保留已保存的语言。

---

## 参与贡献

欢迎提 bug 和 PR，尤其是翻译修正。

```bash
python3 -m unittest discover -s tests -v
```

测试只使用临时 `HOME` 目录，不会碰你真实的 dotfiles；同时会检查每个内置动词
都有 emoji 和中文翻译。

请不要在 issue 或 PR 里贴出真实的 `~/.claude/settings.json`、API key 或私有
Git 凭据。

---

## 许可证

MIT —— 见 [LICENSE](LICENSE)。

不捆绑字体。Claude Code 和 Starfield Terminal 是独立项目；本仓库只写入
Claude Code 设置里的 `spinnerVerbs`。
