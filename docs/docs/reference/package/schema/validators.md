# Validators


!!! warning "Run in Rust; TypeScript not yet"
    `comline package build` verifies validators: an unknown validator name, a validator
    put on a value of a type it doesn't apply to, a keyword argument that isn't
    a property or whose literal type is wrong, a missing argument for a property
    without a default, or an undeclared `params.*` reference all fail the build. Generated **Rust** code then
    [runs them](../../../languages/rust/validators.md#in-generated-code). Generated TypeScript doesn't yet: it
    generates the types without the checks, and `comline generation` warns. See
    [TypeScript's language reference](../../languages/typescript.md#code-generation).