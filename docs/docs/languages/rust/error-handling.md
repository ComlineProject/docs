# Error handling

In comline there is two layers for error handling, the two ends see different shapes,
because they can fail in different ways.

In the provider-side, your trait methods return `Result<R, Fault<E>>` meanwhile,
in the client-side, every generated method returns `Result<R, CallError<E>>`:

```rust
pub enum Fault<E> {          // provider side
    App(E),                  // a schema error, declared with `!`
    Internal,                // a failure the schema does not describe
}

pub enum CallError<E> {      // client side
    App(E),                  // the provider raised a schema error
    Runtime(RuntimeError),   // transport, envelope, decode, timeout, fault, …
}
```

`App` is the same thing on both sides: "the call reached the provider and
it said no, here's why, typed." It is the half the schema defines, and `E`
is the generated error type for that function.

`Fault::Internal` is the other half of the provider's story. An
implementation can fail in ways its schema never described — a dead
database, a poisoned lock — and `Internal` is how it says so instead of
panicking inside the dispatcher. Nothing about it crosses the wire: the
caller learns only `RuntimeError::Provider`, because there is no wire
representation for arbitrary provider detail and inventing one would leak
your internals to everyone who calls you. Log the real reason your own
side; return `Fault::Internal`.

That is also why `E` being uninhabited costs you nothing.
`Fault<Infallible>` is still inhabited, so a function declaring no `!` can
still fail — it just cannot fail in a way the *schema* named.

`CallError::Runtime` is everything that isn't the schema's business — a
dropped connection, a decode failure, a `Handshake` mismatch, a
`call_with_timeout` that never got a reply, or the peer's
`Fault::Internal` arriving as `RuntimeError::Provider`. Match on
`CallError::App` the same way you'd match the error enum directly; treat
`Runtime` as the category of failure your retry/reconnect logic cares
about, not something to pattern-match variant by variant.

`?` works on the provider side: `Fault<E>` has `From<E>`, so a helper
returning the schema's own error type threads through without ceremony.

## What a raised error prints

Each generated error struct, and each error enum with variants, gets a
`Display` built from the `message` its `error` declaration requires — so
the sentence you wrote in the schema is what `{}` and `.to_string()`
produce, with `{self.field}` placeholders filled in:

```ids title="errors.ids"
error NotFound {
    message = f"no entry for {self.key}"
    key: string
}
```

```rust title="user_impl.rs"
NotFound { key: "k".into() }.to_string()   // "no entry for k"
```

An error enum delegates to whichever error it holds, so printing
`MailSendMessageError` prints the raised error's own message.

Every generated error, and every error enum, also implements
`core::error::Error`, so it works with `?` into `Box<dyn Error>` and with
error-reporting crates, in `no_std` code too.
