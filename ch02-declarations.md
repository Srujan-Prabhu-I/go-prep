# Chapter 2: Declarations: var, :=, const, iota

Go has several ways to declare a name. They look similar, but each has a place where it is the right choice. This chapter explains when to use each, how scope and shadowing work, and how constants and `iota` behave.

Four terms the chapter relies on:

- A **declaration** binds an identifier to a program entity: a variable, constant, type, function or package.
- A **variable** is a storage location that holds a value of its type. Its type is fixed; its contents can change.
- An **assignment** stores a new value in an existing variable. It never creates one.
- A **constant** is a value computed at compile time. It isn't a storage location, so it can't be assigned to and has no address.

## 2.1 `var`

A `var` declaration creates one or more variables, gives each a type, and initialises it. The full form is `var count int = 5`. Either half can be left out, but not both:

- Without the type, it is taken from the initial value. This is **type inference**: `var name = "asha"` declares a `string`. It happens once, at compile time; the variable is as statically typed as if you had written the type.
- Without the value, the variable is initialised to the **zero value** of its type.

Where the declaration appears decides scope and lifetime. A **local** variable is declared inside a function and is visible only in its block. A **package-level** variable is declared outside every function, is visible in all files of the package, and exists for the whole run of the program:

```go
package main

import "fmt"

var appName = "ledger" // package level: visible to every file in the package

var (
	maxConns    int = 10
	debug       bool
	ratio, unit = 0.75, "ms"
)

func main() {
	var count int       // zero value: 0
	var name = "asha"   // type inferred: string
	var x, y int = 1, 2 // several at once
	fmt.Println(appName, maxConns, debug, ratio, unit, count, name, x, y)
}
```

```output
ledger 10 false 0.75 ms 0 asha 1 2
```

**Forms:**

- `var name Type`: zero value.
- `var name = value`: type inferred from the value.
- `var name Type = value`: both, when you want a type different from what would be inferred.
- `var ( … )`: a group, common at package level.

`var` works both at package level and inside functions.

## 2.2 `:=` (short variable declaration)

A **short variable declaration**, `name := value`, declares and initialises variables inside a function, always inferring the type. `n := 42` is equivalent to `var n = 42`.

`:=` declares; `=` assigns. `n := 42` creates a variable in the current scope, while `n = 42` requires `n` to exist already. Most of the rules below, and the shadowing bug in section 2.3, follow from that difference.

The left side can list several names, which is how functions with multiple results are called. `strconv.Atoi` returns `(int, error)`, so `v, err := strconv.Atoi("123")` declares both variables. A `nil` error, printed as `<nil>`, means success:

```go
package main

import (
	"fmt"
	"strconv"
)

func main() {
	n := 42    // int
	pi := 3.14 // float64
	ok := true // bool
	r := 'G'   // rune (int32)
	v, err := strconv.Atoi("123")
	fmt.Printf("%T %T %T %T %d %v\n", n, pi, ok, r, v, err)
}
```

```output
int float64 bool int32 123 <nil>
```

`%T` prints a value's type, so the output shows what Go worked out for each one. Notice that `'G'` in single quotes is an `int32`, not text. Chapter 6 explains why.

The exact rules:

1. **Only inside functions.** At package level you must use `var`. (Every package-level statement must begin with a keyword.)
2. **At least one new variable** must appear on the left side, in the current scope.
3. Variables on the left that **already exist in the same scope** are simply assigned, not redeclared. This is what makes `a, err := f()` followed by `b, err := g()` legal: `b` is new, `err` is reused.
4. A variable that exists only in an **outer** scope is not reused: `:=` creates a new one that hides it (section 2.3).
5. The type comes from the value. Untyped constants get their **default type**: integer → `int`, floating-point → `float64`, rune literal → `rune`, complex → `complex128`, string → `string`, boolean → `bool`.

```go
package main

import "fmt"

func main() {
	a := 1
	a := 2
	fmt.Println(a)
}
```

```output
compile error
no new variables on left side of :=
```

### When to use `:=` and when `var`

