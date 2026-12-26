# Chapter 13: sync and context

Channels (Chapter 12) are for passing data between goroutines. When several goroutines share **state** (a cache, a counter, a connection map), you protect it with the `sync` and `sync/atomic` packages. And when work has to stop because a request was cancelled or timed out, you use `context`, which every backend function that does I/O takes as its first argument. This chapter covers data races, mutexes, atomics, `Once`, `sync.Map`, `sync.Pool`, `errgroup` and `context`.

## 13.1 Data races

When goroutines share memory, their operations interleave in an unspecified order, and most operations in source code are not single steps for the machine.

A **data race** occurs when two goroutines access the same memory location concurrently, at least one of the accesses is a write, and no synchronisation orders them. It differs from a **race condition**, the broader term for any bug where correctness depends on timing. "Check the balance, unlock, lock again, withdraw" has no data race, but it is still a race condition.

```go
// RACY: do not do this
count := 0
var wg sync.WaitGroup
for range 1000 {
	wg.Go(func() {
		count++ // read, add, write: three steps that can interleave
	})
}
wg.Wait()
fmt.Println(count) // often less than 1000, different on each run
```

`count++` is really "load `count`, add 1, store `count`". Two goroutines can both load 41, both store 42, and one increment is lost. This is the same race as in Java, but some consequences are worse. Go's memory model limits what a race on a single word can do: a read returns some value that was actually written (Chapter 14). But a race on a map can crash the program (`fatal error: concurrent map writes`), and a race on a multi-word value, such as an interface, string or slice header, can read a half-written mix that corrupts memory. No race is safe to leave in.

**The race detector** finds races at run time:

```bash
go test -race ./...
go run -race .
```

It instruments every memory access and reports both goroutines' stack traces when they touch the same memory without synchronisation. It slows code down 2–20× and uses more memory, so it's for tests and CI, not production. It only finds races that actually happen during the run, so tests need to exercise concurrent paths. It requires cgo (a C compiler), which is why on Windows you often run it in CI or WSL.

> **Trap:** a program that passes once isn't race-free. Races show up under load, on more cores, or after an unrelated change. Run the test suite with `-race` in CI on every commit.

## 13.2 `sync.Mutex` and `sync.RWMutex`

A **mutex** (mutual exclusion lock) is held by at most one goroutine at a time. `Lock` acquires it, blocking while another goroutine holds it; `Unlock` releases it. The lock protects data only by convention: nothing ties a mutex to particular variables, so **every** access to the shared data, reads included, must hold it.

A mutex also orders memory: writes made before an `Unlock` are visible to whichever goroutine locks next.

In the program, a thousand goroutines increment one map entry. `defer c.mu.Unlock()` releases the lock on every exit path, including a panic:

```go
package main

import (
	"fmt"
	"sync"
)

type Counter struct {
	mu sync.Mutex // guards n (convention: put the mutex just above the fields it protects)
	n  map[string]int
}

func (c *Counter) Inc(key string) {
	c.mu.Lock()
	defer c.mu.Unlock() // unlock even if the code below panics or returns early
	c.n[key]++
}

func (c *Counter) Get(key string) int {
	c.mu.Lock()
	defer c.mu.Unlock()
	return c.n[key]
}

func main() {
	c := Counter{n: map[string]int{}}
	var wg sync.WaitGroup
	for range 1000 {
		wg.Go(func() { c.Inc("hits") })
	}
	wg.Wait()
	fmt.Println(c.Get("hits"))
}
```

```output
1000
```

Exactly 1000, every time. Without the lock, the program could lose some counts or crash.

**The rules:**

- `Lock` blocks until no other goroutine holds the mutex; `Unlock` releases it. Code between them runs in only one goroutine at a time: a **critical section**.
- **The zero value is an unlocked mutex,** ready to use. No constructor needed.
- **`defer mu.Unlock()`** right after `Lock` is the standard form. For very hot code, or when you want to release the lock before slow work, unlock explicitly.
- **Don't copy a mutex** after first use. Copying a struct that contains one copies the lock state, giving two independent locks guarding the "same" data. That's why types with a mutex use **pointer receivers** and are passed as pointers. `go vet` reports copies ("passes lock by value").
- **Go mutexes are not reentrant.** Calling `Lock` again in the same goroutine while holding it deadlocks (puzzle 1). If an exported method needs to call another locking method, split out an unexported version that assumes the lock is held (`incLocked`).
- **Keep critical sections short.** Never do network calls, database queries or channel sends that can block while holding a lock.

