#!/usr/bin/env node
/**
 * Memory Consolidator v3
 * 读取近 N 天的每日记忆，提炼关键决策，更新到对应文件。
 */

const fs = require('fs');
const path = require('path');
const os = require('os');

const MEMORY_ROOT = path.join(os.homedir(), '.openclaw', 'workspace', 'memory');
const WORKSPACE   = path.join(os.homedir(), '.openclaw', 'workspace');
const DAYS        = parseInt(process.argv[2] || '3', 10);
const DRY_RUN     = process.argv.includes('--dry-run');

const PROJECTS = {
  titan:      { tag: 'titan',         dir: 'projects/titan',              label: '泰坦报表系统' },
  stock:      { tag: 'stock',          dir: 'projects/stock-analysis',    label: '股票分析' },
  sq:         { tag: 'stock-quant',    dir: 'projects/stock-quant',      label: '量化交易' },
  viral:      { tag: 'viral',          dir: 'projects/viral-video-clone', label: '爆款视频' },
  vless:      { tag: 'vless',          dir: 'projects/vless-proxy',      label: 'VLESS 代理' },
  openclaw:   { tag: 'openclaw',       dir: null,                        label: 'OpenClaw 管理' },
  agent:      { tag: 'agent',         dir: null,                        label: '专家 Agent' },
};

const SYSTEM_KW = /插件|渠道|gateway|重启|配置变更|版本升级|架构|skill|技能|安装|迁移|bug|error|修复/;
const TODO_KW   = /待办|todo|阻塞|等待|pending|block|应该|需要做|还没/;

function getDailyFiles(days) {
  const files = [];
  for (let i = 1; i <= days; i++) {
    const d = new Date();
    d.setDate(d.getDate() - i);
    const fp = path.join(MEMORY_ROOT, d.toISOString().slice(0, 10) + '.md');
    if (fs.existsSync(fp)) files.push(fp);
  }
  return files;
}

function detectProject(line) {
  const lo = line.toLowerCase();
  for (const [k, p] of Object.entries(PROJECTS)) {
    if (lo.includes(p.tag)) return k;
  }
  return null;
}

function parseFiles(files) {
  return files.map(fp => {
    const raw = fs.readFileSync(fp, 'utf8');
    const date = path.basename(fp, '.md');
    const lines = raw.split('\n').filter(l => l.trim() && !l.startsWith('#') && l.length > 10);
    return { date, lines, raw };
  });
}

function extract(content) {
  const r = { system: [], todos: [], projects: {} };
  for (const { date, lines } of content) {
    for (const line of lines) {
      if (SYSTEM_KW.test(line)) r.system.push({ date, text: line.trim() });
      if (TODO_KW.test(line))   r.todos.push({ date, text: line.trim() });
      const pj = detectProject(line);
      if (pj) {
        if (!r.projects[pj]) r.projects[pj] = [];
        r.projects[pj].push({ date, text: line.trim() });
      }
    }
  }
  return r;
}

function ensureDir(rd) {
  if (!rd) return;
  const fp = path.join(MEMORY_ROOT, rd);
  if (!fs.existsSync(fp)) fs.mkdirSync(fp, { recursive: true });
}

function updateProjectReadme(projectKey, project, entries) {
  if (!project.dir || entries.length === 0) return;
  const fp = path.join(MEMORY_ROOT, project.dir, 'README.md');
  const today = new Date().toISOString().slice(0, 10);

  // 提取现有 README 中 --- 分隔符之后的内容（原始文档，保留）
  let below = '';
  if (fs.existsSync(fp)) {
    const existing = fs.readFileSync(fp, 'utf8');
    // 只在 "两个空行 + --- + 一个空行" 模式时切分
    const mm = existing.match(/\n\n---\n([\s\S]*)$/);
    if (mm) below = mm[1];
  }

  // 新动态行（最多5条）
  const newRows = entries.slice(0, 5).map(e =>
    '| ' + e.date + ' | ' + e.text.replace(/\|/g, '｜').slice(0, 120) + ' |'
  );

  let content = '# ' + project.label + '\n\n> 最后更新: ' + today + '\n\n## 最近动态\n\n| 日期 | 记录 |\n|------|------|\n' + newRows.join('\n') + '\n';

  if (below) {
    content += '\n---\n\n' + below;
  }

  if (DRY_RUN) { console.log('[DRY] Would write: ' + fp); return; }
  ensureDir(path.dirname(project.dir));
  fs.writeFileSync(fp, content, 'utf8');
  console.log('Updated: ' + project.dir + '/README.md');
}