| Situation | Use | Why |
|---|---|---|
| Local variable with a meaningful starting value | `x := compute()` | Shortest, most common form in Go code. |
| Local variable that should start at its zero value | `var buf bytes.Buffer`, `var total int` | Says "starts empty" clearly; `total := 0` also works but `var` signals intent. |
| You need a type other than the default | `var x int64 = 5` or `x := int64(5)` | `x := 5` would be `int`. |
| Package-level variable | `var` | `:=` is not allowed there. |
| Declaring now, assigning in branches | `var result string` then `if … { result = "a" } else { result = "b" }` | A `:=` inside a branch would create a variable that dies at the end of the branch. |
| Receiving several results, some already declared | `v, err := f()` | Reuses `err` if it is already in the same scope. |

## 2.3 Scope and shadowing

The **scope** of an identifier is the region of source text in which it refers to that declaration. It is a compile-time property of the text. Don't confuse it with **lifetime**, the period during execution when the variable exists: a variable captured by a closure (a function value that uses variables of the function around it, Chapter 4) outlives the execution of its scope.

Go is **lexically scoped using blocks**, and blocks nest:

| Block | Contains | Declared there |
|---|---|---|
| universe | all Go source | predeclared names: `int`, `true`, `nil`, `len`, `append`, `error` |
| package | all files of one package | package-level functions, types, variables, constants |
| file | one source file | names of imported packages |
| function and inner `{ }` | the block | parameters, results, local variables |

To resolve a name, the compiler starts in the innermost block and moves outwards until it finds a declaration. A package-level name is visible throughout the package regardless of order; a local name is visible only **after** its declaration.

`if`, `for` and `switch` statements each form an implicit block, and variables from their init statements (`if v, err := f(); err != nil`) belong to it. Each `case` clause is a block of its own too.

**Shadowing** happens when an inner block declares a name that already exists outside. The inner name hides the outer one until the block ends. This is legal, and it is the source of one of the most common Go bugs:

```go
package main

import (
	"errors"
	"fmt"
)

func load() (string, error) { return "", errors.New("db down") }

func main() {
	var data string
	var err error
	useDB := true

	if useDB {
		data, err := load() // NEW data and err, scoped to this if block
		fmt.Println("inside:", data == "", err)
	}

	fmt.Println("outside:", data == "", err) // outer err was never set
}
```

```output
inside: true db down
outside: true <nil>
```

Follow it step by step. `data` and `err` are created at the top of `main`. Inside the `if`, `:=` creates **two more** variables with the same names, and the error goes into those. At the closing brace they disappear. The outer `err` was never touched, so it's still `nil` and the program thinks everything is fine.

The error is lost. The fix is to assign, not declare: `data, err = load()`.

**Ways to avoid shadowing bugs:**

- Inside a nested block, ask: "do I want a new variable, or do I want to set an existing one?" Use `=` for the second.
- Keep functions short and return early (`if err != nil { return err }`). Then there is rarely an outer variable to shadow.
- A linter (`go vet` with the `shadow` analyzer, or `golangci-lint`) can report shadowed variables. Plain `go vet` does not check this by default.

**Shadowing predeclared names** is also legal and confusing. `len := 3`, `new := …`, `copy := …` or a parameter named `string` hides the built-in for the rest of that scope:

```go
package main

import "fmt"

func main() {
	len := 3
	fmt.Println(len)
	// fmt.Println(len("abc")) would now fail: len is an int, not a function
}
```

```output
3
```

Predeclared identifiers (`int`, `true`, `nil`, `len`, `append`, `error`…) are not keywords, so the compiler allows reusing them. Don't.

## 2.4 Multiple assignment and the blank identifier

A **tuple assignment** assigns several values in one statement: `a, b = b, a`. The number of values must match the number of targets, or the right side must be a single call returning that many results, or one of the **comma-ok** forms (map lookup, type assertion, channel receive).

It runs in two phases. First, all operands on the right, and any index expressions and pointer dereferences on the left, are evaluated. Then the assignments happen from left to right. That is why a swap needs no temporary variable.

The **blank identifier** `_` can stand in for any target. The value is evaluated and discarded, and no variable is created. It's needed because an unused local variable is a compile error:

```go
package main

import "fmt"

func main() {
	a, b := 1, 2
	a, b = b, a // swap: no temp variable needed
	fmt.Println(a, b)

	x, y := 3, 4
	x, y = y, x+y // right side is fully evaluated first: (4, 7)
	fmt.Println(x, y)

	_, second := pair()
	fmt.Println(second)
}

func pair() (int, string) { return 7, "seven" }
```

