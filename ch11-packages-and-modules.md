# Chapter 11: Packages and Modules

A **package** is a set of Go files in one directory, compiled together as a unit. It is Go's unit of encapsulation: names are either exported or private to the package. A **module** is a tree of packages versioned and released together, described by `go.mod`. This chapter covers how to organise code into packages, how initialisation works, how modules and dependency versions are managed, and how to lay out a backend service.

The multi-package examples here can't run as one file, so their outputs were captured from a real module built with Go 1.27.4.

## 11.1 Packages

Three names are involved in using a package, and they are easy to confuse:

- its **directory**, where the files are;
- its **import path**, the string in the `import` declaration: the module path plus the directory relative to the module root. It identifies the package uniquely in a build;
- its **package name**, from the `package` clause, which qualifies its identifiers in code. It need not be unique, and is only by convention the last element of the path.

For `math/rand/v2`, the import path ends in `v2` but the package name is `rand`.

Here is a small shop project. `main.go` in `cmd/api` is the program you run. It uses `orders`, which in turn uses `money`. The line `module example.com/shop` in `go.mod` gives the whole project a name, and every import path in the project starts with it:

```
shop/                          module example.com/shop
├── go.mod
├── cmd/
│   └── api/
│       └── main.go            package main      → the executable
├── orders/
│   └── orders.go              package orders    → import "example.com/shop/orders"
└── internal/
    └── money/
        └── money.go           package money     → only importable inside shop/
```

```go
// internal/money/money.go
package money

import "fmt"

var Currency = "INR" // exported: starts with a capital letter

func Format(paise int64) string { // exported
	return fmt.Sprintf("%s %d.%02d", Currency, paise/100, paise%100)
}

func round(x float64) int64 { return int64(x + 0.5) } // unexported: package-private
```

**The rules:**

- **One folder = one package.** All `.go` files in a folder must declare the same package name (test files may also use `name_test`, Chapter 15).
- The **import path** is the module path plus the folder path: `example.com/shop/orders`. The **package name** is what you write in code (`orders.Total`). By convention it equals the last element of the path.
- **Visibility is by capitalisation, at package level.** `Format` is exported; `round` is visible only inside package `money`, in any of its files. There's no `private`/`protected`/`public`, and no file-level or type-level privacy.
- **`internal/` directories** restrict importers: a package under `a/b/internal/` can only be imported by code rooted at `a/b/`. Another module trying to import it fails to compile:

```output
main.go:2:8: use of internal package example.com/shop/internal/money not allowed
```

Use `internal/` for everything you don't intend as a public API. In an application (as opposed to a library), that's usually almost everything.

### Naming packages

- **Short, lowercase, one word**: `orders`, `money`, `httpx`, `postgres`. No underscores or mixedCaps.
- **Name it for what it provides,** not what it contains: avoid `util`, `common`, `helpers`, `models`. These grow into dumping grounds and cause import cycles.
- **Avoid stutter:** callers write the package name, so `orders.Service` reads well while `orders.OrderService` repeats itself. The standard library does this: `http.Server`, not `http.HTTPServer`.

## 11.2 Imports

An import declaration makes a package's exported names available in the current **file**, under its package name. That name lives in the **file block** (Chapter 2), so each file of a package has its own imports. Imports are grouped by convention: standard library, third-party, then your own module:

```go
import (
	"context" // standard library first
	"fmt"

	"github.com/jackc/pgx/v5/pgxpool" // then third-party

	"example.com/shop/internal/money" // then your own packages
)
```

- `goimports` (or your editor) adds, removes and groups imports automatically.
- **Alias** when two packages share a name or the name is unclear: `chi "github.com/go-chi/chi/v5"`, `mrand "math/rand/v2"`.
- **Blank import** `import _ "github.com/lib/pq"` runs the package's `init` only, usually to register a driver.
- **Dot import** `import . "pkg"` puts the names directly into scope. Avoid it outside special test cases: readers can't tell where names come from.

### Import cycles are forbidden

The import graph of a Go program must be a **directed acyclic graph**. An **import cycle** is a path of imports from a package back to itself, directly or through other packages.

If package `a` imports `b` and `b` imports `a`, the build fails:

```output
package example.com/shop/cyc/a
	imports example.com/shop/cyc/b from a.go
	imports example.com/shop/cyc/a from b.go: import cycle not allowed
```

This rule keeps builds fast and dependencies one-directional, but it forces design decisions. Ways to break a cycle:

1. **Move the shared piece down** into a third package both can import (shared types such as `domain.Order`).
2. **Use an interface on the consumer side** (Chapter 8): instead of importing `b`, package `a` declares the small interface it needs, and `main` wires the concrete `b` in.
3. **Merge the packages** if they're really one concept split too early.

## 11.3 Initialisation order

**Package initialisation** happens before `main.main` runs, sequentially, in a single goroutine. For each package it evaluates the initial values of the package-level variables and then calls the package's `init` functions. An `init` function takes no arguments, returns nothing, and can't be called or referred to by your code.

To make the order visible, these versions of the files print from a package-level variable's initial value and from `init`. `main` imports `orders`, and `orders` imports `money` (import lines omitted):

```go
// internal/money/money.go
var Currency = setup()

func setup() string {
	fmt.Println("money: var init")
	return "INR"
}

func init() { fmt.Println("money: init()") }

func Format(paise int64) string {
	return fmt.Sprintf("%s %d.%02d", Currency, paise/100, paise%100)
}

// orders/orders.go
func init() { fmt.Println("orders: init()") }

func Total() string { return money.Format(12345) }

// main.go
var label = start()

func start() string {
	fmt.Println("main: var init")
	return "main():"
}

func init() { fmt.Println("main: init()") }

func main() { fmt.Println(label, orders.Total()) }
```

```output
money: var init
money: init()
orders: init()
main: var init
main: init()
main(): INR 123.45
```

**The rules:**

1. **Imported packages initialise first**, deepest dependencies first. Each package initialises **once**, however many packages import it.
2. Inside a package, **package-level variables** are initialised first, **in dependency order** (not file order).
3. Then the package's **`init()` functions** run: in the order they appear in each file, with files in the order the build tool presents them (sorted by file name). A package can have several `init` functions, even several in one file. You can't call `init` yourself.
4. Finally `main.main` runs.

```go
package main

import "fmt"

var a = b + 1 // depends on b, so b is initialised first
var b = initB()

func initB() int { fmt.Println("init b"); return 10 }

func init() { fmt.Println("first init, a =", a) }
func init() { fmt.Println("second init") }

func main() { fmt.Println("main") }
```

```output
init b
first init, a = 11
second init
main
```

**When to use `init`:**

- **Registration**: `database/sql` drivers, image decoders and metric collectors register themselves in `init`.
- **Precomputing** a lookup table that can't fail.

**When not to:** reading config or environment variables, connecting to databases, starting goroutines, or anything that can fail. `init` has no way to return an error, it runs during tests too, and its hidden side effects make code hard to test. Do setup explicitly in `main` (or a `run()` function called by it), and pass dependencies down.

## 11.4 Modules and `go.mod`

A **module** is a collection of packages with a common root directory containing `go.mod`, identified by a **module path** and versioned as a unit. The **main module** is the one you run the `go` command in; the others in the build are its **dependencies**, direct (imported by your code) or indirect (needed by a dependency). `go.mod` records the minimum version required of each.

`go.mod` is normally edited through the `go` command. `go mod init` and `go mod tidy` are the ones you'll use constantly:

```bash
go mod init example.com/shop     # create go.mod
go get github.com/jackc/pgx/v5@v5.7.2   # add or change a dependency version
go get -u ./...                  # upgrade dependencies to newer minor/patch versions
go mod tidy                      # add missing and remove unused requirements
go list -m all                   # every module in the build, with versions
go mod why github.com/x/y        # why is this module needed?
```

```
module example.com/shop

go 1.27.4

require (
	github.com/go-chi/chi/v5 v5.2.1
	github.com/jackc/pgx/v5 v5.7.2
	golang.org/x/sync v0.12.0 // indirect
)

replace example.com/shared => ../shared

tool golang.org/x/tools/cmd/stringer
```

| Directive | Meaning |
|---|---|
| `module` | the module's path: the prefix of all its import paths |
| `go` | minimum Go version for this module; it also switches language behaviour (for example, per-iteration loop variables need `go 1.22`+) |
| `toolchain` | optional: the Go toolchain to prefer; `go` downloads it if needed |
| `require` | dependencies and their minimum versions; `// indirect` marks ones not imported directly |
| `replace` | use a different version or a local folder, useful while developing two modules together |
| `exclude`, `retract` | skip a version / a module author withdrawing a bad version |
| `tool` | tools the module uses (Go 1.24+), run with `go tool name`; added with `go get -tool` |

**`go.sum`** records a cryptographic hash of every module version used. The `go` command checks downloads against it and against the public **checksum database** (`sum.golang.org`), so a compromised or changed dependency is detected. Commit both `go.mod` and `go.sum`.

