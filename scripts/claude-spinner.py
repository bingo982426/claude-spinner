#!/usr/bin/env python3
"""Give Claude Code's native spinner verbs an emoji, in Chinese, English, or both.

Claude Code reads `spinnerVerbs` from ~/.claude/settings.json. In `append`
mode the built-in verbs are concatenated as-is, so they can never carry an
emoji. This script therefore uses `replace`, and rebuilds the list from the
verb table inside the Claude Code you actually have installed — new native
verbs show up the next time you run it.

Language modes:
  --lang zh    Chinese verbs      🥐 烘焙
  --lang en    English verbs      🥐 Baking
  --lang both  Both               🥐 烘焙 · Baking
"""
import argparse
import json
import mmap
import os
import re
import shutil
import subprocess
import sys
from collections import namedtuple
from datetime import datetime
from pathlib import Path

# Older Claude Code builds keep the verb table in the binary as a quoted JSON
# array, findable through this anchor.
ANCHOR = b'"Razzle-dazzling"'

# Newer builds pack string constants into one unquoted, deduplicated blob, so
# the verbs read Topsy-turvyingSwoopingFermenting... with no separators.
# Accented verbs are stored as single Latin-1 bytes, and a verb whose text also
# occurs inside another string (Working, Computing, ...) may exist only once in
# the whole pool. These rare verbs locate the blob in either layout.
PACKED_ANCHORS = ('Razzle-dazzling', 'Razzmatazzing', 'Flibbertigibbeting',
                  'Whatchamacalliting', 'Topsy-turvying', "Beboppin'")
PACKED_MARGIN = 4096
PACKED_MIN_FOUND = 20
WORD_RUN = re.compile(r"(?:[A-Z][a-z\u00c0-\u00ff'’\-]+){2,}")
WORD_TOKEN = re.compile(r"[A-Z][a-z\u00c0-\u00ff'’\-]+")

# native: the verbs to install; mode: how they were found; snapshot_only: how
# many of them the packed pool could not show and the snapshot supplied.
Extraction = namedtuple('Extraction', 'native mode snapshot_only')
STATE_NAME = 'spinner-install-state.json'
CONFIG_DIR = Path.home() / '.config' / 'claude-spinner'
LANGUAGES = ('zh', 'en', 'both')
LANGUAGE_NAMES = {
    'zh': 'Chinese',
    'en': 'English',
    'both': 'Chinese + English',
}
LANGUAGE_ALIASES = {
    'zh': 'zh', 'cn': 'zh', 'chinese': 'zh', '中文': 'zh',
    'en': 'en', 'english': 'en', '英文': 'en',
    'both': 'both', 'bilingual': 'both', '中英': 'both',
}


def unescape(word):
    word = re.sub(r'\\x([0-9a-fA-F]{2})', lambda m: chr(int(m.group(1), 16)), word)
    return word.replace('\\"', '"').replace('\\\\', '\\')


