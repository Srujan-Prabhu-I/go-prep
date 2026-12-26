# Chapter 3: Control Flow

Go has only three control structures: `if`, `for` and `switch` (plus `select` for channels, covered in Chapter 12). There is no `while`, no `do-while` and no ternary operator. This chapter covers each one, along with the traps around `range`, loop variables and `break`.

Conditions in Go must be of type `bool`; there is no "truthy" conversion from numbers, strings or pointers. Every one of these statements forms its own implicit block, so variables declared in its header are scoped to it (Chapter 2).

## 3.1 `if`

An `if` statement evaluates a boolean expression and executes one of its branches. Its general form has an optional **init statement** before the condition, separated by a semicolon:

`if n, err := strconv.Atoi(input); err != nil { … } else if … { … } else { … }`

The init statement runs first, once. Variables it declares are in scope for the condition and for **all** branches, and go out of scope when the statement ends:

```go
package main

import (
	"fmt"
	"strconv"
)

func main() {
	input := "42x"

	if n, err := strconv.Atoi(input); err != nil {
		fmt.Println("bad number:", err)
	} else if n > 10 {
		fmt.Println("big", n)
	} else {
		fmt.Println("small", n)
	}
	// n and err don't exist here
}
```

```output
bad number: strconv.Atoi: parsing "42x": invalid syntax
```

`"42x"` isn't a number, so `Atoi` returned an error, the first branch ran and the others were skipped.

**The rules:**

- No parentheses around the condition; braces are always required, even for one line.
- The condition must be a `bool`. `if n` with an integer `n` does not compile.
- An **init statement** before the condition (`if v, err := f(); err != nil`) declares variables that exist in the `if`, every `else if` and the `else`, and nowhere else.

**When to use the init form:** when a value is needed only for this check, especially `err` and map lookups (`if v, ok := m[key]; ok`, where `ok` says whether the key exists, Chapter 5). It keeps the variable's scope as small as possible.

**Idiomatic shape: return early.** Go code handles the error or edge case first and returns, so the main path isn't nested inside `else` blocks:

```go
func process(id string) error {
	user, err := find(id)
	if err != nil {
		return err
	}
	if !user.Active {
		return ErrInactive
	}
	// main logic here, not indented
	return nil
}
```

When an `if` block ends with `return`, leave out the `else`: the code after the `if` already is the else path. Linters flag `if … { return } else { … }`.

## 3.2 `for`: the only loop

`for` is Go's only loop statement. Its general form has three clauses, `for init; condition; post { }`: `init` runs once, `condition` is checked before every iteration, and `post` runs after every iteration, including ones ended by `continue`. Leaving parts out, or using `range`, gives the other forms:

| Shape | Meaning |
|---|---|
| `for i := 0; i < 3; i++ { }` | start at 0; keep going while `i < 3`; add 1 after each round |
| `for n < 100 { }` | repeat while this is true (what Java calls `while`) |
| `for i := range 3 { }` | repeat 3 times, with `i` = 0, 1, 2 |
| `for { }` | repeat forever, until `break` or `return` |

`n *= 3` is a compound assignment, equivalent to `n = n * 3`. All four forms:

```go
package main

import "fmt"

func main() {
	for i := 0; i < 3; i++ { // classic three-part loop
		fmt.Print(i, " ")
	}
	fmt.Println()

	n := 1
	for n < 100 { // "while" loop: condition only
		n *= 3
	}
	fmt.Println(n)

	for i := range 3 { // range over an integer (Go 1.22+): 0, 1, 2
		fmt.Print(i, " ")
	}
	fmt.Println()

	count := 0
	for { // infinite loop: exit with break or return
		count++
		if count == 5 {
			break
		}
	}
	fmt.Println(count)
}
```

```output
0 1 2 
243
0 1 2 
5
```

### `range`

