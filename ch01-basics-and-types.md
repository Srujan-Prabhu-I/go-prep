# Chapter 1: Basics and Types

Go is a small, compiled, statically typed language with garbage collection and concurrency built in. This chapter covers a program's shape, the basic types, conversions, arithmetic rules and printing. Every program in this book was run on Go 1.27.4.

What those terms mean precisely:

- **Compiled:** the compiler (`go build`) translates the source ahead of time into machine code for one operating system and CPU architecture. Errors it finds are **compile errors**: no executable is produced. Errors that only appear while the program runs are **run-time errors**.
- **Statically typed:** every variable and expression has a type that is fixed at compile time, and the compiler checks every operation against it. The type may be written out or inferred from the value, but it never changes afterwards.
- **Garbage collected:** the Go runtime finds heap memory that is no longer reachable from the program and reclaims it. There is no manual `free` (Chapter 14).
- **Concurrency built in:** goroutines, channels and `select` are part of the language itself, not a library (Chapter 12).

**How each topic is laid out:** the definition, how to read the syntax, a verified program, the rules and traps, then how it works inside ("Under the hood").

## 1.1 Your first program

Every Go source file has the same three-part structure: a **package clause**, then **import declarations**, then **top-level declarations** (functions, types, variables, constants). The smallest program has one of each:

1. **`package main`** is the package clause. A **package** is a set of `.go` files in the same directory that declare the same package name and are compiled together as one unit. It is Go's unit of code organisation, compilation and import. The files of a package share one scope: a function declared in `a.go` is usable in `b.go` with no import. The name **`main`** is special: a `main` package that declares `func main()` is linked into an executable. Any other package is a library that other packages import.
2. **`import "fmt"`** makes the exported names (those starting with a capital letter) of package `fmt` available in **this file**, qualified by the package name (`fmt.Println`). `fmt` implements formatted input and output, and is part of the **standard library**, the packages shipped with Go.
3. **`func main()`** declares the function where execution starts. It takes no arguments and returns nothing. Go first initialises all imported packages, then calls `main.main`. When it returns, the program exits, even if other goroutines (concurrently running functions, Chapter 12) are still running.

Put together, in a file called `main.go`:

```go
package main

import "fmt"

func main() {
	fmt.Println("Hello, Go")
}
```

```output
Hello, Go
```

`fmt.Println("Hello, Go")` is a call through a **qualified identifier**: package name, dot, exported name. `Println` writes its arguments to standard output, followed by a newline. A **statement** normally ends at the end of its line, so you write no semicolons; the braces `{ }` delimit the function body, which is a **block**.

Run it from a project folder:

```bash
go mod init example.com/hello   # once per project: creates go.mod
go run .                        # compile and run the package in this folder
go build                        # produce an executable (hello.exe on Windows)
```

**The rules:**

- An executable needs **both** `package main` and `func main()`. With the clause but no function, the build fails with `function main is undeclared in the main package`. A `main` package can't be imported by other packages.
- **The directory is not the package name.** All files in a directory must have the same package clause (the only exception is `name_test` in test files). By convention the package name equals the directory name, but the compiler doesn't require it, and `main` usually differs.
- **Imports are per file, declarations are per package.** Each file imports what it uses, while functions, types and variables declared at the top level are visible in every file of the package.
- A **module** is a tree of packages versioned and released together, rooted at the directory containing `go.mod`. A package's import path is the module path plus its directory (Chapter 11).
- Braces are required, and the opening brace must be on the same line. Go inserts semicolons automatically at line ends, so `func main()` followed by `{` on the next line is a compile error.
- `gofmt` (or `go fmt`) formats code in the one official style. Tabs for indentation, no style debates. Editors run it on save.

### How to read Go code

Two parts of the syntax differ from Java and C.

**The name comes before the type.** Java declares `int age`; Go declares `var age int`. The order is the same everywhere: variables, parameters, results and struct fields.

**`:=` is a short variable declaration.** `price := 250` declares a new local variable `price`, infers its type from the value (`int`) and initialises it. Plain `=` is assignment: it stores a new value in a variable that already exists (Chapter 2).

A function's **signature** is its parameter types and result types. In `func double(n int) int`, `n int` is the parameter and the final `int` is the result type:

```go
package main

import "fmt"

func double(n int) int {
	return n * 2
}

func main() {
	price := 250
	fmt.Println("price:", price)
	fmt.Println("double:", double(price))
}
```

```output
price: 250
double: 500
```

