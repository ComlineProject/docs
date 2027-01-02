# Validators

## In generated code

In Rust, every struct, error and function-params struct with something to
check implements `comline_runtime::validation::Validate`. That includes checks
on its own fields, through an alias, or further down in a nested struct or an
array element.

```rust
use comline_runtime::validation::Validate;

account.validate()?;        // Err(ValidationErrors): every failed check
account.validate_first()?;  // Err(ValidationError): the first one
```

Each `ValidationError` carries `field`, the path to the failing value
(`friends[1]`), and `message`, the validator's message with its placeholders
filled in (`friends[1] must be at least 2 characters`). An absent `optional`
field skips its checks.

Decoding runs the checks for you by default (`validate_on_decode = "collect"`
in `comline.toml`; `"first"` stops at the first failure), and a provider
refuses a call whose arguments fail them. Turning that off is a give-up with
its reason, `validate_on_decode = { off = "why" }`; then nothing runs until you
call `validate()`. See
[`validate_on_decode`](../../reference/package/user-configuration.md#validate_on_decode).

Properties are filled in when the code is generated: the argument you wrote,
else the property's default, with constants resolved. Nothing about the
validator exists at run time beyond the checks themselves.
