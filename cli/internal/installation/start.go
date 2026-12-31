package installation

import (
	"bytes"
	"context"
	"crypto/sha256"
	"crypto/tls"
	"crypto/x509"
	"encoding/pem"
	"errors"
	"fmt"
	"io"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
	"time"
	"unicode/utf8"
)

// ProjectName isolates an installation's Compose resources from other projects.
func ProjectName(directory string) string {
	digest := sha256.Sum256([]byte(directory))
	return fmt.Sprintf("tessera-%x", digest[:8])
}

func ValidateCredentials(username, password string) error {
	if strings.TrimSpace(username) == "" || utf8.RuneCountInString(username) > 255 || strings.ContainsAny(username, "\r\n") || utf8.RuneCountInString(password) < 12 || utf8.RuneCountInString(password) > 1024 || strings.ContainsAny(password, "\r\n") {
		return errors.New("owner credentials are invalid: use an account name and a password of 12 to 1024 characters without line breaks")
	}
	return nil
}

var imageIDPattern = regexp.MustCompile(`^sha256:[0-9a-f]{64}$`)
var registryImagePattern = regexp.MustCompile(`^[a-z0-9][a-z0-9._:/-]*@sha256:[0-9a-f]{64}$`)

// Release builds embed a pinned registry image or a verified GitHub runtime archive.
var releaseImage string
var releaseBuild string
var releaseRuntime string

func validImage(image string) bool {
	return imageIDPattern.MatchString(image) || registryImagePattern.MatchString(image)
}

// CheckPrerequisites resolves the exact local image for new installations.
// Existing installations retain their recorded image across retries and restarts.
func CheckPrerequisites(ctx context.Context, directory string) (string, error) {
	return checkPrerequisites(ctx, directory, NativeBuild())
}

func CheckComposePrerequisites(ctx context.Context, directory string) (string, error) {
	return checkPrerequisites(ctx, directory, false)
}

func checkPrerequisites(ctx context.Context, directory string, native bool) (string, error) {
	if native && directory == "" {
		return "native", nil
	}
	if directory != "" {
		saved, err := readManifest(directory)
		if err != nil {
			return "", err
		}
		if saved.Native {
			if !native {
				return "", errors.New("select a Compose installation")
			}
			return "native", nil
		}
	}
	for _, check := range []struct {
		name string
		args []string
	}{
		{"Docker Compose is unavailable; install Docker with the Compose plugin", []string{"compose", "version"}},
		{"Docker is not responding; start Docker and retry", []string{"info", "--format", "{{.ServerVersion}}"}},
	} {
		if err := exec.CommandContext(ctx, "docker", check.args...).Run(); err != nil {
			return "", fmt.Errorf("%s: %w", check.name, err)
		}
	}
	image := "tessera:local"
	var archive string
	var alternatives []string
	if directory != "" {
		saved, err := readManifest(directory)
		if err != nil {
			return "", err
		}
		if saved.Image != "" {
			image = saved.Image
			archive = saved.Runtime
		}
	} else if releaseRuntime != "" {
		archive = releaseRuntime
		var err error
		alternatives, err = runtimeImages(archive)
		if err != nil {
			return "", err
		}
		image = alternatives[0]
	} else if releaseImage != "" {
		if !registryImagePattern.MatchString(releaseImage) {
			return "", errors.New("this CLI was built with an invalid release image reference")
		}
		image = releaseImage
	} else if releaseBuild == "true" {
		return "", errors.New("this CLI was built without a release image reference")
	}
	inspect := func() ([]byte, error) {
		output, err := exec.CommandContext(ctx, "docker", "image", "inspect", image, "--format", "{{.Id}}").Output()
		if err != nil && len(alternatives) == 2 {
			output, err = exec.CommandContext(ctx, "docker", "image", "inspect", alternatives[1], "--format", "{{.Id}}").Output()
			if err == nil {
				image = alternatives[1]
			}
		}
		return output, err
	}
	output, err := inspect()
	if err != nil && archive != "" {
		fmt.Fprintln(os.Stderr, "Downloading the matching Tessera runtime from GitHub…")
		if err := loadRuntime(ctx, archive); err != nil {
			return "", err
		}
		output, err = inspect()
	}
	if err != nil && registryImagePattern.MatchString(image) {
		if err := exec.CommandContext(ctx, "docker", "pull", image).Run(); err != nil {
			return "", errors.New("could not download the installation's application image; check Docker and network access, then retry")
		}
		output, err = exec.CommandContext(ctx, "docker", "image", "inspect", image, "--format", "{{.Id}}").Output()
	}
	if err != nil {
		return "", errors.New("the installation's application image is unavailable; restore the original image or build tessera:local for a new installation")
	}
	id := strings.TrimSpace(string(output))
	if !imageIDPattern.MatchString(id) || (strings.HasPrefix(image, "sha256:") && id != image) {
		return "", errors.New("Docker returned an invalid application image identifier")
	}
	if registryImagePattern.MatchString(image) {
		return image, nil
	}
	return id, nil
}