`Println` accepts several values separated by commas and prints a space between them.

Some examples in the early chapters use a piece of syntax before its own chapter. You only need to recognise it for now, so use this table when something looks unfamiliar:

| You see | It means | Taught in |
|---|---|---|
| `// text` | a comment, ignored by Go | – |
| `var x int` | a new variable `x` of type `int` | Ch 2 |
| `x := 5` | a new variable `x`, with its type worked out from the value | Ch 2 |
| `[]int{1, 2, 3}` | a **slice**: a list of ints that can grow | Ch 5 |
| `map[string]int{"asha": 21}` | a **map**: looks up an `int` by a `string` key | Ch 5 |
| `type point struct{ X, Y int }` | a **struct**: your own type that groups several values | Ch 7 |
| `func (p point) Name() string` | a **method**: a function attached to a type | Ch 7 |
| `&x` and `*p` | the address of `x`, and the value stored at address `p` | Ch 4 |
| `n, err := f()` | a function that gives back two results, the second being an error | Ch 4, 9 |
| `nil` | "nothing here": no error, or a pointer that points nowhere | Ch 4 |
| `for _, v := range list` | go through a list; `_` means "I don't need this value" | Ch 3 |
| `append(s, x)` | the slice `s` with `x` added; the result must be stored | Ch 5 |
| `make([]int, 0, 10)`, `make(map[string]int)` | a new, ready-to-use slice or map | Ch 5 |
| `v, ok := m[k]` | a lookup that also reports whether the key exists | Ch 5 |
| `any` | a type that can hold a value of any type | Ch 8 |
| `func() { … }()` | a function without a name, called immediately | Ch 4 |
| `Stack[int]` | a generic type used with the type argument `int` | Ch 10 |

### Unused variables and imports are errors

An unused **local variable** or an unused **import** is a compile error in Go, not a warning. "Used" means its value is read somewhere: assigning to a variable doesn't count. The program below uses neither `x` nor the `os` package:

```go
package main

import (
	"fmt"
	"os"
)

func main() {
	x := 10
	fmt.Println("hi")
}
```

```output
compile error
"os" imported and not used
declared and not used: x
```

The reason is practical: unused imports slow builds and hide dead code, and an unused variable is very often a bug (you assigned to the wrong name). Unused package-level variables, function parameters and constants are allowed.

