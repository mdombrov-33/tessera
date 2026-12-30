package main_test

import (
	"crypto/sha256"
	"debug/buildinfo"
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
	return buildLauncher(t, "-X main.version=v0.1.0-alpha.2 "+flags)
}

func buildLauncher(t *testing.T, flags string) func(...string) *exec.Cmd {
	t.Helper()
	home := t.TempDir()
	path := filepath.Join(home, "tessera.exe")
	if out, err := exec.Command("go", "build", "-ldflags", flags, "-o", path, ".").CombinedOutput(); err != nil {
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
	for _, command := range []string{"init", "up", "status", "doctor", "open", "down", "run", "disconnect"} {
		out, err = run(command, "--help").CombinedOutput()
		if err != nil || !strings.Contains(string(out), "Usage: tessera "+command) {
			t.Fatalf("%v %s", err, out)
		}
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

func TestReleaseProvenance(t *testing.T) {
	legacy, binary := fixture(t)
	asset := strings.Replace(legacy, "alpha.2", "alpha.3", 1)
	var revision atomic.Value
	revision.Store("invalid")
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		record := fmt.Sprintf(`{"version":"v0.1.0-alpha.3","revision":"%s"}`, revision.Load())
		switch filepath.Base(r.URL.Path) {
		case asset:
			w.Write(binary)
		case "provenance.json":
			fmt.Fprint(w, record)
		case "tessera_0.1.0-alpha.3_checksums.txt":
			fmt.Fprintf(w, "%x  provenance.json\n%x  %s\n", sha256.Sum256([]byte(record)), sha256.Sum256(binary), asset)
		default:
			http.NotFound(w, r)
		}
	}))
	defer server.Close()
	run := launcher(t, "-X main.version=v0.1.0-alpha.3 -X main.releases="+server.URL)
	if out, err := run("up").CombinedOutput(); err == nil || !strings.Contains(string(out), "provenance") {
		t.Fatalf("%v %s", err, out)
	}

	info, err := buildinfo.ReadFile(run("up").Path)
	if err != nil {
		t.Fatal(err)
	}
	revision.Store(strings.Repeat("a", 40))
	for _, setting := range info.Settings {
		if setting.Key == "vcs.revision" {
			if out, err := run("up").CombinedOutput(); err == nil || !strings.Contains(string(out), "provenance") {
				t.Fatalf("%v %s", err, out)
			}
			revision.Store(setting.Value)
		}
	}
	for i := 0; i < 2; i++ {
		cmd := run("up")
		if out, err := cmd.CombinedOutput(); cmd.ProcessState.ExitCode() != 23 {
			t.Fatalf("%v %s", err, out)
		}
		server.Close()
	}
}

func TestConcurrentInitializations(t *testing.T) {
	asset, binary := fixture(t)
	server := release(t, func(w http.ResponseWriter, r *http.Request) { w.Write(binary) }, asset, binary)
	run := launcher(t, "-X main.releases="+server.URL)
	done := make(chan *exec.Cmd, 2)
	for i := 0; i < 2; i++ {
		go func() { cmd := run("init"); cmd.Run(); done <- cmd }()
	}
	for i := 0; i < 2; i++ {
		if cmd := <-done; cmd.ProcessState.ExitCode() != 23 {
			t.Errorf("overlapping setup: %v", cmd.ProcessState)
		}
	}
}

func TestRecoverLegacyInstallation(t *testing.T) {
	asset, binary := fixture(t)
	server := release(t, func(w http.ResponseWriter, r *http.Request) { w.Write(binary) }, asset, binary)
	run := launcher(t, "-X main.version=v0.1.0-alpha.3 -X main.releases="+server.URL)
	cmd := run("--runtime", "v0.1.0-alpha.2", "up")
	if out, err := cmd.Output(); cmd.ProcessState.ExitCode() != 23 || string(out) != `["up"] ` {
		t.Fatalf("%v %s", err, out)
	}
}

func TestModuleLauncherVersion(t *testing.T) {
	run := buildLauncher(t, "-X main.releases=http://127.0.0.1:1")
	cmd := run("--version")
	info, err := buildinfo.ReadFile(cmd.Path)
	if err != nil {
		t.Fatal(err)
	}
	out, err := cmd.CombinedOutput()
	if err != nil || string(out) != "tessera launcher "+info.Main.Version+" (runtime v0.1.0-alpha.2)\n" {
		t.Fatalf("%v %s", err, out)
	}
}

func TestModuleLauncherRejectsSubstitutedRelease(t *testing.T) {
	asset, binary := fixture(t)
	server := release(t, func(w http.ResponseWriter, r *http.Request) { w.Write(binary) }, asset, binary)
	run := buildLauncher(t, "-X main.releases="+server.URL)
	if out, err := run("up").CombinedOutput(); err == nil || !strings.Contains(string(out), "checksum mismatch for "+asset) {
		t.Fatalf("accepted substituted binary and matching manifest: %v %s", err, out)
	}
}

func TestModuleLauncherRejectsSubstitutedCache(t *testing.T) {
	asset, binary := fixture(t)
	server := release(t, func(w http.ResponseWriter, r *http.Request) { w.Write(binary) }, asset, binary)
	flags := "-X main.releases=" + server.URL
	// Seed the shared cache through a legacy build trusting the altered manifest.
	seed := launcher(t, flags)("up")
	if out, err := seed.CombinedOutput(); seed.ProcessState.ExitCode() != 23 {
		t.Fatalf("seed cache: %v %s", err, out)
	}
	cmd := buildLauncher(t, flags)("up")
	cmd.Env = seed.Env
	if out, err := cmd.CombinedOutput(); err == nil || !strings.Contains(string(out), "checksum mismatch for "+asset) {
		t.Fatalf("expected rejection of cached substitute: %v %s", err, out)
	}
}
