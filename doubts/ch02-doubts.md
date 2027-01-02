# Doubts: Chapter 2, Declarations

Questions I had while reading [Chapter 2](../ch02-declarations.md).

- [What is the default type of an untyped constant?](#what-is-the-default-type-of-an-untyped-constant)
- [In `x := 10`, is `10` an untyped constant? What happens next?](#in-x--10-is-10-an-untyped-constant-what-happens-next)
- [In `var x = 10` the type is inferred, so how is `10` untyped?](#in-var-x--10-the-type-is-inferred-so-how-is-10-untyped)
- [With `const k = 69`, can `k` be used as different types?](#with-const-k--69-can-k-be-used-as-different-types)
- [What is `iota`, and what is the `String()` in this code?](#what-is-iota-and-what-is-the-string-in-this-code)
- [How do constants repeat the previous line, and does `iota` restart on each line?](#how-do-constants-repeat-the-previous-line-and-does-iota-restart-on-each-line)
- [Why is `iota` 1 for `KB` here?](#why-is-iota-1-for-kb-here)
- [Why does the first value print `unknown`?](#why-does-the-first-value-print-unknown)
- [How does `fmt.Println` know about my `String()` method?](#how-does-fmtprintln-know-about-my-string-method)
- [What does "`Status` has this method" mean?](#what-does-status-has-this-method-mean)
- [Why is a conversion needed in `c = Celsius(f)`?](#why-is-a-conversion-needed-in-c--celsiusf)
- [What are the limits of enums in Go?](#what-are-the-limits-of-enums-in-go)

## What is the default type of an untyped constant?

An **untyped constant** has a value but no fixed type until Go needs it.

```go
x := 10
```

The `10` is first an untyped integer constant. `:=` gives it a default type, so `x` becomes `int`.

```go
fmt.Printf("%T\n", x) // int
```

More examples:

```go
i := 10
f := 2.5
r := 'A'
c := 1 + 2i
s := "hello"
b := true
```

Their default types:

```go
fmt.Printf("%T\n", i) // int
fmt.Printf("%T\n", f) // float64
fmt.Printf("%T\n", r) // int32 (rune)
fmt.Printf("%T\n", c) // complex128
fmt.Printf("%T\n", s) // string
fmt.Printf("%T\n", b) // bool
```

If assigned to a typed variable, the constant can adopt that type:

```go
var f32 float32 = 2.5
var i8 int8 = 10
```

The constants `2.5` and `10` are compatible because their values fit.

Untyped constants are also useful in expressions:

```go
const pi = 3.14159
```

`pi` has no fixed type:

```go
var f32 float32 = pi
var f64 float64 = pi
```

The same constant can fit multiple floating-point types.

Run it locally:

```go
package main

import "fmt"

func main() {
    fmt.Printf("%T %v\n", 10, 10)
    fmt.Printf("%T %v\n", 2.5, 2.5)
    fmt.Printf("%T %v\n", 'A', 'A')
}
```

## In `x := 10`, is `10` an untyped constant? What happens next?

Yes. In:

```go
x := 10
```

`10` is initially an **untyped integer constant**.

`:=` gives it a default type, so `x` is:

```go
var x int = 10
```

After that, `x` is a typed variable and cannot later change type:

```go
x = 20        // okay
x = 2.5       // compile error: 2.5 cannot fit in int
```

**Untyped constants in expressions**

An untyped constant can adapt to a surrounding type:

```go
var f32 float32 = 10
var f64 float64 = 10
```

The literal `10` is not permanently `int` in these declarations.

This is especially useful with named or sized types:

```go
var a int8 = 12
var b int16 = 12
var c uint32 = 12
```

Here `12` can fit into each destination type.

Now compare with variables:

```go
var n int = 12
var a int8 = n
```

This does not compile. `n` already has type `int`, so Go requires an explicit conversion:

```go
var a int8 = int8(n)
```

**Why this matters**

```go
const pi = 3.14159
```

Since `pi` is untyped, it can be used flexibly:

```go
var f32 float32 = pi
var f64 float64 = pi
```

The following typed variable would not have the same flexibility:

```go
var pi float64 = 3.14159
var f32 float32 = pi // compile error; explicit conversion required
```

After `:=`, the original literal’s flexibility is gone because `x` has become a typed variable.

## In `var x = 10` the type is inferred, so how is `10` untyped?

`var x = 10` does infer a type.

The process is:

```text
literal 10 -> untyped integer constant
type inference -> x gets default type int
final result -> x is an int variable
```

So:

```go
var x = 10
```

is equivalent to:

```go
var x int = 10
```

Both are typed variables:

```go
fmt.Printf("%T\n", x) // int
```

`x` can be reassigned:

```go
x = 20    // okay
x = 2.5   // compile error
```

The only time `10` remains an untyped constant is when it has not been assigned to a variable, or when declared with `const`:

```go
const x = 10
```

Or with a variable of a specific type:

```go
var f float32 = 10
```

The `10` adopts `float32` when assigned.

**Comparison**

```go
var a = 10
```

- Inference uses `10`'s default type
- `a` becomes `int`

```go
var b int = 10
```

- The destination type is `int`
- `10` is converted to `int`

```go
var c float32 = 10
```

- The destination type is `float32`
- `10` becomes `float32`

```go
const d = 10
```

- `d` remains an untyped constant
- No default type is selected until usage or assignment

So untypedness belongs to the **constant/literal**, not to the variable receiving it. Once assigned with `var` or `:=`, the receiving variable has a fixed inferred type.

## With `const k = 69`, can `k` be used as different types?

Yes, that summary is mostly correct.

```go
const k = 69
```

Here:

- `k` is an untyped integer constant.
- It retains its flexibility.
- It does not have a permanent type, even though `69` would default to `int` if context requires one.

You can assign it to several types:

```go
var a int = k
var b int8 = k
var c int64 = k
var d float64 = k
```

But its value must fit in the destination type:

```go
var small int8 = k // okay
var tooSmall int8 = 200 // compile-time overflow
```

Compare:

```go
var n = 69
var b int8 = n
```

This does not compile because `n` is a typed `int` variable. Explicit conversion is needed:

```go
var b int8 = int8(n)
```

Now compare use in expressions:

```go
const k = 69
var f float64 = k + 0.5
```

The untyped constant can participate in a floating-point expression, whose result adopts `float64`.

If you declare:

```go
const k int = 69
```

then `k` is **typed** and has fixed type `int`. It loses the flexibility.

## What is `iota`, and what is the `String()` in this code?

**`iota`**

`iota` is a Go constant generator used in `const` blocks.

```go
type Status int

const (
	StatusUnknown Status = iota // 0
	StatusPending               // 1
	StatusPaid                  // 2
	StatusFailed                // 3
)
```

It starts at `0` for the first line and increases by `1` for each subsequent line.

This is similar to:

```go
const (
	StatusUnknown Status = 0
	StatusPending Status = 1
	StatusPaid Status = 2
	StatusFailed Status = 3
)
```

Go automatically repeats the previous line's type and expression, so `StatusPending` receives `Status = iota` conceptually.

A more advanced example:

```go
const (
	_  = iota             // 0: blank identifier skips it
	KB = 1 << (10 * iota) // 1024
	MB                    // 1048576
	GB                    // 1073741824
)
```

**`String()` in this code**

```go
func (s Status) String() string {
	switch s {
	case StatusPending:
		return "pending"
	case StatusPaid:
		return "paid"
	case StatusFailed:
		return "failed"
	}
	return "unknown"
}
```

This is a valid **method**:

- `func` declares a function or method.
- `(s Status)` attaches the method to the `Status` type.
- `String` is the method name.
- `string` is the return type.
- `() string` means it accepts no arguments and returns a string.

So this:

```go
fmt.Println(StatusPaid)
```

prints `paid`, instead of `2`, because Go detects that `StatusPaid` implements `fmt.Stringer` through this method.

**`string(...)` is different**

Lowercase `string(...)` is a type conversion:

```go
string(65) // "A"
```

It converts an integer to a Unicode character. If you want a number converted to text, use:

```go
strconv.Itoa(65) // "65"
```

Uppercase `String()` is a method name; lowercase `string()` is a built-in conversion syntax.

## How do constants repeat the previous line, and does `iota` restart on each line?

**What does “repeat the previous line” mean?**

Inside a `const` block, a constant line with no `=` repeats the entire previous declaration:

```go
const (
	KB = 1 << (10 * iota)
	MB
	GB
)
```

It means:

```go
const (
	KB = 1 << (10 * iota) // iota is 1
	MB = 1 << (10 * iota) // iota is 2
	GB = 1 << (10 * iota) // iota is 3
)
```

This applies to both the **type** and the **expression**.

```go
const (
	StatusUnknown Status = iota
	StatusPending
	StatusPaid
)
```

Is equivalent to:

```go
const (
	StatusUnknown Status = iota
	StatusPending Status = iota
	StatusPaid Status = iota
)
```

**Does `iota` restart every line?**

No.

`iota` starts at `0` at the beginning of the `const` block and increases once per line:

```go
const (
	_  = iota             // iota = 0
	KB = 1 << (10 * iota) // iota = 1
	MB                    // iota = 2
	GB                    // iota = 3
)
```

It is not called or restarted. It automatically represents the current line index.

The values are:

```text
_  = iota             -> iota 0
KB = 1 << (10 * 1)    -> 1024
MB = 1 << (10 * 2)    -> 1048576
GB = 1 << (10 * 3)    -> 1073741824
```

The `_` line is a blank identifier:

```go
_ = iota
```

Go discards that constant. It is only used to skip the `iota` value `0`.

`iota` resets to `0` only for a new `const` block:

```go
const (
	A = iota // 0
	B        // 1
)

const (
	C = iota // 0
	D        // 1
)
```

## Why is `iota` 1 for `KB` here?

Because the original block contains an `_` declaration before `KB`.

```go
const (
	_  = iota             // iota = 0
	KB = 1 << (10 * iota) // iota = 1
	MB                    // iota = 2
	GB                    // iota = 3
)
```

`iota` represents the **position of the constant line**, starting with `0`. The `_` line is still a real constant line, so it makes `KB` the second line.

However, if `_` is removed:

```go
const (
	KB = 1 << (10 * iota) // iota = 0
	MB                    // iota = 1
	GB                    // iota = 2
)
```

Then `KB` becomes `1 << 0`, which equals `1`, not `1024`.

The `_` line does not produce a usable constant or skip a numeric value in the usual sense. It merely ensures `iota` reaches `1` before `KB`:

```text
Line 1: iota = 0
Line 2: iota = 1
Line 3: iota = 2
Line 4: iota = 3
```

The shorthand `MB` and `GB` repeat the previous expression, while `iota` continues advancing:

```go
MB = 1 << (10 * iota) // iota = 2
GB = 1 << (10 * iota) // iota = 3
```

## Why does the first value print `unknown`?

```go
var s Status
fmt.Println(s, StatusPaid, int(StatusFailed))
```

```go
var s Status
```

This declares `s` without assigning a value. Every Go type has a **zero value**.

Because `Status` is defined as:

```go
type Status int
```

its zero value is integer `0`:

```go
s == StatusUnknown // because StatusUnknown = iota starts at 0
```

Then `fmt.Println(s, ...)` sees that `s` has a `String()` method:

```go
func (s Status) String() string {
	switch s {
	case StatusPending:
		return "pending"
	case StatusPaid:
		return "paid"
	case StatusFailed:
		return "failed"
	}
	return "unknown"
}
```

Since `s` equals `StatusUnknown`, none of the cases match, so `String()` returns `"unknown"`.

`fmt.Println` prints the string representation instead of `0` because Go's `fmt` package recognizes `String()`-style methods.

The complete print is:

```go
fmt.Println(s, StatusPaid, int(StatusFailed))
```

- `s` → `"unknown"` from `String()`
- `StatusPaid` → `"paid"` from `String()`
- `int(StatusFailed)` → `3`, because converting to `int` removes the custom `String()` behavior

Output:

```text
unknown paid 3
```

## How does `fmt.Println` know about my `String()` method?

That behavior comes from the `fmt` package—not from Go calling every method automatically.

Because `Status` has this method:

```go
func (s Status) String() string {
	// ...
}
```

`fmt.Println` recognizes the exact method shape `String() string` and uses its result when printing a `Status` value. So this:

```go
fmt.Println(s)
```

is roughly like writing:

```go
fmt.Println(s.String())
```

Since `s` is the zero value (`0`, or `StatusUnknown`), `s.String()` returns `"unknown"`.

If you remove the `String()` method, `fmt.Println(s)` prints `0` instead. Go calls this a *Stringer* convention: a type with a `String() string` method can provide its own printable text.

## What does "`Status` has this method" mean?

By “`Status` has this method,” I mean this declaration attaches `String` to the `Status` type:

```go
func (s Status) String() string {
	return "unknown"
}
```

The `(s Status)` part is the **receiver**. It says: “This is a method you can call on a `Status` value.” Here, `s` is the value the method is working with.

So you can write:

```go
var status Status
text := status.String()
```

That calls the method, with `status` as `s`.

`fmt.Println(status)` recognizes that `Status` has a `String() string` method and uses the returned text. If `String` were declared without the receiver—`func String(s Status) string`—it would just be a regular function, not a method on `Status`.

## Why is a conversion needed in `c = Celsius(f)`?

If the types are defined like this:

```go
type Celsius float64
type Fahrenheit float64

var f Fahrenheit = 68
var c Celsius
```

then `c` and `f` are **different Go types**, even though both are based on `float64`. Go doesn’t automatically assign one named type to another, so this won’t compile:

```go
c = f // type mismatch
```

You must explicitly convert it:

```go
c = Celsius(f)
```

That tells Go: “Use this numeric value as a `Celsius` value.” **It only changes the Go type; it doesn’t convert Fahrenheit units to Celsius.** For the actual temperature conversion, use the formula:

```go
c = Celsius((float64(f) - 32) * 5 / 9)
```

## What are the limits of enums in Go?

Those are **limitations**—things Go enums don’t enforce for you. Suppose we have:

```go
type Status int

const (
	StatusUnknown Status = iota // 0
	StatusPending               // 1
	StatusPaid                  // 2
)
```

**1. “The set isn’t closed”**

Go doesn’t restrict a `Status` value to only those three constants. You can convert another integer to `Status`:

```go
s := Status(99) // allowed, even though no Status99 constant was declared
```

So the constants provide named values, but Go doesn’t guarantee that every `Status` is one of them.

**2. “No built-in exhaustiveness check in `switch`”**

A `switch` doesn’t have to handle every declared status:

```go
switch s {
case StatusPending:
	fmt.Println("pending")
case StatusPaid:
	fmt.Println("paid")
// StatusUnknown isn't handled, but Go still compiles this
}
```

The compiler won’t warn that a case is missing. You can add a `default` case to handle anything left out, including unexpected values.

**3. “Numbers change if you reorder constants”**

`iota` assigns numbers based on position:

```go
const (
	StatusUnknown Status = iota // 0
	StatusPending               // 1
	StatusPaid                  // 2
)
```

If you insert a constant before `StatusPaid`, its number changes:

```go
const (
	StatusUnknown Status = iota // 0
	StatusPending               // 1
	StatusCancelled             // 2
	StatusPaid                  // 3
)
```

That can cause trouble if you save those numbers somewhere permanent—like a database or file—because the same number could mean something different after the code changes. For persistent data, use stable string names (such as `"paid"`) or assign explicit numeric values and keep them stable.
