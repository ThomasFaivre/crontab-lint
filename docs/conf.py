"""Sphinx configuration of the crontab-lint documentation."""

import importlib.metadata

project = "crontab-lint"
author = "Thomas Faivre"
release = importlib.metadata.version("crontab-lint")

extensions = [
    "myst_parser",
    "sphinx.ext.autodoc",
    "sphinx.ext.autosummary",
    "sphinx.ext.napoleon",
]
# Anchors for the headings, which RULES.md links to.
myst_heading_anchors = 3
# Google-style docstrings only.
napoleon_numpy_docstring = False
autosummary_generate = True
autodoc_default_options = {"members": True}
autodoc_member_order = "bysource"
# Pygments has no lexer for the crontab examples of the README.
suppress_warnings = ["misc.highlighting_failure"]

html_theme = "furo"
html_title = f"crontab-lint {release}"
