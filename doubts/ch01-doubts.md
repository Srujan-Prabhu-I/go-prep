# Doubts: Chapter 1, Basics and Types

Questions I had while reading [Chapter 1](../ch01-basics-and-types.md).

- [What happens if I do not run `go mod init`?](#what-happens-if-i-do-not-run-go-mod-init)
- [What is a module?](#what-is-a-module)
- [Is `go.mod` only for recording dependency versions?](#is-gomod-only-for-recording-dependency-versions)
- [The directory is not the package name. Is this the opposite of Java?](#the-directory-is-not-the-package-name-is-this-the-opposite-of-java)
- [How does the Go compiler find the file to compile? By `package main`?](#how-does-the-go-compiler-find-the-file-to-compile-by-package-main)
- [Does the file have to be called `main.go`? What about `go run hi.go`?](#does-the-file-have-to-be-called-maingo-what-about-go-run-higo)
- [If `hi.go` is in package `hi`, does it not run, or not even compile?](#if-higo-is-in-package-hi-does-it-not-run-or-not-even-compile)
- [What are the commands to run and compile Go files?](#what-are-the-commands-to-run-and-compile-go-files)
- [What exactly do `go build main.go` and `go build .` do?](#what-exactly-do-go-build-maingo-and-go-build--do)
- [In `func double(n int) int`, what are `n int` and the last `int`?](#in-func-doublen-int-int-what-are-n-int-and-the-last-int)
- [So the name comes before the type, the reverse of Java?](#so-the-name-comes-before-the-type-the-reverse-of-java)
- [Which data types are used most in backend work?](#which-data-types-are-used-most-in-backend-work)
- [Is the zero value of `float64` printed as `0` and not `0.0`?](#is-the-zero-value-of-float64-printed-as-0-and-not-00)
- [Why `0` and not `0.0`? And what do `%v` and the other verbs mean?](#why-0-and-not-00-and-what-do-v-and-the-other-verbs-mean)
- [If I declare `f` as `12.50`, is the trailing 0 dropped when printing?](#if-i-declare-f-as-1250-is-the-trailing-0-dropped-when-printing)
- [What does a conversion `T(x)` do?](#what-does-a-conversion-tx-do)
- [`float64(7)` still prints 7, but `int(12.8)` prints 12. Why the difference?](#float647-still-prints-7-but-int128-prints-12-why-the-difference)
- [How do `Println`, `Print` and `Printf` differ?](#how-do-println-print-and-printf-differ)
- [What does "Go binaries are statically linked" mean, and why does it matter?](#what-does-go-binaries-are-statically-linked-mean-and-why-does-it-matter)
- [Why does `int8(200+n)` compile when `int8(200)` does not?](#why-does-int8200n-compile-when-int8200-does-not)
- [Can you walk through this program line by line?](#can-you-walk-through-this-program-line-by-line)
- [Why subtract 256 when the value wraps?](#why-subtract-256-when-the-value-wraps)

## What happens if I do not run `go mod init`?

Without `go mod init`, Go won’t know which module you are in.

You can still run a standalone file sometimes:

```bash
go run main.go
```

But commands that work on a whole package, such as `go run .`, fail:

```text
go: go.mod file not found in current directory or any parent directory
```

`go mod init example.com/hello` creates a `go.mod` file, for example:

```go
module example.com/hello
go 1.25
```

This is needed for:

- Managing dependencies with `go get`
- Organizing imports as `example.com/hello/...`
- Running `go run .` or `go build`
- Creating a valid Go project/module

For simple experimentation, skipping it may work; for a real project, run it first.

## What is a module?

A **Go module** is a project/dependency unit.

It has:

- A unique module name
- A `go.mod` file
- One or more Go packages

For example:

```text
hello/
├── go.mod
└── main.go
```

The `go.mod` file identifies the module:

```go
module example.com/hello
```

Think of it like a **name and rulebook for the project**:

- `example.com/hello` is the module’s import name
- `go.mod` records the Go version and dependencies
- A folder containing `.go` files is a package
- A module may contain several related packages

Example package organization:

```text
example.com/hello/
├── go.mod
├── main.go
└── math/
    └── add.go
```

Other code can import it using:

```go
import "example.com/hello/math"
```

## Is `go.mod` only for recording dependency versions?

Almost, but `go.mod` also defines the project and its import path.

```text
A module = project identity

go.mod = module configuration
```

The module name:

```go
module example.com/hello
```

does **not** mean your project must be hosted at that URL. It is mainly the namespace used for imports.

And it is not just a list of dependency versions. It may also contain:

- Module name
- Go language/toolchain version
- Direct dependencies and their versions
- Indirect dependencies
- Replacement rules

You can learn dependencies later; for now, remember:

```text
go mod init  ->  creates go.mod  ->  makes the folder a Go module
```

## The directory is not the package name. Is this the opposite of Java?

Yes, Go and Java differ in this regard.

In **Java**, the package declaration conventionally mirrors the folder structure:

```java
// src/com/example/app/Main.java
package com.example.app;
```

The folder and package name are strongly associated, and Java tools use that structure to resolve classes.

In **Go**, the folder is a **path used for importing**, while the package name is an identifier used inside `.go` files:

```text
src/
└── app/
    └── main.go
```

```go
package main
```

They do not have to match.

```text
folder: app
package name: main
import path: example.com/project/app
```

More importantly:

- `main` means the package produces an executable.
- The package’s actual name is `main`, not `app`.
- `go run .` uses the folder location to find the package.
- Imports use the module path, not the filesystem package name:

```go
import "example.com/project/app"
```

**Files in a directory**

All normal `.go` files in one directory must declare the same package:

```text
app/
├── add.go       -> package app
└── subtract.go  -> package app
```

It is conventional for the folder and package name to match:

```text
user/
├── user.go      -> package user
└── helper.go    -> package user
```

But it is not required.

Test files may use either the normal package or an external test package:

```go
package app      // same-package test
package app_test // external-package test
```

So the closest Go-to-Java comparison is:

| Concept | Java | Go |
|---|---|---|
| Folder/package relationship | Conventionally enforced by tools | Conventionally aligned, but technically separate |
| Executable entry point | `main()` method | Package named `main` with a `main()` function |
| Import name | Based on package declaration | Based on module path plus directory |
| Package grouping | Package declaration | Directory containing matching package clauses |

## How does the Go compiler find the file to compile? By `package main`?

No. `package main` does not tell Go where to find files.

The **file location is specified first**:

```bash
go run main.go
```

This tells Go to compile that file explicitly.

Or:

```bash
go run .
```

This tells Go to compile every applicable `.go` file in the current directory.

Then Go checks the package declarations:

```go
package main
```

It means: “This directory contains an executable program.”

Finally, Go requires:

```go
func main() {
}
```

The `main` package supplies the executable entry point.

Example:

```text
hello/
├── go.mod
├── main.go
└── helper.go
```

```bash
cd hello
go run .
```

Go first locates the package through the directory `.`; then it compiles `main.go` and `helper.go` because they belong to the same package.

For imports, the process is reversed:

```go
import "example.com/hello/math"
```

Go maps that import path to a directory and resolves the `package` declared inside it. It does not locate the package solely by matching the package name.

## Does the file have to be called `main.go`? What about `go run hi.go`?

A file does not need to be named `main.go`.

```bash
go run hi.go
```

works if `hi.go` contains:

```go
package main

func main() {
    println("Hello")
}
```

The filename is irrelevant. The command explicitly tells Go which file to compile.

If `hi.go` is in a package named `hi`:

```go
package hi
```

then `go run hi.go` will fail because that package cannot be built as an executable. The executable condition is `package main` **plus** a `main()` function.

```bash
go run hello.go other.go
```

can compile and run multiple named files together.

For a project, `go run .` is usually preferred because it compiles all applicable `.go` files in the directory—not merely the file named `main.go`.

## If `hi.go` is in package `hi`, does it not run, or not even compile?

It can compile, but it is a **library package**, so `go run hi.go` cannot execute it.

```go
// hi.go
package hi

func Hello() {
    println("Hello")
}
```

```bash
go run hi.go
```

Error:

```text
package command-line-arguments is not a main package
```

More precisely, `go run` requires a package named `main` with a `main()` function. It can compile package `hi`, but it cannot link that package as an executable.

A library package is compiled normally with:

```bash
go build ./hi
```

Or by running a separate executable:

```text
project/
├── hi/
│   └── hi.go       # package hi
└── main.go         # package main
```

```go
// main.go
package main

import "example.com/project/hi"

func main() {
    hi.Hello()
}
```

```bash
go run .
```

Here Go compiles package `hi` as a library and package `main` as the executable.

## What are the commands to run and compile Go files?

**Run a Go file**

```powershell
go run main.go
```

This is for an executable file/package:

```go
package main

func main() {
    println("Hello")
}
```

Run all Go files in the current directory:

```powershell
go run .
```

**Compile Go files**

Compile an executable into a binary:

```powershell
go build main.go
```

Compile the current project:

```powershell
go build .
```

The output is `main.exe` on Windows. Library-only packages compile too:

```powershell
go build ./mypackage
```

## What exactly do `go build main.go` and `go build .` do?

**`go build main.go`**

```powershell
go build main.go
```

This does **four things**:

1. Reads `main.go`.
2. Compiles it.
3. Checks that it is an executable package (`package main`) with `func main()`.
4. Creates an executable file named `main.exe` in the current directory.

Then run it with:

```powershell
.\main.exe
```

Important: this compiles only `main.go`.

If `main.go` imports or uses a helper file:

```go
// helper.go
package main

func add(a, b int) int {
    return a + b
}
```

```powershell
go build main.go
```

will fail because `helper.go` was not included:

```text
undefined: add
```

Include the files explicitly:

```powershell
go build main.go helper.go
```

Or let Go compile the whole current package:

```powershell
go build .
```

**`go build .`**

```powershell
go build .
```

The `.` means “the Go package in the current directory.”

It:

- Finds all applicable `.go` files in that directory.
- Compiles them together.
- Produces an executable if the package is `package main`.
- Produces no executable if the package is only a library.

For a project:

```text
hello/
├── go.mod
├── main.go
└── helper.go
```

Running this inside `hello`:

```powershell
go build .
```

creates:

```text
hello.exe
```

The executable name is based on the folder/package, not `main.go`.

Run it with:

```powershell
.\hello.exe
```

**`go run` versus `go build`**

```powershell
go run main.go
```

Compiles temporarily and immediately runs the program.

```powershell
go build main.go
```

Compiles and saves `main.exe`, but does not run it.

| Command | Creates a binary? | Runs it? |
|---|---:|---:|
| `go run main.go` | No permanent binary | Yes |
| `go build main.go` | Yes | No |
| `go build .` | Yes, for `package main` | No |
| `go build ./mypackage` | No executable for a library | No |

One more useful command:

```powershell
go build ./...
```

This compiles every package in the module, but does not run any executable and normally does not place a single useful binary for you.

## In `func double(n int) int`, what are `n int` and the last `int`?

A function signature describes the **inputs** and **output**:

```go
func double(n int) int
```

Read it as:

```text
func double
(n int)       parameter: variable n, type int
int           result type: this function returns an int
```

**Breakdown**

| Part | Meaning |
|---|---|
| `double` | Function name |
| `n` | Parameter name/variable name |
| `int` inside `(n int)` | Parameter type |
| final `int` | Return type |

Example implementation:

```go
func double(n int) int {
    return n * 2
}
```

The function call:

```go
result := double(5)
```

- `5` is the argument
- `n` is the parameter variable
- `double(5)` returns `10`
- `result` becomes `10`

Therefore:

```text
func double(n int) int
             |       |
             |       └── return type
             └────────── parameter n has type int
```

For a function that takes no parameters:

```go
func greet() string
```

For one that takes two integers:

```go
func add(a int, b int) int
```

It can return no value:

```go
func greet()  // no final type
```

The signature is the function’s “contract”: **what data it accepts and what it returns**.

## So the name comes before the type, the reverse of Java?

Exactly. You’re thinking in your usual type-first style, but Go follows **name/identifier first, then type**.

Compare:

```java
int double(int n)
```

Go:

```go
func double(n int) int
```

Read it left to right:

```text
func       keyword
double     function name
(n int)    parameter list: n is an int
int        return type
```

The same rule applies to variables:

```go
n int
```

- `n` = identifier/name
- `int` = type

Another example:

```go
func add(a int, b int) int
```

Means:

```text
Name: add
Parameters: a and b, both int
Return: int
```

So this is Go’s general pattern:

```text
identifier  type
```

```go
var age int
var name string
```

And the function pattern:

```text
func  name(parameters) returnTypes
```

## Which data types are used most in backend work?

Common data types in backend development come in three layers:

**1. Primitive types**

- **Boolean:** `true` / `false`
- **Integer:** user IDs, counts, ages
- **Float/decimal:** measurements, prices
- **String:** names, emails, URLs, JSON
- **Date/time:** timestamps, birthdays
- **Byte/binary:** files, passwords, encryption output
- **UUID:** public or distributed record IDs

In Go:

```go
var active bool
var age int
var balance float64
var name string
var email string
var createdAt time.Time
var id uuid.UUID
```

Use `decimal` or integer cents for money:

```go
var priceCents int64
```

Do not use `float64` for financial values.

**2. Composite types**

- **Struct/object:** a user or API response
- **List/array:** multiple items
- **Map/dictionary:** key-value data
- **Pointer/optional:** missing or uninitialized values
- **Enum:** a fixed set of states
- **Union:** a field that may contain different types

In Go:

```go
type User struct {
    ID        int64
    Name      string
    Email     string
    Active    bool
    CreatedAt time.Time
}

var users []User
var settings map[string]string
var deletedAt *time.Time
```

**3. API and database types**

- **JSON:** external API and web payload format
- **SQL text:** usually string data
- **SQL integer/bigint:** IDs and counts
- **SQL decimal/numeric:** money
- **SQL boolean:** flags
- **SQL timestamp with timezone:** event times
- **SQL UUID:** identifiers
- **JSON column:** flexible structured database data
- **Blob/binary:** files and raw binary content

**4. IDs and boundaries**

Backend systems commonly distinguish:

```go
type UserID int64
type OrderID int64
type Email string
```

Using named types prevents accidental mixing:

```go
var userID UserID
var orderID OrderID
```

**Backend essentials**

The types you will use most often:

```text
string
integer
boolean
floating/decimal
date/time
UUID
slice/list
struct/object
map/dictionary
pointer/optional
```

The most important rule: choose types based on meaning, not convenience. An email is a string, a price is best stored as integer cents or decimal, and an account state is best represented by an enum or constrained value.

## Is the zero value of `float64` printed as `0` and not `0.0`?

Yes.

```go
var f float64
```

gets the **zero value** of `float64`, which is equivalent to `0.0`.

The literal syntax is just a representation detail:

```go
fmt.Println(f) // 0
fmt.Printf("%v", f) // 0
fmt.Printf("%g", f) // 0
```

Even though printing shows `0`, the variable is definitely a floating-point value:

```go
fmt.Printf("%T\n", f) // float64
```

Internally, it is stored as the floating-point representation of zero.

You can initialize it more explicitly:

```go
var f float64 = 0.0
```

But this is identical to:

```go
var f float64
```

## Why `0` and not `0.0`? And what do `%v` and the other verbs mean?

**Why it prints `0`**

The variable is definitely `0.0`, but `fmt.Println` chooses a printable representation.

At runtime, `0` and `0.0` are not two separate values stored for `float64`. The variable’s type is `float64`, and it contains the floating-point zero.

`0.0` is mainly source-code syntax:

```go
var f float64 = 0.0
```

The compiler converts `0.0` into a `float64` zero value. There is no remaining `.0` textual form to print.

**Format verbs**

`fmt.Printf` uses format verbs:

```go
fmt.Printf("%v\n", f) // default representation
fmt.Printf("%T\n", f) // type
fmt.Printf("%g\n", f) // general floating-point representation
fmt.Printf("%f\n", f) // fixed-point representation
```

Given:

```go
var f float64
```

output:

```text
0
float64
0
0.000000
```

| Verb | Meaning | Example |
|---|---|---|
| `%v` | default representation | `0` |
| `%T` | value’s Go type | `float64` |
| `%g` | compact floating-point format | `0` |
| `%f` | fixed-point decimal format | `0.000000` |
| `%.2f` | fixed-point with 2 decimal places | `0.00` |
| `%e` | scientific notation | `0.000000e+00` |

Example:

```go
var f float64 = 12.5

fmt.Printf("%v\n", f)    // 12.5
fmt.Printf("%g\n", f)    // 12.5
fmt.Printf("%f\n", f)    // 12.500000
fmt.Printf("%.2f\n", f)  // 12.50
```

Note:

```go
fmt.Printf("%v", f)
```

is for formatted output, but `fmt.Println(f)` is simpler for printing a plain value.

## If I declare `f` as `12.50`, is the trailing 0 dropped when printing?

Yes. `12.50` is parsed as a `float64`, but trailing zero formatting is not stored.

```go
var f float64 = 12.50

fmt.Printf("%v\n", f)   // 12.5
fmt.Printf("%g\n", f)   // 12.5
fmt.Printf("%.2f\n", f) // 12.50
fmt.Printf("%.3f\n", f) // 12.500
```

Floating-point types store a number, not how it was written in source code:

```go
12.50
12.5
12.500
```

are all equivalent values for `float64`.

Use a fixed format when you need a specific number of decimal places:

```go
fmt.Printf("%.2f", f)
```

For financial data, use integer cents or a decimal library rather than `float64`.

## What does a conversion `T(x)` do?

A conversion has this form:

```go
Type(value)
```

It converts `value` to `Type`.

**1. Conversion between numeric types**

```go
var n int = 7
var f float64 = float64(n)

fmt.Printf("%T %v\n", n, n) // int 7
fmt.Printf("%T %v\n", f, f) // float64 7
```

The value is numerically the same, but its representation changes:

```text
int 7
float64 7.0
```

Other examples:

```go
var f float64 = 12.8
var n int = int(f)

fmt.Println(n) // 12
```

Here `float64` → `int` may lose the fractional part.

**2. Conversion between named types**

Go can convert types that have the same underlying type:

```go
type Celsius float64
type Fahrenheit float64

var c Celsius = 25
var f Fahrenheit = Fahrenheit(c)

fmt.Printf("%T %v\n", c, c) // Celsius 25
fmt.Printf("%T %v\n", f, f) // Fahrenheit 25
```

Both types are stored as `float64`, but changing `Celsius` to `Fahrenheit` only changes the type—not the value.

In a physical temperature conversion, you would perform an actual calculation:

```go
f := Fahrenheit(float64(c)*9/5 + 32)
```

**3. Why named types are useful**

```go
type UserID int
type OrderID int

var user UserID = 10
var order OrderID = 20
```

Without conversion, Go prevents accidental mixing:

```go
var order OrderID = OrderID(user)
```

The conversion changes:

```text
UserID(10) → OrderID(10)
```

but both happen to use `int` internally.

**Simple rule**

```text
float64(7)  → convert representation
```

```text
Celsius(x) → change only named type if underlying types match
```

One caveat: conversion does not perform a mathematical temperature, currency, or unit transformation. It only converts the types or representation; you must write that transformation yourself.

## `float64(7)` still prints 7, but `int(12.8)` prints 12. Why the difference?

Yes, mostly.

```go
var n int = 7
var f float64 = float64(n)
```

- `n` has type `int` and value `7`.
- `f` has type `float64` and stores the same numeric value as floating-point zero after the integer part.
- Internally, `float64` is binary floating-point data, not a text value like `"7.0"`.
- `fmt.Println(f)` prints `7`, not `7.0`, because `%v` uses a compact representation for floats.

```go
fmt.Printf("%T %v\n", f, f) // float64 7
```

The conversion from `float64` to `int` can lose information:

```go
var f float64 = 12.8
var n int = int(f)

fmt.Println(n) // 12
```

It converts `12.8` to `12` by **truncating the decimal part**, not rounding.

```go
int(12.8) // 12
int(12.1) // 12
int(-12.8) // -12
```

So:

- `float64(7)` changes the **representation/type**; `7.0` and `7` represent the same numeric value here.
- `int(12.8)` changes the value because the fractional part cannot be stored in an `int`.
- Printing does not change the value or type. It only controls how the value is displayed.

## How do `Println`, `Print` and `Printf` differ?

```go
package main

import "fmt"

func main() {
    fmt.Println("Hello", "world")
    // Hello world
    // newline after the output

    fmt.Print("Hello", "world")
    // Helloworld
    // no newline

    fmt.Print("Hello", " ", "world")
    // Hello world

    fmt.Print(10, 20)
    // 10 20
    // spaces are added because neither operand is a string

    fmt.Print("Age:", 25)
    // Age:25
    // no space because the first operand is a string

    fmt.Printf("Name: %s, Age: %d\n", "Asha", 25)
    // Name: Asha, Age: 25
}
```

The key differences:

```text
Println: spaces between arguments + newline
Print:   no automatic newline
         spaces only between non-string operands
Printf:  format string controls exact output
```

The `Printf` format string is replaced by the values:

| Verb | Value |
|---|---|
| `%s` | string |
| `%d` | integer |
| `%v` | default representation |
| `%T` | type |
| `%f` | floating-point |
| `\n` | newline |

For example:

```go
fmt.Printf("%.2f\n", 12.5) // 12.50
```

## What does "Go binaries are statically linked" mean, and why does it matter?

A Go executable is usually **self-contained**:

```text
your Go code
+ Go runtime
+ needed Go libraries
+ OS-facing support
= one executable binary
```

Example:

```powershell
go build -o myapp.exe main.go
```

You can copy `myapp.exe` to another compatible Windows machine and run it without separately installing your project dependencies.

**“Statically linked”**

Static linking means dependencies required by the program are placed inside the executable.

The alternative is dynamic linking, where the executable relies on separate `.dll`, `.so`, or `.dylib` files on the server.

Example:

```text
Statically linked:
myapp.exe

Dynamically linked:
myapp.exe
+ required-library.dll
```

**Why it matters for servers**

Normally, a server binary still depends on the target OS, CPU architecture, and possibly C libraries.

You can build and copy it:

```text
Windows computer -> build binary -> copy binary to Windows server
Linux computer -> build binary -> copy binary to Linux server
```

For Linux containers:

```dockerfile
FROM scratch
COPY myapp /myapp
ENTRYPOINT ["/myapp"]
```

`FROM scratch` starts with an **empty filesystem**, no shell, package manager, or operating system utilities.

This can work because the Go binary has its required Go code built in.

**`cgo`**

Ordinarily:

```go
import "C"
```

means your Go program uses C code.

That is `cgo`, and it may introduce dependencies on C libraries such as `libc`. The binary may then no longer be fully statically linked.

Disable cgo when building a static Go binary:

```powershell
$env:CGO_ENABLED="0"
go build -o myapp.exe main.go
```

For Linux:

```bash
CGO_ENABLED=0 go build -o myapp .
```

**Why Go is popular for cloud tools**

It gives you:

- Simple deployment
- One executable
- Small container images
- No dependency installation
- Fast startup
- Easy cloud/microservice packaging

Small container example:

```dockerfile
FROM scratch
COPY myapp /myapp
CMD ["/myapp"]
```

Be careful: a Go binary built for Windows will not run on Linux. Static linking does not make it cross-platform. It still must match the target OS and CPU architecture.

## Why does `int8(200+n)` compile when `int8(200)` does not?

Yes.

```go
n := 0
```

The expression:

```go
200 + n
```

is `200 + 0`, so the initial arithmetic result is `200`.

However, `n` is a variable, so `200 + n` has a variable-based type calculation. If converted to `int8`:

```go
n := 0
v := int8(200 + n)
```

`200` cannot be represented by `int8`, but converting through a variable does not trigger a compile-time overflow check. At runtime, the value wraps:

```text
200 + 0 = 200
200 - 256 = -56
```

With a constant:

```go
v := int8(200)
```

the compiler knows `200` cannot fit in `int8` and reports an overflow error.

This is the key distinction:

```text
Constant conversion  -> checked by compiler
Variable conversion   -> checked/truncated by runtime wrap behavior
```

## Can you walk through this program line by line?

```go
f := 2.9
n := int(f) + int(-f)
fmt.Printf("%d %T %v\n", n, f, int8(200+n))
```

```go
f := 2.9
```

Here `f` is inferred as `float64`, with value `2.9`.

```go
n := int(f) + int(-f)
```

Break it down:

```go
int(f)     // 2
-f          // -2.9
int(-f)    // -2
n           // 2 + (-2) = 0
```

Both conversions truncate the decimal part. They do not round:

```text
int(2.9)  = 2
int(-2.9) = -2
```

Therefore:

```go
n = 0
```

and `n` has type `int` because `int(f)` and `int(-f)` return `int`.

```go
fmt.Printf("%d %T %v\n", n, f, int8(200+n))
```

Each `%` verb consumes one argument:

```text
%d  n
%T  f
%v  int8(200+n)
```

Now:

```go
200 + n
```

equals `200 + 0`, so the result is `200`.

But `200` cannot fit in `int8`, whose range is `-128` through `127`.

At runtime, the conversion wraps:

```text
200 - 256 = -56
```

The final output is:

```text
0 float64 -56
```

Note: the `int8` conversion is runtime conversion because `200+n` contains variable `n`. The overflow is therefore not a compile-time error.

## Why subtract 256 when the value wraps?

Because `int8` is 8 bits, so there are `256` possible values.

After `n` becomes `0`:

```go
200 + n = 200
int8(200)
```

Go wraps values outside the `int8` range using modulo `256`:

```text
200 - 256 = -56
```

Why `256`?

```text
2^8 = 256
```

An 8-bit signed integer is interpreted in ranges:

```text
0 to 127       positive values
128 to 255     interpreted as negative values
```

This is its two’s-complement mapping:

```text
200 decimal = 11001000 binary
             = -56 as signed int8
```

It could wrap toward `-128` as a range boundary, but Go does not stop at `-128`; it subtracts `256` from `200` exactly once.

```text
200 - 256 = -56
```

Values greater by another `256` would wrap again.