```output
2 1
4 7
seven
```

- Besides discarding results (`_, err := f()`), `_` is used to import a package for its side effects (`import _ "pkg"`) and for a compile-time interface check (Chapter 8).
- Ignoring an `error` with `_` is legal but almost always wrong in real code.

## 2.5 Constants

A **constant** is a value the compiler can compute: a literal, another constant, or an expression built from those. Results of ordinary function calls don't qualify, so `const now = time.Now()` doesn't compile. (`len` of a constant string and conversions such as `time.Duration(5)` do.)

Constants are either **typed** or **untyped**. `const limit = 10` is untyped: it has a kind (integer) and an exact value, but no type until the context supplies one. An untyped constant can be used wherever its value is **representable** in the required type: an integer must fit exactly, while a floating-point value is rounded to the type's precision. `math.Pi` can therefore initialise both a `float32` and a `float64`, and `var b byte = 300` is a compile error because 300 isn't representable in a `byte`.

In the program, `1 << 100` means 2 to the power 100, and `>> 98` divides by 2 to the power 98. `time.Second` is a constant from the `time` package:

```go
package main

import (
	"fmt"
	"math"
	"time"
)

const big = 1 << 100 // far bigger than any integer type: fine, it's untyped

const timeout = 5 * time.Second // typed: time.Duration

func main() {
	fmt.Println(big >> 98)
	var f32 float32 = math.Pi // untyped float constant fits float32: no conversion
	var f64 float64 = math.Pi
	fmt.Println(f32, f64)
	fmt.Println(timeout, timeout.Milliseconds())
}
```

```output
4
3.1415927 3.141592653589793
5s 5000
```

**The rules:**

- `const` values are fixed at compile time. Only booleans, numbers (including runes) and strings can be constants. There are no constant slices, maps or structs.
- Untyped constants have arbitrary precision (at least 256 bits). That is why `1 << 100` is legal as long as the final use fits.
- A **typed** constant (`const n int64 = 5` or `5 * time.Second`) behaves like a value of that type and needs conversions like any other value.
- Constant expressions are evaluated at compile time, and overflow is a compile error.

**When to use typed vs untyped:** leave constants untyped (the default) unless the type carries meaning. `time.Second`-based durations, enum types (section 2.6) and API values with a specific type are good reasons to type them.

> **Trap:** untyped integer constants divide as integers. `const total = 10` then `float64(total / 4)` is `2`, not `2.5`, because `10 / 4` is evaluated as an integer constant expression first. Write `total / 4.0`.

## 2.6 `iota`: enumerations

An **enumeration** is a type whose values are a fixed set of named constants. Go has no `enum` construct. The idiom is a defined integer type plus a `const` group.

**`iota`** is a predeclared untyped integer constant whose value is the index of the current line (constant specification) within its `const ( … )` group, starting at 0. Combined with the rule that a line without an expression repeats the previous one, a single `= iota` numbers the whole group.

The program below shows three uses. Read them one at a time:

1. **`Status`**: a normal enum counting 0, 1, 2, 3. Its `String()` method tells `Println` which text to show instead of the number (methods are in Chapter 7).
2. **`KB`, `MB`, `GB`**: `iota` used inside a calculation.
3. **`Perm`**: each value is a single bit (1, 2, 4), so several permissions can be combined in one number. `|` combines them, and `&` checks whether one is present.

```go
package main

import "fmt"

type Status int

const (
	StatusUnknown Status = iota // 0: the zero value means "not set"
	StatusPending               // 1: the expression and type repeat implicitly
	StatusPaid                  // 2
	StatusFailed                // 3
)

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

const (
	_  = iota             // skip 0
	KB = 1 << (10 * iota) // 1 << 10
	MB                    // 1 << 20
	GB                    // 1 << 30
)

type Perm uint8

const (
	Read  Perm = 1 << iota // 1
	Write                  // 2
	Exec                   // 4
)

func main() {
	var s Status
	fmt.Println(s, StatusPaid, int(StatusFailed))
	fmt.Println(KB, MB, GB)
	p := Read | Exec
	fmt.Println(p, p&Write != 0, p&Exec != 0)
}
```

