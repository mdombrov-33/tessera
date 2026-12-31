package installation

import (
	"bytes"
	"context"
	"crypto/x509"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"syscall"
	"time"
)

type Check struct {
	Name   string `json:"name"`
	Result string `json:"result"`
	Detail string `json:"detail"`
}

type Status struct {
	Installation   string `json:"installation"`
	ComposeProject string `json:"compose_project,omitempty"`
	Workspace      string `json:"workspace,omitempty"`
	WorkbenchURL   string `json:"workbench_url,omitempty"`
	State          string `json:"state"`
	Application    string `json:"application"`
	Database       string `json:"database"`
	Proxy          string `json:"proxy"`
	Migration      string `json:"migration"`
	Detail         string `json:"detail"`
}

type Inspection struct {
	Status Status
	Checks []Check
}

// Inspect reads the scaffold and container state. It never starts services,
// changes host trust, or returns Docker's potentially credential-bearing output.
func Inspect(ctx context.Context, directory string, diagnostics bool) Inspection {
	report := Inspection{Status: Status{
		Installation: directory, State: "unknown", Application: "unknown",
		Database: "unknown", Proxy: "unknown", Migration: "unknown",
	}}
	add := func(name, result, detail string) {
		report.Checks = append(report.Checks, Check{name, result, detail})
	}
	status := &report.Status
	saved, err := readManifest(directory)
	switch {
	case errors.Is(err, os.ErrNotExist):
		status.State = "missing"
		status.Detail = "No installation here. Run tessera init or select an existing directory with --installation-dir."
		add("installation", "fail", status.Detail)
	case err != nil:
		status.State = "invalid"
		status.Detail = "Setup files are missing or invalid. Review the installation directory before retrying setup."
		add("installation", "fail", err.Error())
	default:
		status.Workspace = saved.Workspace
		if saved.Native {
			status.WorkbenchURL = WorkbenchURL(saved.Port)
			status.Proxy = "direct"
			status.Database = "private socket"
			status.Migration = "checked at startup"
			if checkWorkbench(ctx, directory, saved.Port) {
				status.State, status.Application = "ready", "ready"
				status.Detail = "The personal workbench responded over pinned HTTPS."
				add("workbench", "pass", status.Detail)
			} else {
				status.State = "stopped"
				status.Detail = "The personal workbench did not respond. Run tessera up."
				add("workbench", "fail", status.Detail)
			}
			return report
		}
		status.ComposeProject = ProjectName(directory)
		status.WorkbenchURL = WorkbenchURL(saved.Port)
		add("installation", "pass", "Setup files found.")
	}

	if err != nil && !diagnostics {
		return report
	}
	if _, err := exec.LookPath("docker"); err != nil {
		status.recordUnknown("Docker CLI is missing. Install Docker with Compose.")
		add("docker_cli", "fail", "Install Docker with the Compose plugin.")
		add("docker_daemon", "unknown", "The Docker CLI is unavailable.")
		add("compose", "unknown", "The Docker CLI is unavailable.")
		return report
	}
	add("docker_cli", "pass", "Docker CLI found.")
	composeAvailable := dockerProbe(ctx, "compose", "version")
	if composeAvailable {
		add("compose", "pass", "Docker Compose is available.")
	} else {
		add("compose", "fail", "Docker Compose did not respond. Check that its plugin is installed.")
		status.recordUnknown("Docker Compose did not respond.")
	}
	daemonAvailable := dockerProbe(ctx, "info", "--format", "{{.ServerVersion}}")
	if daemonAvailable {
		add("docker_daemon", "pass", "Docker daemon responded.")
	} else {
		add("docker_daemon", "fail", "Docker daemon did not respond. Start Docker and check your active Docker context and permissions.")
		status.recordUnknown("Docker daemon did not respond. Start Docker and retry.")
	}
	if diagnostics && daemonAvailable {
		image := "tessera:local"
		if saved.Image != "" {
			image = saved.Image
		}
		if dockerProbe(ctx, "image", "inspect", image) {
			add("application_image", "pass", "The installation's application image is available.")
		} else if saved.Runtime != "" || registryImagePattern.MatchString(image) {
			add("application_image", "fail", "The installation's application image is not cached. Run tessera up to download it again.")
		} else {
			add("application_image", "fail", "The installation's application image is unavailable. Restore the original image, or build tessera:local for a new installation.")
		}
	}
	if err != nil || !composeAvailable || !daemonAvailable {
		return report
	}

	run := composeRunner(directory, saved.Port)
	if info, fileErr := os.Stat(filepath.Join(directory, "Caddyfile")); fileErr != nil || !info.Mode().IsRegular() {
		status.State = "invalid"
		status.Detail = "Caddyfile is missing or invalid. Review the installation directory before retrying setup."
		add("configuration", "fail", status.Detail)
		return report
	}
	if err := runInspection(ctx, run, nil, "--profile", "*", "config", "--quiet"); err != nil {
		status.State = "invalid"
		status.Detail = "Compose could not validate the installation. Review compose.yaml, Caddyfile and .env."
		add("configuration", "fail", status.Detail)
		return report
	}
	add("configuration", "pass", "Compose validated the installation configuration.")
	var output bytes.Buffer
	if err := runInspection(ctx, run, &output, "--profile", "local-authenticated", "ps", "--all", "--format", "json"); err != nil {
		status.Detail = "Compose could not inspect the installation. Check the Docker context and daemon."
		add("services", "unknown", status.Detail)
		return report
	}
	services, err := decodeServices(&output)
	if err != nil {
		status.Detail = "Compose returned service information Tessera could not read."
		add("services", "unknown", status.Detail)
		return report
	}

	observeServices(status, services)
	proxyVerified := false
	if status.Proxy == "running" {
		proxyVerified = checkWorkbench(ctx, directory, saved.Port)
	}
	if status.State == "unknown" && status.Detail == "" && status.Proxy == "running" && status.Application == "running" {
		switch {
		case proxyVerified && status.Database == "ready":
			status.State, status.Application = "ready", "ready"
			status.Detail = "The workbench responded over verified local HTTPS and PostgreSQL is healthy."
		case status.Database != "ready":
			status.recordUnknown("PostgreSQL readiness could not be verified.")
		default:
			status.Detail = "The containers are running, but the pinned HTTPS readiness check did not pass. Run tessera doctor."
		}
	}
	switch status.State {
	case "failed":
		add("services", "fail", status.Detail)
	case "unknown":
		add("services", "unknown", status.Detail)
	default:
		add("services", "pass", status.Detail)
	}
	if diagnostics {
		port := checkPort(ctx, saved.Port, status.Proxy, proxyVerified)
		add("https_port", port.Result, port.Detail)
	}
	return report
}

