/**
 * Next.js forwards a visitor's own X-Forwarded-For header untouched, so anyone could pretend to
 * be a new address and escape the rate limits. Add the real peer at the end, where the API looks.
 */
const http = require("node:http");

const emit = http.Server.prototype.emit;

http.Server.prototype.emit = function (event, ...args) {
  if (event === "request") {
    const [request] = args;
    const given = request.headers["x-forwarded-for"];
    const peer = request.socket.remoteAddress ?? "unknown";
    request.headers["x-forwarded-for"] = given ? `${given}, ${peer}` : peer;
  }
  return emit.call(this, event, ...args);
};
