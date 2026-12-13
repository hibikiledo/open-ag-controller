# Contributing

## Reports from your hardware

The project has been tested with a single AG06MK2. A report from any other unit is valuable, including "it works".
Please open an issue with:

- the model and the status line the app shows (for example `AG06 connected · firmware V1.00`), or the error text;
- macOS version and Mac type;
- what you tried from the "Not verified" list in `docs/VERIFICATION.md`, and what happened;
- if you can, a capture of the original app with your mixer (`docs/CAPTURING.md`).

If the app says the firmware is unsupported, please do not patch the check away and carry on: DSP addresses may
differ between firmware versions. Send a capture first.

## Code changes

1. Change the specification or the Python reference first when behaviour changes; the Swift code follows the
   reference, not the other way round.
2. Run `app/tools/check_all.sh` and, if you touched `spec/reference`, the `test_*.py` runners. Both must stay green.
3. Keep `AGCore` free of UI code.
4. Say in the pull request how you tested, and on what hardware if any.

## Scope

In scope: correctness against the original, support for the other AG models, missing features of the original
(Simple mode, user scenes, Sound Check, translations).

Out of scope: copying Yamaha's artwork, fonts or binary into the repository.
