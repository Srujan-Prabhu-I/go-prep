# Chapter 15: Testing and the Backend Standard Library

Go ships with a test runner, benchmarks, fuzzing, an HTTP server and client, JSON encoding, a database interface and structured logging, all in the standard library. Many Go services use few frameworks for this reason. This chapter covers testing first, then the packages every backend uses: `net/http`, `encoding/json`, `database/sql` and `log/slog`. Designing APIs, schemas and caching is the backend handbook's job; this chapter is about using these packages correctly.

Test programs can't run as a single `main` file, so their outputs were captured by running `go test` on a real module with Go 1.27.4.

## 15.1 Writing tests

A **unit test** calls a piece of code with known inputs and compares the actual result (`got`) with the expected one (`want`). Go's support consists of the `testing` package and the `go test` command, which finds the test functions, generates a `main` program that calls them, and builds and runs one test binary per package.

The two files below hold a function that converts a title to a URL **slug** and its test. One expected value is wrong on purpose, to show a failure report.

Tests live next to the code, in files ending in `_test.go`, which normal builds ignore:

```go
// slug.go
package slug

import (
	"strings"
	"unicode"
)

// Make turns a title into a URL slug: "Hello, World!" -> "hello-world".
func Make(title string) string {
	var b strings.Builder
	dash := false
	for _, r := range strings.ToLower(title) {
		if unicode.IsLetter(r) || unicode.IsDigit(r) {
			b.WriteRune(r)
			dash = false
		} else if !dash && b.Len() > 0 {
			b.WriteByte('-')
			dash = true
		}
	}
	return strings.TrimSuffix(b.String(), "-")
}
```

```go
// slug_test.go
package slug

import "testing"

func TestMake(t *testing.T) {
	tests := []struct {
		name string
		in   string
		want string
	}{
		{"simple", "Hello World", "hello-world"},
		{"punctuation", "Hello, World!", "hello-world"},
		{"spaces", "  Go   is  fun ", "go-is-fun"},
		{"empty", "", ""},
		{"unicode", "Café Menu", "café-menu"},
		{"wrong on purpose", "A_B", "a_b"},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := Make(tt.in); got != tt.want {
				t.Errorf("Make(%q) = %q, want %q", tt.in, got, tt.want)
			}
		})
	}
}
```

```
$ go test ./...
--- FAIL: TestMake (0.00s)
    --- FAIL: TestMake/wrong_on_purpose (0.00s)
        slug_test.go:21: Make("A_B") = "a-b", want "a_b"
FAIL
FAIL	example.com/slug	0.477s
```

**The rules:**

- A test is a function `func TestXxx(t *testing.T)` in a `_test.go` file. `go test ./...` runs every package's tests.
- There are **no assertion functions** in the standard library. You write an `if` and report with `t.Errorf` (records a failure, **keeps going**) or `t.Fatalf` (records a failure and **stops this test** immediately). Use `Fatal` when continuing makes no sense (setup failed, a value you need is nil).
- The message convention is `Func(input) = got, want expected`, so a failure explains itself without opening the test.
- **Table-driven tests**, as above, are the standard Go style: one slice of cases, one loop. Adding a case is one line.
- **`t.Run(name, func)`** creates a **subtest**: each case is reported separately (`TestMake/wrong_on_purpose`, spaces become underscores) and can be run on its own with `-run`.
- `testify` (`require.Equal`, `assert.NoError`) is a popular third-party assertion library. Many teams use it, and many stick to plain `if`s; both are fine.

**Useful flags:**

```
$ go test -run 'TestMake/(simple|empty)' -v
=== RUN   TestMake
=== RUN   TestMake/simple
=== RUN   TestMake/empty
--- PASS: TestMake (0.00s)
    --- PASS: TestMake/simple (0.00s)
    --- PASS: TestMake/empty (0.00s)
PASS
ok  	example.com/slug	0.669s
```

| Flag | Does |
|---|---|
| `-v` | print every test, not just failures |
| `-run regexp` | run only matching tests (`Test/Sub` for subtests) |
| `-race` | enable the race detector (Chapter 13); use it in CI |
| `-count=1` | bypass the test cache (passing results are cached until code changes) |
| `-cover`, `-coverprofile=c.out` | statement coverage; `go tool cover -html=c.out` shows it line by line |
| `-short` | tests can check `testing.Short()` and skip slow work |
| `-timeout 30s` | fail if tests run too long (the default is 10 minutes) |
| `-shuffle=on` | run tests in random order, to catch tests that depend on each other |

### Helpers, cleanup and parallel tests

A **test helper** is a function that performs setup or checks for several tests and takes `t`, so it can fail the test itself. The testing package supports helpers with correct line reporting, temporary directories and cleanup. (The `...` stands for the rest of the test.)