func (s *Status) recordUnknown(detail string) {
	if s.State == "unknown" && s.Detail == "" {
		s.Detail = detail
	}
}

func dockerProbe(ctx context.Context, args ...string) bool {
	ctx, cancel := context.WithTimeout(ctx, 5*time.Second)
	defer cancel()
	return exec.CommandContext(ctx, "docker", args...).Run() == nil
}

func runInspection(ctx context.Context, run runCompose, output io.Writer, args ...string) error {
	ctx, cancel := context.WithTimeout(ctx, 5*time.Second)
	defer cancel()
	return run(ctx, nil, output, args...)
}

type containerState struct {
	Service  string
	State    string
	Health   string
	ExitCode int
}

func decodeServices(output *bytes.Buffer) ([]containerState, error) {
	// Compose versions emit either a JSON array or a sequence of objects.
	if bytes.HasPrefix(bytes.TrimSpace(output.Bytes()), []byte("[")) {
		var services []containerState
		err := json.Unmarshal(output.Bytes(), &services)
		return services, err
	}
	var services []containerState
	decoder := json.NewDecoder(output)
	for {
		var container containerState
		err := decoder.Decode(&container)
		if errors.Is(err, io.EOF) {
			return services, nil
		}
		if err != nil {
			return nil, err
		}
		services = append(services, container)
	}
}

