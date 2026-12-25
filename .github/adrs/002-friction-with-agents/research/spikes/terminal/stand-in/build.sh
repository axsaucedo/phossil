#!/bin/sh
# Builds the extension of the worktree against the stand-in, for DuckDB 1.5.5 on this Mac.
~/.cargo/bin/cargo build --release --offline --manifest-path tmp/trials/term/ext/Cargo.toml --target-dir tmp/trials/term/target -j 4 2>&1 | grep -vE '^warning|^ +(\||=|-->)' | tail -40
~/.pyenv/versions/3.13.6/bin/python3 extension-ci-tools/scripts/append_extension_metadata.py -l tmp/trials/term/target/release/libagent_data.dylib -n agent_data -o "$1" -p osx_arm64 -dv v1.5.5 -ev spike --abi-type C_STRUCT_UNSTABLE >/dev/null && ls -la "$1"
