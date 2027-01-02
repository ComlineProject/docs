# Cargo Dependencies

To use comline's runtime

## Add the runtime

The runtime isn't on crates.io yet, so depend on it by git rev. The generated
`Cargo.toml` already has the right pin.

```toml title="Cargo.toml"
[dependencies]
comline-runtime = { git = "https://github.com/ComlineProject/runtime", rev = "…" }
```