# One emoji per built-in verb. Words missing from this table (a Claude Code
# update added them) get a stable emoji from FALLBACK_EMOJI instead.
EMOJI = {
    'Accomplishing': '✅', 'Actioning': '🎬', 'Actualizing': '🌱',
    'Architecting': '📐', 'Baking': '🥐', 'Beaming': '😊',
    "Beboppin'": '🎷', 'Befuddling': '😵‍💫', 'Billowing': '🌬️',
    'Blanching': '🥬', 'Bloviating': '🗣️', 'Boogieing': '🕺',
    'Boondoggling': '🧶', 'Booping': '👆', 'Bootstrapping': '👢',
    'Brewing': '☕', 'Bunning': '🥯', 'Burrowing': '🦔',
    'Calculating': '🧮', 'Caramelizing': '🍮', 'Cascading': '🌊',
    'Catapulting': '🏹', 'Cerebrating': '🧠', 'Channeling': '📡',
    'Choreographing': '💃', 'Churning': '🧈', 'Clauding': '🟠',
    'Coalescing': '🫧', 'Cogitating': '🤔', 'Combobulating': '🧩',
    'Composing': '🎼', 'Computing': '💻', 'Concocting': '🧪',
    'Considering': '🤨', 'Contemplating': '🗿', 'Cooking': '🍳',
    'Crafting': '🧵', 'Creating': '🎨', 'Crunching': '🔢',
    'Crystallizing': '💎', 'Cultivating': '🌾', 'Deciphering': '🔎',
    'Deliberating': '⚖️', 'Determining': '🧭', 'Dilly-dallying': '🐌',
    'Discombobulating': '😵', 'Doing': '🛠️', 'Doodling': '✏️',
    'Drizzling': '🌧️', 'Ebbing': '〰️', 'Effecting': '🪄',
    'Elucidating': '💡', 'Embellishing': '🎀', 'Enchanting': '✨',
    'Envisioning': '🔭', 'Fermenting': '🫙', 'Fiddle-faddling': '🎻',
    'Finagling': '🕵️', 'Flambéing': '🔥', 'Flibbertigibbeting': '🤪',
    'Flowing': '🏞️', 'Flummoxing': '😳', 'Fluttering': '🕊️',
    'Forging': '⚒️', 'Forming': '🧱', 'Frolicking': '🌼',
    'Frosting': '🍰', 'Gallivanting': '🚶', 'Galloping': '🐎',
    'Garnishing': '🌿', 'Generating': '⚙️', 'Gesticulating': '🙌',
    'Germinating': '🌰', 'Gitifying': '🐙', 'Grooving': '🪩',
    'Gusting': '💨', 'Harmonizing': '🎶', 'Hashing': '#️⃣',
    'Hatching': '🐣', 'Herding': '🐑', 'Honking': '🪿',
    'Hullaballooing': '📢', 'Hyperspacing': '🚀', 'Ideating': '💭',
    'Imagining': '🌈', 'Improvising': '🎭', 'Incubating': '🥚',
    'Inferring': '🔍', 'Infusing': '🫖', 'Ionizing': '⚛️',
    'Jitterbugging': '🤸', 'Julienning': '🔪', 'Kerfuffling': '🤯',
    'Kneading': '🥖', 'Leavening': '🍞', 'Levitating': '🎈',
    'Lollygagging': '🍭', 'Manifesting': '🔮', 'Marinating': '🥣',
    'Meandering': '🌀', 'Metamorphosing': '🐛', 'Misting': '💦',
    'Moonwalking': '🌙', 'Moseying': '🐢', 'Mulling': '🍵',
    'Mustering': '🛡️', 'Nebulizing': '🌌', 'Nesting': '🪺',
    'Newspapering': '📰', 'Noodling': '🍜', 'Nucleating': '🔬',
    'Onioning': '🧅', 'Orbiting': '🪐', 'Orchestrating': '🎺',
    'Osmosing': '💧', 'Perambulating': '👟', 'Percolating': '🫗',
    'Perusing': '📖', 'Philosophizing': '🦉', 'Photosynthesizing': '☀️',
    'Polishing': '🪞', 'Pollinating': '🐝', 'Pondering': '🧐',
    'Pontificating': '🎙️', 'Pouncing': '🐈', 'Precipitating': '❄️',
    'Prestidigitating': '🎩', 'Processing': '🖥️', 'Proofing': '📄',
    'Propagating': '🧬', 'Puttering': '🧰', 'Puzzling': '❓',
    'Quantumizing': '🌠', 'Razzle-dazzling': '🎪', 'Razzmatazzing': '🎆',
    'Recombobulating': '🔧', 'Reticulating': '🕸️', 'Roosting': '🐦',
    'Ruminating': '🐄', 'Sautéing': '🥘', 'Scampering': '🐿️',
    'Schlepping': '🧳', 'Scurrying': '🐁', 'Seasoning': '🧂',
    'Shenaniganing': '😈', 'Shimmying': '💫', 'Simmering': '🍲',
    'Skedaddling': '🏃', 'Sketching': '🖊️', 'Slithering': '🐍',
    'Smooshing': '🫠', 'Sock-hopping': '🧦', 'Spelunking': '🔦',
    'Spinning': '🎡', 'Sprouting': '🪴', 'Stewing': '🫕',
    'Sublimating': '🧊', 'Swirling': '🌪️', 'Swooping': '🦅',
    'Symbioting': '🍄', 'Synthesizing': '⚗️', 'Tempering': '🍫',
    'Thinking': '💭', 'Thundering': '⛈️', 'Tinkering': '🪛',
    'Tomfoolering': '🤡', 'Topsy-turvying': '🙃', 'Transfiguring': '🦄',
    'Transmogrifying': '🧟', 'Transmuting': '🔄', 'Twisting': '🍥',
    'Undulating': '🌊', 'Unfurling': '🌸', 'Unraveling': '🪡',
    'Vibing': '🎧', 'Waddling': '🐧', 'Wandering': '🗺️',
    'Warping': '🛸', 'Whatchamacalliting': '🤷', 'Whirlpooling': '🛁',
    'Whirring': '🔊', 'Whisking': '🧑‍🍳', 'Wibbling': '🫨',
    'Working': '💼', 'Wrangling': '🤠', 'Zesting': '🍋',
    'Zigzagging': '🦓',
}

