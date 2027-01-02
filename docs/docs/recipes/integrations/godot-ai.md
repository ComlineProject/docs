# Godot

You can use Comline inside Godot through a `GDExtension`, in a language that
Comline supports. There is no native GDScript support, but your nodes can
expose methods and signals to it.

!!! note
    There's a full example project at the [godot-comline](https://github.com/Kinflou/godot-comline) repository.

This page uses the following schema:

```ids title="foo.ids"
protocol Foo {
    function send(bar: u8);
}
```

## Rust

We'll use [godot-rust](https://godot-rust.github.io/) and async Comline, so the
game keeps running while the connection waits. Turn async on for your package:

```toml title="comline.toml"
[generate]
mode = "lib"
async = true
```

### The runtime

Connections need a tokio runtime. One worker thread is enough:

```rust title="lib.rs"
fn runtime() -> Runtime {
    tokio::runtime::Builder::new_multi_thread()
        .worker_threads(1)
        .enable_all()
        .build()
        .expect("tokio runtime")
}
```

### Getting back to the main thread

Nodes can only be used from the main thread, but the connection runs on
tokio's. This small helper carries closures from one to the other:

```rust title="lib.rs"
use std::sync::mpsc::{self, TryRecvError};
use godot::{classes::{Engine, SceneTree}, prelude::*};

type Job<N> = Box<dyn FnOnce(Gd<N>) + Send>;

pub struct MainThread<N: GodotClass>(mpsc::Sender<Job<N>>);

impl<N: GodotClass> MainThread<N> {
    pub fn new(node: Gd<N>) -> Self {
        let (jobs, inbox) = mpsc::channel::<Job<N>>();

        let tree = Engine::singleton()
            .get_main_loop()
            .and_then(|main_loop| main_loop.try_cast::<SceneTree>().ok())
            .expect("the main loop is a SceneTree");

        godot::task::spawn(async move {
            loop {
                tree.signals().process_frame().to_future().await;
                loop {
                    if !node.is_instance_valid() { return; }

                    match inbox.try_recv() {
                        Ok(job) => job(node.clone()),
                        Err(TryRecvError::Empty) => break,
                        Err(TryRecvError::Disconnected) => return,
                    }
                }
            }
        });

        Self(jobs)
    }

    pub fn run(&self, job: impl FnOnce(Gd<N>) + Send + 'static) {
        let _ = self.0.send(Box::new(job));
    }
}

impl<N: GodotClass> Clone for MainThread<N> {
    fn clone(&self) -> Self {
        Self(self.0.clone())
    }
}
```

Create it on the main thread, then call `run` from anywhere. Closures run on
the next frame.

### Consuming

The node keeps the runtime, and a handle to call with once it's connected:

```rust title="client.rs"
use std::error::Error;
use comline_runtime::{
    connection::{AsyncHandle, ConnectionOptions},
    transport::tokio::{Tcp, timer},
};
use foo::foo::FooAsyncSender;
use godot::prelude::*;
use tokio::runtime::Runtime;
use crate::{MainThread, runtime};

#[derive(GodotClass)]
#[class(init, base = Node)]
struct FooClient {
    base: Base<Node>,
    #[init(val = runtime())]
    runtime: Runtime,
    handle: Option<AsyncHandle<foo::Format, foo::Envelope>>,
}

async fn dial(addr: &str) -> Result<foo::Connection<Tcp>, Box<dyn Error + Send + Sync>> {
    let transport = Tcp::connect(addr).await?;
    Ok(foo::connect(transport, ConnectionOptions::new().timer(timer())).await?)
}

#[godot_api]
impl FooClient {
    #[signal]
    fn connected();

    #[func]
    fn connect_to(&mut self, addr: GString) {
        let addr = addr.to_string();
        let main = MainThread::new(self.to_gd());

        self.runtime.spawn(async move {
            let conn = match dial(&addr).await {
                Ok(conn) => conn,
                Err(e) => return main.run(move |_| godot_error!("Foo: {e}")),
            };

            let handle = conn.handle();
            main.run(move |mut this| {
                this.bind_mut().handle = Some(handle);
                this.signals().connected().emit();
            });

            // Nothing is sent or received unless this runs.
            if let Err(e) = conn.run().await {
                main.run(move |_| godot_error!("Foo: {e}"));
            }
        });
    }

    #[func]
    fn send(&self, bar: u8) -> bool {
        let Some(handle) = &self.handle else {
            godot_error!("Foo: not connected");
            return false;
        };

        match FooAsyncSender::new(handle).send(bar) {
            Ok(()) => true,
            Err(e) => {
                godot_error!("Foo: {e}");
                false
            }
        }
    }
}
```

`send` returns nothing in the schema, so there's no reply to wait for and you
can call it straight from the main thread. A function that returns something
has to be awaited, so spawn it on the runtime and bring the result back with
`MainThread`.

From GDScript:

```gdscript
$FooClient.connected.connect(func(): $FooClient.send(5))
$FooClient.connect_to("127.0.0.1:7879")
```

### Serving

Implement the protocol on a type that holds a `MainThread`, and emit a signal
for each call that comes in:

```rust title="server.rs"
use comline_runtime::{
    connection::{AsyncPeer, ConnectionOptions},
    transport::tokio::{Tcp, timer},
};
use foo::foo::Foo;
use godot::prelude::*;
use tokio::{net::TcpListener, runtime::Runtime};
use crate::{MainThread, runtime};

#[derive(Clone)]
struct Forward(MainThread<FooServer>);

impl Foo for Forward {
    async fn send(&self, _peer: &impl AsyncPeer, bar: u8) {
        self.0.run(move |this| this.signals().received().emit(bar));
    }
}
```

Then accept clients, each one in its own task:

```rust title="server.rs"
#[derive(GodotClass)]
#[class(init, base = Node)]
struct FooServer {
    base: Base<Node>,
    #[init(val = runtime())]
    runtime: Runtime,
}

#[godot_api]
impl FooServer {
    #[signal]
    fn received(bar: u8);

    #[func]
    fn listen(&mut self, addr: GString) {
        let addr = addr.to_string();
        let main = MainThread::new(self.to_gd());

        self.runtime.spawn(async move {
            let listener = match TcpListener::bind(&addr).await {
                Ok(listener) => listener,
                Err(e) => return main.run(move |_| godot_error!("Foo: {e}")),
            };

            while let Ok((stream, _)) = listener.accept().await {
                let services = foo::Services::new().with_foo(Forward(main.clone()));
                let options = ConnectionOptions::new().timer(timer());
                tokio::spawn(foo::serve(Tcp::new(stream), services, options));
            }
        });
    }
}
```

The server stops when the node is freed, as its runtime goes with it.

### Caveats

- **Don't touch nodes from tokio tasks.** Go through `MainThread`, as calling
  between threads in Godot is not safe.
- **`MainThread` checks for closures once per frame.** Godot tasks can only be
  woken from the main thread, unless you enable godot-rust's
  `experimental-threads` feature.
