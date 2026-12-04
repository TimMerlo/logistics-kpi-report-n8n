# Generates n8n/Weekly_KPI_Report_workflow.json (ASCII-only JSON, safe to copy/paste anywhere)
import json, uuid

BUILD_REPORT = r'''
// Weekly KPI numbers come from SQL (views weekly_kpi, lane_kpi). This node only compares weeks.
const weeks = $('Get weekly KPI').all().map(i => i.json).sort((a, b) => a.week_start.localeCompare(b.week_start));
const lanes = $input.all().map(i => i.json);
if (weeks.length < 2) throw new Error('Need at least 2 weeks of data in weekly_kpi');
const cur = weeks[weeks.length - 1], prev = weeks[weeks.length - 2];
const n = v => Number(v);
const d = (a, b, dec = 1) => +(n(a) - n(b)).toFixed(dec);

const laneNow = lanes.filter(l => l.week_start === cur.week_start);
const lanePrev = Object.fromEntries(lanes.filter(l => l.week_start === prev.week_start).map(l => [l.lane, l]));
const laneChanges = laneNow
  .filter(l => lanePrev[l.lane] && n(l.shipments) >= 3 && n(lanePrev[l.lane].shipments) >= 3)
  .map(l => ({ lane: l.lane, on_time_pct: n(l.on_time_pct), change_pts: d(l.on_time_pct, lanePrev[l.lane].on_time_pct), shipments: n(l.shipments) }))
  .sort((a, b) => a.change_pts - b.change_pts);

const facts = {
  week_start: cur.week_start,
  shipments: n(cur.shipments), shipments_change: n(cur.shipments) - n(prev.shipments),
  on_time_pct: n(cur.on_time_pct), on_time_change_pts: d(cur.on_time_pct, prev.on_time_pct),
  avg_transit_days: n(cur.avg_transit_days), transit_change_days: d(cur.avg_transit_days, prev.avg_transit_days),
  cost_per_kg_usd: n(cur.cost_per_kg), cost_per_kg_change_usd: d(cur.cost_per_kg, prev.cost_per_kg, 2),
  worst_lane: laneChanges[0] || null,                       // biggest drop vs. last week
  best_lane: laneChanges.length > 1 ? laneChanges[laneChanges.length - 1] : null,   // biggest gain
  lowest_lane: laneChanges.length ? [...laneChanges].sort((a, b) => a.on_time_pct - b.on_time_pct)[0] : null,   // lowest on-time %
};

const sign = v => (v > 0 ? '+' : '') + v;
let fallback = `On-time rate was ${facts.on_time_pct}% (${sign(facts.on_time_change_pts)} pts vs. last week) on ${facts.shipments} shipments.`;
if (facts.worst_lane && facts.worst_lane.change_pts < 0)
  fallback += ` Biggest drop: ${facts.worst_lane.lane} at ${facts.worst_lane.on_time_pct}% (${sign(facts.worst_lane.change_pts)} pts).`;

const prompt =
  'You are a logistics analyst. Write a weekly summary for the operations manager in at most 3 short sentences, plain text, no markdown. ' +
  'Use ONLY the numbers in this JSON. Do not invent causes, customers or numbers. Mention the on-time rate change, the lane with the biggest drop (worst_lane) if its change is negative, and the lane with the lowest on-time % (lowest_lane).\n\n' +
  JSON.stringify(facts);

return [{ json: {
  facts, fallback_summary: fallback, weeks,
  llm_body: { model: 'claude-haiku-5-5', max_tokens: 2000, messages: [{ role: 'user', content: prompt }] },
} }];
'''

