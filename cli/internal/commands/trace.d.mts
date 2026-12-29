export type OperationKind = "generation" | "tool" | "retrieval" | "custom";

export declare class RequestTrace {
  readonly id: string;
  constructor(options?: { redact?: readonly string[] });
  step<T>(
    name: string,
    kind: OperationKind,
    input: Record<string, unknown>,
    run: (id: string) => Promise<T>,
    evidence: (value: T) => Record<string, unknown>,
    parent?: string,
  ): Promise<{ id: string; value: T }>;
  send(request: string, reply?: string, succeeded?: boolean): Promise<void>;
}
