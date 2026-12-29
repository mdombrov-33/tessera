package commands

import (
	"context"
	"crypto/rand"
	_ "embed"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"time"

	"charm.land/huh/v2"
	"github.com/mdombrov-33/tessera/cli/internal/api"
	"github.com/mdombrov-33/tessera/cli/internal/installation"
	"github.com/mdombrov-33/tessera/cli/internal/workspace"
	"github.com/spf13/cobra"
)

//go:embed trace.py
var pythonIntegration []byte

//go:embed trace.mjs
var integration []byte

//go:embed trace.d.mts
var declarations []byte

type appOptions struct {
	directory, installation string
	port                    int
	yes, capture, manual    bool
	project, environment    string
}

func promptPassword(cmd *cobra.Command, password *string) error {
	return runSetupPrompt(cmd, huh.NewInput().Title("Enter your existing owner password").EchoMode(huh.EchoModePassword).Value(password))
}

func initializeApp(cmd *cobra.Command, check func(context.Context, string) (string, error), start func(context.Context, string, string, string, int, bool) error, opts appOptions) error {
	out := cmd.OutOrStdout()
	path, err := resolveTarget(opts.directory)
	if err != nil {
		return err
	}
	directory, err := resolveTarget(opts.installation)
	if err != nil {
		return err
	}
	first, port, err := installation.Existing(directory)
	fresh := errors.Is(err, os.ErrNotExist)
	if err != nil && !fresh {
		return err
	}
	if fresh {
		port = opts.port
		if installation.NativeBuild() && !cmd.Flags().Changed("port") {
			port, err = installation.AvailablePort(port)
			if err != nil {
				return err
			}
		}
	}
	if port < 1 || port > 65535 || cmd.Flags().Changed("port") && port != opts.port {
		return errors.New("invalid port or port differs from installation")
	}
	standalone := fresh && installation.NativeBuild() || !fresh && installation.Standalone(directory)
	origin := installation.WorkbenchURL(port)
	if !fresh {
		if _, err := os.Stat(filepath.Join(directory, "local-ca.crt")); errors.Is(err, os.ErrNotExist) && first != path {
			return errors.New("finish the interrupted setup in the original workspace first")
		}
	}
	saved, err := readConnection(directory, path)
	pending := err == nil
	if !pending && !errors.Is(err, os.ErrNotExist) {
		return err
	}
	if pending && fresh {
		return errors.New("connection has no installation")
	}
	if pending {
		if opts.project != "" && opts.project != saved.Request.ProjectId.String() && opts.project != saved.Request.ProjectName ||
			opts.environment != "" && opts.environment != saved.Request.EnvironmentId.String() && opts.environment != saved.Request.EnvironmentName ||
			opts.capture && !saved.Request.CaptureContent || opts.manual && saved.Automatic {
			return errors.New("this workspace already has a different connection")
		}
	}
	if !pending {
		if fresh {
			relative, err := filepath.Rel(filepath.Dir(path), directory)
			if err != nil || relative == "." || (relative != ".." && !strings.HasPrefix(relative, ".."+string(filepath.Separator))) {
				return errors.New("keep the private installation outside the application")
			}
			if err := validateTargets(path, directory); err != nil {
				return err
			}
		} else if first != path {
			if _, err := os.Lstat(path); !errors.Is(err, os.ErrNotExist) {
				return errors.New("workspace already exists; choose an unused directory")
			}
			if rel, err := filepath.Rel(filepath.Dir(path), directory); err != nil || rel == "." || (!strings.HasPrefix(rel, ".."+string(filepath.Separator)) && rel != "..") {
				return errors.New("keep the private installation outside the application")
			}
		}
	}
	if !opts.yes {
		if _, ok := terminal(os.Stdin); !ok {
			return errors.New("use an interactive terminal or --yes with TESSERA_OWNER_PASSWORD")
		}
		if _, ok := terminal(out); !ok {
			return errors.New("interactive setup requires terminal output")
		}
	}
	plan := saved.Plan
	if !pending {
		plan, err = chooseIntegrations(cmd, filepath.Dir(path), opts)
		if err != nil {
			return err
		}
	} else if !plan.Python && !plan.TypeScript {
		plan.TypeScript, plan.Bun = true, saved.Automatic
		saved.Plan = plan
	}
	if err := checkFiles(path, pending); err != nil {
		return err
	}
	heading(out, "Connect application")
	field(out, "Workspace", path)
	field(out, "Installation", directory)
	field(out, "Workbench", origin)
	if pending {
		field(out, "Project", saved.Request.ProjectName)
		field(out, "Environment", saved.Request.EnvironmentName)
		if _, err := os.Stat(filepath.Join(path, "connection.json")); err == nil {
			if err := saved.verify(cmd.Context()); err != nil {
				if !errors.Is(err, errWorkbench) {
					return err
				}
				if _, err := installation.Up(cmd.Context(), directory); err != nil {
					return err
				}
				if err := saved.verify(cmd.Context()); err != nil {
					return err
				}
			}
			if err := writeFiles(saved); err != nil {
				return err
			}
			return finishConnection(cmd, saved, opts.yes)
		}
	}
	password := os.Getenv("TESSERA_OWNER_PASSWORD")
	if standalone {
		password = rand.Text()
	}
	if !opts.yes {
		if !standalone {
			password = ""
			prompt := "Enter your existing owner password"
			if fresh {
				prompt = "Choose an owner password (at least 12 characters)"
			}
			if err := runSetupPrompt(cmd, huh.NewInput().Title(prompt).EchoMode(huh.EchoModePassword).Value(&password)); err != nil {
				return err
			}
			if fresh {
				var confirm string
				if err := runSetupPrompt(cmd, huh.NewInput().Title("Confirm owner password").EchoMode(huh.EchoModePassword).Value(&confirm)); err != nil {
					return err
				}
				if confirm != password {
					return errors.New("passwords do not match")
				}
			}
		}
	}
	if err := installation.ValidateCredentials("owner", password); err != nil && !standalone {
		return err
	}
	ctx, cancel := context.WithTimeout(cmd.Context(), 12*time.Minute)
	defer cancel()
	var session *ownerSession
	var projects []api.AccessibleProjectResponse
	if !fresh && (first != path || pending) {
		session, err = login(ctx, directory, origin, password)
		if errors.Is(err, errWorkbench) {
			fmt.Fprintln(out, "Checking the existing installation…")
			if _, err := installation.Up(ctx, directory); err != nil {
				return err
			}
			session, err = login(ctx, directory, origin, password)
		}
		if err != nil {
			return err
		}
		defer session.logout(ctx)
		projects, err = session.projects(ctx)
		if err != nil {
			return err
		}
	}
	name := filepath.Base(filepath.Dir(path))
	if !pending && !opts.yes {
		if len(projects) > 0 && opts.project == "" {
			choices := []huh.Option[string]{huh.NewOption("Create "+name, "")}
			for _, p := range projects {
				choices = append(choices, huh.NewOption(p.Name+" · "+p.Id[:8], p.Id))
			}
			if err := runSetupPrompt(cmd, huh.NewSelect[string]().Title("Project").Options(choices...).Value(&opts.project)); err != nil {
				return err
			}
			for _, p := range projects {
				if p.Id != opts.project || opts.environment != "" {
					continue
				}
				options := []huh.Option[string]{huh.NewOption("Create an environment", "")}
				for _, e := range p.Environments {
					options = append(options, huh.NewOption(e.Name+" · "+e.Id[:8], e.Id))
				}
				if err := runSetupPrompt(cmd, huh.NewSelect[string]().Title("Environment").Options(options...).Value(&opts.environment)); err != nil {
					return err
				}
			}
		}
		if !opts.capture {
			if err := runSetupPrompt(cmd, huh.NewConfirm().Title("Include prompts and replies?").Description("Metadata records timing and outcome. Content also includes the actual messages and answers. Use approved development data.").Affirmative("Capture content").Negative("Metadata only").Value(&opts.capture)); err != nil {
				return err
			}
		}
	}
	request := saved.Request
	if !pending {
		request, err = destination(projects, opts, name)
		if err != nil {
			return err
		}
	}
	field(out, "Project", request.ProjectName)
	field(out, "Environment", request.EnvironmentName)
	mode := "Metadata only"
	if request.CaptureContent {
		mode = "Metadata and content"
	}
	field(out, "Capture", mode)
	plan.review(cmd)
	if fresh {
		field(out, "Installation", "Create local services, storage and owner account")
	}
	if !opts.manual {
		fmt.Fprintln(out, "Automatic capture supports non-streaming text calls to OpenAI, OpenRouter and Anthropic.")
	}
	if !opts.yes {
		var approve bool
		if err := runSetupPrompt(cmd, huh.NewConfirm().Title("Connect this application?").Affirmative("Connect").Negative("Cancel").Value(&approve)); err != nil {
			return err
		}
		if !approve {
			fmt.Fprintln(out, "Canceled.")
			return nil
		}
	}
	if session == nil {
		fmt.Fprintln(out, "Preparing the local workbench…")
		checkPath := directory
		if fresh {
			checkPath = ""
		}
		image, err := check(ctx, checkPath)
		if err != nil {
			return err
		}
		if fresh {
			if _, err := workspace.CreateApplication(path); err != nil {
				return err
			}
			if _, err := installation.Create(directory, path, port, image); err != nil {
				return err
			}
		}
		if err := start(ctx, directory, "owner", password, port, false); err != nil {
			return fmt.Errorf("startup stopped; rerun tessera init: %w", err)
		}
		session, err = login(ctx, directory, origin, password)
		if err != nil {
			return err
		}
		defer session.logout(ctx)
		if !pending {
			projects, err = session.projects(ctx)
			if err != nil {
				return err
			}
			request, err = destination(projects, opts, name)
			if err != nil {
				return err
			}
		}
	} else if !pending {
		if _, err := workspace.CreateApplication(path); err != nil {
			return err
		}
	}
	if !pending {
		saved, err = newConnection(directory, path, origin, request, plan)
		if err != nil {
			return err
		}
	}
	response, err := session.client.ConnectApplicationWithResponse(ctx, saved.Request, session.authorize)
	if err != nil || response.JSON200 == nil || response.JSON200.Id != saved.Request.ProjectId.String() {
		return errors.New("connection setup failed; verify the project, environment, capture policy and runtime version, then rerun tessera init")
	}
	if err := saved.verify(ctx); err != nil {
		return err
	}
	if err := writeFiles(saved); err != nil {
		return fmt.Errorf("connection files incomplete; rerun tessera init: %w", err)
	}
	if standalone {
		return finishConnection(cmd, saved, opts.yes)
	}
	if err := showConnection(cmd, saved); err != nil {
		return err
	}
	if !opts.yes && fresh {
		certificate, store, trust, err := installation.BrowserTrust(directory, port)
		if err != nil {
			return err
		}
		var approve bool
		if err := runSetupPrompt(cmd, huh.NewConfirm().Title("Trust the local HTTPS authority in "+store+"?").Description("This allows certificates signed by the installation's CA.").Affirmative("Trust").Negative("Skip").Value(&approve)); err != nil {
			return err
		}
		if approve {
			if err := trust(ctx); err != nil {
				return fmt.Errorf("browser trust failed for %s: %w", certificate, err)
			}
		}
	}
	return nil
}

