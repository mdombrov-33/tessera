package commands

import (
	"bytes"
	"errors"
	"strings"
	"testing"

	"github.com/mdombrov-33/tessera/cli/internal/installation"
)

func TestDiagnosticsLeadWithProblems(t *testing.T) {
	var out bytes.Buffer
	cmd := NewRoot()
	cmd.SetOut(&out)
	report := installation.Inspection{
		Status: installation.Status{Installation: "/tmp/owner's project"},
		Checks: []installation.Check{
			{Name: "docker_cli", Result: "pass", Detail: "Docker CLI found."},
			{Name: "services", Result: "unknown", Detail: "Cannot inspect services."},
			{Name: "docker_daemon", Result: "fail", Detail: "Start Docker."},
		},
	}
	if !errors.Is(writeDoctor(cmd, report, false), ErrNotReady) {
		t.Fatal("expected non-ready result")
	}
	text := out.String()
	fail, unknown, pass := strings.Index(text, "FAIL"), strings.Index(text, "UNKNOWN"), strings.Index(text, "PASS")
	if fail < 0 || fail >= unknown || unknown >= pass || !strings.Contains(text, "Start Docker.") || !strings.Contains(text, "Cannot inspect services.") || strings.Contains(text, "\x1b") {
		t.Fatalf("unexpected report %q", text)
	}
	if report.Checks[0].Name != "docker_cli" {
		t.Fatal("changed original check order")
	}
}

func TestReadyStatusSeparatesTrustAndHistory(t *testing.T) {
	var out bytes.Buffer
	cmd := NewRoot()
	cmd.SetOut(&out)
	status := installation.Status{State: "ready", WorkbenchURL: "https://localhost:8443", Installation: "/tmp/test", Application: "ready", Proxy: "running", Database: "ready", Migration: "unknown"}
	if err := writeStatus(cmd, status, false); err != nil {
		t.Fatal(err)
	}
	for _, want := range []string{"Workbench ready", "https://localhost:8443", "Migration       unknown", "Browser trust was not checked."} {
		if !strings.Contains(out.String(), want) {
			t.Fatalf("missing %q in %s", want, out.String())
		}
	}
	out.Reset()
	status.State = "starting"
	if !errors.Is(writeStatus(cmd, status, false), ErrNotReady) || strings.Contains(out.String(), "Workbench ready") || !strings.Contains(out.String(), "Configured URL") {
		t.Fatal(out.String())
	}
}

func TestRecoveryQuotesBothPaths(t *testing.T) {
	got := retrySetup("/tmp/owner's dir", "/tmp/$(example)")
	if got != "tessera init --dir '/tmp/owner'\\''s dir' --installation-dir '/tmp/$(example)'" {
		t.Fatal(got)
	}
}
