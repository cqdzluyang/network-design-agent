// app.js — Frontend logic for Network Design Agent UI

// ── i18n ──────────────────────────────────────────────────

const I18N = {
  zh: {
    pageTitle:        '网络设计 Agent',
    logoText:         '网络设计',
    inputTitle:       '描述你的网络需求',
    inputSubtitle:    'Agent 将自动分析需求、设计拓扑、生成配置并验证连通性',
    inputPlaceholder: '例如：设计一个三层园区网，核心层两台路由器运行OSPF，汇聚层两台交换机，接入层四台交换机，支持VLAN划分...',
    exampleLabel:     '快速示例：',
    example0:         '两路由器OSPF互通',
    example1:         '三层园区网',
    example2:         '双栈BGP边界',
    runBtn:           '开始设计',
    stopBtn:          '停止',
    progressRunning:  'Agent 运行中...',
    progressDone:     '✅ Agent 运行完成',
    progressStopped:  '🛑 已手动停止',
    stepAnalyze:      '需求分析',
    stepDesign:       '拓扑设计',
    stepBuild:        '建拓扑',
    stepConfig:       '生成配置',
    stepTest:         '连通测试',
    stepExplain:      '生成报告',
    panelTopo:        '网络拓扑',
    topoFit:          '还原视图',
    panelConfig:      '设备配置',
    panelReport:      '测试结果 & 解释',
    alertEmpty:       '请输入网络需求',
    sseError:         '❌ SSE连接断开',
    cancelLog:        '🛑 已手动停止运行',
    heartbeatThink:   '✨ 正在推理中，请稍候',
    heartbeatElapsed: '⏱️ 已用时 {s}s',
    noConfigs:        '（无配置）',
    noTests:          '无测试结果',
    noExplanation:    '（无解释）',
  },
  en: {
    pageTitle:        'Network Design Agent',
    logoText:         'Network Design',
    inputTitle:       'Describe Your Network Requirements',
    inputSubtitle:    'Agent will automatically analyze requirements, design topology, generate configs and verify connectivity',
    inputPlaceholder: 'e.g.: Design a three-tier campus network with two core routers running OSPF, two aggregation switches, four access switches with VLAN support...',
    exampleLabel:     'Quick examples:',
    example0:         'Dual Router OSPF',
    example1:         '3-Tier Campus',
    example2:         'Dual-WAN BGP',
    runBtn:           'Start Design',
    stopBtn:          'Stop',
    progressRunning:  'Agent Running...',
    progressDone:     '✅ Agent Completed',
    progressStopped:  '🛑 Manually Stopped',
    stepAnalyze:      'Analyze',
    stepDesign:       'Design',
    stepBuild:        'Build',
    stepConfig:       'Config',
    stepTest:         'Test',
    stepExplain:      'Report',
    panelTopo:        'Network Topology',
    topoFit:          'Reset View',
    panelConfig:      'Device Configs',
    panelReport:      'Test Results & Report',
    alertEmpty:       'Please enter network requirements',
    sseError:         '❌ SSE connection lost',
    cancelLog:        '🛑 Run manually stopped',
    heartbeatThink:   '✨ Thinking, please wait',
    heartbeatElapsed: '⏱️ Elapsed {s}s',
    noConfigs:        '(No configs)',
    noTests:          'No test results',
    noExplanation:    '(No explanation)',
  },
};

let currentLang = 'zh';

function t(key) {
  return (I18N[currentLang] || I18N.zh)[key] || key;
}

function applyLang() {
  document.title = t('pageTitle');
  document.getElementById('htmlRoot').lang = currentLang === 'zh' ? 'zh-CN' : 'en';
  document.getElementById('langToggle').textContent = currentLang === 'zh' ? 'EN' : '中';

  document.querySelectorAll('[data-i18n]').forEach(el => {
    el.textContent = t(el.getAttribute('data-i18n'));
  });
  document.querySelectorAll('[data-i18n-placeholder]').forEach(el => {
    el.placeholder = t(el.getAttribute('data-i18n-placeholder'));
  });

  document.getElementById('progressTitle').textContent = t(progressKey);

  renderLogBox();

  if (!document.getElementById('resultSection').classList.contains('hidden')) {
    renderConfigs(deviceConfigs);
  }
}

function toggleLang() {
  currentLang = currentLang === 'zh' ? 'en' : 'zh';
  applyLang();
}

// ── Log translation patterns (zh→en) ───────────────────────
// Each entry: [regex, string | fn(matchArray) => string]
// Applied only when currentLang === 'en'; unmatched messages pass through.

