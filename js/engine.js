// Talks to the WebAssembly engine: JSON in, JSON out.
export class SubnetzError extends Error {
  constructor({ code, message }) {
    super(message);
    this.name = "SubnetzError";
    this.code = code;
  }
}

export function connect(exports) {
  const { memory, sz_alloc, sz_call, sz_free } = exports;
  return function ask(op, fields = {}) {
    const request = new TextEncoder().encode(JSON.stringify({ ...fields, op }));
    const at = sz_alloc(request.length);
    new Uint8Array(memory.buffer, at, request.length).set(request);
    const out = sz_call(at, request.length);
    const length = new DataView(memory.buffer).getUint32(out, true);
    const answer = JSON.parse(new TextDecoder().decode(new Uint8Array(memory.buffer, out + 4, length)));
    sz_free(at, request.length);
    sz_free(out, length + 4);
    if (answer.error) throw new SubnetzError(answer.error);
    return answer;
  };
}
