# Application state

Where state lives once an application has more than one protocol: the
providers that serve calls, the state they share, and the connection that the
rest of the application calls the peer through.

For this page, let's presume the following snippet as context:

```ids title="article.ids"
struct Article {
    title: char[42]
    subject: char[100]
}

protocol Articles {
    function send(article: Article);
    function count() -> u64;
    function list() -> Article[max 64];
}
```

## State lives on the provider

Every function of a protocol is a method of the same trait, and each takes
`&self`. The type implementing it is the place for the state its functions
use. Mutation goes through `Mutex` or atomics, as with any `&self`:

```rust title="server.rs"
use std::sync::{Arc, Mutex};

#[derive(Clone, Default)]
struct ArticlesServer {
    board: Arc<Mutex<Vec<Article>>>,
}

impl Articles for ArticlesServer {
    fn send(&self, _peer: &mut impl Peer, article: Article) {
        // A notification has no reply to carry an error in.
        if let Ok(mut board) = self.board.lock() {
            board.push(article);
        }
    }

    fn count(&self, _peer: &mut impl Peer) -> Result<u64, Fault<ArticlesCountError>> {
        let board = self.board.lock().map_err(|_| Fault::Internal)?;
        Ok(board.len() as u64)
    }

    // list …
}
```

Whether connections share that state is decided where the provider is made:

- **Shared by every connection:** make one provider and hand each connection
  a clone. The `Arc` makes the clones point at the same board.
- **One per connection:** make a new provider for each accepted connection.
  State that belongs to one peer, such as who it signed in as, goes here.

A blocking `Connection` serves on the thread that runs it, so serving several
peers at once takes a thread per connection, each with its clone:

```rust
let articles = ArticlesServer::default();

for stream in listener.incoming() {
    let stream = stream?;
    let articles = articles.clone();
    thread::spawn(move || serve(Tcp::new(stream), Services::new().with_articles(articles)));
}
```

## Many protocols: build the state once

What gets wired up grows with the protocols, not with the functions. Fifty
functions across six protocols are six providers, and a function added to a
protocol reaches the same `self` as the others with no new wiring.

Build the application's state once in `main`, and give each provider what it
needs:

```rust title="main.rs"
pub struct AppState {
    pub articles: ArticleStore,
    pub users: UserStore,
}

let app = Arc::new(AppState::load()?);

let services = Services::new()
    .with_articles(ArticlesServer { app: app.clone() })
    .with_users(UsersServer { app: app.clone() });
```

Keep the providers thin: a function turns the wire types into a call on the
application's own types and back. Those types hold their own dependencies as
fields, so code further down calls methods on what it already has, rather
than taking state through its arguments:

```rust
impl Articles for ArticlesServer {
    fn count(&self, _peer: &mut impl Peer) -> Result<u64, Fault<ArticlesCountError>> {
        Ok(self.app.articles.len() as u64)
    }
}
```

!!! tip "Globals"
    A `static` set once in `main`, a `OnceLock<AppState>` behind an
    `app()` accessor, also works, and saves passing `app.clone()` to each
    provider. It costs a test its own state: tests running in parallel share
    it, and so do a server and a client started in one test process. If you
    use one, keep it to that single value rather than a `static` per store,
    so moving to fields later stays a mechanical change.

## Calling the peer from anywhere

Code that isn't a handler sometimes needs to call the peer: a scheduled job,
a request handler of a web framework, a command the user typed. How to give it
the connection depends on the driver.

