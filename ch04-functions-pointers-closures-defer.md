# Chapter 4: Functions, Pointers, Closures and defer

Functions in Go are values. They can return several results, and every argument is passed by value. This chapter covers how functions are written, what "pass by value" really means for slices and maps, pointers, closures, and `defer`.

## 4.1 Functions

A function declaration consists of a name, a **signature** (parameter types and result types) and a body:

`func add(a int, b int) int { return a + b }`

**Parameters** are the variables in the signature; **arguments** are the values supplied in a call. Each call creates new parameter variables, initialised with copies of the arguments. Adjacent parameters of the same type can share it: `(a, b int)`. Parameter names are not part of the function's type, so `add` has type `func(int, int) int`.

Two features shape everyday Go code:

- **Multiple results.** `func divide(a, b float64) (float64, error)` returns two values. They are not a tuple object: there is no tuple type in Go, and the results must be assigned to separate variables or passed directly to a call that accepts them (`f(g())`). Go uses this for failure, by returning an `error` next to the result.
- **Variadic parameters.** In `func sum(nums ...int)`, the last parameter accepts zero or more arguments. The compiler collects them into a new slice, so inside the function `nums` has type `[]int`.

```go
package main

import (
	"errors"
	"fmt"
)

func add(a, b int) int { // parameters of the same type can share it
	return a + b
}

func divide(a, b float64) (float64, error) { // multiple results
	if b == 0 {
		return 0, errors.New("divide by zero")
	}
	return a / b, nil
}

func sum(nums ...int) int { // variadic: nums is a []int
	total := 0
	for _, n := range nums {
		total += n
	}
	return total
}

func main() {
	fmt.Println(add(2, 3))
	q, err := divide(1, 0)
	fmt.Println(q, err)
	fmt.Println(sum(), sum(1, 2, 3))
	xs := []int{4, 5}
	fmt.Println(sum(xs...)) // pass a slice to a variadic parameter
}
```

```output
5
0 divide by zero
0 6
9
```

`divide(1, 0)` returned two values: `0`, and an error whose text is "divide by zero". Nothing crashed. The caller decides what to do. In the last line, `xs...` spreads a slice out into separate inputs.

**The rules:**

- **Multiple results** are normal. The convention: the error is the **last** result, and when it is not `nil` the other results should be treated as invalid (zero values).
- **Variadic parameter** `...T` must be the last parameter. Inside the function it is a `[]T` (`nil` when called with no arguments). `f(slice...)` passes an existing slice **without copying**, so the function can modify the caller's elements (puzzle 3).
- **No overloading, no default arguments, no named arguments.** One name, one signature. The usual replacements: different function names (`NewServer`, `NewServerWithTLS`), an options struct (`NewServer(Config{Port: 8080})`), or the functional-options pattern (`NewServer(WithPort(8080), WithTimeout(5*time.Second))`, section 4.4).
- A function with results must end in a `return` (or a terminating statement such as `panic` or an infinite `for`). The compiler checks this.

### Named results

Results can be named in the signature: `func minMax(xs []int) (lo, hi int)`. **Named results** are ordinary local variables of the function, initialised to their zero values on entry. A `return` with values assigns them to the result variables and then leaves the function; a bare `return` leaves with whatever they currently hold:

```go
package main

import "fmt"

func minMax(xs []int) (lo, hi int) { // lo and hi start at their zero values
	if len(xs) == 0 {
		return // "naked" return: returns lo, hi
	}
	lo, hi = xs[0], xs[0]
	for _, x := range xs[1:] {
		lo = min(lo, x)
		hi = max(hi, x)
	}
	return lo, hi
}

func main() {
	fmt.Println(minMax([]int{4, 9, 1}))
	fmt.Println(minMax(nil))
}
```

```output
1 9
0 0
```

**When to use named results:**

- To **document** what several results of the same type mean (`(lo, hi int)` is clearer than `(int, int)`).
- When a **deferred function must change the result**, usually to wrap or set the returned error (section 4.5).

