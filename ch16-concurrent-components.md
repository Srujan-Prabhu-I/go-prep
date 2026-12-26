# Chapter 16: Building Concurrent Components

Chapters 12 and 13 explained the primitives: goroutines, channels, mutexes and contexts. This chapter assembles them into five components that backend services need and interviewers ask you to write: a fan-in, a bounded worker pool, a rate limiter, a TTL cache and a retry function. The language features are already familiar. What is new is the set of decisions behind each component.

Two related components are covered elsewhere: the LRU cache in the DSA handbook (Chapter 16) and the circuit breaker in the backend handbook (Chapter 24).

## 16.1 Five questions to answer first

A **concurrent component** is a type or function that several goroutines use at once, or that starts goroutines of its own. Its correctness depends on decisions that the signatures alone don't show. Settle these before writing code:

1. **What is shared, and what protects it?** Name the mutex and the fields it guards, or the one goroutine that owns the data.
2. **What is the bound?** Goroutines, queue length and map size all need a limit. Anything without one eventually fails under load.
3. **How does each goroutine end?** Through a closed channel, a cancelled context or a `Stop` method.
4. **Who closes each channel?** Only a party that knows no more sends will happen.
5. **What happens when it is full, late or stopped?** Block, drop or return an error. The caller must be able to tell which.

In an interview, saying these answers aloud before coding is worth as much as the code.

## 16.2 Fan-in: merging channels

**Fan-in** combines several input channels into one output channel. It needs one goroutine per input, since each blocks on its own receive. The output may be closed only when **all** of them have finished, so a separate goroutine waits for them and then closes it.

The subtle part is cancellation. Each goroutine can block in two places, on the receive **and** on the send, so both need a `ctx.Done()` case:

```go
package main

import (
	"context"
	"fmt"
	"sync"
)

func Merge[T any](ctx context.Context, inputs ...<-chan T) <-chan T {
	out := make(chan T)
	var wg sync.WaitGroup
	for _, in := range inputs {
		wg.Go(func() {
			for {
				select {
				case <-ctx.Done():
					return
				case v, ok := <-in:
					if !ok {
						return // this input is finished
					}
					select {
					case out <- v:
					case <-ctx.Done(): // the consumer has gone away
						return
					}
				}
			}
		})
	}
	go func() {
		wg.Wait()
		close(out) // safe: no sender is left
	}()
	return out
}

func generate(from, to int) <-chan int {
	ch := make(chan int, to-from+1) // room for all values, so nothing blocks here
	for i := from; i <= to; i++ {
		ch <- i
	}
	close(ch)
	return ch
}

func main() {
	sum := 0
	for v := range Merge(context.Background(), generate(1, 5), generate(6, 10)) {
		sum += v
	}
	fmt.Println("sum:", sum)

	ctx, cancel := context.WithCancel(context.Background())
	never := make(chan int) // never sends, never closes
	out := Merge(ctx, never)
	cancel()
	_, ok := <-out
	fmt.Println("open after cancel:", ok)
}
```

```output
sum: 55
open after cancel: false
```

- **Order:** values from one input keep their order, but values from different inputs interleave unpredictably. That's why the program prints a sum.
- **If the inner `select` were a plain `out <- v`,** a consumer that stopped reading early would leave every goroutine blocked on its send forever: a goroutine leak (Chapter 12).
- **Cancellation isn't a flush.** After `cancel`, a value already received may be dropped. If every value matters, let the inputs close instead.

## 16.3 A bounded worker pool

The worker pool in Chapter 12 processed a fixed list of jobs. A server needs a long-lived one: handlers submit jobs at any time, and the pool must have an answer when they arrive faster than they are processed.

**Backpressure** is the mechanism by which an overloaded component slows down or refuses its callers instead of accepting work without limit. A bounded queue gives two choices when it is full: **block** the caller, or **reject** the job at once. An HTTP handler usually rejects and responds with 429 or 503, because a blocked request also holds memory and a connection.

Stopping has a trap. `Close` must close the `jobs` channel so that the workers finish, but sending on a closed channel panics, and a `Submit` may be running at that moment. So one mutex covers both the `closed` flag and the send:

```go
package main

import (
	"errors"
	"fmt"
	"sync"
)

var (
	ErrFull   = errors.New("pool: queue full")
	ErrClosed = errors.New("pool: closed")
)

type Pool struct {
	jobs chan func()
	wg   sync.WaitGroup

	mu     sync.Mutex // guards closed, and orders sends before close(jobs)
	closed bool
}

func NewPool(workers, queue int) *Pool {
	p := &Pool{jobs: make(chan func(), queue)}
	for range workers {
		p.wg.Go(func() {
			for job := range p.jobs {
				job()
			}
		})
	}
	return p
}

// Submit never blocks: it queues the job or reports why it can't.
func (p *Pool) Submit(job func()) error {
	p.mu.Lock()
	defer p.mu.Unlock()
	if p.closed {
		return ErrClosed
	}
	select {
	case p.jobs <- job:
		return nil
	default:
		return ErrFull
	}
}

// Close stops new submissions and waits until the queued jobs have run.
func (p *Pool) Close() {
	p.mu.Lock()
	if !p.closed {
		p.closed = true
		close(p.jobs)
	}
	p.mu.Unlock()
	p.wg.Wait()
}

func main() {
	p := NewPool(1, 1)
	started, release := make(chan struct{}), make(chan struct{})

	fmt.Println("A:", p.Submit(func() { close(started); <-release; fmt.Println("A ran") }))
	<-started // the only worker is now busy with A
	fmt.Println("B:", p.Submit(func() { fmt.Println("B ran") }))
	fmt.Println("C:", p.Submit(func() { fmt.Println("C ran") }))

	close(release)
	p.Close()
	fmt.Println("D:", p.Submit(func() {}))
}
```

```output
A: <nil>
B: <nil>
C: pool: queue full
A ran
B ran
D: pool: closed
```

- **Holding a mutex during a channel operation** is normally a mistake, because the send could block while the lock is held. Here the `default` case guarantees that it never blocks.
- **`Close` drains the queue:** `range` over a closed channel still delivers the buffered jobs before it ends.
- **A panicking job crashes the whole process.** A production pool recovers inside the worker, around each `job()` call, and logs the stack (Chapter 9).
- **To run a fixed list of calls,** `errgroup` with `SetLimit(n)` is shorter (Chapter 13).

## 16.4 A rate limiter: token bucket

A **rate limiter** caps how often an action may happen, usually per client. In the **token bucket** algorithm, a bucket holds up to `burst` tokens and refills at `rate` tokens per second. Each request takes one token, and a request that finds less than one is refused. So short bursts are allowed, while the long-term average can't exceed `rate`.

A direct implementation would need a goroutine per bucket to add tokens. That isn't necessary: the number of tokens at any moment follows from the count at the last request and the time since then. This **lazy refill** computes it on demand:

```text
tokens = min(burst, tokens + elapsed seconds × rate)
```

The limiter gets the current time from a function field, `now`. Production code uses `time.Now`, and the program below passes a clock it controls, so the output doesn't depend on real time. This is the standard way to make time-dependent code testable:

```go
package main

import (
	"fmt"
	"sync"
	"time"
)

type bucket struct {
	tokens float64
	last   time.Time // when tokens was last computed
}

type Limiter struct {
	rate  float64 // tokens added per second
	burst float64 // maximum tokens
	now   func() time.Time

	mu      sync.Mutex // guards buckets
	buckets map[string]*bucket
}

func NewLimiter(rate, burst float64, now func() time.Time) *Limiter {
	return &Limiter{rate: rate, burst: burst, now: now, buckets: make(map[string]*bucket)}
}

func (l *Limiter) Allow(key string) bool {
	l.mu.Lock()
	defer l.mu.Unlock()

	now := l.now()
	b, ok := l.buckets[key]
	if !ok {
		b = &bucket{tokens: l.burst, last: now} // a new client starts full
		l.buckets[key] = b
	}
	b.tokens = min(l.burst, b.tokens+now.Sub(b.last).Seconds()*l.rate)
	b.last = now
	if b.tokens < 1 {
		return false
	}
	b.tokens--
	return true
}

func main() {
	clock := time.Date(2026, 1, 1, 0, 0, 0, 0, time.UTC)
	l := NewLimiter(2, 3, func() time.Time { return clock }) // 2 per second, burst of 3

	try := func(label, key string, n int) {
		allowed := 0
		for range n {
			if l.Allow(key) {
				allowed++
			}
		}
		fmt.Printf("%s: %d of %d allowed\n", label, allowed, n)
	}

	try("asha, burst", "asha", 5)
	try("ravi, own bucket", "ravi", 1)
	clock = clock.Add(time.Second)
	try("asha, 1s later", "asha", 5)
	clock = clock.Add(time.Hour)
	try("asha, 1h later", "asha", 5)
}
```