```go
func newTestStore(t *testing.T) *Store {
	t.Helper() // failures are reported at the caller's line, not inside this helper
	dir := t.TempDir() // a fresh directory, deleted automatically after the test
	s, err := Open(filepath.Join(dir, "db"))
	if err != nil {
		t.Fatalf("Open: %v", err)
	}
	t.Cleanup(func() { s.Close() }) // runs after the test and its subtests finish
	return s
}

func TestStore(t *testing.T) {
	t.Parallel() // may run at the same time as other parallel tests
	s := newTestStore(t)
	ctx := t.Context() // Go 1.24+: cancelled just before cleanup runs
	...
}

func TestConfigFromEnv(t *testing.T) {
	t.Setenv("APP_ENV", "test") // restored afterwards; panics if combined with t.Parallel
	...
}
```

- `t.Parallel()` lets independent tests overlap; use it for tests that don't share state.
- `TestMain(m *testing.M)` runs once per package around all tests: the place for expensive shared setup such as starting a database container.
- **Test packages:** a test file in `package slug` sees unexported names (white-box). A file in `package slug_test` only sees the exported API (black-box), like a real user; both can live in the same folder.
- **Golden files:** for large outputs, compare against a file in `testdata/` (a folder the `go` tool ignores for builds) and add a `-update` flag to regenerate it.
- **Testing concurrent code with time:** `testing/synctest` (Go 1.25+) runs a test in a "bubble" with a fake clock, so code that sleeps or waits for timeouts finishes instantly and deterministically (example in Chapter 16).

### Mocking: interfaces, not frameworks

A **test double** replaces a real dependency in a test. A **stub** returns prepared answers. A **fake** is a working but simplified implementation, such as an in-memory store. A **mock** also verifies how it was called. In everyday speech all three are called mocks.

Code that depends on small interfaces (Chapter 8) is easy to test with handwritten fakes:

```go
type UserStore interface {
	GetUser(ctx context.Context, id int64) (*User, error)
}

type fakeStore struct{ users map[int64]*User }

func (f *fakeStore) GetUser(_ context.Context, id int64) (*User, error) {
	u, ok := f.users[id]
	if !ok {
		return nil, ErrNotFound
	}
	return u, nil
}

func TestService_Profile(t *testing.T) {
	svc := NewService(&fakeStore{users: map[int64]*User{1: {Name: "Asha"}}}) // {…} is short for &User{…} here
	...
}
```

Generated mocks (`gomock`, `mockery`) exist, but for small interfaces a fake is shorter and easier to read. For the database layer itself, prefer **integration tests against a real PostgreSQL** (for example with `testcontainers-go`) over mocking SQL.

## 15.2 Benchmarks and fuzzing

A **benchmark** measures the cost of an operation by repeating it until the total time is long enough to measure, then dividing by the number of iterations. It is a function `BenchmarkXxx(b *testing.B)`, and `b.Loop()` returns `true` until enough iterations have run:

```go
func BenchmarkMake(b *testing.B) {
	for b.Loop() { // Go 1.24+: runs enough iterations to get a stable time
		Make("The Go Programming Language, 2nd Edition")
	}
}
```

```
$ go test -bench . -benchmem -run '^$'
goos: windows
goarch: amd64
pkg: example.com/slug
cpu: Intel(R) Core(TM) i3-8100 CPU @ 3.60GHz
BenchmarkMake-4   	 2360079	       498.6 ns/op	     168 B/op	       5 allocs/op
PASS
```

- Read it as: 2,360,079 iterations, 498.6 ns each, 168 bytes and 5 heap allocations per call, with `GOMAXPROCS` 4 (the `-4`). `-run '^$'` skips the normal tests.
- `b.Loop()` replaces the older `for i := 0; i < b.N; i++` form. It keeps the compiler from optimising the call away and excludes setup code before the loop from the timing.
- **Compare, don't eyeball:** run with `-count=10` before and after a change, and compare the two outputs with `benchstat` (`golang.org/x/perf/cmd/benchstat`), which tells you whether a difference is statistically real.
- `allocs/op` is often the number to cut first (Chapter 14).

**Fuzzing** (Go 1.18+) generates inputs automatically, looking for ones that break a property you state:

```go
func FuzzMake(f *testing.F) {
	f.Add("Hello World") // seed inputs
	f.Fuzz(func(t *testing.T, s string) {
		got := Make(s)
		if len(got) > 0 && (got[0] == '-' || got[len(got)-1] == '-') {
			t.Errorf("Make(%q) = %q has a leading or trailing dash", s, got)
		}
	})
}
```

```
$ go test -fuzz FuzzMake -fuzztime 5s -run '^$'
fuzz: elapsed: 6s, execs: 146160 (18353/sec), new interesting: 71 (total: 72)
PASS
```

It ran about 146,000 generated strings without breaking the property. When a fuzz test does fail, the input is saved under `testdata/fuzz/FuzzMake/` and becomes a permanent regression case in normal `go test` runs. Fuzzing suits parsers, decoders and anything handling untrusted input.

## 15.3 `net/http`: servers

