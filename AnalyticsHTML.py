ANALYTICS_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Heartbeat Analytics</title>
  <style>
    * {
      box-sizing: border-box;
    }

    :root {
      --bg: #0f0f0f;
      --bg-card: #1a1a1a;
      --text: #eaeaea;
      --muted: #777;
      --accent: #00d4aa;
      --border: #2a2a2a;
      --radius: 8px;
    }

    html, body {
      height: 100%;
      margin: 0;
      overflow: hidden;
      background: var(--bg);
      color: var(--text);
      font-family: system-ui, -apple-system, Segoe UI, Roboto, Ubuntu, Cantarell, sans-serif;
    }

    body {
      display: flex;
      flex-direction: column;
    }

    header {
      flex: 0 0 auto;
      padding: 0.65rem 1rem;
      background: var(--bg-card);
      border-bottom: 1px solid var(--border);
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 1rem;
      flex-wrap: wrap;
    }

    header a {
      color: var(--accent);
      text-decoration: none;
      font-size: 0.9rem;
    }

    .toolbar {
      display: flex;
      gap: 0.5rem;
      align-items: center;
      flex-wrap: wrap;
    }

    select, button {
      background: #222;
      color: #fff;
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 0.45rem 0.8rem;
      font-size: 0.9rem;
      cursor: pointer;
    }

    button.primary {
      background: var(--accent);
      color: #000;
      border: none;
      font-weight: 600;
    }

    button:disabled {
      opacity: 0.6;
      cursor: default;
    }

    .main {
      flex: 1 1 auto;
      min-height: 0;
      display: grid;
      grid-template-rows: minmax(0, 1fr) minmax(0, 1fr);
    }

    textarea {
      width: 100%;
      height: 100%;
      min-height: 0;
      background: #111;
      color: #eaeaea;
      border: none;
      border-bottom: 1px solid var(--border);
      padding: 0.9rem;
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 0.95rem;
      line-height: 1.45;
      resize: none;
      outline: none;
      overflow: auto;
      white-space: pre;
    }

    #output {
      width: 100%;
      height: 100%;
      min-height: 0;
      margin: 0;
      padding: 0.9rem;
      overflow: auto;
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 0.9rem;
      line-height: 1.4;
      white-space: pre-wrap;
    }

    .muted {
      color: var(--muted);
      font-size: 0.85rem;
    }
  </style>

  <script src="https://cdn.jsdelivr.net/pyodide/v0.25.1/full/pyodide.js"></script>
</head>
<body>
  <header>
    <div>
      <strong>Heartbeat Analytics</strong>
      <span class="muted">— editable Python environment</span>
    </div>
    <div class="toolbar">
      <a href="/dashboard">← Back to dashboard</a>
      <select id="exampleSel">
        <option value="load">Load data</option>
        <option value="summary">Summary stats</option>
        <option value="cpu">CPU stats</option>
        <option value="mem">Memory % stats</option>
        <option value="dsk">Storage % stats</option>
        <option value="daily">Daily averages</option>
      </select>
      <button id="insertBtn">Insert example</button>
      <button id="runBtn" class="primary">Run</button>
    </div>
<button id="downloadCsvBtn" type="button"
        style="padding:.5rem .9rem;background:#00d4aa;color:#000;border:none;border-radius:8px;cursor:pointer;">
  ⬇️ Download CSV
