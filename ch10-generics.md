# Chapter 10: Generics

Generics (type parameters, Go 1.18+) let you write one function or type that works for many types, while keeping compile-time type checking. Before them, Go code either duplicated functions per type or used `any` with type assertions. This chapter covers type parameters, constraints, generic types, the new generic methods in Go 1.27, iterator functions, and how generics are compiled.

## 10.1 Generic functions

A **generic function** declares **type parameters**, which stand for types supplied at each use. Its body is type-checked once, against its constraints. It can then be **instantiated** with any types that satisfy them, and the compiler may generate several machine-code versions (section 10.8).

Reading `func Filter[T any](xs []T, keep func(T) bool) []T`:

- `[T any]` is the **type parameter list**: one type parameter `T`, with the **constraint** `any`.
- `(xs []T, keep func(T) bool) []T` is an ordinary signature that uses `T` as a type. A function parameter returning `bool` is called a **predicate**.

Calling `Filter(nums, …)` with a `[]int` instantiates it with the **type argument** `int`. The compiler deduces that from the arguments, which is **type inference**. `Map` converts between element types, so it needs two type parameters:

```go
package main

import "fmt"

func Map[T, U any](xs []T, f func(T) U) []U {
	out := make([]U, 0, len(xs))
	for _, x := range xs {
		out = append(out, f(x))
	}
	return out
}

func Filter[T any](xs []T, keep func(T) bool) []T {
	var out []T
	for _, x := range xs {
		if keep(x) {
			out = append(out, x)
		}
	}
	return out
}

func main() {
	nums := []int{1, 2, 3, 4}
	squares := Map(nums, func(n int) int { return n * n }) // T=int, U=int inferred
	labels := Map(nums, func(n int) string { return fmt.Sprint("#", n) })
	evens := Filter(nums, func(n int) bool { return n%2 == 0 })
	fmt.Println(squares, labels, evens)
	fmt.Println(Map[float64, int]([]float64{1.9, 2.1}, func(f float64) int { return int(f) })) // explicit
}
```

```output
[1 4 9 16] [#1 #2 #3 #4] [2 4]
[1 2]
```

**The rules:**

- Type parameters go in square brackets before the normal parameters: `func Name[T Constraint](…)`. Several can share a constraint: `[T, U any]`.
- Every type parameter has a **constraint**: an interface describing which types are allowed and what you can do with them. `any` allows every type, and so permits only what works for all types: declaring variables, assigning, passing, taking addresses, converting to `any`. Not `==`, `<` or `+`.
- At the call site, Go usually **infers** the type arguments from the regular arguments. You write them explicitly (`Map[float64, int](…)`) when inference can't work, typically when a type parameter appears only in the result.
- Inside the function, `T` is a real type: you can declare `var zero T`, make `[]T`, `map[K]V`, and so on.

## 10.2 Constraints

A constraint has two roles. For the **caller**, it defines which type arguments are accepted: those in the constraint's type set. For the **body**, it defines which operations on `T` are legal: only those supported by **every** type in the set. The body is checked against the constraint alone, so a generic function that compiles can't fail to compile for some particular type argument (unlike C++ templates).

In a constraint, `A | B` is a **union**: the type set contains both. `~int64` is the set of all types whose **underlying type** is `int64`, including `type Paise int64`.

The program uses three constraints: one we write ourselves (`Number`), and two that come with Go, `cmp.Ordered` (types that work with `<` and `>`) and `comparable` (types that work with `==`):