# Chinese display names. Unknown verbs (a new Claude Code release) stay in
# English; the installer reports them after writing the list.
CHINESE = {
    'Accomplishing': '完成', 'Actioning': '行动', 'Actualizing': '实现',
    'Architecting': '架构', 'Baking': '烘焙', 'Beaming': '笑盈盈',
    "Beboppin'": '摇摆', 'Befuddling': '迷惑', 'Billowing': '翻涌',
    'Blanching': '焯水', 'Bloviating': '高谈阔论', 'Boogieing': '跳舞',
    'Boondoggling': '摸鱼', 'Booping': '戳一戳', 'Bootstrapping': '自举',
    'Brewing': '冲泡', 'Bunning': '盘发', 'Burrowing': '打洞',
    'Calculating': '计算', 'Caramelizing': '焦糖化', 'Cascading': '层叠',
    'Catapulting': '弹射', 'Cerebrating': '动脑', 'Channeling': '引导',
    'Choreographing': '编舞', 'Churning': '搅拌', 'Clauding': '克劳德化',
    'Coalescing': '合并', 'Cogitating': '沉思', 'Combobulating': '理清思路',
    'Composing': '作曲', 'Computing': '运算', 'Concocting': '调配',
    'Considering': '考虑', 'Contemplating': '冥想', 'Cooking': '烹饪',
    'Crafting': '制作', 'Creating': '创造', 'Crunching': '猛算',
    'Crystallizing': '结晶', 'Cultivating': '培育', 'Deciphering': '破译',
    'Deliberating': '斟酌', 'Determining': '判定', 'Dilly-dallying': '磨蹭',
    'Discombobulating': '搞懵', 'Doing': '做事', 'Doodling': '涂鸦',
    'Drizzling': '淋洒', 'Ebbing': '退潮', 'Effecting': '促成',
    'Elucidating': '阐明', 'Embellishing': '点缀', 'Enchanting': '施魅',
    'Envisioning': '设想', 'Fermenting': '发酵', 'Fiddle-faddling': '瞎折腾',
    'Finagling': '耍花招', 'Flambéing': '火焰烹', 'Flibbertigibbeting': '叽叽喳喳',
    'Flowing': '流动', 'Flummoxing': '发懵', 'Fluttering': '扑棱',
    'Forging': '锻造', 'Forming': '成形', 'Frolicking': '嬉戏',
    'Frosting': '撒糖霜', 'Gallivanting': '游荡', 'Galloping': '疾驰',
    'Garnishing': '配菜', 'Generating': '生成', 'Gesticulating': '比划',
    'Germinating': '发芽', 'Gitifying': 'Git 化', 'Grooving': '律动',
    'Gusting': '刮风', 'Harmonizing': '和声', 'Hashing': '哈希',
    'Hatching': '孵化', 'Herding': '放牧', 'Honking': '鸣笛',
    'Hullaballooing': '喧闹', 'Hyperspacing': '跃迁', 'Ideating': '构思',
    'Imagining': '想象', 'Improvising': '即兴', 'Incubating': '孵育',
    'Inferring': '推断', 'Infusing': '注入', 'Ionizing': '电离',
    'Jitterbugging': '跳摇摆舞', 'Julienning': '切丝', 'Kerfuffling': '闹腾',
    'Kneading': '揉面', 'Leavening': '发面', 'Levitating': '漂浮',
    'Lollygagging': '磨洋工', 'Manifesting': '显化', 'Marinating': '腌制',
    'Meandering': '蜿蜒', 'Metamorphosing': '蜕变', 'Misting': '喷雾',
    'Moonwalking': '太空步', 'Moseying': '溜达', 'Mulling': '思索',
    'Mustering': '集结', 'Nebulizing': '雾化', 'Nesting': '筑巢',
    'Newspapering': '办报', 'Noodling': '随手弹', 'Nucleating': '成核',
    'Onioning': '剥洋葱', 'Orbiting': '环绕', 'Orchestrating': '编排',
    'Osmosing': '渗透', 'Perambulating': '漫步', 'Percolating': '慢煮',
    'Perusing': '翻阅', 'Philosophizing': '哲思', 'Photosynthesizing': '光合作用',
    'Polishing': '打磨', 'Pollinating': '授粉', 'Pondering': '寻思',
    'Pontificating': '说教', 'Pouncing': '扑击', 'Precipitating': '沉淀',
    'Prestidigitating': '变戏法', 'Processing': '处理', 'Proofing': '醒面',
    'Propagating': '传播', 'Puttering': '慢工', 'Puzzling': '解谜',
    'Quantumizing': '量子化', 'Razzle-dazzling': '眼花缭乱', 'Razzmatazzing': '炫技',
    'Recombobulating': '重整旗鼓', 'Reticulating': '织网', 'Roosting': '栖息',
    'Ruminating': '反刍', 'Sautéing': '翻炒', 'Scampering': '蹦跳',
    'Schlepping': '搬运', 'Scurrying': '疾走', 'Seasoning': '调味',
    'Shenaniganing': '搞怪', 'Shimmying': '摇摆', 'Simmering': '慢炖',
    'Skedaddling': '开溜', 'Sketching': '速写', 'Slithering': '滑行',
    'Smooshing': '揉合', 'Sock-hopping': '跳袜舞', 'Spelunking': '探洞',
    'Spinning': '旋转', 'Sprouting': '抽芽', 'Stewing': '炖煮',
    'Sublimating': '升华', 'Swirling': '盘旋', 'Swooping': '俯冲',
    'Symbioting': '共生', 'Synthesizing': '合成', 'Tempering': '调温',
    'Thinking': '思考', 'Thundering': '打雷', 'Tinkering': '修修补补',
    'Tomfoolering': '胡闹', 'Topsy-turvying': '颠三倒四', 'Transfiguring': '变形',
    'Transmogrifying': '变身', 'Transmuting': '转化', 'Twisting': '扭动',
    'Undulating': '起伏', 'Unfurling': '展开', 'Unraveling': '拆解',
    'Vibing': '找感觉', 'Waddling': '摇摆走', 'Wandering': '漫游',
    'Warping': '曲速前进', 'Whatchamacalliting': '叫啥来着', 'Whirlpooling': '打转',
    'Whirring': '嗡嗡转', 'Whisking': '搅打', 'Wibbling': '晃悠',
    'Working': '工作', 'Wrangling': '搞定', 'Zesting': '擦皮',
    'Zigzagging': '蛇行',
}