const LOG_TRANS = [
  // ── analyze ──
  [/🔍 \[Round 1\] 正在分析网络需求\.\.\./, '🔍 [Round 1] Analyzing network requirements...'],
  [/✅ \[Round 1\] 需求分析完成: (.+)/, m => `✅ [Round 1] Analysis done: ${m[1]}`],
  [/⚠️ \[Round 1\] JSON解析失败，重试中\.\.\. \((.+)\)/, m => `⚠️ [Round 1] JSON parse failed, retrying... (${m[1]})`],
  [/✅ \[Round 1\] 需求分析完成（重试成功）/, '✅ [Round 1] Analysis done (retry succeeded)'],
  [/❌ \[Round 1\] 失败: (.+)/, m => `❌ [Round 1] Failed: ${m[1]}`],
  // ── design ──
  [/🗺️ \[Round 2\] 正在查询EVE-NG可用设备模板\.\.\./, '🗺️ [Round 2] Querying EVE-NG device templates...'],
  [/✅ 获取到 (\d+) 个设备模板: (.+)/, m => `✅ Got ${m[1]} device templates: ${m[2]}`],
  [/⚠️ 无法获取EVE-NG模板 \((.+)\), 使用默认模板/, m => `⚠️ Cannot get EVE-NG templates (${m[1]}), using defaults`],
  [/🧠 \[Round 2\] LLM正在设计网络拓扑和IP规划\.\.\./, '🧠 [Round 2] LLM designing topology & IP plan...'],
  [/✅ \[Round 2\] 拓扑设计完成: (\d+) 个节点, (\d+) 条链路/, m => `✅ [Round 2] Topology done: ${m[1]} nodes, ${m[2]} links`],
  [/❌ \[Round 2\] 拓扑设计失败: (.+)/, m => `❌ [Round 2] Topology design failed: ${m[1]}`],
  // ── build_eveng ──
  [/🔧 \[EVE-NG\] 开始在EVE-NG中构建网络拓扑\.\.\./, '🔧 [EVE-NG] Building network topology in EVE-NG...'],
  [/✅ 创建Lab: (.+)/, m => `✅ Lab created: ${m[1]}`],
  [/\s*➕ 添加节点: (.+) \(id=(\S+), template=(.+)\)/, m => `   ➕ Add node: ${m[1]} (id=${m[2]}, template=${m[3]})`],
  [/✅ 节点创建完成 \((\d+) 个\)/, m => `✅ Nodes created (${m[1]})`],
  [/\s*⚠️ 跳过链路 (.+)↔(.+): 节点未找到/, m => `   ⚠️ Skip link ${m[1]}↔${m[2]}: node not found`],
  [/\s*🔗 连线: (.+):(.+) ↔ (.+):(.+)/, m => `   🔗 Link: ${m[1]}:${m[2]} ↔ ${m[3]}:${m[4]}`],
  [/✅ 链路连接完成 \((\d+) 条\)/, m => `✅ Links connected (${m[1]})`],
  [/⏳ 启动所有节点（等待Running状态）\.\.\./, '⏳ Starting all nodes (waiting for Running state)...'],
  [/⏳ 等待IOS启动.+/, '⏳ Waiting for IOS boot (30s)...'],
  [/✅ 所有节点已启动运行/, '✅ All nodes running'],
  [/📋 拓扑构建完成，等待配置推送后启动节点/, '📋 Topology built, waiting for config push before starting nodes'],
  [/❌ \[EVE-NG\] 构建失败: (.+)/, m => `❌ [EVE-NG] Build failed: ${m[1]}`],
  // ── config_gen ──
  [/⚙️ \[Round 3\] LLM正在生成设备配置\.\.\./, '⚙️ [Round 3] LLM generating device configs...'],
  [/✅ \[Round 3\] 配置生成完成: (.+)/, m => `✅ [Round 3] Configs generated: ${m[1]}`],
  [/⚠️ \[Round 3\] JSON解析失败，重试中\.\.\. \((.+)\)/, m => `⚠️ [Round 3] JSON parse failed, retrying... (${m[1]})`],
  [/✅ \[Round 3\] 配置生成完成（重试成功）/, '✅ [Round 3] Configs generated (retry succeeded)'],
  [/❌ \[Round 3\] 配置生成失败: (.+)/, m => `❌ [Round 3] Config generation failed: ${m[1]}`],
  // ── config_push ──
  [/📤 \[配置下发\] 开始向设备推送配置\.\.\./, '📤 [Push] Pushing configs to devices...'],
  [/📤.*开始通过控制台推送配置/, '📤 [Push] Pushing configs via console...'],
  [/\s*⚠️ 跳过 (.+): 节点ID未找到/, m => `   ⚠️ Skip ${m[1]}: node ID not found`],
  [/\s*✅ 配置已推送: (.+) \(node_id=(\S+)\)/, m => `   ✅ Config pushed: ${m[1]} (node_id=${m[2]})`],
  [/\s*✅ 配置已推送: (.+)/, m => `   ✅ Config pushed: ${m[1]}`],
  [/\s*❌ 配置推送失败: (.+)/, m => `   ❌ Config push failed: ${m[1]}`],
  [/\s*⚠️ 跳过 (.+): 无控制台URL/, m => `   ⚠️ Skip ${m[1]}: no console URL`],
  [/🔄 停止节点\.\.\./, '🔄 Stopping nodes...'],
  [/🔄 重启节点以加载配置\.\.\./, '🔄 Restarting nodes to load configs...'],
  [/🔄 启动节点以加载配置\.\.\./, '🔄 Starting nodes to load configs...'],
  [/🔄 启动节点（首次加载配置）\.\.\./, '🔄 Starting nodes (first boot with config)...'],
  [/⏳ 等待节点启动并加载配置\.\.\./, '⏳ Waiting for nodes to boot with configs...'],
  [/⏳ 等待协议收敛 \((\d+)s\)\.\.\./, m => `⏳ Waiting for protocol convergence (${m[1]}s)...`],
  [/⏳ 等待配置生效 \(15s\)\.\.\./, '⏳ Waiting for configs to take effect (15s)...'],
  [/✅ \[配置下发\] 所有配置推送完成/, '✅ [Push] All configs pushed'],
  [/❌ \[配置下发\] 失败: (.+)/, m => `❌ [Push] Failed: ${m[1]}`],
  // ── tester ──
  [/🔬 \[连通测试\] 开始ping连通性测试\.\.\./, '🔬 [Test] Starting ping connectivity tests...'],
  [/⚠️ 没有找到可测试的链路/, '⚠️ No testable links found'],
  [/\s*⚠️ 跳过 (.+): 无控制台URL/, m => `   ⚠️ Skip ${m[1]}: no console URL`],
  [/\s*📡 (.+) → ping (\S+) \((.+)\)/, m => `   📡 ${m[1]} → ping ${m[2]} (${m[3]})`],
  [/\s*✅ (.+) → (.+) \((\S+)\): 成功/, m => `   ✅ ${m[1]} → ${m[2]} (${m[3]}): success`],
  [/\s*❌ (.+) → (.+) \((\S+)\): 失败 — (.+)/, m => `   ❌ ${m[1]} → ${m[2]} (${m[3]}): failed — ${m[4]}`],
  [/\[连通测试\] 结果: ✅ 全部通过 \((\d+) 项测试\)/, m => `[Test] Result: ✅ All passed (${m[1]} tests)`],
  [/\[连通测试\] 结果: ❌ 部分测试失败 \((\d+) 项测试\)/, m => `[Test] Result: ❌ Some tests failed (${m[1]} tests)`],
  [/❌ \[连通测试\] 异常: (.+)/, m => `❌ [Test] Exception: ${m[1]}`],
  // ── fix ──
  [/🔧 \[修复配置\] 第 (\d+) 次尝试 — LLM分析失败原因\.\.\./, m => `🔧 [Fix] Attempt ${m[1]} — LLM analyzing failures...`],
  [/✅ \[修复配置\] 已修正设备: (.+)/, m => `✅ [Fix] Fixed devices: ${m[1]}`],
  [/❌ \[修复配置\] 失败: (.+)/, m => `❌ [Fix] Failed: ${m[1]}`],
  // ── explainer ──
  [/📝 \[Round 5\] 生成最终解释报告\.\.\./, '📝 [Round 5] Generating final report...'],
  [/✅ \[Round 5\] 解释报告生成完成！/, '✅ [Round 5] Report generated!'],
  [/🎉 Agent 运行完成！/, '🎉 Agent completed!'],
  [/❌ \[Round 5\] 报告生成失败: (.+)/, m => `❌ [Round 5] Report generation failed: ${m[1]}`],
];

