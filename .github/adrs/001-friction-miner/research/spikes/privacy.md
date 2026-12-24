# Spike 6: privacy

Run on 2026-12-24, macOS 27.3, with `sh privacy/run.sh`. The profile is [no-leak.sb](privacy/no-leak.sb). The script makes three throwaway folders and its own local listener, and removes them at the end. It tries the real folders only inside the sandbox, and only after the denial held on the throwaway ones.

| Tried from Python | Outside, throwaway | Inside, throwaway | Inside, real folders |
|---|---|---|---|
| TCP connect to the listener | works | refused | refused |
| UDP send | works | refused | refused |
| DNS lookup | answers | no answer | no answer |
| Create a new file, three folders | works | refused, 3 of 3 | refused, 3 of 3 |
| Read session files, three folders | works | works | works, 50 files each |

## What to know when reusing it

- The profile takes three parameters, `CLAUDE`, `CODEX` and `COPILOT`. Pass real paths, as the script does with `realpath`.
- Unix sockets are covered by the same rule, by the documented meaning of `network*`. We did not try one.
- Writes elsewhere stay allowed, so the tool can store its counts. The profile does not stop the tool from writing message text into its own store. That needs the search for fixture text.
- We did not try to leak through another program that already runs, for example by asking macOS to open a page. The profile allows talking to such services.
- `sandbox-exec` is marked deprecated by Apple. It works on this version.