Avoid naked `return` in anything longer than a few lines: the reader has to scroll up to see what's returned. Named results also make shadowing easy (Chapter 2): an `err :=` inside a nested block creates a new `err` that hides the result.

`min` and `max` are built-in functions since Go 1.21, for any ordered type.

## 4.2 Pass by value, and pointers

**Pass by value** means that each parameter is a new variable initialised with a copy of the argument, so assigning to the parameter can't affect the caller's variable. **Pass by reference** (C++ `int&`) means that the parameter is another name for the caller's variable. Go has only the first.

To let a function modify a caller's variable, you pass a **pointer**: a value holding the memory address of a variable. The pointer itself is copied, but both copies hold the same address. `&acc` yields the address of `acc`, and `*Account` is the type "pointer to `Account`".

**Everything in Go is passed by value,** so what matters is what gets copied:

| Argument type | What is copied | Can the callee change the caller's data? |
|---|---|---|
| `int`, `bool`, struct, array | the whole value | No |
| `string` | a 2-word header (pointer to the bytes, length); the bytes are shared | No: strings are immutable (Chapter 6) |
| pointer `*T` | the address | Yes, through the pointer |
| slice | a 3-word header (pointer to array, length, capacity) | Yes, the **elements**; but not the caller's length, and `append` may not be visible (Chapter 5) |
| map, channel | a pointer to the runtime structure | Yes |
| function, interface | a small header | depends on what it points to |

```go
package main

import "fmt"

type Account struct {
	Name    string
	Balance int
}

func creditValue(a Account, amt int) { a.Balance += amt } // changes a copy

func creditPtr(a *Account, amt int) { a.Balance += amt } // changes the original

func zeroFirst(s []int) { s[0] = 0 }

func addKey(m map[string]int) { m["new"] = 1 }

func main() {
	acc := Account{"asha", 100}
	creditValue(acc, 50)
	fmt.Println(acc.Balance)
	creditPtr(&acc, 50)
	fmt.Println(acc.Balance)

	s := []int{9, 9}
	zeroFirst(s)
	m := map[string]int{}
	addKey(m)
	fmt.Println(s, m)
}
```

```output
100
150
[0 9] map[new:1]
```

`creditValue` added 50 to its own copy, so the balance stayed at 100. `creditPtr` was given the address with `&acc`, so it changed the real account. The slice and the map changed too, because copying them copies only a small header that still points to the same data.

### Pointers

For every type `T` there is a pointer type `*T`, whose values are addresses of variables of type `T`, or `nil`. The `*` symbol has two roles:

| Where | Meaning | Example |
|---|---|---|
| in a **type** | the type "pointer to `T`" | `var p *int` |
| before a pointer **expression** | the variable that the pointer refers to | `*p = 20` |

`*p` is a **pointer indirection**, or dereference. It denotes the variable itself, so it can be read or assigned.

`&x` requires an **addressable** operand: a variable, a pointer indirection, a slice element, a field of an addressable struct, or an element of an addressable array. Map elements, constants, function results and string bytes are not addressable. The one exception is a composite literal: `&Point{1, 2}` creates a new variable and returns its address. Addressability returns with map elements (Chapter 5) and pointer-receiver methods (Chapter 7).

The last line below dereferences a `nil` pointer, which panics:

```go
package main

import "fmt"

type Point struct{ X, Y int }

func main() {
	x := 10
	p := &x // & takes the address: p has type *int
	*p = 20 // * dereferences: writes through the pointer
	fmt.Println(x, *p, p != nil)

	pt := &Point{1, 2} // pointer to a struct literal
	pt.X = 5           // same as (*pt).X: automatic dereference
	fmt.Println(*pt)

	q := new(int) // pointer to a new zero int
	r := new(42)  // Go 1.26+: pointer to a new int holding 42
	fmt.Println(*q, *r)

	var np *Point
	fmt.Println(np == nil)
	fmt.Println(np.X) // nil pointer dereference: panic
}
```

```output
20 20 true
{5 2}
0 42
true
panic: runtime error: invalid memory address or nil pointer dereference
...
```

**The rules:**

