package installation

import (
	"context"
	"fmt"
	"io"
	"net/http"
	"strings"
	"testing"
)

type archiveTransport func(*http.Request) (*http.Response, error)

func (fn archiveTransport) RoundTrip(r *http.Request) (*http.Response, error) { return fn(r) }

func TestRuntimeArchiveRejectsTampering(t *testing.T) {
	old := http.DefaultClient
	t.Cleanup(func() { http.DefaultClient = old })
	http.DefaultClient = &http.Client{Transport: archiveTransport(func(r *http.Request) (*http.Response, error) {
		if !strings.HasPrefix(r.URL.String(), runtimeBase+"v0.1.0-alpha.1/") {
			t.Fatal("unexpected runtime location")
		}
		return &http.Response{StatusCode: 200, Body: io.NopCloser(strings.NewReader("unexpected archive"))}, nil
	})}
	descriptor := fmt.Sprintf("v0.1.0-alpha.1:%064x:%064x:%064x", 1, 2, 3)
	if err := loadRuntime(context.Background(), descriptor); err == nil || !strings.Contains(err.Error(), "integrity verification") {
		t.Fatalf("unexpected result %v", err)
	}
}

func TestRuntimePreservesBothDockerImageIdentities(t *testing.T) {
	old := releaseRuntime
	t.Cleanup(func() { releaseRuntime = old })
	releaseRuntime = fmt.Sprintf("v0.1.0-alpha.1:%064x:%064x:%064x", 1, 2, 3)
	parent := t.TempDir()
	for _, id := range []string{fmt.Sprintf("sha256:%064x", 2), fmt.Sprintf("sha256:%064x", 3)} {
		path, err := Create(parent+"/"+id[7:], parent, 8443, id)
		if err != nil {
			t.Fatal(err)
		}
		saved, err := readManifest(path)
		if err != nil || saved.Runtime != releaseRuntime || saved.Image != id {
			t.Fatal("lost pinned image on restart")
		}
	}
}
