const fs = require("fs");

const html = fs.readFileSync(0, "utf8");
const start = html.indexOf("window.__NUXT__=");
if (start < 0) {
  console.error("NUXT payload not found");
  process.exit(1);
}

const end = html.indexOf("</script>", start);
if (end < 0) {
  console.error("NUXT payload end marker not found");
  process.exit(1);
}

const code = html.slice(start, end).trim();
const window = {};

try {
  eval(code);
} catch (error) {
  console.error(`Failed to eval NUXT payload: ${error.message}`);
  process.exit(1);
}

process.stdout.write(JSON.stringify(window.__NUXT__));
