# SPDX-License-Identifier: GPL-3.0-or-later
import hashlib
from urllib.parse import quote

from ..common import Mismatch

CSS_NAME = b'chrome/browser/skin/classic/browser/browser.css'

# NextKDE shared/firefox/window-buttons.css, verbatim. Glyphs and the hover
# block are filled in by render_theme() so the visual values live in one place.
# Copyright (C) NextKde contributors, GPL-3.0-or-later.
THEME_BEGIN = '/* NextKde Firefox buttons: begin */'
THEME_END = '/* NextKde Firefox buttons: end */'
# SHA-256 of the exact UTF-8 block (including both markers) from 31665fc.
# Keep this independent of the current renderer and its SVGs.
HISTORICAL_THEME_HASHES = {
    'd0365187b38d2cc0a080610a0d960bdef436e4a50daaa787d45c640b372e12da',
}
THEME_TEMPLATE = '''\
/* Style Firefox's existing browser-chrome buttons. No replacement widgets. */
@-moz-document url("@DOCUMENT@") {
  :root@ROOT@[customtitlebar] .titlebar-buttonbox {
    align-items: center !important;
    gap: 0 !important;
    padding-inline: 8px !important;
  }
  :root@ROOT@[customtitlebar] .titlebar-button:is(.titlebar-close, .titlebar-min, .titlebar-max, .titlebar-restore) {
    -moz-window-dragging: no-drag !important;
    appearance: none !important;
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    border-radius: 0 !important;
    padding: 7px !important;
    min-width: 28px !important;
    width: 28px !important;
    height: 28px !important;
    color: black !important;
  }
  :root@ROOT@[customtitlebar] .titlebar-button > .toolbarbutton-icon {
    appearance: none !important;
    list-style-image: none !important;
    box-sizing: border-box !important;
    width: 14px !important;
    height: 14px !important;
    padding: 0 !important;
    border-radius: 50% !important;
    border: .75px solid var(--kos-button-border) !important;
    background-color: var(--kos-button-color) !important;
    background-image: var(--kos-visible-glyph, var(--kos-button-glyph)) !important;
    background-size: 100% 100% !important;
    background-position: center !important;
    background-repeat: no-repeat !important;
    opacity: 1 !important;
  }
  .titlebar-close { --kos-button-color: #ff5f57; --kos-button-border: #e0443e; --kos-button-glyph: @CLOSE@; }
  .titlebar-min { --kos-button-color: #febc2e; --kos-button-border: #dea123; --kos-button-glyph: @MINIMIZE@; }
  .titlebar-max, .titlebar-restore { --kos-button-color: #28c840; --kos-button-border: #1aab29; --kos-button-glyph: @MAXIMIZE@; }
  :root[sizemode="maximized"] .titlebar-max, .titlebar-restore { --kos-button-glyph: @RESTORE@; }
  :root:-moz-window-inactive .titlebar-button {
    --kos-button-color: #9a9a9e;
    --kos-button-border: #828286;
  }
  :root@ROOT@[customtitlebar] .titlebar-button:hover > .toolbarbutton-icon { filter: brightness(1.06); }
  :root@ROOT@[customtitlebar] .titlebar-button:active > .toolbarbutton-icon { filter: brightness(.9); }
  @HOVER@
}
'''

# Shapes and proportions from NextKDE tools/integration/firefox_buttons.py.
THEME_SHAPES = {
    'CLOSE': '<path d="M3.92 3.92L10.08 10.08M10.08 3.92L3.92 10.08" stroke="black" stroke-opacity=".627" stroke-width="2.24" stroke-linecap="round"/>',
    'MINIMIZE': '<path d="M3.92 7H10.08" stroke="black" stroke-opacity=".627" stroke-width="2.24" stroke-linecap="round"/>',
    'MAXIMIZE': '<path d="M3.22 3.22H8.66L3.22 8.66ZM10.78 10.78H5.34L10.78 5.34Z" fill="black" fill-opacity=".753"/>',
    'RESTORE': '<path d="M6.77 6.77H1.33L6.77 1.33ZM7.23 7.23H12.67L7.23 12.67Z" fill="black" fill-opacity=".753"/>',
}
# Same interaction as the previous patch: coloured dots by default, glyphs
# when the pointer or keyboard focus enters the button group. Declared on
# .titlebar-button so var(--kos-button-glyph) resolves on the button itself.
THEME_HOVER = (
    '.titlebar-buttonbox { --kos-visible-glyph: none; }\n'
    '  .titlebar-buttonbox:is(:hover, :focus-within) .titlebar-button { --kos-visible-glyph: var(--kos-button-glyph); }'
)

