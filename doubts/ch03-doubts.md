# Doubts: Chapter 3, Control Flow

Questions I had while reading [Chapter 3](../ch03-control-flow.md).

- [If an `if` ends with `return`, why leave out the `else`?](#if-an-if-ends-with-return-why-leave-out-the-else)
- [How does `for i, v := range x` work?](#how-does-for-i-v--range-x-work)
- [Is `for i := range x` for looping a fixed number of times?](#is-for-i--range-x-for-looping-a-fixed-number-of-times)
- [In `range`, is `i` always the index and `v` the value?](#in-range-is-i-always-the-index-and-v-the-value)
- [If I append inside a `range` loop, does the loop get longer?](#if-i-append-inside-a-range-loop-does-the-loop-get-longer)
- [So `range` fixes the length before the loop starts?](#so-range-fixes-the-length-before-the-loop-starts)
- [Why does ranging over an array copy it?](#why-does-ranging-over-an-array-copy-it)
- [If I set `arr[i] = 0` inside the loop, does the original array change?](#if-i-set-arri--0-inside-the-loop-does-the-original-array-change)
- [How does `range arr[:]` avoid the copy?](#how-does-range-arr-avoid-the-copy)
- [Why does `range` not copy the elements of `arr[:]`?](#why-does-range-not-copy-the-elements-of-arr)
- [So a copied slice still points to the same array?](#so-a-copied-slice-still-points-to-the-same-array)
- [When does `append` stop sharing the array?](#when-does-append-stop-sharing-the-array)
- [Can this cause problems in DSA code?](#can-this-cause-problems-in-dsa-code)
- [What does handling `append` correctly mean?](#what-does-handling-append-correctly-mean)
- [After `append` moves the slice, is the original array left behind?](#after-append-moves-the-slice-is-the-original-array-left-behind)
- [How do I print a map in sorted order?](#how-do-i-print-a-map-in-sorted-order)
- [What does `slices.Sorted(maps.Keys(stock))` do, in short?](#what-does-slicessortedmapskeysstock-do-in-short)
- [Is it safe to delete or add map entries during `range`?](#is-it-safe-to-delete-or-add-map-entries-during-range)
- [Is a label "unused" if its `break` never runs?](#is-a-label-unused-if-its-break-never-runs)
- [Does `fallthrough` run only the next case?](#does-fallthrough-run-only-the-next-case)
- [How does `goto` work, and when is it used?](#how-does-goto-work-and-when-is-it-used)
- [What changed for loop variables in Go 1.22?](#what-changed-for-loop-variables-in-go-122)
- [Are loop variables gone after the loop ends?](#are-loop-variables-gone-after-the-loop-ends)

## If an `if` ends with `return`, why leave out the `else`?

If an `if` block **ends with `return`**, the remaining code can only run when the condition is false. That means it is effectively the `else` branch.

Instead of:

```go
if age < 18 {
	return "Minor"
} else {
	return "Adult"
}
```

write:

```go
if age < 18 {
	return "Minor"
}

return "Adult"
```

The second `return` is only reached if `age >= 18`, because the first return exits the function for minors.

This pattern is especially useful as guard clauses:

```go
if user == nil {
	return errors.New("user is required")
}

process(user)
```

Here, `process(user)` runs only when `user != nil`.

## How does `for i, v := range x` work?

In Go:

```go
for i, v := range x {
	// i = index/key
	// v = value
}
```

- `i` is the index or key.
- `v` is the value.
- `x` is the collection being looped over.

**Example with a slice**

```go
package main

import "fmt"

func main() {
	x := []string{"apple", "banana", "cherry"}

	for i, v := range x {
		fmt.Println(i, v)
	}
}
```

Output:

```text
0 apple
1 banana
2 cherry
```

Here:

- `i` receives `0`, `1`, `2`
- `v` receives `"apple"`, `"banana"`, `"cherry"`

This is equivalent to:

```go
for i := 0; i < len(x); i++ {
	v := x[i]
	fmt.Println(i, v)
}
```

**Example with a map**

For maps, `i` is the key instead of an index:

```go
scores := map[string]int{
	"Alice": 90,
	"Bob":   85,
}

for name, score := range scores {
	fmt.Println(name, score)
}
```

Possible output:

```text
Alice 90
Bob 85
```

Map iteration order is not guaranteed.

**Other forms**

```go
for i := range x {
	// i only
}
```

```go
for _, v := range x {
	// v only
	// _ means "ignore i"
}
```

```go
for i, v := range x {
	// i and v
}
```

The underscore `_` is useful when you do not need the index:

```go
for _, name := range []string{"Alice", "Bob"} {
	fmt.Println(name)
}
```

Output:

```text
Alice
Bob
```

## Is `for i := range x` for looping a fixed number of times?

Only when `x` is an integer. If `x` is a collection, `i` is the index.

Example with a collection:

```go
x := []string{"a", "b", "c"}

for i := range x {
	fmt.Println(i) // 0, 1, 2
}
```

Here `i` is the index.

Since Go 1.22, you can use an integer with `range`:

```go
for i := range 5 {
	fmt.Println(i)
}
```

Output:

```text
0
1
2
3
4
```

So this loops exactly 5 times, in Go 1.22 and later.

Before Go 1.22, the conventional form was:

```go
n := 5

for i := 0; i < n; i++ {
	fmt.Println(i)
}
```

Only the `range 5` form needs Go 1.22 or later. The standard loop works in every Go version.

## In `range`, is `i` always the index and `v` the value?

Exactly. A useful rule:

```go
for i, v := range x
```

- `i` = index or key
- `v` = value
- use `_` for anything you do not need

```go
for i, v := range x { // use both
}

for i := range x { // use index/key only
}

for _, v := range x { // use value only
}

for range x { // do not need index or value
}
```

Example:

```go
names := []string{"Alice", "Bob", "Carol"}

for i, name := range names {
	fmt.Println(i, name)
}

for i := range names {
	fmt.Println("Index:", i)
}

for _, name := range names {
	fmt.Println(name)
}

for range names {
	fmt.Println("Hello")
}
```

The same idea applies to maps, but `i` is called a **key** rather than an index:

```go
for key, value := range mapValue {
	fmt.Println(key, value)
}
```

## If I append inside a `range` loop, does the loop get longer?

Not exactly: the `append` operation itself is **amortized O(1)**, and the loop’s iteration count remains fixed at the original slice length.

```go
x := []int{1, 2, 3}

for i, v := range x {
	x = append(x, v) // appending does not extend this loop
	fmt.Println(i, v)
}
```

The loop runs only for:

```text
0 1
1 2
2 3
```

The range expression `x` is evaluated once, creating a snapshot containing:

- The original slice pointer
- The original length: `3`
- The original capacity

Therefore:

- There are always at most `3` iterations.
- Appending does not change the range length.
- `append` is amortized O(1) per call.
- So, for `n` iterations, repeated appends take amortized O(n) time overall.
- The loop remains O(n).

If appending reallocates the slice, the newly appended elements are in the updated slice variable `x`, but they are not included in this range loop because the range loop uses the original snapshot.

Example:

```go
x := []int{1, 2, 3}

for _, v := range x {
	x = append(x, v)
}

fmt.Println(x) // [1 2 3 1 2 3]
```

One important nuance: **append is not always strictly O(1)**. A single append may copy the entire slice when it reallocates. However, over multiple appends, reallocations occur infrequently enough that append is amortized O(1).

## So `range` fixes the length before the loop starts?

Yes, you are right.

At loop setup, Go takes the **original slice length** and a reference to the original backing array. It will iterate exactly over that original length.

```go
x := []int{1, 2, 3}

for i, v := range x {
	x = append(x, 100)
	fmt.Println(i, v)
}
```

Before the loop:

- `len(x) = 3`
- Values: `[1, 2, 3]`

During the loop:

- Iteration 0 reads `1`
- Iteration 1 reads `2`
- Iteration 2 reads `3`

The append might modify the backing array or replace it with a larger array, but either way, the loop will not gain more iterations.

One subtle point: if append reuses the existing backing array and you append within the loop, the original slice elements do not change. However, for a range loop over **maps** or **channels**, the behavior differs, and appending a slice does not affect those cases.

Also, range does not preserve a full copy of the values. It preserves the original slice header—mainly its pointer and original length. For a slice of structs, later modifications to those structs may be visible through the same backing array.

## Why does ranging over an array copy it?

Yes. An array is a value in Go, so ranging directly over it makes a copy of the whole array:

```go
arr := [3]int{10, 20, 30}

for i, v := range arr {
	arr[i] = 0
	fmt.Println(v)
}
```

The loop ranges over the copy, while `arr` is the original array.

Output:

```text
10
20
30
```

Here `v` is always read from the array copy, even though `arr[i]` is changed to `0`.

Avoid the copy by creating a slice:

```go
arr := [3]int{10, 20, 30}

for i, v := range arr[:] {
	arr[i] = 0
	fmt.Println(v)
}
```

This is usually enough for the original task to understand arrays. For extra clarity, use a pointer:

```go
for i, v := range &arr {
	fmt.Println(i, v)
}
```

Both `arr[:]` and `&arr` make the loop operate over the original array instead of copying it.

Why it matters:

```go
arr := [1000000]int{...}

for i, v := range arr {
	// Copies 1,000,000 integers first
}

for i, v := range arr[:] {
	// Copies only the slice header
}
```

The main idea: use `arr[:]` or `&arr` when the array is large and you want to avoid an unnecessary copy.

## If I set `arr[i] = 0` inside the loop, does the original array change?

Exactly. You are correct.

```go
arr := [3]int{10, 20, 30}

for i, v := range arr {
	arr[i] = 0
	fmt.Println(v)
}
```

The loop evaluates `range arr` before it starts and creates a copy:

```text
copy:    [10, 20, 30]
original: [10, 20, 30]
```

Then each iteration uses values from the copy:

```text
Iteration 1: i=0, v=10  → arr[0]=0
Iteration 2: i=1, v=20  → arr[1]=0
Iteration 3: i=2, v=30  → arr[2]=0
```

The output is:

```text
10
20
30
```

After the loop:

```text
copy:    [10, 20, 30]  // discarded
original: [0, 0, 0]
```

So:

- `v` comes from the copied array.
- `arr[i] = 0` modifies the original array.
- Therefore, changing `arr` inside the loop does not affect the `v` values in that range loop.

Using `range arr[:]` avoids the copy and reads/modifies the original array directly:

```go
arr := [3]int{10, 20, 30}

for i, v := range arr[:] {
	arr[i] = v + 1
}

fmt.Println(arr) // [11 21 31]
```

## How does `range arr[:]` avoid the copy?

It is both syntactic and backed by a real Go mechanism:

- `arr[:]` creates a **slice** that refers to the original array.
- The slice contains a pointer to `arr`, a length, and a capacity.
- Therefore, ranging over `arr[:]` does not copy all of `arr`.

Conceptually:

```go
arr := [3]int{10, 20, 30}
slice := arr[:]

fmt.Println(slice) // [10 20 30]
```

Now `slice` and `arr` refer to the same data:

```text
arr:   [10, 20, 30]
       ^     backing array
slice:   |
         points to arr
```

The loop:

```go
for i, v := range arr[:] {
	arr[i] = v + 1
}

fmt.Println(arr) // [11 21 31]
```

does roughly this:

```text
i=0, v=10  → arr[0] = 11
i=1, v=20  → arr[1] = 21
i=2, v=30  → arr[2] = 31
```

It works because `arr[:]` creates a slice header pointing to the array's backing storage. It is not a copy of the array elements.

In contrast:

```go
for i, v := range arr {
	// range arr copies the array
	arr[i] = v + 1
}
```

Here `range arr` ranges over a separate copy.

You can also write:

```go
for i, v := range &arr {
	arr[i] = v + 1
}
```

Here `&arr` points directly to the original array.

For DSA, the practical rule is:

- `range arr` is simple but copies the array.
- `range arr[:]` avoids the copy and accesses the original array.
- If the array is small, either is fine.
- If the array is large or performance matters, prefer `arr[:]`.

## Why does `range` not copy the elements of `arr[:]`?

Because `arr[:]` is a **slice**, not an array.

A slice is only a **header** containing:

```text
pointer → backing array
length  → number of accessible elements
capacity → available storage
```

So this:

```go
arr := [3]int{10, 20, 30}
s := arr[:]
```

creates a header pointing at `arr`:

```text
arr     [10, 20, 30]
         ↑
s        pointer to arr
         len = 3
         cap = 3
```

When Go evaluates:

```go
for i, v := range arr[:] {
	// ...
}
```

it copies the slice header, but the copy still points to the same backing array. It does **not** copy the array elements.

Comparison:

```go
range arr    // arr is an array, so Go copies the whole array
range arr[:] // arr[:] is a slice, so Go copies only the small slice header
```

Example:

```go
arr := [3]int{10, 20, 30}

for i, v := range arr[:] {
	arr[i] = v + 1
}

fmt.Println(arr) // [11 21 31]
```

Here:

- `arr[:]` points to `arr`
- `v` is read from the original backing array
- `arr[i] = ...` writes back to that same backing array

The key is: **range copies the range expression's value**, and for a slice that value is just a header, not the elements.

## So a copied slice still points to the same array?

Exactly. You have the right mental model.

```go
arr := [3]int{10, 20, 30}
s := arr[:]
```

- `arr` is the actual array value in memory.
- `s` is a slice header.
- The slice header points to `arr`'s backing array.
- Copying `s` copies the header, not the backing array.

```go
for i, v := range s {
	arr[i] = v + 1
}
```

Both `s` and `arr` affect the same storage.

Arrays are different:

```go
for i, v := range arr {
	arr[i] = v + 1
}
```

Here the range expression copies the array. `i` and `v` read from that copy, while `arr[i] = ...` writes to the original array.

One useful exception to remember: **appending** is not always just an operation on shared storage.

```go
s = append(s, 40)
```

- If there is spare capacity, append may reuse the backing array.
- If there is not enough capacity, append can allocate a new backing array.

Then `s` points to the new backing array, while the original `arr` remains unchanged.

For DSA, you do not need those append details yet. Your current understanding is enough.

## When does `append` stop sharing the array?

Sure. This is one useful example:

```go
arr := [3]int{10, 20, 30}
s := arr[:]

fmt.Println(s, arr) // [10 20 30] [10 20 30]

s = append(s, 40)

fmt.Println(s)   // [10 20 30 40]
fmt.Println(arr) // [10 20 30]
```

Here:

- `s` initially points to `arr`.
- `arr[:]` has length `3` and capacity `3`.
- There is no spare space for another element.
- `append` allocates a **new backing array**.
- `s` now points to that new array.
- The original `arr` is unchanged.

Now consider a slice with spare capacity:

```go
arr := [4]int{10, 20, 30, 0}
s := arr[:3]

fmt.Println(s, arr) // [10 20 30] [10 20 30 0]

s = append(s, 40)

fmt.Println(s)   // [10 20 30 40]
fmt.Println(arr) // [10 20 30 40]
```

Here:

- `s` has length `3` and capacity `4`.
- There is room for the fourth element.
- `append` reuses the same backing array.
- Therefore, `arr` changes too.

The practical rule is:

```text
No spare capacity → append may allocate a new backing array
Spare capacity    → append may reuse the existing backing array
```

You do not need to memorize this yet, but the key is: **append can change only `s`, or it can alter shared storage visible through `arr`.**

## Can this cause problems in DSA code?

It usually does not cause a problem in DSA if you handle `append` the normal way:

```go
s = append(s, value)
```

Then `s` always refers to the correct updated slice, whether the backing array is reused or reallocated.

```go
nums := []int{1, 2, 3}

nums = append(nums, 4)
nums = append(nums, 5)

fmt.Println(nums) // [1 2 3 4 5]
```

You should not append and ignore the returned value:

```go
append(nums, 4) // compile error: the result is not used
```

The returned slice matters because append might allocate a new backing array.

The only common DSA concern is with aliasing:

```go
a := []int{1, 2, 3}
b := a[:2] // b shares storage with a

b = append(b, 99)

fmt.Println(a) // [1 2 99] if capacity allowed reuse
fmt.Println(b) // [1 2 99]
```

To avoid that when you need independent slices, copy it:

```go
a := []int{1, 2, 3}
b := append([]int(nil), a...)

b = append(b, 99)

fmt.Println(a) // [1 2 3]
fmt.Println(b) // [1 2 3 99]
```

For normal DSA, this is enough:

- Use `s = append(s, value)`.
- Do not expect append to alter a variable if you ignore the returned slice.
- Use a copy if your algorithm needs two completely independent slices.

## What does handling `append` correctly mean?

“Handled correctly” means **assigning the append result back**:

```go
s = append(s, 40)
```

It is not important whether `s` came from an array or was created as a slice.

**The array example**

```go
arr := [3]int{10, 20, 30}
s := arr[:]

s = append(s, 40)
```

The append result is correctly assigned to `s`.

However, `arr[:]` originally had:

- Length `3`
- Capacity `3`
- No spare storage for another element

Therefore, append creates a new backing array for `s`.

After the append:

```text
s   → [10, 20, 30, 40]  // new backing array
arr → [10, 20, 30]       // original array
```

So `arr` does not update. This is not because append was handled incorrectly—it happened because the backing storage was full.

**The slice example**

```go
nums := []int{1, 2, 3}

nums = append(nums, 4)
nums = append(nums, 5)
```

Again, assign the result back to `nums`.

But unlike the array example, if there is spare capacity, append may reuse the backing array. If there is not, it creates a new backing array. Either way, `nums` will be assigned the correct result.

For DSA, this is the rule:

```go
s = append(s, value)
```

Do not write:

```go
append(s, value) // compile error: the result is not used
```

Go requires you to use the result, because `append` returns a new slice header.

## After `append` moves the slice, is the original array left behind?

Yes, exactly.

```go
arr := [3]int{10, 20, 30}
s := arr[:]

s = append(s, 40)
```

Now:

```text
arr → [10, 20, 30]
s   → [10, 20, 30, 40]
      (new backing array)
```

Assigning the append result back is correct—it makes `s` point to the complete updated slice. But it does **not** make `arr` grow because a Go array has a fixed length.

If you need to keep using the original array, you cannot append beyond it:

```go
arr[0] = 99
```

The original array remains independently accessible:

```go
fmt.Println(arr) // [99, 20, 30]
fmt.Println(s)   // [10, 20, 30, 40]
```

If you instead append to a slice with spare capacity:

```go
arr := [4]int{10, 20, 30, 0}
s := arr[:3]

s = append(s, 40)
```

Then `s` and `arr` still share storage:

```text
arr → [10, 20, 30, 40]
s   → [10, 20, 30, 40]
```

In DSA, this distinction is rarely relevant. Just remember:

- Assign append back: `s = append(s, value)`
- Arrays cannot grow.
- A full slice may move to a new backing array.
- A slice with spare capacity may reuse shared storage.

## How do I print a map in sorted order?

A map is unordered. Go may return entries in a different order each time:

```go
stock := map[string]int{
	"pen":  3,
	"book": 1,
	"bag":  2,
}
```

The map has no first, second, or third position.

```go
for item, quantity := range stock {
	fmt.Println(item, quantity)
}
```

may print:

```text
bag 2
pen 3
book 1
```

or a different order on another run.

To print it deterministically in alphabetical order, sort the keys before iterating.

```go
import (
	"fmt"
	"maps"
	"slices"
)

func main() {
	stock := map[string]int{
		"pen":  3,
		"book": 1,
		"bag":  2,
	}

	keys := slices.Sorted(maps.Keys(stock))

	for _, k := range keys {
		fmt.Println(k, stock[k])
	}
}
```

The transformation happens in two parts:

**1. `maps.Keys(stock)` returns the keys**

Conceptually:

```text
"pen", "book", "bag"
```

It provides an iterator, rather than immediately giving you an already-built slice.

**2. `slices.Sorted(...)` collects and sorts them**

It consumes those keys and returns:

```go
[]string{"bag", "book", "pen"}
```

This is essentially equivalent to:

```go
keys := make([]string, 0, len(stock))

for k := range stock {
	keys = append(keys, k)
}

slices.Sort(keys)
```

You can then loop over the sorted key slice:

```go
for _, k := range keys {
	fmt.Println(k, stock[k])
}
```

- `_` means ignore the index
- `k` is the key
- `stock[k]` retrieves the value belonging to that key

Output:

```text
bag 2
book 1
pen 3
```

Remember:

- For normal map iteration, use `for k, v := range stock`.
- When sorted output is needed, sort `keys`, then use `for _, k := range keys`.
- `maps.Keys` and `slices.Sorted` are available in modern Go versions, specifically Go 1.23+ for their iterator-based forms.

## What does `slices.Sorted(maps.Keys(stock))` do, in short?

Yes, you understand enough to move forward.

For now, remember it as a ready-made pattern:

```go
keys := slices.Sorted(maps.Keys(stock))

for _, k := range keys {
	fmt.Println(k, stock[k])
}
```

It means:

1. Get all keys from the map.
2. Sort those keys.
3. Iterate over the sorted key slice.

You do not need to understand the internals of slices, iterators, `maps.Keys`, or `slices.Sorted` yet.

The practical rule is:

```go
for k, v := range stock { // normal map iteration
}

for _, k := range sortedKeys { // deterministic output
}
```

## Is it safe to delete or add map entries during `range`?

This means you can change a map **while iterating over it**, but the result can vary.

**Deleting entries is safe**

```go
stock := map[string]int{
	"pen":  3,
	"book": 1,
	"bag":  2,
}

for item := range stock {
	fmt.Println("Checking:", item)

	if item == "pen" {
		delete(stock, item)
	}
}
```

If `delete(stock, "pen")` happens before Go visits `"pen"`, `"pen"` will not appear in the loop.

If `"pen"` was already visited, deleting it no longer changes the iteration.

Go will not crash or become undefined when entries are deleted.

**Adding entries is unpredictable**

```go
stock := map[string]int{
	"pen": 3,
}

for item, quantity := range stock {
	fmt.Println(item, quantity)

	stock["book"] = 1
}
```

The new `"book"` entry:

- Might be visited later in the loop
- Might not be visited
- Could appear once or not at all

Exactly like map iteration order, Go does not guarantee it.

**Simple rule**

- **Deletion:** generally safe; if it has not yet been visited, it will not be visited.
- **Addition:** allowed, but never rely on new entries being visited.
- If the loop’s behavior depends on new entries, collect the results or complete additions before the range loop.

```go
// Safer: add first
stock["book"] = 1

for item, quantity := range stock {
	fmt.Println(item, quantity)
}
```

## Is a label "unused" if its `break` never runs?

No. Go only checks **whether the label is referenced in the code**, not whether that `break` or `continue` might execute at runtime.

```go
for i := 0; i < 3; i++ {
Outer: // label
	for j := 0; j < 3; j++ {
		if false {
			break Outer // label is used, even though it never executes
		}
	}
}
```

This does **not** produce an unused-label error because `break Outer` references `Outer`.

However, this is unused:

```go
for i := 0; i < 3; i++ {
Outer: // label
	for j := 0; j < 3; j++ {
		fmt.Println(i, j)
	}
}
```

There is no `break Outer`, `continue Outer`, or `goto Outer`, so `Outer` is unused.

The key rule:

- Define a label by writing `Name:`
- Refer to it with `break Name`, `continue Name`, or `goto Name`
- If runtime never reaches that statement, it can still make the label “used”
- `break`/`continue` with no label does not count as using an outer label

Labels are mainly used for control flow in nested loops.

## Does `fallthrough` run only the next case?

Yes. In Go, `fallthrough` executes the body of exactly the **next case**, without evaluating that next case’s condition.

```go
n := 2

switch n {
case 1:
	fmt.Println("one")

case 2:
	fmt.Println("two")
	fallthrough

case 3:
	fmt.Println("three")

case 4:
	fmt.Println("four")
}
```

Output:

```text
two
three
```

The switch selects `case 2`. Then:

- `fallthrough` executes `case 3`’s body.
- It stops after `case 3`.
- `case 4` does not execute.

A fallthrough chain works by adding fallthrough to each case:

```go
switch n {
case 2:
	fmt.Println("two")
	fallthrough
case 3:
	fmt.Println("three")
	fallthrough
case 4:
	fmt.Println("four")
}
```

This prints `two`, `three`, and `four`.

Important: Go switches already do not fall through automatically. You need `fallthrough` explicitly. Also, `fallthrough` can only appear as the final statement in a case and cannot be used in `switch type` statements.

## How does `goto` work, and when is it used?

A `goto` jumps directly to a labeled line inside the same function.

```go
package main

import "fmt"

func main() {
	i := 0

Start:
	fmt.Println(i)
	i++

	if i < 3 {
		goto Start
	}

	fmt.Println("Done")
}
```

Output:

```text
0
1
2
Done
```

Here:

- `Start:` defines the label.
- `goto Start` jumps back to that label.
- The loop is effectively written manually.

**Normal loops are usually better**

```go
for i := 0; i < 3; i++ {
	fmt.Println(i)
}
```

**Forward jumps cannot skip variable declarations**

This is invalid:

```go
func example() {
	goto Skip

	x := 10 // Go would need to execute this declaration before reaching later code
Skip:
	fmt.Println("Skipped")
}
```

Go prohibits jumping over variable declarations because it would cause the variable to have an unclear scope.

A jump out of a block is okay:

```go
func example() {
	for i := 0; i < 10; i++ {
		if i == 3 {
			goto Done
		}
	}

Done:
	fmt.Println("Stopped")
}
```

This does **not** jump over a declaration, and it leaves the loop.

**When goto is useful**

It can help generated code or parsers exit deeply nested operations without repeated conditions.

```go
for i := 0; i < 3; i++ {
	for j := 0; j < 3; j++ {
		if i == 1 && j == 1 {
			goto Done
		}
	}
}

Done:
fmt.Println("Finished")
```

For ordinary code, prefer:

- `break`
- `continue`
- a helper function with an early `return`
- labeled `break` for nested loops

`goto` should be uncommon; an ordinary loop or early return is clearer.

## What changed for loop variables in Go 1.22?

This change fixes a common surprise when a loop creates closures (functions that remember variables) or starts goroutines.

**The old behavior**

With older Go loop semantics, this loop used one shared `i` for every iteration:

```go
var funcs []func()

for i := 0; i < 3; i++ {
	funcs = append(funcs, func() {
		fmt.Println(i)
	})
}

for _, f := range funcs {
	f()
}
```

The functions all refer to the same `i`. By the time they run, the loop has finished and `i` is `3`, so they print:

```text
3
3
3
```

**Go 1.22+ loop behavior**

For modules declaring `go 1.22` or later in `go.mod`, a loop variable declared with `:=` gets a separate variable for each iteration:

```go
for i := 0; i < 3; i++ {
	// Each iteration has its own i.
}
```

So the same closure example prints:

```text
0
1
2
```

Each function remembers the `i` from the iteration where that function was created.

The rule applies to variables **declared in the loop** with `:=`. If you declare the variable before the loop and assign to it with `=`, it is still one shared variable:

```go
var i int
for i = 0; i < 3; i++ {
	// Same i is reused.
}
```

For now, remember: with Go 1.22+ module semantics, loop variables declared with `:=` are safer to capture in closures and goroutines.

## Are loop variables gone after the loop ends?

Not while a closure still refers to them.

When the loop finishes, the loop variables are **out of scope**—you can’t refer to them directly afterward. But each closure keeps its captured `i` alive, so it can still print that value:

```go
var funcs []func()

for i := 0; i < 3; i++ {
	funcs = append(funcs, func() {
		fmt.Println(i)
	})
}

// The loop has ended, but funcs still holds closures.
// They print 0, 1, 2.
for _, f := range funcs {
	f()
}
```

Once nothing refers to those variables anymore—for example, after the closures are discarded—they can be reclaimed by Go’s garbage collector.