### Versions

- Modules use **semantic versioning**: `vMAJOR.MINOR.PATCH`. `v0.x` makes no compatibility promises; from `v1`, breaking changes need a new major version.
- **Semantic import versioning:** from v2 on, the major version is **part of the module path**: `github.com/jackc/pgx/v5`. `v4` and `v5` are different modules and can even be used in the same build.
- **Minimal version selection (MVS):** if your module needs `x v1.2.0` and a dependency needs `x v1.4.0`, Go uses **v1.4.0**, the *minimum* version that satisfies everyone (the highest of the stated minimums). It never silently picks a newer release than anyone asked for. That makes builds reproducible from `go.mod` alone, without a separate lock file. This is different from npm, which resolves version ranges to the newest match, and from Maven, which picks the version declared **nearest** to your project in the dependency tree, even if another dependency asked for a newer one.

### Where modules come from

- By default, the `go` command downloads modules through the **module proxy** `proxy.golang.org` (`GOPROXY`), which caches public modules, so builds keep working even if a repository is deleted.
- **Private modules:** set `GOPRIVATE=github.com/yourcompany/*` so they're fetched directly and not checked against the public checksum database.
- `go mod vendor` copies dependencies into a `vendor/` folder for fully offline builds.
- **Workspaces:** `go work init ./service ./shared` creates a `go.work` file so several local modules build together without `replace` lines. Don't commit `go.work` for a single service.

## 11.5 Laying out a backend service

Go prescribes no project structure beyond packages, `internal/` and `testdata/`. Most services use a layout close to this one, in which executables live under `cmd/` and everything else under `internal/`, where no other module can import it:

```
payments/
├── go.mod
├── cmd/
│   └── api/
│       └── main.go           # wiring: config, DB pool, router, server start, shutdown
├── internal/
│   ├── httpapi/              # handlers, middleware, request/response types
│   ├── payment/              # business logic: Service, domain types, errors
│   ├── postgres/             # store implementation (SQL)
│   └── config/               # load env/flags into a struct
├── migrations/               # .sql files, often embedded with //go:embed
└── Makefile or Taskfile      # build, test, lint, migrate
```

- **`cmd/<name>/main.go`** for each executable (API server, worker, CLI). Keep `main` thin: build dependencies and start things.
- **`internal/`** for all application code, organised **by what it does** (payment, user, httpapi), not by technical layer names like `models`, `controllers`, `services` across the whole app.
- **Start flat.** A small service can be one `main` package plus two or three internal packages. Split when a package gets hard to understand, not in advance. There's no official standard layout; the widely copied "golang-standards/project-layout" repository is not an official Go project, and its `pkg/` folder is unnecessary for applications.

## 11.6 Build tooling worth knowing