COMPOSE = r'''
// Build the Telegram message. If the LLM call failed, use the template summary (the report is never empty).
const rep = $('Build report').first().json;
const f = rep.facts;
const resp = $input.first().json;
// use the text block only if Claude finished; a reply cut off by max_tokens would end mid-sentence
const llm = resp.stop_reason === 'max_tokens' ? undefined : ((resp.content || []).find(b => b.type === 'text') || {}).text;
const summary = (llm && llm.trim()) || rep.fallback_summary;
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const sign = v => (v > 0 ? '+' : '') + v;

const lines = [
  `<b>Weekly logistics KPI report</b> - week of ${f.week_start}`,
  '',
  esc(summary),
  '',
  `Shipments: <b>${f.shipments}</b> (${sign(f.shipments_change)})`,
  `On-time: <b>${f.on_time_pct}%</b> (${sign(f.on_time_change_pts)} pts)`,
  `Avg transit: <b>${f.avg_transit_days} days</b> (${sign(f.transit_change_days)})`,
  `Cost per kg: <b>USD ${f.cost_per_kg_usd}</b> (${sign(f.cost_per_kg_change_usd)})`,
];
if (f.lowest_lane) lines.push(`Lowest on-time lane: <b>${esc(f.lowest_lane.lane)}</b> ${f.lowest_lane.on_time_pct}% (${sign(f.lowest_lane.change_pts)} pts vs. last week)`);
if (f.worst_lane && f.worst_lane.change_pts < 0) lines.push(`Biggest drop: <b>${esc(f.worst_lane.lane)}</b> ${f.worst_lane.on_time_pct}% (${sign(f.worst_lane.change_pts)} pts)`);
if (f.best_lane && f.best_lane.change_pts > 0) lines.push(`Biggest gain: <b>${esc(f.best_lane.lane)}</b> ${f.best_lane.on_time_pct}% (${sign(f.best_lane.change_pts)} pts)`);
lines.push('', llm ? 'Summary written by Claude from the SQL numbers above.' : 'Summary from template (LLM unavailable).');

const cfg = { type: 'line',
  data: { labels: rep.weeks.map(w => w.week_start.slice(5)),
          datasets: [{ label: 'On-time %', data: rep.weeks.map(w => Number(w.on_time_pct)), borderColor: '#1a73e8', fill: false }] },
  options: { title: { display: true, text: 'On-time % by week' } } };
const chart_url = 'https://quickchart.io/chart?w=700&h=350&c=' + encodeURIComponent(JSON.stringify(cfg));
return [{ json: { text: lines.join('\n'), chart_url, used_llm: !!llm } }];
'''

def nid(): return str(uuid.uuid4())
def http(name, pos, url, cred, **extra):
    p = {'method': 'GET', 'url': url, 'authentication': 'predefinedCredentialType', 'nodeCredentialType': cred, 'options': {}}
    p.update(extra)
    return {'parameters': p, 'id': nid(), 'name': name, 'type': 'n8n-nodes-base.httpRequest', 'typeVersion': 4.2, 'position': pos}

