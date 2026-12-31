package installation

import (
	"bytes"
	"context"
	"crypto/sha256"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
)

// VerifyBrowserEndpoint checks the live service against the saved certificate.
func VerifyBrowserEndpoint(ctx context.Context, directory string, port int) bool {
	return checkWorkbench(ctx, directory, port)
}

// BrowserTrust returns the certificate and a description of the current user's
// trust store. The caller must obtain consent before calling the returned function.
func BrowserTrust(directory string, port int) (string, string, func(context.Context) error, error) {
	path := filepath.Join(directory, localCAFile)
	data, err := os.ReadFile(path)
	if err != nil {
		return "", "", nil, err
	}
	root, err := installationCertificate(directory, data)
	if err != nil {
		return "", "", nil, err
	}
	digest := sha256.Sum256(root.Raw)
	var store string
	var install func(context.Context, string) error
	switch runtime.GOOS {
	case "darwin":
		store = "your macOS user keychain"
		install = func(ctx context.Context, path string) error {
			if !root.IsCA {
				return installMacTrust(ctx, root, path, port, macSecurity)
			}
			keychain, err := defaultKeychain(ctx, macSecurity)
			if err != nil {
				return err
			}
			args := []string{"add-trusted-cert", "-r", "trustRoot", "-p", "ssl"}
			if err := runTrustTool(ctx, security, append(args, "-k", keychain, path)...); err != nil {
				return err
			}
			url := fmt.Sprintf("https://localhost:%d", port)
			if err := runTrustTool(ctx, security, "verify-cert", url); err != nil {
				return fmt.Errorf("macOS could not verify the live Tessera certificate: %w", err)
			}
			return nil
		}
	case "windows":
		store = "your Windows user certificate store"
		install = func(ctx context.Context, path string) error {
			storeName := "TrustedPeople"
			if root.IsCA {
				storeName = "Root"
			}
			return runTrustTool(ctx, filepath.Join(os.Getenv("SystemRoot"), "System32", "certutil.exe"), "-user", "-addstore", storeName, path)
		}
	case "linux":
		store = "your Chromium certificate store"
		install = func(ctx context.Context, path string) error {
			trust := "P,,"
			if root.IsCA {
				trust = "C,,"
			}
			return installNSS(ctx, path, fmt.Sprintf("Tessera Local HTTPS %x", digest[:8]), trust)
		}
	default:
		return "", "", nil, errors.New("automatic browser trust is unavailable on this platform")
	}
	return path, store, func(ctx context.Context) error {
		current, err := os.ReadFile(path)
		if err != nil || !bytes.Equal(current, data) {
			return errors.New("the local certificate changed since review")
		}
		if !checkPinnedWorkbench(ctx, port, root) {
			return errors.New("could not verify the pinned local service")
		}
		// Never pass a replaceable certificate path to the trust tool after consent.
		file, err := os.CreateTemp(directory, "trust-*.crt")
		if err != nil {
			return err
		}
		defer os.Remove(file.Name())
		_, err = file.Write(data)
		if err := errors.Join(err, file.Close()); err != nil {
			return err
		}
		if err := install(ctx, file.Name()); err != nil {
			return err
		}
		if !checkPinnedWorkbench(ctx, port, root) {
			return errors.New("could not verify the live HTTPS service after updating trust")
		}
		current, err = os.ReadFile(path)
		if err != nil || !bytes.Equal(current, data) {
			return errors.New("the local certificate changed during trust setup")
		}
		return nil
	}, nil
}

// BrowserTrusted checks the actual user trust policy, including expiration.
func BrowserTrusted(ctx context.Context, directory string) bool {
	if runtime.GOOS != "darwin" || !Standalone(directory) {
		return false
	}
	path := filepath.Join(directory, localCAFile)
	data, err := os.ReadFile(path)
	if err != nil {
		return false
	}
	leaf, err := installationCertificate(directory, data)
	if err != nil || leaf.IsCA {
		return false
	}
	trusted, err := macBrowserTrust(ctx, leaf, macSecurity)
	if err != nil || !trusted {
		return false
	}
	return exec.CommandContext(ctx, security, "verify-cert", "-c", path, "-p", "ssl", "-n", "localhost", "-L").Run() == nil
}

func installNSS(ctx context.Context, path, nickname, trust string) error {
	tool, err := exec.LookPath("certutil")
	if err != nil {
		return errors.New("NSS certutil is required for Chromium trust (libnss3-tools on Debian and Ubuntu, nss-tools on Fedora)")
	}
	home, err := os.UserHomeDir()
	if err != nil {
		return err
	}
	directory := filepath.Join(home, ".pki", "nssdb")
	if _, err := os.Stat(filepath.Join(directory, "cert9.db")); errors.Is(err, os.ErrNotExist) {
		directory = filepath.Join(home, ".local", "share", "pki", "nssdb")
	} else if err != nil {
		return err
	}
	db := "sql:" + directory
	if _, err := os.Stat(filepath.Join(directory, "cert9.db")); errors.Is(err, os.ErrNotExist) {
		if err := os.MkdirAll(directory, 0o700); err != nil {
			return err
		}
		if err := runTrustTool(ctx, tool, "-N", "-d", db, "--empty-password"); err != nil {
			return err
		}
	} else if err != nil {
		return err
	}
	return runTrustTool(ctx, tool, "-A", "-d", db, "-n", nickname, "-t", trust, "-a", "-i", path)
}

func runTrustTool(ctx context.Context, tool string, args ...string) error {
	cmd := exec.CommandContext(ctx, tool, args...)
	if output, err := cmd.CombinedOutput(); err != nil {
		return fmt.Errorf("update user certificate trust: %w (%s)", err, output)
	}
	return nil
}
