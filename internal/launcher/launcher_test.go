package launcher_test

import (
	"bytes"
	"crypto/sha256"
	"debug/buildinfo"
	"encoding/json"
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

const launcherPackage = "github.com/mdombrov-33/tessera/internal/launcher"
const fixtureVersion = "v0.1.0-alpha.3"
const fixtureRevision = "0c79956e795a1ab2dedece6e80f3810aa1736358"

func fixtureLauncher(t *testing.T, server *httptest.Server, binary []byte) func(...string) *exec.Cmd {
	t.Helper()
	return buildLauncher(t, fmt.Sprintf("-X "+launcherPackage+".releases=%s -X "+launcherPackage+".digest_%s_%s=%x", server.URL, runtime.GOOS, runtime.GOARCH, sha256.Sum256(binary)))
}

func buildLauncher(t *testing.T, flags string) func(...string) *exec.Cmd {
	t.Helper()
	home := t.TempDir()
	path := filepath.Join(home, "tessera.exe")
	if out, err := exec.Command("go", "build", "-ldflags", flags, "-o", path, "github.com/mdombrov-33/tessera").CombinedOutput(); err != nil {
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
	run := buildLauncher(t, "-X "+launcherPackage+".releases=http://127.0.0.1:1")
	for _, command := range []string{"init", "up", "status", "doctor", "open", "down", "run", "disconnect"} {
		out, err := run(command, "--help").CombinedOutput()
		if err != nil || !strings.Contains(string(out), "Usage: tessera "+command) {
			t.Fatalf("%v %s", err, out)
		}
	}
	out, err := run("--help").CombinedOutput()
	if err != nil || !strings.Contains(string(out), "tessera init") || strings.Contains(string(out), "--runtime") {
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
	asset := "tessera_" + fixtureVersion[1:] + "_" + runtime.GOOS + "_" + runtime.GOARCH + "_standalone"
	if runtime.GOOS == "windows" {
		asset += ".exe"
	}
	return asset, binary
}

func release(t *testing.T, serveBinary http.HandlerFunc, asset string, binary []byte) *httptest.Server {
	mux := http.NewServeMux()
	base := "/runtime-" + fixtureVersion + "/"
	record := fmt.Sprintf(`{"version":"%s","revision":"%s"}`, fixtureVersion, fixtureRevision)
	mux.HandleFunc(base+"provenance.json", func(w http.ResponseWriter, r *http.Request) {
		fmt.Fprint(w, record)
	})
	mux.HandleFunc(base+"tessera_"+fixtureVersion[1:]+"_checksums.txt", func(w http.ResponseWriter, r *http.Request) {
		fmt.Fprintf(w, "%x  provenance.json\n%x  %s\n", sha256.Sum256([]byte(record)), sha256.Sum256(binary), asset)
	})
	mux.HandleFunc(base+asset, serveBinary)
	server := httptest.NewServer(mux)
	t.Cleanup(server.Close)
	return server
}

func TestVerifiedHandoffAndOfflineReuse(t *testing.T) {
	t.Setenv("TESSERA_LOG_LEVEL", "")
	asset, binary := fixture(t)
	server := release(t, func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Length", fmt.Sprint(len(binary)))
		w.Write(binary)
	}, asset, binary)
	run := fixtureLauncher(t, server, binary)
	for i := 0; i < 2; i++ {
		cmd := run("init", "two words", "$HOME")
		var stderr bytes.Buffer
		cmd.Stderr = &stderr
		cmd.Stdin = strings.NewReader("hello")
		out, err := cmd.Output()
		if cmd.ProcessState.ExitCode() != 23 || string(out) != `["init" "two words" "$HOME"] hello` {
			t.Fatalf("%v %s", err, out)
		}
		if i == 0 && (!strings.Contains(stderr.String(), "Verified") || !strings.Contains(stderr.String(), fmt.Sprintf("%d bytes", len(binary)))) {
			t.Fatalf("missing measured progress: %s", stderr.String())
		}
		if i == 1 && stderr.Len() != 0 {
			t.Fatalf("cached launch: %s", stderr.String())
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
	run := fixtureLauncher(t, server, binary)
	cmd := run("up", "seeded-secret")
	cmd.Env = append(cmd.Env, "TESSERA_LOG_LEVEL=DEBUG", "TESSERA_LOG_FORMAT=json")
	var stderr bytes.Buffer
	cmd.Stderr = &stderr
	if err := cmd.Run(); err == nil || !strings.Contains(stderr.String(), "checksum mismatch") {
		t.Fatalf("%v %s", err, stderr.String())
	}
	var event map[string]any
	count := 0
	for _, line := range strings.Split(stderr.String(), "\n") {
		if json.Unmarshal([]byte(line), &event) == nil && event["outcome"] == "failure" {
			count++
			if event["operation"] != "verify" || event["outcome"] != "failure" || event["category"] != "checksum" || event["version"] == nil || event["duration"] == nil || event["time"] == nil || strings.Contains(line, "seeded-secret") || strings.Contains(line, server.URL) {
				t.Fatalf("unsafe or incomplete diagnostic: %s", line)
			}
		}
	}
	if count != 1 {
		t.Fatalf("expected one failure event: %s", stderr.String())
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
	asset, binary := fixture(t)
	var revision atomic.Value
	revision.Store("invalid")
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		record := fmt.Sprintf(`{"version":"%s","revision":"%s"}`, fixtureVersion, revision.Load())
		switch filepath.Base(r.URL.Path) {
		case asset:
			w.Write(binary)
		case "provenance.json":
			fmt.Fprint(w, record)
		case "tessera_" + fixtureVersion[1:] + "_checksums.txt":
			fmt.Fprintf(w, "%x  provenance.json\n%x  %s\n", sha256.Sum256([]byte(record)), sha256.Sum256(binary), asset)
		default:
			http.NotFound(w, r)
		}
	}))
	defer server.Close()
	run := fixtureLauncher(t, server, binary)
	if out, err := run("up").CombinedOutput(); err == nil || !strings.Contains(string(out), "provenance") {
		t.Fatalf("%v %s", err, out)
	}

	revision.Store(strings.Repeat("a", 40))
	if out, err := run("up").CombinedOutput(); err == nil || !strings.Contains(string(out), "provenance") {
		t.Fatalf("%v %s", err, out)
	}
	revision.Store(fixtureRevision)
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
	run := fixtureLauncher(t, server, binary)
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

func TestModuleLauncherVersion(t *testing.T) {
	run := buildLauncher(t, "-X "+launcherPackage+".releases=http://127.0.0.1:1")
	cmd := run("--version")
	info, err := buildinfo.ReadFile(cmd.Path)
	if err != nil {
		t.Fatal(err)
	}
	out, err := cmd.CombinedOutput()
	if err != nil || string(out) != "tessera launcher "+info.Main.Version+" (runtime "+fixtureVersion+")\n" {
		t.Fatalf("%v %s", err, out)
	}
}

func TestModuleLauncherRejectsSubstitutedRelease(t *testing.T) {
	asset, binary := fixture(t)
	server := release(t, func(w http.ResponseWriter, r *http.Request) { w.Write(binary) }, asset, binary)
	run := buildLauncher(t, "-X "+launcherPackage+".releases="+server.URL)
	if out, err := run("up").CombinedOutput(); err == nil || !strings.Contains(string(out), "checksum mismatch for "+asset) {
		t.Fatalf("accepted substituted binary and matching manifest: %v %s", err, out)
	}
}

func TestModuleLauncherRejectsSubstitutedCache(t *testing.T) {
	asset, binary := fixture(t)
	server := release(t, func(w http.ResponseWriter, r *http.Request) { w.Write(binary) }, asset, binary)
	flags := "-X " + launcherPackage + ".releases=" + server.URL
	// Seed the shared cache through a fixture build pinning different bytes.
	seed := fixtureLauncher(t, server, binary)("up")
	if out, err := seed.CombinedOutput(); seed.ProcessState.ExitCode() != 23 {
		t.Fatalf("seed cache: %v %s", err, out)
	}
	cmd := buildLauncher(t, flags)("up")
	cmd.Env = seed.Env
	if out, err := cmd.CombinedOutput(); err == nil || !strings.Contains(string(out), "checksum mismatch for "+asset) {
		t.Fatalf("expected rejection of cached substitute: %v %s", err, out)
	}
}
