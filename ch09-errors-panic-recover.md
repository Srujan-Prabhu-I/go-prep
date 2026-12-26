# Chapter 9: Errors, panic and recover

Go has no exceptions. A function that can fail returns an `error` value, and the caller decides what to do with it, right there in the code. `panic` exists, but only for bugs and truly unrecoverable situations. This chapter covers creating, wrapping, checking and handling errors the way production Go code does, and when `panic` and `recover` are appropriate.

## 9.1 The `error` interface

An **error** in Go is a value of the predeclared interface type `error`. A function that can fail returns one as its last result; `nil` means success. Nothing is thrown, and control returns to the caller in the ordinary way:

`n, err := strconv.Atoi(s)` followed by `if err != nil { … }`

An exception in Java leaves the normal flow and unwinds the call stack until a matching `catch`. A Go error goes exactly one level up, to the caller, which must explicitly handle it, return it or discard it.

Two standard constructors cover most cases. `errors.New(text)` returns a new error holding fixed text. Each call returns a **distinct** value, so two errors with equal text are not `==`. `fmt.Errorf(format, …)` builds the text from a format string, and its verb `%w` also stores the given error inside the new one, so callers can still find it (section 9.4):

```go
package main

import (
	"errors"
	"fmt"
	"strconv"
)

func parseAge(s string) (int, error) {
	n, err := strconv.Atoi(s)
	if err != nil {
		return 0, fmt.Errorf("parse age %q: %w", s, err) // add context, keep the cause
	}
	if n < 0 || n > 150 {
		return 0, errors.New("age out of range")
	}
	return n, nil
}

func main() {
	for _, in := range []string{"21", "abc", "200"} {
		age, err := parseAge(in)
		if err != nil {
			fmt.Println("error:", err)
			continue
		}
		fmt.Println("age:", age)
	}
}
```

```output
age: 21
error: parse age "abc": strconv.Atoi: parsing "abc": invalid syntax
error: age out of range
```

For `"abc"`, the message has two parts. `parse age "abc"` is the context our function added, and the rest is the original error from `Atoi`. (`continue` skips to the next input.)

`error` is a built-in interface:

```go
type error interface {
	Error() string
}
```

**The rules and conventions:**

- The error is the **last** result. If it's not `nil`, ignore the other results (they should be zero values).
- **Check errors immediately**, and return early: `if err != nil { return …, err }`. The normal path stays unindented.
- `errors.New("…")` creates a simple error; `fmt.Errorf` formats one, and `%w` wraps another error inside it (section 9.4).
- Error strings are **lowercase and without trailing punctuation**, because they get joined into chains: `"load config: open app.yaml: no such file or directory"`.
- Each layer adds **what it was doing**, not "error:" or "failed to". `fmt.Errorf("load config: %w", err)` reads well in a chain; `"error: failed to load config: %w"` doesn't.

> **Coming from Java:** errors are ordinary return values, not thrown objects. There's no `try/catch`, no checked exceptions, no stack unwinding for expected failures. Every place that can fail is visible in the code, which makes control flow explicit at the cost of more `if err != nil` lines.

## 9.2 Sentinel errors and `errors.Is`

Callers often need to branch on the **kind** of failure: "not found" becomes HTTP 404, "database down" becomes 503. The text of an error is meant for people and may change at any time, so it must not be parsed or compared. The condition needs an identity that code can test.

A **sentinel error** is a package-level error value that callers compare against:

```go
package main

import (
	"errors"
	"fmt"
)

var ErrNotFound = errors.New("not found")

func findUser(id int) (string, error) {
	if id != 1 {
		return "", fmt.Errorf("find user %d: %w", id, ErrNotFound)
	}
	return "asha", nil
}

func main() {
	_, err := findUser(7)
	fmt.Println(err)
	fmt.Println(err == ErrNotFound)          // false: it's wrapped
	fmt.Println(errors.Is(err, ErrNotFound)) // true: Is walks the chain
}
```

```output
find user 7: not found
false
true
```

- Name sentinels `ErrSomething` and export them when callers need to react to them.
- **Always compare with `errors.Is`, not `==`.** `==` only matches the outermost error; `errors.Is` unwraps the chain and checks each level.
- Standard library sentinels you'll meet: `io.EOF` (end of input; not really an error), `sql.ErrNoRows`, `context.Canceled`, `context.DeadlineExceeded`, `os.ErrNotExist`, `http.ErrServerClosed`.

