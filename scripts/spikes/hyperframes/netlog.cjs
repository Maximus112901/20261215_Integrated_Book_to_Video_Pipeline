// Preloaded into every Node process of a trial run (NODE_OPTIONS=--require). Logs each name lookup
// and socket connection to HF_NETLOG, so short connections that netstat polling misses still show.
const fs = require("node:fs");
const net = require("node:net");
const dns = require("node:dns");
const dgram = require("node:dgram");

const target = process.env.HF_NETLOG;
function record(entry) {
  if (target) fs.appendFileSync(target, JSON.stringify({ pid: process.pid, ...entry }) + "\n");
}
record({ kind: "process", script: (process.argv[1] || "").split(/[\\/]/).slice(-2).join("/") });

const connect = net.Socket.prototype.connect;
net.Socket.prototype.connect = function (...args) {
  // net.connect passes its normalised arguments as one array.
  const first = Array.isArray(args[0]) ? args[0][0] : args[0];
  const options = typeof first === "object" ? first : { port: first, host: args[1] };
  record({
    kind: "connect",
    host: options.path ? "(pipe)" : String(options.host || "localhost"),
    port: options.port ?? null,
  });
  return connect.apply(this, args);
};

const lookup = dns.lookup;
dns.lookup = function (hostname, ...rest) {
  record({ kind: "lookup", host: hostname });
  return lookup.call(this, hostname, ...rest);
};
const lookupPromise = dns.promises.lookup;
dns.promises.lookup = function (hostname, ...rest) {
  record({ kind: "lookup", host: hostname });
  return lookupPromise.call(this, hostname, ...rest);
};

const send = dgram.Socket.prototype.send;
dgram.Socket.prototype.send = function (...args) {
  record({ kind: "udp-send" });
  return send.apply(this, args);
};