A **`range` clause** iterates over the elements of a value: `for i, v := range x`. `x` is evaluated once, before the loop. On each iteration the **iteration values** are assigned to the variables on the left; their meaning depends on the type of `x` (table below). For a slice they are the index and a **copy** of the element. The second variable may be omitted, and `_` discards the first.

`range` iterates over slices, arrays, strings, maps, channels, integers and iterator functions.

```go
package main

import "fmt"

func main() {
	nums := []int{10, 20, 30}
	for i, v := range nums {
		fmt.Print(i, "=", v, " ")
	}
	fmt.Println()

	for i := range nums { // index only
		nums[i] *= 2
	}
	fmt.Println(nums)

	for _, r := range "héllo" { // string: runes, not bytes
		fmt.Printf("%c", r)
	}
	fmt.Println()

	ages := map[string]int{"asha": 21}
	for name, age := range ages { // map: order is random
		fmt.Println(name, age)
	}
}
```

```output
0=10 1=20 2=30 
[20 40 60]
héllo
asha 21
```

| Ranging over | First value | Second value |
|---|---|---|
| slice, array, pointer to array | index | copy of the element |
| string | byte index where the rune starts | the rune (Chapter 6) |
| map | key | value (order is random) |
| channel | each received value (only one variable) | — |
| integer `n` | 0 … n−1 | — |
| function iterator | values passed to `yield` (Chapter 10) | — |

### Range traps

The first three follow from two facts: `v` is a copy, and the range expression is evaluated once. The fourth is specific to maps.

**1. The value is a copy.** Changing `v` doesn't change the slice:

```go
package main

import "fmt"

type item struct{ qty int }

func main() {
	items := []item{{1}, {2}}
	for _, it := range items {
		it.qty *= 10 // modifies the copy
	}
	fmt.Println(items)

	for i := range items {
		items[i].qty *= 10 // modifies the element
	}
	fmt.Println(items)
}
```

```output
[{1} {2}]
[{10} {20}]
```

Copying also costs time for large structs. For a slice of big structs, range over the index, or store pointers.

**2. The range expression is evaluated once,** before the loop starts. `append(s, x)` returns the slice with `x` added (Chapter 5). Doing that to `s` inside the loop doesn't make the loop longer:

```go
package main

import "fmt"

func main() {
	s := []int{1, 2, 3}
	for _, v := range s {
		s = append(s, v*10)
	}
	fmt.Println(s)
}
```

```output
[1 2 3 10 20 30]
```

**3. Ranging over an array copies the whole array** (an array is a value, Chapter 5). Range over a slice of it (`arr[:]`) or a pointer (`&arr`) to avoid the copy.

**4. Map iteration order is random,** and it changes between runs on purpose. If you need sorted output, sort the keys. `maps.Keys` yields the keys, and `slices.Sorted` collects them into a sorted slice:

```go
package main

import (
	"fmt"
	"maps"
	"slices"
)

func main() {
	stock := map[string]int{"pen": 3, "book": 1, "bag": 2}
	for _, k := range slices.Sorted(maps.Keys(stock)) {
		fmt.Println(k, stock[k])
	}
}
```

```output
bag 2
book 1
pen 3
```

Deleting map entries during range is safe: a deleted entry not yet reached won't be produced. Adding entries during range is allowed, but a new entry may or may not be visited.

### The loop variable is new on every iteration (Go 1.22+)

In `for i := …`, is there one variable `i` for the whole loop, or a new one per iteration? The difference is observable only if something keeps a reference to `i` beyond its iteration: a **closure** (a function value that refers to variables of the enclosing function, Chapter 4), a goroutine, or a stored `&i`. The program below stores three closures and calls them after the loop:

```go
package main

import "fmt"

func main() {
	var prints []func()
	for i := 0; i < 3; i++ {
		prints = append(prints, func() { fmt.Print(i, " ") })
	}
	for _, p := range prints {
		p()
	}
	fmt.Println()
}
```

```output
0 1 2 
```