function translateLog(msg) {
  if (currentLang === 'zh') return msg;
  // Primary: regex pattern matching
  for (const [pattern, replacement] of LOG_TRANS) {
    const m = msg.match(pattern);
    if (m) return typeof replacement === 'function' ? replacement(m) : replacement;
  }
  // Fallback: match on ASCII tags added to Python source messages
  if (msg.includes('[IOS_BOOT]'))
    return '\u23f3 Waiting for IOS boot (30s)...';
  if (msg.includes('[CONSOLE_PUSH]'))
    return '\ud83d\udce4 [Push] Pushing configs via console...';
  if (msg.includes('[CFG_OK]')) {
    const name = msg.split('[CFG_OK]').pop().trim();
    return '   \u2705 Config pushed: ' + name;
  }
  if (msg.includes('[CFG_FAIL]')) {
    const name = msg.split('[CFG_FAIL]').pop().trim();
    return '   \u274c Config push failed: ' + name;
  }
  return msg;
}

// ── Examples ──────────────────────────────────────────────

const EXAMPLES = {
  zh: [
    '设计两台路由器通过串口直连，运行OSPF，互相可以ping通',
    '设计三层园区网：核心层两台路由器（OSPF），汇聚层两台交换机，所有设备互联互通',
    '设计一个双WAN边界路由器，运行BGP与两个ISP建立对等，内部用OSPF',
  ],
  en: [
    'Design two routers connected via serial link running OSPF, able to ping each other',
    'Design a three-tier campus network: two core routers (OSPF), two aggregation switches, all devices interconnected',
    'Design a dual-WAN edge router running BGP with two ISPs, OSPF internally',
  ],
};

