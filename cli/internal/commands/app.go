package commands

import (
	"context"
	"crypto/rand"
	"crypto/sha256"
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
	"github.com/mdombrov-33/tessera/cli/internal/diagnostics"
	"github.com/mdombrov-33/tessera/cli/internal/installation"
	"github.com/mdombrov-33/tessera/cli/internal/setup"
	ui "github.com/mdombrov-33/tessera/cli/internal/terminal"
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

func initializeApp(cmd *cobra.Command, check func(context.Context, string) (string, error), start func(context.Context, string, string, string, int, bool) error, opts appOptions) (result error) {
	ctx := cmd.Context()
	started := time.Now()
	operation := "inspect"
	defer func() {
		outcome := "success"
		category := ""
		if result != nil {
			outcome = "failure"
			category = operation
		}
		diagnostics.From(ctx).DebugContext(ctx, "setup", "operation", operation, "outcome", outcome, "duration", time.Since(started), "version", version, "category", category)
	}()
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
	if pending && !plan.Python && !plan.TypeScript {
		plan.TypeScript, plan.Bun = true, saved.Automatic
		saved.Plan = plan
	}
	if err := checkFiles(path, pending); err != nil {
		return err
	}
	if pending || opts.yes || opts.manual {
		heading(out, "Connect application")
		field(out, "Workspace", path)
		field(out, "Installation", directory)
		field(out, "Workbench", origin)
	}
	if pending {
		if err := plan.Validate(filepath.Dir(path)); err != nil {
			if opts.yes {
				return err
			}
			d := setup.Discover(filepath.Dir(path))
			d.Workspace = path
			files, reviewErr := d.Review(plan)
			if reviewErr != nil {
				return reviewErr
			}
			fmt.Fprintln(out, "The source changed since approval. Review the pending edits.")
			for _, line := range files {
				fmt.Fprintln(out, line)
			}
			var approved bool
			if err := runSetupPrompt(cmd, huh.NewConfirm().Title("Apply these edits to the existing connection?").Affirmative("Apply").Negative("Cancel").Value(&approved)); err != nil {
				return err
			}
			if !approved {
				return nil
			}
			plan, err = d.Approve(plan)
			if err != nil {
				return err
			}
			saved.Plan = plan
		}
		if _, err := os.Stat(filepath.Join(path, "connection.json")); err == nil {
			field(out, "Project", saved.Request.ProjectName)
			field(out, "Environment", saved.Request.EnvironmentName)
			if err := saved.verify(cmd.Context()); err != nil {
				if !errors.Is(err, errWorkbench) {
					return err
				}
				fmt.Fprintln(out, "Starting Tessera to verify the existing connection…")
				if _, err := installation.Up(cmd.Context(), directory); err != nil {
					return err
				}
				if err := saved.verify(cmd.Context()); err != nil {
					return err
				}
			}
			operation = "write"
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
	if !opts.yes && !standalone {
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
	if err := installation.ValidateCredentials("owner", password); err != nil && !standalone {
		return err
	}
	ctx, cancel := context.WithTimeout(ctx, 12*time.Minute)
	defer cancel()
	var session *ownerSession
	var projects []api.AccessibleProjectResponse
	_, certErr := os.Stat(filepath.Join(directory, "local-ca.crt"))
	if !fresh && (first != path || pending) && certErr == nil {
		session, err = login(ctx, directory, origin, password)
		if errors.Is(err, errWorkbench) {
			fmt.Fprintln(out, "Starting Tessera to load projects…")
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
	guided := !opts.yes && !opts.manual && !opts.capture && opts.project == "" && opts.environment == ""
	if !pending && guided {
		d := setup.Discover(filepath.Dir(path))
		d.Workspace, d.Installation, d.Origin, d.Fresh, d.Standalone = path, directory, origin, fresh, standalone
		operation = "review"
		var approved bool
		plan, approved, err = ui.Choose(cmd, d, projects)
		if err != nil {
			return err
		}
		if !approved {
			operation = "cancel"
			fmt.Fprintln(out, "Canceled. No application files changed.")
			return nil
		}
		plan, err = d.Approve(plan)
		if err != nil {
			return err
		}
		if !plan.Python && !plan.TypeScript {
			return errors.New("select at least one integration")
		}
		opts.project, opts.environment, opts.capture = plan.Project, plan.Environment, plan.Capture
		name = plan.Name
	} else if !pending {
		plan, err = chooseIntegrations(cmd, filepath.Dir(path), opts)
		if err != nil {
			return err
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
	if !guided && !pending {
		if err := reviewIntegrations(cmd, plan, filepath.Dir(path)); err != nil {
			return err
		}
	}
	if fresh {
		field(out, "Installation", "Create local services, storage and owner account")
	}
	if !opts.manual {
		fmt.Fprintln(out, "Automatic capture supports non-streaming text calls to OpenAI, OpenRouter and Anthropic.")
	}
	if !opts.yes && !guided && !pending {
		var approve bool
		if err := runSetupPrompt(cmd, huh.NewConfirm().Title("Connect this application?").Affirmative("Connect").Negative("Cancel").Value(&approve)); err != nil {
			return err
		}
		if !approve {
			fmt.Fprintln(out, "Canceled.")
			return nil
		}
	}
	operation = "validate"
	if !pending {
		if err := plan.Validate(filepath.Dir(path)); err != nil {
			return err
		}
		current, currentPort, err := installation.Existing(directory)
		if fresh && !errors.Is(err, os.ErrNotExist) || !fresh && (err != nil || current != first || currentPort != port) {
			return errors.New("Installation changed during review. Run tessera init again")
		}
		if session != nil {
			projects, err = session.projects(ctx)
			if err != nil {
				return err
			}
			if err := checkDestination(projects, opts, name, request); err != nil {
				return err
			}
		}
	}
	if session == nil {
		operation = "prepare"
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
			if err := plan.Validate(filepath.Dir(path)); err != nil {
				return err
			}
			if _, err := workspace.CreateApplication(path); err != nil {
				return err
			}
			if _, err := installation.Create(directory, path, port, image); err != nil {
				return err
			}
		}
		if !pending {
			saved, err = newConnection(directory, path, origin, request, plan)
			if err != nil {
				return err
			}
		}
		operation = "startup"
		if !opts.yes {
			fmt.Fprintln(out, "Starting the local workbench…")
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
			if err := checkDestination(projects, opts, name, request); err != nil {
				return err
			}
		}
	} else if !pending {
		if _, err := workspace.CreateApplication(path); err != nil {
			return err
		}
	}
	if !pending && saved.Token == "" {
		saved, err = newConnection(directory, path, origin, request, plan)
		if err != nil {
			return err
		}
	}
	if err := plan.Validate(filepath.Dir(path)); err != nil {
		return err
	}
	if !opts.yes {
		fmt.Fprintln(out, "Connecting the project and environment…")
	}
	operation = "connect"
	response, err := session.client.ConnectApplicationWithResponse(ctx, saved.Request, session.authorize)
	if err != nil || response.JSON200 == nil || response.JSON200.Id != saved.Request.ProjectId.String() {
		return errors.New("connection setup failed; verify the project, environment, capture policy and runtime version, then rerun tessera init")
	}
	if err := saved.verify(ctx); err != nil {
		return err
	}
	if !opts.yes {
		fmt.Fprintln(out, "Connection verified. Writing application files…")
	}
	operation = "write"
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
		defer func() {
			if result != nil {
				fmt.Fprintln(out, "Browser trust unconfirmed. Run tessera open to retry.")
				result = nil
			}
		}()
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
	if err := openBrowser(cmd, c, c.scope()+"/explore"); err != nil {
		fmt.Fprintln(cmd.OutOrStdout(), "Explore access unconfirmed. Run tessera open to retry.")
	}
	return nil
}

func checkFiles(path string, pending bool) error {
	if !pending {
		return nil
	}
	info, err := os.Lstat(path)
	if err != nil || !info.IsDir() {
		return errors.New("invalid workspace directory")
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
	files := setup.Files{{Path: filepath.Join(c.Workspace, ".local.json"), Data: local}}
	// Recognize the previous shipped integration sources on repeat init.
	// Preserve the user's checkout and require an explicit upgrade for new SDK behavior.
	if c.Plan.Python {
		pythonIntegration := existingIntegration(c.Workspace, "trace.py", "a2ff45ecf7574776419a2603015bf02d8f9a5ca4e597088fa5fa3c034feb4a47", pythonIntegration)
		files = append(files, setup.File{Path: filepath.Join(c.Workspace, "trace.py"), Data: pythonIntegration})
	}
	if c.Plan.TypeScript {
		integration := existingIntegration(c.Workspace, "trace.mjs", "efc4d494ae2121d4de9baa2e904614bdce4cf172a956d4f33ae14703d5605513", integration)
		files = append(files, setup.File{Path: filepath.Join(c.Workspace, "trace.mjs"), Data: integration}, setup.File{Path: filepath.Join(c.Workspace, "trace.d.mts"), Data: declarations})
	}
	if c.Plan.Bun {
		files = append(files, setup.File{Path: filepath.Join(filepath.Dir(c.Workspace), "bunfig.toml"), Data: []byte("preload = [\"./tessera/trace.mjs\"]\n")})
	}
	files = append(files, setup.File{Path: filepath.Join(c.Workspace, "connection.json"), Data: public})
	return files.Apply(filepath.Dir(c.Workspace), c.Plan)
}

func showConnection(cmd *cobra.Command, c connection) error {
	out := cmd.OutOrStdout()
	field(out, "Connection", "Verified")
	field(out, "Explore", c.scope()+"/explore")
	if c.Plan.Python && c.Plan.PythonEntry == "" {
		field(out, "Python", "Add import tessera.trace to your entry point.")
	}
	if c.Plan.TypeScript && !c.Automatic && c.Plan.TypeScriptEntry == "" {
		field(out, "TypeScript", "Import ./tessera/trace.mjs from your entry point.")
	}
	fmt.Fprintln(out, "Start your app as usual and make a supported model request.")
	if yes, _ := cmd.Flags().GetBool("yes"); !yes {
		fmt.Fprintln(out, "Run tessera doctor to check delivery.")
	}
	fmt.Fprintln(out, "Use tessera open to return to the latest trace.")
	return nil
}

func checkDestination(projects []api.AccessibleProjectResponse, opts appOptions, name string, reviewed api.ConnectionRequest) error {
	current, err := destination(projects, opts, name)
	if err != nil {
		return err
	}
	if current.ProjectName != reviewed.ProjectName || current.EnvironmentName != reviewed.EnvironmentName ||
		current.CreateProject != reviewed.CreateProject || current.CreateEnvironment != reviewed.CreateEnvironment ||
		(!current.CreateProject && current.ProjectId != reviewed.ProjectId) || (!current.CreateEnvironment && current.EnvironmentId != reviewed.EnvironmentId) {
		return errors.New("Destination changed. Run tessera init to review it again")
	}
	return nil
}

func existingIntegration(workspace, name, previous string, current []byte) []byte {
	path := filepath.Join(workspace, name)
	info, err := os.Lstat(path)
	if err != nil || !info.Mode().IsRegular() || info.Size() > 1024*1024 {
		return current
	}
	data, err := os.ReadFile(path)
	if err == nil && fmt.Sprintf("%x", sha256.Sum256(data)) == previous {
		return data
	}
	return current
}