**When to use sentinels:** for a small set of conditions callers branch on ("not found" → 404, "already exists" → 409). Keep them few: every exported sentinel is part of your API.

## 9.3 Custom error types and `errors.As`

Since `error` is an interface, any type with an `Error() string` method is an error type, and it can carry structured data in its fields.

When the caller needs **data** about the error (which field, which status code, whether to retry), define a type:

```go
package main

import (
	"errors"
	"fmt"
)

type HTTPError struct {
	Status int
	URL    string
}

func (e *HTTPError) Error() string { return fmt.Sprintf("GET %s: status %d", e.URL, e.Status) }

func fetch(url string) error {
	return fmt.Errorf("fetch profile: %w", &HTTPError{Status: 503, URL: url})
}

func main() {
	err := fetch("https://api.x.com/me")

	var he *HTTPError
	if errors.As(err, &he) { // finds the first *HTTPError in the chain
		fmt.Println("status:", he.Status, "retry:", he.Status >= 500)
	}

	if he2, ok := errors.AsType[*HTTPError](err); ok { // Go 1.26+: generic (Ch 10), no variable needed
		fmt.Println("url:", he2.URL)
	}
}
```

```output
status: 503 retry: true
url: https://api.x.com/me
```

- `errors.As(err, &target)` walks the chain and, if it finds an error assignable to the target's type, stores it in `target` and returns `true`. Pass a **pointer to a variable** of the error type; passing anything else panics.
- `errors.AsType[E](err)` (Go 1.26+) does the same and returns the typed value directly, which is shorter and type-checked at compile time. Prefer it in new code.
- Custom error types usually have **pointer receivers** and are returned as `&MyError{…}`. Then `errors.As` targets `*MyError`.
- Don't type-assert errors directly (`err.(*HTTPError)`): it fails as soon as the error is wrapped.

### Sentinel or type?

| Need | Use |
|---|---|
| caller only needs to know **which** condition | sentinel + `errors.Is` |
| caller needs **details** (field, code, retry-after) | custom type + `errors.As` / `errors.AsType` |
| caller just reports the error | plain `fmt.Errorf` with context |

A type can also control what `errors.Is` matches, by implementing `Is(target error) bool`. With this method, every `*HTTPError` with status 404 matches `ErrNotFound`:

```go
func (e *HTTPError) Is(target error) bool {
	return target == ErrNotFound && e.Status == 404
}
```

## 9.4 Wrapping

**Wrapping** an error means returning a new error that adds context and keeps a reference to the original, available through an `Unwrap` method. The result is a chain (or a tree, when one error wraps several). Its text reads from the outermost operation to the root cause: `start app: read config: open missing.yaml: …`. The errors themselves remain accessible to code.

`errors.Unwrap` returns the next error in the chain. `errors.Is` and `errors.As` search the whole tree, depth first:

```go
package main

import (
	"errors"
	"fmt"
	"io/fs"
	"os"
)

func readConfig() error {
	_, err := os.ReadFile("missing.yaml")
	if err != nil {
		return fmt.Errorf("read config: %w", err)
	}
	return nil
}

func startApp() error {
	if err := readConfig(); err != nil {
		return fmt.Errorf("start app: %w", err)
	}
	return nil
}

func main() {
	err := startApp()
	fmt.Println(err)
	fmt.Println(errors.Is(err, fs.ErrNotExist))
	fmt.Println(errors.Unwrap(errors.Unwrap(err)) != nil)

	opaque := fmt.Errorf("start app: %v", err) // %v: text only, chain cut
	fmt.Println(errors.Is(opaque, fs.ErrNotExist))

	joined := errors.Join(errors.New("email invalid"), errors.New("age missing"))
	fmt.Println(joined)
	both := fmt.Errorf("validate: %w; %w", fs.ErrNotExist, fs.ErrPermission) // several %w (Go 1.20+)
	fmt.Println(errors.Is(both, fs.ErrPermission))
}
```

```output
start app: read config: open missing.yaml: The system cannot find the file specified.
true
true
false
email invalid
age missing
true
```

(`fs.ErrNotExist` and `os.ErrNotExist` are the same value. The operating-system message, "The system cannot find the file specified.", is Windows; on Linux it reads "no such file or directory".)

