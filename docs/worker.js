const base = 'https://cdn.jsdelivr.net/pyodide/v0.27.7/full/';
async function boot() {
  importScripts(base + 'pyodide.js');
  const py = await loadPyodide({indexURL:base});
  for (const file of ['engine.py','game.py']) {
    const response = await fetch(file);
    if (!response.ok) throw Error('Could not load ' + file);
    py.FS.writeFile(file, await response.text());
  }
  py.runPython("import sys; sys.path.insert(0, '.'); from game import Match");
  return py;
}
let runtime;
onmessage = async ({data}) => {
  try {
    const py = await (runtime ??= boot());
    let result;
    if (data.type === 'start') {
      py.globals.set('mode',data.mode);
      py.globals.set('level',data.level);
      result = py.runPython('match = Match(mode, level)\nmatch.view()');
    } else {
      py.globals.set('column',data.col);
      result = py.runPython('match.play(column)');
    }
    postMessage(JSON.parse(result));
  } catch (error) { postMessage({error:String(error)}); }
};