# Ours, not Claude Code's. Kept because they are the words the author actually
# likes seeing; they sit after the native ones. (emoji, English, Chinese)
EXTRAS = [
    ('🎩', 'Conjuring', '施法'),
    ('✨', 'Sparkling', '闪耀'),
    ('💡', 'Brainstorming', '头脑风暴'),
    ('🔍', 'Exploring', '探索'),
    ('🔮', 'Summoning', '召唤'),
    ('🚀', 'Launching', '发射'),
]

FALLBACK_EMOJI = ['🌠', '🎈', '🔭', '🧭', '🎲', '🪐', '🌟', '🎨', '🪁', '🧿']

# Snapshot of the built-in list from Claude Code 2.1.312. It is used as the
# whole list when the installed binary cannot be inspected, and supplements a
# packed string table, where a verb shared with other text cannot be seen.
FALLBACK_VERBS = [
    'Accomplishing', 'Actioning', 'Actualizing', 'Architecting', 'Baking',
    'Beaming', "Beboppin'", 'Befuddling', 'Billowing', 'Blanching',
    'Bloviating', 'Boogieing', 'Boondoggling', 'Booping', 'Bootstrapping',
    'Brewing', 'Bunning', 'Burrowing', 'Calculating', 'Caramelizing',
    'Cascading', 'Catapulting', 'Cerebrating', 'Channeling', 'Choreographing',
    'Churning', 'Clauding', 'Coalescing', 'Cogitating', 'Combobulating',
    'Composing', 'Computing', 'Concocting', 'Considering', 'Contemplating',
    'Cooking', 'Crafting', 'Creating', 'Crunching', 'Crystallizing',
    'Cultivating', 'Deciphering', 'Deliberating', 'Determining',
    'Dilly-dallying', 'Discombobulating', 'Doing', 'Doodling', 'Drizzling',
    'Ebbing', 'Effecting', 'Elucidating', 'Embellishing', 'Enchanting',
    'Envisioning', 'Fermenting', 'Fiddle-faddling', 'Finagling',
    'Flambéing', 'Flibbertigibbeting', 'Flowing', 'Flummoxing', 'Fluttering',
    'Forging', 'Forming', 'Frolicking', 'Frosting', 'Gallivanting',
    'Galloping', 'Garnishing', 'Generating', 'Gesticulating', 'Germinating',
    'Gitifying', 'Grooving', 'Gusting', 'Harmonizing', 'Hashing', 'Hatching',
    'Herding', 'Honking', 'Hullaballooing', 'Hyperspacing', 'Ideating',
    'Imagining', 'Improvising', 'Incubating', 'Inferring', 'Infusing',
    'Ionizing', 'Jitterbugging', 'Julienning', 'Kerfuffling', 'Kneading',
    'Leavening', 'Levitating', 'Lollygagging', 'Manifesting', 'Marinating',
    'Meandering', 'Metamorphosing', 'Misting', 'Moonwalking', 'Moseying',
    'Mulling', 'Mustering', 'Nebulizing', 'Nesting', 'Newspapering',
    'Noodling', 'Nucleating', 'Onioning', 'Orbiting', 'Orchestrating',
    'Osmosing', 'Perambulating', 'Percolating', 'Perusing', 'Philosophizing',
    'Photosynthesizing', 'Polishing', 'Pollinating', 'Pondering',
    'Pontificating', 'Pouncing', 'Precipitating', 'Prestidigitating',
    'Processing', 'Proofing', 'Propagating', 'Puttering', 'Puzzling',
    'Quantumizing', 'Razzle-dazzling', 'Razzmatazzing', 'Recombobulating',
    'Reticulating', 'Roosting', 'Ruminating', 'Sautéing', 'Scampering',
    'Schlepping', 'Scurrying', 'Seasoning', 'Shenaniganing', 'Shimmying',
    'Simmering', 'Skedaddling', 'Sketching', 'Slithering', 'Smooshing',
    'Sock-hopping', 'Spelunking', 'Spinning', 'Sprouting', 'Stewing',
    'Sublimating', 'Swirling', 'Swooping', 'Symbioting', 'Synthesizing',
    'Tempering', 'Thinking', 'Thundering', 'Tinkering', 'Tomfoolering',
    'Topsy-turvying', 'Transfiguring', 'Transmogrifying', 'Transmuting',
    'Twisting', 'Undulating', 'Unfurling', 'Unraveling', 'Vibing',
    'Waddling', 'Wandering', 'Warping', 'Whatchamacalliting', 'Whirlpooling',
    'Whirring', 'Whisking', 'Wibbling', 'Working', 'Wrangling', 'Zesting',
    'Zigzagging',
]


