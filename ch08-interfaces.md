# Chapter 8: Interfaces

An interface is a set of method signatures. Any type with those methods satisfies the interface automatically: there's no `implements` keyword. Interfaces are how Go does polymorphism, dependency injection and testing with fakes. This chapter covers how to use them, how interface values work (including the famous nil trap), and how to design them well.

**Polymorphism** is the ability of one piece of code to operate on values of different types. Go has two forms: interfaces, where the method is chosen at **run time** from the value's dynamic type, and generics, where the type is a parameter resolved at **compile time** (Chapter 10). **Dependency injection** means passing a component its dependencies instead of letting it create them; with an interface as the parameter type, a test can pass a **fake**, a simple working substitute.

## 8.1 Defining and satisfying an interface

An **interface type** specifies a set of methods, and defines a **type set**: all types that have those methods. A variable of interface type can hold a value of any type in the set.

A type **implements** (or satisfies) an interface if its method set contains every method of the interface with an identical signature. This is **structural typing**: only the methods matter, not a declared relationship. Java uses **nominal typing**, where a class must name the interface with `implements`.

- **Declaration:** `type Notifier interface { Notify(to, msg string) error }` lists signatures without bodies.
- **Implementation:** any type with a method `Notify(string, string) error` implements it. Parameter names don't matter; parameter and result types must match exactly.
- **Use:** code written against `Notifier` can call only `Notify`, whatever other methods the stored value has.

Below, two different types both have `Notify`, so one function can use both:

```go
package main

import "fmt"

type Notifier interface {
	Notify(to, msg string) error
}

type EmailNotifier struct{ from string }

func (e EmailNotifier) Notify(to, msg string) error {
	fmt.Printf("email %s -> %s: %s\n", e.from, to, msg)
	return nil
}

type SMSNotifier struct{}

func (SMSNotifier) Notify(to, msg string) error {
	fmt.Printf("sms -> %s: %s\n", to, msg)
	return nil
}

func alertAll(ns []Notifier, msg string) {
	for _, n := range ns {
		n.Notify("oncall", msg) // calls the right method for each concrete type
	}
}

func main() {
	alertAll([]Notifier{EmailNotifier{"ops@x.com"}, SMSNotifier{}}, "disk 90%")
}
```

```output
email ops@x.com -> oncall: disk 90%
sms -> oncall: disk 90%
```

(A call used as a statement may drop its results, as `n.Notify` does here. Real code should handle that error, Chapter 9.)

`alertAll` never mentions email or SMS. You could add a `WhatsAppNotifier` tomorrow without changing it.

**The rules:**

- A type satisfies an interface if it has **all** the interface's methods with the exact signatures. This is checked by the compiler, but it's **implicit**: `EmailNotifier` never mentions `Notifier`.
- Because satisfaction is implicit, a type from another package (or the standard library) can satisfy **your** interface without being changed. This is the main design difference from Java, and it's what makes small interfaces so useful.
- An interface type can hold a value of any type that satisfies it. Calling a method on the interface calls the concrete type's method (**dynamic dispatch**).
- Interfaces can **embed** other interfaces: `type ReadWriter interface { Reader; Writer }`.

## 8.2 Interface values: a (type, value) pair

An interface variable has two types. Its **static type** is the interface type in its declaration, and it never changes. Its **dynamic type** is the concrete type of the value currently stored, and it changes with each assignment.

At run time the variable is a pair: the **dynamic type** and the **dynamic value** (usually a pointer to a copy of the value). A dynamic type is always concrete. Assigning one interface value to another copies the pair; interfaces never nest.

```go
package main

import "fmt"

type Shape interface{ Area() float64 }

type Square struct{ side float64 }

func (s Square) Area() float64 { return s.side * s.side }

func main() {
	var s Shape // nil interface: no type, no value
	fmt.Println(s == nil)
	fmt.Printf("%T %v\n", s, s)

	s = Square{3}
	fmt.Printf("%T %v %.0f\n", s, s, s.Area())
}
```

```output
true
<nil> <nil>
main.Square {3} 9
```

