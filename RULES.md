# Rules

Codes are `<severity><class><number>`. The severity is one of:

| Severity | Meaning |
| --- | --- |
| `E` error | cron rejects the line |
| `W` warning | cron accepts it, but it is risky or does not do what it seems to |
| `N` note | something that depends on how cron was built, to check by hand |
| `S` style | valid and working, but could be written more simply |

The class follows the order in which things appear in a crontab:

| Class | Covers |
| --- | --- |
| `x1xx` | [File and line structure](#file-and-line-structure) |
| `x2xx` | [Environment variables](#environment-variables) |
| `x3xx` | [Schedule](#schedule) |
| `x4xx` | [User field](#user-field) |
| `x5xx` | [Command](#command) |
| `x9xx` | [Linter directives](#linter-directives) |

`crontab-lint --list-rules` lists them too. Some rules only apply to some
dialects, and the message tells what the dialect does.

## Active rules

### File and line structure

| Code | Severity | Description |
| --- | --- | --- |
| E101 | error | line is neither a job, an environment assignment nor a comment |
| E102 | error | missing newline at end of file |
| E103 | error | line holding only a carriage return (DOS line ending) |
| W101 | warning | trailing backslash, but the dialect does not join lines |
| W102 | warning | too many entries: the dialect ignores the ones after the limit |
| W103 | warning | comment ending with a backslash: the next line joins the comment |
| W104 | warning | carriage return ending a job: cron keeps it in the command |
| W105 | warning | DOS line endings: the first line ending with a carriage return |

### Environment variables

| Code | Severity | Description |
| --- | --- | --- |
| E201 | error | environment assignments are not supported by the dialect |
| E202 | error | MAILTO or MAILFROM contains characters crontab refuses |
| W201 | warning | jobs are defined but MAILTO is never set |
| W202 | warning | MAILTO is set only after the first job, which does not get it |
| W203 | warning | MAILTO is empty: no mail is sent, errors go unnoticed |
| W204 | warning | variable is ignored by the dialect |
| W205 | warning | quotes are kept as part of the value |
| W206 | warning | assignment ignored or truncated by the dialect |
| W207 | warning | MAILTO or MAILFROM contains characters cron refuses to mail with |
| W208 | warning | RANDOM_DELAY is not a number of minutes from 0 to 1440 |
| N201 | note | variable honored or not depending on how cron was built |

### Schedule

| Code | Severity | Description |
| --- | --- | --- |
| E301 | error | fewer than 5 time fields |
| E302 | error | unknown or unsupported @special schedule |
| E303 | error | invalid time field value: not a number or known name, or empty |
| E304 | error | time field value out of range |
| E305 | error | reversed random range, e.g. 30~0 |
| E306 | error | time field syntax not supported by the dialect |
| E307 | error | invalid step: not a positive number, or not after a range or * |
| W301 | warning | day-of-month and day-of-week both restricted: either one matches |
| W302 | warning | the date never occurs (e.g. February 30th): the job never runs |
| W303 | warning | reversed range wraps around, e.g. hours 22-2 are 22-23,0-2 |
| W304 | warning | day-of-month step counts from day 0: */2 matches even days |
| W305 | warning | step too large for the range: only its first value matches |
| W306 | warning | reversed range, e.g. 5-1: cron accepts it, but it matches nothing |
| W307 | warning | '~' ends the field: the dialect ignores the rest of it |
| N301 | note | @special schedule supported or not depending on how cron was built |
| S301 | style | useless step /1: */1 is the same as * |
| S302 | style | day-of-week */7 only matches Sunday (0 and 7): write 0 |
| S303 | style | range over the whole field, e.g. 0-59: write * |
| S304 | style | single-value range, e.g. 5-5: write 5 |
| S305 | style | list element already covered by the rest of the list |

### User field

| Code | Severity | Description |
| --- | --- | --- |
| E401 | error | the dialect has no system crontabs |
| E402 | error | missing user field (system crontab) |
| E403 | error | invalid user name |

### Command

| Code | Severity | Description |
| --- | --- | --- |
| E501 | error | missing command |
| E502 | error | command starts with '*': likely an extra time field |
| W501 | warning | unescaped '%' in command: the rest of the line is sent to stdin |
| W502 | warning | '#' inside a word or quotes cuts the line: the rest is ignored |
| W503 | warning | missing command: the dialect runs nothing or ignores the line |

### Linter directives

| Code | Severity | Description |
| --- | --- | --- |
| E901 | error | invalid crontab-lint directive |
| E902 | error | unknown rule code in directive |
| E903 | error | unknown dialect in directive |
| E904 | error | obsolete rule code in directive |
| E905 | error | duplicated dialect directive |
| W901 | warning | disable directive that suppresses nothing |
| W902 | warning | deprecated rule code |

## Deprecated rules

A deprecated rule is still reported, but it will be removed or replaced in the
next major release: its messages and `--list-rules` tell which of the two will
happen, the release that deprecated it and, if planned, the one that will make
it obsolete. Naming it in a directive, in the configuration file or on the
command line still works, and also applies to its replacement, which reports
the same problems. A W902 warning tells what to do: with the other problems of
the crontab for a directive, on stderr for the configuration file and the
command line. As any rule, W902 sets the exit status to 1, and it can be
disabled. A directive only applies from the next line, so `disable=W902,W208`
still reports the W902 of its own W208, and W901 reports that disable as
unused: disable W902 on an earlier line, in the configuration file or on the
command line.

None yet.

## Obsolete rules

An obsolete rule is no longer reported, and its code is never reused. Naming it
is an error that tells what to use instead, and since which release: E904 in a
directive, a usage error in the configuration file or on the command line.
Prefixes such as `E2` are not changed, as they never named one rule.

None yet.