func Start(ctx context.Context, directory, username, password string, port int) error {
	return StartWithRecovery(ctx, directory, username, password, port, false)
}

func StartWithRecovery(ctx context.Context, directory, username, password string, port int, resetOwner bool) error {
	if err := ValidateCredentials(username, password); err != nil {
		return err
	}
	if port < 1 || port > 65535 {
		return errors.New("invalid local HTTPS port")
	}
	path, err := filepath.Abs(directory)
	if err != nil {
		return fmt.Errorf("resolve installation directory: %w", err)
	}
	if NativeBuild() {
		saved, err := readManifest(path)
		if err != nil {
			return err
		}
		if saved.Native {
			if resetOwner || port != saved.Port {
				return errors.New("standalone installation does not support this operation")
			}
			return startNative(ctx, path, saved, password)
		}
	}
	if err := upgradePreviewCompose(path); err != nil {
		return err
	}
	dockerCompose := composeRunner(path, port)
	if err := startDatabase(ctx, dockerCompose); err != nil {
		return err
	}
	compose := func(input io.Reader, args ...string) error { return dockerCompose(ctx, input, nil, args...) }
	credentials := strings.NewReader(username + "\n" + password + "\n" + password + "\n")
	if resetOwner {
		if err := compose(nil, "--profile", "local-authenticated", "stop", "local-authenticated"); err != nil {
			return fmt.Errorf("pause workbench for password recovery: %w", err)
		}
		err := compose(credentials, "run", "--rm", "--no-deps", "-T", "bootstrap-owner",
			"python", "-m", "tessera_backend.domains.identity.bootstrap", "--reset-password")
		if err != nil {
			restartErr := compose(nil, "--profile", "local-authenticated", "up", "-d", "proxy")
			return errors.Join(fmt.Errorf("could not reset the existing owner password: %w", err), restartErr)
		}
	} else if err := compose(credentials, "run", "--rm", "--no-deps", "-T", "bootstrap-owner"); err != nil {
		// A previous run may have initialized the owner before being interrupted.
		// Reuse it only when these credentials authenticate the original owner.
		verify := `import os,sys
from sqlalchemy import create_engine
from tessera_backend.domains.identity.service import IdentityService
from tessera_backend.domains.identity.sessions import SessionService
name=sys.stdin.readline().rstrip("\n")
password=sys.stdin.readline().rstrip("\n")
engine=create_engine(os.environ["TESSERA_DATABASE_URL"].replace("postgresql://", "postgresql+psycopg://", 1))
service=IdentityService(engine)
actor=SessionService(engine).authenticate(name, password)
sys.exit(0 if actor and actor == service.personal_owner().actor_id else 1)`
		if verifyErr := compose(strings.NewReader(username+"\n"+password+"\n"), "run", "--rm", "--no-deps", "-T", "--entrypoint", "python", "bootstrap-owner", "-c", verify); verifyErr != nil {
			return fmt.Errorf("owner setup failed or the existing password is incorrect; to replace a forgotten password, rerun init with --reset-owner-password: %w", err)
		}
	}
	cert, err := startWorkbench(ctx, dockerCompose)
	if err != nil {
		return err
	}
	if err := verifyWorkbench(ctx, cert, port); err != nil {
		return err
	}
	return pinLocalCA(path, cert)
}

type runCompose func(context.Context, io.Reader, io.Writer, ...string) error

func startDatabase(ctx context.Context, compose runCompose) error {
	if err := compose(ctx, nil, nil, "up", "-d", "--wait", "postgres"); err != nil {
		return fmt.Errorf("database startup: %w", err)
	}
	if err := compose(ctx, nil, nil, "run", "--rm", "--no-deps", "-T", "migrate"); err != nil {
		return fmt.Errorf("database migration: %w", err)
	}
	return nil
}