Since Go 1.22, each iteration of a `for` loop gets its **own** copy of the loop variables, so closures and goroutines that capture `i` see the value from their own iteration. (The new `i` starts as a copy of the previous one, and `i++` then runs on the new one.) Before Go 1.22, all iterations shared one variable, and this program printed `3 3 3`. That was one of the most famous Go bugs, especially with `go func() { use(i) }()` inside loops, which starts an anonymous function as a goroutine.

The new behaviour applies to modules whose `go.mod` says `go 1.22` or later. You will still see `i := i` inside loops in older code: it was the workaround, and it is no longer needed.

## 3.3 `break`, `continue` and labels

`break` terminates a statement and `continue` starts the next iteration. Without a label, each applies to the innermost enclosing statement of the right kind. A **label** (`outer:`) names a `for`, `switch` or `select` statement so that `break` or `continue` can refer to an outer one.

Which statement is "innermost" differs between the two: `break` ends the innermost `for`, `switch` **or** `select`, while `continue` considers only `for`. The trap: **inside a `switch` or `select`, `break` leaves only the `switch`**, not the loop around it.

```go
package main

import "fmt"

func main() {
	for i := 0; i < 5; i++ {
		switch i {
		case 2:
			break // leaves the switch only
		}
		fmt.Print(i, " ")
	}
	fmt.Println()

outer:
	for i := 0; i < 3; i++ {
		for j := 0; j < 3; j++ {
			if j == 2 {
				continue outer // next i
			}
			if i == 2 {
				break outer // leave both loops
			}
			fmt.Printf("%d%d ", i, j)
		}
	}
	fmt.Println()
}
```

```output
0 1 2 3 4 
00 01 10 11 
```

**When to use labels:** nested loops, and loops containing a `switch` or `select` (very common in worker goroutines: `for { select { … } }`). A label is placed on the statement and named in `break label` or `continue label`. An unused label is a compile error.

## 3.4 `switch`

An **expression switch** evaluates its **tag** once, then compares it with the case expressions from top to bottom and left to right, stopping at the first equal one. Later case expressions are not evaluated. If the tag is missing it is `true`, so each case is a boolean condition. After a case body finishes, control leaves the switch; it does not fall through as in C and Java.

The program shows a tagged switch, a tagless one (`grade`), and one with an init statement and `fallthrough`, which transfers control into the next case body:

```go
package main

import "fmt"

func grade(score int) string {
	switch { // no tag: same as switch true, cases are conditions
	case score >= 90:
		return "A"
	case score >= 75:
		return "B"
	default:
		return "C"
	}
}

func main() {
	day := "sat"
	switch day {
	case "sat", "sun": // several values in one case
		fmt.Println("weekend")
	case "mon":
		fmt.Println("start")
	default:
		fmt.Println("weekday")
	}

	fmt.Println(grade(95), grade(80), grade(10))

	switch n := 3; {
	case n > 2:
		fmt.Println("n > 2")
		fallthrough // runs the NEXT case body without checking its condition
	case n > 100:
		fmt.Println("also printed")
	case n > 0:
		fmt.Println("not printed")
	}
}
```

```output
weekend
A B C
n > 2
also printed
```

**The rules:**

- One case can list several values: `case "sat", "sun":`.
- A switch with no expression (`switch { … }`) makes each case a boolean condition. It is the idiomatic replacement for long `if-else if` chains.
- `fallthrough` must be the last statement in a case. It transfers control to the next case's body **unconditionally**: the next condition is not checked. It's rarely needed.
- Case values don't have to be constants, but duplicate constant cases are compile errors.
- `default` can appear anywhere and runs only if nothing matches.
- `switch v := x.(type)` (the **type switch**) chooses by dynamic type. It is covered in Chapter 8.

**When to use switch vs if:** use `switch` for three or more branches on one value, or a chain of conditions; use `if` for one or two branches.

## 3.5 `goto`

Go has `goto label`, which jumps within one function. It may not jump over variable declarations or into a block. You'll see it occasionally in generated code and low-level parsers; in ordinary code, use loops and early returns.