function setExample(i) {
  document.getElementById('requirement').value = EXAMPLES[currentLang][i];
}

// ── Helpers ──────────────────────────────────────────────

let logMessages = [];

function _makeLogLine(msg) {
  const translated = translateLog(msg);
  const line = document.createElement('div');
  line.className = 'log-line';
  if (translated.includes('✅') || translated.includes('🎉')) line.classList.add('success');
  if (translated.includes('❌')) line.classList.add('error');
  if (translated.includes('⚠️') || translated.includes('🛑')) line.classList.add('warn');
  line.textContent = translated;
  return line;
}

function renderLogBox() {
  const box = document.getElementById('logBox');
  const wasAtBottom = box.scrollHeight - box.scrollTop <= box.clientHeight + 4;
  box.innerHTML = '';
  logMessages.forEach(msg => box.appendChild(_makeLogLine(msg)));
  if (wasAtBottom) box.scrollTop = box.scrollHeight;
}

function log(msg) {
  logMessages.push(msg);
  const box = document.getElementById('logBox');
  box.appendChild(_makeLogLine(msg));
  box.scrollTop = box.scrollHeight;
}

function setRunning(isRunning) {
  document.getElementById('runBtn').disabled = isRunning;
  document.getElementById('inputSection').style.opacity = isRunning ? '0.6' : '1';
  const stopBtn = document.getElementById('stopBtn');
  if (isRunning) stopBtn.classList.remove('hidden');
  else stopBtn.classList.add('hidden');
}

// ── Pipeline step activation ──────────────────────────────

const STEP_KEYWORDS = {
  'step-analyze': '[Round 1]',
  'step-design':  '[Round 2]',
  'step-build':   '[EVE-NG]',
  'step-config':  '[Round 3]',
  'step-test':    '[连通测试]',
  'step-explain': '[Round 5]',
};

function activatePipelineStep(msg) {
  for (const [id, kw] of Object.entries(STEP_KEYWORDS)) {
    if (msg.includes(kw)) {
      let found = false;
      for (const [sid] of Object.entries(STEP_KEYWORDS)) {
        const s = document.getElementById(sid);
        if (!found) {
          s.classList.remove('active');
          s.classList.add('done');
        }
        if (sid === id) { found = true; s.classList.add('active'); s.classList.remove('done'); }
      }
    }
  }
}

// ── Main run flow ─────────────────────────────────────────

let currentRunId = null;
let progressKey = 'progressRunning';

