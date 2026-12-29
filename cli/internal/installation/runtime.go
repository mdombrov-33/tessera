package installation

import (
	"context"
	"crypto/sha256"
	"errors"
	"fmt"
	"io"
	"net/http"
	"os"
	"os/exec"
	"regexp"
	"runtime"
	"strings"
)

const runtimeBase = "https://github.com/mdombrov-33/tessera/releases/download/"
const maxRuntimeBytes = 512 << 20

// The release build pins both the archive bytes and the Docker image ID.
// The saved descriptor lets a later CLI restore the original image on cache loss.
var runtimePattern = regexp.MustCompile(`^v[0-9]+\.[0-9]+\.[0-9]+-alpha\.[0-9]+:[0-9a-f]{64}:[0-9a-f]{64}:[0-9a-f]{64}$`)

func runtimeImages(descriptor string) ([]string, error) {
	if !runtimePattern.MatchString(descriptor) {
		return nil, errors.New("invalid release runtime descriptor")
	}
	// Docker's classic store uses the config digest. The containerd store
	// identifies the same archive by its platform manifest digest.
	parts := strings.Split(descriptor, ":")
	return []string{"sha256:" + parts[2], "sha256:" + parts[3]}, nil
}

func loadRuntime(ctx context.Context, descriptor string) error {
	if _, err := runtimeImages(descriptor); err != nil {
		return err
	}
	parts := strings.Split(descriptor, ":")
	url := runtimeBase + parts[0] + "/tessera-runtime-linux-" + runtime.GOARCH + ".tar.gz"
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, url, nil)
	if err != nil {
		return err
	}
	req.Header.Set("Accept-Encoding", "identity")
	response, err := http.DefaultClient.Do(req)
	if err != nil {
		return errors.New("could not reach GitHub for the matching Tessera runtime")
	}
	defer response.Body.Close()
	if response.StatusCode != http.StatusOK {
		return fmt.Errorf("runtime download returned HTTP %d", response.StatusCode)
	}
	archive, err := os.CreateTemp("", "tessera-runtime-*.tar.gz")
	if err != nil {
		return err
	}
	defer os.Remove(archive.Name())
	defer archive.Close()
	digest := sha256.New()
	size, err := io.Copy(io.MultiWriter(archive, digest), io.LimitReader(response.Body, maxRuntimeBytes+1))
	if err != nil || size > maxRuntimeBytes || fmt.Sprintf("%x", digest.Sum(nil)) != parts[1] {
		return errors.New("runtime download failed integrity verification")
	}
	if _, err := archive.Seek(0, io.SeekStart); err != nil {
		return err
	}
	cmd := exec.CommandContext(ctx, "docker", "load")
	cmd.Stdin = archive
	if err := cmd.Run(); err != nil {
		return errors.New("Docker could not load the verified Tessera runtime")
	}
	return nil
}