- `&v` gives the address of `v`; `*p` gives the value at `p`. A pointer's zero value is `nil`.
- `p.Field` automatically dereferences a pointer to a struct. There's no `->` operator.
- **No pointer arithmetic** (except through the `unsafe` package). You can't do `p++` to walk memory.
- Dereferencing a `nil` pointer panics.
- `new(T)` returns a pointer to a new zero value of type `T`. Since Go 1.26, `new(expr)` also works and returns a pointer to a new variable initialised with that value. This is handy for optional fields: `Age: new(30)` instead of a helper function.
- It is **safe to return the address of a local variable**. Unlike C, the variable won't be destroyed: escape analysis moves it to the heap if it outlives the function (section 4.6).

**When to use a pointer:**

1. The function must **modify** the caller's value.
2. The value is **large** (a struct with many fields, an array) and you want to avoid copying it on every call. For small structs (a few words), copying is usually faster than a pointer, because a pointer can force a heap allocation and the GC has to track it.
3. You need **"no value"** to be different from the zero value: a `*int` that is `nil` means "not provided", while `0` means zero. Common in JSON/API structs (PATCH requests) and database nullable columns.
4. The type contains something that **must not be copied**, such as a `sync.Mutex` (Chapter 13).

Don't use pointers to slices or maps just to "pass by reference": they already share their data. A pointer to a slice is needed only when the function must change the caller's slice header (its length or backing array), and returning the new slice is usually clearer.

## 4.3 Functions as values

Functions are **first-class values**: a function has a type, and it can be assigned, passed, returned and stored. A function that takes or returns another function is a **higher-order function**. `apply` below fixes the iteration and leaves the operation to the caller.

- A **function type** is written as a signature without names: `func(string) string`. Two function types are identical if their parameter and result types match in order.
- A **function literal** (anonymous function) is an expression that produces a function value: `func(s string) string { return s + "!" }`.
- Adding `()` calls it: `func() { … }()`. `defer` and `go` require a **call**, not a function value, which is why `defer func() { … }()` ends in parentheses.

```go
package main

import (
	"fmt"
	"strings"
)

type transform func(string) string // a function type

func apply(words []string, f transform) []string {
	out := make([]string, 0, len(words)) // empty, with room for len(words) items (Ch 5)
	for _, w := range words {
		out = append(out, f(w))
	}
	return out
}

func main() {
	words := []string{"go", "java"}
	fmt.Println(apply(words, strings.ToUpper)) // pass a named function

	exclaim := func(s string) string { return s + "!" } // anonymous function
	fmt.Println(apply(words, exclaim))

	var f func()
	fmt.Println(f == nil)
}
```

```output
[GO JAVA]
[go! java!]
true
```

- A function's zero value is `nil`; calling a `nil` function panics.
- Functions can be compared only with `nil`, not with each other, so they can't be map keys.
- **Where you see this in backends:** HTTP handlers (`func(w http.ResponseWriter, r *http.Request)`), middleware (`func(http.Handler) http.Handler`, which wraps a handler with extra behaviour, Chapter 15), sort comparators (`slices.SortFunc(s, func(a, b T) int {…})`) and callbacks for retries.

## 4.4 Closures

A function literal may refer to variables declared in the function around it. These are its **free variables**. An ordinary local variable is unreachable once its function returns, but a captured one stays reachable through the function value, so it must survive.

A **closure** is a function value that refers to variables from the surrounding function. It captures the **variables themselves**, not copies of their values, and keeps them alive as long as the closure exists.

```go
package main

import "fmt"

func counter() func() int {
	count := 0 // lives on after counter() returns, because the closure uses it
	return func() int {
		count++
		return count
	}
}

func main() {
	next := counter()
	fmt.Println(next(), next(), next())
	other := counter() // a separate count variable
	fmt.Println(other())

	x := 1
	show := func() { fmt.Println("x =", x) }
	x = 99
	show() // sees the current x, not the value at creation
}
```

```output
1 2 3
1
x = 99
```

