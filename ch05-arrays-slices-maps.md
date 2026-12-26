# Chapter 5: Arrays, Slices and Maps

Slices and maps are the two collections you use every day in Go, and both behave in surprising ways if you don't know what's underneath. This chapter shows how to use them, the rules and traps, and how they work inside. It's one of the most-asked areas in Go interviews.

The three types differ in what a variable of that type holds. An **array** variable holds the elements themselves. A **slice** variable holds a descriptor (pointer, length, capacity) of a section of an array stored elsewhere. A **map** variable holds a pointer to a hash table. That difference explains nearly every rule about copying, sharing and `nil` in this chapter.

## 5.1 Arrays

An **array** is a fixed-length sequence of elements of one type, stored contiguously. The length is part of the type: `[3]int`. Because elements are contiguous and equally sized, the address of `a[i]` is `base + i × size`, so indexing takes constant time.

Indexes run from 0 to `len(a) - 1`. The compiler rejects constant indexes that are out of range; others are checked at run time and panic if invalid (a **bounds check**).

There are three ways to create one:

- `var a [3]int`: three zeros.
- `[3]int{1, 2, 3}`: with these values.
- `[...]string{"x", "y"}`: count the values for me.

```go
package main

import "fmt"

func main() {
	var a [3]int // [0 0 0]
	b := [3]int{1, 2, 3}
	c := [...]string{"x", "y"} // length counted by the compiler: [2]string
	d := b                     // copies all 3 elements
	d[0] = 100
	fmt.Println(a, b, d, len(c))
	fmt.Println(b == [3]int{1, 2, 3}) // arrays are comparable
	fmt.Printf("%T\n", c)
}
```

```output
[0 0 0] [1 2 3] [100 2 3] 2
true
[2]string
```

`d := b` made a full **copy**, so changing `d[0]` left `b` alone. That differs from Java, where `d` and `b` would be the same array.

**The rules:**

- The length is **part of the type**: `[3]int` and `[4]int` are different types. The length must be a constant.
- Arrays are **values**. Assigning or passing an array copies every element.
- Arrays of comparable elements can be compared with `==` and used as map keys.

**When to use arrays:** rarely in everyday code. They fit **fixed-size values**: a SHA-256 hash (`[32]byte`), an IPv4 address (`[4]byte`), a fixed-size map key such as `[2]int` for grid coordinates, or a small lookup table. For everything else, use slices. Arrays are mainly important because **every slice is built on one**.

## 5.2 Slices: the basics

A **slice** describes a contiguous section of an underlying array, called its **backing array**. The type `[]T` doesn't include a length, so one slice type works for any number of elements. A slice value has three parts:

- a **pointer** to its first element,
- its **length**, `len(s)`: the number of elements it contains,
- its **capacity**, `cap(s)`: the number of elements from its first element to the end of the backing array.

