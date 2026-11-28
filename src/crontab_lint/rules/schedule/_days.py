"""What the checks on the days of a job share."""

from crontab_lint.fields import FieldValues
from crontab_lint.syntax import Job


def schedule_values(job: Job) -> tuple[FieldValues, ...] | None:
    """Return the values of the 5 time fields of a job, if they are all valid."""
    values = tuple(field.values for field in job.fields if field.values is not None)
    if not job.fields or len(values) != len(job.fields):
        return None
    return values
