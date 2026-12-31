package installation

import (
	"context"
	"crypto/sha256"
	"fmt"
	"os"
	"path/filepath"
	"testing"
	"time"
)

func TestExploreRequiresConfirmationForThisAttempt(t *testing.T) {
	if os.PathSeparator != '/' {
		t.Skip("standalone installation requires Unix permissions")
	}
	root, err := createNative(filepath.Join(t.TempDir(), "installation"), t.TempDir(), 9443)
	if err != nil {
		t.Fatal(err)
	}
	token, wait, err := GrantExplore(root, "project", "environment")
	if err != nil {
		t.Fatal(err)
	}
	digest := fmt.Sprintf("%x", sha256.Sum256([]byte(token)))
	grant := filepath.Join(root, "grants", digest)
	data, err := os.ReadFile(grant)
	if err != nil || string(data) != "project/environment" {
		t.Fatal("the login grant must carry the requested scope")
	}
	if err := os.Remove(grant); err != nil {
		t.Fatal(err)
	}
	ctx, cancel := context.WithTimeout(t.Context(), 100*time.Millisecond)
	defer cancel()
	if wait(ctx) {
		t.Fatal("consuming the grant alone confirmed Explore")
	}
	token, wait, err = GrantExplore(root, "project", "environment")
	if err != nil {
		t.Fatal(err)
	}
	digest = fmt.Sprintf("%x", sha256.Sum256([]byte(token)))
	ack := filepath.Join(root, "grants", digest+".confirmed")
	if err := os.WriteFile(ack, []byte(digest+"/project/environment"), 0600); err != nil {
		t.Fatal(err)
	}
	if !wait(t.Context()) {
		t.Fatal("expected confirmation for this attempt")
	}
}