```go
package main

import (
	"cmp"
	"fmt"
)

type Number interface {
	~int | ~int64 | ~float64 // a type set: these types, or any type whose underlying type is one of them
}

func Sum[T Number](xs []T) T {
	var total T
	for _, x := range xs {
		total += x // allowed: every type in the set supports +
	}
	return total
}

func MaxOf[T cmp.Ordered](a, b T) T { // cmp.Ordered: integers, floats, strings
	if a > b {
		return a
	}
	return b
}

func Index[T comparable](xs []T, v T) int { // comparable: supports == and !=
	for i, x := range xs {
		if x == v {
			return i
		}
	}
	return -1
}

type Paise int64 // underlying type int64: matches ~int64

func main() {
	fmt.Println(Sum([]int{1, 2, 3}), Sum([]float64{0.5, 0.25}), Sum([]Paise{100, 250}))
	fmt.Println(MaxOf("go", "java"), MaxOf(3, 7))
	fmt.Println(Index([]string{"a", "b"}, "b"))
}
```

```output
6 0.75 350
java 7
1
```

| Constraint | Allows | Use for |
|---|---|---|
| `any` | every type | containers and functions that only move values around |
| `comparable` | types that support `==` | map keys, sets, searching |
| `cmp.Ordered` | integers, floats, strings (with `~`) | sorting, min/max, binary search |
| your own `interface{ ~int \| ~float64 }` | the listed type set | arithmetic over numbers |
| an interface with methods | types having those methods | calling methods on `T` |

- A constraint is an **interface**. Besides methods, it can list a **type set** with `|`.
- `~T` means "any type whose **underlying type** is `T`". Without the tilde, `Paise` (underlying `int64`) would not match `int64`:

```go
package main

import "fmt"

type Strict interface{ int64 }

func Double[T Strict](x T) T { return x * 2 }

type Paise int64

func main() {
	fmt.Println(Double(Paise(5)))
}
```

```output
compile error
Paise does not satisfy Strict
```

- Interfaces that contain type sets (`int | float64`) can **only be used as constraints**, not as the type of a variable or parameter.
- A constraint can combine methods and types: `interface{ ~int; String() string }`.
- Since Go 1.20, `comparable` is also satisfied by interface types like `any`. That compiles, but `==` can then **panic at run time** if the dynamic values aren't comparable (puzzle 2).

**Where constraints come from:** the standard `cmp` package (`cmp.Ordered`, `cmp.Compare`), and `golang.org/x/exp/constraints` (`Integer`, `Float`, `Signed`) if you need finer sets. Define your own small ones like `Number` above.

## 10.3 Generic types

A **generic type** declares type parameters after its name: `type Stack[T any] struct { … }`. `Stack` by itself is not a type; it becomes one when instantiated, as in `Stack[string]`. The compiler then checks every use against `string`, so no assertions are needed when values come out.

A **stack** is a last-in, first-out collection. `Pop` returns `(T, bool)`, the comma-ok convention, because no value of an arbitrary `T` could signal "empty":

```go
package main

import "fmt"

type Stack[T any] struct {
	items []T
}

func (s *Stack[T]) Push(v T) { s.items = append(s.items, v) }

func (s *Stack[T]) Pop() (T, bool) {
	var zero T // the zero value of whatever T is
	if len(s.items) == 0 {
		return zero, false
	}
	v := s.items[len(s.items)-1]
	s.items = s.items[:len(s.items)-1]
	return v, true
}

type Set[T comparable] map[T]struct{}

func (s Set[T]) Add(v T)      { s[v] = struct{}{} }
func (s Set[T]) Has(v T) bool { _, ok := s[v]; return ok }

type Pair[K comparable, V any] struct {
	Key K
	Val V
}

func main() {
	var st Stack[string] // instantiate with a type argument
	st.Push("a")
	st.Push("b")
	v, _ := st.Pop()
	_, ok := (&Stack[int]{}).Pop()
	fmt.Println(v, ok)

	s := Set[int]{}
	s.Add(3)
	fmt.Println(s.Has(3), s.Has(4))

	p := Pair[string, int]{"age", 21}
	fmt.Printf("%+v %T\n", p, p)
}
```

```output
b false
true false
{Key:age Val:21} main.Pair[string,int]
```

**The rules:**

