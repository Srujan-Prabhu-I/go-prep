# Chapter 12: Goroutines, Channels and select

Concurrency is built into Go: `go f()` starts a function running concurrently, and **channels** pass values between goroutines safely. This chapter covers goroutines, channels and `select`, then the patterns used in real backends (worker pools, pipelines, fan-in, limiting concurrency), and the bugs to avoid: leaks, deadlocks and panics on closed channels.

Every program here prints the same output on every run, so the output shown was checked. Real concurrent programs usually aren't that predictable; the examples sort or order their results on purpose.

Server work is mostly **I/O-bound**: a request spends most of its time waiting for a database, another service or a slow client, not computing. A sequential server is idle during every wait. A concurrent one uses that time to make progress on other requests, so throughput is limited by the resources it uses and not by the sum of the waits.

The sections build on each other: goroutines, then channels, then `select`, then the patterns that combine them.

## 12.1 Goroutines

A **goroutine** is an independently executing function call, scheduled by the Go runtime and sharing the address space of the program with all other goroutines. The statement `go sendEmail()` creates one and continues immediately, without waiting. When it will run, and how its steps interleave with those of other goroutines, is **unspecified** unless you synchronise.

Because `go` returns nothing to wait on, completion must be signalled explicitly. A **`sync.WaitGroup`** is a counter with a blocking wait. `wg.Go(f)` increments it, runs `f` in a new goroutine, and decrements it when `f` returns. `wg.Wait()` blocks until the counter is zero.

The program below "fetches" four users. Each fetch takes 10 milliseconds, faked with `time.Sleep`. One after another would take 40. Started together, they overlap:

```go
package main

import (
	"fmt"
	"sync"
	"time"
)

func fetch(id int) string {
	time.Sleep(10 * time.Millisecond) // pretend to call an API
	return fmt.Sprintf("user-%d", id)
}

func main() {
	ids := []int{1, 2, 3, 4}
	results := make([]string, len(ids)) // each goroutine writes its own index: no sharing

	var wg sync.WaitGroup
	start := time.Now()
	for i, id := range ids {
		wg.Go(func() { // Go 1.25+: Add(1), go func, Done() in one call
			results[i] = fetch(id)
		})
	}
	wg.Wait() // block until all of them finish

	fmt.Println(results)
	fmt.Println("concurrent:", time.Since(start) < 35*time.Millisecond)
}
```

```output
[user-1 user-2 user-3 user-4]
concurrent: true
```

All four finished in under 35 milliseconds in total, because they waited at the same time. Each goroutine wrote to its own place in `results`, so they never got in each other's way.

**The rules:**

- `go f(x)` starts `f` in a new goroutine and returns immediately. The arguments are evaluated in the calling goroutine, at the `go` statement.
- **When `main` returns, the program ends**, and all other goroutines are stopped mid-work. You must wait for goroutines you care about: `sync.WaitGroup`, channels, or `errgroup` (Chapter 13).
- A goroutine has no ID you can use, no return value and no handle to stop it. Results come back through channels or shared memory (properly synchronised); stopping is done cooperatively with a `context` or a done channel (Chapter 13).
- `sync.WaitGroup`: `wg.Add(n)` before starting, `defer wg.Done()` in each goroutine, `wg.Wait()` to block. Since Go 1.25, `wg.Go(func)` does all three steps for one goroutine, and avoids the classic bug of calling `Add` inside the goroutine: `Wait` may run before the goroutine has started, see a counter of zero and return too early. Calling `Done` more often than `Add` panics with `sync: negative WaitGroup counter`.
- A panic in any goroutine crashes the whole program (Chapter 9).

**Concurrency vs parallelism:** **concurrency** means that several tasks are in progress during overlapping periods: one can start before another has finished, even if they take turns on a single core. **Parallelism** means that several tasks execute at the same instant, which needs several cores. Concurrency is a property of how the program is structured; parallelism is a property of how it runs. Go gives you concurrency with goroutines, and the runtime runs them in parallel on up to `GOMAXPROCS` cores (Chapter 14). The `fetch` example is concurrent even on one core, because the goroutines spend their time waiting.

