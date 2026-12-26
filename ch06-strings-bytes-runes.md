# Chapter 6: Strings, Bytes and Runes

A Go string is an immutable sequence of **bytes**, usually holding UTF-8 text. Most confusion about strings in Go comes from mixing up bytes and characters. This chapter covers that difference, the `strings`, `strconv` and `bytes` packages, and how to build strings efficiently.

## 6.1 Bytes vs runes

Four terms that are often confused:

- **Unicode** assigns every character a number, its **code point**, written `U+0041` (`A`, 65) or `U+00E9` (`é`, 233). It says nothing about storage.
- **UTF-8** is an **encoding**: a rule for representing code points as bytes. It is variable-width: 1 byte up to U+007F (ASCII), 2 up to U+07FF, 3 up to U+FFFF (most Indian scripts), and 4 beyond that (emoji).
- A **byte** (`uint8`) is one 8-bit unit of that encoding.
- A **rune** (`int32`) is one code point.

UTF-8 has two properties Go relies on. ASCII text is already valid UTF-8. And it is **self-synchronising**: every continuation byte has the form `10xxxxxx`, which no first byte has, so a decoder can find the next character boundary from any position.

A Go **string** is a read-only sequence of bytes. The type doesn't record an encoding: by convention the contents are UTF-8, and only certain operations (`range`, conversion to `[]rune`) interpret them that way. In `"héllo"` the two views differ, with 5 code points in 6 bytes:

```go
package main

import (
	"fmt"
	"unicode/utf8"
)

func main() {
	s := "héllo"
	fmt.Println(len(s), utf8.RuneCountInString(s)) // bytes vs characters
	fmt.Println(s[0], s[1], string(s[0]))          // indexing gives BYTES

	for i, r := range s { // range decodes UTF-8: gives runes
		fmt.Printf("%d:%c ", i, r)
	}
	fmt.Println()

	rs := []rune(s) // decode into code points
	fmt.Println(len(rs), string(rs[1]))
	fmt.Printf("%q %q\n", s[1:3], s[:2]) // s[:2] cuts é in half
}
```

```output
6 5
104 195 h
0:h 1:é 3:l 4:l 5:o 
5 é
"é" "h\xc3"
```

`s[0]` printed `104`, not `h`, because indexing gives you a byte, and a byte is a number. In the loop, the position jumps from 1 to 3 because `é` takes up positions 1 and 2.

**The rules:**

- `len(s)` is the number of **bytes**, not characters. `é` takes 2 bytes in UTF-8, so `"héllo"` has 6 bytes and 5 characters.
- `s[i]` is a **byte** (`uint8`). Slicing `s[a:b]` uses byte positions, and can cut a character in half: `s[:2]` above keeps `h` plus only the first byte of `é` (`\xc3`), which is no longer valid UTF-8.
- `for i, r := range s` decodes UTF-8: `r` is a **rune** (a Unicode code point, `int32`), and `i` is the byte index where it starts. That's why the indexes jump from 1 to 3.
- `[]rune(s)` converts to code points (allocating a new slice); `utf8.RuneCountInString(s)` counts them without allocating.
- Invalid UTF-8 bytes don't cause errors: `range` produces `U+FFFD` (�) for each bad byte.
- Go source files are UTF-8, so string literals are UTF-8. But a string can hold **any bytes** (a JPEG, a protobuf message). Nothing checks it's valid text unless you call `utf8.ValidString`.

| Want | Use |
|---|---|
| size in bytes (buffers, network, DB limits) | `len(s)` |
| number of characters | `utf8.RuneCountInString(s)` |
| loop over characters | `for _, r := range s` |
| random access to characters, reversing | `[]rune(s)` |
| loop over raw bytes | `for i := 0; i < len(s); i++ { s[i] }` |

A "character" as a user sees it can be more than one rune: an emoji with a skin-tone modifier, or a letter plus a combining accent. Handling those **grapheme clusters** needs a library (`golang.org/x/text` or `github.com/rivo/uniseg`). Interviewers rarely go that far, but mentioning it shows depth.

