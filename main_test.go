package main_test

import (
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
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