`counter()` returned a function and finished, but `count` stayed alive because that function uses it. Each call adds 1 to the same `count`. Calling `counter()` again makes a new `count`, so `other` starts from 1.

**When to use:**

- **Functions that remember state** between calls: counters, ID generators, rate-limiter state, memoised lookups.
- **Middleware and handlers** that need configuration: `func logging(logger *slog.Logger) func(http.Handler) http.Handler { … }`. The inner function uses `logger` from the outer one.
- **Short callbacks** that need local data: `slices.SortFunc(users, func(a, b User) int { return cmp.Compare(a.Age, b.Age) })`.

**Traps:**

- Because the variable is shared, a closure sees later changes, and changes made in the closure are visible outside.
- A closure started as a goroutine that writes a captured variable while another goroutine reads it is a **data race** (Chapter 13).
- Before Go 1.22, closures created in a loop all shared one loop variable (Chapter 3). With Go 1.22+ this is fixed for `for` loop variables, but not for other variables declared outside the loop.

### Functional options

Closures give Go its replacement for optional and named arguments. An **option** is a function that modifies a configuration. `WithPort(9000)` returns a closure that has captured `9000`; the constructor sets defaults, then applies each option in order:

```go
package main

import (
	"fmt"
	"time"
)

type Server struct {
	port    int
	timeout time.Duration
}

type Option func(*Server)

func WithPort(p int) Option { return func(s *Server) { s.port = p } }

func WithTimeout(d time.Duration) Option { return func(s *Server) { s.timeout = d } }

func NewServer(opts ...Option) *Server {
	s := &Server{port: 8080, timeout: 5 * time.Second} // defaults
	for _, opt := range opts {
		opt(s)
	}
	return s
}

func main() {
	a := NewServer()
	b := NewServer(WithPort(9000), WithTimeout(time.Second))
	fmt.Println(a.port, a.timeout)
	fmt.Println(b.port, b.timeout)
}
```

```output
8080 5s
9000 1s
```

New options can be added later without breaking callers. For two or three settings, or when all of them are usually set, a config struct is simpler.

## 4.5 `defer`

Resources such as files, locks and transactions must be released on **every** exit path of a function: each early `return`, the normal end, and a panic. Repeating the cleanup at each exit is error-prone. `defer` ties it to the function's exit instead (the role of `try/finally` or try-with-resources in Java).

`defer` schedules a function call to run **when the surrounding function returns**, whether it returns normally, through an early `return`, or by panicking.

```go
package main

import (
	"fmt"
	"os"
)

func readConfig(path string) error {
	f, err := os.Open(path)
	if err != nil {
		return err
	}
	defer f.Close() // runs on every return path below

	// ... read from f ...
	return nil
}

func main() {
	fmt.Println(readConfig("missing.yaml") != nil)

	for i := 1; i <= 3; i++ {
		defer fmt.Println("deferred", i) // runs in reverse order: LIFO
	}
	fmt.Println("main body done")
}
```

```output
true
main body done
deferred 3
deferred 2
deferred 1
```

"main body done" printed before the deferred lines, though it comes after them in the code. The deferred lines then ran in reverse, 3, 2, 1. The last thing you open is usually the first you should close.

**The rules:**

1. Deferred calls run in **last-in, first-out** order, like a stack.
2. **Arguments are evaluated immediately**, when the `defer` statement runs, not when the deferred call runs.
3. A deferred **closure** reads variables when it runs, so it sees their final values.
4. Deferred functions run **after** the `return` values are set, so a deferred closure can read and change **named** results.
5. They also run when the function panics, which is how `recover` works (Chapter 9).

```go
package main

import (
	"errors"
	"fmt"
)

func rules() {
	x := 1
	defer fmt.Println("arg evaluated at defer time:", x)
	defer func() { fmt.Println("closure sees final value:", x) }()
	x = 2
}

func save() (err error) {
	defer func() {
		if err != nil {
			err = fmt.Errorf("save failed: %w", err) // changes the returned error
		}
	}()
	return errors.New("disk full")
}

func main() {
	rules()
	fmt.Println(save())
}
```