## 3.6 Under the hood

- **Map iteration order is randomised on purpose.** Each `range` starts at a random position, so programs can't depend on an order the implementation doesn't promise. Code that accidentally relied on order breaks immediately in testing, not later when the map implementation changes (it did change in Go 1.24, to Swiss tables).
- **`switch` compilation:** for many integer or string constant cases, the compiler uses binary search or jump tables instead of comparing each case in turn, so a large `switch` is not slower than a map lookup.
- **Range over an integer or a slice** compiles to the same simple counting loop you'd write by hand; there's no hidden iterator object.
- **Per-iteration loop variables** are cheap. A fresh variable costs nothing extra unless a closure or goroutine captures it; only then is it allocated separately (often on the heap).

## Interview questions

<details>
<summary>Go has no <code>while</code> loop. How do you write one?</summary>

`for condition { … }` is the while loop, and `for { … }` is an infinite loop. `for` is Go's only loop keyword.
</details>

<details>
<summary>Does Go's <code>switch</code> fall through?</summary>

No. Only the matching case runs, and then the switch ends. To continue into the next case body, write `fallthrough` explicitly; it skips the next case's condition check.
</details>

<details>
<summary>Why is map iteration order random?</summary>

The language doesn't guarantee an order, and the runtime randomises the start position deliberately, so code can't silently depend on one. To iterate in order, collect and sort the keys (`slices.Sorted(maps.Keys(m))`).
</details>

<details>
<summary>What changed about loop variables in Go 1.22?</summary>

Each loop iteration now gets its own copy of the variables declared in the `for` clause. Before, one variable was shared across iterations, so closures or goroutines created in the loop all saw the final value. It applies to modules declaring `go 1.22` or later in `go.mod`.
</details>

<details>
<summary>In <code>for _, v := range s</code>, does changing <code>v</code> change the slice?</summary>

No. `v` is a copy of the element. Use the index (`s[i].field = …`) or a slice of pointers.
</details>

<details>
<summary>How do you exit an outer loop from inside a <code>select</code> or <code>switch</code>?</summary>

Put a label on the loop and use `break label`. A plain `break` inside `select` or `switch` only leaves that statement. Returning from the function is the other common option.
</details>

## Predict the output

**Puzzle 1**

```go
package main

import "fmt"

func main() {
	for i := 0; i < 4; i++ {
		switch {
		case i%2 == 0:
			continue
		case i == 3:
			break
		}
		fmt.Print(i, " ")
	}
	fmt.Println("end")
}
```

<details>
<summary>Answer</summary>

```output
1 3 end
```

`continue` inside a `switch` applies to the enclosing `for`, so even numbers are skipped. But `break` applies to the `switch` only, so `i == 3` still reaches the `Print`.
</details>

**Puzzle 2**

```go
package main

import "fmt"

func main() {
	arr := [3]int{1, 2, 3}
	for i, v := range arr {
		arr[2] = 100
		if i == 2 {
			fmt.Println(v, arr[2])
		}
	}
	sl := []int{1, 2, 3}
	for i, v := range sl {
		sl[2] = 100
		if i == 2 {
			fmt.Println(v, sl[2])
		}
	}
}
```

<details>
<summary>Answer</summary>

```output
3 100
100 100
```

Ranging over an **array** iterates over a copy made before the loop starts, so `v` still sees the old `3`. A **slice** shares its backing array, so the loop sees the change.
</details>

**Puzzle 3**

```go
package main

import "fmt"

func main() {
	x := 5
	switch {
	case x > 1:
		fmt.Print("a")
		fallthrough
	case x > 10:
		fmt.Print("b")
	case x > 3:
		fmt.Print("c")
	default:
		fmt.Print("d")
	}
	fmt.Println()
}
```

<details>
<summary>Answer</summary>

```output
ab
```

The first true case runs and `fallthrough` enters the next body without checking `x > 10`. After that, the switch ends: `x > 3` is never evaluated, even though it is true.
</details>
