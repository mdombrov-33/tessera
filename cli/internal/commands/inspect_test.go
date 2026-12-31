package commands

import (
	"bytes"
	"encoding/json"
	"errors"
	"github.com/mdombrov-33/tessera/cli/internal/setup"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/mdombrov-33/tessera/cli/internal/installation"
)

func TestStatusDistinguishesMissingAndInvalidInstallation(t *testing.T) {
	existing := t.TempDir()
	missing := filepath.Join(existing, "missing")
	for _, test := range []struct {
		path  string
		state string
	}{
		{missing, "missing"},
		{existing, "invalid"},
	} {
		t.Run(test.state, func(t *testing.T) {
			var output bytes.Buffer
			cmd := NewRoot()
			cmd.SetOut(&output)
			cmd.SetArgs([]string{"status", "--installation-dir", test.path, "--json"})
			if err := cmd.Execute(); !errors.Is(err, ErrNotReady) {
				t.Fatalf("expected non-ready outcome, got %v", err)
			}
			var result installation.Status
			if err := json.Unmarshal(output.Bytes(), &result); err != nil {
				t.Fatal(err)
			}
			if result.State != test.state || result.WorkbenchURL != "" {
				t.Fatalf("unexpected status: %+v", result)
			}
		})
	}
	if _, err := os.Stat(missing); !errors.Is(err, os.ErrNotExist) {
		t.Fatalf("status changed the installation directory: %v", err)
	}
}

func TestDoctorReportsMissingDockerWithoutStartingSetup(t *testing.T) {
	t.Setenv("PATH", t.TempDir())
	directory := filepath.Join(t.TempDir(), "installation")
	var output bytes.Buffer
	cmd := NewRoot()
	cmd.SetOut(&output)
	cmd.SetArgs([]string{"doctor", "--installation-dir", directory, "--json"})
	if err := cmd.Execute(); !errors.Is(err, ErrNotReady) {
		t.Fatalf("expected failed checks, got %v", err)
	}
	var result struct {
		Passed bool
		Checks []installation.Check
	}
	if err := json.Unmarshal(output.Bytes(), &result); err != nil {
		t.Fatal(err)
	}
	results := make(map[string]string)
	for _, check := range result.Checks {
		results[check.Name] = check.Result
	}
	if result.Passed || results["docker_cli"] != "fail" || results["docker_daemon"] != "unknown" || results["installation"] != "fail" {
		t.Fatalf("unexpected doctor result: %+v", result)
	}
	if _, err := os.Stat(directory); !errors.Is(err, os.ErrNotExist) {
		t.Fatalf("doctor changed the installation directory: %v", err)
	}
}

func TestDoctorReportsComposeDeliveryForConnectedProject(t *testing.T) {
	t.Setenv("PATH", t.TempDir())
	root, err := filepath.EvalSymlinks(t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	repo := filepath.Join(root, "repo")
	workspace := filepath.Join(repo, "tessera")
	if err := os.MkdirAll(workspace, 0700); err != nil {
		t.Fatal(err)
	}
	t.Chdir(repo)
	directory := filepath.Join(root, "private")
	if _, err := installation.Create(directory, workspace, 8443, "sha256:"+strings.Repeat("a", 64)); err != nil {
		t.Fatal(err)
	}
	request, err := destination(nil, appOptions{}, "orders")
	if err != nil {
		t.Fatal(err)
	}
	c, err := newConnection(directory, workspace, installation.WorkbenchURL(8443), request, setup.Plan{Python: true})
	if err != nil {
		t.Fatal(err)
	}
	if err := writeFiles(c); err != nil {
		t.Fatal(err)
	}
	var output bytes.Buffer
	cmd := NewRoot()
	cmd.SetOut(&output)
	cmd.SetArgs([]string{"doctor", "--installation-dir", directory, "--json"})
	if err := cmd.Execute(); !errors.Is(err, ErrNotReady) {
		t.Fatal(err)
	}
	if !strings.Contains(output.String(), `"name":"delivery","result":"unknown"`) {
		t.Fatal(output.String())
	}
}