`0 <= len(s) <= cap(s)` always holds. Only elements below `len` are accessible by index. The ones between `len` and `cap` are allocated but unused room, which `append` can fill without allocating. (Java's `ArrayList` has the same length/capacity split, but hides the capacity and never shares its array.)

The basic operations:

- `append(s, 4, 5)` adds items and gives back the updated slice.
- `make([]int, 3, 10)` creates a slice of length 3, with room for 10.
- `s[1:3]` takes a part: from index 1 up to, **but not including**, index 3.

```go
package main

import "fmt"

func main() {
	s := []int{1, 2, 3} // slice literal (no length in the brackets)
	s = append(s, 4, 5)
	fmt.Println(s, len(s), cap(s))

	m := make([]int, 3, 10) // length 3 (zeros), capacity 10
	fmt.Println(m, len(m), cap(m))

	part := s[1:3] // elements 1 and 2: [low, high)
	fmt.Println(part, s[:2], s[3:])

	var n []int  // nil slice
	e := []int{} // empty, non-nil slice
	fmt.Println(n == nil, e == nil, len(n), len(e))
	n = append(n, 7) // appending to nil is fine
	fmt.Println(n)
}
```

```output
[1 2 3 4 5] 5 6
[0 0 0] 3 10
[2 3] [1 2] [4 5]
true false 0 0
[7]
```

After adding two items, the length is 5 but the capacity is 6: Go made the new array a little bigger than needed, ready for the next `append`. `n`, a slice that was never given a value, is `nil`, yet appending to it works.

**The rules:**

- `len(s)` is how many elements the slice has; `cap(s)` is how many fit in its backing array from the slice's start.
- `s[low:high]` includes `low` and excludes `high`. Missing bounds default to `0` and `len(s)`. Indexing past `len` panics, even if `cap` is larger.
- `append` returns the slice, **which may be a different one**. Always assign the result: `s = append(s, x)`.
- `make([]T, len, cap)` creates a slice with `len` zero elements and room for `cap`.
- A **nil slice** and an **empty slice** both have length 0 and behave the same for `len`, `range` and `append`. The visible differences: `== nil`, and JSON encoding (`nil` becomes `null`, empty becomes `[]`).

**When to use `make` with capacity:** whenever you know roughly how many elements you'll add. `out := make([]Row, 0, len(input))` followed by `append` avoids repeated growth and copying. A common bug is `make([]int, n)` followed by `append`: you get `n` zeros **followed by** the new values. Use `make([]int, 0, n)` for appending, or `make([]int, n)` with index assignment.

**Nil or empty slice: which to return?** Return `nil` (`var out []T`) by default. Use `[]T{}` only when the difference matters to a consumer, such as a JSON API that must send `[]` instead of `null`.

## 5.3 Under the hood: the slice header

A slice is a small struct of three words, passed around by value:

![The slice header of s (ptr, len 5, cap 6) and a second header for part (len 2, cap 5), both pointing into the same backing array](diagrams/slice-header.svg)

Slicing (`s[1:3]`) creates a **new header pointing into the same array**. No elements are copied. That's why slicing is cheap, and why changes through one slice are visible through another:

```go
package main

import "fmt"

func main() {
	base := []int{1, 2, 3, 4, 5}
	part := base[1:3]
	part[0] = 99
	fmt.Println(base, part, len(part), cap(part))
}
```

```output
[1 99 3 4 5] [99 3] 2 4
```

`part` starts at index 1 of the array, so its capacity runs to the end of the array: 4.

### How `append` works

`append(s, x)` never changes the variable `s`; it returns a new header. Whether the result shares the old backing array depends on the capacity:

1. If `len < cap`, append writes the new element into the existing array, after the last element, and returns a header with `len + 1`. **The array is shared.**
2. If `len == cap`, append allocates a **new, larger array**, copies the elements, writes the new one, and returns a header pointing to the new array. The old array is no longer shared with the result.

You can't tell from the call which case happened. That's the source of the classic aliasing bug:

```go
package main

import "fmt"

func main() {
	base := make([]int, 3, 10) // spare capacity
	a := append(base, 1)
	b := append(base, 2) // writes into the SAME slot as a's 1
	fmt.Println(a, b)

	full := []int{0, 0, 0} // len == cap
	c := append(full, 1)
	d := append(full, 2) // each append allocates a new array
	fmt.Println(c, d)
}
```

```output
[0 0 0 2] [0 0 0 2]
[0 0 0 1] [0 0 0 2]
```

In the first half, `base` has spare room, so both appends wrote into the **same** next slot. The second one overwrote the first, and `a` changed without you touching it. In the second half there was no spare room, so each append made its own new array.

The same code behaves differently depending on the capacity. Rules that keep you safe:

- Treat the slice you passed to `append` as **used up**: only use the returned slice.
- When two slices must grow independently from a shared base, copy first (`slices.Clone(base)`), or cap the base with a **full slice expression** `s[low:high:max]`, which sets `cap = max - low`. With `cap == len`, the next `append` must copy:

```go
package main

import "fmt"

func main() {
	base := make([]int, 3, 10)
	safe := base[:3:3] // len 3, cap 3
	a := append(safe, 1)
	b := append(safe, 2)
	fmt.Println(a, b)
}
```

```output
[0 0 0 1] [0 0 0 2]
```

### How much capacity grows

Growing by a constant amount each time would copy the whole array every few appends, making *n* appends cost O(n²). Go grows by a **factor** instead, so the copies form a geometric series whose sum is proportional to *n*. This program prints the capacity each time it changes:

```go
package main

import "fmt"

func main() {
	var s []int
	last := -1
	for i := 0; i < 3000; i++ {
		s = append(s, i)
		if cap(s) != last {
			fmt.Print(cap(s), " ")
			last = cap(s)
		}
	}
	fmt.Println()
}
```

```output
4 8 16 32 64 128 256 512 848 1280 1792 2560 3408
```

Measured on Go 1.27. The current rule (the exact numbers are an implementation detail and change between versions):

- **Below 256 elements, capacity doubles.**
- **From 256, growth slows smoothly toward about 1.25×** (`newcap += (newcap + 3*256) / 4`), so big slices don't waste half their memory.
- The result is then **rounded up to a memory size class** of the allocator, which is why you see 848 instead of 832.
- In recent Go versions, when a slice's backing array doesn't have to live on the heap (escape analysis, Chapter 14), the first `append` can use a 32-byte buffer on the stack. That's why this run starts at capacity 4 (`4 × 8 bytes`), not 1. A `[]byte` starts at 32.

Growth is **amortised O(1)**: each element is copied only a constant number of times on average, even though an individual `append` occasionally copies everything.

### `copy`

Assigning a slice copies only its header, so both variables share the elements. The built-in `copy(dst, src)` copies the **elements** into the memory `dst` already refers to. The number copied is the smaller of the two lengths; capacity is ignored:

```go
package main

import "fmt"

func main() {
	src := []int{1, 2, 3, 4}
	dst := make([]int, 2)
	n := copy(dst, src) // copies min(len(dst), len(src)) elements
	fmt.Println(n, dst)
}
```

```output
2 [1 2]
```

`copy(dst, src)` copies elements into an existing slice and returns how many it copied. It's correct even when the two slices overlap. It never grows `dst`. For "make an independent copy", use `slices.Clone(s)`.

## 5.4 Everyday slice operations (the `slices` package)

The `slices` package contains generic functions (Chapter 10) for searching, sorting and modifying slices. Three parts of the program need explanation:

- **`slices.BinarySearch`** requires a slice sorted in ascending order and takes O(log n). It returns the position and whether the value was found; if it wasn't, the position is where it would have to be inserted to keep the order.
- **`slices.SortStableFunc`** takes a **comparison function** returning a negative number, zero or a positive number when `a` sorts before, equal to or after `b`. `cmp.Compare` produces exactly that. **Stable** means equal elements keep their original relative order.
- **`[][]int`** is a slice whose elements are slices. It isn't one contiguous matrix: every row has its own header and backing array, can have its own length, and must be allocated separately.

```go
package main

import (
	"cmp"
	"fmt"
	"slices"
)

type User struct {
	Name string
	Age  int
}

func main() {
	s := []int{5, 2, 8, 2}
	fmt.Println(slices.Contains(s, 8), slices.Index(s, 2))

	slices.Sort(s)
	fmt.Println(s)
	i, found := slices.BinarySearch(s, 5)
	fmt.Println(i, found)

	s = slices.Insert(s, 1, 100) // insert at index 1
	s = slices.Delete(s, 0, 1)   // delete s[0:1]
	fmt.Println(s)

	s = slices.Compact(s) // remove consecutive duplicates
	fmt.Println(s, slices.Max(s))

	users := []User{{"ravi", 30}, {"asha", 21}, {"kiran", 30}}
	slices.SortStableFunc(users, func(a, b User) int {
		return cmp.Compare(a.Age, b.Age)
	})
	fmt.Println(users)

	evens := slices.DeleteFunc([]int{1, 2, 3, 4}, func(x int) bool { return x%2 == 1 })
	fmt.Println(evens)

	grid := make([][]int, 2) // 2D: a slice of slices
	for r := range grid {
		grid[r] = make([]int, 3)
	}
	grid[1][2] = 7
	fmt.Println(grid)
}
```

```output
true 1
[2 2 5 8]
2 true
[100 2 5 8]
[100 2 5 8] 100
[{asha 21} {ravi 30} {kiran 30}]
[2 4]
[[0 0 0] [0 0 7]]
```

| Need | Use |
|---|---|
| sort | `slices.Sort(s)`, `slices.SortFunc(s, cmp)`; `SortStableFunc` keeps equal elements in their original order |
| search | `slices.Contains`, `slices.Index`, `slices.IndexFunc`; `slices.BinarySearch` on sorted data |
| insert / remove | `slices.Insert`, `slices.Delete`, `slices.DeleteFunc` (filter) |
| copy | `slices.Clone` |
| compare | `slices.Equal` (`==` doesn't work on slices); `slices.EqualFunc` for elements that `==` can't compare |
| others | `slices.Reverse`, `slices.Max`, `slices.Min`, `slices.Compact` |

**Stack and queue:** push is `s = append(s, x)`; pop from a stack is `x, s = s[len(s)-1], s[:len(s)-1]`; dequeue is `x, s = s[0], s[1:]`. For a heavy-use queue, `s[1:]` keeps the old front of the array in memory until the next growth copy; a ring buffer or `container/list` (a doubly linked list) avoids that. For a priority queue, use `container/heap`, which turns a slice type of yours into a binary heap (DSA handbook, Chapter 15).

`slices.Delete` and `slices.DeleteFunc` **modify the original slice** and set the now-unused elements at the end to zero (since Go 1.22), so the old slice variable shows the zeros. Always use the returned slice.

## 5.5 Memory traps with slices

**A small slice keeps its whole array alive.** If you read a 10 MB file into a slice and keep `data[:16]`, the full 10 MB array can't be garbage collected while the small slice exists. Copy what you need: `header := slices.Clone(data[:16])`.

**Pointers in removed elements.** Shrinking `s = s[:n]` leaves the elements after `n` in the array. If they are pointers, the objects they point to stay alive. `clear(s[n:])`, which sets those elements to zero, before shrinking (or `slices.Delete`, which does it for you) lets the GC free them.

## 5.6 Maps

A **map** `map[K]V` is an unordered collection of key–value pairs with unique keys, implemented as a hash table. Lookup, insertion and deletion take O(1) time on average. `K` must be a **comparable** type, because finding a key ends with an `==` comparison; `V` can be any type.

- `ages["asha"] = 21` adds the pair, or replaces the old value.
- `ages["asha"]` reads it.
- `delete(ages, "asha")` removes it.

Indexing a missing key is not an error: it yields the zero value of `V`. The two-result form, `age, ok := ages["nobody"]`, also reports whether the key was present, which is the only way to distinguish an absent key from a stored zero.

Go has no set type. The idiom is `map[T]struct{}`: `struct{}` is a type with no fields and size 0, `struct{}{}` is its only value, and so the map stores keys only. The end of the program shows it, along with counting:

```go
package main

import "fmt"

func main() {
	ages := map[string]int{"asha": 21, "ravi": 30}
	ages["kiran"] = 25 // insert or update
	fmt.Println(ages["asha"], len(ages))

	fmt.Println(ages["nobody"]) // missing key: zero value, no error
	if age, ok := ages["nobody"]; !ok {
		fmt.Println("not found", age)
	}

	delete(ages, "ravi") // deleting a missing key is a no-op
	fmt.Println(ages)    // fmt prints maps with sorted keys

	counts := make(map[string]int, 100) // size hint: room for ~100 entries
	for _, w := range []string{"go", "is", "go"} {
		counts[w]++ // zero value makes counting easy
	}
	fmt.Println(counts)

	seen := map[string]struct{}{} // a set: empty struct values take no memory
	seen["x"] = struct{}{}
	_, has := seen["x"]
	fmt.Println(has)
}
```

```output
21 3
0
not found 0
map[asha:21 kiran:25]
map[go:2 is:1]
true
```

**The rules:**

- Reading a missing key returns the **zero value**. Use the **comma-ok** form `v, ok := m[k]` whenever zero is a valid stored value.
- Keys must be **comparable**: numbers, strings, booleans, pointers, channels, interfaces, and arrays or structs made of those. Slices, maps and functions can't be keys. (An interface key holding a slice compiles but **panics** at run time.)
- `len(m)` counts entries. `delete(m, k)` removes one. `clear(m)` (Go 1.21+) removes all.
- **A nil map can be read but not written:**

```go
package main

import "fmt"

func main() {
	var m map[string]int
	fmt.Println(m["x"], len(m))
	m["x"] = 1
}
```

```output
0 0
panic: assignment to entry in nil map
...
```

A map struct field or package variable declared with `var` is `nil` until you `make` it. This is a very common panic in real code.

- **Map elements are not addressable.** You can't take `&m[k]` or assign to a field of a struct value stored in a map:

```go
package main

type User struct{ Age int }

func main() {
	users := map[string]User{"asha": {21}}
	users["asha"].Age = 22
}
```

```output
compile error
cannot assign to struct field users["asha"].Age in map
```

Either read, modify and write back (`u := users["asha"]; u.Age = 22; users["asha"] = u`), or store pointers (`map[string]*User`). The reason: the map may move its entries in memory when it grows, so a pointer to an entry would dangle.

### Common map patterns

| Pattern | Code |
|---|---|
| count | `counts[k]++` |
| group | `groups[k] = append(groups[k], v)` (appending to a missing key's nil slice works) |
| set | `map[T]struct{}`; or `map[T]bool` when readability matters more than a few bytes |
| check and get | `if v, ok := m[k]; ok { … }` |
| sorted iteration | `for _, k := range slices.Sorted(maps.Keys(m))` |
| copy | `maps.Clone(m)` (shallow) |
| compare | `maps.Equal(a, b)` (`==` only works against `nil`) |

### Maps are not safe for concurrent use

If one goroutine writes a map while another reads or writes it, the program may crash with `fatal error: concurrent map writes` (or `concurrent map read and map write`). This is a **fatal error, not a panic**: `recover` can't catch it, and the whole process dies. Protect shared maps with a `sync.Mutex` or `sync.RWMutex`, or use `sync.Map` for its narrow use cases (Chapter 13). Many concurrent reads with no writer are safe.

## 5.7 Under the hood: maps

A **hash table** computes a **hash** of the key, an integer derived from its contents, and uses it to choose where the entry is stored. A lookup recomputes the hash and goes directly to that position. Different keys can lead to the same position (a **collision**), so the table must also store the keys and compare them. The **load factor** is the fraction of slots in use; as it rises, collisions become more frequent, and the table grows when it passes a threshold.

- A map variable is a **pointer** to a runtime hash table. Copying a map variable or passing it to a function copies the pointer, so both refer to the same table. That's why `make` is needed and why the zero value is `nil`.
- Since **Go 1.24**, maps use **Swiss tables**. Entries are stored in groups of 8 slots, each group with an 8-byte control word holding 7 bits of every slot's hash. A lookup computes the hash, jumps to a group, and checks all 8 control bytes at once with a few bit operations, then compares full keys only for matches. Collisions are handled by probing to the next group, not by linked lists.
- A big map is split into several tables of at most 1024 slots, with a directory in front. When one table fills up (load factor 7/8), only **that table** is split or doubled. Growth pauses stay short even for huge maps.
- **Hashing uses a random seed per map,** which is one reason iteration order is unpredictable, and it protects against attackers who craft keys that all collide (hash flooding).
- **Maps don't shrink.** Deleting entries frees the slots for reuse, but the memory isn't returned. After deleting most of a large map, copy the survivors into a new map to release memory.
- Lookups, inserts and deletes are **O(1) on average**.

> **Coming from Java:** a Go map behaves like a `HashMap` that is a built-in type: no boxing of `int` keys, no `equals`/`hashCode` to write (struct keys compare all fields), no `ConcurrentModificationException` (but also no thread safety). Before Go 1.24, Go maps used buckets with overflow chains, which is closer to Java's design. Older interview answers describe that version.

## Interview questions

<details>
<summary>What is the difference between an array and a slice?</summary>

An array has a fixed length that is part of its type, and it is a value: assigning or passing it copies all elements. A slice is a header (pointer, length, capacity) that refers to a section of an underlying array; copying a slice copies only the header, so slices share data. Slices can grow with `append`; arrays can't.
</details>

<details>
<summary>What are <code>len</code> and <code>cap</code> of a slice?</summary>

`len` is the number of elements the slice currently holds; `cap` is how many elements fit in the backing array from the slice's first element to the end of the array. `append` can grow `len` up to `cap` without allocating.
</details>

<details>
<summary>How does <code>append</code> grow a slice?</summary>

If there's spare capacity, it writes into the existing array. Otherwise it allocates a bigger array, copies the elements and returns a slice pointing to it. Capacity roughly doubles for small slices and grows by about 1.25× for large ones (from 256 elements), rounded up to allocator size classes. The amortised cost is O(1) per element.
</details>

<details>
<summary>Why must you write <code>s = append(s, x)</code>?</summary>

`append` may return a slice header with a different length and possibly a different backing array. The original variable keeps its old length (and maybe the old array) unless you assign the result.
</details>

<details>
<summary>Two slices share a backing array, and both are appended to. What can go wrong?</summary>

If the base had spare capacity, both appends write into the same array slot, so one overwrites the other's data. If it had none, each gets its own new array. Avoid it by cloning first or capping capacity with a full slice expression `s[a:b:b]`.
</details>

<details>
<summary>Nil slice vs empty slice?</summary>

Both have length 0 and work with `len`, `range` and `append`. A nil slice equals `nil` and has no backing array; an empty slice (`[]int{}`) is non-nil. JSON encodes `nil` as `null` and empty as `[]`. Return nil by default.
</details>

<details>
<summary>How can a small slice cause a memory leak?</summary>

A slice keeps its entire backing array alive. Holding a few bytes sliced from a large buffer prevents the whole buffer from being freed. Copy the needed part (`slices.Clone`).
</details>

<details>
<summary>What happens when you read a missing key from a map? Write to a nil map?</summary>

Reading a missing key returns the zero value of the value type (use `v, ok := m[k]` to tell absent from zero). Reading a nil map is also fine. Writing to a nil map panics with "assignment to entry in nil map".
</details>

<details>
<summary>Which types can be map keys?</summary>

Comparable types: numbers, strings, booleans, pointers, channels, interfaces, and arrays or structs built only from comparable types. Slices, maps and functions can't. An interface key whose dynamic value is a slice panics at run time.
</details>

<details>
<summary>Is a Go map thread-safe? What happens if it is used concurrently?</summary>

No. Concurrent writes, or a write concurrent with reads, can trigger a fatal runtime error ("concurrent map writes") that kills the process and can't be recovered. Use a mutex, `sync.RWMutex`, or `sync.Map` for specific patterns.
</details>

<details>
<summary>Why can't you write <code>m[k].Field = v</code>?</summary>

Map elements aren't addressable, because the map can move entries when it grows. Read the struct, modify the copy and store it back, or store pointers in the map.
</details>

<details>
<summary>How are Go maps implemented?</summary>

As hash tables. Since Go 1.24 they use Swiss tables: groups of 8 slots with a control word of hash fragments, probed several slots at a time, split into tables of up to 1024 slots behind a directory so growth is incremental. Hashing is seeded randomly per map. Average O(1) operations; memory isn't released on delete.
</details>

## Predict the output

**Puzzle 1**

```go
package main

import "fmt"

func main() {
	s := []int{1, 2, 3, 4, 5}
	t := s[1:3]
	t = append(t, 99)
	fmt.Println(s, t, len(t), cap(t))
}
```

<details>
<summary>Answer</summary>

```output
[1 2 3 99 5] [2 3 99] 3 4
```

`t` has length 2 and capacity 4 (it runs to the end of `s`'s array). The append fits in capacity, so it writes 99 into the shared array, overwriting `s[3]`.
</details>

**Puzzle 2**

```go
package main

import "fmt"

func add(s []int) {
	s = append(s, 4)
	s[0] = 100
}

func main() {
	a := make([]int, 3, 3)
	add(a)
	b := make([]int, 3, 4)
	add(b)
	fmt.Println(a, b, len(b), b[:4])
}
```

<details>
<summary>Answer</summary>

```output
[0 0 0] [100 0 0] 3 [100 0 0 4]
```

For `a` (no spare capacity), `append` inside `add` allocates a new array, so `s[0] = 100` changes only the new array. For `b` (spare capacity), `append` writes 4 into the shared array and `s[0] = 100` changes the shared array too. But the caller's `b` still has length 3; re-slicing to `b[:4]` reveals the hidden 4.
</details>

**Puzzle 3**

```go
package main

import "fmt"

func main() {
	m := map[string][]int{}
	m["a"] = append(m["a"], 1)
	m["a"] = append(m["a"], 2)
	v, ok := m["b"]
	fmt.Println(m, v == nil, ok, len(m))
}
```

<details>
<summary>Answer</summary>

```output
map[a:[1 2]] true false 1
```

A missing key returns a nil slice, and appending to nil works, so grouping needs no "if missing, create" step. Reading `m["b"]` does **not** insert the key, so the length stays 1.
</details>

**Puzzle 4**

```go
package main

import "fmt"

func main() {
	x := []int{1, 2, 3}
	y := x[:2]
	z := append(y, 10)
	x[0] = 0
	fmt.Println(x, y, z)
	z = append(z, 20)
	z[1] = 7
	fmt.Println(x, y, z)
}
```

<details>
<summary>Answer</summary>

```output
[0 2 10] [0 2] [0 2 10]
[0 2 10] [0 2] [0 7 10 20]
```

`y` has capacity 3, so `append(y, 10)` writes into `x[2]`: all three share one array, and `x[0] = 0` shows up in all of them. The second append exceeds capacity 3, so `z` moves to a new array. After that, `z[1] = 7` no longer affects `x` or `y`.
</details>
