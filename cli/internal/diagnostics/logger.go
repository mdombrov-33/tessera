// Package diagnostics supplies opt-in, process-local CLI logging.
package diagnostics

import (
	"context"
	"io"
	"log/slog"
	"os"
)

type loggerKey struct{}

func With(ctx context.Context, logger *slog.Logger) context.Context {
	return context.WithValue(ctx, loggerKey{}, logger)
}

func From(ctx context.Context) *slog.Logger {
	if logger, ok := ctx.Value(loggerKey{}).(*slog.Logger); ok {
		return logger
	}
	return slog.New(slog.DiscardHandler)
}

func New(out io.Writer) *slog.Logger {
	var level slog.Level
	if value := os.Getenv("TESSERA_LOG_LEVEL"); value == "" || level.UnmarshalText([]byte(value)) != nil {
		return slog.New(slog.DiscardHandler)
	}
	opts := &slog.HandlerOptions{Level: level}
	if os.Getenv("TESSERA_LOG_FORMAT") == "json" {
		return slog.New(slog.NewJSONHandler(out, opts))
	}
	return slog.New(slog.NewTextHandler(out, opts))
}