To keep an import only for its side effects (running the package's `init` functions, Chapter 11), use the blank identifier: `import _ "github.com/lib/pq"`. To ignore a value, assign it to `_` (Chapter 2).

> **Coming from Java:** no classes, no `public static void main`, no semicolons, no exceptions, no inheritance. Visibility is decided by the first letter of a name: `Println` is exported (public) because it starts with a capital letter; `println`-style lowercase names are private to their package.

## 1.2 Basic types and zero values

A **type** determines a set of values and the operations and methods allowed on those values. `int8` is the integers −128 to 127 with integer arithmetic; `bool` is `true` and `false` with the logical operators.

For sized numeric types, the number in the name is the width in **bits**. An *n*-bit **signed** integer is stored in two's complement and holds −2ⁿ⁻¹ to 2ⁿ⁻¹ − 1. An *n*-bit **unsigned** integer holds 0 to 2ⁿ − 1. So `int8` ends at 127, `uint8` at 255 and `int64` at 9,223,372,036,854,775,807. A `float64` has a 53-bit significand, about 15–17 significant decimal digits, so it represents integers exactly only up to 2⁵³.

| Kind | Types | Notes |
|---|---|---|
| Boolean | `bool` | `true`, `false`. No conversion to or from numbers. |
| Signed integers | `int8`, `int16`, `int32`, `int64`, `int` | `int` is 64 bits on 64-bit platforms, 32 on 32-bit ones. |
| Unsigned integers | `uint8`…`uint64`, `uint`, `uintptr` | `uintptr` holds a pointer's bits; only for low-level code. |
| Aliases | `byte` = `uint8`, `rune` = `int32` | `byte` for raw data, `rune` for a Unicode code point. |
| Floating point | `float32`, `float64` | IEEE 754. Use `float64` by default. |
| Complex | `complex64`, `complex128` | Rare in backend code. |
| String | `string` | Immutable sequence of bytes, usually UTF-8 (Chapter 6). |

**When to use which:** use `int` for counts, indexes and lengths (`len` returns `int`). Use sized types (`int64`, `uint32`) only when the size matters: file formats, network protocols, database columns, atomic counters. Use `float64` unless memory for millions of floats matters. Never use floats for money: store paise as `int64`.

Every variable gets a **zero value** if you don't give it one. There is no "uninitialised" state in Go.

```go
package main

import (
	"fmt"
	"strconv"
)

func main() {
	var i int
	var f float64
	var b bool
	var s string
	var p *int
	fmt.Println(i, f, b, p)
	fmt.Printf("%q\n", s)
	fmt.Println("int is", strconv.IntSize, "bits here")
}
```

```output
0 0 false <nil>
""
int is 64 bits here
```

| Type | Zero value |
|---|---|
| numbers | `0` |
| `bool` | `false` |
| `string` | `""` |
| pointers, slices, maps, channels, functions, interfaces | `nil` |
| arrays and structs | every element or field set to its own zero value |

Go code is designed around useful zero values. A zero `sync.Mutex` is an unlocked mutex, a zero `bytes.Buffer` is an empty buffer ready to use, and a `nil` slice can be appended to. When you design your own types, try to make the zero value usable too.

## 1.3 Conversions: always explicit

A **conversion** `T(x)` produces a value of type `T` from `x`. Between numeric types it may change the representation, as in `float64(7)`; between types with the same underlying type it changes only the type (Chapter 2).

Java implicitly widens `int` to `long` or `double`. Go has no implicit numeric conversion, even where no information could be lost, because mixed-type arithmetic with hidden promotion rules is a known source of bugs in C. Both operands of `+` must have the same type, so `a` is converted explicitly below:

```go
package main

import "fmt"

func main() {
	var a int32 = 5
	var b int64 = 7
	fmt.Println(int64(a) + b)

	f := 3.99
	fmt.Println(int(f), int(-f))
	fmt.Println(float64(7)/2, 7/2)
}
```

```output
12
3 -3
3.5 3
```

**The rules:**

- Float to integer **truncates toward zero**: `int(3.99)` is `3`, `int(-3.99)` is `-3`. Use `math.Round` first if you want rounding.
- Integer division truncates toward zero: `7/2` is `3`. To get `3.5`, at least one operand must be a float.
- `int` and `int64` are different types even on a 64-bit machine where they have the same size.

```go
package main

import "fmt"

func main() {
	var a int32 = 5
	var b int64 = 7
	fmt.Println(a + b)
}
```

```output
compile error
mismatched types int32 and int64
```

Converting a large value to a smaller type silently keeps only the low bits: `int8(300)` on a variable holding 300 gives `44`. Only constants are checked by the compiler (section 1.4).

> **Trap:** `string(65)` does **not** give `"65"`. It gives `"A"`, the character with code point 65. Use `strconv.Itoa(65)` for `"65"`. `go vet`, a separate checker shipped with Go that reports suspicious code, warns about this conversion. Strings are covered in Chapter 6.

## 1.4 Arithmetic rules interviewers ask about

### Integer overflow wraps around

**Overflow** occurs when the mathematical result of an operation is outside the range of its type. Go defines the result: only the low *n* bits are kept. For unsigned types, that is arithmetic modulo 2ⁿ; for signed types, it is two's-complement wraparound. (In C, signed overflow is undefined behaviour. In Go it is defined, so the compiler may not assume it never happens.)

```go
package main

import (
	"fmt"
	"math"
)

func main() {
	var u uint8 = 255
	u++
	var i int8 = 127
	i++
	fmt.Println(u, i)
	fmt.Println(math.MaxInt64)
}
```

```output
0 -128
9223372036854775807
```

`u` went from 255 to 0, and `i` went from 127 to −128, the smallest `int8`.

There is no exception and no panic. If overflow is possible in your domain (counters, money), check before the operation or use `math/big`.

Constants are different. A constant that does not fit is a compile error:

```go
package main

import "fmt"

func main() {
	var x int8 = 128
	fmt.Println(x)
}
```

```output
compile error
overflows
```

### Division and remainder

For integers, `q = x / y` and `r = x % y` satisfy `x = q*y + r` with `|r| < |y|`, and `q` is truncated toward zero. That one identity fixes the sign rules for negative operands. Floating-point division has no remainder operator (use `math.Mod`) and doesn't panic on zero:

```go
package main

import "fmt"

func main() {
	fmt.Println(-7/2, -7%2, 7%-2)
	var z float64
	fmt.Println(1/z, -1/z, z/z)
}
```

```output
-3 -1 1
+Inf -Inf NaN
```

- `/` on integers truncates toward zero, so `-7/2` is `-3` (not `-4` as in Python).
- The result of `%` has the sign of the left operand: `-7 % 2` is `-1`, `7 % -2` is `1`. To get a non-negative remainder for hashing or ring buffers, write `((a % n) + n) % n`.
- Float division by zero follows IEEE 754: `+Inf`, `-Inf`, or `NaN`. `NaN` is not equal to anything, including itself; test with `math.IsNaN`.
- Integer division by zero at run time is a panic:

```go
package main

import "fmt"

func main() {
	a, b := 10, 0
	fmt.Println(a / b)
}
```

```output
panic: runtime error: integer divide by zero
...
```

Dividing by a **constant** zero (`10 / 0`) is caught at compile time instead.

A **panic** is a run-time error that stops normal execution of the current goroutine. Its deferred calls run, and if none of them recovers, the whole program exits with a stack trace (Chapter 9).

### Other operators

- `++` and `--` are **statements**, not expressions, and only postfix exist. `x++` is fine; `y := x++` and `++x` do not compile. This removes a whole class of C and Java puzzles.
- Bit operators: `&`, `|`, `^` (XOR, and also bitwise NOT when used as a prefix: `^x`), `&^` (AND NOT, "bit clear"), `<<`, `>>`. `>>` on a signed integer keeps the sign; on an unsigned one it fills with zeros.
- No ternary operator `?:`. Write an `if`.
- Comparison `==` works on numbers, strings, booleans, pointers, channels, interfaces, and on arrays and structs whose elements are comparable. Slices, maps and functions can only be compared with `nil`.

## 1.5 Printing with fmt

`Println` formats each operand in its default format. `Printf` takes a **format string** in which each **verb** (`%` plus a letter, with optional flags, width and precision) consumes one argument: `fmt.Printf("%s is %d years old\n", "Asha", 21)` prints `Asha is 21 years old`. In `%5d`, 5 is the minimum width; in `%-5d` the value is left-aligned; in `%.2f`, 2 is the precision. `Printf` adds no newline.

The arguments are passed as `any` (a type that can hold any value, Chapter 8), so the compiler can't check them against the verbs. A mismatch isn't a crash: it prints a marker such as `%!d(string=hi)`, and `go vet` reports it.

```go
package main

import "fmt"

type point struct{ X, Y int }

func main() {
	p := point{1, 2}
	fmt.Printf("%v | %+v | %#v | %T\n", p, p, p, p)
	fmt.Printf("%d %5d|%-5d| %x %08b\n", 42, 42, 42, 255, 5)
	fmt.Printf("%.2f %e %g\n", 3.14159, 1234.5678, 0.000012)
	fmt.Printf("%s %q %c %U\n", "go", "go", 'G', 'G')
	s := fmt.Sprintf("%d-%s", 7, "x")
	fmt.Println(s, len(s))
}
```

```output
{1 2} | {X:1 Y:2} | main.point{X:1, Y:2} | main.point
42    42|42   | ff 00000101
3.14 1.234568e+03 1.2e-05
go "go" G U+0047
7-x 3
```

| Verb | Prints |
|---|---|
| `%v` | the value in its default format (works for anything) |
| `%+v` | structs with field names: the most useful verb when debugging |
| `%#v` | Go-syntax representation |
| `%T` | the type |
| `%d`, `%x`, `%o`, `%b` | integer in decimal, hex, octal, binary |
| `%f`, `%.2f`, `%e`, `%g` | floats |
| `%s`, `%q` | string, quoted string |
| `%c`, `%U` | character, Unicode code point |
| `%p` | pointer address |
| `%w` | wraps an error, only in `fmt.Errorf` (Chapter 9) |

- `Println` separates arguments with spaces and adds a newline. `Print` adds spaces only between operands when neither is a string. `Printf` uses a format string.
- `Sprintf`, `Sprint`, `Sprintln` return a string instead of printing. `Fprintf(w, …)` writes to any `io.Writer` (Chapter 8), such as a file, a network connection or an HTTP response.
- A type with a `String() string` method controls how `%v` and `Println` print it (Chapter 8).
- `go vet` checks that `Printf` verbs match their arguments. Run it; the compiler does not check format strings.

## 1.6 Under the hood: what `go build` produces

- Go compiles **ahead of time** to native machine code. There is no virtual machine and no JIT. The output is a single executable that contains your code, the packages you use and the Go **runtime**.
- The runtime is ordinary code linked into every binary. It provides the garbage collector, the goroutine scheduler, maps, channels, stack growth and panics (Chapter 14).
- Binaries are statically linked by default when cgo (calling C code from Go) is not used. You can copy one file to a server or into a minimal container image (`FROM scratch` or distroless) and run it. This is a big reason Go is popular for cloud tools and microservices.
- Cross-compiling is built in: `GOOS=linux GOARCH=amd64 go build` on Windows produces a Linux binary.
- Startup is fast (milliseconds) because nothing is loaded or warmed up at run time. The trade-off compared with the JVM: no JIT means no run-time re-optimisation of hot code, so Go relies on the compiler's static optimisations (inlining and escape analysis, Chapters 4 and 14).
- Compilation is fast mainly because of the language design: no header files, imports must be used, no circular imports between packages, and a simple grammar.

## Interview questions

<details>
<summary>Is Go compiled or interpreted? How is that different from Java?</summary>

Compiled ahead of time to native machine code for one operating system and CPU. The binary includes the Go runtime (GC, scheduler). Java compiles to bytecode, which the JVM interprets and JIT-compiles at run time. Go gives fast startup, a single deployable file and predictable performance; Java can re-optimise hot paths at run time but needs a JVM and has warm-up time.
</details>

<details>
<summary>What is a zero value, and why does Go have them?</summary>

The value a variable gets when it is declared without an initial value: `0`, `false`, `""`, `nil`, or a struct/array of zero values. Every variable is always initialised, which removes "uninitialised variable" bugs. Idiomatic Go types are designed so the zero value is ready to use, such as `sync.Mutex`, `bytes.Buffer` and `nil` slices that can be appended to.
</details>

<details>
<summary>How big is <code>int</code>? When would you use <code>int64</code> instead?</summary>

`int` is 32 or 64 bits depending on the platform (64 on all modern servers). Use `int` for lengths, indexes and counters. Use `int64` when the size must be fixed: database IDs, timestamps, money in the smallest unit, protocol fields, and values that must be the same across platforms.
</details>

<details>
<summary>What happens when an integer overflows in Go?</summary>

At run time it wraps around silently (two's complement): a `uint8` at 255 plus 1 becomes 0, and an `int8` at 127 plus 1 becomes -128. There is no panic. Constant expressions that overflow are compile errors. Integer division by zero at run time panics.
</details>

<details>
<summary>Why are unused variables and imports compile errors?</summary>

They usually signal a bug or dead code, and unused imports slow compilation. Go's designers chose to enforce it rather than warn. Use `_` to discard a value deliberately and `import _ "pkg"` to import only for side effects.
</details>

<details>
<summary>What is the difference between <code>byte</code> and <code>rune</code>?</summary>

`byte` is an alias for `uint8` and represents one byte of raw data. `rune` is an alias for `int32` and represents one Unicode code point. A string is a sequence of bytes; ranging over it yields runes (Chapter 6).
</details>

<details>
<summary>Does Go have implicit type conversion?</summary>

No. Even `int32` to `int64` or `int` to `float64` needs an explicit conversion `T(x)`. Untyped constants are the exception: a constant like `5` or `2.5` takes on the type its context needs (Chapter 2).
</details>

## Predict the output

**Puzzle 1**

```go
package main

import "fmt"

func main() {
	var b byte = 250
	b += 10
	fmt.Println(b, -9/4, -9%4)
}
```

<details>
<summary>Answer</summary>

```output
4 -2 -1
```

`byte` is `uint8`: 260 wraps to 4. Integer division truncates toward zero (`-2.25` → `-2`), and the remainder takes the sign of the dividend.
</details>

**Puzzle 2**

```go
package main

import "fmt"

func main() {
	x := 10
	y := 3
	fmt.Println(x/y, float64(x/y), float64(x)/float64(y))
}
```

<details>
<summary>Answer</summary>

```output
3 3 3.3333333333333335
```

`float64(x/y)` converts **after** the integer division, so the fraction is already lost. Convert the operands, not the result.
</details>

**Puzzle 3**

```go
package main

import "fmt"

func main() {
	f := 2.9
	n := int(f) + int(-f)
	fmt.Printf("%d %T %v\n", n, f, int8(200+n))
}
```

<details>
<summary>Answer</summary>

```output
0 float64 -56
```

`int(2.9)` is `2` and `int(-2.9)` is `-2`, so `n` is `0`. `200+n` is **not** a constant (it uses a variable), so the compiler allows the conversion and it wraps at run time: 200 − 256 = −56. Write `int8(200)` with a constant instead and you get a compile error ("overflows").
</details>