**HTTP** is a stateless request–response protocol. A **request** consists of a method (`GET`, `POST`, `DELETE`), a target path, headers and an optional body. A **response** consists of a status code (2xx success, 4xx client error, 5xx server error), headers and an optional body. "Stateless" means that each request is self-contained; any session state has to be carried in it, for example as a cookie or token.

A **handler** is a value that implements `http.Handler`, an interface with one method, `ServeHTTP(w, r)`. It produces the response to one request from two arguments:

- `w http.ResponseWriter`: an interface for building the response: `Header()`, `WriteHeader(status)` and `Write(body)`. It is also an `io.Writer`.
- `r *http.Request`: the parsed request: method, URL, headers, context, and the body as an `io.Reader` that is read as a stream.

A **router** (in Go, a **mux**, short for multiplexer) is itself a handler: it matches the request's method and path against registered patterns and calls the handler of the best match. In `"GET /users/{id}"`, the wildcard `{id}` matches exactly one path segment, and `r.PathValue("id")` returns it.

A real server calls `http.ListenAndServe(":8080", mux)`, which blocks, accepting connections and serving each in its own goroutine. This program calls the mux directly with `httptest` requests, so no network is involved:

```go
package main

import (
	"fmt"
	"net/http"
	"net/http/httptest"
)

func main() {
	mux := http.NewServeMux()

	// Go 1.22+ patterns: method, path, and {wildcards}
	mux.HandleFunc("GET /users/{id}", func(w http.ResponseWriter, r *http.Request) {
		id := r.PathValue("id")
		fmt.Fprintf(w, "user %s", id)
	})
	mux.HandleFunc("POST /users", func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusCreated)
	})
	mux.HandleFunc("GET /files/{path...}", func(w http.ResponseWriter, r *http.Request) {
		fmt.Fprint(w, "file ", r.PathValue("path"))
	})

	for _, req := range []struct{ method, path string }{
		{"GET", "/users/42"},
		{"POST", "/users"},
		{"DELETE", "/users/42"},
		{"GET", "/files/a/b.txt"},
		{"GET", "/nope"},
	} {
		rec := httptest.NewRecorder() // records the response, no real network
		mux.ServeHTTP(rec, httptest.NewRequest(req.method, req.path, nil))
		fmt.Printf("%-6s %-15s %d %q\n", req.method, req.path, rec.Code, rec.Body.String())
	}
}
```

```output
GET    /users/42       200 "user 42"
POST   /users          201 ""
DELETE /users/42       405 "Method Not Allowed\n"
GET    /files/a/b.txt  200 "file a/b.txt"
GET    /nope           404 "404 page not found\n"
```

**The model:**

- A **handler** is anything with `ServeHTTP(http.ResponseWriter, *http.Request)`: the `http.Handler` interface. `http.HandlerFunc` adapts a plain function into one. It is a function type with a method, and the method calls the function itself:

```go
type HandlerFunc func(ResponseWriter, *Request)

func (f HandlerFunc) ServeHTTP(w ResponseWriter, r *Request) { f(w, r) }
```