An interface value is `nil` **only if both parts are empty**. Calling a method on a nil interface panics (there's no type to dispatch to).

### The nil-pointer-in-an-interface trap

This is the most famous Go gotcha, and it usually appears with errors:

```go
package main

import "fmt"

type ValidationError struct{ Field string }

func (e *ValidationError) Error() string { return "invalid " + e.Field }

func validate(name string) error {
	var err *ValidationError // nil pointer
	if name == "" {
		err = &ValidationError{"name"}
	}
	return err // BUG: returns a non-nil interface holding a nil pointer
}

func main() {
	err := validate("asha")
	fmt.Println(err == nil)
	fmt.Printf("%T %v\n", err, err == (*ValidationError)(nil)) // compares with nil converted to *ValidationError
}
```

```output
false
*main.ValidationError true
```

The assignment to the `error` result converts a `*ValidationError` into an interface value, and that conversion always records the type, even when the pointer is nil.

`validate` returns an `error` interface whose type part is `*ValidationError` and whose value part is a nil pointer. The type part isn't empty, so `err != nil`, and the caller treats a successful call as a failure.

**The fix:** never return a typed nil pointer through an interface. Return the literal `nil`:

```go
func validate(name string) error {
	if name == "" {
		return &ValidationError{"name"}
	}
	return nil
}
```

The same trap appears whenever you assign a nil pointer, nil slice or nil map to an interface variable, then compare the interface with `nil`.

## 8.3 Type assertions and type switches

The static type of an interface variable permits only the interface's methods. Two constructs recover the dynamic type:

- A **type assertion** `v.(T)` checks at run time that the dynamic type of `v` is `T` (or implements `T`, if `T` is an interface) and yields a value of type `T`. If the check fails, it panics; the form `x, ok := v.(T)` sets `ok` to `false` and `x` to the zero value of `T` instead.
- A **type switch** `switch x := v.(type)` performs a series of such checks and runs the first case that matches.

An assertion is not a conversion. It never changes the value, only the static type through which you see it, and it applies only to interface values.

In the program, `any` is a type that can hold a value of any type (section 8.5):

```go
package main

import (
	"fmt"
	"strconv"
)

func describe(v any) string {
	switch x := v.(type) { // x has the case's type inside each case
	case nil:
		return "nil"
	case int, int64: // several types: x stays 'any' here
		return fmt.Sprintf("integer %v", x)
	case string:
		return "string of length " + strconv.Itoa(len(x))
	case fmt.Stringer: // interface case: any type with String()
		return "stringer " + x.String()
	case error:
		return "error " + x.Error()
	default:
		return fmt.Sprintf("other %T", x)
	}
}

func main() {
	var v any = "hello"
	s := v.(string)  // assertion: panics if v isn't a string
	n, ok := v.(int) // comma-ok: never panics
	fmt.Println(s, n, ok)

	fmt.Println(describe(nil), "|", describe(42), "|", describe("go"), "|", describe(3.5))
}
```

```output
hello 0 false
nil | integer 42 | string of length 2 | other float64
```

**The rules:**

- `v.(T)` checks the dynamic type. If `T` is a concrete type, it must be **exactly** that type. If `T` is an interface, the dynamic type must **satisfy** `T`.
- The single-result form panics on failure: `interface conversion: interface {} is string, not int`. The **comma-ok** form returns the zero value and `false` instead. Use comma-ok unless a failure really is a bug.
- A **type switch** `switch x := v.(type)` picks the **first** matching case, top to bottom. Inside a case with one type, `x` has that type; with several types or in `default`, `x` keeps the interface type.
- `case nil` matches a nil interface.

**When to use:** to handle a few known types differently (JSON values decoded into `any`), to check for optional behaviour ("does this writer also have `Flush`?": `if f, ok := w.(interface{ Flush() error }); ok`, with the interface type written in place), and to inspect error types (though `errors.As` is preferred for errors, Chapter 9). If you find yourself writing big type switches over your own types, a method on an interface is usually the better design.

## 8.4 Method sets and interfaces

Recall from Chapter 7: the method set of `T` contains only value-receiver methods; `*T` has both. Only `*T` satisfies an interface that needs a pointer-receiver method:

```go
package main

type Incrementer interface{ Inc() }

type Counter struct{ n int }

func (c *Counter) Inc() { c.n++ }

func main() {
	var i Incrementer = Counter{}
	_ = i
}
```

```output
compile error
Counter does not implement Incrementer (method Inc has pointer receiver)
```

Use `&Counter{}` instead. The reason: an interface holding a `Counter` holds a **copy**, and a pointer method called on that copy would change something nobody can see. Go forbids it rather than silently losing the change.

(`_ = i` is there only because an unused variable would be a compile error of its own.)

### Compile-time interface check

Implementation is checked only where a concrete value is converted to the interface type: an assignment, an argument or a return. If a package has no such place, a wrong signature surfaces only in some other package. This declaration forces the check. It assigns a nil `*EmailNotifier`, converted from `nil`, to a blank variable of type `Notifier`:

```go
var _ Notifier = (*EmailNotifier)(nil)
var _ http.Handler = (*Server)(nil)
```

This line costs nothing at run time. It fails to compile if the type stops satisfying the interface (a method renamed, a signature changed). Put it next to types that **must** implement an interface, especially when nothing else in the package assigns them to it.

## 8.5 The empty interface: `any`

An interface with no methods has a type set containing every type, because every type trivially has all zero of its methods.

`any` is a predeclared alias for `interface{}` (Go 1.18+). A variable of type `any` can hold any value, but offers no methods: before doing anything type-specific, you need an assertion or a type switch. It isn't a dynamically typed variable: the static type is still `any`.

```go
package main

import "fmt"

func main() {
	values := []any{1, "two", 3.0, []int{4}, nil}
	for _, v := range values {
		fmt.Printf("%T ", v)
	}
	fmt.Println()
}
```

```output
int string float64 []int <nil> 
```

**When to use `any`:** when values truly can be anything: `fmt.Println`, JSON of unknown shape (`map[string]any`), loggers, generic containers written before generics existed. **When not to:** to avoid writing types. `any` throws away compile-time checks, and you pay for it later with type assertions and run-time panics. Since Go 1.18, use **generics** (Chapter 10) for "works for many types" code.

## 8.6 Standard library interfaces you must know

The standard library is written against a few one-method interfaces. A type that implements one of them works with every function that accepts it. The most important three:

- **`fmt.Stringer`**, `String() string`: used by `Println` and the verbs `%v` and `%s` to format the value.
- **`io.Reader`**, `Read(p []byte) (n int, err error)`: a source of bytes. The **caller** supplies the buffer `p`; `Read` fills up to `len(p)` bytes and reports how many. Reusing one buffer is what lets streams of any size be processed in constant memory.
- **`io.Writer`**, `Write(p []byte) (n int, err error)`: a destination for bytes. It must return a non-nil error if it writes fewer than `len(p)` bytes, and must not keep or modify `p`.

`countingWriter` below is a **decorator**: it implements `io.Writer` by wrapping another `io.Writer` and adding behaviour. `io.Copy(dst, src)` reads from `src` and writes to `dst` until `io.EOF`:

```go
package main

import (
	"fmt"
	"io"
	"os"
	"strings"
)

type Temp float64

func (t Temp) String() string { return fmt.Sprintf("%.1f°C", float64(t)) } // fmt.Stringer

type countingWriter struct {
	w     io.Writer
	bytes int
}

func (c *countingWriter) Write(p []byte) (int, error) { // io.Writer
	n, err := c.w.Write(p)
	c.bytes += n
	return n, err
}

func main() {
	fmt.Println(Temp(36.6))

	cw := &countingWriter{w: os.Stdout}
	src := strings.NewReader("streamed through io.Copy\n") // io.Reader
	io.Copy(cw, src)                                       // works with ANY Reader and Writer
	fmt.Println(cw.bytes)
}
```

```output
36.6°C
streamed through io.Copy
25
```

| Interface | Methods | Implemented by |
|---|---|---|
| `error` | `Error() string` | every error type (Chapter 9) |
| `fmt.Stringer` | `String() string` | anything that prints itself |
| `io.Reader` | `Read(p []byte) (n int, err error)` | files, network connections, HTTP request/response bodies, `strings.Reader`, `bytes.Buffer`, gzip readers |
| `io.Writer` | `Write(p []byte) (n int, err error)` | files, connections, `http.ResponseWriter`, `bytes.Buffer`, hash functions |
| `io.Closer` | `Close() error` | files, connections, response bodies |
| `http.Handler` | `ServeHTTP(w http.ResponseWriter, r *http.Request)` | every HTTP handler and router |
| `context.Context` | `Deadline`, `Done`, `Err`, `Value` | cancellation and deadlines (Chapter 13) |

`io.Reader` and `io.Writer` are the reason Go I/O composes so well: you can stream a file through gzip into an HTTP response without loading it into memory, because each piece only needs the other to be a `Reader` or `Writer`. The `Read` contract is worth knowing for interviews: it may return fewer bytes than asked, it returns `io.EOF` at the end, and it can return `n > 0` **together with** an error, so process the `n` bytes before handling the error.

## 8.7 Designing with interfaces

**1. Keep interfaces small.** One to three methods is typical (`io.Reader` has one). Small interfaces are easy to satisfy, easy to fake in tests, and combine through embedding. "The bigger the interface, the weaker the abstraction" is a Go proverb.

**2. Define interfaces where they're used (consumer side).** The package that **needs** the behaviour declares the interface, listing only the methods it calls. The package that **provides** the implementation just exports a concrete type:

```go
// package orders (the consumer)
type PaymentGateway interface {
	Charge(ctx context.Context, orderID string, paise int64) error
}

type Service struct {
	payments PaymentGateway // real Razorpay client in production, a fake in tests
}
```

This is the opposite of Java, where the provider usually ships the interface. Because satisfaction is implicit, the concrete type (from any package) fits without importing the consumer.

**3. Accept interfaces, return concrete types.** Functions should take the smallest interface they need (`io.Reader`, not `*os.File`) so callers can pass anything. They should return concrete types (`*Client`, not `ClientInterface`) so callers get all methods and fields, and so adding a method later doesn't break anyone.

**4. Don't create interfaces in advance.** No `UserServiceInterface` next to every struct "just in case". Create an interface when there's a real second implementation or a test that needs a fake. Unneeded interfaces add indirection, hide what code actually runs, and cost a little performance.

**5. Interfaces make testing easy.** A service that depends on a small `UserStore` interface can be tested with an in-memory fake, without a database:

```go
type UserStore interface {
	GetUser(ctx context.Context, id int64) (User, error)
}

type fakeStore struct{ users map[int64]User }

func (f fakeStore) GetUser(_ context.Context, id int64) (User, error) {
	u, ok := f.users[id]
	if !ok {
		return User{}, ErrNotFound
	}
	return u, nil
}
```

## 8.8 Comparing interface values

Two interface values are equal if they have **the same dynamic type and equal dynamic values** (or are both nil). If the dynamic type isn't comparable, `==` **panics at run time**:

```go
package main

import "fmt"

func main() {
	var a, b any = 1, 1
	var c any = int64(1)
	fmt.Println(a == b, a == c) // same value, but int vs int64

	var x, y any = []int{1}, []int{1}
	fmt.Println(x == y)
}
```

```output
true false
panic: runtime error: comparing uncomparable type []int
...
```

The same panic happens when an interface holding a slice or map is used as a map key.

## 8.9 Under the hood

![An interface value is two words: an itab pointer and a data pointer. The itab holds the interface type, the concrete type and the method pointers. An empty interface holds a type pointer instead.](diagrams/interface-layout.svg)

- An interface value is **two words**. For `any` (eface), it's a pointer to the type descriptor plus a data pointer. For an interface with methods (iface), the first word points to an **itab**: the pair (interface type, concrete type) plus a table of function pointers for the interface's methods.
- **Method calls through an interface** load the function pointer from the itab and call it indirectly. That's a few nanoseconds, but it usually prevents **inlining**. The compiler can sometimes "devirtualise" calls when it knows the concrete type, and profile-guided optimisation (PGO, Chapter 14) does this for hot call sites.
- **Most itabs are built at compile time:** when the compiler sees a concrete type converted to an interface, it emits the itab into the binary. Only dynamic cases, such as asserting from one interface type to another, need an itab computed at run time, and the runtime caches it in a global table. Type assertions to concrete types are a pointer comparison; assertions to interface types check the method set (cached).
- **Storing a value in an interface often allocates.** The data word must be a pointer, so a struct or a large value is copied to the heap ("boxing"). Pointers, and small values like single-byte values and zero-size types, avoid it. This is one reason `fmt.Println(x)` and `[]any` cause allocations, and why generics can be faster for hot code.
- **The nil trap explained:** `var p *T = nil; var i I = p` sets the type word to `*T` and the data word to nil. `i == nil` checks that **both** words are zero, so it's false.

> **Coming from Java:** Java interfaces are explicit (`implements`), and every object carries its class pointer, so converting an object to an interface needs no boxing (primitives such as `int` are still boxed). Go's implicit interfaces decouple packages more, and dispatch only exists when you actually use an interface; calls on concrete types are always static.

## Interview questions

<details>
<summary>How does a type implement an interface in Go?</summary>

Implicitly, by having all the interface's methods with matching signatures. There's no `implements` keyword. This lets types from other packages satisfy interfaces they've never heard of, and lets consumers define the interfaces they need.
</details>

<details>
<summary>Explain why an <code>error</code> holding a nil pointer is not equal to <code>nil</code>.</summary>

An interface value is a (type, value) pair, and it equals `nil` only when both are empty. Returning a nil `*MyError` as `error` sets the type to `*MyError` with a nil value, so the interface isn't nil. Always return a literal `nil` for "no error".
</details>

<details>
<summary>What's the difference between a type assertion and a type switch?</summary>

A type assertion `v.(T)` checks one type and either panics or (comma-ok form) returns `ok == false` on mismatch. A type switch tests several types in order and runs the first matching case, giving a variable of that type in single-type cases.
</details>

<details>
<summary>Why doesn't <code>Counter</code> implement an interface when its method has a pointer receiver?</summary>

The method set of `Counter` contains only value-receiver methods. An interface holding a `Counter` holds a copy, and calling a pointer method on that copy would modify something invisible, so Go doesn't allow it. `*Counter` implements the interface.
</details>

<details>
<summary>What does "accept interfaces, return structs" mean?</summary>

Function parameters should be the smallest interface that provides what the function needs, so callers can pass any implementation. Return values should be concrete types, so callers get the full API and the package can add methods without breaking anyone.
</details>

<details>
<summary>Where should interfaces be defined: by the implementer or the consumer?</summary>

Usually by the consumer, listing only the methods it uses. Implicit satisfaction means the implementing package doesn't need to know about the interface. Exceptions are widely shared abstractions like `io.Reader`.
</details>

<details>
<summary>What is the empty interface, and when should you use it?</summary>

`interface{}` / `any`: an interface with no methods that every type satisfies. Use it when the type is genuinely unknown (printing, decoding arbitrary JSON). Otherwise prefer concrete types or generics, which keep compile-time type checking.
</details>

<details>
<summary>How are interfaces represented in memory? What does a method call through an interface cost?</summary>

Two words: an itab pointer (for non-empty interfaces; it contains the concrete type and method pointers) or a type pointer (for `any`), plus a data pointer. A method call loads the function pointer from the itab and calls it indirectly: a few nanoseconds, but usually not inlinable. Putting non-pointer values into interfaces may cause a heap allocation.
</details>

<details>
<summary>How do you make sure at compile time that a type implements an interface?</summary>

`var _ InterfaceName = (*Type)(nil)` at package level. It compiles to nothing but fails the build if the type stops satisfying the interface.
</details>

<details>
<summary>Can comparing two interface values panic?</summary>

Yes. If both have the same dynamic type and that type isn't comparable (slice, map, function), `==` panics at run time. The same applies when using such interfaces as map keys.
</details>

## Predict the output

**Puzzle 1**

```go
package main

import "fmt"

type Speaker interface{ Speak() string }

type Cat struct{}

func (c *Cat) Speak() string {
	if c == nil {
		return "nil cat"
	}
	return "meow"
}

func main() {
	var c *Cat
	var s Speaker = c
	fmt.Println(s == nil, s.Speak())
	var t Speaker
	fmt.Println(t == nil)
}
```

<details>
<summary>Answer</summary>

```output
false nil cat
true
```

`s` holds type `*Cat` with a nil value, so it isn't nil, and calling `Speak` works: the method gets a nil receiver and handles it. Methods with pointer receivers can be called on nil pointers. `t` has no type at all, so it is nil (calling `t.Speak()` would panic).
</details>

**Puzzle 2**

```go
package main

import (
	"errors"
	"fmt"
)

func classify(v any) string {
	switch v.(type) {
	case error:
		return "error"
	case fmt.Stringer:
		return "stringer"
	case any:
		return "anything"
	}
	return "unreachable"
}

type both struct{}

func (both) Error() string  { return "e" }
func (both) String() string { return "s" }

func main() {
	fmt.Println(classify(both{}), classify(errors.New("x")), classify(1), classify(nil))
}
```

<details>
<summary>Answer</summary>

```output
error error anything unreachable
```

A type switch takes the first matching case, so `both{}` (which satisfies both interfaces) matches `error`. `1` falls through to `any`. A nil interface matches no case except `case nil` or `default`, and `case any` doesn't match `nil`, so it returns `"unreachable"`.
</details>

**Puzzle 3**

```go
package main

import "fmt"

type Celsius float64

func (c Celsius) String() string { return fmt.Sprintf("%.0fC", float64(c)) }

type Kelvin float64

func main() {
	c := Celsius(30)
	k := Kelvin(300)
	fmt.Println(c, k)
	fmt.Printf("%v %.1f %d\n", c, c, 7)
	var s fmt.Stringer = c
	_, isK := s.(interface{ Kelvin() })
	fmt.Println(s, isK)
}
```

<details>
<summary>Answer</summary>

```output
30C 300
30C 30.0 7
30C false
```

`fmt` uses `String()` for `%v` and `Println`, but a numeric verb like `%.1f` formats the underlying number. `Kelvin` has no `String` method, so it prints as a plain float. The assertion checks for a `Kelvin()` method, which `Celsius` doesn't have.
</details>
