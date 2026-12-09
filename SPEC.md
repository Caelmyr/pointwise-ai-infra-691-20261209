# Press station contract

Use `python3.11 -m stack_indent --archive shift.sqlite`. Requests and responses are UTF-8 JSON objects delimited by LF. At most 4,194,304 bytes are allowed before LF. The last object may end at EOF. The terminal reports one response per record. Invalid commands do not change SQLite. Identifiers contain 1–48 ASCII letters, digits, dots, underscores or hyphens and start with a letter or digit.

## Measurements

- `measure` takes `specimen`, `press`, and `release`. Each path has 2–32,000 `[depth,load]` rows, in strictly increasing depth order even for the return trace. Each depth is an integer in [0,1,000,000] and each load is an integer in [0,1,000,000,000] or `null`. Adjacent non-null pairs support the line between them. A null reading leaves both its adjacent spans unsupported. Points outside the recorded spans have no support. An update replaces both current traces and increments the specimen revision.
- `inspect` takes `specimen` and optionally a `window` (`[lo,hi]`). Without a window it uses the entire depth span of both paths. Window bounds may be integers or exact nonnegative rational strings such as `"3/4"` or `"5.25"`. A window must have `lo < hi`. Returns measured support length, completeness, the separate `press` and `release` areas and their `signed` difference. Areas are in load ticks times depth ticks. At each supported depth compare the two observed traces. The press result counts load above release, the return result counts load above press. Each reported area is nonnegative. Points without joint support add no amount to either observed area.

## Physical release

- `anvil` creates a unique physical `anvil` with a recorded `specimen`. `take` transfers an eligible `anvil` to another shift. `inventory` gives anvils in ID order and their state (`ready`, `external`, or `sealed`).
- `order` takes `ticket`, up to 32 distinct `anvils` and up to 64 distinct `checks`. Each check supplies a `check` name, `window`, `press_max` and `release_max`. Limits may be nonnegative integers or rational strings and are bounded by 10^18. When both traces cover the whole window, over-limit checks are `held` and the rest are `eligible`; equality is eligible. With incomplete support, the check is `pending`.
- `preview` gives currently available options. Both `preview` and `seal` accept `prefer`, an anvil on the order, which takes precedence when otherwise equally many checks can be released. With equal count and without a preferred choice, the default `tie="first"` uses the first listed anvil. Set `tie="any"` in `preview` or `seal` to allow any equally eligible choice that honors the preference when possible. `seal` performs actual selection using current measurements and availability. If no anvil would release a check, the ticket remains open and no anvil is used. A repeated `seal` returns the same original report.

## Cold read

- `receipt` gives the original publication. An unsealed ticket has a null publication. `audit` takes `ticket` and `window` and reads results against the original adopted revision. The legacy summary supports the exact stored summary window only; unsupported windows are reported as `pending` with unavailable fields left null. An audit never alters receipt fields.
- `audit_many` takes `ticket` and 1–128 distinct `windows`, reports them in order, and rejects an equivalent repeated window. `verify` compares the publication, physical anvil state and available evidence. `compare` takes published tickets `left` and `right` and reports equality or differences per check. `ping` checks that the terminal is responding.

`support` takes `window` and either `specimen` or `ticket`. It lists maximal contiguous spans of joint, one-sided or absent observation, their total lengths, and the relevant revision. A summary-only ticket reports `pending` when it cannot disclose the original observation spans.

## Anvil balance range

`anvil` optionally takes `balance` with `ticks: [low, high]` and a positive `step` at most 1. Both ticks are integers from −1,000,000,000 to 1,000,000,000 inclusive. The high tick may equal the low tick. The specification remains with that physical anvil, even as its specimen receives revised measurements. On ordinary anvils with no balance range, use the original zero offset.

A tick applies one offset equal to its step times the actual tick, in recorded load units, to the press readings. Coverage is unchanged. Each candidate uses one real tick for all of the ticket's checks. Prefer the anvil and feasible tick combination that releases the most checks. Honor an explicitly preferred anvil if it attains that count. The existing first-anvil rule applies when no preference separates the candidates. Within that anvil use the tick nearest zero by default, with the lower tick first for equal distance. With `tie: "any"` any eligible anvil and common tick with the same best count may be adopted, subject to the actual anvil preference.

The preview and publication identify the actual `setting` for a balanced anvil as a `tick` and exact `offset`. All figures and check states in a publication use that same offset. Audits of another depth window and audit batches read the actual offset recorded with the original issue. `verify` checks the recorded tick and offset against the chosen anvil. Inspecting unissued stock still displays raw measurements. Legacy reports that lack a setting keep their recorded zero. No capacity release may use unrelated per-window ticks.
