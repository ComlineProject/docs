# Godot

It is possible to use Comline within Godot with your language of preference
that Comline supports, as long as you mind some caveats that we will see below.

!!! note
    You can also find an example project at the [godot-comline](https://github.com/Kinflou/godot-comline) repository.

In the examples below we will presume that you use Comline from
within a `GDExtension` (there isn't native GDScript support).

Let's presume the following schema:

```ids title="foo.ids"
protocol Foo {
    function send(bar: u8);
}
```

## Rust

### Asynchronous

To either serve or consume protocols in an async connection, you will have
to make up an async runtime with tokio with one thread:

```rust title="lib.rs"
fn runtime() -> tokio::runtime::Runtime {
    tokio::runtime::Builder::new_multi_thread()
        .worker_threads(1)
        .enable_all()
        .build()
        .expect("tokio runtime")
}
```

Now since Nodes can only be used in the main thread, considering that
a connection in the tokio runtime above runs in another thread,
we create a helper that takes closures and runs them in the main thread.

Define a Job type, which will handle the closures (which are also tokio tasks) into the node in the main thread:

```rust title="lib.rs"
type Job<N> = Box<dyn FnOnce(Gd<N>) + Send>;
```

And then make a job runner that runs in the main thread:

```rust title="lib.rs"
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

Now you create the helper above in the main thread and call its `run`,
which will start processing closures in the next frame and
any frame after it.

!!! warning "Continuous processing"
    The tasks executor will check if there are any tasks to run, once per frame, since Godot tasks can only be woken from the main thread.

    If you want to make it possible to wake and process tasks from
    any thread, check the [Experimental Threads](#experimental-threads) section

#### Consuming

Now that jobs can be woken and processed, it's possible to call protocols
by the handle, which you get from the connection with `conn.handle()`.
Let's call `send` on `Foo`:

```rs
let bar: u8 = 5;

let Some(handle) = &self.handle else {
    godot_error!("Foo -> send: not connected");
    return false;
};

match FooAsyncSender::new(handle).send(bar) {
    Ok(()) => true,
    Err(e) => {
        godot_error!("Foo -> send: {e}");
        false
    }
}
```

#### Serving

To serve protocols, implement them on a type that holds the helper. Here each
call is emitted as a signal of a `FooServer` node:

```rs
#[derive(Clone)]
struct ServeFoo(MainThread<FooServer>);

impl Foo for ServeFoo {
    async fn send(&self, _peer: &impl AsyncPeer, bar: u8) {
        self.0.run(move |this| this.signals().received().emit(bar));
    }
}
```

Then accept connections, and serve each one in its own task:

```rs
async fn listen(addr: String, main: MainThread<FooServer>) -> std::io::Result<()> {
    let listener = TcpListener::bind(addr).await?;

    loop {
        let (stream, _) = listener.accept().await?;
        let services = foo::Services::new().with_foo(ServeFoo(main.clone()));
        let options = ConnectionOptions::new().timer(timer());

        tokio::spawn(foo::serve(Tcp::new(stream), services, options));
    }
}
```

Spawn `listen` on the runtime from above, with a helper created in the main
thread.

#### Experimental Threads

!!! warning "High risk of unsoundness"

godot-rust warns of a "high risk of unsoundness" with this feature. The once-per-frame version is the safer default, and its check costs very little, so it's preferable to use that one.

You will have to enable the `experimental-threads` feature of the
`godot` (gdext) crate first, for example:

```toml
godot = { version = "0.5.6", features = ["experimental-threads"] }
tokio = { version = "1", features = ["net", "rt-multi-thread", "time", "sync"] }
```

Now the helper should be written as:

```rs
use tokio::sync::mpsc;

pub struct MainThread<N: GodotClass>(mpsc::UnboundedSender<Job<N>>);

impl<N: GodotClass> MainThread<N> {
    pub fn new(node: Gd<N>) -> Self {
        let (jobs, mut inbox) = mpsc::unbounded_channel::<Job<N>>();

        godot::task::spawn(async move {
            while let Some(job) = inbox.recv().await {
                if !node.is_instance_valid() { return; }
                job(node.clone());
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

With this case, a tokio thread can now wake a Godot task without panicking.

The closures still run on the main thread and `new` must still be
called from the main thread. Nodes still cannot be used from
other threads.


### Considerations

When calling GDExtension code from GDScript you have to be careful with
which thread you are calling from and what thread you are calling
into: calling between threads in Godot is not safe.