async function startRun() {
  const req = document.getElementById('requirement').value.trim();
  if (!req) { alert(t('alertEmpty')); return; }

  document.getElementById('progressSection').classList.remove('hidden');
  document.getElementById('resultSection').classList.add('hidden');
  logMessages = [];
  document.getElementById('logBox').innerHTML = '';
  document.getElementById('spinner').className = 'spinner';
  progressKey = 'progressRunning';
  document.getElementById('progressTitle').textContent = t('progressRunning');
  setRunning(true);

  for (const id of Object.keys(STEP_KEYWORDS)) {
    document.getElementById(id).classList.remove('active', 'done');
  }

  const resp = await fetch('/run', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ requirement: req }),
  });
  const { run_id } = await resp.json();
  currentRunId = run_id;

  const es = new EventSource(`/stream/${run_id}`);

  es.addEventListener('log', e => {
    const msg = JSON.parse(e.data);
    _removeHeartbeat();
    log(msg);
    activatePipelineStep(msg);
  });

  es.addEventListener('heartbeat', e => {
    const { elapsed } = JSON.parse(e.data);
    _updateHeartbeat(elapsed);
  });

  es.addEventListener('token', e => {
    const text = JSON.parse(e.data);
    _appendToken(text);
  });

  es.addEventListener('token_end', e => {
    _clearTokens();
  });

  es.addEventListener('done', async e => {
    es.close();
    _removeHeartbeat();
    document.getElementById('spinner').className = 'spinner done';
    progressKey = 'progressDone';
    document.getElementById('progressTitle').textContent = t('progressDone');
    for (const id of Object.keys(STEP_KEYWORDS)) {
      document.getElementById(id).classList.add('done');
    }
    setRunning(false);
    await loadResult(run_id);
  });

  es.addEventListener('cancelled', e => {
    es.close();
    _removeHeartbeat();
    document.getElementById('spinner').className = 'spinner done';
    progressKey = 'progressStopped';
    document.getElementById('progressTitle').textContent = t('progressStopped');
    setRunning(false);
  });

  es.onerror = () => {
    _removeHeartbeat();
    log(t('sseError'));
    es.close();
    setRunning(false);
  };
}

// ── Heartbeat (2 updating lines at bottom of log) ────────────

let _lastElapsed = 0;

function _ensureHeartbeat() {
  const box = document.getElementById('logBox');
  let hb = document.getElementById('heartbeat-block');
  if (!hb) {
    hb = document.createElement('div');
    hb.id = 'heartbeat-block';
    hb.className = 'heartbeat-block';
    hb.innerHTML = '<div class="hb-elapsed"></div><div class="hb-tokens"></div>';
    box.appendChild(hb);
  }
  return hb;
}

function _updateHeartbeat(elapsed) {
  _lastElapsed = elapsed;
  const hb = _ensureHeartbeat();
  const dots = '.'.repeat((elapsed % 3) + 1);
  hb.querySelector('.hb-elapsed').textContent = t('heartbeatThink') + dots + '  ' + t('heartbeatElapsed').replace('{s}', elapsed);
  document.getElementById('logBox').scrollTop = document.getElementById('logBox').scrollHeight;
}

function _appendToken(text) {
  const hb = _ensureHeartbeat();
  const el = hb.querySelector('.hb-tokens');
  el.textContent += text;
  // Keep only last 200 chars to avoid overflow
  if (el.textContent.length > 200) {
    el.textContent = '...' + el.textContent.slice(-180);
  }
  document.getElementById('logBox').scrollTop = document.getElementById('logBox').scrollHeight;
}

function _clearTokens() {
  const hb = document.getElementById('heartbeat-block');
  if (hb) {
    const el = hb.querySelector('.hb-tokens');
    if (el) el.textContent = '';
  }
}

function _removeHeartbeat() {
  const hb = document.getElementById('heartbeat-block');
  if (hb) hb.remove();
}

// ── Stop run ──────────────────────────────────────────────

async function stopRun() {
  if (!currentRunId) return;
  log(t('cancelLog'));
  await fetch(`/cancel/${currentRunId}`, { method: 'POST' });
}

// ── Stop Lab ──────────────────────────────────────────────

async function stopLab() {
  if (!currentRunId) return;
  const btn = document.getElementById('stopLabBtn');
  btn.disabled = true;
  btn.textContent = 'Stopping...';
  try {
    const resp = await fetch(`/stop-lab/${currentRunId}`, { method: 'POST' });
    const data = await resp.json();
    if (resp.ok) {
      btn.textContent = 'Stopped';
      btn.style.borderColor = 'var(--success)';
      btn.style.color = 'var(--success)';
    } else {
      btn.textContent = 'Error';
      alert(data.error || 'Failed to stop lab');
      btn.disabled = false;
    }
  } catch (e) {
    btn.textContent = 'Error';
    btn.disabled = false;
  }
}

// ── Load & render result ──────────────────────────────────

