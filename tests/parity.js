// stdin: JSON list of texts -> stdout: JSON list of scan results
const fs = require("fs"), path = require("path"), root = path.join(__dirname, "..");
const read = f => JSON.parse(fs.readFileSync(path.join(root, "injguard", f), "utf8"));
const { InjectionGuard } = require(path.join(root, "docs", "guard.js"));
const guard = new InjectionGuard(read("rules.json"), read("model.json"));
const texts = JSON.parse(fs.readFileSync(0, "utf8"));
process.stdout.write(JSON.stringify(texts.map(t => guard.scan(t))));