```output
asha, burst: 3 of 5 allowed
ravi, own bucket: 1 of 1 allowed
asha, 1s later: 2 of 5 allowed
asha, 1h later: 3 of 5 allowed
```

- **The whole read-compute-write must be under one lock.** If two goroutines both read `tokens` as 1, both would be allowed.
- **Memory:** `buckets` grows with every new key, so a real limiter must remove idle ones. A bucket that has had time to refill completely behaves exactly like a new one, so it's safe to delete after `burst / rate` seconds without requests. The sweep in section 16.5 does this kind of cleanup.
- **Several instances:** this limit applies per process. With five replicas, a client gets up to five times the limit, unless the counters live in a shared store such as Redis.
- **In real projects,** `golang.org/x/time/rate` provides a well-tested token bucket for one key, with `Allow` and a blocking `Wait(ctx)`.

**Other algorithms:** a **sliding window log** stores the time of each recent request and counts those inside the window. It is exact, but its memory grows with the limit. A **fixed window** keeps one counter per interval. It's the simplest, but it allows up to twice the limit around a window boundary.

## 16.5 A TTL cache with background cleanup

A **TTL cache** (time to live) stores each value with an expiry time. Expiry needs two mechanisms, and each solves a different problem:

- **On read:** `Get` checks the expiry time, so a caller never sees an expired value. This gives **correctness**.
- **In the background:** a goroutine regularly deletes expired entries, because keys that nobody reads again would otherwise stay forever. This **bounds memory**.

The background goroutine is driven by a **`time.Ticker`**, which sends on its channel `C` at a fixed interval. It must also be possible to stop it, or every cache you create leaks a goroutine:

```go
package main

import (
	"fmt"
	"sync"
	"time"
)

type entry[V any] struct {
	value   V
	expires time.Time
}

type Cache[K comparable, V any] struct {
	ttl time.Duration

	mu    sync.Mutex // guards items
	items map[K]entry[V]

	stop     chan struct{}
	stopOnce sync.Once
	wg       sync.WaitGroup
}

func NewCache[K comparable, V any](ttl, sweepEvery time.Duration) *Cache[K, V] {
	c := &Cache[K, V]{ttl: ttl, items: make(map[K]entry[V]), stop: make(chan struct{})}
	c.wg.Go(func() {
		t := time.NewTicker(sweepEvery)
		defer t.Stop()
		for {
			select {
			case <-t.C:
				c.sweep()
			case <-c.stop:
				return
			}
		}
	})
	return c
}

func (c *Cache[K, V]) Set(k K, v V) {
	c.mu.Lock()
	defer c.mu.Unlock()
	c.items[k] = entry[V]{value: v, expires: time.Now().Add(c.ttl)}
}

func (c *Cache[K, V]) Get(k K) (V, bool) {
	c.mu.Lock()
	defer c.mu.Unlock()
	e, ok := c.items[k]
	if !ok || !time.Now().Before(e.expires) {
		var zero V
		return zero, false
	}
	return e.value, true
}

func (c *Cache[K, V]) Len() int {
	c.mu.Lock()
	defer c.mu.Unlock()
	return len(c.items)
}

func (c *Cache[K, V]) sweep() {
	c.mu.Lock()
	defer c.mu.Unlock()
	now := time.Now()
	for k, e := range c.items {
		if !now.Before(e.expires) {
			delete(c.items, k) // deleting during range is allowed
		}
	}
}

// Stop ends the background goroutine. It is safe to call more than once.
func (c *Cache[K, V]) Stop() {
	c.stopOnce.Do(func() { close(c.stop) })
	c.wg.Wait()
}

func main() {
	c := NewCache[string, int](200*time.Millisecond, 50*time.Millisecond)
	defer c.Stop()

	c.Set("a", 1)
	fmt.Println(c.Get("a"))
	time.Sleep(500 * time.Millisecond)
	fmt.Println(c.Get("a"))
	fmt.Println("entries:", c.Len())
}
```