```output
closure sees final value: 2
arg evaluated at defer time: 1
save failed: disk full
```

In `rules`, the first `defer` saved the value of `x` straight away (1). The second is a closure, so it looked at `x` only when it ran (2). In `save`, the deferred function changed `err` after the `return` had set it.

**When to use `defer`:**

- Closing files, network connections, HTTP response bodies (`defer resp.Body.Close()`), database rows (`defer rows.Close()`).
- Unlocking a mutex right after locking it: `mu.Lock(); defer mu.Unlock()`.
- Rolling back a transaction unless it was committed: `defer tx.Rollback()` (a rollback after a commit does nothing harmful).
- Cancelling contexts: `ctx, cancel := context.WithTimeout(…); defer cancel()` (Chapter 13).
- Timing a function: `defer func(start time.Time) { log(time.Since(start)) }(time.Now())`.
- Adding context to every error returned, as in `save` above.

**Traps:**

- **`defer` in a loop** waits until the *function* returns, not the iteration. Opening 10,000 files in a loop with `defer f.Close()` keeps all 10,000 open. Move the loop body into its own function, so each defer runs at the end of each call.
- **Defer only after checking the error.** `f, err := os.Open(p); defer f.Close()` before `if err != nil` calls `Close` on a nil file.
- **Ignored errors on close.** For files you **write**, `Close` can report that data wasn't saved. Don't silently drop it: use a named error result and set it in the deferred function if it's still `nil`.
- `defer` runs when the **function** returns, not when a block `{ }` ends.
- `os.Exit` does not run deferred calls. Neither does `log.Fatal`, which calls `os.Exit`.

The pattern for reporting a close error, using a named result `err`:

```go
defer func() {
	if cerr := f.Close(); err == nil { // don't hide an earlier error
		err = cerr
	}
}()
```

## 4.6 Under the hood

- **Stack frames and growable stacks.** Each call gets a frame on the goroutine's stack for its locals and arguments. Goroutine stacks start small (a few KB) and grow by copying to a bigger stack when needed, so deep recursion doesn't crash quickly the way it does with fixed thread stacks (Chapter 14).
- **Escape analysis** decides stack or heap per variable at compile time. Returning `&local`, storing a pointer in a global or a long-lived struct, or capturing a variable in a closure that outlives the function moves it to the heap. Stack allocation is almost free; heap allocation costs time and GC work. See it with `go build -gcflags=-m`.
- **Closures** are compiled to a pointer to a small object holding a code pointer and the captured variables. Semantically, capture is always by reference. As an optimisation, the compiler stores a **copy** when it can prove that nobody could tell: the variable is never reassigned after initialisation, its address is never taken, and it is at most 128 bytes. A variable that is modified is captured by address, and moves to the heap if the closure outlives the function.
- **Inlining:** the compiler copies small function bodies into their callers, removing the call overhead. This is why small helper functions and methods cost nothing in Go.
- **`defer` is cheap.** Since Go 1.14, most defers are "open-coded": the compiler inserts the deferred call directly at each exit, plus a bitmask recording which defers were reached, so the cost is close to a normal call. This applies only to functions with a few defers (at most 8, and at most 15 for defers × return statements), none of them in a loop. Otherwise each `defer` creates a record on a per-goroutine list, which is slower.

## Interview questions

<details>
<summary>Is Go pass-by-value or pass-by-reference?</summary>

Always pass by value: the function gets a copy of every argument. But some types are small headers that point to shared data (slices, maps, channels, pointers), so copying them still lets the callee modify the underlying data. A struct or array is copied completely.
</details>

<details>
<summary>If a function appends to a slice parameter, does the caller see it?</summary>

Not reliably. The callee gets a copy of the slice header. Appending changes the copy's length, never the caller's. If there was spare capacity, the new element is written into the shared array but the caller's length doesn't include it; if not, `append` allocates a new array the caller never sees. Return the new slice (`s = add(s, x)`), as `append` itself does.
</details>

<details>
<summary>Is it safe to return a pointer to a local variable?</summary>