def language(value):
    key = str(value).strip().lower()
    if key not in LANGUAGE_ALIASES:
        raise argparse.ArgumentTypeError(
            f'unknown language {value!r}; use zh, en, or both')
    return LANGUAGE_ALIASES[key]


def saved_language(state):
    value = state.get('language') if isinstance(state, dict) else None
    return value if value in LANGUAGES else None


def choose_language(requested, state):
    return requested or saved_language(state) or 'en'


def language_name(lang):
    return f'{LANGUAGE_NAMES[lang]} ({lang})'


def render_verb(emoji, english, chinese, lang):
    if lang == 'zh':
        return f'{emoji} {chinese or english}'
    if lang == 'both' and chinese:
        return f'{emoji} {chinese} · {english}'
    return f'{emoji} {english}'


def emoji_for(word):
    if word in EMOJI:
        return EMOJI[word]
    return FALLBACK_EMOJI[sum(map(ord, word)) % len(FALLBACK_EMOJI)]


def build_verbs(native, lang):
    verbs = [render_verb(emoji_for(word), word, CHINESE.get(word), lang)
             for word in native]
    for emoji, english, chinese in EXTRAS:
        if english not in native:
            verbs.append(render_verb(emoji, english, chinese, lang))
    return verbs


def untranslated(native):
    return sorted(word for word in native if word not in CHINESE)


