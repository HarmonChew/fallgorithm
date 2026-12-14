// Build a single offline HTML file. Run with Node and the exact packages in REPRODUCE.md.
const fs = require('node:fs');
const path = require('node:path');
const { marked } = require('marked');
const root = path.resolve(__dirname, '..');
const read = rel => fs.readFileSync(path.join(root, rel), 'utf8');
const dataUrl = (rel, mime) =>
  'data:' + mime + ';base64,' + fs.readFileSync(path.join(root, rel)).toString('base64');
const bulma = path.dirname(require.resolve('bulma/package.json'));
const css = fs.readFileSync(path.join(bulma, 'css/bulma.min.css'), 'utf8');
const notice = fs.readFileSync(path.join(bulma, 'LICENSE'), 'utf8');
const content = marked.parse(read('docs/content.md'))
  .replace(/href="(static\/data\/comparison-\d+hz.csv)"/g, (_, file) =>
    'download="' + path.basename(file) + '" href="' + dataUrl('docs/' + file, 'text/csv') + '"');
const js = name => read('docs/static/js/' + name);
const render = js('render.js').replace(/  let md;[\s\S]*?tmp.innerHTML = marked.parse\(md\);/,
  () => "  const tmp = document.createElement('div');\n  tmp.innerHTML = " + JSON.stringify(content) + ";");
const charts = js('charts.js').replace("await fetch('static/data/summary.json').then((r) => r.json())",
  () => read('docs/static/data/summary.json'));
const engine = js('engine/arena.mjs').replace('export default Module;', 'const createModule = Module;');
const replay = js('replay.js').replace("import createModule from './engine/arena.mjs';", () => engine)
  .replace("fetch('static/data/games.json').then((r) => r.json())", () => read('docs/static/data/games.json'));
const script = (code, type = '') => '<script' + type + '>' + code.replace(/<\/script/gi, '<\\/script') + '</script>';
const html = read('docs/index.html')
  .replace(' &middot; <a href="Fallgorithm.pdf">PDF</a>', '')
  .replace(/  <link [^>]+>\s*/g, '')
  .replace(/<link [^>]+>/g, '')
  .replace(/<span class="icon">.*?<\/span>/g, '')
  .replace('</head>', () => '<!--\n' + notice + '\n' + read('LICENSES/Block-Stack-MIT.txt') +
    '\n--><style>' + css + '\n' + read('docs/static/css/index.css') + '</style></head>')
  .replace(/<script src=[\s\S]*?<\/body>/, () => script(render) + script(charts) +
    script(replay, ' type="module"') + '</body>');
if (!process.argv[2]) throw new Error('Pass the output HTML path');
fs.writeFileSync(process.argv[2], html);