### String literals

A **literal** is source-code notation for a fixed value. Go has two string literal forms and one rune literal form:

- `"double quotes"`, an **interpreted literal**: backslash **escapes** are processed. `\n` is a newline, `\t` a tab, `\"` a quote, `\\` a backslash, and `\u00e9` the code point U+00E9 (`é`).
- `` `backticks` ``, a **raw literal**: everything is taken literally, and it may span lines. Use it for regular expressions, SQL, JSON and templates. It can't contain a backtick.
- `'x'`, a **rune literal**: an `int32`, not a string. `'a'` is 97.

```go
package main

import "fmt"

func main() {
	a := "tab:\t newline:\\n quote:\" unicode:\u00e9"
	b := `raw: \t \n "no escapes"
second line`
	fmt.Println(a)
	fmt.Println(b)
	r := 'é' // rune literal: single quotes
	fmt.Println(r, string(r))
}
```

```output
tab:	 newline:\n quote:" unicode:é
raw: \t \n "no escapes"
second line
233 é
```

## 6.2 Immutability and building strings

A string is **immutable**: no operation can change its bytes after it is created. That makes strings safe to share between goroutines without locks, safe as map keys, and cheap to pass and slice, since nobody can modify the shared bytes. A string **variable** can still be assigned a different string.

So `s[0] = 'H'` is a compile error, and every "modification" creates a new string. To change bytes, convert to a `[]byte`, which **copies**:

```go
package main

import "fmt"

func main() {
	s := "hello"
	b := []byte(s) // copy
	b[0] = 'H'
	fmt.Println(s, string(b))

	r := []rune("héllo")
	r[1] = 'e'
	fmt.Println(string(r))
}
```

```output
hello Hello
hello
```

### Concatenation and `strings.Builder`

**Concatenation** (`a + b`) allocates a new string of length `len(a) + len(b)` and copies both operands into it. In a loop, every step copies everything accumulated so far.

`strings.Builder` avoids that by holding a growable `[]byte`, appended to with amortised O(1) cost per byte. `String()` returns its contents **without copying**, which is safe because the builder only ever appends after those bytes. `strings.Join` computes the total length first and allocates once. (`Fprintf` writes formatted output to any `io.Writer`; It has to modify the builder, so it needs its address, `&sb`.)

```go
package main

import (
	"fmt"
	"strings"
)

func main() {
	var sb strings.Builder
	for i := 0; i < 3; i++ {
		fmt.Fprintf(&sb, "row%d;", i) // Builder is an io.Writer
	}
	sb.WriteString("end")
	fmt.Println(sb.String(), sb.Len())

	parts := []string{"a", "b", "c"}
	fmt.Println(strings.Join(parts, ", "))
}
```

```output
row0;row1;row2;end 18
a, b, c
```

`s += x` copies the whole string every time. Doing it in a loop of n pieces costs O(n²) bytes copied. Choose:

| Situation | Use |
|---|---|
| joining a few strings once | `+` is fine and readable |
| joining a slice with a separator | `strings.Join` |
| building in a loop | `strings.Builder` (call `sb.Grow(n)` first if you know the size) |
| formatting values | `fmt.Sprintf` (convenient, but slower: it inspects types at run time) |
| building bytes for I/O | `bytes.Buffer`, or append to a `[]byte` |

A `strings.Builder` must not be copied after use (it panics). Pass it by pointer.

## 6.3 The `strings` package

The `strings` package has functions for searching, splitting, trimming and replacing. None modifies its argument. Functions that produce text return a string, which may share memory with the input when the result is a substring (`TrimSpace`, `Cut`, the parts from `Split`) or be newly allocated (`ReplaceAll`, `ToUpper`, `Repeat`):