def find_claude():
    path = shutil.which('claude')
    if not path:
        raise SystemExit('Claude Code was not found on PATH. Install it first.')
    return Path(os.path.realpath(path))


def candidate_binaries(found):
    """Real binaries to try, in order. npm and native installs differ by OS."""
    seen, out = set(), []

    def add(candidate):
        if not candidate:
            return
        candidate = Path(candidate)
        try:
            key = candidate.resolve()
        except OSError:
            key = candidate
        if key in seen or not candidate.is_file():
            return
        seen.add(key)
        out.append(candidate)

    add(found)
    add(Path(os.path.realpath(found)))
    for folder in (found.parent, Path(os.path.realpath(found)).parent):
        add(folder/'claude.exe')
        add(folder/'claude')
        add(folder.parent/'bin'/'claude.exe')
        add(folder.parent/'bin'/'claude')

    home = Path.home()
    add(home/'.local'/'bin'/'claude.exe')
    add(home/'.local'/'bin'/'claude')
    if os.name == 'nt':
        for base in (os.environ.get('APPDATA'), os.environ.get('LOCALAPPDATA'),
                     os.environ.get('USERPROFILE')):
            if not base:
                continue
            root = Path(base)
            add(root/'npm'/'node_modules'/'@anthropic-ai'/'claude-code'/'bin'/'claude.exe')
            add(root/'npm'/'node_modules'/'@anthropic-ai'/'claude-code-win32-x64'/'claude.exe')
            add(root/'npm'/'node_modules'/'@anthropic-ai'/'claude-code-win32-arm64'/'claude.exe')
            add(root/'Programs'/'claude'/'claude.exe')
        add(home/'.local'/'bin'/'claude.exe')
    return out


def extract_verbs(mm):
    """Quoted-array layout: the verb table sits in the binary as JSON."""
    at = mm.find(ANCHOR)
    if at < 0:
        return None
    start = mm.rfind(b'[', 0, at)
    end = mm.find(b']', at)
    if start < 0 or end < 0:
        return None
    raw = mm[start:end + 1].decode('latin-1')
    words = [unescape(w) for w in re.findall(r'"((?:[^"\\]|\\.)*)"', raw)]
    # The table is a long flat array of single words; anything else means the
    # binary is laid out differently than expected.
    if len(words) < 50 or any(len(w) > 40 for w in words):
        return None
    return words


