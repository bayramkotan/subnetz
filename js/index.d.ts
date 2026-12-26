export type Op = "inspect" | "split" | "vlsm" | "summarize" | "same" | "route" | "eui64" | "quiz" | "check" | "lessons" | "concepts" | "cli" | "version";
export type Ask = (op: Op, fields?: Record<string, unknown>) => any;
export class SubnetzError extends Error { code: string; }
export const ask: Ask;