</button>
  </header>
	
  <div class="main">
    <textarea id="code" spellcheck="false"></textarea>
    <pre id="output">Click “Run” to execute the Python code above.</pre>
  </div>

  <script>
    const codeEl = document.getElementById('code');
    const outEl = document.getElementById('output');
    const runBtn = document.getElementById('runBtn');
    const insertBtn = document.getElementById('insertBtn');
    const exampleSel = document.getElementById('exampleSel');

    const SETUP_CODE = `
import io
from js import localStorage, location
from pyodide.http import pyfetch

async def _response_text(resp):
    text = getattr(resp, 'text', None)
    if callable(text):
        out = text()
        if hasattr(out, '__await__'):
            out = await out
        return out
    if text is not None:
        return text

    body = getattr(resp, 'body', None)
    if body is not None:
        if isinstance(body, bytes):
            return body.decode()
        return str(body)

    return str(resp)

async def load_heartbeats(limit=5000):
    token = localStorage.getItem('hb_token') or localStorage.getItem('token')
    if not token:
        raise RuntimeError('Not logged in. Sign in on /dashboard first.')

    headers = {'Authorization': 'Bearer ' + token}
    url = location.origin + '/api/analytics/heartbeats.csv?limit=' + str(limit)

    resp = await pyfetch(url, headers=headers)

    if resp.status != 200:
        raise RuntimeError('Failed to load heartbeat data: HTTP ' + str(resp.status))

    csv_text = await _response_text(resp)

    import pandas as pd
    df = pd.read_csv(io.StringIO(csv_text))
    df['SysTime'] = pd.to_datetime(df['SysTime'])
    return df.sort_values('SysTime').reset_index(drop=True)
`;

    const EXAMPLES = {
      load: `
df = await load_heartbeats(5000)

print('Loaded', str(df.shape[0]), 'rows')
print('Metrics:', df['Metric'].unique().tolist())
print()
print(df.head(10).to_string())
`,

      summary: `
try:
    df
except NameError:
    df = await load_heartbeats(5000)

print('Rows:', str(df.shape[0]))
print()
print(df['Metric'].value_counts().to_string())
print()

summary = df.groupby(['CompID', 'CompName', 'Metric'])['Value'].agg(['count', 'min', 'max', 'mean'])
print(summary.to_string())
`,

      cpu: `
try:
    df
except NameError:
    df = await load_heartbeats(5000)

cpu = df[df['Metric'] == 'CPU'].copy()

if cpu.empty:
    print('No CPU data loaded.')
else:
    stats = cpu.groupby(['CompID', 'CompName'])['Value'].describe()
    print(stats.to_string())
`,

      mem: `
try:
    df
except NameError:
    df = await load_heartbeats(5000)

mem = df[df['Metric'] == 'MEM_PCT'].copy()

if mem.empty:
    print('No MEM_PCT data loaded.')
else:
    stats = mem.groupby(['CompID', 'CompName'])['Value'].describe()
    print(stats.to_string())
`,

      dsk: `
try:
    df
except NameError:
    df = await load_heartbeats(5000)

dsk = df[df['Metric'] == 'DSK_PCT'].copy()

if dsk.empty:
    print('No DSK_PCT data loaded.')
else:
    stats = dsk.groupby(['CompID', 'CompName'])['Value'].describe()
    print(stats.to_string())
`,

      daily: `
try:
    df
except NameError:
    df = await load_heartbeats(5000)

tmp = df[df['Metric'].isin(['CPU', 'MEM_PCT', 'DSK_PCT'])].copy()

if tmp.empty:
    print('No data available for daily averages.')
else:
    tmp['Date'] = tmp['SysTime'].dt.date
    daily = tmp.groupby(['Date', 'CompID', 'Metric'])['Value'].mean().reset_index()
    print(daily.head(30).to_string())
`
    };

    let pyodide = null;

    function appendOutput(text, isError = false) {
      const div = document.createElement('div');
      div.textContent = text;
      if (isError) div.style.color = '#ff7b7b';
      outEl.appendChild(div);
      outEl.scrollTop = outEl.scrollHeight;
    }

    async function getPyodide() {
      if (!pyodide) {
        pyodide = await loadPyodide();
        pyodide.setStdout({ batched: (text) => appendOutput(text) });
        pyodide.setStderr({ batched: (text) => appendOutput(text, true) });
        await pyodide.loadPackage(['pandas']);
        await pyodide.runPythonAsync(SETUP_CODE);
      }
      return pyodide;
    }

    async function runCode() {
      runBtn.disabled = true;
      runBtn.textContent = 'Running...';
      outEl.innerHTML = '';

      try {
        const p = await getPyodide();
        const result = await p.runPythonAsync(codeEl.value);

        if (result !== undefined && result !== null) {
          appendOutput(String(result));
        } else {
          appendOutput('(no output)');
        }
      } catch (err) {
        appendOutput(String(err), true);
      } finally {
        runBtn.disabled = false;
        runBtn.textContent = 'Run';
      }
    }

    function insertExample() {
      const key = exampleSel.value;
      if (EXAMPLES[key]) {
        codeEl.value = EXAMPLES[key];
      }
    }

    runBtn.addEventListener('click', runCode);
    insertBtn.addEventListener('click', insertExample);

    codeEl.addEventListener('keydown', (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
        e.preventDefault();
        runCode();
      }
    });

    codeEl.value = EXAMPLES.load;
	document.getElementById("downloadCsvBtn").addEventListener("click", async () => {
  const btn = document.getElementById("downloadCsvBtn");
  const oldText = btn.textContent;

  btn.textContent = "Downloading...";
  btn.disabled = true;

  try {
    const token =
      localStorage.getItem("hb_token") ||
      localStorage.getItem("token") ||
      "";

    const res = await fetch("/api/analytics/heartbeats.csv?limit=20000", {
      headers: token ? { "Authorization": "Bearer " + token } : {}
    });

    if (!res.ok) {
      throw new Error("HTTP " + res.status);
    }

    const blob = await res.blob();
    const url = URL.createObjectURL(blob);

    const a = document.createElement("a");
    a.href = url;
    a.download = "analytics-heartbeats.csv";
    document.body.appendChild(a);
    a.click();
    a.remove();

    URL.revokeObjectURL(url);
  } catch (err) {
    alert("CSV download failed: " + err.message);
  } finally {
    btn.textContent = oldText;
    btn.disabled = false;
  }
});
</script>
</body>
</html>
"""



