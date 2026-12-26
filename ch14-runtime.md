# Chapter 14: The Runtime

Every Go binary contains the **runtime**: the code that schedules goroutines, grows their stacks, allocates memory and collects garbage. You never call it directly, but interviews for Go roles ask about it often, and it explains the performance advice in earlier chapters. This chapter covers the GMP scheduler, goroutine stacks, escape analysis, the garbage collector, the memory model, and the tools that show what the runtime is doing.

Three terms used throughout:

- **OS thread:** a flow of execution scheduled by the operating system kernel. Each has its own stack, and switching between threads goes through the kernel.
- **Stack:** the memory holding a goroutine's active **frames**, one per function call in progress. Allocating and freeing a frame only moves the stack pointer.
- **Heap:** memory for values whose lifetime isn't tied to a function call. Allocation goes through the allocator, and reclamation through the garbage collector.

## 14.1 The scheduler: G, M and P

A CPU core executes one thread at a time, so with 10,000 goroutines on 8 cores something must decide which run now. The kernel does that for threads. For goroutines, the **scheduler** in the Go runtime does it in user space, where a switch saves only a few registers and costs far less than a kernel context switch. This many-to-many mapping of goroutines onto threads is called **M:N scheduling**. (That M is just a count, not the M in the table below.)

The Go scheduler multiplexes many goroutines onto a few OS threads. It is built from three kinds of objects:

| | What it is | How many |
|---|---|---|
| **G** (goroutine) | a goroutine: its stack, its saved registers (instruction pointer and so on), its state | as many as you start |
| **M** (machine) | an OS thread that executes Go code | created as needed; mostly about one per P, plus threads blocked in system calls |
| **P** (processor) | a scheduling context: the right to run Go code, plus a **local run queue** of runnable Gs and a per-P memory cache | exactly **`GOMAXPROCS`** |

An M must hold a P to run Go code. So `GOMAXPROCS` caps how many goroutines execute Go code **at the same instant**; it doesn't cap how many goroutines or threads exist.