**`sync.RWMutex`** allows many readers **or** one writer:

```go
type Cache struct {
	mu   sync.RWMutex
	data map[string]string
}

func (c *Cache) Get(k string) (string, bool) {
	c.mu.RLock() // many goroutines can hold RLock together
	defer c.mu.RUnlock()
	v, ok := c.data[k]
	return v, ok
}

func (c *Cache) Set(k, v string) {
	c.mu.Lock() // exclusive: waits for all readers to leave
	defer c.mu.Unlock()
	c.data[k] = v
}
```

Use `RWMutex` when reads greatly outnumber writes **and** the read sections do noticeable work. For tiny critical sections like a map lookup, a plain `Mutex` is often as fast or faster, because `RWMutex` has more bookkeeping. Measure before switching.

**Mutex or channel?**

| Use a mutex when | Use a channel when |
|---|---|
| protecting shared state: caches, counters, maps, a struct's fields | passing data or ownership from one goroutine to another |
| the operation is "read/modify this value" | the operation is "here's work / here's a result / stop now" |
| | coordinating several goroutines: pipelines, worker pools, signals |

## 13.3 `sync/atomic`

An operation is **atomic** if no other goroutine can observe it partly done. An atomic add performs its read, addition and write as one indivisible step, so concurrent adds are never lost.

For a single number or pointer, atomic operations are cheaper than a mutex: one CPU instruction, no blocking.

```go
package main

import (
	"fmt"
	"sync"
	"sync/atomic"
)

type Config struct{ RateLimit int }

func main() {
	var requests atomic.Int64 // typed atomics (Go 1.19+): zero value ready
	var wg sync.WaitGroup
	for range 500 {
		wg.Go(func() { requests.Add(1) })
	}
	wg.Wait()
	fmt.Println(requests.Load())

	var cfg atomic.Pointer[Config]
	cfg.Store(&Config{RateLimit: 100})
	old := cfg.Swap(&Config{RateLimit: 200}) // replace the whole config at once
	fmt.Println(old.RateLimit, cfg.Load().RateLimit)

	var state atomic.Int32
	fmt.Println(state.CompareAndSwap(0, 1), state.CompareAndSwap(0, 1), state.Load())
}
```

```output
500
100 200
true false 1
```

- **Typed atomics** `atomic.Int32`, `Int64`, `Uint64`, `Bool`, `Pointer[T]`, `Value` have methods `Load`, `Store`, `Add`, `Swap`, `CompareAndSwap`. Prefer them over the older functions (`atomic.AddInt64(&x, 1)`), because a typed atomic can't be accessed non-atomically by mistake.
- **`CompareAndSwap(old, new)`** sets the value only if it currently equals `old`, and reports whether it did: the building block for lock-free algorithms (retry loop on failure).
- **`atomic.Pointer[T]`** is great for **read-mostly config**: readers `Load()` the current pointer with no lock; an updater builds a new struct and `Store`s it. Never modify the struct after publishing it.
- **When not to use atomics:** when you need to update **two or more values together** consistently (a balance and a history list). Two separate atomics aren't atomic together. Use a mutex.

## 13.4 `sync.Once` and `OnceValue`

**Lazy initialisation** creates a value on first use. Done naively (`if x == nil { x = load() }`) it is a data race, and `load` may run several times. `sync.Once` guarantees that a function runs exactly once and that every caller returns only after that run has completed. `sync.OnceValue` wraps a function that returns a value, and caches the result:

