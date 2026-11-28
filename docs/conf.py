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
# Google-style docstrings only.
napoleon_numpy_docstring = False
autosummary_generate = True
autodoc_default_options = {"members": True}
autodoc_member_order = "bysource"

html_theme = "furo"
html_title = f"crontab-lint {release}"
