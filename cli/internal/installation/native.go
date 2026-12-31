package installation

import (
	"context"
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/sha256"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/hex"
	"encoding/json"
	"encoding/pem"
	"errors"
	"fmt"
	"math/big"
	"net"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strconv"
	"strings"
	"time"
)

// A development build can point at an independently built runtime. Never
// resolve executables from a project or from its installation manifest.
var nativeBundle string

func NativeBuild() bool {
	return len(embeddedRuntime) != 0 || filepath.IsAbs(nativeBundle) && releaseBuild != "true"
}

func AvailablePort(preferred int) (int, error) {
	for _, port := range []int{preferred, 0} {
		listener, err := net.Listen("tcp4", fmt.Sprintf("127.0.0.1:%d", port))
		if err == nil {
			defer listener.Close()
			return listener.Addr().(*net.TCPAddr).Port, nil
		}
	}
	return 0, errors.New("no local HTTPS port available")
}

func createNative(path, workspace string, port int) (string, error) {
	stage, err := os.MkdirTemp(filepath.Dir(path), ".tessera-")
	if err != nil {
		return "", err
	}
	defer os.RemoveAll(stage)
	if err := protectDirectory(stage); err != nil {
		return "", err
	}
	key, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		return "", err
	}
	now := time.Now()
	leaf := &x509.Certificate{
		SerialNumber: new(big.Int).SetBytes(key.X.Bytes()[:16]),
		Subject:      pkix.Name{CommonName: "localhost", Organization: []string{"Tessera"}},
		DNSNames:     []string{"localhost"},
		NotBefore:    now.Add(-time.Minute), NotAfter: now.AddDate(1, 0, 0),
		BasicConstraintsValid: true, KeyUsage: x509.KeyUsageDigitalSignature,
		ExtKeyUsage: []x509.ExtKeyUsage{x509.ExtKeyUsageServerAuth},
	}
	certificate, err := x509.CreateCertificate(rand.Reader, leaf, leaf, &key.PublicKey, key)
	if err != nil {
		return "", err
	}
	encoded, err := x509.MarshalPKCS8PrivateKey(key)
	if err != nil {
		return "", err
	}
	saved, err := json.Marshal(manifest{Version: 1, Workspace: workspace, Port: port, Native: true, Bundle: bundleDigest()})
	if err != nil {
		return "", err
	}
	for name, data := range map[string][]byte{
		"server.key":        pem.EncodeToMemory(&pem.Block{Type: "PRIVATE KEY", Bytes: encoded}),
		localCAFile:         pem.EncodeToMemory(&pem.Block{Type: "CERTIFICATE", Bytes: certificate}),
		"installation.json": saved,
	} {
		if err := os.WriteFile(filepath.Join(stage, name), data, 0600); err != nil {
			return "", err
		}
	}
	if _, err := os.Lstat(path); !errors.Is(err, os.ErrNotExist) {
		return "", errors.New("installation already exists")
	}
	if err := os.Rename(stage, path); err != nil {
		return "", err
	}
	return path, nil
}

func Standalone(directory string) bool {
	saved, err := readManifest(directory)
	return err == nil && saved.Native
}

// Grant issues a short-lived local login. Only the digest is persisted.
func Grant(directory string) (string, error) {
	return grant(directory, "")
}

// GrantExplore binds browser confirmation to a single login and destination.
// Only the browser's authenticated Explore request can produce the receipt.
func GrantExplore(directory, project, environment string) (string, func(context.Context) bool, error) {
	scope := project + "/" + environment
	token, err := grant(directory, scope)
	if err != nil {
		return "", nil, err
	}
	digest := fmt.Sprintf("%x", sha256.Sum256([]byte(token)))
	path := filepath.Join(directory, "grants", digest)
	ack := path + ".confirmed"
	wait := func(ctx context.Context) bool {
		defer os.Remove(path)
		defer os.Remove(ack)
		ctx, cancel := context.WithTimeout(ctx, 12*time.Second)
		defer cancel()
		ticker := time.NewTicker(100 * time.Millisecond)
		defer ticker.Stop()
		for {
			data, err := os.ReadFile(ack)
			if err == nil {
				return string(data) == digest+"/"+scope
			}
			if !errors.Is(err, os.ErrNotExist) {
				return false
			}
			select {
			case <-ctx.Done():
				return false
			case <-ticker.C:
			}
		}
	}
	return token, wait, nil
}

