"""Lay out pipe tables using the subset of HTML supported by minihtml."""

import re
import unicodedata

# Widths are in pixels, matching the font and horizontal padding in stylesheet.css.
CELL_PADDING = 14
VIEW_MARGIN = 24


def _text_width(text):
    # Approximate advances for the proportional font without measuring in the UI.
    total = 0
    for char in text:
        if unicodedata.east_asian_width(char) in "WF":
            total += 15
        elif char in "il.,:;!| ":
            total += 4
        elif char in "MWmw@":
            total += 12
        else:
            total += 10 if char.isupper() else 8
    return total


def _column_widths(rows, viewport_width):
    count = max(map(len, rows))
    available = int(viewport_width) - VIEW_MARGIN - CELL_PADDING * count
    # Leave room for at least one column of prose in addition to short fields.
    if available < 58 * count + 84:
        return []

    wanted = [52] * count
    for row in rows:
        for i, cell in enumerate(row):
            wanted[i] = max(wanted[i], _text_width(cell.get_text()[:300]) + 12)

    # Fit short columns first, then share the remaining space among longer ones.
    widths = [0] * count
    for n, i in enumerate(sorted(range(count), key=wanted.__getitem__)):
        widths[i] = min(wanted[i], available // (count - n))
        available -= widths[i]
    return [width + available // count for width in widths]


def _wrap_long_words(soup, cell, width):
    # minihtml expands inline blocks to fit unbroken paths and URLs. Break only
    # the displayed text, leaving link targets and the underlying Markdown intact.
    for node in list(cell.find_all(string=True)):
        start = 0
        for word in re.finditer(r"\S+", node):
            if _text_width(word.group()) <= width:
                continue
            used = 0
            for i in range(word.start(), word.end()):
                advance = _text_width(node[i])
                if used + advance > width:
                    node.insert_before(node[start:i])
                    node.insert_before(soup.new_tag("br"))
                    start = i
                    used = 0
                used += advance
        if start:
            node.replace_with(node[start:])


def render_tables(soup, viewport_width, inline_blocks=True):
    """Replace unsupported tables with aligned rows or stacked, labeled fields."""
    for table in soup.find_all("table"):
        rows = [
            tr.find_all(["th", "td"], recursive=False) for tr in table.find_all("tr")
        ]
        if not any(rows) or table.find("table"):
            continue
        widths = _column_widths(rows, viewport_width) if inline_blocks else []
        headings = []
        if rows[0] and rows[0][0].name == "th" and len(rows) > 1:
            headings = [cell.get_text().strip() for cell in rows[0]]
            if not widths:
                rows = rows[1:]

        grid = soup.new_tag("div", attrs={"class": "md-table"})
        for cells in rows:
            row = soup.new_tag("div", attrs={"class": "md-row"})
            if cells and cells[0].name == "th":
                row["class"] = "md-row md-header"
            for i, cell in enumerate(cells):
                align = cell.get("align")
                cell.name = "div"
                cell.attrs = {}
                if not cell.contents:
                    cell.string = "\u00a0"
                if widths:
                    if align not in ("center", "right"):
                        align = "left"
                    cell["class"] = "md-cell"
                    cell["style"] = "width: {}px; text-align: {}".format(
                        widths[i], align
                    )
                    width = widths[i]
                else:
                    cell["class"] = "md-field"
                    width = max(60, viewport_width - VIEW_MARGIN - CELL_PADDING)
                    if i < len(headings) and headings[i]:
                        label = soup.new_tag("b")
                        label.string = headings[i] + ": "
                        cell.insert(0, label)
                _wrap_long_words(soup, cell, width - 8)
                row.append(cell)
            grid.append(row)
        table.replace_with(grid)