function updateTODOMD(todos) {
  if (todos.length === 0) { console.log('No todos to add.'); return; }
  const fp = path.join(WORKSPACE, 'TODO.md');
  const today = new Date().toISOString().slice(0, 10);

  let existing = fs.existsSync(fp) ? fs.readFileSync(fp, 'utf8') : '';

  // 已有 discovered 区块中的条目（按日期+前50字去重）
  const existingItems = (existing.match(/^\- \[ \] \[\d{4}-\d{2}-\d{2}\].*/gm) || []);
  const seenKeys = new Set(existingItems.map(l => l.slice(7, 57)));

  const newItems = todos.filter(t => {
    const key = t.date + t.text.slice(0, 50);
    return !seenKeys.has(key);
  });

  if (newItems.length === 0) { console.log('No new todos to add.'); return; }

  const section = '\n## 从记忆中发现的待办\n\n' +
    newItems.map(t => '- [ ] [' + t.date + '] ' + t.text.replace(/\|/g, '｜').trim().slice(0, 150)).join('\n') + '\n';

  if (existing.includes('## 从记忆中发现的待办')) {
    existing = existing.replace(/## 从记忆中发现的待办\n\n[\s\S]*/, section.trim());
  } else {
    existing = existing + section;
  }

  if (DRY_RUN) { console.log('[DRY] Would write: ' + fp); return; }
  fs.writeFileSync(fp, existing, 'utf8');
  console.log('Updated: TODO.md (' + newItems.length + ' new items)');
}

function updateMEMORYSystem(decisions) {
  if (decisions.system.length === 0) return;
  const fp = path.join(WORKSPACE, 'MEMORY.md');
  if (!fs.existsSync(fp)) return;
  const today = new Date().toISOString().slice(0, 10);
  const existing = fs.readFileSync(fp, 'utf8');

  // 去重：检查是否已有今日的 "系统更新 (YYYY-MM-DD)" 章节
  const datePattern = new RegExp('### 系统更新 \\(' + today + '\\)');
  if (datePattern.test(existing)) {
    console.log('MEMORY.md: today section already exists, skip.');
    return;
  }

  const newItems = decisions.system.slice(0, 5).map(s =>
    '- [' + s.date + '] ' + s.text.replace(/\|/g, '｜').trim().slice(0, 150)
  ).join('\n');

  const newSection = '\n### 系统更新 (' + today + ')\n\n' + newItems + '\n';
  const content = existing + newSection;

  if (DRY_RUN) { console.log('[DRY] Would write: ' + fp); return; }
  fs.writeFileSync(fp, content, 'utf8');
  console.log('Updated: MEMORY.md (' + decisions.system.length + ' items)');
}

function run() {
  console.log('\nMemory Consolidator v3 | last ' + DAYS + ' days | ' + (DRY_RUN ? 'DRY-RUN' : 'LIVE') + '\n');

  const files = getDailyFiles(DAYS);
  if (files.length === 0) { console.log('No daily log files.'); return; }
  console.log('Files: ' + files.map(f => path.basename(f)).join(', ') + '\n');

  const content  = parseFiles(files);
  const decisions = extract(content);

  console.log('--- Extracted ---');
  console.log('  System:   ' + decisions.system.length);
  console.log('  Todos:    ' + decisions.todos.length);
  for (const [k, v] of Object.entries(decisions.projects)) {
    console.log('  ' + k + ':    ' + v.length);
  }
  console.log('');

  for (const [k, p] of Object.entries(PROJECTS)) {
    if (decisions.projects[k]) updateProjectReadme(k, p, decisions.projects[k]);
  }
  updateTODOMD(decisions.todos);
  updateMEMORYSystem(decisions);

  console.log('\nDone.\n');
}

run();