# Exact strings written by the kos-omni-trial patch, used to migrate jars
# produced by earlier releases of this script.
LEGACY_MARKER = 'kos-omni-trial'
LEGACY_SHAPES = {
    'min': '<path d="M3.2 7h7.6" fill="none" stroke="black" stroke-opacity=".72" stroke-width="2.6" stroke-linecap="round"/>',
    'max': '<path d="M2.7 2.7h6.2L2.7 8.9zM11.3 11.3H5.1L11.3 5.1z" fill="black" fill-opacity=".72"/>',
    'restore': '<path d="M6.9 6.9H.7L6.9 .7zM7.1 7.1h6.2L7.1 13.3z" fill="black" fill-opacity=".72"/>',
    'close': '<path d="M3.6 3.6l6.8 6.8M10.4 3.6L3.6 10.4" fill="none" stroke="black" stroke-opacity=".72" stroke-width="2.6" stroke-linecap="round"/>',
}
LEGACY_COLORS = {'min': '#febc2e', 'max': '#28c840', 'restore': '#28c840', 'close': '#ff5f57'}
LEGACY_HOVER = '''
.titlebar-buttonbox {
  --titlebar-button-size: 14px; /* kos-omni-trial */
  --titlebar-button-spacing: 6px;
  --titlebar-button-end-spacing: 12px;
}
.titlebar-buttonbox:is(:hover, :focus-within) :is(.titlebar-min, .titlebar-max, .titlebar-restore, .titlebar-close) > .toolbarbutton-icon {
  background-image: var(--caption-glyph); /* kos-omni-trial */
}
.titlebar-min:is(:hover, :hover:active) > .toolbarbutton-icon {
  background-color: #ffd060; /* kos-omni-trial */
}
.titlebar-max:is(:hover, :hover:active) > .toolbarbutton-icon,
.titlebar-restore:is(:hover, :hover:active) > .toolbarbutton-icon {
  background-color: #34d058; /* kos-omni-trial */
}
.titlebar-button.titlebar-close:is(:hover, :hover:active) > .toolbarbutton-icon {
  background-color: #ff6b66; /* kos-omni-trial */
}
'''
LINES = {
    'min': 'background-image: -moz-symbolic-icon(window-minimize-symbolic);',
    'max': 'background-image: -moz-symbolic-icon(window-maximize-symbolic);',
    'restore': 'background-image: -moz-symbolic-icon(window-restore-symbolic);',
    'close': 'background-image: -moz-symbolic-icon(window-close-symbolic);',
}
ANCHOR = '.titlebar-return-to-opener {'
GLYPH_LINE = 'background-image: var(--kos-visible-glyph, var(--kos-button-glyph));'


def svg_uri(body):
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 14 14">' + body + '</svg>'
    return 'url("data:image/svg+xml,' + quote(svg, safe='') + '")'


def legacy_uri(body):
    svg = "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 14 14'>" + body + "</svg>"
    return 'url("data:image/svg+xml,' + quote(svg, safe='') + '")'


def legacy_icon_rule(kind):
    return (
        f'    --caption-glyph: {legacy_uri(LEGACY_SHAPES[kind])}; /* {LEGACY_MARKER} */\n'
        f'    background-color: {LEGACY_COLORS[kind]};\n'
        f'    background-image: none;\n'
        f'    background-size: 10px 10px;'
    )


def render_theme(document='chrome://browser/content/browser.xhtml', root='#main-window'):
    text = THEME_TEMPLATE
    for key, shape in THEME_SHAPES.items():
        text = text.replace('@' + key + '@', svg_uri(shape))
    text = text.replace('@HOVER@', THEME_HOVER)
    text = text.replace('@DOCUMENT@', document).replace('@ROOT@', root)
    if '@HOVER@' in text or '@DOCUMENT@' in text or '@ROOT@' in text or any(
            '@' + key + '@' in text for key in THEME_SHAPES):
        raise Mismatch('theme placeholder was not replaced')
    return THEME_BEGIN + '\n' + text + THEME_END


def migrate_legacy(css):
    if css.count(LEGACY_HOVER) != 1:
        raise Mismatch('legacy patch is modified or incomplete (hover block)')
    out = css.replace(LEGACY_HOVER, '', 1)
    for kind, line in LINES.items():
        rule = legacy_icon_rule(kind)
        if out.count(rule) != 1:
            raise Mismatch(f'legacy patch is modified or incomplete ({kind} button)')
        out = out.replace(rule, line, 1)
    if LEGACY_MARKER in out or '--caption-glyph' in out:
        raise Mismatch('legacy patch is modified or incomplete (unexpected legacy rules remain)')
    return out


class Sheet:
    def __init__(self, name, document, root, anchor):
        self.name = name
        self.document = document
        self.root = root
        self.anchor = anchor


BROWSER = Sheet(CSS_NAME, 'chrome://browser/content/browser.xhtml', '#main-window', ANCHOR)
SHEETS = (BROWSER,)


def check_theme(css, sheet):
    for label, marker in (('begin', THEME_BEGIN), ('end', THEME_END)):
        count = css.count(marker)
        if count == 0:
            raise Mismatch(f'missing theme {label} marker')
        if count > 1:
            raise Mismatch(f'duplicate theme {label} marker')
    start = css.index(THEME_BEGIN)
    end = css.index(THEME_END)
    if end < start:
        raise Mismatch('theme end marker precedes begin marker')
    end += len(THEME_END)
    block = css[start:end]
    current = render_theme(sheet.document, sheet.root)
    if block == current:
        return None
    if hashlib.sha256(block.encode('utf-8')).hexdigest() not in HISTORICAL_THEME_HASHES:
        raise Mismatch('unrecognized or modified theme block')
    return css[:start] + current + css[end:]


def rewrite(css, sheet):
    if THEME_BEGIN in css or THEME_END in css:
        return check_theme(css, sheet)
    if GLYPH_LINE in css or '--kos-button-glyph:' in css:
        raise Mismatch('missing both theme markers')
    if LEGACY_MARKER in css or '--caption-glyph' in css:
        css = migrate_legacy(css)
    for kind, line in LINES.items():
        if css.count(line) != 1:
            raise Mismatch(f'{kind} button rule appears {css.count(line)} times')
    if css.count(sheet.anchor) != 1:
        raise Mismatch('caption anchor is missing')
    out = css
    for line in LINES.values():
        out = out.replace(line, GLYPH_LINE, 1)
    if 'window-close-symbolic' in out:
        raise Mismatch('a symbolic caption icon survived the rewrite')
    theme = render_theme(sheet.document, sheet.root)
    return out.replace(sheet.anchor, theme + '\n' + sheet.anchor, 1)