- `%w` in `fmt.Errorf` wraps: the new error's `Unwrap` method returns the original, so `errors.Is` and `errors.As` can reach it.
- `%v` includes only the **text**: the chain is cut.
- `errors.Join(e1, e2, …)` combines several errors (one per line when printed), and `Is`/`As` check all of them. Good for validation results and cleanup errors.

**`%w` or `%v`?** Wrapping makes the inner error part of your API: callers can now depend on it. Wrap with `%w` when callers should be able to check the cause (it's your own sentinel, or a well-known one like `context.Canceled`). Use `%v` when the cause is an implementation detail you may change: for example, a repository package hiding whether it uses Postgres or MySQL errors.

## 9.5 Handling errors well

**Handle each error once.** Either handle it (log it, retry, return a fallback, send an HTTP response) or return it, never both. Logging and returning makes the same error appear five times in the logs as it moves up the call stack.

**Add context as it goes up.** Each layer wraps with what it was doing. At the top (HTTP handler, CLI `main`, worker loop) the error is logged once with the full chain: `"create order: charge payment: POST /payments: status 503"`.

**Translate at boundaries.** Lower layers return domain errors; the HTTP layer maps them to responses:

```go
switch {
case errors.Is(err, ErrNotFound):
	http.Error(w, "not found", http.StatusNotFound)
case errors.Is(err, ErrConflict):
	http.Error(w, "already exists", http.StatusConflict)
default:
	logger.Error("create order", "err", err) // full chain in logs
	http.Error(w, "internal error", http.StatusInternalServerError) // no internals to the client
}
```

**Don't ignore errors.** `_ = f.Close()` is a deliberate decision; leaving `err` unchecked is a bug. Linters (`errcheck`, part of `golangci-lint`) catch unchecked errors.

**Errors don't carry stack traces.** That's by design (they're cheap values), which is why context messages matter. If you need traces, log them at the top, or use a library that records them.

## 9.6 `panic`

A **panic** is a run-time failure that aborts the normal flow of a goroutine. It is raised by the runtime when an operation can't be carried out (an index out of range, a nil dereference), or by calling `panic(v)`. It signals a broken assumption in the program, not a condition in its environment, which is why it isn't used for ordinary failures:

```go
package main

import "fmt"

func main() {
	defer fmt.Println("deferred calls still run")
	nums := []int{1, 2, 3}
	i := 5
	fmt.Println(nums[i])
}
```

```output
deferred calls still run
panic: runtime error: index out of range [5] with length 3
...
```

The sequence is called **panicking**. The current function stops at the failing operation and its deferred calls run. Control passes to its caller, whose deferred calls run, and so on up to the function that started the goroutine. If nothing recovers, the program prints the panic value and a stack trace, and **exits with status 2**. (By default the trace covers the panicking goroutine only; `GOTRACEBACK=all` prints every goroutine.)

**What causes panics:** run-time errors (index out of range, nil pointer dereference, nil map write, failed type assertion, integer division by zero, closed-channel send), and explicit calls to `panic(value)`.

**When to call `panic` yourself:**

- A **programmer error** that should never happen: an impossible `switch` case, a broken invariant, invalid arguments that indicate a bug.
- **Startup failures** where continuing makes no sense, inside `init` or `main`: a required config value is missing. (Returning an error from a `run()` function and calling `os.Exit(1)` in `main` is often cleaner.)
- **`Must…` helpers** for values known at compile time: `regexp.MustCompile`, `template.Must`. They panic because a bad constant pattern is a bug, not a run-time condition.

**Never panic for expected failures:** bad user input, a missing database row, a timeout, a failed network call. Those are errors. A library that panics on bad input forces every caller to write `recover`.

### A panic in any goroutine kills the whole program

A panic unwinds only its own goroutine's stack (goroutines are concurrently running functions, Chapter 12). When it reaches the top without being recovered, the runtime terminates the **process**, not just that goroutine:

```go
package main

import (
	"fmt"
	"time"
)

func main() {
	go func() {
		panic("worker crashed")
	}()
	time.Sleep(100 * time.Millisecond)
	fmt.Println("never printed")
}
```

```output
panic: worker crashed
...
```

`main` can't recover a panic from another goroutine. Each goroutine that might panic needs its own `defer`/`recover` if the program should survive it. This matters for background workers in servers.

## 9.7 `recover`

**`recover`** is a built-in function that stops a panic in progress and returns the value passed to `panic`. It has an effect only when called directly by a deferred function, because deferred calls are the only code that runs while a goroutine is panicking.

In the program, dividing by zero panics. The deferred function catches it and turns it into a normal error. The results are **named** (`result`, `err`) so that the deferred function can set `err`:

```go
package main

import (
	"fmt"
)

func safeDivide(a, b int) (result int, err error) {
	defer func() {
		if r := recover(); r != nil { // r is the value passed to panic
			err = fmt.Errorf("recovered: %v", r)
		}
	}()
	return a / b, nil
}

func main() {
	fmt.Println(safeDivide(10, 2))
	fmt.Println(safeDivide(1, 0))
	fmt.Println("program continues")
}
```

```output
5 <nil>
0 recovered: runtime error: integer divide by zero
program continues
```

**The rules:**

- `recover()` stops a panic and returns the panic value. It only works when called **directly by a deferred function**. Called anywhere else (normal code, or a helper called by the deferred function), it returns `nil` and does nothing.
- After recovery, the function that deferred the call returns normally, with whatever values its **named results** hold. That's how `safeDivide` turns a panic into an error.
- `recover()` returns `nil` if there's no panic. Since Go 1.21, `panic(nil)` turns into a `*runtime.PanicNilError`, so a non-nil result always means a panic happened.
- You can re-panic after inspecting the value (`panic(r)`) if you can't handle it.

**When to use `recover`:** at **boundaries** that must survive a bug in one unit of work:

- An HTTP server recovering per request. `net/http` already recovers panics in handlers (logs them and closes the connection), but many apps add middleware that logs the stack and returns a 500 response.
- A worker pool recovering per job, so one bad message doesn't kill the worker goroutine.
- Turning a panic from a third-party library into an error.

**Not recoverable at all:** fatal runtime errors such as `concurrent map writes`, running out of memory, stack overflow beyond the maximum (1 GB on 64-bit), and `all goroutines are asleep - deadlock!`. These end the process immediately.

## 9.8 Under the hood

- **Errors are just values.** Creating one is an allocation of a small struct; returning one is returning an interface (two words). There's no stack capture, so errors are cheap even in hot paths, unlike exceptions in Java, which record a stack trace on creation.
- **Wrapping builds a linked chain.** `fmt.Errorf` with `%w` returns a `*fmt.wrapError` holding the message and the inner error; `errors.Is` and `errors.As` follow `Unwrap()` (or `Unwrap() []error` for joined errors) down the chain.
- **Panics unwind with defers.** The runtime walks the goroutine's stack frames, running deferred calls in LIFO order. When a deferred function calls `recover`, the runtime marks the panic recovered and resumes execution by returning from the function that deferred it.
- **The exit code** for an unrecovered panic is 2; for `os.Exit(1)`, it's 1. Kubernetes and process managers see the difference.
- **`GOTRACEBACK`** controls how much the panic message prints: `GOTRACEBACK=all` shows every goroutine, `crash` also dumps core.

## Interview questions

<details>
<summary>Why doesn't Go have exceptions?</summary>

Its designers wanted failure handling to be explicit and local: an error is a value returned from the function, and the caller handles it right there. This avoids hidden control-flow jumps, makes every failure point visible in the code, and keeps errors cheap (no stack capture). `panic` exists for bugs, not for expected failures.
</details>

<details>
<summary>What is error wrapping? <code>%w</code> vs <code>%v</code>?</summary>

Wrapping creates a new error with added context that still contains the original, retrievable with `errors.Unwrap`, `errors.Is` and `errors.As`. `fmt.Errorf("…: %w", err)` wraps; `%v` only copies the text, so callers can't inspect the cause. Wrap when the cause is part of your contract; use `%v` to hide implementation details.
</details>

<details>
<summary>Difference between <code>errors.Is</code> and <code>errors.As</code>?</summary>

`errors.Is(err, target)` checks whether any error in the chain **equals** a specific value (sentinels like `ErrNotFound`). `errors.As(err, &target)` finds the first error in the chain of a specific **type** and gives you that value, so you can read its fields. Go 1.26 adds `errors.AsType[T](err)`.
</details>

<details>
<summary>Why use <code>errors.Is</code> instead of <code>==</code>?</summary>

`==` only compares the outermost error. Once any layer wraps the error with `%w`, `==` fails, while `errors.Is` checks every error in the chain.
</details>

<details>
<summary>Sentinel errors vs custom error types: when do you use each?</summary>

Sentinels when callers only need to know which condition happened (not found, conflict). Custom types when callers need extra data (status code, field name, retry delay). Both should be checked with `errors.Is` / `errors.As`.
</details>

<details>
<summary>When should you use <code>panic</code>?</summary>

For programmer errors and impossible states, for fatal startup problems, and in `Must` helpers for compile-time-known inputs. Never for expected failures like bad input, missing data or network errors, which should be returned as errors.
</details>

<details>
<summary>How does <code>recover</code> work? Where does it have to be called?</summary>

It must be called directly inside a deferred function. During a panic, it stops the unwinding and returns the panic value; the function that deferred it then returns normally (named results can be set to report an error). Outside a deferred function it returns `nil`.
</details>

<details>
<summary>Can you recover from a panic in another goroutine?</summary>

No. `recover` only stops a panic in its own goroutine. An unrecovered panic in any goroutine crashes the whole process, so goroutines that may panic need their own deferred recover.
</details>

<details>
<summary>What's wrong with logging an error and also returning it?</summary>

The same error gets logged at every layer as it propagates, producing duplicate, confusing logs. Handle each error once: either return it (with context) or deal with it (log, retry, respond).
</details>

<details>
<summary>Which failures can't be recovered?</summary>

Fatal runtime errors: concurrent map writes, out of memory, exceeding the maximum stack size, and the deadlock detector ("all goroutines are asleep"). They terminate the process without running **any** deferred calls, not even those of the failing goroutine.
</details>

## Predict the output

**Puzzle 1**

```go
package main

import (
	"errors"
	"fmt"
)

var ErrTimeout = errors.New("timeout")

func main() {
	a := fmt.Errorf("call api: %w", ErrTimeout)
	b := fmt.Errorf("call api: %v", ErrTimeout)
	c := fmt.Errorf("retry: %w", a)
	fmt.Println(errors.Is(a, ErrTimeout), errors.Is(b, ErrTimeout), errors.Is(c, ErrTimeout))
	fmt.Println(a.Error() == b.Error(), errors.Unwrap(b) == nil)
}
```

<details>
<summary>Answer</summary>

```output
true false true
true true
```

`a` wraps `ErrTimeout`, and `c` wraps `a`, so `Is` finds it through two levels. `b` used `%v`: same text, but no chain, so `Is` fails and `Unwrap` returns `nil`.
</details>

**Puzzle 2**

```go
package main

import "fmt"

func handle() {
	if r := recover(); r != nil {
		fmt.Println("recovered:", r)
	}
}

func direct() {
	defer handle() // handle IS the deferred function
	panic("one")
}

func indirect() {
	defer func() {
		handle() // handle is called BY the deferred function
	}()
	panic("two")
}

func main() {
	direct()
	fmt.Println("after direct")
	indirect()
	fmt.Println("after indirect")
}
```

<details>
<summary>Answer</summary>

```output
recovered: one
after direct
panic: two
...
```

`recover` works only when called directly by the deferred function. In `direct`, `handle` itself is deferred, so it recovers. In `indirect`, the deferred function is the anonymous closure, and `handle` is one call deeper, so `recover` returns `nil` and the panic crashes the program.
</details>

**Puzzle 3**

```go
package main

import "fmt"

func named() (n int) {
	defer func() {
		recover()
		n = -1
	}()
	n = 10
	panic("x")
}

func unnamed() int {
	n := 10
	defer func() {
		recover()
		n = -1
	}()
	if n > 0 {
		panic("x")
	}
	return n
}

func main() {
	fmt.Println(named(), unnamed())
}
```

<details>
<summary>Answer</summary>

```output
-1 0
```

After a recovered panic, the function returns whatever its result variables hold. `named` sets its named result to -1 in the deferred function. `unnamed` panicked before reaching `return n`, and its result has no name, so the deferred function can't set it: the function returns the zero value 0. Changing the local `n` doesn't matter.
</details>