```output
unknown paid 3
1024 1048576 1073741824
5 false true
```

**How `iota` works:**

- `iota` counts **lines**, not names: two names on one line get the same value.
- The repeated line carries the previous line's **type** as well as its expression. That is how `StatusPending` gets type `Status`.
- `iota` resets to 0 in every new `const` block.
- `_` skips a value.

**Practices worth knowing in interviews:**

- Give enums their own type (`type Status int`) so a plain `int` can't be passed by mistake without a conversion.
- Make the zero value mean "unknown" or "unset". A forgotten field then reads as `StatusUnknown`, not as a valid state like `Pending`.
- Add a `String()` method so values print readably. The `stringer` tool (usually run by `go generate`, which executes commands written in source comments) can write it for you.
- Go enums are not closed: `Status(42)` compiles. Validate values that come from outside (JSON, database).
- Never store `iota` numbers in a database or API if the order might change. Inserting a constant in the middle renumbers everything after it. Store strings or explicit numbers.

## 2.7 Defined types and aliases

Every type has an **underlying type**. For predeclared types (`float64`) and type literals (`[]int`, `struct{…}`), it is the type itself. For a type declared from another type, it is that type's underlying type.

- `type Celsius float64` is a **type definition**. It creates a new **named type**, different from every other type, whose underlying type is `float64`. Its representation is the same, but the types don't mix: passing a `Celsius` where a `Rupees` is expected doesn't compile, even though both are floats.
- `type Temp = float64` is an **alias declaration**. It creates no type, only a second name for the same one.

Whether a value can be stored in a variable without a conversion is decided by **assignability**. The cases that matter in practice:

- The types are identical.
- The underlying types are identical and at least one side is not a named type. So a `[]int` can be assigned to a variable of type `IDs`, declared as `type IDs []int`.
- The target is an interface that the value implements (Chapter 8).
- The value is `nil`, and the target is a pointer, slice, map, channel, function or interface.
- The value is an untyped constant representable in the target type.

In every other case you need a conversion:

```go
package main

import "fmt"

type Celsius float64 // a new, distinct type with float64 as its underlying type
type Temp = float64  // an alias: just another name for float64

func (c Celsius) String() string { return fmt.Sprintf("%.1f°C", float64(c)) }

func main() {
	var c Celsius = 36.6
	var f float64 = 20
	var t Temp = f // no conversion: Temp IS float64
	c = Celsius(f) // conversion needed: different types
	fmt.Println(c, t)
	fmt.Printf("%T %T\n", c, t)
}
```

```output
20.0°C 20
main.Celsius float64
```

| | `type Celsius float64` (defined type) | `type Temp = float64` (alias) |
|---|---|---|
| New type? | Yes, distinct from `float64` | No, identical to `float64` |
| Assign from `float64` | Needs `Celsius(x)` | Direct |
| Can add methods | Yes | No (unless it aliases a type from the same package) |
| `%T` prints | `main.Celsius` | `float64` |

**When to use:** defined types for domain meaning and safety (`UserID`, `Paise`, `Celsius`), and to attach methods. Aliases mainly for gradual refactoring, when moving a type between packages without breaking callers. `byte` and `rune` are built-in aliases. Since Go 1.24, aliases can also take type parameters (Chapter 10): `type Set[T comparable] = map[T]struct{}`.

A defined type gets the operators of its **underlying type** (`Celsius` values can be added and compared), but **not** the methods of the original named type.

## 2.8 Under the hood

The **stack** is per-goroutine memory holding the local variables of active function calls, released as each call returns. The **heap** is memory for values that outlive the call that created them, reclaimed by the garbage collector. The compiler decides which one each variable uses.

- **`var`, `:=` and `new` don't decide where memory lives.** (`new(T)` creates a variable and returns its address, Chapter 4.) The compiler's escape analysis does. A local variable stays on the goroutine's stack unless it might be used after the function returns (for example, you return its address); then it is moved to the heap. See Chapter 14.
- **Constants take no memory** at run time. They are substituted into the code at compile time. This is also why you can't take the address of a constant (`&KB` is a compile error).
- **Package-level variables** are initialised before `main` runs, in dependency order: if `a = b + 1`, `b` is initialised first, regardless of the order in the file. Then `init()` functions run (Chapter 11).

## Interview questions