```go
package main

import (
	"fmt"
	"sync"
)

var loadConfig = sync.OnceValue(func() map[string]string { // Go 1.21+
	fmt.Println("loading config (runs once)")
	return map[string]string{"env": "prod"}
})

func main() {
	var wg sync.WaitGroup
	for range 5 {
		wg.Go(func() { _ = loadConfig() })
	}
	wg.Wait()
	fmt.Println(loadConfig()["env"])

	var once sync.Once
	for range 3 {
		once.Do(func() { fmt.Println("init") })
	}
}
```

```output
loading config (runs once)
prod
init
```

- `once.Do(f)` runs `f` exactly once, even when many goroutines call it at the same time. The others **wait** until the first call finishes, so everyone sees a fully initialised result.
- `sync.OnceValue(f)` and `sync.OnceValues(f)` (value plus error) wrap the common "compute once, then return the cached result" pattern. Use them for **lazy initialisation**: a shared client, a compiled regexp set, parsed config.
- If `f` panics, `Do` treats it as done (it won't run again); `OnceValue` re-panics with the same value on every call.

## 13.5 `sync.Map`, `sync.Pool` and `sync.Cond`

These three are specialised: each beats the plain `map` + `Mutex` or a channel only in the situation described.

**`sync.Map`** is a concurrent map with `Load`, `Store`, `LoadOrStore`, `Delete`, `Range`. It is **not** a general replacement for `map` + `Mutex`. It's optimised for two cases: keys written once and read many times (caches that only grow), and goroutines working on disjoint sets of keys. For everything else, a plain map with a `Mutex` is simpler, type-safe and usually faster. It has no generic version in the standard library, so values come back as `any`.

**`sync.Pool`** keeps a set of reusable temporary objects to reduce allocations and GC work:

```go
package main

import (
	"bytes"
	"fmt"
	"sync"
)

var bufPool = sync.Pool{
	New: func() any { return new(bytes.Buffer) }, // called when the pool is empty
}

func render(name string) string {
	buf := bufPool.Get().(*bytes.Buffer)
	defer bufPool.Put(buf)
	buf.Reset() // objects come back dirty: always reset
	fmt.Fprintf(buf, "<h1>%s</h1>", name)
	return buf.String()
}

func main() {
	fmt.Println(render("Orders"), render("Users"))
}
```

```output
<h1>Orders</h1> <h1>Users</h1>
```

- The GC can **empty the pool at any time**, so it's only for objects that are cheap to recreate, never for connections or anything that must persist. (Database connection pools are a different thing: `database/sql` manages those, Chapter 15.)
- Use it for **hot paths** that allocate the same kind of buffer per request (JSON encoders, byte buffers). `fmt` and `encoding/json` use pools internally. Add one only when profiling shows allocations matter.
- Don't put very large buffers back: one huge request would keep a huge buffer alive in the pool.

**`sync.Cond`** (wait until a condition becomes true, with `Wait`/`Signal`/`Broadcast`) exists but is rarely used in modern Go; channels and `context` cover nearly all of its use cases more clearly.

## 13.6 `errgroup`: goroutines that can fail

**Fork–join with failure** is a common need: start several independent calls, wait for all of them, and if one fails, cancel the rest and return its error.

`sync.WaitGroup` can't return errors or cancel the remaining work when one goroutine fails. `golang.org/x/sync/errgroup` (an official Go module outside the standard library) does both, and is the standard tool for "run these N calls concurrently":

```go
import "golang.org/x/sync/errgroup"

func loadDashboard(ctx context.Context, userID int64) (*Dashboard, error) {
	g, ctx := errgroup.WithContext(ctx) // reuses the parameter ctx (same scope); cancelled when any goroutine fails
	var d Dashboard

	g.Go(func() error {
		u, err := users.Get(ctx, userID)
		d.User = u // each goroutine writes a different field: no race
		return err
	})
	g.Go(func() error {
		o, err := orders.Recent(ctx, userID, 10)
		d.Orders = o
		return err
	})

	if err := g.Wait(); err != nil { // waits for all; returns the first error
		return nil, err
	}
	return &d, nil
}
```

- `g.Wait()` returns the **first** non-nil error; with `WithContext`, the derived `ctx` is cancelled as soon as one goroutine fails, so the others (if they respect `ctx`) stop early.
- `g.SetLimit(n)` caps how many goroutines run at once; `g.Go` then blocks until a slot frees up. That's a bounded worker pool in two lines.

## 13.7 `context`: cancellation, deadlines and request values

A goroutine can't be stopped from outside; it has to return by itself. Cancellation in Go is therefore **cooperative**: the caller signals that the result is no longer wanted, and the callee checks for that signal at the points where it blocks. `context.Context` is the standard interface for the signal.

A context carries a **cancellation signal**, an optional **deadline**, and a few **request-scoped values** down the call chain. It is **immutable**: each `With…` function returns a new child context that refers to its parent. When a client disconnects or a timeout expires, every function working on that request can observe it.

```go
package main

import (
	"context"
	"errors"
	"fmt"
	"time"
)

func query(ctx context.Context, d time.Duration) (string, error) {
	select {
	case <-time.After(d): // pretend the database takes d
		return "rows", nil
	case <-ctx.Done(): // cancelled or deadline passed
		return "", ctx.Err()
	}
}

func main() {
	ctx, cancel := context.WithTimeout(context.Background(), 50*time.Millisecond)
	defer cancel() // always release the context's resources

	r, err := query(ctx, 5*time.Millisecond)
	fmt.Println(r, err)

	r, err = query(ctx, 500*time.Millisecond)
	fmt.Println(r, err, errors.Is(err, context.DeadlineExceeded))

	ctx2, cancel2 := context.WithCancel(context.Background())
	cancel2() // cancel immediately
	_, err = query(ctx2, time.Second)
	fmt.Println(err, errors.Is(err, context.Canceled))
}
```

```output
rows <nil>
 context deadline exceeded true
context canceled true
```

The first query needed 5 ms and had 50, so it succeeded. The second needed 500 ms, so the context stopped it with `context deadline exceeded`. In the third, we cancelled before it started. (`context.Background()` is the empty starting context that the others are built from.)

**Creating contexts:**

| Function | Gives you |
|---|---|
| `context.Background()` | the empty root context: use in `main`, tests and at the top of background jobs |
| `context.TODO()` | also empty: a placeholder where a real context should be passed later |
| `WithCancel(parent)` | a child plus a `cancel` function |
| `WithTimeout(parent, d)` / `WithDeadline(parent, t)` | a child cancelled automatically after `d` / at time `t` |
| `WithCancelCause(parent)` | like `WithCancel`, but `cancel(err)` records a reason readable with `context.Cause(ctx)` |
| `WithValue(parent, key, val)` | a child carrying one key/value pair |
| `WithoutCancel(parent)` | keeps values but ignores the parent's cancellation (for work that must finish, like an audit log write) |
| `AfterFunc(ctx, f)` | runs `f` in its own goroutine when `ctx` is cancelled |

**Reading a context:**

- `ctx.Done()` returns a channel that's **closed** when the context is cancelled: use it in `select`.
- `ctx.Err()` is `nil` while active, then `context.Canceled` or `context.DeadlineExceeded`.
- `ctx.Deadline()` returns the deadline, if any, so you can skip work that can't finish in time.
- `ctx.Value(key)` looks up a value through the chain.

**Cancellation flows down a tree.** Cancelling a parent cancels all its children; cancelling a child doesn't affect the parent. A child's deadline can only be **earlier** than its parent's: `WithTimeout(ctx, 10*time.Second)` under a parent with 2 seconds left still ends after 2 seconds.

```go
package main

import (
	"context"
	"fmt"
	"time"
)

func main() {
	parent, cancel := context.WithCancel(context.Background())
	child, cancelChild := context.WithTimeout(parent, time.Hour)
	defer cancelChild()

	cancel() // cancel the parent...
	<-child.Done()
	fmt.Println("child:", child.Err()) // ...and the child is cancelled too

	short, c1 := context.WithTimeout(context.Background(), 20*time.Millisecond)
	defer c1()
	long, c2 := context.WithTimeout(short, time.Hour) // can't outlive its parent
	defer c2()
	d1, _ := short.Deadline()
	d2, _ := long.Deadline()
	fmt.Println("same deadline:", d1.Equal(d2))
}
```

```output
child: context canceled
same deadline: true
```

### The rules of using context

1. **Pass it explicitly as the first parameter**, named `ctx`: `func (s *Service) Get(ctx context.Context, id int64) (*User, error)`. Don't store it in a struct (an exception: types that represent a single request).
2. **Always call `cancel`**, usually with `defer cancel()`, even if the work finishes. Otherwise the context's timer and its link to the parent stay alive until the parent ends; `go vet` warns about a lost cancel.
3. **Never pass a nil context.** Use `context.TODO()` if unsure.
4. **Respect it in your own code**: in loops and blocking selects, check `ctx.Done()`; pass `ctx` into every call that does I/O (`db.QueryContext`, `http.NewRequestWithContext`, Redis and Kafka clients all accept one).
5. **In HTTP handlers, use `r.Context()`.** The server cancels it when the client disconnects or the request finishes, so database queries for abandoned requests stop.
6. **Use `WithValue` only for request-scoped data that crosses API boundaries**: request ID, trace span, authenticated user. **Not** for optional function parameters, database handles or config: those belong in function arguments or struct fields. Use an unexported key type to avoid collisions:

```go
package main

import (
	"context"
	"fmt"
)

type ctxKey int // unexported type: no other package can create the same key

const requestIDKey ctxKey = 0

func WithRequestID(ctx context.Context, id string) context.Context {
	return context.WithValue(ctx, requestIDKey, id)
}

func RequestID(ctx context.Context) string {
	id, _ := ctx.Value(requestIDKey).(string) // comma-ok: "" if missing
	return id
}

func main() {
	ctx := WithRequestID(context.Background(), "req-42")
	fmt.Printf("%q %q\n", RequestID(ctx), RequestID(context.Background()))
}
```

```output
"req-42" ""
```

7. **Bound outgoing calls:** wrap each external call in its own `WithTimeout` (for example 2 seconds for a payment API) under the request's context, so one slow dependency can't use up the whole request budget.

## 13.8 Graceful shutdown

**Graceful shutdown** means that a process stops accepting new work, completes the work in progress within a time limit, releases its resources and exits. It begins with a **signal**, an asynchronous notification from the operating system. `SIGTERM` requests termination and can be handled; `SIGKILL` can't. Kubernetes sends `SIGTERM`, waits for a grace period (30 seconds by default), then sends `SIGKILL`, so your own deadline must be shorter than that.

```go
func main() {
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	srv := &http.Server{Addr: ":8080", Handler: routes()}
	go func() {
		if err := srv.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
			log.Fatalf("listen: %v", err)
		}
	}()

	<-ctx.Done() // wait for Ctrl+C or SIGTERM
	log.Println("shutting down")

	shutdownCtx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	if err := srv.Shutdown(shutdownCtx); err != nil { // stop accepting, wait for active requests
		log.Printf("forced shutdown: %v", err)
	}
	db.Close() // then close the pool, flush producers, and so on
}
```

`signal.NotifyContext` turns OS signals into a context; `srv.Shutdown` closes listeners and waits for active requests until its context expires. Note the shutdown uses a **fresh** `context.Background()` with a timeout, because the signal context is already cancelled.

In Kubernetes, new requests can still arrive for a moment after SIGTERM, because removing the pod from the load balancer happens in parallel. So first make the readiness check fail (or wait a few seconds), and only then call `Shutdown`.

## 13.9 Under the hood

- **`sync.Mutex`** is a struct of two integers: a state word and a semaphore. An uncontended `Lock` is a single CompareAndSwap on the state word, a few nanoseconds. Under contention, a goroutine first **spins** briefly (if other CPUs are running and the holder may release soon), then parks on the runtime semaphore, freeing its thread. If a waiter has waited more than **1 ms**, the mutex switches to **starvation mode**: ownership is handed directly to the longest waiter, so no goroutine waits forever. It switches back once contention drops.
- **Atomics** compile to CPU instructions: `LOCK XADD`, `LOCK CMPXCHG` and similar on x86. They also act as memory barriers, which is what makes a value written before an atomic store visible to a goroutine that atomically loads it (Chapter 14, memory model).
- **The ABA problem:** CompareAndSwap checks that a value is *equal* to the old one, not that it never changed. If it goes from A to B and back to A, the swap succeeds although the state around it may differ. The usual cure is a version number that changes on every update.
- **False sharing:** CPU caches work in lines, typically 64 bytes. If two cores keep writing two *different* variables on the same line, the line moves back and forth between their caches and both slow down. Hot per-CPU counters are padded so that each has its own line.
- **`sync.Pool`** keeps a **per-P** (per-processor) private object plus a shared list, so most `Get`/`Put` calls need no locking. At each GC, objects move to a "victim" cache and are freed at the next GC if not reused, which is how the pool shrinks under low load.
- **`context`** is a chain of small structs, each pointing to its parent. `WithCancel` registers the child in its parent's children map, so cancelling the parent walks that map and closes each child's `Done` channel. `Done` channels are created lazily. `ctx.Value` walks up the chain comparing keys one by one: **O(depth)**, which is another reason not to store many values in a context.
- **The race detector** is built on ThreadSanitizer (from LLVM). The compiler inserts a call before every memory access; the runtime tracks "happens-before" (Chapter 14) with vector clocks (one logical counter per goroutine) per goroutine and per synchronisation object, and reports two accesses to the same memory that aren't ordered by any synchronisation.

> **Coming from Java:** `sync.Mutex` ≈ `ReentrantLock` without reentrancy (and there's no `synchronized` keyword); `RWMutex` ≈ `ReentrantReadWriteLock`; `atomic.Int64` ≈ `AtomicLong`; `sync.Once`/`OnceValue` ≈ the lazy holder idiom; `context` cancellation ≈ thread interruption (cooperative too), but carried as a parameter rather than a thread flag; `errgroup` ≈ `ExecutorService.invokeAll` with fail-fast.

## Interview questions

<details>
<summary>What is a data race, and how do you detect one in Go?</summary>

Two goroutines accessing the same memory concurrently, at least one writing, without synchronisation. Updates can be lost, multi-word values torn, and maps can crash the program. Detect it with the race detector (`go test -race`), which reports both conflicting accesses with stack traces; it only finds races that actually happen during the run.
</details>

<details>
<summary>Is <code>sync.Mutex</code> reentrant? What happens if you lock it twice?</summary>

No. Locking a mutex already held by the same goroutine blocks forever (a deadlock; if no other goroutine can run, the runtime reports "all goroutines are asleep"). Split methods into locking public wrappers and unexported "locked" helpers instead.
</details>

<details>
<summary>Why must you not copy a struct containing a mutex?</summary>

The copy gets its own lock state, so the original and the copy no longer exclude each other, and a copy made while locked starts locked. Use pointer receivers and pass such structs by pointer; `go vet` detects copies.
</details>

<details>
<summary>Mutex, RWMutex, atomic or channel: how do you choose?</summary>

Atomic for single counters, flags and pointer swaps. Mutex for protecting state where several values change together. RWMutex only when reads dominate and read sections are non-trivial (measure). Channels for passing data/ownership and coordinating goroutines (pipelines, pools, signals).
</details>

<details>
<summary>When would you use <code>sync.Map</code> instead of a map with a mutex?</summary>

Only for its two optimised cases: keys written once and read many times (append-only caches), or goroutines working on disjoint key sets. Otherwise a map plus `Mutex`/`RWMutex` is simpler, type-safe and usually as fast or faster.
</details>

<details>
<summary>What is <code>sync.Pool</code> for, and what must you be careful about?</summary>

Reusing temporary objects (buffers, encoders) on hot paths to reduce allocations and GC pressure. Objects may be dropped at any GC, so never store anything that must persist; always reset objects after `Get`; avoid pooling very large objects.
</details>

<details>
<summary>What is <code>context.Context</code> used for?</summary>

Propagating cancellation, deadlines and request-scoped values (request ID, auth info, trace) across API boundaries and goroutines. When a request is cancelled or times out, every function that respects the context can stop its work and release resources.
</details>

<details>
<summary>Why must you always call the <code>cancel</code> function?</summary>

Until it's called (or the parent ends), the child context stays registered with its parent and any timer keeps running, leaking memory and goroutines. `defer cancel()` right after creating the context is the rule; `go vet` warns when a cancel function is dropped.
</details>

<details>
<summary>What should and shouldn't go into <code>context.WithValue</code>?</summary>

Should: request-scoped data that crosses process or API boundaries, such as request IDs, trace spans and the authenticated user. Shouldn't: dependencies (DB handles, loggers you could inject), config or optional parameters; those make dependencies invisible and untyped. Use unexported key types to avoid collisions.
</details>

<details>
<summary>How does a Go HTTP server stop queries for a request whose client disconnected?</summary>

The server cancels `r.Context()` when the connection closes. If the handler passes that context to `db.QueryContext`, the HTTP client, and so on, those calls return early with `context.Canceled` and the driver cancels the work.
</details>

<details>
<summary>How do you shut down a Go HTTP server gracefully?</summary>

Catch SIGTERM/SIGINT (`signal.NotifyContext`), then call `srv.Shutdown(ctx)` with a fresh timeout context: it stops accepting new connections and waits for in-flight requests to finish or the timeout to expire. Then close the DB pool and flush message producers.
</details>

<details>
<summary>What is <code>errgroup</code>, and why use it over <code>WaitGroup</code>?</summary>

From `golang.org/x/sync/errgroup`: it runs goroutines that return errors, `Wait` returns the first error, `WithContext` cancels the shared context when one fails so the others stop early, and `SetLimit` bounds concurrency. `WaitGroup` does none of that.
</details>

## Predict the output

**Puzzle 1**

```go
package main

import (
	"fmt"
	"sync"
)

type Account struct {
	mu      sync.Mutex
	balance int
}

func (a *Account) Balance() int {
	a.mu.Lock()
	defer a.mu.Unlock()
	return a.balance
}

func (a *Account) Deposit(n int) {
	a.mu.Lock()
	defer a.mu.Unlock()
	a.balance = a.Balance() + n
}

func main() {
	a := &Account{}
	a.Deposit(100)
	fmt.Println(a.Balance())
}
```

<details>
<summary>Answer</summary>

```output
fatal error: all goroutines are asleep - deadlock!
...
```

`Deposit` holds the lock and calls `Balance`, which tries to lock the same mutex. Go mutexes aren't reentrant, so `main` blocks forever on itself. Fix: use `a.balance` directly inside `Deposit`, or add an unexported `balanceLocked()` helper.
</details>

**Puzzle 2**

```go
package main

import (
	"context"
	"fmt"
	"time"
)

func main() {
	ctx, cancel := context.WithTimeout(context.Background(), time.Hour)
	fmt.Println(ctx.Err())
	cancel()
	fmt.Println(ctx.Err())
	cancel() // calling it again is fine
	select {
	case <-ctx.Done():
		fmt.Println("done")
	default:
		fmt.Println("still running")
	}
}
```

<details>
<summary>Answer</summary>

```output
<nil>
context canceled
done
```

An active context's `Err` is `nil`. Calling `cancel` before the deadline gives `context.Canceled` (not `DeadlineExceeded`). `cancel` is safe to call several times, and `Done` stays closed, so the `select` takes that case immediately.
</details>

**Puzzle 3**

```go
package main

import (
	"fmt"
	"sync"
)

func main() {
	var once sync.Once
	n := 0
	for i := 1; i <= 3; i++ {
		once.Do(func() { n += i })
	}
	fmt.Println(n)

	get := sync.OnceValue(func() int { n *= 10; return n })
	fmt.Println(get(), get())
	fmt.Println(n)
}
```

<details>
<summary>Answer</summary>

```output
1
10 10
10
```

`once.Do` runs only the first function passed to it, with `i == 1`; later calls do nothing, even though they pass different functions. `OnceValue` runs its function on the first `get()` (n becomes 10) and returns the cached 10 after that without running it again.
</details>
