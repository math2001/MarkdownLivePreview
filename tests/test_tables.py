"""Run `python -m unittest discover -s tests` from the checkout with bs4 installed."""

import os
import sys
import types
import unittest
from importlib import import_module

from bs4 import BeautifulSoup

# Mimic Sublime's package loader without importing the editor-only entry point.
package = types.ModuleType("_preview_test")
package.__path__ = [os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
sys.modules[package.__name__] = package
convert = import_module(".markdown2html", package.__name__).markdown2html


TABLE = """\
| ID | Description | Count |
| :---: | --- | ---: |
| A | **Important** text with `code` and a [link](https://example.org/). | 1 |
| B | | 2 |
"""


def render(source, width=800, inline_blocks=True):
    resources = {"stylesheet": "", "inline_blocks": inline_blocks}
    return BeautifulSoup(convert(source, "", None, resources, width), "html.parser")


class TableTests(unittest.TestCase):
    def test_shared_widths_alignment_and_empty_cells(self):
        html = render(TABLE)
        self.assertIsNone(html.table)
        rows = html.select(".md-row")
        self.assertEqual(len(rows), 3)
        self.assertIn("md-header", rows[0]["class"])
        styles = [cell["style"] for cell in rows[0].select(".md-cell")]
        self.assertIn("text-align: center", styles[0])
        self.assertIn("text-align: right", styles[2])
        for row in rows[1:]:
            self.assertEqual([c["style"] for c in row.select(".md-cell")], styles)
        self.assertEqual(rows[2].select(".md-cell")[1].get_text().strip(), "")
        widths = [int(s.split("px")[0].split(":")[1]) for s in styles]
        self.assertGreater(widths[1], widths[0])
        self.assertLessEqual(sum(widths) + 14 * len(widths), 800)

    def test_stacked_fields_for_small_panes_and_older_builds(self):
        for html in (render(TABLE, 220), render(TABLE, inline_blocks=False)):
            self.assertFalse(html.select(".md-cell"))
            self.assertEqual(len(html.select(".md-field")), 6)
            self.assertEqual(html.select(".md-field")[0].get_text(), "ID: A")
            self.assertEqual(html.strong.string, "Important")
            self.assertEqual(html.code.string, "code")
            self.assertEqual(html.a["href"], "https://example.org/")

    def test_long_link_breaks_only_inside_label(self):
        url = "https://example.org/" + "x" * 100
        html = render("A | B\n--- | ---\n1 | [{0}]({0})".format(url), 440)
        self.assertIsNotNone(html.a.br)
        self.assertEqual(html.a.get_text(), url)
        self.assertEqual(html.a["href"], url)

    def test_multiple_tables_escaped_pipes_and_unicode(self):
        html = render(TABLE + "\nA | B\n--- | ---\na\\|b | café 日本語")
        self.assertEqual(len(html.select(".md-table")), 2)
        self.assertIn("a|b", html.get_text())
        self.assertIn("café 日本語", html.get_text())

    def test_code_blocks_and_plain_text_are_not_tables(self):
        html = render("A | B\n\n```\n" + TABLE + "```\n")
        self.assertFalse(html.select(".md-table"))
        self.assertEqual(html.p.string, "A | B")
        self.assertIn("Description", html.pre.get_text())
