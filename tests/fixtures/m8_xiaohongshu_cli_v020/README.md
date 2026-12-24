# xiaohongshu-cli v0.2.0 capture set

Captured command outputs from the macOS ARM64 v0.2.0 experiment. These files contain stdout/stderr, help text and recorded process exit codes only. They do not include the third-party binary, source tree, Cookie values, or account credentials.

The output for `xhs feed -n 5 --rate 2s --no-cache -o jsonl` is empty on stdout; stderr contains the CLI `-101` account-state/login-or-rate-limit message. `xhs feed --list` prints category names and is not a note sample. The CLI help outputs mention option names such as Cookie/xsec token, but no supplied token value is present.

`binary_sha256.txt` records the checksum of the locally tested binary; the binary itself is not included in the repository. This capture set does not contain per-account raw responses for the earlier 12-account pass.