- A generic type is **instantiated** with type arguments before use: `Stack[string]`, `Set[int]`. Each instantiation is a different type: a `Stack[int]` can't be assigned to a `Stack[string]`.
- Methods on a generic type repeat the type parameters in the receiver (`func (s *Stack[T]) Push`), without constraints.
- `var zero T` is the standard way to return "nothing" of type `T`. `*new(T)` gives the same value in one expression, but `var zero T` is clearer.
- Type inference works for function calls, not for composite types: you must write `Stack[string]{}` in full.

## 10.4 Generic methods (Go 1.27)

Until Go 1.27, a method could only use its receiver's type parameters; it couldn't declare **new** ones. Go 1.27 allows that:

```go
package main

import (
	"fmt"
	"strconv"
)

type Box[T any] struct{ v T }

// Map declares its own type parameter U, in addition to the receiver's T.
func (b Box[T]) Map[U any](f func(T) U) Box[U] {
	return Box[U]{f(b.v)}
}

func main() {
	b := Box[int]{21}
	s := b.Map(func(n int) string { return "#" + strconv.Itoa(n*2) })
	fmt.Printf("%v %T\n", s.v, s)
}
```

```output
#42 main.Box[string]
```

Before 1.27, `Map` had to be a top-level function: `func MapBox[T, U any](b Box[T], f func(T) U) Box[U]`. With generic methods, fluent APIs like `result.Map(…).Filter(…)` are possible. Code written for older Go versions (and most current libraries) still uses top-level generic functions, so you'll see both styles.

**The limit: generic methods and interfaces don't mix.** An interface can't declare a method with type parameters (`interface method must have no type parameters`), and a generic method never satisfies an interface method, even if one instantiation would match. An interface call finds its method through a table at run time, and the compiler can't fill a table with every possible instantiation.

## 10.5 Iterator functions (range over func)