Two build features matter for deployment. **File embedding** compiles files such as SQL migrations into the binary, so the executable has no run-time dependency on them. (It's unrelated to struct embedding.) **Linker flags** (`-ldflags -X`) set the value of a string variable at link time, typically a version or commit hash.

`//go:embed` is a **compiler directive**: a comment with no space after `//` that the toolchain interprets. It must directly precede a package-level variable of type `string`, `[]byte` or `embed.FS`, and its paths can't leave the package's directory:

```go
package main

import (
	"embed"
	"fmt"
)

var version = "dev" // overwritten at build time with -ldflags

//go:embed migrations/*.sql
var migrations embed.FS // files are compiled into the binary

func main() {
	entries, _ := migrations.ReadDir("migrations")
	for _, e := range entries {
		b, _ := migrations.ReadFile("migrations/" + e.Name())
		fmt.Printf("%s: %s", e.Name(), b)
	}
	fmt.Println("version:", version)
}
```

```bash
go build -ldflags "-X main.version=1.4.2" -o app.exe .
./app.exe
```

```output
001_users.sql: CREATE TABLE users (id BIGINT);
version: 1.4.2
```

| Tool | Use |
|---|---|
| `//go:embed` + `embed.FS` | ship SQL migrations, templates, static files inside the single binary |
| `-ldflags "-X pkg.var=value"` | stamp version and commit into a string variable at build time |
| `-ldflags "-s -w"` | strip debug symbols: smaller binaries for containers |
| `GOOS=linux GOARCH=arm64 go build` | cross-compile (build on Windows, deploy to Linux) |
| `//go:build linux` (first line of a file) | include the file only on Linux; also file name suffixes like `_linux.go`, `_windows.go` |
| `CGO_ENABLED=0` | pure-Go, fully static binary (fits `FROM scratch` / distroless images) |
| `go vet ./...` | finds suspicious code: wrong `Printf` verbs, copied locks, unreachable code |
| `go generate ./...` | runs `//go:generate` commands (stringer, sqlc, mock generators) |
| `go doc pkg.Name` | documentation in the terminal |
| `go install pkg@version` | install a command-line tool into `$GOPATH/bin` |

## 11.7 Under the hood

- **Compilation unit = package.** The compiler compiles one package at a time and writes **export data** describing its exported API. Importers read only that export data, never the dependency's source, which is a big reason Go builds are fast. No import cycles means packages can be compiled in a simple dependency order, in parallel.
- **The build cache** (`go env GOCACHE`) stores compiled packages keyed by a hash of their inputs. Rebuilding after a small change recompiles only the changed package and those that depend on its export data.
- **The module cache** (`go env GOMODCACHE`, usually `~/go/pkg/mod`) stores downloaded module source, read-only, shared by all projects.
- **Linking** produces one static binary containing only the packages reachable from `main`, with dead code removed.

## Interview questions

<details>
<summary>What is the difference between a package and a module?</summary>

A package is one folder of Go files compiled together; it's the unit of import and encapsulation. A module is a collection of packages with a `go.mod` file, versioned and released together; it's the unit of dependency management.
</details>

<details>
<summary>How do you make something private in Go?</summary>

Start its name with a lowercase letter: it's then visible only inside its package (all files of that package). For whole packages, put them under an `internal/` directory so only code in the parent tree can import them.
</details>

<details>
<summary>Why does Go forbid import cycles? How do you break one?</summary>

Acyclic imports keep compilation fast and simple (packages compile in dependency order) and keep architecture layered. Break cycles by moving shared types into a lower package, defining an interface on the consumer side, or merging packages that are really one concept.
</details>

<details>
<summary>In what order does a Go program initialise?</summary>

Dependencies first (each package once), then within each package: package-level variables in dependency order, then `init()` functions in file and declaration order, and finally `main.main`.
</details>

<details>
<summary>When is <code>init()</code> appropriate?</summary>

For registration (SQL drivers, codecs) and precomputing tables that can't fail. Avoid it for config, I/O, network connections or anything that can fail or that tests need to control; do that explicitly in `main`.
</details>

<details>
<summary>What are <code>go.mod</code> and <code>go.sum</code>?</summary>

`go.mod` declares the module path, Go version and required dependency versions. `go.sum` stores hashes of each dependency version so downloads can be verified (also against the checksum database). Both are committed.
</details>

<details>
<summary>What is minimal version selection?</summary>

Go's dependency resolution: for each module it picks the highest of the minimum versions required anywhere in the build, never a newer one. Builds are reproducible from `go.mod` alone without a lock file, and upgrades happen only when someone explicitly asks for them.
</details>

<details>
<summary>Why does the import path contain <code>/v5</code> in <code>github.com/jackc/pgx/v5</code>?</summary>

Semantic import versioning: from v2, the major version is part of the module path, so incompatible major versions are different modules. Code can migrate gradually, and two major versions can coexist in one build.
</details>

<details>
<summary>How would you structure a Go backend service?</summary>

`cmd/<app>/main.go` for wiring and startup, application code under `internal/` grouped by feature or responsibility (HTTP layer, business logic, storage), migrations embedded with `//go:embed`. Start small and flat, and split packages when they grow; avoid `util`/`common` packages.
</details>

## Predict the output

**Puzzle 1**

```go
package main

import "fmt"

var x = f("x", y)
var y = f("y", 1)
var z = f("z", 0)

func f(name string, v int) int {
	fmt.Print(name, " ")
	return v + 1
}

func init() { fmt.Print("init ") }

func main() { fmt.Println("main", x, y, z) }
```

<details>
<summary>Answer</summary>

```output
y x z init main 3 2 1
```

Package-level variables are initialised in dependency order: `x` needs `y`, so `y` goes first (2), then `x` (3), then `z` (1) in declaration order. `init` runs after all variables, and `main` last.
</details>

**Puzzle 2**

```go
package main

import "fmt"

func init() { fmt.Print("A ") }

func main() {
	fmt.Println("main")
}

func init() { fmt.Print("B ") }
```

<details>
<summary>Answer</summary>

```output
A B main
```

A file can have several `init` functions; they run in the order they appear, all before `main`, regardless of where `main` is declared.
</details>
