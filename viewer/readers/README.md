# agent-data-readers

The crate that reads the session files of the coding agents. It is a copy of the folder `readers/` of [agent_data_duckdb](https://github.com/axsaucedo/agent_data_duckdb), commit `b04ad1c38dc3d6d6e95afc378852931b6840faa8` of 25 December 2026, under the MIT licence in [LICENSE](LICENSE). Nothing in it is changed. The files in `test/data_cursor` come from the folder of that name at the root of the same commit, since the tests of the crate look for them here. They are made up, and `make test-readers` runs those tests.

It lives there, and the DuckDB extension is built on it too. Change it there and copy it again, so that the two do not drift apart. A git dependency on that repository is the better end, and is one line in `viewer/Cargo.toml`.
