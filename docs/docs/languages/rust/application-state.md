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

**Blocking.** A sender needs `&mut` on the `Connection`, so many callers can't
hold it at once. Wrapping it in a `Mutex` works for a few call sites that
keep the lock to the call itself. Past that, each caller holds the lock while
it runs, and a caller that does more under it (takes another lock, or calls
back into the same connection) stalls or deadlocks everyone else.

Instead, give the connection to one thread and send that thread requests over
a channel. Callers then hold a client that is `Clone + Send`, needs no
`&mut`, and never holds a lock:

```rust title="client.rs"
use std::sync::mpsc::{self, Receiver, Sender};
use std::thread;

use comline_runtime::contract::TransportOp;

/// One message per function: its arguments, and where to send the reply.
enum Request {
    Send(Article),
    Count(Sender<Result<u64, CallError<ArticlesCountError>>>),
}

impl Request {
    /// Answer a request that never reached the server.
    fn fail(self, error: RuntimeError) {
        match self {
            Request::Send(_) => {}
            Request::Count(reply) => {
                let _ = reply.send(Err(error.into()));
            }
        }
    }
}

/// Calls `Articles` from anywhere: clone it freely, no `&mut` and no lock.
#[derive(Clone)]
pub struct ArticlesClient {
    tx: Sender<Request>,
}

impl ArticlesClient {
    pub fn spawn(addr: String) -> Self {
        let (tx, rx) = mpsc::channel();
        thread::spawn(move || owner(addr, rx));
        Self { tx }
    }

    pub fn send(&self, article: Article) -> Result<(), RuntimeError> {
        self.tx.send(Request::Send(article)).map_err(|_| RuntimeError::closed(TransportOp::Send))
    }

    pub fn count(&self) -> Result<u64, CallError<ArticlesCountError>> {
        let (reply, rx) = mpsc::channel();
        self.tx.send(Request::Count(reply)).map_err(|_| RuntimeError::closed(TransportOp::Send))?;
        rx.recv().map_err(|_| RuntimeError::closed(TransportOp::Recv))?
    }
}
```

The thread at the other end is the only code that touches the connection. It
dials on the first request, and again on the next request after the
connection drops:

```rust title="client.rs"
fn owner(addr: String, rx: Receiver<Request>) {
    let mut conn = None;

    for request in rx {
        let mut c = match conn.take() {
            Some(c) => c,
            None => match Tcp::connect(&addr).and_then(connect) {
                Ok(c) => c,
                Err(e) => {
                    request.fail(e);
                    continue;
                }
            },
        };

        let alive = match request {
            Request::Send(article) => ArticlesSender::new(&mut c).send(article).is_ok(),
            Request::Count(reply) => {
                let result = ArticlesSender::new(&mut c).count();
                let alive = !matches!(result, Err(CallError::Runtime(RuntimeError::Transport { .. })));
                let _ = reply.send(result);
                alive
            }
        };
        if alive {
            conn = Some(c);
        }
    }
}
```

Any thread can then call it:

```rust
let articles = ArticlesClient::spawn("127.0.0.1:7878".into());

let a = articles.clone();
thread::spawn(move || a.send(article));

let count = articles.count()?;
```

The calls still go out one at a time, as they would through a `Mutex`: there is
one connection, and a blocking `Connection` does one thing at a time
([Threads](connections.md#threads)). What changes is that no caller holds
anything while it waits, and reconnecting is in one place instead of at every
call site. When every `ArticlesClient` is dropped, the channel closes, the
thread's loop ends, and the connection closes with it.

Some behaviour to know about:

- **The call that finds the drop fails.** A `count` on a connection that just
  dropped returns `RuntimeError::Transport`. The thread dials again on the
  next request, which then succeeds if the server is back.
- **`send` doesn't report delivery.** It returns once the request is queued for
  the thread. `send` is a notification, with no reply, so the server never
  confirms it either. One sent just as the connection drops can be lost.
- **One variant per function.** Each function the application calls adds a
  `Request` variant, a method on the client, and an arm in `owner` and `fail`.