```go
package main

import (
	"fmt"
	"strings"
)

func main() {
	s := "  Go is fun, Go is fast  "
	t := strings.TrimSpace(s)
	fmt.Println(strings.Contains(t, "fun"), strings.HasPrefix(t, "Go"), strings.Index(t, "is"))
	fmt.Println(strings.Count(t, "Go"), strings.ReplaceAll(t, "Go", "Java"))
	fmt.Printf("%q\n", strings.Split("a,b,,c", ","))
	fmt.Printf("%q\n", strings.Fields(" a  b\tc\n"))
	fmt.Println(strings.ToUpper("go"), strings.Repeat("ab", 3), strings.EqualFold("GoLang", "golang"))

	key, value, found := strings.Cut("timeout=30s", "=")
	fmt.Println(key, value, found)

	fmt.Println(strings.TrimPrefix("v1.2.0", "v"), strings.TrimSuffix("report.pdf", ".pdf"))
	fmt.Println(strings.Trim("xxhixyx", "xy")) // second argument is a SET of characters
}
```

```output
true true 3
2 Java is fun, Java is fast
["a" "b" "" "c"]
["a" "b" "c"]
GO ababab true
timeout 30s true
1.2.0 report
hi
```

**Ones worth knowing well:**

- `strings.Cut(s, sep)` splits around the **first** separator and tells you if it was found. It replaces most `Index` + slicing code: parsing `key=value`, `Bearer <token>`, `host:port`.
- `strings.Fields` splits on any run of whitespace and drops empty parts; `Split` keeps empty strings between separators.
- `strings.EqualFold` compares ignoring case, without allocating lowercase copies.
- `strings.NewReader(s)` turns a string into an `io.Reader`, useful when an API wants a reader (HTTP request bodies, tests).

> **Trap:** `strings.Trim`, `TrimLeft` and `TrimRight` take a **set of characters** (a "cutset"), not a prefix or suffix, and keep removing any character in the set. `strings.TrimLeft("hhello", "he")` gives `"llo"`: both `h`s and the `e` are in the set. `strings.TrimPrefix("hhello", "he")` returns `"hhello"` unchanged, because the string doesn't start with exactly `"he"`. To remove an exact prefix or suffix, use `TrimPrefix` and `TrimSuffix`.

## 6.4 Converting with `strconv`

The `strconv` package converts between values and their textual representation. This is **parsing** and **formatting**, not type conversion: `int("42")` doesn't compile, because a conversion never interprets text.

`Atoi` ("ASCII to integer") parses a decimal `int` and returns an error if the text isn't a valid number or is out of range. `Itoa` formats an `int` and can't fail.

`ParseInt(s, base, bitSize)` is the general form. `base` is 2 to 36, or 0 to detect it from a prefix such as `0x`. `bitSize` is the width the value must fit in; the result is always an `int64`, but `ParseInt("300", 10, 8)` returns a range error:

```go
package main

import (
	"fmt"
	"strconv"
)

func main() {
	n, err := strconv.Atoi("42")
	fmt.Println(n+1, err)

	_, err = strconv.Atoi("4 2")
	fmt.Println(err)

	big, _ := strconv.ParseInt("-9000000000", 10, 64) // base 10, fits in 64 bits
	hex, _ := strconv.ParseInt("ff", 16, 64)
	f, _ := strconv.ParseFloat("3.25", 64)
	ok, _ := strconv.ParseBool("true")
	fmt.Println(big, hex, f, ok)

	fmt.Println(strconv.Itoa(99)+"!", strconv.FormatInt(255, 2), strconv.Quote("hi\n"))
	fmt.Println(string(rune(65)), strconv.Itoa(65))
}
```

```output
43 <nil>
strconv.Atoi: parsing "4 2": invalid syntax
-9000000000 255 3.25 true
99! 11111111 "hi\n"
A 65
```

- `Atoi` / `Itoa`: string ↔ `int`, the everyday pair.
- `ParseInt(s, base, bitSize)`, `ParseUint`, `ParseFloat`, `ParseBool` return an error for bad input or out-of-range values (`*strconv.NumError`). **Always check the error** when parsing user input, query parameters or config.
- `FormatInt(n, base)` and `FormatFloat` go the other way. `strconv.Quote` adds quotes and escapes.
- `string(rune(65))` is `"A"`, the character with that code point, while `strconv.Itoa(65)` is `"65"`. Mixing these up is a classic bug.
- `strconv` is much faster than `fmt.Sprintf("%d", n)` in hot paths.