func startWorkbench(ctx context.Context, compose runCompose) ([]byte, error) {
	if err := compose(ctx, nil, nil, "--profile", "local-authenticated", "up", "-d", "proxy"); err != nil {
		return nil, fmt.Errorf("application and HTTPS proxy startup: %w", err)
	}
	var cert bytes.Buffer
	certCtx, cancel := context.WithTimeout(ctx, 15*time.Second)
	defer cancel()
	for {
		cert.Reset()
		if err := compose(certCtx, nil, &cert, "exec", "-T", "proxy", "cat", "/data/caddy/pki/authorities/local/root.crt"); err == nil {
			break
		}
		select {
		case <-certCtx.Done():
			return nil, fmt.Errorf("the HTTPS proxy did not provide its public certificate: %w", certCtx.Err())
		case <-time.After(time.Second):
		}
	}
	return cert.Bytes(), nil
}

func verifyWorkbench(ctx context.Context, certificate []byte, port int) error {
	root, err := parseLocalCA(certificate)
	if err != nil {
		return err
	}
	roots := x509.NewCertPool()
	roots.AddCert(root)
	return waitForHTTPS(ctx, port, roots)
}

// composeRunner keeps startup and inspection on the same Compose project and
// configuration, regardless of the caller's working directory or shell settings.
func composeRunner(path string, port int) runCompose {
	// Compose loads credentials from this installation's .env. Never allow
	// unrelated inherited Tessera variables to override the generated settings.
	env := make([]string, 0, len(os.Environ())+1)
	for _, item := range os.Environ() {
		if !strings.HasPrefix(item, "TESSERA_") && !strings.HasPrefix(item, "COMPOSE_") {
			env = append(env, item)
		}
	}
	env = append(env, "TESSERA_HTTPS_PORT="+strconv.Itoa(port))
	return func(ctx context.Context, input io.Reader, output io.Writer, args ...string) error {
		prefix := []string{
			"compose", "-p", ProjectName(path),
			"--env-file", filepath.Join(path, ".env"),
			"-f", filepath.Join(path, "compose.yaml"),
		}
		command := exec.CommandContext(ctx, "docker", append(prefix, args...)...)
		command.Env = env
		command.Stdin = input
		command.Stdout = output
		// Docker output may contain configuration or credentials: do not return it.
		if err := command.Run(); err != nil {
			return fmt.Errorf("docker compose failed: %w", err)
		}
		return nil
	}
}

func WorkbenchURL(port int) string {
	return "https://localhost:" + strconv.Itoa(port)
}

// Client trusts only the installation's saved root and never follows redirects.
func Client(directory string) (*http.Client, error) {
	certificate, err := os.ReadFile(filepath.Join(directory, localCAFile))
	if err != nil {
		return nil, errors.New("missing saved local CA")
	}
	root, err := installationCertificate(directory, certificate)
	if err != nil {
		return nil, err
	}
	roots := x509.NewCertPool()
	roots.AddCert(root)
	return &http.Client{
		Transport:     &http.Transport{TLSClientConfig: &tls.Config{RootCAs: roots, MinVersion: tls.VersionTLS12}},
		Timeout:       10 * time.Second,
		CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse },
	}, nil
}

func httpsProbe(port int, roots *x509.CertPool, leaf *x509.Certificate) (func(context.Context) bool, func()) {
	client := &http.Client{
		Transport:     &http.Transport{TLSClientConfig: &tls.Config{RootCAs: roots, MinVersion: tls.VersionTLS12}},
		Timeout:       2 * time.Second,
		CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse },
	}
	return func(ctx context.Context) bool {
		request, err := http.NewRequestWithContext(ctx, http.MethodGet, WorkbenchURL(port)+"/health/live", nil)
		if err != nil {
			return false
		}
		response, err := client.Do(request)
		if err != nil {
			return false
		}
		response.Body.Close()
		if leaf != nil && (len(response.TLS.PeerCertificates) != 1 || !leaf.Equal(response.TLS.PeerCertificates[0])) {
			return false
		}
		return response.StatusCode == http.StatusOK
	}, client.CloseIdleConnections
}

func waitForHTTPS(ctx context.Context, port int, roots *x509.CertPool) error {
	probe, closeProbe := httpsProbe(port, roots, nil)
	defer closeProbe()
	for {
		if probe(ctx) {
			return nil
		}
		select {
		case <-ctx.Done():
			return fmt.Errorf("application readiness could not be established: %w", ctx.Err())
		case <-time.After(time.Second):
		}
	}
}