async function loadResult(runId) {
  const resp = await fetch(`/result/${runId}`);
  const data = await resp.json();

  document.getElementById('resultSection').classList.remove('hidden');

  renderTopology(data.topology);
  renderConfigs(data.device_configs);
  renderTests(data.test_results);
  renderExplanation(data.explanation);
}

// ── Cytoscape topology ────────────────────────────────────

let cy = null;

function renderTopology(topology) {
  const nodes = (topology.nodes || []).map(n => ({
    data: { id: n.name, label: n.name, template: n.template },
    position: { x: n.x || 100, y: n.y || 100 },
  }));
  const edges = (topology.links || []).map((l, i) => ({
    data: {
      id: `e${i}`,
      source: l.src_node,
      target: l.dst_node,
      srcIface: l.src_iface,
      dstIface: l.dst_iface,
    },
  }));

  if (cy) cy.destroy();
  cy = cytoscape({
    container: document.getElementById('cy'),
    elements: [...nodes, ...edges],
    style: [
      {
        selector: 'node',
        style: {
          'background-color': '#1f2937',
          'border-color': '#58a6ff',
          'border-width': 2,
          'label': 'data(label)',
          'color': '#e6edf3',
          'font-size': '11px',
          'font-family': 'Inter, sans-serif',
          'text-valign': 'bottom',
          'text-margin-y': 6,
          'width': 44,
          'height': 44,
          'background-image': nodeIcon,
        }
      },
      {
        selector: 'edge',
        style: {
          'line-color': '#30363d',
          'width': 2,
          'curve-style': 'bezier',
          'target-arrow-shape': 'none',
          'label': (ele) => `${ele.data('srcIface')}\n${ele.data('dstIface')}`,
          'font-size': '8px',
          'color': '#8b949e',
          'text-background-color': '#0d1117',
          'text-background-opacity': 0.8,
          'text-background-padding': '2px',
        }
      },
      {
        selector: ':selected',
        style: {
          'border-color': '#7c3aed',
          'line-color': '#7c3aed',
        }
      }
    ],
    layout: { name: 'preset' },
    userZoomingEnabled: true,
    boxSelectionEnabled: false,
  });
}

function fitTopology() {
  if (!cy) return;
  cy.resize();
  cy.zoom(1);
  cy.fit(undefined, 40);
  cy.center();
}

function nodeIcon(node) {
  const tpl = (node.data('template') || '').toLowerCase();
  const color = (tpl.includes('iol') || tpl.includes('cisco') || tpl.includes('vios'))
    ? '#3b82f6' : '#8b5cf6';
  const svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
    + '<rect width="64" height="64" rx="8" fill="#1f2937"/>'
    + '<circle cx="32" cy="32" r="16" fill="' + color + '"/>'
    + '</svg>';
  return 'data:image/svg+xml,' + encodeURIComponent(svg);
}

// ── Configs ───────────────────────────────────────────────

let deviceConfigs = {};

function renderConfigs(configs) {
  deviceConfigs = configs || {};
  const tabs = document.getElementById('configTabs');
  const view = document.getElementById('configView');
  tabs.innerHTML = '';

  const devices = Object.keys(deviceConfigs);
  if (!devices.length) { view.textContent = t('noConfigs'); return; }

  devices.forEach((name, i) => {
    const btn = document.createElement('button');
    btn.className = `config-tab${i === 0 ? ' active' : ''}`;
    btn.textContent = name;
    btn.onclick = () => {
      document.querySelectorAll('.config-tab').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      view.textContent = deviceConfigs[name];
    };
    tabs.appendChild(btn);
  });
  view.textContent = deviceConfigs[devices[0]];
}

// ── Tests ─────────────────────────────────────────────────

function renderTests(results) {
  const container = document.getElementById('testResults');
  if (!results || !results.length) {
    container.innerHTML = `<div style="color:var(--text-muted);padding:12px;font-size:0.85rem">${t('noTests')}</div>`;
    return;
  }
  container.innerHTML = results.map(r => `
    <div class="test-item ${r.success ? 'pass' : 'fail'}">
      <span class="test-badge">${r.success ? '✅' : '❌'}</span>
      <div class="test-info">
        <div class="test-route">${r.src} → ${r.dst} (${r.dst_ip})</div>
        <div class="test-detail">${r.detail || ''}</div>
      </div>
    </div>
  `).join('');
}

// ── Explanation ───────────────────────────────────────────

function renderExplanation(text) {
  const el = document.getElementById('explanation');
  el.innerHTML = marked.parse(text || t('noExplanation'));
}
