"""Self-contained panel: credentials stay in memory; data is rendered as text.

Assembled from small modules kept flat in server/, which the update package includes.
"""
from server.dashboard_logic import LOGIC
from server.dashboard_markup import MARKUP
from server.dashboard_script import SCRIPT
from server.dashboard_style import STYLE

HTML = ('<!doctype html><html lang="pt-BR"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<title>TracerTransfer · Painel</title>\n'
        '<style>' + STYLE + '</style>\n' + MARKUP +
        "<script>\n'use strict';\n" + LOGIC + SCRIPT + '</script></html>\n')