```output
1 true
0 false
entries: 0
```

- **`sync.Once` around `close`** makes `Stop` idempotent; closing a channel twice panics.
- **`Stop` waits** for the goroutine, so nothing touches the cache after it returns.
- **The sweep holds the lock** while it visits every entry, which blocks readers of a very large cache. Production caches split the map into **shards**, each with its own lock.
- **A slow sweep doesn't pile up ticks.** A ticker drops ticks when the receiver isn't ready.
- **A TTL alone doesn't bound the size.** Many different keys within one TTL still grow the map, so add a maximum size with an eviction policy such as LRU.
- **When a popular key expires,** many requests miss at once and all query the database: a **cache stampede**. `golang.org/x/sync/singleflight` lets one caller load the value while the others wait for its result.

### Testing it without real waiting

Tests that sleep are slow, and they fail randomly on a busy machine. `testing/synctest` runs the test in a **bubble** with a fake clock. When every goroutine in the bubble is blocked, the clock jumps to the next timer:

```go
func TestCacheExpires(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		c := NewCache[string, int](time.Hour, time.Minute)
		defer c.Stop()

		c.Set("a", 1)
		time.Sleep(59 * time.Minute) // returns at once: fake time
		if _, ok := c.Get("a"); !ok {
			t.Error("expired too early")
		}
		time.Sleep(2 * time.Minute)
		synctest.Wait() // let the sweeping goroutine finish its work
		if c.Len() != 0 {
			t.Error("the expired entry was not removed")
		}
	})
}
```

It covers more than an hour of fake time in a few milliseconds. The bubble also catches leaks: without `c.Stop()`, the sweeping goroutine would still exist at the end and the test would fail.

## 16.6 Retry with exponential backoff and jitter

Calls over a network fail for **transient** reasons: a restart, a dropped connection, a brief overload. Retrying often succeeds. But careless retries make an outage worse, so a retry function needs all of these:

- **A limit on attempts,** so a permanent failure is eventually reported.
- **Exponential backoff:** the delay doubles after each failure, up to a cap, which gives the other side time to recover.
- **Jitter:** a random part in each delay. Without it, clients that failed together retry together, in synchronised waves.
- **Cancellation:** the wait must end when the context does.
- **A way to stop early:** a 400 response will fail the same way every time, so the operation must be able to mark an error as permanent.

```go
package main

import (
	"context"
	"errors"
	"fmt"
	"math/rand/v2"
	"time"
)

// Permanent marks an error that retrying can't fix.
type Permanent struct{ Err error }

func (p *Permanent) Error() string { return p.Err.Error() }
func (p *Permanent) Unwrap() error { return p.Err }

// Retry calls op up to attempts times (at least 1). base and maxDelay must be positive.
func Retry(ctx context.Context, attempts int, base, maxDelay time.Duration, op func(context.Context) error) error {
	delay := base
	for i := 1; ; i++ {
		err := op(ctx)
		if err == nil {
			return nil
		}
		if _, ok := errors.AsType[*Permanent](err); ok {
			return err
		}
		if i >= attempts {
			return fmt.Errorf("after %d attempts: %w", i, err)
		}
		select {
		case <-time.After(rand.N(delay)): // "full jitter": anywhere from 0 to delay
		case <-ctx.Done():
			return fmt.Errorf("retry stopped: %w (last error: %v)", ctx.Err(), err)
		}
		delay = min(delay*2, maxDelay)
	}
}

func main() {
	ctx := context.Background()
	errBusy := errors.New("503 busy")

	calls := 0
	err := Retry(ctx, 5, time.Millisecond, 10*time.Millisecond, func(context.Context) error {
		calls++
		if calls < 3 {
			return errBusy
		}
		return nil
	})
	fmt.Println(calls, err)

	err = Retry(ctx, 3, time.Millisecond, 10*time.Millisecond, func(context.Context) error { return errBusy })
	fmt.Println(err, errors.Is(err, errBusy))

	calls = 0
	err = Retry(ctx, 5, time.Millisecond, 10*time.Millisecond, func(context.Context) error {
		calls++
		return &Permanent{errors.New("400 bad request")}
	})
	fmt.Println(calls, err)

	short, cancel := context.WithTimeout(ctx, 20*time.Millisecond)
	defer cancel()
	err = Retry(short, 5, time.Hour, time.Hour, func(context.Context) error { return errBusy })
	fmt.Println(errors.Is(err, context.DeadlineExceeded))
}
```