const localCAFile = "local-ca.crt"

func installationCertificate(directory string, data []byte) (*x509.Certificate, error) {
	saved, err := readManifest(directory)
	if err != nil {
		return nil, err
	}
	if !saved.Native {
		return parseLocalCA(data)
	}
	block, rest := pem.Decode(data)
	if block == nil || block.Type != "CERTIFICATE" || len(bytes.TrimSpace(rest)) != 0 {
		return nil, errors.New("invalid local certificate")
	}
	leaf, err := x509.ParseCertificate(block.Bytes)
	if err != nil || leaf.IsCA || !leaf.BasicConstraintsValid || !bytes.Equal(leaf.RawSubject, leaf.RawIssuer) ||
		len(leaf.UnhandledCriticalExtensions) != 0 || len(leaf.UnknownExtKeyUsage) != 0 ||
		len(leaf.DNSNames) != 1 || len(leaf.IPAddresses) != 0 || len(leaf.URIs) != 0 ||
		len(leaf.EmailAddresses) != 0 || leaf.DNSNames[0] != "localhost" ||
		leaf.KeyUsage != x509.KeyUsageDigitalSignature || len(leaf.ExtKeyUsage) != 1 ||
		leaf.ExtKeyUsage[0] != x509.ExtKeyUsageServerAuth ||
		leaf.CheckSignature(leaf.SignatureAlgorithm, leaf.RawTBSCertificate, leaf.Signature) != nil {
		return nil, errors.New("invalid standalone certificate")
	}
	return leaf, nil
}

func parseLocalCA(data []byte) (*x509.Certificate, error) {
	block, rest := pem.Decode(data)
	if block == nil || block.Type != "CERTIFICATE" || len(bytes.TrimSpace(rest)) != 0 {
		return nil, errors.New("the HTTPS proxy did not return a single public certificate")
	}
	root, err := x509.ParseCertificate(block.Bytes)
	if err != nil || !root.IsCA || root.CheckSignatureFrom(root) != nil {
		return nil, errors.New("the HTTPS proxy did not return a valid self-signed CA")
	}
	return root, nil
}

func pinLocalCA(directory string, current []byte) error {
	path := filepath.Join(directory, localCAFile)
	file, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
	if errors.Is(err, os.ErrExist) {
		previous, readErr := os.ReadFile(path)
		if readErr != nil {
			return fmt.Errorf("read saved local CA: %w", readErr)
		}
		if !bytes.Equal(previous, current) {
			return errors.New("the HTTPS proxy's CA changed; restore the original Caddy volume or remove the old browser trust before resetting local HTTPS")
		}
		return nil
	}
	if err != nil {
		return fmt.Errorf("store the local CA certificate: %w", err)
	}
	_, writeErr := file.Write(current)
	return errors.Join(writeErr, file.Close())
}

// Upgrade the exact pre-Caddy preview manifest without touching its database,
// owner, or user-edited Compose files. The Compose project and service names stay stable.
func upgradePreviewCompose(directory string) error {
	path := filepath.Join(directory, "compose.yaml")
	old, err := os.ReadFile(path)
	if err != nil {
		return fmt.Errorf("read installation Compose file: %w", err)
	}
	if fmt.Sprintf("%x", sha256.Sum256(old)) != "0b5211fc9682d6782a6b2a7798bb6a7b8100bbacfbd3629676e832f68fc07b32" {
		return nil
	}
	configPath := filepath.Join(directory, "Caddyfile")
	config, err := os.OpenFile(configPath, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o644)
	if errors.Is(err, os.ErrExist) {
		existing, readErr := os.ReadFile(configPath)
		if readErr != nil || !bytes.Equal(existing, caddyfile) {
			return errors.New("existing Caddyfile conflicts with the preview upgrade")
		}
	} else if err != nil {
		return err
	} else {
		_, writeErr := config.Write(caddyfile)
		if err := errors.Join(writeErr, config.Close()); err != nil {
			return err
		}
	}
	file, err := os.CreateTemp(directory, "compose-upgrade-*")
	if err != nil {
		return err
	}
	defer os.Remove(file.Name())
	_, writeErr := file.Write(compose)
	if err := errors.Join(writeErr, file.Close()); err != nil {
		return err
	}
	return os.Rename(file.Name(), path)
}