**Goroutines are cheap:** a new goroutine starts with a few KB of stack, and creating one takes well under a microsecond. Servers routinely run tens or hundreds of thousands. A `net/http` server runs one goroutine per connection for HTTP/1.x, and one per request for HTTP/2, where many requests share a connection.

## 12.2 Channels

A **channel** is a typed conduit through which goroutines send and receive values, and which synchronises them as they do so. Its **element type** is part of its type: `chan string`. Values are delivered in first-in, first-out order, and each value goes to exactly **one** receiver. Sending copies the value.

- `ch := make(chan string)` creates a channel that carries strings.
- `ch <- "ping"` **sends** a value in. The arrow points into the channel.
- `msg := <-ch` **receives** a value. The arrow points out of it.

An operation **blocks** when it can't proceed: the goroutine is suspended until it can, and uses no CPU meanwhile. When that happens depends on the channel's **capacity**, the size of its internal buffer. With capacity 0 (**unbuffered**), a send and a receive complete only together, once both goroutines have arrived. With capacity *n* (**buffered**), a send blocks only while the buffer holds *n* values, and a receive only while it is empty:

```go
package main

import "fmt"

func main() {
	ch := make(chan string) // unbuffered channel of strings

	go func() {
		ch <- "ping" // send: blocks until main receives
	}()

	msg := <-ch // receive: blocks until a value is sent
	fmt.Println(msg)

	buf := make(chan int, 2) // buffered: holds up to 2 values without a receiver
	buf <- 1
	buf <- 2
	fmt.Println(len(buf), cap(buf))
	fmt.Println(<-buf, <-buf)
}
```

```output
ping
2 2
1 2
```

A channel also establishes memory ordering: everything the sender wrote before the send is visible to the receiver after the receive (Chapter 14). That is what makes it safe to pass a pointer through a channel, provided the sender stops using the data afterwards.

| | Unbuffered `make(chan T)` | Buffered `make(chan T, n)` |
|---|---|---|
| Send blocks until | a receiver takes the value | there is room in the buffer |
| Receive blocks until | a sender sends | there is a value in the buffer |
| Gives you | a **handoff**: sender and receiver meet; the sender knows the value was received | **decoupling**: the sender can run ahead by up to `n` values |
| Use for | synchronisation, request/response, signals | queues of work, limiting concurrency, absorbing bursts |

**Choosing a buffer size:** start with unbuffered (0) or 1. A buffer is not a performance fix for a slow consumer: it only delays the moment the sender blocks. Use a specific size when you know why (a pool of `n` workers, a bounded queue, a semaphore of `n` slots).

### Closing and ranging

**Closing** a channel records that no more values will be sent. It is a state change visible to all receivers, not a value in the queue: buffered values are still delivered first. `for v := range ch` receives until the channel is closed and empty.

Below, `produce` starts a goroutine that sends four numbers and then closes the channel. It returns `<-chan int`, a **receive-only** channel type. A bidirectional channel is assignable to a directional type, but not the reverse, so callers can neither send on it nor close it:

```go
package main

import "fmt"

func produce(n int) <-chan int { // returns a receive-only channel
	out := make(chan int)
	go func() {
		defer close(out) // signal "no more values"
		for i := 1; i <= n; i++ {
			out <- i * i
		}
	}()
	return out
}

func main() {
	for v := range produce(4) { // receives until the channel is closed AND empty
		fmt.Print(v, " ")
	}
	fmt.Println()

	ch := make(chan int, 1)
	ch <- 7
	close(ch)
	v, ok := <-ch // 7 true: buffered values are still delivered after close
	fmt.Println(v, ok)
	v, ok = <-ch // 0 false: closed and empty
	fmt.Println(v, ok)
}
```