An **iterator** in Go is a function that passes the successive elements of a sequence to a callback, conventionally named `yield`. This is a **push** design: the iterator drives, calling `yield(v)` once per element, and the loop body is what gets called. Values are produced lazily, one per call, so a sequence can be huge or infinite. The package `iter` names the function types: `iter.Seq[int]` is a generic type instantiated with `int`, short for `func(yield func(int) bool)`. (`iter.Pull` converts one into a **pull** iterator, with a `next()` function like Java's `Iterator`.)

Since Go 1.23, `range` also works over functions of these shapes:

```go
func(yield func() bool)
func(yield func(V) bool)       // iter.Seq[V]
func(yield func(K, V) bool)    // iter.Seq2[K, V]
```

```go
package main

import (
	"fmt"
	"iter"
)

func Countdown(n int) iter.Seq[int] {
	return func(yield func(int) bool) {
		for i := n; i > 0; i-- {
			if !yield(i) { // the loop body ran 'break': stop producing
				return
			}
		}
	}
}

func main() {
	for v := range Countdown(5) {
		if v == 2 {
			break
		}
		fmt.Print(v, " ")
	}
	fmt.Println()
}
```

```output
5 4 3 
```

**How it works:** the compiler turns the loop body into the `yield` function. Each `yield(v)` runs the body once. If the body executes `break` (or `return`), `yield` returns `false`, and the iterator must stop. (The compiler can usually inline these calls.) Ignoring that `false` and calling `yield` again causes a run-time panic.

**When to use:** to expose a sequence from your own type (a tree's nodes, rows from a cursor, pages from an API) without building a whole slice in memory. The standard library uses it: `maps.Keys`, `maps.Values`, `slices.All`, `slices.Backward`, `strings.SplitSeq`. For ordinary loops over data you already hold, a plain slice is simpler.

## 10.6 Generics in the standard library

You already used several in earlier chapters:

| API | Example |
|---|---|
| `slices` | `slices.Sort`, `slices.Index`, `slices.Contains`, `slices.SortFunc` (Chapter 5) |
| `maps` | `maps.Keys`, `maps.Clone`, `maps.Equal` |
| `cmp` | `cmp.Compare`, `cmp.Or` (first non-zero value: great for defaults) |
| `iter` | `iter.Seq[V]`, `iter.Seq2[K, V]` (section 10.5) |
| `sync` | `sync.OnceValue(f)`, `sync.OnceValues(f)` (Chapter 13) |
| `sync/atomic` | `atomic.Pointer[T]` (Chapter 13) |
| `errors` | `errors.AsType[E]` (Chapter 9) |
| `unique` | `unique.Make[T]` (interning) |

```go
package main

import (
	"cmp"
	"fmt"
	"os"
)

func main() {
	port := cmp.Or(os.Getenv("PORT_THAT_IS_NOT_SET"), "8080") // first non-zero value
	fmt.Println(port, cmp.Compare(2, 5), max("go", "java"))
}
```

```output
8080 -1 java
```

## 10.7 When to use generics, and when not to

**Use generics for:**

- **Data structures** that hold any type: stacks, queues, sets, LRU caches, ordered maps, ring buffers.
- **Functions over collections** whose logic doesn't depend on the element type: map/filter/reduce, chunking, deduplication, `Keys`.
- **Type-safe wrappers** that used to need `any`: a generic `Cache[K, V]`, a typed `Result[T]`, a worker pool `Pool[Job, Result]`.
- **Removing duplicate code** you've actually written two or three times for different types.

**Don't use generics when:**

- **An interface does the job.** If your function just calls methods (`w.Write`, `r.Read`), take an interface: `func Save(w io.Writer)`, not `func Save[W io.Writer](w W)`. The Go team's rule of thumb: if you're calling methods on a value, use an interface; if you're writing the same code for different types, use type parameters.
- **There's only one type.** Don't write `func Process[T any]` when only `Order` will ever be passed.
- **It makes code harder to read.** Several nested type parameters and constraint interfaces cost more than a little duplication.

## 10.8 Under the hood: how generics are compiled

Languages implement generics in two classic ways:

- **Full specialisation (monomorphisation), as in C++ and Rust:** separate machine code for every type argument. Fastest code, but bigger binaries and slower compiles.
- **Boxing / type erasure, as in Java:** one copy of the code working on references; type arguments disappear at run time (`List<Integer>` boxes every int).

Go uses a middle path called **GC-shape stenciling with dictionaries**:

- Instantiations whose type arguments have the same **GC shape** (same size, alignment and pointer layout, as seen by the garbage collector) **share one compiled copy** of the function. **All pointer types have the same shape**, so `F[*User]` and `F[*Order]` share code; `F[int]` and `F[string]` get separate copies.
- The shared code receives a hidden **dictionary** argument describing the actual types: their type descriptors, and how to call methods or create values of them.
- **Consequence for performance:** for value types like `int` or `float64`, generic code is about as fast as handwritten code. For pointer and interface type arguments, method calls on `T` go through the dictionary, an indirect call similar to an interface method call, so generic code may be **no faster than interfaces** and can block inlining. Measure with benchmarks before assuming generics speed things up.
- **Unlike Java, there's no type erasure**: a `[]int` in generic code is a real `[]int` with no boxing, and `%T` prints `main.Pair[string,int]` at run time.

## Interview questions

<details>
<summary>When were generics added to Go, and what problem do they solve?</summary>

Go 1.18 (2022). They let one function or type work for many types with compile-time type safety, replacing code duplication or `interface{}` plus type assertions (which moved errors to run time and caused allocations).
</details>

<details>
<summary>What is a constraint? What do <code>any</code>, <code>comparable</code> and <code>cmp.Ordered</code> mean?</summary>

A constraint is an interface that limits which types a type parameter accepts and what operations are allowed on it. `any` accepts all types but allows no operators; `comparable` allows `==` and `!=`; `cmp.Ordered` allows `<`, `>` and so on, for integers, floats and strings.
</details>

<details>
<summary>What does <code>~</code> mean in a constraint?</summary>

`~int` means every type whose underlying type is `int`, including defined types like `type UserID int`. Without the tilde, only `int` itself matches.
</details>

<details>
<summary>Generics or interfaces: how do you choose?</summary>

If the code calls methods on the value, use an interface: that's what interfaces are for. If the code does the same thing to values of different types without depending on their methods (containers, collection algorithms), use generics.
</details>

<details>
<summary>How does Go compile generic code? Is it like Java or C++?</summary>

Neither exactly. Go uses GC-shape stenciling: one copy of the code per GC shape (all pointer types share one), plus a hidden dictionary argument with type information. Value types like `int` get their own fast copies; pointer types share code, and method calls on them go through the dictionary. Unlike Java, there's no type erasure or boxing.
</details>

<details>
<summary>Why do you sometimes have to write type arguments explicitly?</summary>

Go infers type parameters from the function's regular arguments. If a type parameter appears only in the result (`func Zero[T any]() T`) or can't be deduced otherwise, you must write it: `Zero[int]()`.
</details>

<details>
<summary>Can methods have their own type parameters?</summary>

Since Go 1.27, yes: `func (b Box[T]) Map[U any](f func(T) U) Box[U]`. Such a method can't be part of an interface or satisfy one. Before that, methods could use only the receiver type's parameters, so such operations had to be top-level functions.
</details>

<details>
<summary>What is a range-over-func iterator?</summary>

Since Go 1.23, `range` accepts functions of the form `func(yield func(V) bool)` (`iter.Seq`) or with two values (`iter.Seq2`). The loop body becomes the `yield` callback; when the body breaks, `yield` returns `false` and the iterator must stop. It lets types expose sequences lazily without building a slice.
</details>

<details>
<summary>Can <code>comparable</code> cause a run-time panic?</summary>

Yes. Since Go 1.20, interface types like `any` satisfy `comparable`. If `T` is `any` and the dynamic values are slices or maps, `==` panics at run time.
</details>

## Predict the output

**Puzzle 1**

```go
package main

import "fmt"

func Last[T any](xs []T) T {
	var zero T
	if len(xs) == 0 {
		return zero
	}
	return xs[len(xs)-1]
}

func main() {
	fmt.Printf("%q %v %v\n", Last([]string{}), Last([]*int{}), Last([]bool{true, false}))
}
```

<details>
<summary>Answer</summary>

```output
"" <nil> false
```

For an empty slice, `Last` returns the zero value of `T`: `""` for string, `nil` for `*int`. For the last call it returns the last element, `false`.
</details>

**Puzzle 2**

```go
package main

import "fmt"

func Equal[T comparable](a, b T) bool { return a == b }

func main() {
	fmt.Println(Equal(1, 1), Equal("a", "b"))
	var x, y any = 1, 1
	fmt.Println(Equal(x, y))
	var s, t any = []int{1}, []int{1}
	fmt.Println(Equal(s, t))
}
```

<details>
<summary>Answer</summary>

```output
true false
true
panic: runtime error: comparing uncomparable type []int
...
```

`any` satisfies `comparable` (Go 1.20+), so `Equal[any]` compiles. Comparing two `any` values holding `int`s works, but when they hold slices, `==` panics at run time, just like comparing interfaces directly (Chapter 8).
</details>

**Puzzle 3**

```go
package main

import "fmt"

type Celsius float64

type Float interface{ ~float32 | ~float64 }

func Avg[T Float](xs ...T) T {
	var sum T
	for _, x := range xs {
		sum += x
	}
	return sum / T(len(xs))
}

func main() {
	a := Avg(Celsius(30), Celsius(31))
	fmt.Printf("%v %T\n", a, a)
	b := Avg[float32](1, 2)
	fmt.Printf("%v %T\n", b, b)
}
```

<details>
<summary>Answer</summary>

```output
30.5 main.Celsius
1.5 float32
```

`~float64` lets `Celsius` in, and the result keeps the type `Celsius`: generics preserve the exact type, unlike converting to `float64` and back. `T(len(xs))` converts the `int` length to `T`, which is allowed because every type in the set is numeric. In the second call the explicit `[float32]` makes the untyped constants `1` and `2` into `float32` values.
</details>