def segment_run(run, known):
    """Split one packed word run into known verbs and unknown candidates."""
    by_length = sorted(known, key=len, reverse=True)
    verbs, unknown, i = [], [], 0
    while i < len(run):
        for word in by_length:
            if run.startswith(word, i):
                verbs.append(word)
                i += len(word)
                break
        else:
            match = WORD_TOKEN.match(run, i)
            if match:
                unknown.append(match.group())
                i = match.end()
            else:
                i += 1
    return verbs, unknown


def extract_packed_verbs(mm):
    """Packed layout: recover the verbs from the shared string pool."""
    offsets = [at for at in (mm.find(a.encode('latin-1'))
                             for a in PACKED_ANCHORS) if at >= 0]
    if not offsets:
        return None
    text = mm[max(0, min(offsets) - PACKED_MARGIN):
              max(offsets) + PACKED_MARGIN].decode('latin-1')
    known = set(FALLBACK_VERBS) | set(EMOJI)
    found, extra = set(), []
    for match in WORD_RUN.finditer(text):
        verbs, unknown = segment_run(match.group(), known)
        # Only a run that is mostly verbs is the table; CamelCase prose that
        # happens to sit in the same pool is skipped.
        if len(verbs) < 3 or len(unknown) > max(1, len(verbs) // 10):
            continue
        found.update(verbs)
        for word in unknown:
            if 4 <= len(word) <= 40 and word not in known and word not in extra:
                extra.append(word)
    if len(found) < PACKED_MIN_FOUND:
        return None
    # Verbs that share their text with another string cannot be seen on their
    # own, so the snapshot supplies them. Verbs this build added appear in the
    # pool and come after those.
    native = list(FALLBACK_VERBS) + extra
    return Extraction(native, 'packed', len(set(FALLBACK_VERBS) - found))


def extract_from(binary):
    """Verb table from a Claude Code binary, in either storage layout."""
    try:
        with binary.open('rb') as f:
            with mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
                native = extract_verbs(mm)
                if native:
                    return Extraction(native, 'exact', 0)
                packed = extract_packed_verbs(mm)
                if packed:
                    return packed
    except (OSError, ValueError):
        pass
    return Extraction(None, 'snapshot', 0)


def claude_version(binary):
    try:
        done = subprocess.run([str(binary), '--version'], capture_output=True,
                              text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    lines = (done.stdout or done.stderr).strip().splitlines()
    if not lines:
        return None
    match = re.search(r'\d+\.\d+\.\d+', lines[0])
    return match.group(0) if match else None


def inspect(found):
    """Return (binary, extraction, version)."""
    for candidate in candidate_binaries(found):
        extraction = extract_from(candidate)
        if extraction.native:
            return candidate, extraction, claude_version(candidate)
    return found, Extraction(None, 'snapshot', 0), None


def describe_source(binary, extraction, version):
    label = f'Claude Code {version}' if version else 'Claude Code'
    if extraction.mode == 'exact':
        return (f'{len(extraction.native)} native verbs read from {label} '
                f'({binary})')
    if extraction.mode == 'packed':
        note = (f'; {extraction.snapshot_only} confirmed by the bundled '
                'snapshot' if extraction.snapshot_only else '')
        return (f'{len(extraction.native)} native verbs recovered from the '
                f'{label} packed string table ({binary}){note}')
    return (f'bundled snapshot of {len(FALLBACK_VERBS)} verbs; {binary} could '
            'not be inspected, so a newer built-in list may be missing')


def settings_path():
    return Path.home() / '.claude' / 'settings.json'


def state_path():
    return CONFIG_DIR / STATE_NAME


def load_json(path, default):
    try:
        value = json.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return default
    except (OSError, ValueError) as exc:
        raise SystemExit(f'Cannot read {path}: {exc}')
    return value


def backup(settings):
    folder = (CONFIG_DIR / 'backups'
              / ('spinner-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f')))
    folder.mkdir(parents=True, exist_ok=False)
    if settings.exists():
        shutil.copy2(settings, folder / 'claude-settings.json')
    return folder


def install_report(lang, native):
    missing = untranslated(native)
    if missing and lang != 'en':
        shown = ', '.join(missing[:8]) + ('…' if len(missing) > 8 else '')
        print(f'  Note: {len(missing)} native verb(s) have no Chinese translation '
              f'and stay English: {shown}')


def cmd_install(requested_lang):
    state = load_json(state_path(), {})
    if not isinstance(state, dict):
        state = {}
    lang = choose_language(requested_lang, state)
    binary, extraction, version = inspect(find_claude())
    native = extraction.native or list(FALLBACK_VERBS)
    source = describe_source(binary, extraction, version)
    verbs = build_verbs(native, lang)
    payload = {'mode': 'replace', 'verbs': verbs}

    path = settings_path()
    settings = load_json(path, {})
    if not isinstance(settings, dict):
        print('Claude settings.json must be a JSON object.', file=sys.stderr)
        return 1
    old = settings.get('spinnerVerbs')
    folder = backup(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    settings['spinnerVerbs'] = payload
    path.write_text(json.dumps(settings, ensure_ascii=False, indent=2) + '\n',
                    encoding='utf-8')

    state_file = state_path()
    # Keep the very first original so uninstall can put it back. Re-installs
    # only refresh what we consider "ours".
    if 'had_spinner' not in state:
        state['had_spinner'] = old is not None
        state['old_spinner'] = old
    state['written'] = payload
    state['claude'] = str(binary)
    state['verb_count'] = len(verbs)
    state['native_count'] = len(native)
    state['language'] = lang
    state['source'] = source
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state_file.write_text(json.dumps(state, ensure_ascii=False, indent=2) + '\n',
                          encoding='utf-8')

    print(f'Playful spinner enabled: {len(verbs)} verbs — '
          f'{language_name(lang)}.')
    install_report(lang, native)
    print(f'  Source: {source}')
    print(f'  Settings: {path}')
    print(f'  Backup:   {folder}')
    print('  Restart Claude Code to see it.')
    return 0


def cmd_remove():
    path = settings_path()
    settings = load_json(path, {})
    if not isinstance(settings, dict):
        print('Claude settings.json must be a JSON object.', file=sys.stderr)
        return 1
    state_file = state_path()
    state = load_json(state_file, {})
    if not isinstance(state, dict) or 'had_spinner' not in state:
        print('No spinner state recorded; leaving settings.json untouched.')
        return 0
    if settings.get('spinnerVerbs') != state.get('written'):
        print('spinnerVerbs changed since install; left untouched.')
        return 0
    folder = backup(path)
    if state.get('had_spinner'):
        settings['spinnerVerbs'] = state.get('old_spinner')
    else:
        settings.pop('spinnerVerbs', None)
    path.write_text(json.dumps(settings, ensure_ascii=False, indent=2) + '\n',
                    encoding='utf-8')
    state_file.unlink(missing_ok=True)
    print(f'Removed the playful spinner. Backup: {folder}')
    return 0


def main():
    parser = argparse.ArgumentParser(
        description='Give Claude Code spinner verbs an emoji, in Chinese, '
                    'English, or both.')
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--install', action='store_true',
                        help='write the emoji spinner list (the default action)')
    action.add_argument('--remove', action='store_true',
                        help='restore the spinnerVerbs value from before install')
    parser.add_argument('--lang', type=language, metavar='zh|en|both',
                        help='display language for --install: zh, en, or both')
    args = parser.parse_args()

    if args.remove:
        return cmd_remove()
    return cmd_install(args.lang)


if __name__ == '__main__':
    sys.exit(main())