## 6.5 `[]byte` and the `bytes` package

A `[]byte` is a mutable, growable sequence of bytes. It holds the same data as a string, but with slice semantics: elements can be assigned, and it has a capacity. Data entering or leaving the program (**I/O**) arrives in buffers that are filled and reused, which requires mutability.

Most I/O in Go works with `[]byte`: files, network connections, HTTP bodies, JSON. The `bytes` package mirrors `strings` (`bytes.Contains`, `bytes.Split`, `bytes.TrimSpace`, `bytes.Equal`…), and `bytes.Buffer` is a growable byte buffer that is both an `io.Reader` and an `io.Writer`.

```go
package main

import (
	"bytes"
	"fmt"
)

func main() {
	var buf bytes.Buffer
	buf.WriteString("GET / HTTP/1.1\r\n")
	buf.Write([]byte("Host: x\r\n"))
	line, _ := buf.ReadString('\n') // reading consumes from the buffer
	fmt.Printf("%q %d\n", line, buf.Len())

	data := []byte("a,b")
	fmt.Println(bytes.Contains(data, []byte(",")), bytes.Equal(data, []byte("a,b")))
}
```

```output
"GET / HTTP/1.1\r\n" 9
true true
```

**When to use `[]byte` vs `string`:** use `string` for values you store, compare and use as map keys (they're immutable, so sharing is safe). Use `[]byte` when you're doing I/O or changing data in place. Converting between them copies the data, so avoid converting back and forth in hot loops.

The compiler removes the copy in some common cases: `m[string(b)]` map lookups, comparisons like `string(b) == "x"`, `for range []byte(s)`, and concatenations that are used immediately.

## 6.6 Comparing strings

- `==` and `!=` compare byte by byte. `<`, `>` compare **lexicographically by bytes**, which equals Unicode code point order for valid UTF-8. That order is not dictionary order for languages with accents, and uppercase letters sort before lowercase (`"Z" < "a"`).
- `strings.Compare(a, b)` returns -1, 0, 1; `cmp.Compare` works for strings too.
- For case-insensitive equality, use `strings.EqualFold`, not `strings.ToLower(a) == strings.ToLower(b)` (which allocates two strings).
- For human-language sorting, use `golang.org/x/text/collate`.

## 6.7 Under the hood

A string value is a two-word **header**:

![A string header (ptr, len 6) pointing to the six read-only bytes of "héllo"; é takes two bytes, C3 A9](diagrams/string-header.svg)

- A string is a **two-word header**: a pointer to the bytes and a length. It has no capacity, because it can never grow.
- Assigning or passing a string copies only the header (16 bytes on 64-bit), not the bytes. Because strings are immutable, sharing the bytes is always safe.
- **Substrings share memory** with the original, just like slices. A small substring of a huge string keeps the whole thing alive; `strings.Clone(sub)` (Go 1.20+) makes an independent copy.
- String literals live in the read-only data section of the binary. Writing to their memory through `unsafe` crashes the program.
- `string(b)` and `[]byte(s)` allocate and copy, except in the optimised cases above. Small conversions (up to 32 bytes) whose result doesn't escape can use a buffer on the stack instead of the heap.
- `unsafe.String` and `unsafe.StringData` allow zero-copy conversion, but if the bytes change afterwards you break immutability and get undefined behaviour. Only for measured hot paths.

> **Coming from Java:** Java `String` is UTF-16 and `length()` counts UTF-16 units; `charAt` returns a `char`. Go strings are bytes in UTF-8 and `len` counts bytes. Java has a string pool for literals; Go doesn't **intern** strings (keep one shared copy of equal values) automatically (`unique.Make` in Go 1.23+ can intern values explicitly).

## Interview questions

<details>
<summary>What does <code>len("héllo")</code> return, and why?</summary>

6. `len` returns the number of bytes, and `é` takes 2 bytes in UTF-8. Use `utf8.RuneCountInString` to count characters (5).
</details>

<details>
<summary>What is a rune?</summary>

An alias for `int32` representing one Unicode code point. Rune literals use single quotes (`'é'`). Ranging over a string yields runes; `[]rune(s)` decodes a whole string into them.
</details>

<details>
<summary>What do you get when you index a string, <code>s[i]</code>?</summary>

A byte (`uint8`), not a character. For non-ASCII text that byte may be only part of a character.
</details>

<details>
<summary>Why is building a string with <code>+=</code> in a loop slow? What do you use instead?</summary>

Strings are immutable, so each `+=` allocates a new string and copies everything so far: O(n²) total. Use `strings.Builder` (or `strings.Join` for a slice), ideally with `Grow` to pre-size.
</details>

<details>
<summary>Are strings mutable in Go? How do you change a character?</summary>

No. Convert to `[]byte` (for ASCII/byte-level changes) or `[]rune` (for characters), change it, and convert back. Each conversion copies.
</details>

<details>
<summary>What's the difference between <code>string(65)</code> and <code>strconv.Itoa(65)</code>?</summary>

`string(rune(65))` is `"A"`, the character with code point 65; `strconv.Itoa(65)` is `"65"`. `go vet` warns about `string(int)` conversions for this reason.
</details>

<details>
<summary>How is a string stored in memory?</summary>

As a header of a pointer to read-only bytes and a length. Copying a string copies the header only; substrings share the original bytes. There's no capacity because strings never grow.
</details>

<details>
<summary>How do you reverse a string correctly?</summary>

Convert to `[]rune`, reverse the slice, convert back. Reversing bytes breaks multi-byte characters. For full correctness with combining marks and emoji sequences, reverse grapheme clusters using a library.
</details>

## Predict the output

**Puzzle 1**

```go
package main

import "fmt"

func main() {
	s := "añb"
	for i := 0; i < len(s); i++ {
		fmt.Print(i, " ")
	}
	fmt.Println()
	for i := range s {
		fmt.Print(i, " ")
	}
	fmt.Println()
}
```

<details>
<summary>Answer</summary>

```output
0 1 2 3 
0 1 3 
```

`ñ` is 2 bytes, so the string has 4 bytes: the byte loop visits indexes 0–3. `range` visits each rune's starting byte: `a` at 0, `ñ` at 1, `b` at 3.
</details>

**Puzzle 2**

```go
package main

import (
	"fmt"
	"strings"
)

func main() {
	fmt.Println(strings.TrimLeft("hello", "he"))
	fmt.Println(strings.TrimPrefix("hello", "he"))
	fmt.Println(strings.TrimRight("mississippi", "ip"))
}
```

<details>
<summary>Answer</summary>

```output
llo
llo
mississ
```

The first two happen to match: `TrimLeft` removes leading characters from the set {h, e}, so it stops at the first `l`. `TrimRight("mississippi", "ip")` keeps removing trailing `i`s and `p`s: `i`, `p`, `p`, `i`, then stops at `s`. `TrimSuffix("mississippi", "ip")` would remove nothing, because the string doesn't end with `"ip"`.
</details>

**Puzzle 3**

```go
package main

import "fmt"

func main() {
	s := "go"
	b := []byte(s)
	t := s
	b[0] = 'n'
	s += "!"
	fmt.Println(s, t, string(b), len(s))
	fmt.Println(s[0] == 'g', s[0])
}
```

<details>
<summary>Answer</summary>

```output
go! go no 3
true 103
```

`[]byte(s)` is a copy, so changing `b` doesn't affect `s` or `t`. `s += "!"` creates a new string and points `s` at it; `t` still refers to the old `"go"`. `s[0]` is the byte 103, which equals the rune constant `'g'`.
</details>
