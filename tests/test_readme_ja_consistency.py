"""Mechanical consistency between README.md (English master) and README.ja.md.

The Japanese translation must not drift in anything machine-checkable:
inline-code spans (commands, paths, config keys), fenced code blocks, URLs,
and markdown link targets. Translation belongs in prose only. If a future
edit legitimately diverges, whitelist it explicitly here — never silently.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EN = (ROOT / 'README.md').read_text(encoding='utf-8')
JA = (ROOT / 'README.ja.md').read_text(encoding='utf-8')

# Cross-language links are allowed asymmetry: the JA freshness note links to
# README.md, the EN language link points at README.ja.md.
ALLOWED_CODE_ASYMMETRY = {'README.md', 'README.ja.md'}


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
    only_a = multiset(a)
    for item, n in multiset(b).items():
        only_a[item] = only_a.get(item, 0) - n
        if only_a[item] == 0:
            del only_a[item]
    missing_in_a = {k: -v for k, v in only_a.items() if v < 0}
    extra_in_a = {k: v for k, v in only_a.items() if v > 0}
    return extra_in_a, missing_in_a


class TestReadmeJaConsistency(unittest.TestCase):
    def test_inline_code_spans_match(self):
        en_codes = [c for c in inline_codes(EN) if c not in ALLOWED_CODE_ASYMMETRY]
        ja_codes = [c for c in inline_codes(JA) if c not in ALLOWED_CODE_ASYMMETRY]
        extra_en, extra_ja = diff_multiset(en_codes, ja_codes)
        self.assertEqual(extra_en, {}, f'in English but missing/different in Japanese: {list(extra_en)[:8]}')
        self.assertEqual(extra_ja, {}, f'in Japanese but not in English: {list(extra_ja)[:8]}')

    def test_fenced_code_blocks_identical(self):
        self.assertEqual(fenced_blocks(EN), fenced_blocks(JA),
                         'fenced code blocks must be byte-identical across translations')

    def test_urls_match(self):
        self.assertEqual(multiset(urls(EN)), multiset(urls(JA)), 'URL sets diverge')

    def test_link_targets_match(self):
        en_links = [t for t in link_targets(EN) if t not in ALLOWED_CODE_ASYMMETRY]
        ja_links = [t for t in link_targets(JA) if t not in ALLOWED_CODE_ASYMMETRY]
        self.assertEqual(multiset(en_links), multiset(ja_links), 'link targets diverge')

    def test_section_headings_count_matches(self):
        en_heads = re.findall(r'^##+ .+$', EN, re.M)
        ja_heads = re.findall(r'^##+ .+$', JA, re.M)
        self.assertEqual(len(en_heads), len(ja_heads),
                         f'section count diverges: EN {len(en_heads)} vs JA {len(ja_heads)}')

    def test_table_row_count_matches(self):
        en_rows = len(re.findall(r'^\|', EN, re.M))
        ja_rows = len(re.findall(r'^\|', JA, re.M))
        self.assertEqual(en_rows, ja_rows, f'table row count diverges: EN {en_rows} vs JA {ja_rows}')


if __name__ == '__main__':
    unittest.main()
