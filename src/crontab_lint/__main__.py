"""Run crontab-lint as ``python -m crontab_lint``."""

import sys

from crontab_lint.cli import main

sys.exit(main())