func serviceState(services []containerState, name string) string {
	result := "stopped"
	found := false
	for _, container := range services {
		if container.Service != name {
			continue
		}
		if found {
			return "unknown"
		}
		found = true
		switch container.State {
		case "running":
			switch container.Health {
			case "healthy":
				result = "ready"
			case "starting":
				result = "starting"
			case "unhealthy":
				result = "failed"
			default:
				result = "running"
			}
		case "created", "restarting":
			result = "starting"
		case "exited":
			if container.ExitCode != 0 {
				result = "failed"
			}
		case "paused":
			result = "stopped"
		case "dead":
			result = "failed"
		default:
			result = "unknown"
		}
	}
	return result
}

func observeServices(status *Status, services []containerState) {
	status.Application = serviceState(services, "local-authenticated")
	status.Database = serviceState(services, "postgres")
	status.Proxy = serviceState(services, "proxy")
	// Migrations run with --rm. A missing container provides no exit evidence.
	for _, container := range services {
		if container.Service == "migrate" && container.State == "exited" {
			if container.ExitCode != 0 {
				status.Migration = "failed"
				break
			}
			status.Migration = "complete"
		}
	}
	status.State = "unknown"
	status.Detail = ""
	switch {
	case status.Application == "failed" || status.Database == "failed" || status.Proxy == "failed" || status.Migration == "failed":
		status.State = "failed"
		status.Detail = fmt.Sprintf(
			"An installation component failed. Application: %s. PostgreSQL: %s. HTTPS proxy: %s. Migration: %s. Inspect the affected Compose service.",
			status.Application, status.Database, status.Proxy, status.Migration,
		)
	case status.Application == "unknown" || status.Database == "unknown" || status.Proxy == "unknown":
		status.Detail = "Compose did not provide a recognizable state for every required service."
	case status.Application == "starting" || status.Database == "starting" || status.Proxy == "starting":
		status.State = "starting"
		status.Detail = "Services are still starting. Run tessera status again."
	case status.Application == "stopped" || status.Database == "stopped" || status.Proxy == "stopped":
		status.State = "stopped"
		status.Detail = "Some services are stopped. Run tessera up, or rerun init if setup was interrupted."
	}
}

func checkWorkbench(ctx context.Context, directory string, port int) bool {
	data, err := os.ReadFile(filepath.Join(directory, localCAFile))
	if err != nil {
		return false
	}
	root, err := installationCertificate(directory, data)
	if err != nil {
		return false
	}
	return checkPinnedWorkbench(ctx, port, root)
}

func checkPinnedWorkbench(ctx context.Context, port int, root *x509.Certificate) bool {
	roots := x509.NewCertPool()
	roots.AddCert(root)
	var leaf *x509.Certificate
	if !root.IsCA {
		leaf = root
	}
	probe, closeProbe := httpsProbe(port, roots, leaf)
	defer closeProbe()
	return probe(ctx)
}

func checkPort(ctx context.Context, port int, proxy string, verified bool) Check {
	if verified {
		return Check{"https_port", "pass", fmt.Sprintf("Port %d is serving this installation.", port)}
	}
	if proxy == "running" || proxy == "ready" || proxy == "starting" || proxy == "unknown" {
		return Check{"https_port", "unknown", fmt.Sprintf("Could not verify this installation's listener on port %d. Check the HTTPS proxy and saved local CA.", port)}
	}
	address := net.JoinHostPort("127.0.0.1", strconv.Itoa(port))
	var config net.ListenConfig
	listener, err := config.Listen(ctx, "tcp4", address)
	if errors.Is(err, syscall.EADDRINUSE) {
		return Check{"https_port", "fail", fmt.Sprintf("Port %d is occupied. Stop the process using it before retrying setup.", port)}
	}
	if err != nil {
		return Check{"https_port", "unknown", fmt.Sprintf("Could not check port %d. Check local network permissions.", port)}
	}
	listener.Close()
	return Check{"https_port", "pass", fmt.Sprintf("Port %d was available at the time of the check.", port)}
}