nodes = [
 {'parameters': {'rule': {'interval': [{'field': 'weeks', 'triggerAtDay': [1], 'triggerAtHour': 8}]}}, 'id': nid(),
  'name': 'Every Monday 08:00', 'type': 'n8n-nodes-base.scheduleTrigger', 'typeVersion': 1.2, 'position': [0, -120]},
 {'parameters': {}, 'id': nid(), 'name': 'Run now (demo)', 'type': 'n8n-nodes-base.manualTrigger', 'typeVersion': 1, 'position': [0, 100]},
 {'parameters': {'assignments': {'assignments': [
     {'id': nid(), 'name': 'supabase_url', 'value': 'https://YOUR-PROJECT-REF.supabase.co', 'type': 'string'},
     {'id': nid(), 'name': 'telegram_chat_id', 'value': 'YOUR_TELEGRAM_CHAT_ID', 'type': 'string'}]}, 'options': {}},
  'id': nid(), 'name': 'Config (edit me)', 'type': 'n8n-nodes-base.set', 'typeVersion': 3.4, 'position': [240, 0],
  'notes': 'Put your Supabase project URL and your Telegram chat id here.'},
 http('Get weekly KPI', [480, 0], "={{ $('Config (edit me)').first().json.supabase_url }}/rest/v1/weekly_kpi?select=*&order=week_start.desc&limit=12", 'supabaseApi'),
 http('Get lane KPI', [720, 0], "={{ $('Config (edit me)').first().json.supabase_url }}/rest/v1/lane_kpi?select=*&order=week_start.desc&limit=12", 'supabaseApi'),
 {'parameters': {'jsCode': BUILD_REPORT.strip()}, 'id': nid(), 'name': 'Build report', 'type': 'n8n-nodes-base.code', 'typeVersion': 2, 'position': [960, 0]},
 http('Ask Claude', [1200, 0], 'https://api.anthropic.com/v1/messages', 'anthropicApi', method='POST',
      sendHeaders=True, headerParameters={'parameters': [{'name': 'anthropic-version', 'value': '2023-06-01'}]},
      sendBody=True, specifyBody='json', jsonBody='={{ JSON.stringify($json.llm_body) }}'),
 {'parameters': {'jsCode': COMPOSE.strip()}, 'id': nid(), 'name': 'Compose message', 'type': 'n8n-nodes-base.code', 'typeVersion': 2, 'position': [1440, 0]},
 {'parameters': {'resource': 'message', 'operation': 'sendMessage', 'chatId': "={{ $('Config (edit me)').first().json.telegram_chat_id }}",
                 'text': '={{ $json.text }}', 'additionalFields': {'parse_mode': 'HTML', 'appendAttribution': False}},
  'id': nid(), 'name': 'Send report (Telegram)', 'type': 'n8n-nodes-base.telegram', 'typeVersion': 1.2, 'position': [1680, -100]},
 {'parameters': {'resource': 'message', 'operation': 'sendPhoto', 'chatId': "={{ $('Config (edit me)').first().json.telegram_chat_id }}",
                 'binaryData': False, 'file': '={{ $json.chart_url }}', 'additionalFields': {}},
  'id': nid(), 'name': 'Send chart (Telegram)', 'type': 'n8n-nodes-base.telegram', 'typeVersion': 1.2, 'position': [1680, 100]},
]
by = {n['name']: n for n in nodes}
by['Get lane KPI']['executeOnce'] = True          # weekly KPI returns 12 items: run the next query only once
by['Ask Claude']['onError'] = 'continueRegularOutput'   # LLM down -> template summary
by['Ask Claude']['retryOnFail'] = True
for name in ['Send report (Telegram)', 'Send chart (Telegram)', 'Get weekly KPI', 'Get lane KPI']:
    by[name]['retryOnFail'] = True          # network hiccups happen: retry 3 times, 3 s apart
    by[name]['maxTries'] = 3
    by[name]['waitBetweenTries'] = 3000

def c(a, *bs): return {a: {'main': [[{'node': b, 'type': 'main', 'index': 0} for b in bs]]}}
conn = {}
for a, bs in [('Every Monday 08:00', ['Config (edit me)']), ('Run now (demo)', ['Config (edit me)']),
              ('Config (edit me)', ['Get weekly KPI']), ('Get weekly KPI', ['Get lane KPI']), ('Get lane KPI', ['Build report']),
              ('Build report', ['Ask Claude']), ('Ask Claude', ['Compose message']),
              ('Compose message', ['Send report (Telegram)', 'Send chart (Telegram)'])]:
    conn.update(c(a, *bs))

wf = {'name': 'Weekly Logistics KPI Report', 'id': 'KPIweeklyReport01', 'nodes': nodes, 'connections': conn,
      'settings': {'executionOrder': 'v1'}, 'active': False}
open('n8n/Weekly_KPI_Report_workflow.json', 'w').write(json.dumps(wf, indent=2, ensure_ascii=True))
print('written', len(nodes), 'nodes')
