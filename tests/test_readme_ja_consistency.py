"""Mechanical consistency between English master docs and their Japanese
translations. Covers README.md/README.ja.md and the standalone tutorials.

The Japanese translation must not drift in anything machine-checkable:
inline-code spans (commands, paths, config keys), fenced code blocks, URLs,
link targets, section counts, and table structure. Translation belongs in
prose only. Legitimate asymmetry (the cross-language links themselves) is
whitelisted explicitly per pair.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PAIRS = [
    ('README.md', 'README.ja.md'),
    ('docs/quickstart.md', 'docs/quickstart.ja.md'),
    ('docs/adaptation-differences.md', 'docs/adaptation-differences.ja.md'),
]


def inline_codes(text):
    return re.findall(r'`([^`\n]+)`', text)


def fenced_blocks(text):
    return re.findall(r'```[^\n]*\n(.*?)```', text, re.S)


def urls(text):
    return re.findall(r'https?://[^\s)\]>"]+', text)


def link_targets(text):
    return re.findall(r'\[[^\]]*\]\(([^)]+)\)', text)


def multiset(seq):
    out = {}
    for item in seq:
        out[item] = out.get(item, 0) + 1
    return out


def diff_multiset(a, b):
    counts = multiset(a)
    for item, n in multiset(b).items():
        counts[item] = counts.get(item, 0) - n
        if counts[item] == 0:
            del counts[item]
    missing = {k: -v for k, v in counts.items() if v < 0}
    extra = {k: v for k, v in counts.items() if v > 0}
    return extra, missing


class TestJaConsistency(unittest.TestCase):
    def check_pair(self, en_path, ja_path):
        en = (ROOT / en_path).read_text(encoding='utf-8')
        ja = (ROOT / ja_path).read_text(encoding='utf-8')
        en_name = Path(en_path).name
        ja_name = Path(ja_path).name
        allowed = {en_name, ja_name}

        en_codes = [c for c in inline_codes(en) if c not in allowed]
        ja_codes = [c for c in inline_codes(ja) if c not in allowed]
        extra_en, extra_ja = diff_multiset(en_codes, ja_codes)
        self.assertEqual(extra_en, {}, f'{en_path}: inline code missing/different in JA: {list(extra_en)[:6]}')
        self.assertEqual(extra_ja, {}, f'{en_path}: inline code only in JA: {list(extra_ja)[:6]}')

        self.assertEqual(fenced_blocks(en), fenced_blocks(ja),
                         f'{en_path}: fenced code blocks must be byte-identical')

        self.assertEqual(multiset(urls(en)), multiset(urls(ja)), f'{en_path}: URL sets diverge')

        # Language-specific links (.ja.md targets) are inherently asymmetric:
        # the JA translation links readers to JA versions of other docs.
        skip = lambda t: t in allowed or t.endswith('.ja.md')
        en_links = [t for t in link_targets(en) if not skip(t)]
        ja_links = [t for t in link_targets(ja) if not skip(t)]
        self.assertEqual(multiset(en_links), multiset(ja_links), f'{en_path}: link targets diverge')

        en_heads = len(re.findall(r'^##+ .+$', en, re.M))
        ja_heads = len(re.findall(r'^##+ .+$', ja, re.M))
        self.assertEqual(en_heads, ja_heads, f'{en_path}: section count {en_heads} vs {ja_heads}')

        en_rows = len(re.findall(r'^\|', en, re.M))
        ja_rows = len(re.findall(r'^\|', ja, re.M))
        self.assertEqual(en_rows, ja_rows, f'{en_path}: table rows {en_rows} vs {ja_rows}')

    def test_all_pairs(self):
        for en_path, ja_path in PAIRS:
            with self.subTest(pair=en_path):
                self.check_pair(en_path, ja_path)


if __name__ == '__main__':
    unittest.main()
