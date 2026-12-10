# Root cause tracing

A bug often shows deep in the call stack: a null where a count was expected, a file written to
the wrong folder, a frame with the wrong grain. Fixing it where the error appears treats the
symptom. Trace the bad value back through the call chain to where it was first wrong, and fix it
there.

**Use it when** the error happens far from the entry point, the stack trace is long, or it is
unclear where an invalid value came from.

## The process

1. **Observe the symptom.** The exact error, or the exact wrong value and where it was seen.
2. **Find the immediate cause.** The line that raises, or that writes the wrong value.
3. **Ask what called it, and with what.** Read the caller and the value it passed. Was the value
   already wrong there?
4. **Keep going up** until you reach the first place where the value is wrong while its inputs
   are right. That is the source.
5. **Fix at the source.** If the source is bad input, validate it at the boundary (config load,
   the data contract), which makes the bug impossible instead of handled (`CLAUDE.md` §1 rule 8).

If the chain cannot be followed any further, say so and report what is known. Do not patch the
symptom and call it fixed.

## When the chain cannot be read from the code

Add temporary instrumentation right before the failing operation, run once, and remove it after:

- `traceback.print_stack()` shows the complete call chain that led there.
- Print the value together with its context: the path, the period, the config field it came from,
  the shape and dtypes of a frame.
- Print before the operation, not after it fails.
- Run the one test with `pytest -s` so the output is not captured.

## Which test leaves something behind

If a file or a table appears during the tests and it is unclear which test writes it, run the test
files one by one (`pytest tests/<file>.py`) and check after each. Stop at the first one that
leaves it.