func finishConnection(cmd *cobra.Command, c connection, quiet bool) error {
	if err := showConnection(cmd, c); err != nil {
		return err
	}
	if quiet || !installation.Standalone(c.Installation) {
		return nil
	}
	return openBrowser(cmd, c, c.scope()+"/explore")
}

func supportsBun(root string) bool {
	if _, err := os.Lstat(filepath.Join(root, "bunfig.toml")); !errors.Is(err, os.ErrNotExist) {
		return false
	}
	for _, name := range []string{"bun.lock", "bun.lockb"} {
		if info, err := os.Stat(filepath.Join(root, name)); err == nil && info.Mode().IsRegular() {
			return true
		}
	}
	return false
}

func checkFiles(path string, pending bool) error {
	if !pending {
		return nil
	}
	for _, name := range []string{"trace.py", "trace.mjs", "trace.d.mts", ".local.json", "connection.json"} {
		info, err := os.Lstat(filepath.Join(path, name))
		if errors.Is(err, os.ErrNotExist) {
			continue
		}
		if err != nil || !info.Mode().IsRegular() {
			return errors.New("invalid connection files")
		}
	}
	return nil
}

func writeFiles(c connection) error {
	public, err := json.MarshalIndent(map[string]any{"version": 1, "project": c.Request.ProjectId, "environment": c.Request.EnvironmentId, "capture_content": c.Request.CaptureContent}, "", "  ")
	if err != nil {
		return err
	}
	local, err := json.Marshal(c.Installation)
	if err != nil {
		return err
	}
	type file struct {
		path string
		data []byte
	}
	files := []file{{filepath.Join(c.Workspace, ".local.json"), local}}
	if c.Plan.Python {
		files = append(files, file{filepath.Join(c.Workspace, "trace.py"), pythonIntegration})
	}
	if c.Plan.TypeScript {
		files = append(files, file{filepath.Join(c.Workspace, "trace.mjs"), integration},
			file{filepath.Join(c.Workspace, "trace.d.mts"), declarations})
	}
	if c.Plan.Bun {
		files = append(files, file{filepath.Join(filepath.Dir(c.Workspace), "bunfig.toml"), []byte("preload = [\"./tessera/trace.mjs\"]\n")})
	}
	files = append(files, file{filepath.Join(c.Workspace, "connection.json"), public})
	for _, item := range files {
		out, err := os.OpenFile(item.path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
		if errors.Is(err, os.ErrExist) {
			data, readErr := os.ReadFile(item.path)
			if readErr != nil || string(data) != string(item.data) {
				return errors.New("existing file differs from the generated connection")
			}
			continue
		}
		if err != nil {
			return err
		}
		_, err = out.Write(item.data)
		if err = errors.Join(err, out.Close()); err != nil {
			return err
		}
	}
	root := filepath.Dir(c.Workspace)
	if err := applyImport(root, c.Plan.PythonEntry, c.Plan.PythonHash); err != nil {
		return err
	}
	return applyImport(root, c.Plan.TypeScriptEntry, c.Plan.TypeScriptHash)
}

func showConnection(cmd *cobra.Command, c connection) error {
	out := cmd.OutOrStdout()
	field(out, "Explore", c.scope()+"/explore")
	if c.Plan.Python && c.Plan.PythonEntry == "" {
		field(out, "Python", "Add import tessera.trace to your entry point.")
	}
	if c.Plan.TypeScript && !c.Automatic && c.Plan.TypeScriptEntry == "" {
		field(out, "TypeScript", "Import ./tessera/trace.mjs from your entry point.")
	}
	fmt.Fprintln(out, "Start your app as usual and make a supported model request.")
	fmt.Fprintln(out, "Use tessera open to return to the latest trace.")
	return nil
}
