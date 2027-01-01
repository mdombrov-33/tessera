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

func (opts appOptions) retry() string {
	command := "tessera init --installation-dir " + quote(opts.installation)
	if opts.yes {
		command += " --yes"
	}
	if opts.manual {
		command += " --manual"
	}
	if opts.capture {
		command += " --capture-content"
	}
	if opts.project != "" {
		command += " --project " + quote(opts.project)
	}
	if opts.environment != "" {
		command += " --environment " + quote(opts.environment)
	}
	if opts.directory != "./tessera" {
		command += " --dir " + quote(opts.directory)
	}
	return command
}

func (opts appOptions) reviewRetry() string {
	opts.yes = false
	return opts.retry()
}

func promptPassword(cmd *cobra.Command, password *string) error {
	return runSetupPrompt(cmd, huh.NewInput().Title("Enter your existing owner password").EchoMode(huh.EchoModePassword).Value(password))
}

func initializeApp(cmd *cobra.Command, check func(context.Context, string) (string, error), start func(context.Context, string, string, string, int, bool) error, opts appOptions) (result error) {
	ctx := cmd.Context()
	started := time.Now()
	operation := "inspect"
	record := func(outcome string) {
		category := ""
		if outcome == "failure" {
			category = operation
		}
		diagnostics.From(ctx).DebugContext(ctx, "setup", "operation", operation, "outcome", outcome, "duration", time.Since(started), "version", version, "category", category)
	}
	next := func(stage string) {
		record("success")
		operation = stage
		started = time.Now()
	}
	defer func() {
		switch {
		case result != nil:
			record("failure")
		case operation == "cancel":
			record("canceled")
		default:
			record("success")
		}
	}()
	out := cmd.OutOrStdout()
	target, err := discoverApp(cmd, opts)
	if err != nil {
		return err
	}
	path, directory, origin := target.path, target.directory, target.origin
	fresh, pending, port := target.fresh, target.pending, target.port
	saved := &target.saved
	if opts.yes {
		heading(out, "Connect application")
		field(out, "Workspace", path)
		field(out, "Installation", directory)
		field(out, "Workbench", origin)
	}
	if pending {
		approved, err := reviewSavedConnection(cmd, opts, saved)
		if err != nil {
			return err
		}
		if !approved {
			operation = "cancel"
			fmt.Fprintln(out, "Canceled. No application files changed.")
			return nil
		}
		if _, err := os.Lstat(filepath.Join(path, "connection.json")); err == nil {
			if opts.yes {
				field(out, "Project", saved.Request.ProjectName)
				field(out, "Environment", saved.Request.EnvironmentName)
			}
			next("verify")
			if err := saved.verifyOrStart(cmd.Context(), out, true); err != nil {
				return err
			}
			return completeConnection(cmd, *saved, opts, next)
		} else if !errors.Is(err, os.ErrNotExist) {
			return err
		}
	}
	password, err := ownerPassword(cmd, opts.yes, target.standalone, fresh)
	if err != nil {
		return err
	}
	ctx, cancel := context.WithTimeout(ctx, 12*time.Minute)
	defer cancel()
	var session *ownerSession
	var projects []api.AccessibleProjectResponse
	_, certErr := os.Stat(filepath.Join(directory, "local-ca.crt"))
	if !fresh && (target.first != path || pending) && certErr == nil {
		next("load_projects")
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
	if !pending {
		next("review")
	}
	review, err := reviewApp(cmd, target, projects, opts)
	if err != nil {
		return err
	}
	if review == nil {
		operation = "cancel"
		fmt.Fprintln(out, "Canceled. No application files changed.")
		return nil
	}
	opts, name, plan, request := review.options, review.name, review.plan, review.request
	next("validate")
	if !pending {
		if err := plan.Validate(filepath.Dir(path)); err != nil {
			return err
		}
		current, currentPort, err := installation.Existing(directory)
		if fresh && !errors.Is(err, os.ErrNotExist) || !fresh && (err != nil || current != target.first || currentPort != port) {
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
		next("prepare")
		fmt.Fprintln(out, "Preparing the local workbench…")
		if !opts.yes {
			fmt.Fprintln(out, "Tessera starts local services to verify your connection.")
		}
		checkPath := directory
		if fresh {
			checkPath = ""
		}
		image, err := check(ctx, checkPath)
		if err != nil {
			return err
		}
		if fresh {
			if err := checkTargets(path, plan, pending); err != nil {
				return err
			}
			next("install")
			if err := plan.Validate(filepath.Dir(path)); err != nil {
				return err
			}
			if _, err := installation.CreateForApplication(directory, path, port, image); err != nil {
				return err
			}
		}
		if err := target.reserve(review, next); err != nil {
			return err
		}
		next("startup")
		if !opts.yes {
			fmt.Fprintln(out, "Starting the local workbench…")
		}
		if err := start(ctx, directory, "owner", password, port, false); err != nil {
			return fmt.Errorf("startup stopped; retry with %s: %w", opts.retry(), err)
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
		if err := target.reserve(review, next); err != nil {
			return err
		}
	}
	next("connect")
	if err := connectApp(ctx, cmd, session, *saved, opts); err != nil {
		return err
	}
	next("verify")
	if err := saved.verify(ctx); err != nil {
		return err
	}
	return completeConnection(cmd, *saved, opts, next)
}

type appTarget struct {
	path, directory, first, origin string
	fresh, pending, standalone     bool
	port                           int
	saved                          connection
}

func discoverApp(cmd *cobra.Command, opts appOptions) (*appTarget, error) {
	path, err := resolveTarget(opts.directory)
	if err != nil {
		return nil, err
	}
	directory, err := resolveTarget(opts.installation)
	if err != nil {
		return nil, err
	}
	first, port, err := installation.Existing(directory)
	fresh := errors.Is(err, os.ErrNotExist)
	if err != nil && !fresh {
		return nil, err
	}
	if fresh {
		port = opts.port
		if installation.NativeBuild() && !cmd.Flags().Changed("port") {
			port, err = installation.AvailablePort(port)
			if err != nil {
				return nil, err
			}
		}
	}
	if port < 1 || port > 65535 || cmd.Flags().Changed("port") && port != opts.port {
		return nil, errors.New("invalid port or port differs from installation")
	}
	standalone := fresh && installation.NativeBuild() || !fresh && installation.Standalone(directory)
	origin := installation.WorkbenchURL(port)
	if !fresh {
		if _, err := os.Stat(filepath.Join(directory, "local-ca.crt")); errors.Is(err, os.ErrNotExist) && first != path {
			return nil, errors.New("finish the interrupted setup in the original workspace first")
		}
	}
	saved, err := readConnection(directory, path)
	pending := err == nil
	if !pending && !errors.Is(err, os.ErrNotExist) {
		return nil, err
	}
	if pending && fresh {
		return nil, errors.New("connection has no installation")
	}
	if pending {
		if opts.project != "" && opts.project != saved.Request.ProjectId.String() && opts.project != saved.Request.ProjectName ||
			opts.environment != "" && opts.environment != saved.Request.EnvironmentId.String() && opts.environment != saved.Request.EnvironmentName ||
			opts.capture && !saved.Request.CaptureContent || opts.manual && saved.Automatic {
			return nil, errors.New("this workspace already has a different connection")
		}
	}
	if err := requireSeparate(filepath.Dir(path), directory); err != nil {
		return nil, errors.New("keep the private installation outside the application")
	}
	if fresh {
		if err := validateTargets(path, directory); err != nil {
			return nil, err
		}
	}
	if !opts.yes {
		if _, ok := terminal(os.Stdin); !ok {
			return nil, errors.New("use an interactive terminal or --yes with TESSERA_OWNER_PASSWORD")
		}
		if _, ok := terminal(cmd.OutOrStdout()); !ok {
			return nil, errors.New("interactive setup requires terminal output")
		}
	}
	plan := saved.Plan
	if pending && !plan.Python && !plan.TypeScript {
		plan.TypeScript, plan.Bun = true, saved.Automatic
		saved.Plan = plan
	}
	if err := checkTargets(path, plan, pending); err != nil {
		return nil, err
	}
	return &appTarget{
		path: path, directory: directory, first: first, origin: origin,
		fresh: fresh, pending: pending, standalone: standalone,
		port: port, saved: saved,
	}, nil
}

func ownerPassword(cmd *cobra.Command, yes, standalone, fresh bool) (string, error) {
	password := os.Getenv("TESSERA_OWNER_PASSWORD")
	if standalone {
		password = rand.Text()
	}
	if !yes && !standalone {
		password = ""
		prompt := "Enter your existing owner password"
		if fresh {
			prompt = "Choose an owner password (at least 12 characters)"
		}
		if err := runSetupPrompt(cmd, huh.NewInput().Title(prompt).EchoMode(huh.EchoModePassword).Value(&password)); err != nil {
			return "", err
		}
		if fresh {
			var confirm string
			if err := runSetupPrompt(cmd, huh.NewInput().Title("Confirm owner password").EchoMode(huh.EchoModePassword).Value(&confirm)); err != nil {
				return "", err
			}
			if confirm != password {
				return "", errors.New("passwords do not match")
			}
		}
	}
	if err := installation.ValidateCredentials("owner", password); err != nil && !standalone {
		return "", err
	}
	return password, nil
}

func reviewSavedConnection(cmd *cobra.Command, opts appOptions, saved *connection) (bool, error) {
	path, plan := saved.Workspace, saved.Plan
	out := cmd.OutOrStdout()
	if err := plan.Validate(filepath.Dir(path)); err != nil {
		if opts.yes {
			return false, fmt.Errorf("%w; review interactively with %s", err, opts.reviewRetry())
		}
		d := setup.Discover(filepath.Dir(path))
		d.Workspace = path
		files, reviewErr := d.Review(plan)
		if reviewErr != nil {
			return false, reviewErr
		}
		fmt.Fprintln(out, "The source changed since approval. Review the pending edits.")
		for _, line := range files {
			fmt.Fprintln(out, line)
		}
		var approved bool
		if err := runSetupPrompt(cmd, huh.NewConfirm().Title("Apply these edits to the existing connection?").Affirmative("Apply").Negative("Cancel").Value(&approved)); err != nil {
			return false, err
		}
		if !approved {
			return false, nil
		}
		plan, err = d.Approve(plan)
		if err != nil {
			return false, err
		}
		updated := *saved
		updated.Plan = plan
		if err := replacePlan(*saved, updated); err != nil {
			return false, err
		}
		*saved = updated
	}
	files, err := saved.files()
	if err != nil {
		return false, err
	}
	if err := files.Check(filepath.Dir(path), plan); err != nil {
		return false, err
	}
	return true, nil
}

type appReview struct {
	options appOptions
	name    string
	plan    setup.Plan
	request api.ConnectionRequest
}

func reviewApp(cmd *cobra.Command, target *appTarget, projects []api.AccessibleProjectResponse, opts appOptions) (*appReview, error) {
	out := cmd.OutOrStdout()
	path, fresh, pending := target.path, target.fresh, target.pending
	name := filepath.Base(filepath.Dir(path))
	plan := target.saved.Plan
	guided := !opts.yes
	if !pending && guided {
		d := setup.Discover(filepath.Dir(path))
		d.Workspace, d.Installation, d.Origin, d.Fresh, d.Standalone = path, target.directory, target.origin, fresh, target.standalone
		d.Initial = setup.Plan{Name: opts.project, Environment: opts.environment, Capture: opts.capture, Manual: opts.manual}
		for _, project := range projects {
			if project.Id == opts.project {
				d.Initial.Name = name
				d.Initial.Project = project.Id
			}
		}
		if _, err := destination(projects, opts, name); err != nil {
			return nil, err
		}
		var approved bool
		var err error
		plan, approved, err = ui.Choose(cmd, d, projects)
		if err != nil {
			return nil, err
		}
		if !approved {
			return nil, nil
		}
		plan, err = d.Approve(plan)
		if err != nil {
			return nil, err
		}
		if !plan.Python && !plan.TypeScript {
			return nil, errors.New("select at least one integration")
		}
		opts.project, opts.environment, opts.capture = plan.Project, plan.Environment, plan.Capture
		if opts.project == "" && cmd.Flags().Changed("project") {
			opts.project = plan.Name
		}
		name = plan.Name
	} else if !pending {
		plan = setup.Scripted(filepath.Dir(path), opts.manual)
	}
	var err error
	request := target.saved.Request
	if !pending {
		request, err = destination(projects, opts, name)
		if err != nil {
			return nil, err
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
		d := setup.Discover(filepath.Dir(path))
		d.Workspace = path
		files, err := d.Review(plan)
		if err != nil {
			return nil, err
		}
		for _, line := range files {
			fmt.Fprintln(out, line)
		}
		if plan.Agents {
			field(out, "OpenAI Agents", "Register a tracing processor alongside existing processors")
		}
		plan, err = d.Approve(plan)
		if err != nil {
			return nil, err
		}
	}
	if fresh {
		field(out, "Installation", "Create local services, storage and owner account")
	}
	if !plan.Manual {
		fmt.Fprintln(out, "Automatic capture supports non-streaming text calls to OpenAI, OpenRouter and Anthropic.")
	}
	return &appReview{options: opts, name: name, plan: plan, request: request}, nil
}

func (target *appTarget) reserve(review *appReview, next func(string)) error {
	next("reserve")
	if err := checkTargets(target.path, review.plan, target.pending); err != nil {
		return err
	}
	if !target.pending {
		saved, err := newConnection(target.directory, target.path, target.origin, review.request, review.plan)
		if err != nil {
			return err
		}
		target.saved = saved
	}
	return workspace.PrepareApplication(target.path, target.pending)
}

func connectApp(ctx context.Context, cmd *cobra.Command, session *ownerSession, saved connection, opts appOptions) error {
	out := cmd.OutOrStdout()
	if err := checkTargets(saved.Workspace, saved.Plan, true); err != nil {
		return err
	}
	files, err := saved.files()
	if err != nil {
		return err
	}
	if err := files.Check(filepath.Dir(saved.Workspace), saved.Plan); err != nil {
		return err
	}
	if !opts.yes {
		fmt.Fprintln(out, "Connecting the project and environment…")
	}
	response, err := session.client.ConnectApplicationWithResponse(ctx, saved.Request, session.authorize)
	if err != nil || response.JSON200 == nil || response.JSON200.Id != saved.Request.ProjectId.String() {
		return fmt.Errorf("connection setup failed; verify the project, environment, capture policy and runtime version, then retry with %s", opts.retry())
	}
	return nil
}

func completeConnection(cmd *cobra.Command, saved connection, opts appOptions, next func(string)) error {
	out := cmd.OutOrStdout()
	if !opts.yes {
		fmt.Fprintln(out, "Connection verified. Writing application files…")
	}
	next("write")
	if err := writeFiles(saved); err != nil {
		return fmt.Errorf("connection files incomplete; retry with %s: %w", opts.retry(), err)
	}
	c, scripted := saved, opts.yes
	if !scripted {
		fmt.Fprintln(out)
		heading(out, "Local installation")
		field(out, "Workbench", "Ready  "+c.Origin)
		field(out, "Project", c.Request.ProjectName)
		field(out, "Environment", c.Request.EnvironmentName)
	}
	field(out, "Connection", "Verified")
	if scripted {
		field(out, "Explore", c.scope()+"/explore")
	}
	if c.Plan.Manual {
		field(out, "Instrumentation", "Use the explicit tracing API in "+filepath.Base(c.Workspace)+" for your requests.")
	}
	if !c.Plan.Manual && c.Plan.Python && c.Plan.PythonEntry == "" {
		field(out, "Python", "Add import "+filepath.Base(c.Workspace)+".trace to your entry point.")
	}
	if !c.Plan.Manual && c.Plan.TypeScript && !c.Automatic && c.Plan.TypeScriptEntry == "" {
		field(out, "TypeScript", c.Plan.ManualTypeScript())
	}
	fmt.Fprintln(out, "Start your app as usual and make a supported model request.")
	fmt.Fprintln(out, "Run tessera doctor to check delivery.")
	if scripted {
		fmt.Fprintln(out, "Use tessera open to return to the latest trace.")
	} else {
		fmt.Fprintln(out, "Run tessera open to open the workbench.")
	}
	return nil
}

func checkTargets(path string, plan setup.Plan, pending bool) error {
	targets := []string{path}
	if plan.Bun {
		targets = append(targets, filepath.Join(filepath.Dir(path), "bunfig.toml"))
	}
	for _, target := range targets {
		info, err := os.Lstat(target)
		if errors.Is(err, os.ErrNotExist) {
			continue
		}
		if err != nil || !pending || target == path && !info.IsDir() {
			return fmt.Errorf("unexpected setup target %s; inspect it before retrying", target)
		}
	}
	return nil
}

func writeFiles(c connection) error {
	files, err := c.files()
	if err != nil {
		return err
	}
	return files.Apply(filepath.Dir(c.Workspace), c.Plan)
}

func (c connection) files() (setup.Files, error) {
	public, err := json.MarshalIndent(map[string]any{"version": 1, "project": c.Request.ProjectId, "environment": c.Request.EnvironmentId, "capture_content": c.Request.CaptureContent}, "", "  ")
	if err != nil {
		return nil, err
	}
	local, err := json.Marshal(c.Installation)
	if err != nil {
		return nil, err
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
		files = append(files, setup.File{Path: filepath.Join(filepath.Dir(c.Workspace), "bunfig.toml"), Data: []byte(c.Plan.BunConfig())})
	}
	files = append(files, setup.File{Path: filepath.Join(c.Workspace, "connection.json"), Data: public})
	return files, nil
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
