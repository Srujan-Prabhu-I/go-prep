# Doubts: Chapter 4, Functions, Pointers, Closures and defer

Questions I had while reading [Chapter 4](../ch04-functions-pointers-closures-defer.md).

- [Do I need `...` both in the parameter and in the call?](#do-i-need--both-in-the-parameter-and-in-the-call)
- [The parameter is `...int`, so why is `nums` a `[]int`?](#the-parameter-is-int-so-why-is-nums-a-int)
- [Do changes inside a function reach the caller for slices, strings, structs and maps?](#do-changes-inside-a-function-reach-the-caller-for-slices-strings-structs-and-maps)
- [Is `*int` a type?](#is-int-a-type)
- [What are `*Point` and `.X` here?](#what-are-point-and-x-here)
- [Does `np = &Point{}` have zero values?](#does-np--point-have-zero-values)
- [Does `.X` work on anything, or only because the field is called `X`?](#does-x-work-on-anything-or-only-because-the-field-is-called-x)
- [What does Go do for me when I write `p.X` on a pointer?](#what-does-go-do-for-me-when-i-write-px-on-a-pointer)
- [Without pointer arithmetic, how do I move through a list or an array?](#without-pointer-arithmetic-how-do-i-move-through-a-list-or-an-array)
- [How do `new(T)` and `new(expr)` work?](#how-do-newt-and-newexpr-work)
- [Where does `new(int)` store its value?](#where-does-newint-store-its-value)
- [Do local variables not die when the function returns?](#do-local-variables-not-die-when-the-function-returns)
- [So outside the block the name is gone, but the value is still there?](#so-outside-the-block-the-name-is-gone-but-the-value-is-still-there)
- [What is a function literal, and why do `defer` and `go` need `()`?](#what-is-a-function-literal-and-why-do-defer-and-go-need-)
- [What if I remove the `"Go"` argument from the call?](#what-if-i-remove-the-go-argument-from-the-call)
- [What does `var f func()` mean?](#what-does-var-f-func-mean)
- [Does calling `f()` before assigning it panic?](#does-calling-f-before-assigning-it-panic)
- [Is a captured variable also reachable by a pointer?](#is-a-captured-variable-also-reachable-by-a-pointer)
- [Is a closure the same idea as scope and lifetime?](#is-a-closure-the-same-idea-as-scope-and-lifetime)
- [How do I read `func counter() func() int`?](#how-do-i-read-func-counter-func-int)
- [Does `return count` end the closure?](#does-return-count-end-the-closure)
- [Putting closures together: is my understanding right?](#putting-closures-together-is-my-understanding-right)
- [How does `defer` work?](#how-does-defer-work)
- [Why does `bump(s[0], s[1])` build a new slice?](#why-does-bumps0-s1-build-a-new-slice)
- [Can I get hold of that new slice?](#can-i-get-hold-of-that-new-slice)
- [Why is a struct copied completely?](#why-is-a-struct-copied-completely)
- [Is a struct passed by value too?](#is-a-struct-passed-by-value-too)
- [Why does appending inside a function not reach the caller?](#why-does-appending-inside-a-function-not-reach-the-caller)
- [Why is the length 1 in `make([]int, 1, 3)`?](#why-is-the-length-1-in-makeint-1-3)
- [Does the appended value stay in the array after the function returns?](#does-the-appended-value-stay-in-the-array-after-the-function-returns)
- [Is `s = append(s, x)` inside a function only updating the copy?](#is-s--appends-x-inside-a-function-only-updating-the-copy)
- [If the length is not updated, are the other elements lost?](#if-the-length-is-not-updated-are-the-other-elements-lost)
- [`add` returns nothing, so how does `add(nums, 20)` do anything?](#add-returns-nothing-so-how-does-addnums-20-do-anything)
- [What are the caller and the callee?](#what-are-the-caller-and-the-callee)
- [What is wrong with `defer` inside a loop?](#what-is-wrong-with-defer-inside-a-loop)
- [What does this print?](#what-does-this-print)
- [Why is there no "declared and not used" error for `add`?](#why-is-there-no-declared-and-not-used-error-for-add)
- [What version of that code does fail to compile?](#what-version-of-that-code-does-fail-to-compile)
- [Can `main` use `add` if `pair` returns only `get`?](#can-main-use-add-if-pair-returns-only-get)
- [Does it still compile if `main` never calls `add()`?](#does-it-still-compile-if-main-never-calls-add)
- [So the `add` in `pair` and the `add` in `main` are different variables?](#so-the-add-in-pair-and-the-add-in-main-are-different-variables)
- [Do calling and returning both count as using a variable?](#do-calling-and-returning-both-count-as-using-a-variable)
- [Can a deferred function change an unnamed result?](#can-a-deferred-function-change-an-unnamed-result)
- [What does the `defer` do here, if the function still returns 1?](#what-does-the-defer-do-here-if-the-function-still-returns-1)
- [So an unnamed result is saved first, but a named result can still change?](#so-an-unnamed-result-is-saved-first-but-a-named-result-can-still-change)
- [In the unnamed version, is the `x` in the `defer` a different variable?](#in-the-unnamed-version-is-the-x-in-the-defer-a-different-variable)
- [Is the zero value of `type check func(int) bool` nil?](#is-the-zero-value-of-type-check-funcint-bool-nil)
- [Under the hood: stacks, escape analysis, closures, inlining and `defer`](#under-the-hood-stacks-escape-analysis-closures-inlining-and-defer)
- [How do escape analysis and inlining work, and do captured variables go to the heap?](#how-do-escape-analysis-and-inlining-work-and-do-captured-variables-go-to-the-heap)

## Do I need `...` both in the parameter and in the call?

Yes—`...` appears in the function declaration, and you use it at the call site only when expanding a slice into separate arguments.

```go
func sum(nums ...int) int { // declaration: accepts any number of ints
    total := 0
    for _, n := range nums {
        total += n
    }
    return total
}

xs := []int{1, 2, 3}
fmt.Println(sum(xs...)) // expands the slice; prints 6
```

You can also pass individual values without `...`:

```go
fmt.Println(sum(1, 2, 3))
```

Inside `sum`, `nums` behaves like a `[]int`. The `...` on `xs` is what expands that slice into the variadic arguments.

## The parameter is `...int`, so why is `nums` a `[]int`?

`...int` means **zero or more `int` values**. Each argument is an `int`, but Go groups those values under the parameter name `nums` as a slice—so inside the function, `nums` has type `[]int`.

```go
func sum(nums ...int) {
    // nums is []int here
}

sum(2, 5, 8) // nums contains []int{2, 5, 8}
```

So `int` is the **element type**; `...` makes the parameter variadic, and the parameter itself is a slice.

Small nuance: calling `sum(xs...)` passes the existing `[]int` slice as the variadic arguments; it doesn’t necessarily create a new slice.

## Do changes inside a function reach the caller for slices, strings, structs and maps?

Not quite—Go passes **all arguments by value**, but the copied value behaves differently depending on its type:

- **Slice:** the slice value (pointer, length, capacity) is copied. Both copies may refer to the same backing array, so changing an element is visible to the caller. Reassigning the slice or appending (which may allocate a new array) does not update the caller’s slice header.
- **String:** the string value is copied. Strings are immutable, so you can’t change its bytes; assigning a new string only changes the local copy.
- **Struct:** the whole struct is copied. Changes to its fields are local unless you pass a pointer. If a field is itself a slice or map, changes to the shared underlying data may still be visible.
- **Map:** the map value is copied, but both copies refer to the same map data. Updating or deleting entries is visible to the caller; assigning a different map locally isn’t.

For example, `nums[i] = 10` can affect the caller’s slice, but `nums = anotherSlice` only changes the local slice variable.

## Is `*int` a type?

Yes. In this declaration, **`*int` is a type**: “pointer to an `int`.”

```go
var p *int
```

This declares `p` as a variable whose type is `*int`. It can hold either `nil` or the address of an `int` variable.

```go
x := 10
p = &x     // &x means “the address of x”
*p = 20    // *p means “the int variable p points to”; x is now 20
```

The `*` means different things depending on where it appears:

- In a **type**, as in `*int`, it means “pointer to int.”
- In an **expression**, as in `*p`, it means “dereference p”—access the value at the address p holds.

`p` and `*p` are different: `p` is the pointer; `*p` is the `int` it points to. Dereferencing a `nil` pointer causes a runtime panic.

## What are `*Point` and `.X` here?

```go
var np *Point
fmt.Println(np == nil)
fmt.Println(np.X) // panics
```

Assuming `Point` is a struct type:

```go
type Point struct {
    X int
    Y int
}
```

`*Point` means **pointer to a `Point`**. So this declares `np` as a pointer variable:

```go
var np *Point
```

Since it has no initial value, `np` is `nil`—it doesn’t point to any `Point`. That’s why this prints `true`:

```go
fmt.Println(np == nil)
```

`.X` selects the `X` field of a struct. Go lets you write `np.X` as shorthand for `(*np).X`: it follows the pointer, then accesses `X`. Because `np` is nil, there’s no `Point` to follow the pointer to, so it panics.

Give `np` a valid pointer before accessing the field:

```go
np = &Point{X: 5}
fmt.Println(np.X) // 5
```

## Does `np = &Point{}` have zero values?

Yes. `&Point{}` creates a `Point` with all fields set to their zero values, then gives you a pointer to it:

```go
np = &Point{}
fmt.Println(np == nil) // false
fmt.Println(np.X)      // 0, if X is an int
```

For example, `int` fields are `0`, `string` fields are `""`, and `bool` fields are `false`. This differs from `var np *Point`, where `np` itself is nil and points to no `Point`.

## Does `.X` work on anything, or only because the field is called `X`?

The dot syntax is used to select a **named field**; it isn’t special because `X` is uppercase.

```go
type Point struct {
    X int
    y int
}

p := &Point{}
fmt.Println(p.X) // 0
```

`p.X` works because `Point` has a field named `X`. A field named `y` could also be selected as `p.y` from within the same package. Uppercase names are exported and accessible from other packages; lowercase names are unexported.

So `.X` isn’t universal—you can use dot selection only when that value has an accessible field or method with that name. For pointers to structs, Go automatically follows the pointer for you.

## What does Go do for me when I write `p.X` on a pointer?

Suppose `p` is a pointer to a `Point`:

```go
type Point struct {
    X int
}

point := Point{X: 3}
p := &point // p holds the address of point
```

To access `X` explicitly, you could first dereference `p` to get the `Point`, then select its field:

```go
fmt.Println((*p).X) // 3
```

Go lets you write the shorter equivalent:

```go
fmt.Println(p.X) // also 3
```

So for a pointer to a struct, `p.X` means `(*p).X`. It reads the field from the struct that `p` points to; it doesn’t make a separate copy of the struct. Assignment works the same way:

```go
p.X = 10 // equivalent to (*p).X = 10; updates point.X
```

This shorthand only saves you from writing `(*p)` each time. If `p` is nil, either form panics.

## Without pointer arithmetic, how do I move through a list or an array?

Linked lists don’t need pointer arithmetic. Each node stores a pointer to the next node, and you follow that link:

```go
type Node struct {
    Value int
    Next  *Node
}

for current := head; current != nil; current = current.Next {
    fmt.Println(current.Value)
}
```

`current = current.Next` moves to the next node by following its stored pointer. It does **not** calculate a new address from the current one.

For sequential elements in an array or slice, use an index instead:

```go
for i := 0; i < len(nums); i++ {
    fmt.Println(nums[i])
}
```

Go intentionally doesn’t let you do `p++` on a pointer to move through memory. Use the data structure’s links or indexes to navigate.

## How do `new(T)` and `new(expr)` work?

`new` creates a **pointer to a value**. The argument determines which form you’re using:

**`new(T)`: give it a type**

```go
p := new(int)
```

`p` has type `*int` and points to an `int` initialized to its zero value, `0`. It’s similar to:

```go
var value int
p := &value
```

For a struct, `new(Point)` returns a `*Point` whose fields all have their zero values.

**`new(expr)`: give it an initial value (Go 1.26+)**

```go
p := new(30)
```

Here `30` is an expression, not a type. Go infers `int`, creates an `int` initialized to `30`, and returns its address. So `p` is a `*int`, and `*p` is `30`.

This is useful for optional pointer fields:

```go
type User struct {
    Age *int
}

user := User{Age: new(30)}
```

Now `user.Age` is non-nil and points to `30`. A nil `Age` can mean “not provided,” while a non-nil pointer to `0` means “provided as zero”:

```go
if user.Age != nil {
    fmt.Println(*user.Age)
}
```

`new(expr)` requires Go 1.26 or later. In earlier Go versions, you’d use a variable and take its address, or a helper function.

## Where does `new(int)` store its value?

`new(int)` creates an unnamed `int` variable, initializes it to `0`, and returns a pointer to it. You decide where to store that pointer:

```go
p := new(int) // p stores the pointer; the pointed-to int starts at 0
*p = 7        // changes that int
```

You can also put the returned pointer directly into a struct field—but that field must be a pointer type:

```go
type User struct {
    Age *int
}

u := User{Age: new(int)} // Age points to an int whose value is 0
```

Here, `new(int)` does **not** assign to an `int` field; it produces a `*int` for the `Age` field. If `Age` were declared `int` instead, you’d assign `0` directly, not use `new(int)`.

## Do local variables not die when the function returns?

You’re right that a local variable’s **name** stops being in scope when its block ends. But **scope** and **lifetime** are different:

- **Scope**: where the name can be used in the code.
- **Lifetime**: how long the variable’s value must remain available.

```go
func makeInt() *int {
    x := 42
    return &x
}

func main() {
    p := makeInt()
    fmt.Println(*p) // 42
}
```

The name `x` is only in scope inside `makeInt`. But because the returned pointer still refers to its value, Go keeps that value alive after the function returns—often by placing it on the heap. The compiler decides how to store it; Go guarantees the pointer remains valid.

If nothing refers to the value anymore, Go’s garbage collector can eventually reclaim it.

## So outside the block the name is gone, but the value is still there?

Exactly. Outside the block, the **name** `x` is out of scope, so trying to use `x` directly is a compile error:

```go
func makeInt() *int {
    x := 42
    return &x
}

func main() {
    p := makeInt()
    fmt.Println(x)  // compile error: x is undefined here
    fmt.Println(*p) // works: access the value through the pointer
}
```

The value remains available because `p` points to it; the variable name `x` does not.

## What is a function literal, and why do `defer` and `go` need `()`?

A **function literal** is a function written without a name. Like other values, it can be stored in a variable or passed to another function. Creating the function value does **not** run its body.

```go
addExclamation := func(s string) string {
    return s + "!"
}

result := addExclamation("Go") // parentheses call the function
fmt.Println(result)            // Go!
```

Here, `func(s string) string { ... }` creates the function value. `addExclamation` holds it. `addExclamation("Go")` calls it and passes `"Go"` as its argument.

**Call it immediately**

You can create and call a function literal in one expression:

```go
result := func(s string) string {
    return s + "!"
}("Go")

fmt.Println(result) // Go!
```

The final `("Go")` is the call. Without those parentheses, you would have a function value, not the result of running the function.

**`defer` and `go` need calls**

Both `defer` and `go` are used with a **function call**:

```go
defer func() {
    fmt.Println("runs when this function returns")
}()
```

The trailing `()` calls the function literal. `defer` schedules that call to run when the surrounding function returns.

```go
go func() {
    fmt.Println("runs in a new goroutine")
}()
```

Here, `go` starts the call in a new goroutine.

If you wrote `defer func() { ... }` without the final `()`, you’d have a function value, but no function call for `defer` to schedule. The same principle applies to `go`.

## What if I remove the `"Go"` argument from the call?

If you remove `"Go"` but keep the call parentheses:

```go
result := func(s string) string {
    return s + "!"
}() // no argument supplied
```

Go reports a compile error: the function expects one `string` argument, but received none.

To call it with no arguments, change the function so it takes none:

```go
result := func() string {
    return "!"
}()

fmt.Println(result) // !
```

## What does `var f func()` mean?

`var f func()` declares a variable named `f` whose type is **a function that takes no arguments and returns no value**.

Initially, `f` is `nil`, so you can’t call it yet. Assign it a function first:

```go
var f func()

f = func() {
    fmt.Println("Hello")
}

f() // calls the function; prints Hello
```

The `func()` in the type describes the function’s signature. The `func() { ... }` on the right is a function literal: it creates a function with that signature and gives it a body.

## Does calling `f()` before assigning it panic?

Yes. If you declare `var f func()` and call `f()` before assigning a function to it, the code compiles but panics at runtime because `f` is nil.

```go
var f func()
fmt.Println(f == nil) // true

f() // panic: call of nil function
```

After assigning a function, calling it is safe:

```go
f = func() {
    fmt.Println("Hello")
}
f()
```

## Is a captured variable also reachable by a pointer?

Yes—in the sense that the captured variable remains reachable through the returned function value. But you don’t need to create or use a pointer explicitly, and Go doesn’t guarantee that the compiler represents the capture as a pointer internally.

A closure captures the **variable**, so it can keep using and changing that variable after the surrounding function returns:

```go
func makeCounter() func() int {
    n := 0
    return func() int {
        n++
        return n
    }
}

counter := makeCounter()
fmt.Println(counter()) // 1
fmt.Println(counter()) // 2
```

Here, `counter` keeps `n` alive. You can also keep a local variable alive by returning its pointer, as in the earlier example; a closure is another way to retain access to a local variable.

## Is a closure the same idea as scope and lifetime?

Right—**closure is a separate concept**. It uses the distinction between scope and lifetime, but adds a function that retains access to variables from where it was created.

```go
func makeCounter() func() int {
    n := 0 // name n is local to makeCounter
    return func() int {
        n++ // the inner function can still access n
        return n
    }
}
```

After `makeCounter` returns, you can’t refer to `n` directly—the name is out of scope. But the returned function value retains access to it, so `n` stays alive and the function can keep changing it.

Compared with returning a pointer, a closure doesn’t give you direct access to the variable. It gives you a function that can use the variable on your behalf.

## How do I read `func counter() func() int`?

Exactly. There are **two functions** here:

```go
func counter() func() int {
```

Read it as:

- `counter()` — the outer function takes no arguments.
- `func() int` — `counter` returns a function that takes no arguments and returns an `int`.

The outer function creates `count` and returns the inner function. You can call them separately:

```go
nextCount := counter() // calls outer function; gets back a func() int

fmt.Println(nextCount()) // calls inner function; prints 1
fmt.Println(nextCount()) // calls it again; prints 2
```

The returned function remembers the `count` created by that particular call to `counter()`. Each call to `counter()` creates a separate counter.

## Does `return count` end the closure?

`return count` ends **one call** of the inner function. It returns an `int`; it does not destroy the function value.

```go
nextCount := counter() // outer function returns the inner function

fmt.Println(nextCount()) // inner function runs, returns 1, then that call ends
fmt.Println(nextCount()) // same function value runs again, returns 2
```

The closure still exists between those calls because `nextCount` holds the returned function value. Its captured `count` remains available too.

If you overwrite `nextCount` or set it to `nil`, and nothing else refers to that closure, it becomes eligible for garbage collection. It isn’t necessarily removed immediately.

## Putting closures together: is my understanding right?

My version: the outer function returns another function. The outer call ends, but the variable I store the result in still holds the inner function, so I can call it many times and it still uses the outer variable.

Yes—you’ve got the main idea. A couple of precise details:

1. This pattern happens when an outer function’s **return type is another function**.
2. The outer function returns the **function value**, not a call to that function.
3. Each time you call the returned function, its own `return` produces its result. If it captures an outer variable, that variable stays available to it.

```go
func counter() func() int { // outer function returns a function
    count := 0
    return func() int {     // return the function value; don't call it here
        count++
        return count        // this runs when the returned function is called
    }
}

next := counter() // outer call ends; next holds the returned function
fmt.Println(next()) // 1
fmt.Println(next()) // 2
```

The returned function value—and the captured `count` it can access—remains usable through `next`. That’s the closure. An outer function doesn’t have to return a function for closures to exist; returning one just makes the pattern especially visible.

## How does `defer` work?

In Go, `defer` means: **schedule this function call to run when the current function is about to finish**.

```go
func example() {
    fmt.Println("start")
    defer fmt.Println("deferred")
    fmt.Println("end")
}
```

Calling `example()` prints:

```text
start
end
deferred
```

The deferred call runs when `example` returns—whether it reaches the end normally or returns early.

**Common use: clean up resources**

```go
func readFile(path string) error {
    file, err := os.Open(path)
    if err != nil {
        return err
    }
    defer file.Close() // close when readFile returns

    // Read and process the file...
    return nil
}
```

Once `file.Close()` is deferred, it runs on every return path after that line. It runs before `readFile` has fully returned to its caller.

**Multiple defers run in reverse order**

```go
func example() {
    defer fmt.Println("first defer")
    defer fmt.Println("second defer")
}
```

Output:

```text
second defer
first defer
```

This is **last in, first out**—like stacking things up and taking them off in reverse order.

**Arguments are evaluated when `defer` is reached**

```go
func example() {
    x := 1
    defer fmt.Println("deferred argument:", x)

    x = 2
}
```

This prints `deferred argument: 1`: `x`’s value was captured when Go encountered the `defer`.

A deferred **function literal** can instead read the variable when it runs:

```go
func example() {
    x := 1
    defer func() {
        fmt.Println("deferred closure:", x)
    }()

    x = 2
}
```

This prints `deferred closure: 2`. The function literal closes over `x` and reads it when the deferred call executes.

One important detail: a `defer` runs when its **containing function** returns, not merely when a block or loop iteration ends.

## Why does `bump(s[0], s[1])` build a new slice?

```go
func bump(nums ...int) {
	for i := range nums {
		nums[i]++
	}
}
```

Because `bump`’s parameter is variadic:

```go
func bump(nums ...int)
```

When you call it with separate `int` arguments, Go collects those values into a slice for `nums`:

```go
bump(s[0], s[1])
```

Conceptually, that’s like:

```go
nums := []int{s[0], s[1]}
```

The values are copied into a separate slice. So `bump` increments that slice’s elements, not the elements in `s`.

But with the `...` form:

```go
bump(s...)
```

you’re passing the existing `[]int` as the variadic argument. The slice header is passed by value, but it still refers to the same underlying array as `s`, so changes to its elements are visible to the caller.

In your program, the first call changes `s` to `[2 3 4]`. The second call increments copies of `s[0]` and `s[1]`, so the final output is:

```text
[2 3 4]
```

## Can I get hold of that new slice?

Inside `bump`, yes: `nums` is the slice holding those copied values. But when you call `bump(s[0], s[1])`, that slice is created for the call, and the caller has no variable referring to it afterward.

To keep and inspect the copy, create a slice yourself:

```go
args := []int{s[0], s[1]}
bump(args...)

fmt.Println(args) // shows the increments
fmt.Println(s)    // unchanged by this call
```

Or change `bump` to return its slice:

```go
func bump(nums ...int) []int {
    for i := range nums {
        nums[i]++
    }
    return nums
}

result := bump(s[0], s[1])
fmt.Println(result)
```

In both cases, the variadic values are copied from `s`; you’re just keeping a reference to the resulting slice.

## Why is a struct copied completely?

A **struct is also a value type** in Go. Assigning a struct copies its fields, just as assigning an array copies its elements.

```go
type Point struct {
    X int
    Y int
}

p1 := Point{X: 3, Y: 4}
p2 := p1 // copies X and Y

p2.X = 10
fmt.Println(p1.X) // 3
fmt.Println(p2.X) // 10
```

`p1` and `p2` are separate struct values, so changing a field in one doesn’t change the other.

The copy is **field-by-field**, but it is not necessarily a deep copy of everything those fields refer to:

```go
type Record struct {
    Name string
    Tags []string
}

r1 := Record{Name: "Go", Tags: []string{"language"}}
r2 := r1 // copies the struct's fields, including the slice value

r2.Name = "Rust"       // changes only r2.Name
r2.Tags[0] = "changed" // both slices refer to the same underlying array
```

The slice field contains a small descriptor that refers to an underlying array. Copying that descriptor doesn’t copy the array. Strings, maps, pointers, and interfaces also have this kind of distinction: their field values are copied, but the data they refer to may still be shared.

So **“a struct is copied” means its fields are copied**—not that every piece of data reachable through those fields is duplicated.

## Is a struct passed by value too?

Yes—in Go, **a struct passed as a function argument is passed by value**, just like an `int` or an array. The function receives a copy of the struct, including its fields.

```go
type Point struct {
    X, Y int
}

func move(p Point) {
    p.X = 99
}

func main() {
    original := Point{X: 1, Y: 2}
    move(original)
    fmt.Println(original.X) // 1 — unchanged
}
```

To let the function modify the caller’s struct, pass a pointer:

```go
func move(p *Point) {
    p.X = 99
}

func main() {
    original := Point{X: 1, Y: 2}
    move(&original)
    fmt.Println(original.X) // 99
}
```

So “structs are copied completely” means the **struct value and its fields** are copied when passed. If a field is a slice, map, or pointer, its descriptor/pointer is copied—but the data it refers to may still be shared.

## Why does appending inside a function not reach the caller?

A slice is a small **header**: it points to an underlying array and stores a length and capacity. Passing a slice copies that header—not the underlying array.

Here’s a function that appends but **doesn’t return** the new slice:

```go
func add(s []int, x int) {
    s = append(s, x)
}
```

**Case 1: There’s spare capacity**

```go
nums := make([]int, 1, 3) // len=1, cap=3
nums[0] = 10

add(nums, 20)

fmt.Println(nums)           // [10]
fmt.Println(nums[:2])       // [10 20]
fmt.Println(len(nums))      // 1
```

`append` wrote `20` into the shared underlying array. But it updated the **callee’s copied header** to have length 2. The caller’s header still says length 1, so `nums` still prints as `[10]`. Reslicing to length 2 reveals the value.

**Case 2: There’s no spare capacity**

```go
nums := []int{10} // len=1, cap=1

add(nums, 20)

fmt.Println(nums) // [10]
```

There wasn’t room in the original array, so `append` allocated a new one and updated the callee’s copied header to point to it. The caller’s header still points to the original array and still has length 1.

**The usual solution: return and assign the new slice**

```go
func add(s []int, x int) []int {
    return append(s, x)
}

nums := []int{10}
nums = add(nums, 20)

fmt.Println(nums) // [10 20]
```

The function returns the updated slice header, and assigning it back gives the caller the new length and—if needed—the new underlying array.

## Why is the length 1 in `make([]int, 1, 3)`?

`make([]int, 1, 3)` means **make a slice with length 1 and capacity 3**:

```go
nums := make([]int, 1, 3)
```

- **Length 1:** The slice currently contains one element, at index `0`.
- **Capacity 3:** Its underlying array has room for up to three elements before `append` needs to allocate a bigger array.

Go initializes `int` elements to zero, so right after `make`, `nums` is `[0]`. Then this sets its only currently accessible element:

```go
nums[0] = 10
```

Now `nums` is `[10]`, with length 1 and capacity 3.

You **can’t** access `nums[1]` yet, because it’s outside the slice’s length—even though the capacity has room. Use `append` to increase the length:

```go
nums = append(nums, 20) // length is now 2
```

Or reslice to expose existing capacity:

```go
nums = nums[:2] // length is now 2
```

`make([]int, 0, 3)` would instead create an **empty** slice with room for three elements to be appended.

## Does the appended value stay in the array after the function returns?

Yes—**the write to the underlying array remains after the function returns**. Returning from `add` doesn’t undo it.

The caller and callee have separate slice headers, but initially both headers point to the same underlying array:

```text
caller header:  pointer ──┐  len=1, cap=3
                          ├──> [10, 20, _]
callee header:  pointer ──┘  len becomes 2 inside add
```

With spare capacity, `append` puts `20` into the shared array. The callee’s header gets length 2, but the caller’s header remains length 1.

```go
func add(s []int, x int) {
    s = append(s, x)
}

func main() {
    nums := make([]int, 1, 3)
    nums[0] = 10

    add(nums, 20)

    fmt.Println(nums)     // [10] — caller's length is still 1
    fmt.Println(nums[:2]) // [10 20] — same array, now resliced to length 2
}
```

So the **element write persists**, while the callee’s updated length does not. That’s why `append` usually returns the new slice header, and the caller assigns it back:

```go
nums = append(nums, 20)
```

## Is `s = append(s, x)` inside a function only updating the copy?

Exactly: **if `s = append(s, x)` is inside the function, it updates only the function’s copied slice header.** It does not update the caller’s `nums` header.

To update the caller’s slice, return that updated header and assign it at the call site:

```go
func add(s []int, x int) []int {
    s = append(s, x) // updates the function's local copy
    return s          // sends the updated header back
}

func main() {
    nums := []int{10}
    nums = add(nums, 20) // caller assigns the returned header

    fmt.Println(nums) // [10 20]
}
```

There are two assignments here:

1. `s = append(s, x)` updates the **local** header.
2. `nums = add(nums, 20)` updates the **caller’s** header with the returned value.

If you omit the `return s` and caller assignment, the caller’s length stays unchanged (even if `append` used the same underlying array).

## If the length is not updated, are the other elements lost?

Right—the **length in the header matters**, but the pointer doesn’t move “up to the length.” A slice header has roughly:

```text
pointer to start of its array | length | capacity
```

The pointer points to the start. **Length says how many elements this slice currently exposes**; capacity says how many it could expose by reslicing or appending without allocating.

```text
underlying array: [10 | 20 | _]
slice header:      ^   len=1, cap=3
```

Here `20` is in the array, but outside the slice’s current length. It hasn’t been lost; you can reveal it with `nums[:2]`, since the capacity allows it.

If the caller doesn’t get an updated header:

- **Spare capacity:** an append inside the function may write into the shared array. The caller’s length remains unchanged, so that element is hidden from normal slice operations. A later append by the caller could overwrite that position.
- **No spare capacity:** `append` allocates a new array and updates only the function’s local header. If that new slice isn’t returned, the caller can’t reach the new array, so it won’t see the appended element.

So the data and the slice’s view of the data are separate: **the array holds elements; the header tells Go which part of it this slice currently exposes.**

## `add` returns nothing, so how does `add(nums, 20)` do anything?

`add(nums, 20)` **calls the function**. It doesn’t need to return a value to run—this `add` function returns nothing.

While it runs, `s` is a copy of `nums`’ slice header, but both headers point to the same underlying array. Because that array has spare capacity, `append` writes `20` into it. Then `add` ends; its updated local header is discarded, but the array write remains.

```text
Before add:  array [10 | _ | _], caller len=1, cap=3
After add:   array [10 | 20 | _], caller len=1, cap=3
```

That’s why `nums` prints `[10]`, but `nums[:2]` can show `[10 20]`.

This example is specifically demonstrating the shared-array side effect. For normal code, return the updated slice so the caller gets the new length too:

```go
func add(s []int, x int) []int {
    return append(s, x)
}

nums = add(nums, 20)
```

## What are the caller and the callee?

- **Caller:** the code that makes a function call.
- **Callee:** the function being called.

In this example:

```go
func main() {
    nums := []int{10}
    add(nums, 20) // main calls add
}

func add(s []int, x int) {
    s = append(s, x)
}
```

`main` is the **caller** of `add`, and `add` is the **callee**. These terms describe their roles in a particular function call.

## What is wrong with `defer` inside a loop?

Here’s the risky pattern: each file stays open until `processFiles` returns, because `defer` runs when its **surrounding function** returns—not at the end of each loop iteration.

```go
func processFiles(names []string) error {
    for _, name := range names {
        f, err := os.Open(name)
        if err != nil {
            return err
        }
        defer f.Close() // Runs only when processFiles returns

        // Process f...
    }
    return nil
}
```

With many files, this can leave many files open at once.

Instead, move one iteration into its own function. Its deferred close runs when that function returns:

```go
func processFile(name string) error {
    f, err := os.Open(name)
    if err != nil {
        return err
    }
    defer f.Close() // Runs when processFile returns

    // Process f...
    return nil
}

func processFiles(names []string) error {
    for _, name := range names {
        if err := processFile(name); err != nil {
            return err
        }
    }
    return nil
}
```

Now each file is closed before the loop moves on to the next one.

## What does this print?

```go
func pair() (func(), func() int) {
	total := 10
	add := func() { total += 5 }
	get := func() int { return total }
	total = 20
	return add, get
}

func main() {
	add1, get1 := pair()
	add2, get2 := pair()
	add1()
	add1()
	add2()
	fmt.Println(get1(), get2())
}
```

Output:

```text
30 25
```

Each call to `pair()` creates its own `total`. Before returning, it sets that `total` to `20`.

- `add1` and `get1` share the first call’s `total`: `20 + 5 + 5 = 30`.
- `add2` and `get2` share a separate `total`: `20 + 5 = 25`.

So `get1()` returns `30`, and `get2()` returns `25`.

## Why is there no "declared and not used" error for `add`?

No compile error: `add` **is used** in this line:

```go
return add, get
```

Returning it makes it a value of `pair`’s result. The caller receives it as `add1` or `add2`, then calls it:

```go
add1()
add2()
```

Go doesn’t require a local function value to be called inside the same function where it’s created. Returning it counts as using it. If you removed `add` from the return and never referenced it anywhere else, Go would report it as declared but not used.

## What version of that code does fail to compile?

Here’s a variation that causes a compile error because `add` is declared but never used:

```go
package main

func pair() func() int {
    total := 10
    add := func() { total += 5 } // declared, but never used
    get := func() int { return total }

    total = 20
    return get
}

func main() {
    get := pair()
    println(get())
}
```

The compiler reports an error like:

```text
declared and not used: add
```

In the original code, `return add, get` counts as using `add`.

## Can `main` use `add` if `pair` returns only `get`?

You can’t use `add` directly in `main`: it’s a local variable inside `pair`, so it’s out of scope there. If `pair` returns only `get`, the caller receives only `get`; it has no way to access `add`. The unused-variable error happens inside `pair`.

To use both in `main`, `pair` must return both:

```go
func pair() (func(), func() int) {
    total := 10
    add := func() { total += 5 }
    get := func() int { return total }
    return add, get
}

func main() {
    add, get := pair()
    add()
    println(get())
}
```

Here `add` is used by being returned, and `main` receives that function value.

## Does it still compile if `main` never calls `add()`?

If you only remove `add()` but keep this line:

```go
add, get := pair()
```

the code **won’t compile**: now `add` in `main` is declared but never used.

If you don’t need the returned `add` function, discard it with `_`:

```go
_, get := pair()
fmt.Println(get()) // 10
```

That compiles. The `add` closure is returned by `pair`, but the caller discards it, so it’s never called and `total` stays `10`.

## So the `add` in `pair` and the `add` in `main` are different variables?

Exactly! They’re **two different variables** that happen to have the same name:

- `add` inside `pair` is the closure. Returning it counts as using it.
- `add` inside `main` receives the returned function. `main` must use that variable too—for example, by calling `add()`.

The name is the same, but the variables belong to different scopes.

## Do calling and returning both count as using a variable?

Yes. A local variable counts as **used** if you call it, return it, or pass it somewhere:

```go
add()          // called
return add     // returned
use(add)       // passed to another function
```

Just declaring and assigning it doesn’t count:

```go
add := func() {}
// Compile error: add declared and not used
```

So in `pair`, returning its `add` uses it; in `main`, you must also use the `add` variable that receives it.

## Can a deferred function change an unnamed result?

Not directly. With an **unnamed** result, Go evaluates the return expression before running deferred functions. The deferred function can change the local variable, but that doesn’t change the already-evaluated return value:

```go
func unnamed() int {
    x := 1
    defer func() { x = 2 }()
    return x
}

// unnamed() returns 1
```

With a **named** result, the result itself is a variable. The deferred function can change that variable before the function finishes returning:

```go
func named() (result int) {
    result = 1
    defer func() { result = 2 }()
    return
}

// named() returns 2
```

A deferred function can still affect data referenced by an unnamed result—for example, it could modify the object a returned pointer points to. But it can’t replace the already-evaluated unnamed result value itself.

## What does the `defer` do here, if the function still returns 1?

Yes. If you do this, `k` is `1`:

```go
k := unnamed()
fmt.Println(k) // 1
```

The `defer` still runs: it changes the local `x` to `2` just before `unnamed` finishes. But `return x` already evaluated and saved the return value as `1`. Changing local `x` afterward doesn’t change that saved value.

You can see both values like this:

```go
func unnamed() int {
    x := 1
    defer func() {
        x = 2
        fmt.Println("inside defer:", x) // 2
    }()
    return x
}

func main() {
    k := unnamed()
    fmt.Println("returned value:", k) // 1
}
```

## So an unnamed result is saved first, but a named result can still change?

Yes, that’s the idea—with one small detail: a **named result is itself a local variable** that holds the function’s return value.

For an unnamed result:

```go
func unnamed() int {
    x := 1
    defer func() { x = 2 }()
    return x
}
```

`return x` evaluates `x` and saves `1` as the return value. Then the defer changes the separate local `x` to `2`. The saved return value is still `1`.

For a named result:

```go
func named() (result int) {
    result = 1
    defer func() { result = 2 }()
    return
}
```

`result` is the return value’s variable. The defer changes that variable to `2` before the function finishes returning, so `named()` returns `2`.

The order is: **set up the return value → run deferred functions → finish returning**. With named results, the defer can modify the result variable itself.

## In the unnamed version, is the `x` in the `defer` a different variable?

No—the defer changes the **same local `x`**. The separate thing is the unnamed function’s **saved return value**.

```go
func unnamed() int {
    x := 1
    defer func() { x = 2 }() // changes that same x
    return x                 // saves the value 1 for returning
}
```

The sequence is:

1. `return x` saves `1` as the return value.
2. The defer changes local `x` to `2`.
3. The function returns the saved value, `1`.

With a named result, that result variable *is* the return value slot, so changing it in the defer changes what gets returned.

## Is the zero value of `type check func(int) bool` nil?

Yes. `check` is a **function type**, and the zero value of a variable of that type is `nil`:

```go
type check func(int) bool

var c check
fmt.Println(c == nil) // true
```

The type declaration itself doesn’t have a value; the variable `c` does. Calling `c(5)` while it’s nil causes a panic. Assign a function before calling it:

```go
c = func(n int) bool { return n > 0 }
fmt.Println(c(5)) // true
```

## Under the hood: stacks, escape analysis, closures, inlining and `defer`

**1. Stack frames and growable goroutine stacks**

When a function is called, Go needs space for its arguments, local variables, and bookkeeping such as where to return. That space is called a **stack frame**.

```go
func add(a, b int) int {
    result := a + b
    return result
}
```

The call to `add` gets a frame containing `a`, `b`, and `result`—though the compiler may optimize some of those away or keep them in registers.

Each goroutine has its own stack. Unlike a traditional fixed-size thread stack, a goroutine’s stack starts small and can grow when needed. The runtime allocates a larger stack and copies the old stack’s contents into it. Since the stack moved, the runtime also adjusts pointers into it.

This makes goroutines relatively lightweight, but it does **not** make recursion unlimited: a sufficiently deep or unbounded recursion can still exhaust memory.

**2. Escape analysis: stack or heap?**

The compiler tries to decide where each value can safely live:

- **Stack:** The value is only needed while the current function is running.
- **Heap:** The value might still be needed after the function returns, or its lifetime otherwise exceeds the function’s stack frame.

For example, this pointer may outlive `makeValue`:

```go
func makeValue() *int {
    n := 42
    return &n
}
```

It’s safe for the caller to use the returned pointer even after `makeValue` returns, so `n` generally needs a lifetime beyond that function. The compiler can place it on the heap.

But “returning `&local` means heap” is a useful rule of thumb, not a law: the compiler can sometimes prove that a value does not actually escape in a particular context and keep it on the stack.

Other common reasons a value may escape include storing its address in a global or in a long-lived object. Conversely, taking an address does **not** automatically mean heap allocation; escape analysis looks at where the pointer goes.

Stack allocation is usually cheaper and doesn’t require the garbage collector to track the value as a separate heap object. Heap allocation has overhead and may add work for the garbage collector, though the compiler—not the programmer—makes the placement decision in ordinary Go code.

To inspect the compiler’s reasoning:

```sh
go build -gcflags='-m=2'
```

The output is compiler- and version-dependent; it’s diagnostic information, not a promise about what every future build will do.

**3. Closures and captured variables**

A **closure** is a function that uses variables from the surrounding scope:

```go
func counter() func() int {
    n := 0

    return func() int {
        n++
        return n
    }
}
```

The returned function needs `n` even after `counter` has returned. Each call changes the same `n`, so calls return `1`, then `2`, then `3`. The variable’s lifetime must extend beyond the call to `counter`.

The important semantic idea is that the closure refers to the **variable**, not merely the value it had when the closure was created. That’s why changes to `n` are observed by later calls.

The compiler is free to implement this efficiently. If it can prove that copying a captured value would make no observable difference, it may store a copy instead of arranging access to the original variable. Conditions such as whether the variable is reassigned or its address is taken can affect that decision. Exact thresholds and implementation details—such as the size limit mentioned in your notes—can vary across compiler versions.

So, “closures capture by reference” is a helpful model for understanding behavior when a captured variable changes, but it is **not** a requirement that every closure literally stores a pointer.

**4. Inlining**

**Inlining** means the compiler substitutes a function’s body at its call site.

```go
func double(x int) int {
    return x * 2
}

func use() int {
    return double(5)
}
```

The compiler may turn the call into the equivalent of `5 * 2`. That can remove call overhead and give the optimizer more context—for example, it may calculate the result at compile time.

Inlining is a compiler optimization, not a guarantee. A short function may not be inlined, and a larger function may sometimes be inlined. The compiler considers factors such as complexity, code size, and optimization opportunities. Inlining can also make the executable larger, so it isn’t always desirable.

**5. `defer` and its cost**

A `defer` schedules a function call to run when the surrounding function returns:

```go
func readFile() error {
    f, err := os.Open("data.txt")
    if err != nil {
        return err
    }
    defer f.Close()

    // Use f.
    return nil
}
```

The deferred call runs when `readFile` returns, including on an ordinary early return. Its arguments are evaluated when the `defer` statement runs, while the deferred function itself runs later. Deferred calls also run during panic unwinding.

Go has optimized many common `defer` cases. Since Go 1.14, the compiler can **open-code** eligible defers: it emits code in the function to run the deferred calls on exit, rather than using the older runtime bookkeeping path. This can make a simple `defer` relatively inexpensive.

Not every defer can use that optimization. Eligibility depends on details such as whether defers occur in loops and the function’s control flow; implementation limits can change between Go versions. Defers that aren’t open-coded use runtime bookkeeping and can be more expensive.

The practical takeaway: use `defer` when it makes cleanup reliable and clear. It’s often cheap, but don’t assume it has zero cost in a hot loop or in performance-critical code—measure if that cost matters.

## How do escape analysis and inlining work, and do captured variables go to the heap?

**Escape analysis**

Escape analysis asks: **Can this value be used after the function that created it has returned?**

If not, the value can usually live in that function’s stack frame. If yes, it needs storage that lasts longer—often the heap.

**Example: does not escape**

```go
func sum(a, b int) int {
    result := a + b
    return result
}
```

`result` is only used while `sum` runs. Nothing points to it after `sum` returns, so it can stay on the stack (or be optimized into a register).

**Example: escapes**

```go
func makePointer() *int {
    n := 42
    return &n
}

func main() {
    p := makePointer()
    println(*p)
}
```

`main` uses the pointer after `makePointer` returns. The storage for `n` must therefore outlive `makePointer`. The compiler will generally put it on the heap.

The compiler can sometimes prove a value doesn’t really escape in a particular situation, so “returning a pointer means heap” is a rule of thumb, not an absolute rule.

**Does a returned closure make its captured variable escape?**

Often, **yes, in some form**—but there’s a useful distinction between the variable’s storage and its value.

```go
func makeCounter() func() int {
    n := 0

    return func() int {
        n++
        return n
    }
}
```

The returned function is called after `makeCounter` has returned. It still needs `n`, and each call must see the updated value:

```go
counter := makeCounter()
println(counter()) // 1
println(counter()) // 2
```

So the counter’s state must live somewhere that lasts as long as the returned closure. In a typical implementation, the closure and its captured state are stored in heap-allocated data.

But the compiler might not allocate a separate heap object that is literally the original local variable `n`. It can arrange the closure’s stored data in another equivalent way. The important rule is: **the captured state must outlive the function; escape analysis decides how to store it.**

Compare that with a closure that is called immediately and not returned:

```go
func printValue() {
    n := 42
    func() {
        println(n)
    }()
}
```

That closure doesn’t outlive `printValue`, so capturing `n` does not by itself require `n` to escape.

**Inlining**

Inlining is a different optimization. The compiler may **replace a function call with the function’s body**.

```go
func double(x int) int {
    return x * 2
}

func main() {
    y := double(5)
    println(y)
}
```

Conceptually, if `double` is inlined, the compiler treats this roughly like:

```go
func main() {
    y := 5 * 2
    println(y)
}
```

This can avoid call overhead and gives the compiler more context to optimize. For example, it may calculate `5 * 2` ahead of time.

Inlining is not guaranteed just because a function is short. The compiler decides based on factors such as function complexity and code size. You can ask the compiler to report its decisions with:

```sh
go build -gcflags='-m=2'
```

In short: **escape analysis decides how long data must live; inlining decides whether a function call can be replaced by its body.**
