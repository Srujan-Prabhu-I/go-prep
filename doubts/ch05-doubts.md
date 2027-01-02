# Doubts: Chapter 5, Arrays, Slices and Maps

Questions I had while reading [Chapter 5](../ch05-arrays-slices-maps.md).

- [What is `len(s)` for a slice?](#what-is-lens-for-a-slice)
- [Is `cap(s)` counted from the slice start, or is it the whole array?](#is-caps-counted-from-the-slice-start-or-is-it-the-whole-array)
- [So length is start to end of the slice, and capacity is start to end of the array?](#so-length-is-start-to-end-of-the-slice-and-capacity-is-start-to-end-of-the-array)
- [What does "`append` can fill without allocating" mean?](#what-does-append-can-fill-without-allocating-mean)
- [Why did the backing array change after `append`?](#why-did-the-backing-array-change-after-append)
- [Does `append` insert into the backing array?](#does-append-insert-into-the-backing-array)
- [Do I need to know how capacity grows?](#do-i-need-to-know-how-capacity-grows)
- [What goes wrong with `make([]int, n)` followed by `append`?](#what-goes-wrong-with-makeint-n-followed-by-append)

## What is `len(s)` for a slice?

Yes. For a slice `s`, `len(s)` is the number of elements currently in the slice.

```go
s := []int{10, 20, 30}

fmt.Println(len(s)) // 3
fmt.Println(s[0])   // 10
fmt.Println(s[2])   // 30
```

It differs from `cap(s)`, which is the number of elements available from the slice’s starting position:

```go
s := make([]int, 3, 5)

fmt.Println(len(s)) // 3 — only 3 elements are accessible
fmt.Println(cap(s)) // 5 — slice could grow to 5 elements
```

`len(s)` and `cap(s)` are both numbers, but `len` is the slice’s current length, while `cap` is its underlying allocated capacity.

## Is `cap(s)` counted from the slice start, or is it the whole array?

`cap(s)` is the backing-array capacity **from the slice’s starting position**, not necessarily the backing array’s total length.

```go
backing := []int{10, 20, 30, 40, 50}
s := backing[1:3]

fmt.Println(s)         // [20 30]
fmt.Println(len(s))    // 2
fmt.Println(cap(s))    // 4
fmt.Println(backing)   // [10 20 30 40 50]
```

Here:

- `len(s) = 2`: 2 elements are currently in the slice.
- `cap(s) = 4`: from index `1` in the backing array, 4 positions remain (`20,30,40,50`).
- Backing array length = `5`, but `cap(s)` is `5 - 1 = 4`.

A slice does not have to start at the beginning of the backing array. Thus:

```text
capacity = backing array length - slice's starting offset
```

## So length is start to end of the slice, and capacity is start to end of the array?

Exactly.

- **Length:** number of elements visible in the slice, from its starting position to its ending position.
- **Capacity:** number of elements available from the slice’s starting position through the end of its backing array.

```go
backing := []int{10, 20, 30, 40, 50}
s := backing[1:3] // [20, 30]

len(s) // 2  — from 20 through 30
cap(s) // 4  — from 20 through 50
```

The extra capacity is useful because it allows `append(s, 60)` to reuse backing-array positions. Append after capacity will allocate a new backing array.

## What does "`append` can fill without allocating" mean?

Yes—when `append` has enough remaining capacity, it extends the slice using its existing backing array. It does **not** allocate a new backing array.

```go
backing := []int{10, 20, 30, 40, 50}
s := backing[1:3] // len = 2, cap = 4

s = append(s, 60) // uses backing array position 3
```

Before and after:

```text
backing: [10 20 30 40 50]
s before:      [20 30]
s after:       [20 30 60]
```

Now `backing` is also updated:

```go
fmt.Println(backing) // [10 20 30 60 50]
```

Only the slice header may be assigned a new value to extend `len(s)`:

```text
s = append(s, 60)
│ └── no backing-array allocation because cap(s) > len(s)
└──── s header is updated
```

When the appended elements exceed capacity, `append` allocates a **new backing array**, usually larger, and copies the existing elements into it:

```go
s = append(s, 70) // len = 4, cap = 4: fills the last spare slot
s = append(s, 80) // exceeds capacity, so allocates a new backing array
```

If `append` allocates, changes through the returned slice will no longer affect the old backing array.

## Why did the backing array change after `append`?

Because `s` and `backing` share the **same backing array**.

```go
backing := []int{10, 20, 30, 40, 50}
s := backing[1:3] // [20, 30], len = 2, starts at backing[1]

s = append(s, 60)
```

`append` calculates the next position using:

```text
slice starting index + current length = 1 + 2 = 3
```

So it writes `60` into `backing[3]`, replacing `40`:

```text
backing: [10, 20, 30, 40, 50]
                         ^ backing[3]

after append:
backing: [10, 20, 30, 60, 50]
```

Therefore:

```go
fmt.Println(s)       // [20 30 60]
fmt.Println(backing) // [10 20 30 60 50]
```

This change occurs only because `append` still had unused capacity:

```go
len(s) == 2
cap(s) == 4
```

If `append` exceeds capacity, it creates a new backing array, so the original `backing` will not change.

## Does `append` insert into the backing array?

`append` means **adding at the end of the slice**, not inserting into the middle or shifting elements.

It writes at the next backing-array position:

```go
backing := []int{10, 20, 30, 40, 50}
s := backing[1:3] // [20, 30]

s = append(s, 60)
```

It replaces `backing[3]` (`40`) with `60`; it does not insert `60` between `30` and `40` or shift `40` and `50`.

```text
before: backing [10 20 30 40 50]
       s       [20 30]

after:  backing [10 20 30 60 50]
        s       [20 30 60]
```

`append` cannot insert in the middle. Use `slices.Insert(s, i, 60)`, or shift the elements yourself:

```go
i := 1
s = append(s, 0)       // make room at the end
copy(s[i+1:], s[i:])   // shift elements right
s[i] = 60              // insert
```

## Do I need to know how capacity grows?

You don’t need to know the exact growth algorithm for normal Go programming.

The key is:

- **`len`** = elements currently in the slice.
- **`cap`** = extra storage currently available.
- When capacity runs out, `append` allocates a larger backing array and copies existing elements.
- The exact amount of extra capacity is **implementation-dependent** and is not a guarantee.

```go
s = append(s, 6)
fmt.Println(len(s)) // 5
fmt.Println(cap(s)) // 6
```

This extra capacity reduces repeated allocations: future appends may fit until the new capacity is reached. The allocation pattern is amortized and may change across Go releases.

For DSA, remember only:

```go
append can reuse capacity
append may allocate
```

The exact formula for capacity growth is unnecessary unless you are studying Go internals or profiling performance.

## What goes wrong with `make([]int, n)` followed by `append`?

`make([]int, n)` creates a slice that already has **length `n`**, filled with zeros. So `append` adds after those zeros.

```go
nums := make([]int, 3)
nums = append(nums, 10, 20)

fmt.Println(nums) // [0 0 0 10 20]
```

If you want to build a slice by appending, give it length `0` and capacity `n` instead:

```go
nums := make([]int, 0, 3)
nums = append(nums, 10, 20, 30)

fmt.Println(nums) // [10 20 30]
```

Or, if you want a slice of length `n` from the start, fill its positions by index:

```go
nums := make([]int, 3)
nums[0] = 10
nums[1] = 20
nums[2] = 30

fmt.Println(nums) // [10 20 30]
```

So: use `append` with `make([]int, 0, n)`, or use index assignment with `make([]int, n)`.