![Two Ps each hold a local run queue of goroutines and are attached to an OS thread M that runs one goroutine at a time. An idle P steals half of another P's queue. A thread blocked in a system call has given its P to another thread.](diagrams/gmp-scheduler.svg)

**How a P finds the next goroutine to run:**

1. On every 61st scheduling round, one goroutine from the **global run queue** first, so goroutines there can't starve.
2. Its `runnext` slot (a goroutine just made runnable by the current one, such as the receiver of a channel send, gets to run next for cache locality).
3. Its **local run queue** (up to 256 Gs, no locking needed).
4. The **global run queue** (needs a lock, so it takes a batch).
5. The **network poller**: goroutines whose sockets are now ready.
6. **Work stealing**: take **half** of another P's local queue.

New goroutines go to the current P's local queue; when it's full, half of it moves to the global queue.

**What happens when a goroutine blocks:**

| Blocks on | What the runtime does |
|---|---|
| channel, mutex, `select`, `time.Sleep` | the G is **parked** (moved off the M into a wait queue); the M immediately runs another G. No OS thread is blocked. |
| network I/O | the G is parked and its socket registered with the **netpoller** (epoll on Linux, kqueue on macOS, IOCP on Windows). When the socket is ready, the G becomes runnable again. Ten thousand idle connections need ten thousand goroutines but only a handful of threads. |
| a blocking **system call** (file I/O, cgo) | the M really blocks. The P is **handed off** to another M (a spare one or a new one) so other goroutines keep running. When the syscall returns, the G tries to get a P back, or goes to the global queue. |

**Preemption.** A goroutine that never blocks (a tight loop) could hold its P forever. A background runtime thread, **sysmon**, notices any G running for more than about **10 ms** and preempts it. Since Go 1.14 this is **asynchronous**: the runtime sends the thread a signal and switches goroutines at almost any instruction. Before 1.14, preemption only happened at function calls, so a loop without calls could freeze a whole P (puzzle 1).

**`GOMAXPROCS`:**

- The default is the number of CPU cores available. Since **Go 1.25**, on Linux the runtime also respects the **container's CPU limit** (cgroups), and re-checks it periodically. Before that, a container limited to 2 CPUs on a 64-core machine got `GOMAXPROCS=64`, causing heavy throttling; services used `go.uber.org/automaxprocs` to fix it.
- Override with the `GOMAXPROCS` environment variable or `runtime.GOMAXPROCS(n)`. Rarely needed.
- `runtime.NumGoroutine()` reports the current goroutine count: export it as a metric.

> **Coming from Java:** Java 21 virtual threads use the same idea, called M:N scheduling (many virtual threads mounted on a few carrier threads, parked while blocked). Go has done this since version 1.0, for every goroutine, and its whole standard library is written for it: there's no "pinning" problem with `synchronized` blocks because Go has none.

## 14.2 Goroutine stacks

Every call pushes a **frame** holding the function's local variables, spilled registers and return address. OS threads typically reserve a fixed-size stack, which must be large enough for the worst case and makes threads expensive in bulk. Goroutine stacks are **growable**, so they can start small and still support deep recursion. This program is one million calls deep:

```go
package main

import "fmt"

func depth(n int) int {
	var pad [64]byte // 64 bytes of stack per call, on top of the frame itself
	if n == 0 {
		return int(pad[0])
	}
	return depth(n-1) + 1
}

func main() {
	fmt.Println(depth(1_000_000)) // a million frames: the stack grows to well over 64 MB
}
```

```output
1000000
```

- A goroutine starts with a **small stack**: at least 2 KB (since Go 1.19 the runtime picks the starting size from the average stack use it has seen). That's why goroutines are cheap: a Java platform thread reserves about 1 MB.
- Each function's prologue checks whether the stack has room for its frame. If not, the runtime allocates a **stack twice as big, copies** the old stack into it, fixes up the pointers that point into the stack, and continues. This is called **contiguous (copying) stacks**, used since Go 1.4.
- Copying works because the runtime knows where every pointer is; and it's the reason Go doesn't allow pointer arithmetic, and why you can't hold a raw address of a stack variable across calls in `unsafe` code.
- During GC, a goroutine using less than a quarter of its stack gets it **shrunk** to half.
- The maximum stack size is **1 GB** on 64-bit systems. Infinite recursion hits it and crashes the program (it can't be recovered):

```go
package main

func forever(n int) int { return forever(n+1) + 1 }

func main() { forever(0) }
```

```output
runtime: goroutine stack exceeds 1000000000-byte limit
...
```

## 14.3 Escape analysis: stack or heap?

A frame is invalid once its function returns, so any value that may still be referenced afterwards must not live in it. **Escape analysis** is the compile-time analysis that determines this. It builds a graph of how addresses flow between variables, parameters, results and the heap. If a variable's address can reach something that outlives its frame, the variable **escapes**. The analysis is conservative: when it can't prove that a value is safe on the stack, it uses the heap.

In Go **you never choose** where a value lives. The compiler decides: a value goes on the **stack** if it can prove the value isn't used after the function returns; otherwise it **escapes to the heap**. Stack allocation is almost free (moving a pointer) and needs no garbage collection; heap allocation costs more and creates GC work.

`go build -gcflags=-m` prints the decisions. For this file (`//go:noinline` stops the compiler from inlining a function, which keeps the report readable):

```go
package main

import (
	"os"
)

type User struct {
	Name string
	Age  int
}

//go:noinline
func newUserPtr(name string) *User {
	u := User{Name: name}
	return &u // u outlives the call
}

//go:noinline
func newUserVal(name string) User {
	u := User{Name: name}
	return u // copied out to the caller
}

var cache []*User

func remember(u *User) { cache = append(cache, u) }

func main() {
	p := newUserPtr("a")
	v := newUserVal("b")
	local := User{Name: "c"}
	stored := User{Name: "d"}
	remember(&stored)
	small := make([]int, 8)
	big := make([]int, 100000)
	n := len(os.Args) * 4
	dyn := make([]int, n)
	var anyv any = local.Age
	_, _, _, _, _, _ = p, v, small, big, dyn, anyv
}
```

Go 1.27.4 reports (inlining lines removed):

```
./main.go:13:17: leaking param: name
./main.go:14:2: moved to heap: u
./main.go:19:17: leaking param: name to result ~r0 level=0
./main.go:26:15: leaking param: u
./main.go:26:40: append escapes to heap
./main.go:32:2: moved to heap: stored
./main.go:33:10: append escapes to heap
./main.go:34:15: make([]int, 8) does not escape
./main.go:35:13: make([]int, 100000) escapes to heap
./main.go:37:13: make([]int, n) does not escape
./main.go:38:22: local.Age does not escape
```

**What makes a value escape:**

| Cause | Example above |
|---|---|
| returning a pointer to a local variable | `moved to heap: u` in `newUserPtr` |
| storing a pointer somewhere that outlives the call: a global, a struct on the heap, a channel | `stored`, because `remember` saves `&stored` in a global slice |
| a size that is **too large** for the stack (over 64 KB for `make` of a known size) | `make([]int, 100000)` (800 KB) |
| a value placed in an interface **and** the interface escapes (for example `fmt.Println(x)` often makes `x` escape) | not here: `anyv` is never used elsewhere, so it stays on the stack |
| a closure capturing a variable when the closure outlives the function | a goroutine closure that captures a local |

**What doesn't escape:** returning a struct **by value** (`newUserVal` copies it out), small `make`s of known size, and slices passed down to functions that don't keep them. Since Go 1.25, even `make([]T, n)` with a **non-constant** small `n` can use a 32-byte stack buffer, as `dyn` shows.

"Leaking param" means the parameter's value flows out of the function (to the result or the heap), so the caller's argument may have to escape. That decision is made at each call site.

**How to use this in practice:**

- Don't contort code to avoid escapes. Write clear code, then **profile**. If allocation shows up as a hotspot, check `-gcflags=-m` on that function.
- Returning a pointer from a constructor (`NewServer() *Server`) is normal Go: that object is long-lived anyway.
- In hot loops, reuse buffers (`buf = buf[:0]`), preallocate with `make(…, 0, n)`, and avoid converting values to `any` (for example in logging calls on every iteration).
- Inlining matters: when a small function is inlined into its caller, its values are analysed in the caller's context and often stay on the stack.

## 14.4 Memory allocation

**Allocating** means reserving memory for a value. The allocator must be fast with many threads allocating at once, and must limit **fragmentation**: free memory split into pieces too small to use. Go addresses the first with per-P caches and the second with size classes.

- The allocator is based on **TCMalloc**. Memory is divided into **spans** (runs of 8 KB pages), each holding objects of one **size class** (about 68 classes up to 32 KB). That's why slice capacities round to sizes like 848 or 1280 (Chapter 5).
- Each P has its own cache of spans (**mcache**), so most small allocations need **no lock**: pick the next free slot in the P's span for that size class.
- Objects under 16 bytes that contain no pointers are packed together by a **tiny allocator** (short strings, small ints boxed in interfaces).
- Objects over 32 KB get their own span straight from the heap.
- Spans for objects **without pointers** are marked as "noscan", so the GC never has to look inside them. A `[]byte` or `[]int` of any size costs the GC almost nothing to mark; a `[]*User` must be scanned element by element.

## 14.5 The garbage collector

A heap object is **live** if it is **reachable**: some chain of pointers leads to it from a **root** (a global variable or a variable on a goroutine's stack). The garbage collector finds the reachable objects and reclaims the rest. Reachability is an approximation of "still needed", which is why a forgotten reference, such as an entry in a global map, is a memory leak even in a garbage-collected language.

Collectors trade three things against each other: **latency** (how long the program is paused), **throughput** (the share of CPU left for the program) and **memory** overhead.

Go's GC is a **concurrent, tri-colour, mark-and-sweep** collector. It is **non-generational** and **non-compacting** (objects never move), and it's tuned for **low latency**: pauses are typically well under a millisecond, at the cost of some CPU during collection.

**Tri-colour marking:**

1. All objects start **white** (not yet known to be reachable).
2. The **roots** (goroutine stacks, globals, registers) are coloured **grey**: reachable, but their pointers haven't been scanned.
3. Workers repeatedly take a grey object, mark everything it points to grey, and turn the object **black** (reachable, fully scanned).
4. When no grey objects remain, every white object is unreachable and its memory is **swept** (reused).

Because your goroutines keep running and changing pointers while marking happens, the compiler inserts a **write barrier** on pointer writes during the mark phase, so the GC never misses an object that a black object starts pointing to. The program only stops the world for two short pauses: to start marking (enable the write barrier) and to finish it.

**When does a GC cycle start?** Controlled by two settings:

- **`GOGC`** (default **100**): start the next cycle when the heap has grown by 100% of the live heap (plus stacks and globals) since the last one. With 200 MB live, the next GC starts around 400 MB. `GOGC=200` means fewer cycles and more memory; `GOGC=50` the opposite; `GOGC=off` disables GC.
- **`GOMEMLIMIT`** (Go 1.19+): a **soft memory limit** such as `GOMEMLIMIT=900MiB`. As total memory approaches it, the GC runs more often to stay under it. Set it to about 90% of a container's memory limit, so the GC works harder before the kernel's out-of-memory killer ends the process.

**Mark assists:** if a goroutine allocates faster than the background GC can mark, the runtime makes that goroutine do some marking work itself before its allocation proceeds. This keeps the heap from running away, and it's why heavy allocation shows up as latency in request handlers.

**Green Tea GC:** since Go 1.26 the default marking algorithm scans memory **span by span** (8 KB pages of same-sized objects) instead of chasing individual objects across the heap. Nearby objects are scanned together, which uses CPU caches much better and cuts GC CPU time noticeably for programs with many small objects. It can be turned off with `GOEXPERIMENT=nogreenteagc` at build time, which should only be needed when investigating a regression.

**Watching the GC:**

```bash
GODEBUG=gctrace=1 ./server
```

```
gc 3 @0.002s 0%: 0+0+0 ms clock, 0+0/0/0+0 ms cpu, 18->18->18 MB, 18 MB goal, 0 MB stacks, 0 MB globals, 4 P
```

Read it as: GC cycle 3, 2 ms after start, 0% of CPU spent on GC so far; times of the pause/concurrent-mark/pause phases; heap size at start → at end of marking → live heap, and the goal for the next cycle; with 4 Ps.

**Reducing GC cost** (in order of usefulness): allocate less (reuse buffers, preallocate, avoid needless pointers); use `sync.Pool` for hot temporary objects; set `GOMEMLIMIT` in containers; raise `GOGC` if you have spare memory. Profile first (section 14.7).

> **Coming from Java:** the JVM's collectors (G1, ZGC) are generational and compacting, with many tuning flags. Go has essentially two knobs, `GOGC` and `GOMEMLIMIT`, and relies on escape analysis keeping many short-lived objects on the stack, which plays the role the young generation plays in Java.

## 14.6 The Go memory model

The memory model answers: when one goroutine writes a variable, when is another goroutine **guaranteed** to see the write? Compilers and CPUs reorder memory operations, so without synchronisation the answer is "maybe never":

```go
// BROKEN: no synchronisation
var data string
var ready bool

go func() {
	data = "hello"
	ready = true
}()

for !ready { // may spin forever (the compiler can hoist the read out of the loop)
}
fmt.Println(data) // may print "" even if ready was seen as true
```

The rule is **happens-before**: if event A happens before event B, then B sees A's effects. Within one goroutine, statements happen in program order. **Between** goroutines, only synchronisation creates happens-before edges:

| Synchronisation | Guarantee |
|---|---|
| channel | a **send** happens before the corresponding **receive** completes |
| | **closing** a channel happens before a receive that returns because it's closed |
| | on an unbuffered channel, the **receive** happens before the send completes |
| | the k-th receive on a channel with capacity C happens before the (k+C)-th send completes (this is why a buffered channel works as a semaphore) |
| `sync.Mutex` | the n-th `Unlock` happens before the (n+1)-th `Lock` returns |
| `sync.Once` | the single call of `f` happens before any `Do` returns |
| `sync.WaitGroup` | each `Done` happens before the `Wait` it unblocks returns |
| `sync/atomic` | all atomic operations behave as if in one global order (sequentially consistent, like Java `volatile`) |
| `go` statement | the `go` statement happens before the goroutine starts running |

The fixed version, using a channel:

```go
package main

import "fmt"

var data string

func main() {
	done := make(chan struct{})
	go func() {
		data = "hello" // (1)
		close(done)    // (2) happens before (3)
	}()
	<-done            // (3)
	fmt.Println(data) // guaranteed to see (1)
}
```

```output
hello
```

The write (1) comes before (2) in its goroutine; (2) happens before (3); (3) comes before the print in `main`. So the print must see `"hello"`.

**Key points:**

- A program **without data races** behaves as if goroutines took turns running in some order (sequential consistency). Go guarantees this; it's why fixing races is enough.
- A program **with** a data race has limited guarantees: a read may see any value written, or for multi-word values (strings, slices, interfaces) even a **torn mix** of two writes, which can crash the program. Don't reason about "harmless" races; fix them.
- The Go memory model was revised in **Go 1.19** to formally match C++, Java and Rust: atomics are sequentially consistent.

## 14.7 Profiling: seeing what the runtime does

**Profiling** measures where a running program spends a resource. Go's CPU profiler is a **sampling** profiler: about 100 times per second of CPU time it records the current call stack, so functions appear in proportion to the time they use, at an overhead low enough for production. The heap profiler samples allocations, on average one per 512 KB allocated.

| Tool | Answers |
|---|---|
| `go test -bench . -benchmem` | how fast is this code, and how many allocations per operation (Chapter 15) |
| CPU profile (`go tool pprof`) | which functions use the CPU |
| heap profile | which code allocates, and what's still live |
| goroutine profile | how many goroutines exist and where each one is blocked: the tool for finding leaks |
| block / mutex profiles | where goroutines wait on channels and locks |
| execution trace (`go tool trace`) | a timeline of every P: scheduling delays, GC pauses, syscalls |

In a server, importing the profiling handlers exposes all of them over HTTP:

```go
import _ "net/http/pprof" // registers /debug/pprof/* on http.DefaultServeMux

// in main, on an internal-only port:
go func() { log.Println(http.ListenAndServe("localhost:6060", nil)) }()
```

```bash
go tool pprof -http=:8081 http://localhost:6060/debug/pprof/profile?seconds=30   # CPU
go tool pprof -http=:8081 http://localhost:6060/debug/pprof/heap                  # memory
curl http://localhost:6060/debug/pprof/goroutine?debug=1                          # goroutine stacks
```

Never expose these endpoints publicly: they reveal internals and the profile endpoint costs CPU. `-http` opens a web UI with flame graphs. Go also supports **profile-guided optimisation** (PGO, Go 1.21+): put a CPU profile from production as `default.pgo` in the main package, and `go build` uses it to inline hot functions more aggressively, typically for a few percent of speed-up.

## Interview questions

<details>
<summary>Explain the GMP model.</summary>

G is a goroutine, M an OS thread, P a logical processor holding a local run queue and allocation cache. An M needs a P to run Go code, and there are `GOMAXPROCS` Ps. Each P runs goroutines from its local queue. When that is empty it tries the global queue, then the network poller, then steals half of another P's queue. It also checks the global queue first on every 61st round, so nothing there starves. Blocking operations park the goroutine; blocking syscalls hand the P to another M.
</details>

<details>
<summary>What happens when a goroutine makes a blocking system call?</summary>

The M (thread) blocks in the kernel, so the runtime detaches its P and hands it to another M (spare or newly created) so other goroutines keep running. When the call returns, the goroutine tries to reacquire a P; if none is free, it goes to the global run queue and its M parks. Network I/O is different: it goes through the netpoller and doesn't block a thread.
</details>

<details>
<summary>How does Go handle 10,000 concurrent network connections with a few threads?</summary>

Each connection's goroutine that would block on a read is parked and its file descriptor registered with the netpoller (epoll/kqueue/IOCP). Threads run other goroutines. When data arrives, the netpoller makes the goroutine runnable again. The code looks blocking but the runtime does non-blocking I/O underneath.
</details>

<details>
<summary>Is the Go scheduler preemptive?</summary>

Yes. Since Go 1.14, sysmon detects goroutines running longer than about 10 ms and preempts them asynchronously with a signal, so even tight loops without function calls can be interrupted. Before 1.14 preemption was cooperative, at function calls only.
</details>

<details>
<summary>How do goroutine stacks work? Why are goroutines cheap?</summary>

A goroutine starts with a small stack (at least 2 KB). Function prologues check for space; when it runs out, the runtime allocates a stack twice as large and copies the old one over, adjusting pointers. Stacks shrink during GC. The maximum is 1 GB on 64-bit. Small stacks plus user-space scheduling make goroutines far cheaper than OS threads.
</details>

<details>
<summary>What is escape analysis? How do you see its results?</summary>

A compile-time analysis deciding whether each value can live on the function's stack or must be allocated on the heap because it may be used after the function returns (returned pointers, stored in globals or heap objects, captured by escaping closures, too large, or put in escaping interfaces). `go build -gcflags=-m` prints the decisions.
</details>

<details>
<summary>Describe Go's garbage collector.</summary>

Concurrent tri-colour mark-and-sweep, non-generational and non-compacting, running alongside the program with a write barrier during marking and two short stop-the-world pauses, typically well under 1 ms. Since Go 1.26 the default "Green Tea" marking scans memory span by span for better cache locality. It's paced by `GOGC` and `GOMEMLIMIT`, and goroutines that allocate fast are made to help with marking (mark assists).
</details>

<details>
<summary>What do <code>GOGC</code> and <code>GOMEMLIMIT</code> do?</summary>

`GOGC` (default 100) sets how much the heap may grow, as a percentage of the live heap, before the next GC cycle: a trade-off between memory and GC CPU. `GOMEMLIMIT` sets a soft limit on total Go memory; near the limit the GC runs more often. In containers, set `GOMEMLIMIT` to about 90% of the memory limit to avoid out-of-memory kills.
</details>

<details>
<summary>Why doesn't Go's GC need generations or compaction?</summary>

Escape analysis keeps many short-lived values on the stack, which takes much of the load a young generation handles in Java. The size-class allocator limits fragmentation without moving objects, and not moving objects keeps the write barrier and interoperability with C simpler. The design favours low pause times over peak throughput.
</details>

<details>
<summary>What does "happens-before" mean in the Go memory model? Give examples.</summary>

If A happens before B, B is guaranteed to observe A's memory effects. Across goroutines, only synchronisation creates this order: a channel send happens before the matching receive completes, a close before a receive that sees it closed, a mutex unlock before the next lock, `Once.Do`'s function before any `Do` returns, `wg.Done` before the `Wait` it releases. Without these, another goroutine may never see a write.
</details>

<details>
<summary>How would you investigate high memory use or latency in a Go service?</summary>

Enable `net/http/pprof` on an internal port. Take a heap profile (what allocates and what's live), a CPU profile (often GC and allocation show up), and a goroutine profile (leaks). Check `GODEBUG=gctrace=1` for GC frequency, consider `GOMEMLIMIT`, and use `go tool trace` for scheduling or GC pause problems. For memory that **keeps growing**, take two heap profiles some time apart and compare them: `go tool pprof -diff_base=old.pb.gz new.pb.gz` shows what grew. The `inuse_space` view shows what is live now (leaks), `alloc_space` everything allocated so far (GC pressure). Typical causes are leaked goroutines, maps or caches that never evict, and small slices that keep large arrays alive. Fix those before tuning `GOGC`.
</details>

## Predict the output

**Puzzle 1**

```go
package main

import (
	"fmt"
	"runtime"
	"time"
)

func main() {
	runtime.GOMAXPROCS(1) // one P: only one goroutine runs Go code at a time
	go func() {
		for { // a tight loop with no function calls
		}
	}()
	time.Sleep(20 * time.Millisecond) // main gives up the P
	fmt.Println("main is still running")
}
```

<details>
<summary>Answer</summary>

```output
main is still running
```

While `main` sleeps, the looping goroutine takes the only P and never blocks. Since Go 1.14, sysmon preempts it after about 10 ms with a signal, so `main` gets the P back when its sleep ends. Before Go 1.14, this program would hang forever: the loop has no function calls, the only place the old cooperative scheduler could switch.
</details>

**Puzzle 2**

```go
package main

import "fmt"

var msg string

func main() {
	ch := make(chan int, 1)
	go func() {
		msg = "set"
		ch <- 1
	}()
	<-ch
	fmt.Println(msg)

	msg = "main"
	done := make(chan bool)
	go func() {
		fmt.Println(msg)
		done <- true
	}()
	<-done
}
```

<details>
<summary>Answer</summary>

```output
set
main
```

Both prints are guaranteed. The first: the goroutine's write comes before its send, and the send happens before `main`'s receive completes. The second: `main`'s write comes before the `go` statement, and the `go` statement happens before the new goroutine starts. Without these edges, neither read would be guaranteed to see the write.
</details>

**Puzzle 3**

```go
package main

import "fmt"

type Point struct{ X, Y int }

//go:noinline
func a() Point { p := Point{1, 2}; return p }

//go:noinline
func b() *Point { p := Point{3, 4}; return &p }

func main() {
	fmt.Println(a(), *b())
}
```

Which of the two `Point` values must be on the heap? What does it print?

<details>
<summary>Answer</summary>

```output
{1 2} {3 4}
```

Only `b`'s `p`: its address is returned, so it must outlive `b`'s stack frame (`-gcflags=-m` reports `moved to heap: p`). `a` returns a copy, so its `p` stays on `a`'s stack. Both are correct Go; only the cost differs. (`-m` also reports `a() escapes to heap` and `*b() escapes to heap` on the `Println` line: those are the **copies** put into `Println`'s `any` arguments, a separate allocation caused by the interface conversion.)
</details>