```output
1 4 9 16 
7 true
0 false
```

- `close(ch)` means "no more values will be sent". Receivers still get any buffered values, then receive the **zero value immediately**, forever.
- `v, ok := <-ch` tells you which: `ok` is `false` only when the channel is closed **and** drained.
- `for v := range ch` loops until the channel is closed and drained. If nobody closes it, the loop never ends.
- **Only the sender closes,** and only when receivers need to know the stream has ended. You don't have to close every channel: an unreachable channel is garbage-collected either way.
- **Direction types**: `chan<- T` can only send, `<-chan T` can only receive. Use them in function signatures to document and enforce who does what (`produce` returns `<-chan int`, so callers can't send or close).

### Channel operations: the full table

The zero value of a channel type is `nil`; only `make` creates a usable channel. The result of each operation depends on whether the channel is nil, open or closed:

| Operation | nil channel | open channel | closed channel |
|---|---|---|---|
| send `ch <- v` | blocks forever | blocks or succeeds | **panic** |
| receive `<-ch` | blocks forever | blocks or succeeds | zero value, `ok == false` (after buffered values) |
| `close(ch)` | **panic** | succeeds | **panic** |
| `len`, `cap` | 0 | current count / buffer size | remaining buffered count |

```go
package main

func main() {
	ch := make(chan int, 1)
	close(ch)
	ch <- 1
}
```

```output
panic: send on closed channel
...
```

When several goroutines send on one channel, none of them can safely close it, because the others might still send. Close it from a coordinator that knows all senders have finished: typically a goroutine that does `wg.Wait()` and then `close(ch)` (see fan-in, section 12.4).

## 12.3 `select`

A plain send or receive commits the goroutine to one channel. `select` lets it wait on several **communication operations** at once. It looks like a `switch`, but each case is a send or a receive, not a condition.

On entry, the channel operands of all cases, and the values to send, are evaluated once, in source order. Then **one** case that can proceed is chosen and executed; if none can, `select` blocks until one can, or runs `default` if there is one.

```go
package main

import (
	"fmt"
	"time"
)

func slowQuery(d time.Duration) <-chan string {
	out := make(chan string, 1) // buffered: the goroutine can finish even if nobody receives
	go func() {
		time.Sleep(d)
		out <- "rows"
	}()
	return out
}

func main() {
	select {
	case r := <-slowQuery(5 * time.Millisecond):
		fmt.Println("got", r)
	case <-time.After(200 * time.Millisecond):
		fmt.Println("timeout")
	}

	select {
	case r := <-slowQuery(500 * time.Millisecond):
		fmt.Println("got", r)
	case <-time.After(20 * time.Millisecond):
		fmt.Println("timeout")
	}

	jobs := make(chan int, 1)
	select {
	case jobs <- 1: // non-blocking send
		fmt.Println("queued")
	default:
		fmt.Println("queue full, dropping")
	}
	select {
	case jobs <- 2:
		fmt.Println("queued")
	default:
		fmt.Println("queue full, dropping")
	}
}
```

```output
got rows
timeout
queued
queue full, dropping
```

The first query took 5 ms, so it beat the 200 ms timeout. The second took 500 ms, so the 20 ms timeout won. The last two show `default`: the queue has one slot, so the second job didn't fit, and the program moved on instead of waiting. (`time.After(d)` gives a channel that receives a value after the time `d`.)

**The rules:**

- `select` blocks until at least one case can proceed, then runs it. If **several are ready, it picks one at random**, so no case is starved. Don't rely on case order for priority.
- A `default` case runs immediately if no other case is ready, which makes the operation **non-blocking** (try-send, try-receive).
- A `select {}` with no cases blocks forever.
- A case on a **nil channel is never ready**. Setting a channel variable to `nil` disables its case, which is useful when merging channels that close at different times:

```go
for a != nil || b != nil {
	select {
	case v, ok := <-a:
		if !ok {
			a = nil // a closed channel is always ready; a nil one never is
			continue
		}
		use(v)
	case v, ok := <-b:
		if !ok {
			b = nil
			continue
		}
		use(v)
	}
}
```
- `time.After(d)` returns a channel that receives after `d`. It's fine for one-off timeouts. In a loop, prefer a `time.Timer` or `context.WithTimeout`, which can be stopped. (Since Go 1.23, unstopped timers are garbage-collected, so `time.After` in loops no longer leaks, but a reusable timer is still clearer.)

### The for-select loop

Long-running goroutines (workers, consumers, tickers) are usually a `for` with a `select` inside, and a way to stop. Here that is a `context.Context`, whose `Done()` channel is closed on cancellation (Chapter 13):

```go
func worker(ctx context.Context, jobs <-chan Job) {
	for {
		select {
		case <-ctx.Done(): // cancelled or timed out: stop cleanly
			return
		case j, ok := <-jobs:
			if !ok { // channel closed: no more work
				return
			}
			process(j)
		}
	}
}
```

Remember from Chapter 3: `break` inside `select` leaves only the `select`. Use `return` or a labelled `break`.

## 12.4 Concurrency patterns

Each pattern below answers the same three questions: what bounds the number of goroutines, who closes each channel, and how each goroutine ends.

### Worker pool

One goroutine per job is cheap for Go but not for what the jobs use: 10,000 simultaneous sends would exhaust the mail server's connections. A **worker pool** separates the number of jobs from the degree of concurrency.

A fixed number of goroutines take jobs from one channel and send results to another. This bounds concurrency (and so database connections, memory and API rate) no matter how many jobs arrive.

```go
package main

import (
	"fmt"
	"slices"
	"sync"
)

func main() {
	jobs := make(chan int)
	results := make(chan string)

	var wg sync.WaitGroup
	for w := 1; w <= 3; w++ { // 3 workers
		wg.Go(func() {
			for n := range jobs { // each worker takes jobs until jobs is closed
				results <- fmt.Sprintf("%d^2=%d", n, n*n)
			}
		})
	}

	go func() { // producer
		for n := 1; n <= 5; n++ {
			jobs <- n
		}
		close(jobs)
	}()

	go func() { // closer: when every worker is done, no more results
		wg.Wait()
		close(results)
	}()

	var out []string
	for r := range results {
		out = append(out, r)
	}
	slices.Sort(out) // completion order varies; sort for stable output
	fmt.Println(out)
}
```

```output
[1^2=1 2^2=4 3^2=9 4^2=16 5^2=25]
```

The three-goroutine shape (producer, workers, closer) is the standard way to get **every** channel closed by someone who knows it's safe.

### Pipeline

Stages connected by channels, each running in its own goroutine. Values stream through without being collected in between:

```go
package main

import "fmt"

func gen(nums ...int) <-chan int {
	out := make(chan int)
	go func() {
		defer close(out)
		for _, n := range nums {
			out <- n
		}
	}()
	return out
}

func square(in <-chan int) <-chan int {
	out := make(chan int)
	go func() {
		defer close(out)
		for n := range in {
			out <- n * n
		}
	}()
	return out
}

func main() {
	for v := range square(square(gen(1, 2, 3))) {
		fmt.Print(v, " ")
	}
	fmt.Println()
}
```

```output
1 16 81 
```

Each stage closes its output when its input is exhausted, so the close "flows" down the pipeline. Fan-out is starting several copies of a stage reading the same input channel; **fan-in** is merging several channels into one, with a WaitGroup and a closer goroutine exactly as in the worker pool.

### Limiting concurrency with a semaphore

A **counting semaphore** is a counter of available slots with two operations: acquire, which blocks when none is free, and release. A buffered channel of capacity `n` implements one: send to acquire a slot, receive to release it.

```go
package main

import (
	"fmt"
	"sync"
	"sync/atomic"
	"time"
)

func main() {
	sem := make(chan struct{}, 3)  // at most 3 at a time
	var running, peak atomic.Int32 // integers safe for concurrent use (Ch 13)
	var wg sync.WaitGroup

	for i := 0; i < 10; i++ {
		wg.Go(func() {
			sem <- struct{}{}        // acquire (blocks when 3 are running)
			defer func() { <-sem }() // release

			n := running.Add(1)
			for { // record the highest value seen
				p := peak.Load()
				if n <= p || peak.CompareAndSwap(p, n) {
					break
				}
			}
			time.Sleep(5 * time.Millisecond) // the "work"
			running.Add(-1)
		})
	}
	wg.Wait()
	fmt.Println("peak concurrency:", peak.Load())
}
```

```output
peak concurrency: 3
```

Use this when you start one goroutine per item but must cap how many run at once: calls to a rate-limited API, file downloads, or queries against a small connection pool. `golang.org/x/sync/semaphore` and `errgroup.SetLimit` (Chapter 13) offer the same idea with more features.

### Signal with `close`

Closing a channel wakes **every** receiver at once, which makes `chan struct{}` the idiomatic broadcast signal ("stop", "ready", "shutdown started"). A channel used this way to stop goroutines is called a **done channel**:

```go
package main

import (
	"fmt"
	"sync"
)

func main() {
	done := make(chan struct{})
	var wg sync.WaitGroup
	for range 3 {
		wg.Go(func() {
			<-done // blocks until done is closed
		})
	}
	close(done) // releases all three; a send would release only one
	wg.Wait()
	fmt.Println("all stopped")
}
```

```output
all stopped
```

Stopping is **cooperative**: a goroutine that never checks `done` can't be stopped from outside. A working goroutine checks it in a `select` beside its other cases. `ctx.Done()` is exactly this kind of channel, with deadlines and propagation added, so prefer a context in new code.

## 12.5 Goroutine leaks

A **leak** is a goroutine that never finishes because it's blocked forever: usually on a send that nobody will receive, or a receive from a channel nobody will close. Leaked goroutines hold their stack and everything they reference. In a server, a leak per request slowly eats memory until the process is killed.

```go
package main

import (
	"fmt"
	"runtime"
	"time"
)

func searchLeaky(query string) string {
	ch := make(chan string) // unbuffered
	for _, replica := range []string{"a", "b", "c"} {
		go func() {
			time.Sleep(time.Millisecond)
			ch <- replica + ":" + query // only the first send is received...
		}()
	}
	return <-ch // ...the other two goroutines block forever
}

func searchFixed(query string) string {
	ch := make(chan string, 3) // room for every sender
	for _, replica := range []string{"a", "b", "c"} {
		go func() {
			time.Sleep(time.Millisecond)
			ch <- replica + ":" + query // never blocks
		}()
	}
	return <-ch
}

func main() {
	before := runtime.NumGoroutine()
	searchLeaky("go")
	time.Sleep(50 * time.Millisecond)
	fmt.Println("leaked:", runtime.NumGoroutine()-before)

	before = runtime.NumGoroutine()
	searchFixed("go")
	time.Sleep(50 * time.Millisecond)
	fmt.Println("leaked:", runtime.NumGoroutine()-before)
}
```

```output
leaked: 2
leaked: 0
```

**How to avoid leaks:**

- For every goroutine you start, know **how it will end**. If you can't answer that, it's a leak waiting to happen.
- Give result channels **enough buffer** for all senders when only some results will be read (as in `searchFixed`).
- Pass a **`context`** and `select` on `ctx.Done()` in every blocking send or receive, so cancellation unblocks the goroutine.
- Make sure **someone closes** channels that others `range` over.
- In tests, check `runtime.NumGoroutine()` before and after, or use `go.uber.org/goleak`. In production, the goroutine count is a standard metric, and `/debug/pprof/goroutine` shows where they're all stuck.

## 12.6 Deadlock

A **deadlock** is a state in which a set of goroutines are all blocked, each waiting for something only another member of the set could do. Common causes are a send with no possible receiver, a `range` over a channel nobody closes, and two goroutines that lock the same two mutexes in opposite order. (The standard cure for the last one is a fixed global locking order.)

Two related failures are not deadlocks. In a **livelock**, goroutines keep running and reacting to each other but make no progress, such as two workers that both back off and retry in step. In **starvation**, one goroutine never gets the resource it needs because others keep getting it first.

If every goroutine is blocked, the runtime notices and stops the program:

```go
package main

import "fmt"

func main() {
	ch := make(chan int)
	ch <- 1 // no receiver will ever exist
	fmt.Println("unreachable")
}
```

```output
fatal error: all goroutines are asleep - deadlock!
...
```

This only detects the case where **all** goroutines are stuck. If even one goroutine is still running (an HTTP server's listener, a ticker), a partial deadlock is not detected; it shows up as hung requests and leaked goroutines instead. This is a fatal error: it can't be recovered.

## 12.7 Under the hood

- **A channel is a pointer to an `hchan` struct** in the runtime, holding: a lock, a circular buffer (for buffered channels) with its count and indexes, and two wait queues: goroutines blocked sending (`sendq`) and receiving (`recvq`). Every operation takes the channel's lock briefly.
- **Blocking parks the goroutine, not the thread.** A goroutine that blocks on a channel is put on the channel's wait queue and taken off its OS thread, which immediately runs other goroutines. When the other side arrives, it makes the waiting goroutine runnable again. Blocking costs a few hundred nanoseconds, not a thread context switch.
- **Direct handoff:** on an unbuffered channel (or when a receiver is already waiting), the sender copies the value **directly into the waiting receiver's stack** and wakes it, skipping the buffer.
- **`select`** locks all the involved channels in a fixed order (to avoid deadlocks between `select`s), checks the cases in a **random order** (that's where the fairness comes from), and if none is ready, enqueues the goroutine on every channel until one fires.
- **`close`** wakes all waiting receivers (they get zero values) and makes all waiting senders panic.
- **Cost:** a channel operation is roughly tens of nanoseconds uncontended, slower than a mutex. Channels are for coordination and passing ownership, not for protecting a counter (use a mutex or atomic, Chapter 13).

> **Coming from Java:** goroutines are closer to Java 21 **virtual threads** than to platform threads: cheap, multiplexed onto a few OS threads, parked when blocked. Channels are like a `BlockingQueue` (unbuffered ≈ `SynchronousQueue`), with `select` added, which Java has no direct equivalent for. `WaitGroup` is like a `CountDownLatch`.

## Interview questions

<details>
<summary>What is a goroutine, and how is it different from an OS thread?</summary>

A function running concurrently, managed by the Go runtime rather than the OS. Goroutines start with a few KB of growable stack (threads have about 1–8 MB fixed), are created and switched in user space by the Go scheduler (cheap), and many goroutines are multiplexed onto a small number of OS threads. Blocking a goroutine parks it without blocking its thread.
</details>

<details>
<summary>Buffered vs unbuffered channel?</summary>

An unbuffered channel makes sender and receiver meet: a send completes only when a receiver takes the value, so it synchronises them. A buffered channel queues up to `n` values: sends block only when it's full, receives only when it's empty. Use unbuffered for handoffs and signals, buffered for queues and semaphores.
</details>

<details>
<summary>What happens when you send to, receive from, or close a closed channel? A nil channel?</summary>

Closed: send panics, receive returns buffered values and then the zero value with `ok == false`, close panics. Nil: send and receive block forever, close panics.
</details>

<details>
<summary>Who should close a channel?</summary>

The sender, when receivers need to know no more values are coming. With multiple senders, a coordinator closes it after all senders finish (WaitGroup + closer goroutine). Receivers should never close a channel they receive from, and closing isn't required for garbage collection.
</details>

<details>
<summary>How does <code>select</code> choose when several cases are ready?</summary>

Randomly (uniform pseudo-random choice), to avoid starvation. With a `default` case and no ready case, `default` runs immediately. A case on a nil channel is never selected.
</details>

<details>
<summary>What is a goroutine leak? How do you prevent one?</summary>

A goroutine blocked forever (typically on a send or receive that will never happen), holding memory indefinitely. Prevent it by knowing how each goroutine exits, buffering result channels for all senders, selecting on `ctx.Done()` in blocking operations, and closing channels that others range over. Detect it with goroutine-count metrics, pprof and goleak in tests.
</details>

<details>
<summary>How do you implement a worker pool in Go?</summary>

A jobs channel, N worker goroutines that `range` over it and send to a results channel, a producer that sends jobs then closes the jobs channel, and a goroutine that waits on a WaitGroup for the workers and then closes the results channel. The consumer ranges over results.
</details>

<details>
<summary>How do you limit the number of concurrent goroutines?</summary>

A fixed worker pool, or a buffered channel used as a semaphore (send to acquire a slot, receive to release), or `errgroup.Group.SetLimit`, or `golang.org/x/sync/semaphore`.
</details>

<details>
<summary>"Don't communicate by sharing memory; share memory by communicating." What does it mean?</summary>

Prefer passing data (and its ownership) between goroutines over channels instead of having several goroutines access shared variables protected by locks. It's guidance, not a rule: mutexes are still the right tool for protecting simple shared state like a cache or a counter (Chapter 13).
</details>

<details>
<summary>When does Go report "all goroutines are asleep - deadlock!"?</summary>

When every goroutine in the program is blocked on channel operations, locks or `select` with no way to proceed. It's a fatal, unrecoverable error. Partial deadlocks, where some goroutines are still running, aren't detected.
</details>

## Predict the output

**Puzzle 1**

```go
package main

import "fmt"

func main() {
	ch := make(chan int, 3)
	ch <- 1
	ch <- 2
	close(ch)
	fmt.Println(len(ch), cap(ch))
	for i := 0; i < 3; i++ {
		v, ok := <-ch
		fmt.Print(v, ok, " ")
	}
	fmt.Println()
}
```

<details>
<summary>Answer</summary>

```output
2 3
1 true 2 true 0 false 
```

Closing doesn't discard buffered values: two are still there (`len` 2). After they're received, the closed channel returns the zero value and `false`.
</details>

**Puzzle 2**

```go
package main

import "fmt"

func main() {
	var a chan int // nil
	b := make(chan int, 1)
	b <- 42
	select {
	case v := <-a:
		fmt.Println("a", v)
	case v := <-b:
		fmt.Println("b", v)
	}
	select {
	case v := <-a:
		fmt.Println("a", v)
	default:
		fmt.Println("nothing ready")
	}
}
```

<details>
<summary>Answer</summary>

```output
b 42
nothing ready
```

A receive from a nil channel is never ready, so the first `select` can only take `b`. In the second, neither case is ready (only `a` is listed, and it is nil), so `default` runs. Without the `default`, the second `select` would block forever and the program would deadlock.
</details>

**Puzzle 3**

```go
package main

import (
	"fmt"
	"sync"
)

func main() {
	var wg sync.WaitGroup
	out := make(chan int, 3)
	for i := range 3 {
		wg.Go(func() { out <- i * 10 })
	}
	wg.Wait()
	close(out)
	sum := 0
	for v := range out {
		sum += v
	}
	fmt.Println(sum, len(out))
}
```

<details>
<summary>Answer</summary>

```output
30 0
```

Each goroutine captures its own `i` (Go 1.22+), sending 0, 10 and 20 in some order. The buffer of 3 lets all sends finish before `wg.Wait()` returns, so closing afterwards is safe. The range drains the channel, so its length ends at 0. With an unbuffered channel, this program would deadlock: the senders would wait for a receiver while `main` waits in `wg.Wait()`.
</details>