**Async.** Share the handle. It's cheap to clone and its senders take
`&self`, so it needs no lock: [Sharing one connection across the
app](connections.md#sharing-one-connection-across-the-app).

**Blocking.** A blocking `Connection` is `!Send`: it stays on the thread that
dialled it ([runtime#165](https://github.com/ComlineProject/runtime/issues/165)).
A `Mutex` around one works only within that thread; shared across threads, it
doesn't compile.

Instead, give the connection to one thread and send that thread closures to
run on it. The thread knows nothing about the protocols, so a function added
to one needs no code here:

```rust title="client.rs"
use std::sync::OnceLock;
use std::sync::mpsc::{self, Receiver, Sender};
use std::thread;

use comline_runtime::contract::TransportOp;

/// Runs on the connection's thread, given the connection or the error dialling
/// it failed with. Returns whether the connection is still up.
type Job = Box<dyn FnOnce(Result<&mut Connection<Tcp>, RuntimeError>) -> bool + Send>;

static JOBS: OnceLock<Sender<Job>> = OnceLock::new();

/// Start the thread that owns the connection. It dials on the first call.
pub fn init(addr: &str) {
    let addr = addr.to_owned();
    let (tx, rx) = mpsc::channel();
    JOBS.set(tx).expect("init called twice");
    thread::spawn(move || owner(addr, rx));
}

/// The only code that touches the connection. It dials on the first job,
/// and again on the next one after the connection drops.
fn owner(addr: String, jobs: Receiver<Job>) {
    let mut conn = None;

    for job in jobs {
        let dialled = match conn.take() {
            Some(c) => Ok(c),
            None => Tcp::connect(&addr).and_then(connect),
        };
        match dialled {
            Ok(mut c) => {
                if job(Ok(&mut c)) {
                    conn = Some(c);
                }
            }
            Err(e) => {
                job(Err(e));
            }
        }
    }
}
```

Callers hand it a closure and wait for what the closure returns. Whether the
connection is still up is read off the result, so redialling needs to know
which errors mean it dropped:

```rust title="client.rs"
/// An error that says whether the connection is gone.
pub trait Dropped {
    fn dropped(&self) -> bool;
}

impl Dropped for RuntimeError {
    fn dropped(&self) -> bool {
        matches!(self, RuntimeError::Transport { .. })
    }
}

impl<E> Dropped for CallError<E> {
    fn dropped(&self) -> bool {
        matches!(self, CallError::Runtime(RuntimeError::Transport { .. }))
    }
}

/// Run `f` on the connection's thread, and wait for what it returns.
pub fn call<R, E>(f: impl FnOnce(&mut Connection<Tcp>) -> Result<R, E> + Send + 'static) -> Result<R, E>
where
    R: Send + 'static,
    E: Dropped + From<RuntimeError> + Send + 'static,
{
    let (reply, rx) = mpsc::channel();
    let job: Job = Box::new(move |conn| {
        let result = conn.map_err(E::from).and_then(f);
        let up = !matches!(&result, Err(e) if e.dropped());
        let _ = reply.send(result);
        up
    });

    // Either fails only when the connection's thread is gone.
    let jobs = JOBS.get().expect("init wasn't called");
    jobs.send(job).map_err(|_| E::from(RuntimeError::closed(TransportOp::Send)))?;
    rx.recv().map_err(|_| E::from(RuntimeError::closed(TransportOp::Recv)))?
}
```

Each protocol then gets a wrapper that makes its sender, so callers don't:

```rust title="client.rs"
/// Call `Articles` from any thread: `articles(|a| a.count())`.
pub fn articles<R, E>(
    f: impl FnOnce(&mut ArticlesSender<'_, Connection<Tcp>>) -> Result<R, E> + Send + 'static,
) -> Result<R, E>
where
    R: Send + 'static,
    E: Dropped + From<RuntimeError> + Send + 'static,
{
    call(move |conn| f(&mut ArticlesSender::new(conn)))
}
```

Any thread can then call it:

```rust
init("127.0.0.1:7878");

thread::spawn(move || articles(|a| a.send(article)));

let count = articles(|a| a.count()); // Result<u64, CallError<ArticlesCountError>>
```

The calls go out one at a time: there is one connection, and a blocking
`Connection` does one thing at a time ([Threads](connections.md#threads)).
Several calls in one closure run together, with no other thread's calls
between them. No caller holds anything while it waits, and reconnecting is in
one place instead of at every call site.

Some behaviour to know about:

- **The call that finds the drop fails.** A `count` on a connection that just
  dropped returns `RuntimeError::Transport`. The thread dials again on the
  next call, which then succeeds if the server is back. A dial that fails
  returns its error to the call that needed it.
- **`send` returns once written.** The caller waits for the closure, so
  `articles(|a| a.send(article))` returns after the article is written to the
  connection, or with the error that stopped it. `send` is a notification,
  though: the server never confirms it, and one written just as the connection
  drops can still be lost.
- **A closure owns what it uses.** It runs on another thread, so it's `move`
  and `'static`: arguments move in, and it can't borrow the caller's locals.
- **Don't call from inside a closure.** `articles` within a closure waits on
  the thread that is running it, and never returns.
- **A closure that panics ends the thread,** and every later call returns
  `Transport`. Wrap `job(...)` in `std::panic::catch_unwind` to keep the
  thread through it.
- **The thread lives as long as the process.** `JOBS` is never dropped, so
  the channel stays open. Calls run in order, so one that returns means the
  ones queued before it have run.
