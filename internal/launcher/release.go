package launcher

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"time"
)

var releases = "https://github.com/mdombrov-33/tessera/releases/download"

// Update the runtime version, source revision and asset pins together.
const runtimeVersion = "v0.1.0-alpha.3"
const runtimeRevision = "0c79956e795a1ab2dedece6e80f3810aa1736358"

// Separate linker symbols let process tests pin a local fixture at build time.
var (
	digest_darwin_amd64  = "1e5bb8a822619d8789f780c8a41a82f0dcf2484b3f69dd0663408e045e31251d"
	digest_darwin_arm64  = "4c18cb3502dd93cfb10fa96e7cfa9bea8fadaf96cad4acb01e6399dbc36e037b"
	digest_linux_amd64   = "46528d2279ad78f5ae87e89812e3036f9d63b34fc0cbb87e7c31443b65ec6be2"
	digest_linux_arm64   = "a1ff403fb9d52ecd7a1aec1e6e5e3b554779997accf2eb25d61181bb11fb0721"
	digest_windows_amd64 = "a20ca4f892950776c9337a66f73fc664d82474ee5676deefc99165cbdc5ecbba"
)

var runtimeDigests = map[string]string{
	"darwin_amd64":  digest_darwin_amd64,
	"darwin_arm64":  digest_darwin_arm64,
	"linux_amd64":   digest_linux_amd64,
	"linux_arm64":   digest_linux_arm64,
	"windows_amd64": digest_windows_amd64,
}

func provision(logger *slog.Logger) (result string, failure error) {
	operation, category := "cache", "storage"
	started := time.Now()
	finish := func(err error) {
		outcome, reason := "success", ""
		if err != nil {
			outcome, reason = "failure", category
		}
		logger.Debug("launcher", "operation", operation, "outcome", outcome, "category", reason, "version", runtimeVersion, "duration", time.Since(started))
		started = time.Now()
	}
	defer func() { finish(failure) }()
	platform := runtime.GOOS + "_" + runtime.GOARCH
	pin := runtimeDigests[platform]
	if pin == "" {
		category = "platform"
		return "", fmt.Errorf("unsupported platform %s", platform)
	}
	stem := "tessera_" + runtimeVersion[1:]
	asset := stem + "_" + platform + "_standalone"
	if runtime.GOOS == "windows" {
		asset += ".exe"
	}
	root, err := os.UserCacheDir()
	if err != nil {
		return "", err
	}
	dir := filepath.Join(root, "tessera", "standalone", runtimeVersion, platform)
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
	if file, err := os.Open(path); err == nil {
		hash := sha256.New()
		_, err = io.Copy(hash, file)
		file.Close()
		if err == nil && fmt.Sprintf("%x", hash.Sum(nil)) == pin {
			return path, nil
		}
	}
	finish(nil)
	operation, category = "release", "manifest"
	fmt.Fprintln(os.Stderr, "Tessera   Checking release", runtimeVersion)
	url := releases + "/runtime-" + runtimeVersion + "/"
	manifest, err := download(url + stem + "_checksums.txt")
	if err != nil {
		return "", err
	}
	data, err := io.ReadAll(io.LimitReader(manifest, 1<<20))
	manifest.Close()
	if err != nil {
		return "", err
	}
	var digest, provenance string
	for _, line := range strings.Split(string(data), "\n") {
		fields := strings.Fields(line)
		if len(fields) == 2 {
			switch fields[1] {
			case asset:
				digest = fields[0]
			case "provenance.json":
				provenance = fields[0]
			}
		}
	}
	if digest == "" {
		return "", fmt.Errorf("missing checksum for %s", asset)
	}
	if digest != pin {
		category = "checksum"
		return "", fmt.Errorf("checksum mismatch for %s against embedded runtime pin", asset)
	}
	// The original alpha.2 manifest predates provenance records.
	if provenance != "" || runtimeVersion != "v0.1.0-alpha.2" {
		category = "provenance"
		record, err := download(url + "provenance.json")
		if err != nil {
			return "", err
		}
		data, err := io.ReadAll(io.LimitReader(record, 1<<16))
		record.Close()
		var info struct{ Version, Revision string }
		if err != nil || fmt.Sprintf("%x", sha256.Sum256(data)) != provenance ||
			json.Unmarshal(data, &info) != nil || info.Version != runtimeVersion || info.Revision != runtimeRevision {
			return "", fmt.Errorf("invalid release provenance for %s", runtimeVersion)
		}
	}
	finish(nil)
	operation, category = "download", "transfer"
	fmt.Fprintln(os.Stderr, "Tessera   Downloading standalone CLI")
	response, err := fetch(url + asset)
	if err != nil {
		return "", err
	}
	defer response.Body.Close()
	category = "storage"
	tmp, err := os.CreateTemp(dir, ".download-")
	if err != nil {
		return "", err
	}
	defer os.Remove(tmp.Name())
	hash := sha256.New()
	progress := &downloadProgress{total: response.ContentLength}
	_, err = io.Copy(io.MultiWriter(tmp, hash, progress), response.Body)
	closeErr := tmp.Close()
	if err != nil {
		category = "transfer"
		return "", err
	}
	if closeErr != nil {
		return "", closeErr
	}
	finish(nil)
	operation, category = "verify", "checksum"
	fmt.Fprintln(os.Stderr, "Tessera   Verifying checksum")
	if fmt.Sprintf("%x", hash.Sum(nil)) != digest {
		return "", fmt.Errorf("checksum mismatch for %s; retry the command", asset)
	}
	category = "storage"
	if err := os.Chmod(tmp.Name(), 0700); err != nil {
		return "", err
	}
	if err := os.Rename(tmp.Name(), path); err != nil {
		return "", err
	}
	fmt.Fprintln(os.Stderr, "Tessera   Verified standalone CLI")
	return path, nil
}

func download(url string) (io.ReadCloser, error) {
	response, err := fetch(url)
	if err != nil {
		return nil, err
	}
	return response.Body, nil
}

func fetch(url string) (*http.Response, error) {
	client := http.Client{Timeout: 15 * time.Minute}
	res, err := client.Get(url)
	if err != nil {
		return nil, fmt.Errorf("cannot download release file; check your connection and retry")
	}
	if res.StatusCode != http.StatusOK {
		res.Body.Close()
		return nil, fmt.Errorf("cannot download release file (HTTP %d); check release availability and retry", res.StatusCode)
	}
	return res, nil
}

type downloadProgress struct {
	total, received, next int64
}

func (p *downloadProgress) Write(data []byte) (int, error) {
	p.received += int64(len(data))
	if p.total > 0 && (p.received >= p.next || p.received == p.total) {
		fmt.Fprintf(os.Stderr, "          %d / %d bytes\n", p.received, p.total)
		p.next = p.received + p.total/10
	}
	return len(data), nil
}
