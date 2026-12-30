package main_test

import (
	"crypto/sha256"
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"sync/atomic"
	"testing"
	"time"
)

func launcher(t *testing.T, flags string) func(...string) *exec.Cmd {
	t.Helper()
	home := t.TempDir()
	path := filepath.Join(home, "tessera.exe")
	if out, err := exec.Command("go", "build", "-ldflags", "-X main.version=v0.1.0-alpha.2 "+flags, "-o", path, ".").CombinedOutput(); err != nil {
		t.Fatalf("build: %v %s", err, out)
	}
	return func(args ...string) *exec.Cmd {
		cmd := exec.Command(path, args...)
		cmd.Dir = home
		cmd.Env = append(os.Environ(), "HOME="+home, "XDG_CACHE_HOME="+home, "LocalAppData="+home)
		return cmd
	}
}

func TestOfflineDiscovery(t *testing.T) {
	run := launcher(t, "-X main.releases=http://127.0.0.1:1")
	out, err := run("--version").CombinedOutput()
	if err != nil || string(out) != "tessera version 0.1.0-alpha.2\n" {
		t.Fatalf("%v %s", err, out)
	}
	out, err = run("--help").CombinedOutput()
	if err != nil || !strings.Contains(string(out), "tessera init") {
		t.Fatalf("%v %s", err, out)
	}
}

func fixture(t *testing.T) (string, []byte) {
	t.Helper()
	path := filepath.Join(t.TempDir(), "standalone.exe")
	if out, err := exec.Command("go", "build", "-o", path, "./testdata/standalone.go").CombinedOutput(); err != nil {
		t.Fatalf("%v %s", err, out)
	}
	binary, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	asset := "tessera_0.1.0-alpha.2_" + runtime.GOOS + "_" + runtime.GOARCH + "_standalone"
	if runtime.GOOS == "windows" {
		asset += ".exe"
	}
	return asset, binary
}

func release(t *testing.T, serveBinary http.HandlerFunc, asset string, binary []byte) *httptest.Server {
	mux := http.NewServeMux()
	mux.HandleFunc("/v0.1.0-alpha.2/tessera_0.1.0-alpha.2_checksums.txt", func(w http.ResponseWriter, r *http.Request) {
		fmt.Fprintf(w, "%x  other.zip\n%x  %s\n", sha256.Sum256(nil), sha256.Sum256(binary), asset)
	})
	mux.HandleFunc("/v0.1.0-alpha.2/"+asset, serveBinary)
	server := httptest.NewServer(mux)
	t.Cleanup(server.Close)
	return server
}

func TestVerifiedHandoffAndOfflineReuse(t *testing.T) {
	asset, binary := fixture(t)
	server := release(t, func(w http.ResponseWriter, r *http.Request) { w.Write(binary) }, asset, binary)
	run := launcher(t, "-X main.releases="+server.URL)
	for i := 0; i < 2; i++ {
		cmd := run("init", "two words", "$HOME")
		cmd.Stdin = strings.NewReader("hello")
		out, err := cmd.Output()
		if cmd.ProcessState.ExitCode() != 23 || string(out) != `["init" "two words" "$HOME"] hello` {
			t.Fatalf("%v %s", err, out)
		}
		server.Close()
	}
}

func TestConcurrentRetryAfterCorruptRelease(t *testing.T) {
	asset, binary := fixture(t)
	var downloads atomic.Int32
	server := release(t, func(w http.ResponseWriter, r *http.Request) {
		if downloads.Add(1) == 1 {
			w.Write([]byte("incomplete"))
			return
		}
		time.Sleep(200 * time.Millisecond)
		w.Write(binary)
	}, asset, binary)
	run := launcher(t, "-X main.releases="+server.URL)
	if out, err := run("up").CombinedOutput(); err == nil || !strings.Contains(string(out), "checksum mismatch") {
		t.Fatalf("%v %s", err, out)
	}
	done := make(chan *exec.Cmd, 2)
	for i := 0; i < 2; i++ {
		go func() { cmd := run("up"); cmd.Run(); done <- cmd }()
	}
	for i := 0; i < 2; i++ {
		if cmd := <-done; cmd.ProcessState.ExitCode() != 23 {
			t.Errorf("unexpected exit %v", cmd.ProcessState)
		}
	}
	if downloads.Load() != 2 {
		t.Errorf("expected one download on retry, got %d", downloads.Load()-1)
	}
}