func grant(directory, scope string) (string, error) {
	if !Standalone(directory) {
		return "", errors.New("local sign-in requires a standalone installation")
	}
	path := filepath.Join(directory, "grants")
	if err := os.MkdirAll(path, 0700); err != nil {
		return "", err
	}
	info, err := os.Lstat(path)
	if err != nil || !info.IsDir() || !Private(path, info) {
		return "", errors.New("unsafe local sign-in storage")
	}
	entries, err := os.ReadDir(path)
	if err != nil {
		return "", err
	}
	for _, entry := range entries {
		if file, err := entry.Info(); err == nil && file.Mode().IsRegular() && time.Since(file.ModTime()) > 90*time.Second {
			_ = os.Remove(filepath.Join(path, entry.Name()))
		}
	}
	secret := make([]byte, 32)
	if _, err := rand.Read(secret); err != nil {
		return "", err
	}
	token := hex.EncodeToString(secret)
	digest := sha256.Sum256([]byte(token))
	grant, err := os.OpenFile(filepath.Join(path, hex.EncodeToString(digest[:])), os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	if err != nil {
		return "", err
	}
	_, err = grant.WriteString(scope)
	if err := errors.Join(err, grant.Close()); err != nil {
		_ = os.Remove(grant.Name())
		return "", err
	}
	return token, nil
}

func startNative(ctx context.Context, directory string, saved manifest, password string) error {
	if !NativeBuild() {
		return errors.New("this installation requires its matching standalone runtime")
	}
	if saved.Bundle != bundleDigest() {
		return errors.New("restore the matching Tessera executable before starting this installation. For an alpha.2 installation, use the launcher with tessera --runtime v0.1.0-alpha.2 up and the same installation directory")
	}
	if checkWorkbench(ctx, directory, saved.Port) {
		return nil
	}
	if runtime.GOOS != "windows" && len(filepath.Join(directory, "socket")) > 80 {
		return errors.New("installation path is too long for the private database socket")
	}
	bundle, err := runtimeDirectory(directory, saved)
	if err != nil {
		return err
	}
	python := filepath.Join(bundle, "python/bin/python3.14")
	if runtime.GOOS == "windows" {
		python = filepath.Join(bundle, "python", "python.exe")
	}
	cmd := exec.Command(python, "-I", "-B",
		filepath.Join(bundle, "serve_personal.py"), strconv.Itoa(saved.Port))
	detach(cmd)
	cmd.Dir = directory
	cmd.Env = []string{"PATH=/usr/bin:/bin", "HOME=" + directory}
	if runtime.GOOS == "windows" {
		system := os.Getenv("SystemRoot")
		cmd.Env = []string{"SystemRoot=" + system, "PATH=" + filepath.Join(system, "System32"), "USERPROFILE=" + directory, "TEMP=" + directory, "TMP=" + directory}
	}
	cmd.Stdin = strings.NewReader(password + "\n")
	log, err := os.OpenFile(filepath.Join(directory, "runtime.log"), os.O_CREATE|os.O_APPEND|os.O_WRONLY, 0600)
	if err != nil {
		return err
	}
	defer log.Close()
	cmd.Stdout, cmd.Stderr = log, log
	if err := cmd.Start(); err != nil {
		return err
	}
	done := make(chan error, 1)
	go func() { done <- cmd.Wait() }()
	deadline, cancel := context.WithTimeout(ctx, 45*time.Second)
	defer cancel()
	for {
		select {
		case <-done:
			return errors.New("personal runtime stopped during startup; check tessera doctor")
		case <-deadline.Done():
			if runtime.GOOS == "windows" {
				_ = os.WriteFile(filepath.Join(directory, "stop.request"), nil, 0600)
			} else {
				_ = cmd.Process.Signal(os.Interrupt)
			}
			return fmt.Errorf("personal runtime did not become ready: %w", deadline.Err())
		case <-time.After(200 * time.Millisecond):
			if checkWorkbench(deadline, directory, saved.Port) {
				return nil
			}
		}
	}
}