So `http.HandlerFunc(fn)` is a type conversion, not a call. `mux.HandleFunc` does this conversion for you.
- **`http.ServeMux`** routes requests. Since Go 1.22 its patterns support **methods** (`GET /users/{id}`), **wildcards** (`r.PathValue("id")`), and `{rest...}` for the remainder. A path that exists with a different method gets `405` automatically. The most specific pattern wins. For most services the standard mux is now enough; `chi` is a popular lightweight addition when you want route groups.
- **Handlers run concurrently.** HTTP/1.x requests run in their connection's goroutine, one after another; each HTTP/2 request gets its own. Either way, handlers must be safe for concurrent use: anything shared (maps, counters, caches) needs a mutex (Chapter 13).
- **Writing a response:** set headers with `w.Header().Set(...)` **before** calling `w.WriteHeader(status)` or the first `w.Write`; the first write sends the headers (status 200 if you didn't set one). Headers set later are ignored.
- **`httptest`** tests handlers without a network: `NewRecorder` + `NewRequest` as above, or `httptest.NewServer(handler)` for a real local server whose URL a client can call.

### Middleware

**Middleware** is a function that takes a handler and returns a new handler that wraps it: `func(http.Handler) http.Handler`. The wrapper can act before and after the inner handler, or not call it at all. It suits **cross-cutting concerns**, behaviour needed by many endpoints: logging, authentication, panic recovery, request IDs, timeouts. The outermost middleware runs first on the way in and last on the way out:

```go
package main

import (
	"fmt"
	"net/http"
	"net/http/httptest"
)

func logging(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		fmt.Println("->", r.Method, r.URL.Path)
		next.ServeHTTP(w, r) // call the wrapped handler
		fmt.Println("<-", r.URL.Path)
	})
}

func requireKey(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("X-API-Key") != "secret" {
			http.Error(w, "unauthorized", http.StatusUnauthorized)
			return // stop the chain
		}
		next.ServeHTTP(w, r)
	})
}

func main() {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /orders", func(w http.ResponseWriter, r *http.Request) {
		fmt.Println("   handler runs")
		fmt.Fprint(w, "[]")
	})
	h := logging(requireKey(mux)) // logging is outermost

	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest("GET", "/orders", nil))
	fmt.Println(rec.Code)

	req := httptest.NewRequest("GET", "/orders", nil)
	req.Header.Set("X-API-Key", "secret")
	rec = httptest.NewRecorder()
	h.ServeHTTP(rec, req)
	fmt.Println(rec.Code, rec.Body.String())
}
```

```output
-> GET /orders
<- /orders
401
-> GET /orders
   handler runs
<- /orders
200 []
```

### Server settings that matter in production

Every connection holds a goroutine, a file descriptor and buffers. Without time limits, a client that sends its request one byte at a time holds them indefinitely, and a few thousand such clients can exhaust the server. Each timeout covers a different phase of the connection:

```go
srv := &http.Server{
	Addr:              ":8080",
	Handler:           handler,
	ReadHeaderTimeout: 5 * time.Second,  // protects against slow-header (Slowloris) attacks
	ReadTimeout:       15 * time.Second,
	WriteTimeout:      15 * time.Second,
	IdleTimeout:       60 * time.Second, // keep-alive connections
}
```

`http.ListenAndServe(":8080", h)` has **no timeouts at all**, which is fine for experiments but not for a public server. Shut down with `srv.Shutdown(ctx)` (Chapter 13). Limit request bodies with `http.MaxBytesReader`.

## 15.4 `net/http`: clients

An `http.Client` sends requests and handles redirects and cookies. It delegates to a **Transport**, which manages connections and keeps idle ones open for reuse (**keep-alive**), saving a TCP and TLS handshake per request. `client.Do` returns as soon as the response **headers** have arrived; the body is then streamed from the connection as you read `resp.Body`:

```go
var client = &http.Client{Timeout: 10 * time.Second} // create once, reuse everywhere

func fetchUser(ctx context.Context, id int) (*User, error) {
	req, err := http.NewRequestWithContext(ctx, "GET", fmt.Sprintf("https://api.example.com/users/%d", id), nil)
	if err != nil {
		return nil, err
	}
	resp, err := client.Do(req)
	if err != nil {
		return nil, fmt.Errorf("fetch user %d: %w", id, err)
	}
	defer resp.Body.Close() // always close, or the connection can't be reused

	if resp.StatusCode != http.StatusOK {
		return nil, fmt.Errorf("fetch user %d: status %d", id, resp.StatusCode)
	}
	var u User
	if err := json.NewDecoder(resp.Body).Decode(&u); err != nil {
		return nil, fmt.Errorf("decode user %d: %w", id, err)
	}
	return &u, nil
}
```

The traps, all common in production incidents:

1. **`http.DefaultClient` and `http.Get` have no timeout.** A hung server blocks your goroutine forever. Always set `Client.Timeout` and/or pass a context with a deadline.
2. **Always `resp.Body.Close()`**, even if you don't read the body. Unclosed bodies leak connections and goroutines. An HTTP/1 connection can be reused only after its body has been read to the end. Go 1.27 does that for you on `Close`, but only for a small remainder (up to 256 KB and 50 ms). On older versions, drain it yourself with `io.Copy(io.Discard, resp.Body)` before closing.
3. **A non-2xx status is not an error.** `err` is only for transport failures; check `resp.StatusCode` yourself.
4. **Reuse one client.** Its `Transport` holds the connection pool. Creating a client per request defeats keep-alive. Tune `Transport.MaxIdleConnsPerHost` (default **2**) when calling one host at high rates.

## 15.5 `encoding/json` and struct tags

**JSON** is a text format with six kinds of value: objects, arrays, strings, numbers, booleans and `null`. `encoding/json` maps them to Go types by **reflection**: objects to structs or maps, arrays to slices, and numbers to the numeric type of the target field.

- **`json.Marshal(v)`** encodes a Go value as JSON bytes.
- **`json.Unmarshal(data, &v)`** parses JSON and stores it in `v`. It needs a pointer, because it must modify your variable. Decoding into an `any` produces `map[string]any`, `[]any`, `string`, `bool`, `nil`, and **`float64` for every number**, which loses precision for integers above 2⁵³. For large IDs, decode into a struct with an `int64` field.

Struct tags choose the JSON names. Each option used below is explained in its comment:

```go
package main

import (
	"encoding/json"
	"fmt"
	"time"
)

type Order struct {
	ID        int64     `json:"id"`
	Customer  string    `json:"customer"`
	Notes     string    `json:"notes,omitempty"`     // left out when ""
	Shipped   time.Time `json:"shipped,omitzero"`    // Go 1.24+: left out when zero
	Amount    int64     `json:"amount_paise,string"` // encoded as a JSON string
	Internal  string    `json:"-"`                   // never encoded
	createdBy string    // unexported: invisible to encoding/json
}

func main() {
	o := Order{ID: 7, Customer: "Asha", Amount: 49900, Internal: "x", createdBy: "admin"}
	b, _ := json.Marshal(o)
	fmt.Println(string(b))

	var in Order
	err := json.Unmarshal([]byte(`{"id": 8, "CUSTOMER": "Ravi", "amount_paise": "100", "extra": true}`), &in)
	fmt.Printf("%+v %v\n", in.Customer, in.Amount)
	fmt.Println(err)

	var bad Order
	err = json.Unmarshal([]byte(`{"id": "eight"}`), &bad)
	fmt.Println(err)
}
```

```output
{"id":7,"customer":"Asha","amount_paise":"49900"}
Ravi 100
<nil>
json: cannot unmarshal string into Go struct field Order.id of type int64
```

**The rules:**

- Only **exported** fields are encoded or decoded. `createdBy` was silently skipped.
- A **struct tag** is a string literal after the field type, read at run time through reflection. `json:"name,opt1,opt2"` sets the JSON key and options: `omitempty` (skip zero-ish values: `""`, `0`, `false`, nil, empty slice/map, but **not** a zero struct like `time.Time{}`), `omitzero` (Go 1.24+: skip true zero values, including zero structs, or types whose `IsZero()` returns true), `string` (number as a JSON string), and `-` (skip the field).
- **Decoding matches keys case-insensitively** (`"CUSTOMER"` filled `Customer`) and **ignores unknown keys** (`"extra"`). Fields missing from the JSON keep their current values.
- `json.Marshal` of a `map` sorts keys; `[]byte` becomes base64; a nil slice becomes `null`, an empty one `[]`.
- Types can control their own encoding with `MarshalJSON`/`UnmarshalJSON` methods (or `MarshalText` for map keys and simple values).

**In HTTP handlers**, decode straight from the body and be strict:

```go
func createOrder(w http.ResponseWriter, r *http.Request) {
	r.Body = http.MaxBytesReader(w, r.Body, 1<<20) // 1 MB cap
	dec := json.NewDecoder(r.Body)
	dec.DisallowUnknownFields() // reject typos like "custmer" instead of ignoring them

	var req CreateOrderRequest
	if err := dec.Decode(&req); err != nil {
		http.Error(w, "invalid JSON: "+err.Error(), http.StatusBadRequest)
		return
	}
	...
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(http.StatusCreated)
	json.NewEncoder(w).Encode(resp)
}
```

Use separate **request/response structs** for the API instead of encoding database models directly, so adding a column never leaks a field like `password_hash`.

**`encoding/json/v2`** (Go 1.27): a redesigned package, faster, and stricter by default (exact-case key matching, rejecting duplicate keys, nil slices encoded as `[]`). The original `encoding/json` stays supported and is what most code and tutorials use; v2 is worth knowing for new services and interviews about it.

## 15.6 `database/sql`

`database/sql` defines a database-independent API for SQL databases and manages a **connection pool**: a set of open connections that are borrowed for a query and then returned. Pooling matters because opening a connection costs a TCP handshake, usually TLS, and authentication; in PostgreSQL, each connection also occupies a server process.

Four methods cover most work: `QueryRowContext` for at most one row, `QueryContext` for many rows, `ExecContext` for statements that return no rows, and `Scan`, which converts the current row's columns into the variables whose addresses you pass.

`database/sql` is a generic interface; a **driver** implements it for each database. For PostgreSQL, the common choice is `pgx` (`github.com/jackc/pgx/v5/stdlib` for the `database/sql` interface, or its native `pgxpool` API).

```go
import (
	"database/sql"
	_ "github.com/jackc/pgx/v5/stdlib" // registers the "pgx" driver in its init (Chapter 11)
)

func openDB(dsn string) (*sql.DB, error) {
	db, err := sql.Open("pgx", dsn) // doesn't connect yet: it only validates arguments
	if err != nil {
		return nil, err
	}
	db.SetMaxOpenConns(25)              // cap on connections to the database
	db.SetMaxIdleConns(25)              // keep them around for reuse
	db.SetConnMaxLifetime(30 * time.Minute)

	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	if err := db.PingContext(ctx); err != nil { // actually connect
		return nil, err
	}
	return db, nil
}

func (s *Store) GetUser(ctx context.Context, id int64) (*User, error) {
	var u User
	err := s.db.QueryRowContext(ctx,
		`SELECT id, name, email FROM users WHERE id = $1`, id, // placeholders, never string concatenation
	).Scan(&u.ID, &u.Name, &u.Email)
	if errors.Is(err, sql.ErrNoRows) {
		return nil, ErrNotFound // translate to your domain error (Chapter 9)
	}
	if err != nil {
		return nil, fmt.Errorf("get user %d: %w", id, err)
	}
	return &u, nil
}

func (s *Store) ListUsers(ctx context.Context, limit int) ([]User, error) {
	rows, err := s.db.QueryContext(ctx, `SELECT id, name, email FROM users ORDER BY id LIMIT $1`, limit)
	if err != nil {
		return nil, err
	}
	defer rows.Close() // returns the connection to the pool

	var users []User
	for rows.Next() {
		var u User
		if err := rows.Scan(&u.ID, &u.Name, &u.Email); err != nil {
			return nil, err
		}
		users = append(users, u)
	}
	return users, rows.Err() // errors that ended the iteration early
}
```

**The rules:**

- **`*sql.DB` is a connection pool, not a connection.** Create it **once** at startup, share it everywhere (it's safe for concurrent use), and close it at shutdown. Opening one per request is a classic bug.
- **Always use the `Context` variants** (`QueryContext`, `ExecContext`, `QueryRowContext`) with the request's context, so cancelled requests stop their queries.
- **Placeholders** (`$1` for PostgreSQL, `?` for MySQL) send values separately from the SQL text: the defence against **SQL injection**. Never build SQL with `fmt.Sprintf` from user input.
- **`defer rows.Close()`** after a successful `Query`, and check **`rows.Err()`** after the loop. A forgotten `Close` keeps the connection checked out; once the pool is exhausted, every request hangs.
- `QueryRow(...).Scan` returns **`sql.ErrNoRows`** when nothing matched: check it with `errors.Is`.
- **NULL columns** need `sql.NullString`, `sql.Null[T]` (Go 1.22+) or a pointer (`*string`); scanning NULL into a plain `string` fails.
- **Pool settings:** `SetMaxOpenConns` should fit the database's own connection limit divided across all service instances. The default is unlimited, which can overload PostgreSQL under a traffic spike. `SetMaxIdleConns` (default 2) keeps connections open for reuse, and `SetConnMaxLifetime` replaces old ones. Tune by measuring: in `db.Stats()`, a rising `WaitCount` and `WaitDuration` mean that requests are queuing for a connection.

**Transactions.** A **transaction** groups statements so that they take effect completely or not at all (**atomicity**), and isolates them from concurrent transactions to a degree set by the **isolation level** (PostgreSQL's default is Read Committed). `BeginTx` reserves one connection from the pool until `Commit` or `Rollback`:

```go
func (s *Store) Transfer(ctx context.Context, from, to, amount int64) error {
	tx, err := s.db.BeginTx(ctx, nil)
	if err != nil {
		return err
	}
	defer tx.Rollback() // no-op if Commit succeeded; undoes everything on any early return

	if _, err := tx.ExecContext(ctx, `UPDATE accounts SET balance = balance - $1 WHERE id = $2`, amount, from); err != nil {
		return err
	}
	if _, err := tx.ExecContext(ctx, `UPDATE accounts SET balance = balance + $1 WHERE id = $2`, amount, to); err != nil {
		return err
	}
	return tx.Commit()
}
```

Inside a transaction, use `tx`, not `s.db`: a query on `s.db` runs on a **different connection**, outside the transaction. The `defer tx.Rollback()` pattern guarantees no transaction is left open.

Many teams add **`sqlc`**, which generates type-safe Go functions from SQL queries, or use `pgx` directly for PostgreSQL-specific features. Full ORMs (GORM) exist but are less common in Go than Hibernate is in Java.

## 15.7 Logging with `log/slog`

**Structured logging** records each event as a message plus typed key–value **attributes**, instead of one formatted string. Log systems can then index the fields and answer queries such as "all events with `order_id` = 42", without parsing text.

`slog` separates two roles. A **`Logger`** is the API your code calls: a level (`Debug`, `Info`, `Warn`, `Error`), a message, then alternating keys and values, or typed attributes such as `slog.Int("attempt", 2)`. A **`Handler`** decides which levels are enabled and how records are formatted and written. `ReplaceAttr` here only removes the timestamp, so that the output is reproducible:

```go
package main

import (
	"log/slog"
	"os"
)

func main() {
	logger := slog.New(slog.NewJSONHandler(os.Stdout, &slog.HandlerOptions{
		Level: slog.LevelInfo,
		ReplaceAttr: func(groups []string, a slog.Attr) slog.Attr {
			if a.Key == slog.TimeKey {
				return slog.Attr{} // drop the timestamp so this output is reproducible
			}
			return a
		},
	}))

	logger.Info("order created", "order_id", 42, "amount_paise", 49900)
	logger.Debug("not printed: below Info")

	reqLog := logger.With("request_id", "req-7") // attach fields to every line
	reqLog.Error("payment failed", "err", "card declined", slog.Int("attempt", 2))
}
```

```output
{"level":"INFO","msg":"order created","order_id":42,"amount_paise":49900}
{"level":"ERROR","msg":"payment failed","request_id":"req-7","err":"card declined","attempt":2}
```

- `log/slog` (Go 1.21+) is the standard **structured logger**: key-value pairs, levels, and JSON or text output. JSON logs are what log systems (Loki, Elasticsearch, CloudWatch) index.
- `logger.With(...)` returns a logger that adds fields to every line: create one per request with the request ID, and pass it down (or put it in the context).
- `InfoContext(ctx, ...)` variants let handlers pull values like trace IDs from the context.
- Don't log secrets or full request bodies, and don't log the same error at every layer: wrap it (Chapter 9) and log it once at the top.

## 15.8 Other packages you'll use

| Package | For |
|---|---|
| `time` | durations, timeouts, tickers, formatting (below) |
| `os`, `os/signal` | environment variables, files, signals for shutdown |
| `flag` | command-line flags |
| `io`, `bufio` | streaming readers and writers; `io.Copy`, reading large inputs line by line (below) |
| `crypto/rand`, `crypto/sha256`, `crypto/hmac` | secure random tokens, hashing, request signing (never `math/rand` for secrets) |
| `golang.org/x/crypto/bcrypt` or `argon2` | password hashing |
| `net/url` | building and parsing query strings safely |
| `html/template`, `text/template` | rendering HTML (auto-escaped) and text |
| `expvar`, `net/http/pprof` | runtime metrics and profiling endpoints (Chapter 14) |

### Reading input line by line

`bufio.Scanner` splits a reader into **tokens**, by default lines, holding only one in memory at a time. That makes it the usual tool for files too large to load with `os.ReadFile`:

```go
package main

import (
	"bufio"
	"fmt"
	"strings"
)

func main() {
	input := "first\nsecond\n" + strings.Repeat("x", 70_000) + "\nlast\n"

	sc := bufio.NewScanner(strings.NewReader(input)) // for a file: bufio.NewScanner(f)
	for sc.Scan() {
		fmt.Println(sc.Text())
	}
	fmt.Println("error:", sc.Err())

	sc = bufio.NewScanner(strings.NewReader(input))
	sc.Buffer(nil, 1024*1024) // allow lines up to 1 MB
	n := 0
	for sc.Scan() {
		n++
	}
	fmt.Println(n, "lines, error:", sc.Err())
}
```

```output
first
second
error: bufio.Scanner: token too long
4 lines, error: <nil>
```

> **Trap:** a line longer than **64 KB** makes `Scan` return `false`, exactly as at the end of the input. Without a check of `sc.Err()`, the rest of the file is silently skipped. Raise the limit with `Buffer`, or use `bufio.Reader.ReadString('\n')`, which has no limit.

### Working with `time`

A `time.Time` is an instant; a `time.Duration` is an `int64` count of nanoseconds. Layouts for `Format` and `Parse` are written as one fixed reference date, **2 January 2006, 15:04:05**, in the form you want:

```go
package main

import (
	"fmt"
	"time"
)

func main() {
	t := time.Date(2026, time.December, 26, 9, 30, 0, 0, time.UTC)
	fmt.Println(t.Format("2006-01-02"), t.Format("02 Jan 2006 15:04"))

	later := t.Add(90 * time.Minute)
	fmt.Println(later.Sub(t), later.After(t))

	_, err := time.Parse("2006-01-02", "26/12/2026")
	fmt.Println(err != nil)
}
```

```output
2026-12-26 26 Dec 2026 09:30
1h30m0s true
true
```

- Compare instants with `t.Equal(u)`, not `==`, which also compares the time zone and the monotonic reading.
- `time.Now()` also records a **monotonic clock** reading, which `Sub` and `time.Since` use. So measured durations stay correct when the system clock is adjusted.
- `time.NewTicker(d)` sends on its channel `C` every `d`; call `Stop` when done. `time.NewTimer(d)` fires once. Chapter 16 uses a ticker.

## Interview questions

<details>
<summary>How do you write and organise tests in Go?</summary>

`TestXxx(t *testing.T)` functions in `_test.go` files next to the code, run with `go test ./...`. The idiomatic style is table-driven tests with `t.Run` subtests, `t.Errorf` for failures that allow continuing and `t.Fatalf` for ones that don't, `t.Helper`/`t.Cleanup`/`t.TempDir` for setup, and `-race` in CI.
</details>

<details>
<summary><code>t.Error</code> vs <code>t.Fatal</code>?</summary>

`t.Error`/`Errorf` marks the test failed and continues, so you see all failing checks. `t.Fatal`/`Fatalf` marks it failed and stops the test (via `runtime.Goexit`, which ends only the current goroutine), for when later checks depend on this one. `Fatal` must be called from the test's own goroutine.
</details>

<details>
<summary>How do you mock dependencies in Go?</summary>

Depend on small interfaces defined by the consumer, and pass a handwritten fake implementation in tests. Mock generators (gomock, mockery) exist for larger interfaces. Use `httptest` for HTTP, and real databases in containers for integration tests instead of mocking SQL.
</details>

<details>
<summary>How do you benchmark Go code and compare results?</summary>

`func BenchmarkXxx(b *testing.B)` with a `for b.Loop()` loop, run with `go test -bench . -benchmem`, which reports ns/op, B/op and allocs/op. Run each version several times (`-count=10`) and compare with `benchstat` to see if the difference is significant.
</details>

<details>
<summary>How does routing work in the standard <code>net/http</code> since Go 1.22?</summary>

`ServeMux` patterns can include a method and wildcards: `"GET /users/{id}"`, read with `r.PathValue("id")`; `{path...}` matches the rest of the path. The most specific pattern wins, and a known path with the wrong method gets 405. Before 1.22, methods and path parameters needed manual parsing or a router like chi or gorilla/mux.
</details>

<details>
<summary>How do you write middleware in Go?</summary>

A function `func(next http.Handler) http.Handler` that returns a handler doing work before and/or after calling `next.ServeHTTP(w, r)`, or not calling it to stop the chain (auth failure). Middlewares compose by wrapping: `logging(auth(mux))`.
</details>

<details>
<summary>What are the common mistakes with <code>http.Client</code>?</summary>

Using the default client with no timeout, not closing `resp.Body` (leaking connections), treating non-2xx statuses as success because `err` is nil, and creating a new client per request (losing the connection pool). Also not passing a context, and the low default `MaxIdleConnsPerHost` of 2 for high-rate calls to one host.
</details>

<details>
<summary>What are struct tags? What's the difference between <code>omitempty</code> and <code>omitzero</code>?</summary>

String metadata on struct fields, read via reflection by packages like `encoding/json`, database mappers and validators. `omitempty` skips false, 0, "", nil and empty slices/maps, but not zero structs such as `time.Time{}`. `omitzero` (Go 1.24+) skips any zero value, including zero structs, or values whose `IsZero()` method returns true.
</details>

<details>
<summary>Is <code>sql.DB</code> a connection? How should you use it?</summary>

No, it's a concurrency-safe connection pool. Open it once at startup, configure `SetMaxOpenConns`, `SetMaxIdleConns` and `SetConnMaxLifetime`, share it, and close it at shutdown. Always close `rows`, use context-aware methods, use placeholders, and check `sql.ErrNoRows`.
</details>

<details>
<summary>What happens if you forget <code>rows.Close()</code>?</summary>

The connection stays checked out of the pool. Under load the pool runs out, and new queries block waiting for a free connection (until their context times out), so the service appears to hang. `defer rows.Close()` right after the error check prevents it.
</details>

<details>
<summary>How do you do a database transaction in Go correctly?</summary>

`tx, err := db.BeginTx(ctx, opts)`, then `defer tx.Rollback()` (harmless after a successful commit), run every statement on `tx` (not on `db`, which would use another connection), and finish with `return tx.Commit()`.
</details>

<details>
<summary>Why use <code>log/slog</code>?</summary>

It's the standard structured logger since Go 1.21: levels, key-value attributes, JSON or text handlers, child loggers with `With`, and context-aware methods. Structured logs can be searched and filtered by fields in log platforms, unlike free-form `log.Printf` lines.
</details>

## Predict the output

**Puzzle 1**

```go
package main

import (
	"encoding/json"
	"fmt"
)

type Resp struct {
	Items []string `json:"items"`
	Tags  []string `json:"tags,omitempty"`
	Count int      `json:"count,omitempty"`
	note  string
}

func main() {
	var r Resp
	b, _ := json.Marshal(r)
	fmt.Println(string(b))
	r.Items = []string{}
	r.note = "hi"
	b, _ = json.Marshal(r)
	fmt.Println(string(b))
}
```

<details>
<summary>Answer</summary>

```output
{"items":null}
{"items":[]}
```

A nil slice encodes as `null`, an empty one as `[]`. That difference matters to API clients, which is why handlers often initialise slices with `[]string{}` (or use json/v2, which encodes nil slices as `[]`). `Tags` and `Count` are zero, so `omitempty` drops them; `note` is unexported, so it's never encoded.
</details>

**Puzzle 2**

```go
package main

import (
	"fmt"
	"net/http"
	"net/http/httptest"
)

func main() {
	h := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		fmt.Fprint(w, "hello")
		w.WriteHeader(http.StatusCreated)
		w.Header().Set("X-Late", "yes")
	})
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest("GET", "/", nil))
	fmt.Println(rec.Code, rec.Body.String(), rec.Result().Header.Get("X-Late") == "")
}
```

<details>
<summary>Answer</summary>

```output
200 hello true
```

The first `Write` sends the headers with the default status 200. After that, `WriteHeader(201)` is ignored (a real server logs "superfluous response.WriteHeader call"), and the header set afterwards never reaches the client. Order matters: headers, then status, then body.
</details>

**Puzzle 3**

```go
package main

import (
	"encoding/json"
	"fmt"
)

type Config struct {
	Port    int  `json:"port"`
	Debug   bool `json:"debug"`
	Workers int  `json:"workers"`
}

func main() {
	c := Config{Port: 8080, Workers: 4}
	err := json.Unmarshal([]byte(`{"port": 9090, "debug": true}`), &c)
	fmt.Printf("%+v %v\n", c, err)
}
```

<details>
<summary>Answer</summary>

```output
{Port:9090 Debug:true Workers:4} <nil>
```

`Unmarshal` only sets fields present in the JSON. `Workers` wasn't in the input, so it keeps its existing value 4. That makes "fill a struct with defaults, then unmarshal over it" a simple way to apply config defaults.
</details>
