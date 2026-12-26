# Chapter 7: Structs, Methods and Embedding

Go has no classes. You group data in **structs**, attach behaviour with **methods**, and reuse code with **embedding** (composition) instead of inheritance. This chapter covers all three, including the pointer-vs-value receiver rules that interviews always test.

In Java, a class combines four things: a data layout, methods, a unit of encapsulation and a node in an inheritance hierarchy. Go separates them. Structs define layout, methods can be declared on any defined type, encapsulation is per **package**, and there is no type hierarchy at all.

## 7.1 Structs

A **struct** is a composite type: a sequence of named **fields**, each with its own type, stored in one contiguous block of memory. A struct variable holds the fields themselves, not a reference to an object, so assignment copies them all. (A Java variable of class type holds a reference; Go's equivalent of that is a pointer to a struct.)

- `type User struct { … }` declares a defined type whose underlying type is that struct.
- `User{ID: 1, Name: "asha"}` is a **composite literal**. Omitted fields get their zero values.
- `u.Name` is a **selector** expression, and denotes the field as a variable if `u` is addressable.

An identifier is **exported** if it begins with an uppercase letter and is declared at package level, or is a field or method name. Exported identifiers are accessible from other packages. Everything else is accessible throughout its **own package**, including from other types and files; Go has no per-type privacy.

The program creates users in different ways, then shows that assigning a struct makes a copy:

```go
package main

import "fmt"

type User struct {
	ID     int64
	Name   string
	Email  string
	active bool // lowercase: unexported, visible only inside this package
}

func main() {
	u := User{ID: 1, Name: "asha"} // named fields: others get zero values
	u.Email = "asha@example.com"
	fmt.Printf("%+v\n", u)

	var empty User // zero value: every field zero
	fmt.Printf("%+v\n", empty)

	p := &User{ID: 2, Name: "ravi"} // pointer to a new struct
	p.Name = "Ravi"                 // automatic dereference
	fmt.Println(p.Name)

	copyOfU := u // copies every field
	copyOfU.Name = "changed"
	fmt.Println(u.Name, copyOfU.Name)

	fmt.Println(u == User{ID: 1, Name: "asha", Email: "asha@example.com"}) // field-by-field

	point := struct{ X, Y int }{3, 4} // anonymous struct
	fmt.Println(point)
}
```

```output
{ID:1 Name:asha Email:asha@example.com active:false}
{ID:0 Name: Email: active:false}
Ravi
asha changed
true
{3 4}
```

`%+v` prints field names, which makes structs easy to read. Changing `copyOfU.Name` left `u.Name` alone, because `copyOfU := u` copied every field.

**The rules:**

- **Always use named fields** in literals (`User{ID: 1}`), except for tiny local types. Positional literals (`User{1, "asha", "", false}`) break when a field is added, and linters flag them for types from other packages.
- Struct values are **copied** on assignment and when passed to functions. Copying copies the fields; if a field is a slice, map or pointer, the copy points to the same data (a shallow copy).
- Structs are **comparable with `==`** if all their fields are comparable. A struct with a slice, map or function field can't be compared or used as a map key. For those, write an `Equal` method, or use `reflect.DeepEqual` in tests: it compares any two values recursively, but it's slow and treats a nil slice and an empty one as different.
- **Exported** fields start with a capital letter. Lowercase fields are invisible outside the package, and that includes `encoding/json`, which silently ignores them.

**Anonymous structs** are handy for one-off data: table-driven tests (Chapter 15), decoding a JSON payload you use once, or grouping values in a slice without naming a type.

### Struct tags

A field declaration may end with a string literal, its **tag**. The tag is part of the struct type and has no effect on the language itself; packages read it through **reflection** (inspecting types at run time). By convention it holds space-separated `key:"value"` pairs. Below, `json:"id"` sets the field's JSON name:

```go
type Order struct {
	ID       int64   `json:"id"`
	Amount   int64   `json:"amount_paise"`
	Note     string  `json:"note,omitempty"` // left out when empty
	Internal string  `json:"-"`              // never encoded
}
```

Common users are `encoding/json`, database libraries and validators. The compiler doesn't check tag contents (`go vet` checks the basic format). Details are in Chapter 15.

## 7.2 Methods

A **method** is a function bound to a type, called with a selector: `c.Inc()`. Methods give a type behaviour, and they are what interfaces are checked against (Chapter 8).

Its declaration has a **receiver**, one extra parameter written before the method name. `T` in the receiver `(c T)` or `(c *T)` is the **receiver base type**; it must be a defined type declared in the same package, and not itself a pointer or interface. The receiver behaves like any other parameter, so it is passed by value: `(c Counter)` receives a copy of the counter, `(c *Counter)` a copy of its address:

```go
package main

import "fmt"

type Counter struct{ n int }

func (c Counter) Value() int { return c.n } // value receiver: gets a copy

func (c *Counter) Inc() { c.n++ } // pointer receiver: can modify

func (c Counter) BrokenInc() { c.n++ } // modifies the copy: no effect

func main() {
	var c Counter
	c.Inc()       // Go takes &c automatically
	c.BrokenInc() // compiles, does nothing useful
	fmt.Println(c.Value())

	p := &Counter{}
	p.Inc()
	fmt.Println(p.Value()) // Go dereferences p automatically
}
```

```output
1
1
```

**The rules:**

- A **value receiver** `(c Counter)` gets a copy, so changes are lost. A **pointer receiver** `(c *Counter)` can change the original.
- Go inserts `&` or `*` for you when calling a method on a **variable**: `c.Inc()` becomes `(&c).Inc()`, and `p.Value()` becomes `(*p).Value()`.
- You can declare methods on **any defined type in the same package**: structs, but also `type Celsius float64`, `type Handlers []Handler`, and even function types: `http.HandlerFunc` is a function type with a method (Chapter 15). You can't add methods to types from other packages (`int`, `time.Time`) or to pointer and interface types.

### Choosing value or pointer receivers

Use a **pointer receiver** when:

1. The method **modifies** the receiver.
2. The struct is **large**, so copying it on every call is wasteful.
3. The struct contains a field that **must not be copied**: `sync.Mutex`, `sync.WaitGroup`, `strings.Builder`. `go vet` reports copies of these.
4. **Consistency:** if any method of the type needs a pointer receiver, give all its methods pointer receivers. Mixing them confuses readers and method sets (section 7.3).

Use a **value receiver** for small types that behave like values and are never modified in place: `time.Time`, `Celsius`, a `Point{X, Y}`, a `Money` type. These are safe to copy and share between goroutines.

When unsure, use a pointer receiver. Most structs in backend code (services, repositories, handlers, clients) use pointer receivers.

### Calling a pointer method needs an addressable value

The shorthand `x.Inc()` for `(&x).Inc()` applies only if `x` is **addressable** (Chapter 4). Function results and map elements aren't:

```go
package main

type Counter struct{ n int }

func (c *Counter) Inc() { c.n++ }

func newCounter() Counter { return Counter{} }

func main() {
	newCounter().Inc()
}
```

```output
compile error
cannot call pointer method Inc on Counter
```

The same applies to `m["k"].Inc()` on a `map[string]Counter`. Store pointers (`map[string]*Counter`) when the values must be modified in place.

## 7.3 Method sets

The **method set** of a type is the set of methods that belong to it for the purpose of implementing interfaces. A type implements an interface if its method set includes all of the interface's methods.

| Type | Method set |
|---|---|
| `T` | methods with receiver `T` |
| `*T` | methods with receiver `T` **and** `*T` |

The asymmetry comes from addressability. Given a `*T`, Go can always obtain the `T` by dereferencing. Given a `T` stored in an interface, there's no addressable variable to take the address of, so methods needing `*T` can't be offered.

Calls on variables follow a separate, looser rule: `c.Inc()` works on an addressable `Counter` because the compiler rewrites it to `(&c).Inc()`, although `Inc` isn't in `Counter`'s method set. Interface satisfaction has no such rewrite. That is the source of the error "`Counter` does not implement `Incrementer` (method `Inc` has pointer receiver)", shown in Chapter 8.

For a struct `S` that embeds `T`, the promoted methods follow the same logic: `S` and `*S` get the methods with receiver `T`, and only `*S` also gets those with receiver `*T`. If `S` embeds `*T`, both get all of them.

## 7.4 Method values and method expressions

A method can be used as a function value in two ways. A **method value**, `g.Hello` without a call, evaluates and stores the receiver, and yields a function without a receiver parameter. A **method expression**, `Greeter.Hello`, names the method through its type and yields a function that takes the receiver as its first parameter:

```go
package main

import "fmt"

type Greeter struct{ name string }

func (g Greeter) Hello() { fmt.Println("hello from", g.name) }

func (g *Greeter) Rename(n string) { g.name = n }

func main() {
	g := Greeter{"asha"}
	f := g.Hello // method value: receiver bound now (copied: value receiver)
	g.Rename("ravi")
	f()       // still asha
	g.Hello() // ravi

	h := (*Greeter).Rename // method expression: receiver becomes the first parameter
	h(&g, "kiran")
	Greeter.Hello(g)
}
```

```output
hello from asha
hello from ravi
hello from kiran
```

- A **method value** `x.Method` is a function with the receiver already bound. For a value receiver, the receiver is **copied at that moment**; for a pointer receiver, the pointer is bound, so later changes are seen.
- A **method expression** `T.Method` or `(*T).Method` is a plain function whose first parameter is the receiver. It shows what methods really are: functions with the receiver as an extra argument.

**Where you use method values:** passing a method as a callback. In backend code: `mux.HandleFunc("GET /users", s.handleListUsers)` (Chapter 15), where `s` is a server struct holding the database and logger. The handler gets access to `s` without global variables.

## 7.5 Constructors

A Java constructor is guaranteed to run for every `new User(…)`, so it can enforce invariants. Go offers no such guarantee: any code that can name the type can create its zero value with `var u User`.

Go has no constructors. By convention, a package provides a `New…` function when a type needs setup or validation:

```go
package main

import (
	"errors"
	"fmt"
	"time"
)

type Client struct {
	baseURL string
	timeout time.Duration
}

func NewClient(baseURL string, timeout time.Duration) (*Client, error) {
	if baseURL == "" {
		return nil, errors.New("baseURL is required")
	}
	if timeout == 0 {
		timeout = 5 * time.Second // sensible default
	}
	return &Client{baseURL: baseURL, timeout: timeout}, nil
}

func main() {
	c, err := NewClient("https://api.example.com", 0)
	fmt.Println(c.timeout, err)
	_, err = NewClient("", 0)
	fmt.Println(err)
}
```

```output
5s <nil>
baseURL is required
```

**Conventions:**

- Name it `NewT`, or just `New` if the package has one main type (`list.New`, `errors.New`).
- Return `*T` for types with pointer receivers, and an `error` if construction can fail.
- Keep fields unexported when the constructor enforces rules; otherwise callers can build invalid values with a literal.
- Many types need **no constructor** because their zero value works (`bytes.Buffer`, `sync.Mutex`, `strings.Builder`). Prefer that design when you can.
- Too many optional settings? Use a config struct parameter or functional options instead of a long parameter list.

## 7.6 Embedding: composition, not inheritance

**Inheritance** (`class Dog extends Animal`) does two things at once: it reuses implementation and creates a subtype. Go splits them. Reuse comes from **composition**, a struct containing other structs, and subtyping comes from interfaces.

An **embedded field** is a field declared with a type but no name: `Address` inside `Customer`. Its name is the unqualified type name. The compiler **promotes** its fields and methods, meaning that `c.City` is accepted as shorthand for `c.Address.City`. When resolving `c.f`, it searches level by level and takes the match at the **shallowest depth**; two matches at that depth are an error:

```go
package main

import "fmt"

type Address struct {
	City string
}

func (a Address) Label() string { return "city: " + a.City }

type Customer struct {
	Name    string
	Address // embedded: a field with no name; its type name is the field name
}

func main() {
	c := Customer{Name: "asha", Address: Address{City: "Hyderabad"}}
	fmt.Println(c.City)         // promoted field: same as c.Address.City
	fmt.Println(c.Label())      // promoted method
	fmt.Println(c.Address.City) // the explicit path still works
}
```

```output
Hyderabad
city: Hyderabad
Hyderabad
```

**The rules:**

- Writing just a type name inside a struct **embeds** it. The embedded value is a normal field named after its type (`c.Address`).
- Its fields and methods are **promoted**: you can use them as if they belonged to the outer struct.
- Promoted methods count toward the outer type's **method set**, so the outer type can satisfy interfaces using them.
- If the outer struct declares a field or method with the same name, the **outer one wins** (it shadows the promoted one).
- If two embedded types at the same depth both provide a name, using that name is a compile error ("ambiguous selector"). It's fine as long as you don't use it.
- You can embed a pointer type (`*Address`), or an interface type (section below).

### Embedding is not inheritance

The embedded value doesn't know it's inside another struct. There's no virtual dispatch: when a method of the embedded type calls another method, it calls **its own** version, never the outer type's "override":

```go
package main

import "fmt"

type Animal struct{}

func (Animal) Sound() string      { return "..." }
func (a Animal) Describe() string { return "I say " + a.Sound() }

type Dog struct{ Animal }

func (Dog) Sound() string { return "woof" }

func main() {
	d := Dog{}
	fmt.Println(d.Sound())    // Dog's own method
	fmt.Println(d.Describe()) // promoted from Animal: calls Animal.Sound
}
```

```output
woof
I say ...
```

In Java, `Describe` would call the overridden `Sound` and print "I say woof". In Go, `d.Describe()` is just `d.Animal.Describe()`, and inside it the receiver is an `Animal`. **Polymorphism in Go comes from interfaces** (Chapter 8), not embedding. If `Describe` should use the dog's sound, make it a function that takes an interface: `func Describe(s Sounder) string`.

**Is-a vs has-a:** a `Dog` embedding `Animal` is not an `Animal`. You can't pass a `Dog` where an `Animal` is expected. Embedding is "has-a, with forwarding".

### When to embed

- **Reusing behaviour with forwarding:** a type wraps another and should expose most of its methods. For example, a `loggingWriter` embeds an `io.Writer` and overrides only `Write`.
- **Embedding an interface in a struct** to implement a large interface partially (common in tests and decorators). Calling a method you didn't implement panics, because the embedded interface is `nil`.
- **Combining interfaces**: `type ReadWriter interface { Reader; Writer }`.

**When not to embed:** when you'd be exposing methods that shouldn't be part of your type's API. A classic mistake is embedding `sync.Mutex` in an exported struct: `Lock` and `Unlock` become public methods of your type, and any caller can lock it. Use a named field instead: `mu sync.Mutex`.

## 7.7 Under the hood

Each type has an **alignment**: its values must start at an address divisible by that number (8 for `int64` on 64-bit platforms, 1 for `bool`). Misaligned access is slower or, on some CPUs, not possible, and atomic operations depend on it. The compiler lays out fields in declaration order and inserts unused bytes, **padding**, wherever the next field would be misaligned. The same three fields in a different order therefore give different sizes:

```go
package main

import (
	"fmt"
	"unsafe"
)

type Loose struct {
	A bool  // 1 byte + 7 bytes padding
	B int64 // 8 bytes, must start at a multiple of 8
	C bool  // 1 byte + 7 bytes padding at the end
}

type Tight struct {
	B    int64
	A, C bool // 2 bytes + 6 bytes padding
}

func main() {
	fmt.Println(unsafe.Sizeof(Loose{}), unsafe.Sizeof(Tight{}), unsafe.Sizeof(struct{}{}))
}
```

```output
24 16 0
```

- **Size and order:** padding is also added at the end, so that every element of an array of the struct stays aligned. A struct's alignment is the largest alignment among its fields. Ordering fields from largest to smallest alignment usually minimises padding. This matters for structs held by the million; in ordinary code, order fields by meaning.
- **`struct{}` takes zero bytes.** That's why `map[string]struct{}` is the idiomatic set and `chan struct{}` is the idiomatic signal channel.
- **Methods are plain functions.** The compiler turns `c.Inc()` into `Inc(&c)`. There's no per-object table of methods, and calls on concrete types are **static** (decided at compile time), so they can be inlined. Dynamic dispatch exists only for calls through interfaces (Chapter 8).
- **Embedding is a normal field.** Promotion is resolved by the compiler, which rewrites `c.City` to `c.Address.City`. A promoted method call costs the same as calling it directly.
- **Value vs pointer receivers and escape analysis:** a pointer receiver on a variable that otherwise stays local doesn't force a heap allocation. Escape depends on whether the pointer outlives the function, not on the receiver type.

## Interview questions

<details>
<summary>Does Go support object-oriented programming?</summary>

Partly. It has types with methods, encapsulation (exported vs unexported names at package level) and polymorphism through interfaces. It has no classes, no inheritance, no constructors and no method overriding. Code reuse comes from composition (embedding) and small interfaces.
</details>

<details>
<summary>Value receiver vs pointer receiver: how do you choose?</summary>

Pointer receiver if the method modifies the receiver, the struct is large, it contains a mutex or other non-copyable field, or other methods of the type already use pointer receivers. Value receiver for small, immutable, value-like types (`time.Time`, `Point`). When in doubt, pointer.
</details>

<details>
<summary>What is a method set, and why does it matter?</summary>

The set of methods callable on a type via an interface. `T` has only value-receiver methods; `*T` has both. It decides interface satisfaction: if `Inc` has a pointer receiver, only `*Counter` (not `Counter`) implements an interface requiring `Inc`.
</details>

<details>
<summary>Is embedding the same as inheritance?</summary>

No. Embedding promotes the inner type's fields and methods to the outer type, but the inner type knows nothing about the outer one. Methods of the embedded type always call the embedded type's own methods, so there's no overriding or virtual dispatch, and the outer type can't be used where the inner type is expected.
</details>

<details>
<summary>How do you write a constructor in Go?</summary>

A function, conventionally `NewT`, that validates input, sets defaults and returns `*T` (and an error if needed). Ideally, design types whose zero value is usable so no constructor is required.
</details>

<details>
<summary>Can you compare two structs with <code>==</code>?</summary>

Yes, if every field is comparable; it compares field by field. Structs containing slices, maps or functions can't be compared (compile error) and can't be map keys.
</details>

<details>
<summary>Why shouldn't you embed <code>sync.Mutex</code> in an exported struct?</summary>

Its `Lock` and `Unlock` methods are promoted and become part of your type's public API, so callers can lock your internals. Use an unexported named field, `mu sync.Mutex`.
</details>

<details>
<summary>What is struct padding?</summary>

Bytes the compiler inserts between and after fields so each field is aligned to its natural boundary. Field order affects the total size: ordering from largest to smallest alignment usually minimises padding.
</details>

## Predict the output

**Puzzle 1**

```go
package main

import "fmt"

type Wallet struct{ balance int }

func (w Wallet) Deposit(n int)   { w.balance += n }
func (w *Wallet) Withdraw(n int) { w.balance -= n }

func main() {
	w := Wallet{100}
	w.Deposit(50)
	w.Withdraw(30)
	wallets := []Wallet{{10}}
	for _, x := range wallets {
		x.Withdraw(5)
	}
	wallets[0].Withdraw(1)
	fmt.Println(w.balance, wallets[0].balance)
}
```

<details>
<summary>Answer</summary>

```output
70 9
```

`Deposit` has a value receiver, so it changes a copy: the balance stays 100, then `Withdraw` takes 30. In the loop, `x` is a copy of the element, so `x.Withdraw(5)` changes the copy. `wallets[0]` is addressable, so `wallets[0].Withdraw(1)` changes the real element.
</details>

**Puzzle 2**

```go
package main

import "fmt"

type Base struct{ name string }

func (b Base) Hello() string { return "base:" + b.name }
func (b Base) Greet() string { return b.Hello() + "!" }

type Child struct {
	Base
	name string
}

func (c Child) Hello() string { return "child:" + c.name }

func main() {
	c := Child{Base: Base{name: "b"}, name: "c"}
	fmt.Println(c.name, c.Hello())
	fmt.Println(c.Greet())
}
```

<details>
<summary>Answer</summary>

```output
c child:c
base:b!
```

`c.name` and `c.Hello` find `Child`'s own field and method first (they shadow the promoted ones). `Greet` is promoted from `Base`, and inside it `b.Hello()` calls `Base.Hello` with the embedded `Base`, whose name is `"b"`. No override happens.
</details>

**Puzzle 3**

```go
package main

import "fmt"

type Box struct{ n int }

func (b Box) Show()   { fmt.Print(b.n, " ") }
func (b *Box) PShow() { fmt.Print(b.n, " ") }

func main() {
	b := Box{1}
	f := b.Show
	g := b.PShow
	b.n = 2
	f()
	g()
	fmt.Println()
}
```

<details>
<summary>Answer</summary>

```output
1 2
```

A method value binds its receiver when it is evaluated. `b.Show` has a value receiver, so it captured a copy with `n = 1`. `b.PShow` has a pointer receiver, so it captured `&b` and sees the later change.
</details>
