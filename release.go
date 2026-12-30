package main

import (
	"crypto/sha256"
	"fmt"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"regexp"
	"runtime"
	"strings"
	"time"
)

var releases = "https://github.com/mdombrov-33/tessera/releases/download"

func provision(tag string) (string, error) {
	if !regexp.MustCompile(`^v[0-9]+\.[0-9]+\.[0-9]+(-[a-zA-Z0-9.-]+)?$`).MatchString(tag) {
		return "", fmt.Errorf("no release tag for %q; install github.com/mdombrov-33/tessera@latest", tag)
	}
	platform := runtime.GOOS + "_" + runtime.GOARCH
	stem := "tessera_" + tag[1:]
	asset := stem + "_" + platform + "_standalone"
	switch platform {
	case "darwin_arm64", "darwin_amd64", "linux_arm64", "linux_amd64":
	case "windows_amd64":
		asset += ".exe"
	default:
		return "", fmt.Errorf("unsupported platform %s", platform)
	}
	root, err := os.UserCacheDir()
	if err != nil {
		return "", err
	}
	dir := filepath.Join(root, "tessera", "standalone", tag, platform)
	if err := os.MkdirAll(dir, 0700); err != nil {
		return "", err
	}
	lock, err := lockRelease(filepath.Join(dir, "install.lock"))
	if err != nil {
		return "", err
	}
	defer lock.Close()
	// Interrupted processes release the OS lock but may leave partial files.
	entries, err := os.ReadDir(dir)
	if err != nil {
		return "", err
	}
	for _, entry := range entries {
		if strings.HasPrefix(entry.Name(), ".download-") && !entry.IsDir() {
			if err := os.Remove(filepath.Join(dir, entry.Name())); err != nil {
				return "", err
			}
		}
	}
	path := filepath.Join(dir, asset)
	checksum := path + ".sha256"
	if data, err := os.ReadFile(checksum); err == nil {
		if file, err := os.Open(path); err == nil {
			hash := sha256.New()
			_, err = io.Copy(hash, file)
			file.Close()
			if err == nil && fmt.Sprintf("%x", hash.Sum(nil)) == string(data) {
				return path, nil
			}
		}
	}
	fmt.Fprintln(os.Stderr, "Downloading and verifying", asset)
	url := releases + "/" + tag + "/"
	manifest, err := download(url + stem + "_checksums.txt")
	if err != nil {
		return "", err
	}
	data, err := io.ReadAll(io.LimitReader(manifest, 1<<20))
	manifest.Close()
	if err != nil {
		return "", err
	}
	var digest string
	for _, line := range strings.Split(string(data), "\n") {
		fields := strings.Fields(line)
		if len(fields) == 2 && fields[1] == asset {
			digest = fields[0]
		}
	}
	if digest == "" {
		return "", fmt.Errorf("missing checksum for %s", asset)
	}
	body, err := download(url + asset)
	if err != nil {
		return "", err
	}
	defer body.Close()
	tmp, err := os.CreateTemp(dir, ".download-")
	if err != nil {
		return "", err
	}
	defer os.Remove(tmp.Name())
	hash := sha256.New()
	_, err = io.Copy(io.MultiWriter(tmp, hash), body)
	closeErr := tmp.Close()
	if err != nil {
		return "", err
	}
	if closeErr != nil {
		return "", closeErr
	}
	if fmt.Sprintf("%x", hash.Sum(nil)) != digest {
		return "", fmt.Errorf("checksum mismatch for %s; retry the command", asset)
	}
	if err := os.Chmod(tmp.Name(), 0700); err != nil {
		return "", err
	}
	if err := os.WriteFile(checksum, []byte(digest), 0600); err != nil {
		return "", err
	}
	return path, os.Rename(tmp.Name(), path)
}

func download(url string) (io.ReadCloser, error) {
	client := http.Client{Timeout: 15 * time.Minute}
	res, err := client.Get(url)
	if err != nil {
		return nil, fmt.Errorf("cannot download %s; check your connection and retry", url)
	}
	if res.StatusCode != http.StatusOK {
		res.Body.Close()
		return nil, fmt.Errorf("cannot download %s (HTTP %d); check release availability and retry", url, res.StatusCode)
	}
	return res.Body, nil
}