<details>
<summary>What is the difference between <code>var x = 5</code> and <code>x := 5</code>?</summary>

Both declare an `int` with value 5. `:=` is only allowed inside functions and requires at least one new variable on the left; `var` works anywhere, and can declare a variable with its zero value or with an explicit type. Inside functions, `:=` is the usual choice when there's an initial value; `var` is preferred for zero-value starts and package-level variables.
</details>

<details>
<summary>Can you use <code>:=</code> to assign to an existing variable?</summary>

Partly. With multiple variables, `:=` reuses any that already exist **in the same scope**, as long as at least one variable on the left is new. A variable from an **outer** scope is not reused: a new one is created and shadows it.
</details>

<details>
<summary>What is shadowing, and how does it cause bugs?</summary>

Declaring a name in an inner block that already exists in an outer block. The inner name hides the outer one. The classic bug: `if … { result, err := f() }` creates new `result` and `err` inside the block, so the outer `err` stays `nil` and the error is silently lost. Use `=` to assign to the outer variables, keep functions short, and use the `shadow` linter.
</details>

<details>
<summary>What does <code>iota</code> do?</summary>

A counter used inside a `const` block: 0 on the first line, +1 on each following line, reset in each new block. Lines without an expression repeat the previous expression with the new `iota`. Used for enums, bit flags (`1 << iota`) and size units (`1 << (10 * iota)`).
</details>

<details>
<summary>What is an untyped constant?</summary>

A constant without an explicit type, like `const n = 10`. It has arbitrary precision and gets its type from the context where it is used, or its default type (`int`, `float64`, `rune`, `string`…) if the context doesn't decide. That is why `math.Pi` works as both `float32` and `float64`.
</details>

<details>
<summary>Difference between <code>type A int</code> and <code>type A = int</code>?</summary>

The first defines a new type with `int` as its underlying type: values need conversions to and from `int`, and you can attach methods. The second is an alias: `A` and `int` are the same type, fully interchangeable.
</details>

<details>
<summary>How do you implement an enum in Go, and what are its limits?</summary>

A defined type plus a `const` block with `iota`, usually with a `String()` method. Limits: the set isn't closed (any integer can be converted to the type), there's no built-in exhaustiveness check in `switch`, and the numbers change if you reorder constants, so don't persist them.
</details>

## Predict the output

**Puzzle 1**

```go
package main

import "fmt"

const (
	A = iota * 10
	B
	_
	D
	E, F = iota, iota + 100
)

func main() {
	fmt.Println(A, B, D, E, F)
}
```

<details>
<summary>Answer</summary>

```output
0 10 30 4 104
```

`iota` counts lines: A=0×10, B=1×10, `_` skips 2, D=3×10. On line 4, `E` and `F` share `iota` = 4.
</details>

**Puzzle 2**

```go
package main

import "fmt"

func main() {
	x := 1
	{
		x, y := 2, 3
		x++
		fmt.Println(x, y)
	}
	x, z := 5, 6
	fmt.Println(x, z)
}
```

<details>
<summary>Answer</summary>

```output
3 3
5 6
```

Inside the braces, `x, y := 2, 3` creates a **new** `x` (the outer one is in a different scope). Outside, `x, z := 5, 6` is in the same scope as the original `x`, so it reuses it and only `z` is new.
</details>

**Puzzle 3**

```go
package main

import "fmt"

const total = 10
const totalF = 10.0

func main() {
	var a float64 = total / 4
	var b float64 = totalF / 4
	fmt.Println(a, b)
}
```

<details>
<summary>Answer</summary>

```output
2 2.5
```

`total / 4` is an untyped **integer** constant expression, so it divides as integers (2) before becoming a `float64`. `10.0` is an untyped floating-point constant, so the division keeps the fraction.
</details>

**Puzzle 4**

```go
package main

import "fmt"

func main() {
	i := 0
	s := []int{10, 20, 30}
	i, s[i] = 2, 99
	fmt.Println(i, s)
}
```

<details>
<summary>Answer</summary>

```output
2 [99 20 30]
```

Assignment happens in two phases. First, the index expressions on the left (`s[i]` with `i` = 0) and all values on the right are evaluated. Then the assignments happen left to right. So `s[0]` gets 99, even though `i` becomes 2.
</details>