Yes. Escape analysis sees that the variable outlives the function and allocates it on the heap; the garbage collector frees it later. This differs from C, where it would be a dangling pointer.
</details>

<details>
<summary>When should a function take a pointer instead of a value?</summary>

When it needs to modify the caller's value, when the value is large enough that copying matters, when `nil` must mean "absent", or when the type must not be copied (it contains a mutex). Small structs are often faster by value.
</details>

<details>
<summary>What is a closure? Give a real use.</summary>

A function value that captures variables from its enclosing scope by reference and keeps them alive. Uses: counters and generators, HTTP middleware that captures a logger or config, sort comparators using local data.
</details>

<details>
<summary>When are a deferred call's arguments evaluated? In what order do defers run?</summary>

Arguments are evaluated when the `defer` statement executes. The calls run when the function returns, in last-in-first-out order. A deferred closure, by contrast, reads variables at the time it runs.
</details>

<details>
<summary>Can a deferred function change a function's return value?</summary>

Yes, if the results are named. Deferred functions run after the return values are assigned, so a deferred closure can read and modify the named result, which is a common way to wrap returned errors.
</details>

<details>
<summary>What's wrong with <code>defer</code> inside a loop?</summary>

The deferred calls pile up and run only when the whole function returns, so resources (files, connections, locks) stay held for the entire loop. Wrap the loop body in a function, or close explicitly.
</details>

<details>
<summary>Why doesn't Go have function overloading or default parameters?</summary>

To keep calls simple and unambiguous: a function name maps to exactly one signature. Alternatives are distinct function names, an options/config struct, or the functional-options pattern.
</details>

## Predict the output

**Puzzle 1**

```go
package main

import "fmt"

func main() {
	for i := 0; i < 3; i++ {
		defer func() { fmt.Print(i, " ") }()
	}
	x := 10
	defer fmt.Print(x, " ")
	x = 20
}
```

<details>
<summary>Answer</summary>

```output
10 2 1 0
```

LIFO order: the last defer (`Print(x)`) runs first, and its argument `x` was evaluated as 10 when the defer statement ran. Then the three closures run in reverse. With Go 1.22+ each iteration has its own `i`, so they print 2, 1, 0 (before Go 1.22 this printed `3 3 3`).
</details>

**Puzzle 2**

```go
package main

import "fmt"

func f() (n int) {
	defer func() { n *= 2 }()
	n = 3
	return n + 1
}

func g() int {
	n := 3
	defer func() { n *= 2 }()
	return n + 1
}

func main() {
	fmt.Println(f(), g())
}
```

<details>
<summary>Answer</summary>

```output
8 4
```

In `f`, `return n + 1` first sets the named result `n` to 4, then the deferred closure doubles it to 8. In `g`, the result is unnamed: the value 4 is copied out on return, and doubling the local `n` afterwards changes nothing.
</details>

**Puzzle 3**

```go
package main

import "fmt"

func bump(nums ...int) {
	for i := range nums {
		nums[i]++
	}
}

func main() {
	s := []int{1, 2, 3}
	bump(s...)
	bump(s[0], s[1])
	fmt.Println(s)
}
```

<details>
<summary>Answer</summary>

```output
[2 3 4]
```

`bump(s...)` passes the slice itself, so the function changes the caller's elements. `bump(s[0], s[1])` builds a new slice from copies of the values, so the second call changes nothing the caller can see.
</details>

**Puzzle 4**

```go
package main

import "fmt"

type T struct{ v int }

func (t T) Show() { fmt.Print(t.v, " ") }

func main() {
	t := T{1}
	defer t.Show()
	p := &t
	defer p.Show()
	t.v = 2
}
```

<details>
<summary>Answer</summary>

```output
1 1
```

`Show` has a value receiver. In `defer t.Show()` and `defer p.Show()`, the receiver is an argument, so it is evaluated (and copied) when the `defer` runs. For `p.Show()`, Go dereferences `p` and copies `*p` right then. Both copies hold `v = 1`, so the later change to 2 is never seen. (With a pointer receiver, the second call would print 2.)
</details>