```output
3 <nil>
after 3 attempts: 503 busy true
1 400 bad request
true
```

- **Retry only idempotent operations,** those with the same effect whether they run once or twice. A timeout doesn't tell you whether the server did the work, so repeating a payment request may charge twice. Send an **idempotency key** that the server uses to recognise duplicates.
- **Retry at one layer only.** Three layers with three attempts each can turn one request into 27 calls.
- **Respect `Retry-After`** when a 429 or 503 response includes it.
- **For delays of minutes or hours,** don't keep a goroutine waiting: the retry is lost when the process restarts. Store the next attempt time in a database or queue and let a worker pick it up. A webhook delivery system works this way.

## Interview questions

<details>
<summary>In a fan-in, who closes the output channel, and why not one of the senders?</summary>

A separate goroutine that waits on a `WaitGroup` for all the senders. A single sender can't know whether the others are finished, and if it closed the channel, their next send would panic.
</details>

<details>
<summary>How do you apply backpressure in Go?</summary>

Use a bounded channel as the queue. When it's full, either block the sender (it slows down) or reject with a `select` and `default` (the caller gets an error, such as HTTP 429 or 503). An unbounded queue only hides the overload until memory runs out.
</details>

<details>
<summary>How do you close a channel safely when other goroutines may still send on it?</summary>

Make sure no send can happen after the close. Either wait for all senders with a `WaitGroup` and then close, or guard a `closed` flag and the non-blocking send with one mutex, as the pool does. Another option is never to close the data channel and to signal the end with a separate `done` channel.
</details>

<details>
<summary>Explain the token bucket. Why does it need no background goroutine?</summary>

A bucket holds up to `burst` tokens and refills at a constant rate; each request takes one or is refused. The token count is a function of the last count and the elapsed time, so it can be computed when a request arrives (lazy refill).
</details>

<details>
<summary>Why does a TTL cache check expiry on read if a background goroutine already removes expired entries?</summary>

The sweep runs at intervals, so an entry can be expired but not yet removed. The check on read guarantees that no stale value is returned; the sweep only frees memory.
</details>

<details>
<summary>Why add jitter to exponential backoff?</summary>

Clients that failed at the same moment compute the same delays, so without randomness they all retry at the same moments and overload the recovering service again. Jitter spreads the retries out.
</details>

<details>
<summary>Which errors should not be retried?</summary>

Those that will fail the same way again: validation errors, most 4xx responses, failed authentication. Also operations that are not idempotent, unless an idempotency key protects them, and anything after the context has ended.
</details>

<details>
<summary>How do you test code that depends on time?</summary>

Either inject the clock, with a `now func() time.Time` field that the test controls, or run the test in a `testing/synctest` bubble, where sleeps, timers and tickers use a fake clock. Avoid real sleeps in tests.
</details>

## Predict the output

**Puzzle 1**

```go
package main

import (
	"fmt"
	"time"
)

func main() {
	delay, maxDelay := 100*time.Millisecond, 500*time.Millisecond
	var total time.Duration
	for range 5 {
		fmt.Print(delay, " ")
		total += delay
		delay = min(delay*2, maxDelay)
	}
	fmt.Println(total)
}
```

<details>
<summary>Answer</summary>

```output
100ms 200ms 400ms 500ms 500ms 1.7s
```

The delay doubles until the cap: `min(800ms, 500ms)` is `500ms`, and it stays there. The total is the longest time a caller could wait between attempts, which is worth computing before you choose the settings.
</details>

**Puzzle 2**

```go
package main

import (
	"fmt"
	"time"
)

func main() {
	t := time.NewTicker(time.Millisecond)
	t.Stop()
	select {
	case _, ok := <-t.C:
		fmt.Println("received", ok)
	case <-time.After(20 * time.Millisecond):
		fmt.Println("nothing")
	}
}
```

<details>
<summary>Answer</summary>

```output
nothing
```

`Stop` ends the ticks but does **not** close the channel, so a receive from `t.C` blocks forever. A goroutine that runs `for range t.C` therefore doesn't end when the ticker is stopped. It needs a separate stop signal, as in the TTL cache.
</details>
