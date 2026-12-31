'use strict';
// All remote text is rendered as text. Only validated HTTP links leave the dashboard.
const $ = (sel, root=document) => root.querySelector(sel);
const all = (sel, root=document) => [...root.querySelectorAll(sel)];
const productName = $('#productName').textContent;
const esc = value => String(value ?? '').replace(/[&<>"']/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const paths = {
  browser:'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0 M3 12h18 M12 3c6 5 6 13 0 18-6-5-6-13 0-18z',
  context:'M3 4h14a2 2 0 0 1 2 2v8H9l-5 4v-4H3z M8 8h6M8 11h4 M11 17h5l4 3v-3h2V9',
  upload:'M4 15v5h16v-5M12 16V3M7 8l5-5 5 5',
  lock:'M5 10h14v11H5z M8 10V7a4 4 0 0 1 8 0v3 M12 14v3',
  copy:'M8 8h12v13H8z M15 5V3H3v13h2',
  remove:'M4 6h16 M9 6V3h6v3 M6 6l1 15h10l1-15 M10 10v7 M14 10v7',
  signals:'M4.5 19.5a10 10 0 1 1 15 0 M7.5 16a6 6 0 1 1 9 0 M12 12l6-7 M12 10a2 2 0 1 1-.01 0 M12 15v6',
  insights:'M3 3v18h18M7 16l4-5 4 2 6-8 M16 5h5v5',
  spark:'M14 3l2.5 6.5L23 12l-6.5 2.5L14 21l-2.5-6.5L5 12l6.5-2.5L14 3 M5 2v5M2.5 4.5h5',
  heart:'M20 5a5.4 5.4 0 0 0-8 1 5.4 5.4 0 0 0-8-1C.5 8 2 12 4 14l8 7 8-7c2-2 3.5-6 0-9z',
  sun:'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0 M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5M17.5 17.5L19 19M5 19l1.5-1.5M17.5 6.5L19 5',
  moon:'M20 15a9 9 0 0 1-11-11 9 9 0 1 0 11 11Z',
  bolt:'M14 2L4 14h7l-1 8 10-12h-7z',
  filter:'M3 6h18M6 12h12m-8 6h4', info:'M21 12a9 9 0 1 0-18 0 9 9 0 1 0 18 0 M12 11v5 M12 7v.5',
  more:'M4 12h1m6.5 0h1m6.5 0h1',
  today:'M3 4h18v16H3z M7 9h5 M7 13h5 M16 8v8',
  flow:'M2 12h4l4-9 4 18 4-9h4', blind:'M12 3a9 9 0 1 0 9 9 M12 8a4 4 0 1 0 4 4 M12 12l8-8 M15 4h5v5',
  graph:'M15 5a3 3 0 1 0-6 0 3 3 0 0 0 6 0 M8 18a3 3 0 1 0-6 0 3 3 0 0 0 6 0 M22 18a3 3 0 1 0-6 0 3 3 0 0 0 6 0 M10.5 8l-4 7 M13.5 8l4 7 M8 18h8',
  cross:'M5.5 17a7 7 0 1 0 0-10 7 7 0 0 0 0 10 M8 12a7 7 0 1 0 14 0 7 7 0 0 0-14 0',
  saved:'M5 4q0-1 1-1h12q1 0 1 1v17l-7-5-7 5z',
  reports:'M4 4h16v5H4z M5 9v11h14V9 M10 13h4',
  sources:'M3 5c0-4 18-4 18 0s-18 4-18 0v14c0 4 18 4 18 0V5 M3 12c0 4 18 4 18 0',
  settings:'M3 5h4m4 0h10 M3 12h10m4 0h4 M3 19h5m4 0h9 M7 5a2 2 0 1 0 4 0 2 2 0 1 0-4 0 M13 12a2 2 0 1 0 4 0 2 2 0 1 0-4 0 M8 19a2 2 0 1 0 4 0 2 2 0 1 0-4 0',
  model:'M12 12a4.5 4.5 0 1 0 0-9 4.5 4.5 0 0 0 0 9 M4 21a8 6 0 0 1 16 0',
  status:'M3 4h18v13H3z M12 17v4 M8 21h8 M7 11l3 2 4-5 3 2',
  usage:'M4 4v16h17 M9 15v-5 M14 15V5 M19 15v-3',
  search:'M18 10.5a7.5 7.5 0 1 0-15 0 7.5 7.5 0 1 0 15 0 M16 16l5 5',
  menu:'M3 5h18M3 12h18M3 19h18', reload:'M20 10a8.5 8.5 0 1 0 0 5 M21 4v6h-6',
  close:'M5 5l14 14M19 5 5 19', right:'M9 5l7 7-7 7', left:'M15 5l-7 7 7 7',
  download:'M12 3v12m-5-5 5 5 5-5 M4 15v5h16v-5', external:'M14 4h6v6 M20 4 10 14 M9 5H4v15h15v-5',
  plus:'M5 12h14M12 5v14', minus:'M5 12h14', center:'M3 9V3h6M15 3h6v6M21 15v6h-6M9 21H3v-6 M12 10v4',
  clock:'M21 12a9 9 0 1 0-18 0 9 9 0 1 0 18 0 M12 7v5l4 2',
  edit:'M4 16l-1 5 5-1L21 7l-4-4z M14 6l4 4', check:'M4 12l5 5L20 6',
  star:'M12 3l3 6 6 1-4.5 4.5 1 6-5.5-3-5.5 3 1-6L3 10l6-1z',
  feedback:'M4 4h16v13H9l-5 4z M8 9h8 M8 13h5', layers:'M2 8l10-5 10 5-10 5z M2 12l10 5 10-5 M2 16l10 5 10-5',
  calendar:'M4 5h16v16H4zM8 3v4M16 3v4M4 10h16M8 14h3M13 17h3',
  arrow:'M4 12h16M14 6l6 6-6 6', book:'M12 6c-3-2-6-2-10-1v14c4-1 7-1 10 1 3-2 6-2 10-1V5c-4-1-7-1-10 1v14',
};
const icon=(name,size=17)=>`<svg class="ico" width="${size}" height="${size}" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.75" fill="none" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name]||paths.layers}"/></svg>`;
const btn=(op,label,symbol='',cls='',attrs='')=>`<button type="button" class="btn ${cls}" data-do="${op}" ${attrs}>${symbol?icon(symbol):''}${esc(label)}</button>`;
const ib=(op,label,symbol,cls='',attrs='')=>btn(op,'',symbol,'ib '+cls,`title="${esc(label)}" aria-label="${esc(label)}" ${attrs}`);
function link(raw,label,cls='textlink') {
  try {
    const u=new URL(raw);
    if(!/^https?:$/.test(u.protocol)||u.username||u.password) return '';
    return `<a class="${cls}" href="${esc(u.href)}" rel="noopener noreferrer" referrerpolicy="no-referrer" target="_blank">${esc(label||u.hostname)} ${icon('external',14)}</a>`;
  } catch { return ''; }
}
const pageLabels={today:'今日发现',insights:'发现统计',signals:'跨站线索',flow:'信息流',blind:'认知盲区',cross:'跨学科关联',graph:'知识图谱',saved:'待读与收藏',reports:'历史报告',model:'知识档案',sources:'信息来源',settings:'推荐与设置',status:'运行状态',usage:'用量与成本'};
pageLabels.context='个人上下文';
const menu={'探索':['today','flow','signals','sources','insights'],'知识库':['context','saved','blind','cross','graph','model','reports'],'系统':['settings','status','usage']};
const kinds={concept:'概念',project:'项目',paper:'研究',foundation:'基础知识',transfer:'跨学科',explore:'独立探索',counter:'反方观点',news:'动态'};
const shortKinds={concept:'概念',project:'项目',paper:'研究',foundation:'基础',transfer:'跨域',explore:'探索',counter:'纠偏'};
const lanes={direct:'项目相关',foundation:'基础与前置',frontier:'前沿研究',transfer:'跨学科迁移',explore:'独立探索',counter:'反例与纠偏'};
const scores={novelty:'新颖性',utility:'潜在价值',relevance:'相关性',serendipity:'意外发现',credibility:'来源可靠性',transferability:'迁移价值',longevity:'长期价值',leverage:'知识杠杆',decision:'决策影响',cost:'学习成本',repetition:'历史重复'};
const feedback={read:'已读',expected:'符合预期',unexpected:'出乎意料',first:'第一次听说',heard:'以前听说过',understand:'已经了解',master:'已经掌握',valuable:'有价值',not_now:'暂时没用',later:'加入待读',study:'深入研究',dislike:'不感兴趣',more:'更多类似内容',farther:'更远领域的内容',correct:'纠正认知',impact:'影响了决策',valid_link:'关联有效',invalid_link:'关联无效',star:'收藏'};
const levels=['无接触证据','听说过','理解基本概念','理解主要原理','能够实际应用','能设计、研究或创新'];
const reportLabels={daily:'日报',weekly:'周报',monthly:'月报'};
const strategies={balanced:'均衡发现',wide:'扩大探索'};
const singlePage=matchMedia('(max-width: 820px)');
const main=$('#main'), modal=$('#modal');
const pct=v=>v==null?'—':Math.round(v*100)+'%';
const num=v=>v==null?'—':Number(v).toLocaleString('zh-CN');
const money=v=>v==null?'—':'$'+Number(v).toFixed(6).replace(/0{1,4}$/,'');
const option=(v,label,cur)=>`<option value="${esc(v)}" ${String(v)===String(cur)?'selected':''}>${esc(label)}</option>`;
const options=(map,cur)=>Object.entries(map).map(([v,t])=>option(v,t,cur)).join('');
const empty=(title,hint='',actions='')=>`<div class="empty"><strong>${esc(title)}</strong><span>${esc(hint)}</span>${actions}</div>`;
const row=(label,value)=>`<div class="row"><span>${esc(label)}</span><strong>${esc(value??'—')}</strong></div>`;
const unique=values=>[...new Set(values.filter(Boolean))];
const nowFmt=raw=> {
  if(!raw) return '—';
  if(/^\d{4}(?:-\d\d){0,2}$/.test(raw))return raw;
  const d=new Date(raw);
  if(isNaN(d))return String(raw);
  try{return d.toLocaleString('sv-SE',{timeZone:data.settings.tz}).slice(0,16)}catch{return d.toLocaleString()}
};
const dayOnly=d=>nowFmt(d).slice(0,10);
const fullDate=day=>day ? new Date(day.slice(0,10)+'T12:00:00').toLocaleDateString('zh-CN',{month:'long',day:'numeric',weekday:'short'}).replace('周',' 周'):'';
const tag=(kind,label)=>!kind&&!label?'':`<span class="tag ${Object.hasOwn(kinds,kind)?kind:'news'}">${esc(label||kinds[kind]||kind)}</span>`;
let data, nodes, page='today', local={}, activeReport, toastTimeout, taskTimer, loadID=0, requestedTask='';
async function api(endpoint,payload) {
  const res=await fetch('/api/'+endpoint,{cache:'no-store',...(payload?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)}:{})});
  const body=await res.json();
  if(!res.ok) throw new Error(body.error||'请求失败，请检查运行状态');
  return body;
}
function toast(message) {
  const target=$('#toast');
  clearTimeout(toastTimeout);
  target.textContent=message;target.hidden=false;
  toastTimeout=setTimeout(()=>target.hidden=true,3400);
}
function showError(error) {
  const msg=error.name==='TypeError'&&error.message.includes('fetch')?'无法连接本地服务，请检查服务状态':error.message;
  if(modal.open) $('#dialogError').textContent=msg;
  else toast(msg);
  if(!data)main.innerHTML=empty('无法读取工作台',msg,btn('reload','重试','reload'));
}
function dialog(title,body,wide=false) {
  modal.className=wide?'wide':'';
  modal.innerHTML=`<div class="dialogTop"><h2 id="dialogTitle">${esc(title)}</h2>${ib('close','关闭','close')}</div><div class="dialogBody">${body}<div id="dialogError" role="alert"></div></div>`;
  if(!modal.open)modal.showModal();
  modal.scrollTop=0;
  $('[autofocus]',modal)?.focus();
}
function shell(){
  const running=data.status.running;
  let section='';
  $('#nav').innerHTML=Object.entries(menu).map(([name,ids])=>{
    if(ids.includes(page))section=name;
    return `<div class="group">${name}</div>`+ids.map(id=>`<a href="#${id}" ${id===page?'aria-current="page"':''}>${icon(id,18)}${pageLabels[id]}${id==='saved'&&(data.saved.length+data.status.folders)?`<small>${num(data.saved.length+data.status.folders)}</small>`:''}</a>`).join('');
  }).join('');
  $('#bar').innerHTML=`${ib('menu','导航','menu','toggleNav')}<span class="crumb">${section}${icon('right',13)}</span><strong class="barTitle">${pageLabels[page]}</strong>
    <a class="mobileName" href="#today" title="返回今日发现"><strong>${esc(productName)}</strong></a><span class="spacer"></span>
    <button data-do="search" class="searchButton">${icon('search',16)}搜索知识、项目或论文<kbd>⌘ K</kbd></button>
    ${ib('theme','切换明暗主题',document.documentElement.dataset.theme==='dark'?'sun':'moon')}${ib('reload','刷新本页','reload',running?'spinning':'')}`;
  $('#runtime').innerHTML=`<i class="dot ${running?'work':''}"></i><span>${running?'后台任务执行中':'本地服务在线'}<small>${num(data.status.total_items)} 条资料 · ${num(data.nodes.length)} 个节点</small></span>`;
  document.title=pageLabels[page]+' · '+productName;
}
function safeAutoRefresh() {
  return !modal.open&&!document.hidden&&!document.activeElement?.matches('input,select,textarea')&&
    ((page==='reports'&&!activeReport)||(page==='today'&&!local.read)||['flow','status','sources','usage'].includes(page));
}
async function load(redraw=true) {
  const token=++loadID;
  const fresh=await api('state');
  if(token!==loadID)return;
  const previous=data;
  data=fresh;
  if(requestedTask&&!data.status.running){
    const result=data.status.logs.find(log=>log.task===requestedTask);
    if(result)toast(result.ok?({backup:'备份已完成',collect:'采集已完成'}[requestedTask]||reportLabels[requestedTask]+'已生成'):'任务未完成，请查看系统日志');
    requestedTask='';
  }
  nodes=new Map(data.nodes.map(n=>[n.id,n]));
  clearTimeout(taskTimer);
  shell();
  if(redraw==='auto') {
    const changed=previous?.status.last_collect!==data.status.last_collect||previous?.status.total_items!==data.status.total_items||previous?.status.running!==data.status.running;
    redraw=safeAutoRefresh()&&(
      (page==='today'&&(previous?.today?.created!==data.today?.created||!data.today&&changed))||
      (page==='flow'&&changed&&!local.result&&window.scrollY<80)||
      (page==='reports'&&(changed||previous?.reports?.[0]?.created!==data.reports?.[0]?.created))||
      ['status','sources','usage'].includes(page)
    );
  }
  if(redraw)render();
  if(data.status.running)taskTimer=setTimeout(()=>load('auto').catch(showError),3000);
}
function heading(sub='',actions='',title=pageLabels[page]) {
  return `<div class="heading"><div><h1>${esc(title)}</h1>${sub?`<p>${esc(sub)}</p>`:''}</div><div class="tools">${actions}</div></div>`;
}
function tabs(labels,selected,op='tab') {
  return `<div class="tabs">${Object.entries(labels).map(([key,val])=>`<button type="button" data-do="${op}" data-val="${esc(key)}" aria-pressed="${key===selected}">${esc(val)}</button>`).join('')}</div>`;
}
function go(target,next={}) {
  if(page==='context'&&local!==next)contextLeave(local);
  if(modal.open) modal.close();
  document.body.classList.remove('drawer');
  if(location.hash!=='#'+target)history.pushState({},'','#'+target);
  page=Object.hasOwn(pageLabels,target)?target:'today';local=next;activeReport=null;
  if(data){shell();render()}
  window.scrollTo(0,0);
}
function downloads(kind,day='') {
  const params=new URLSearchParams({kind,day}).toString();
  return `<div class="buttons"><a class="btn" download href="/api/export?${params}&amp;format=md">${icon('download')} Markdown</a><a class="btn" download href="/api/export?${params}&amp;format=json">JSON</a></div>`;
}
function run(task,label) {
  return btn('run',label,'reload','',`data-val="${task}" ${data.status.running?'disabled':''}`);
}
function render() {
  const y=window.scrollY;
  main.dataset.page=page;
  main.classList.toggle('isReading',!!local.read);
  main.innerHTML=({today:todayPage,context:contextPage,signals:signalsPage, insights:insightsPage, flow:flowPage, saved:savedPage, reports:reportsPage, blind:blindPage,graph:graphPage,model:modelPage,cross:crossPage,settings:settingsPage,sources:sourcesPage,status:statusPage,usage:usagePage})[page]();
  if(page==='graph')wireGraph();
  $('.tabs [aria-pressed=true]')?.scrollIntoView({block:'nearest',inline:'nearest'});
  if(page==='settings')weightsTotal();
  if($('.story.active'))$('.story.active').scrollIntoView({block:'nearest'});
  window.scrollTo(0,y);
}


// Daily edition and archive use the same card renderer and durable card IDs.
function todayPage(){
  const r=data.today;
  if(!r){
    const recent=data.reports.find(x=>x.kind==='daily');
    const timing=`每天 ${data.settings.daily} 生成 · ${data.settings.tz}`;
    return heading(timing)+empty('今天的日报尚未生成',data.status.total_items?'可以手动生成，或等待下一次定时任务。':'先采集公开资料，再生成日报。',`<div class="tools">${run('collect','采集资料')}${run('daily','生成日报')}</div>`)+
      (recent?`<button class="panel block report" data-do="latest" data-val="${esc(recent.day)}">${icon('calendar')} 回看上一期日报 · ${esc(recent.day)}<span class="spacer"></span>${icon('right')}</button>`:'');
  }
  return edition(r);
}
function edition(r,historical=false){
  const cards=r.cards||[];
  const nDomains=unique(cards.map(c=>c.domain)).length;
  const sub=[historical?r.day:fullDate(r.day),cards.length&&cards.length+' 项发现',nDomains&&nDomains+' 个学科'].filter(Boolean).join('  ·  ');
  const actions=(historical?btn('history','所有报告','left'):'')+downloads(r.kind,r.day);
  const head=!historical&&cards.length?issueHeader(r):heading(sub,actions,historical?r.title:pageLabels.today);
  if(!cards.length)return head+(r.body?`<article class="panel prose">${esc(r.body)}</article>`:empty('本期暂时没有推荐','可在实时信息流中浏览已采集的原始资料。',btn('flow','查看信息流','arrow')));
  let groups={all:'全部'};
  for(const kind of unique(cards.map(c=>c.kind)))groups[kind]=shortKinds[kind]||kinds[kind]||kind;
  return head+reader(cards,groups);
}
function deck(){
  if(page==='saved')return data.saved;
  return activeReport?.cards||data.today?.cards||[];
}
const selected=()=>deck().find(c=>c.id===local.selected);
function fbButton(c,action,compact=false){
  const on=c.actions?.includes(action),symbol={star:'star',later:'saved',study:'book'}[action];
  const label=on&&symbol?{later:'已加入待读',star:'已收藏',study:'研究中'}[action]:feedback[action];
  const attrs=`data-val="${action}" aria-pressed="${!!on}"`;
  if(compact)return ib('fb',label,symbol,'',attrs);
  return btn('fb',label,on?'check':symbol,'',attrs);
}
function openFeedback(){
  const c=selected();
  const groups={'阅读前的熟悉度':['first','heard','understand','master'],'个人价值':['valuable','not_now'],'意外程度':['unexpected','expected'],'行动与更正':['impact','correct'],'阅读计划':['read','later','star','study'],'下次推荐':['more','farther','dislike'],'关联判断':['valid_link','invalid_link']};
  dialog('反馈与纠正',`<p class="em">${esc(c.title)}</p>${Object.entries(groups).map(([title,names])=>`<h3>${title}</h3><div class="tools">${names.map(k=>fbButton(c,k)).join('')}</div>`).join('')}<p class="muted">再次点击可取消。熟悉度、价值和意外程度各选一项。收藏、待读和阅读进度不会改变自评。</p>`);
}
const levelOptions=cur=>levels.map((label,i)=>option(i,'L'+i+' · '+label,cur)).join('');
function noteFeedback(action){
  const n=nodes.get(selected().node_id);
  dialog(feedback[action],`<form id="feedbackForm" data-action="${action}">
    <p class="em">${esc(n?.zh||selected().title)}</p>
    ${action==='correct'?`<label>自评理解程度<select name="level">${levelOptions(n?.level)}</select></label>`:''}
    <label>${action==='impact'?'它怎样改变了你的决定？':'修正依据'}<textarea name="note" rows="4" maxlength="1500" autofocus></textarea></label>
    <button class="btn primary">记录反馈</button></form>`);
}
async function record(action,extra={}) {
  const c=selected();
  if(!c)return;
  const wasActive=!!c.actions?.includes(action);const next=await api('feedback',{card_id:c.id,action,selected:action==='correct'||!wasActive,...extra});
  c.actions=next.actions;local.keepOpen=!!local.read;
  const editing=modal.open;
  const top=$('.reading')?.scrollTop, list=$('.list')?.scrollTop;
  const opened=$('.score')?.open;
  await load(false);
  if(deck().some(x=>x.id===c.id))local.selected=c.id;
  render();
  if($('.reading'))$('.reading').scrollTop=top||0;
  if($('.list'))$('.list').scrollTop=list||0;
  if($('.score'))$('.score').open=opened;
  if(editing){
    if(selected()?.id===c.id&&action!=='impact'&&action!=='correct')openFeedback();
    else modal.close();
  }
  if(!modal.open)toast(next.actions.includes(action)?'已记录 · '+feedback[action]:'已取消 · '+feedback[action]);
}
function reportsPage() {
  if(activeReport)return edition(activeReport,true);
  const tab=local.tab||'all';
  const list=data.reports.filter(r=>tab==='all'||r.kind===tab).map(r=>`<button class="block report" data-do="report" data-val="${esc(r.day)}" data-kind="${esc(r.kind)}">${icon('calendar',20)}<span>${esc(r.day)}</span>${tag('concept',reportLabels[r.kind])}<strong>${esc(r.title)}</strong><span class="spacer"></span>${icon('right')}</button>`);
  return heading('历史发现和知识结构分析',Object.keys(reportLabels).map(k=>run(k,'生成'+reportLabels[k])).join(''))+`<div class="panel">${tabs({all:'全部',...reportLabels},tab)}${list.join('')||empty('暂无对应报告','可以手动生成，或等待下一次定时任务。')}</div>`;
}
function searchBox(){
  dialog('搜索本地知识与资料',`<form id="globalForm" class="tools"><input name="q" type="search" placeholder="输入中文名、别名或关键词" aria-label="关键词" autofocus required><button class="btn primary">搜索全部资料</button></form><div id="results"></div>`);
  searchNodes('');
}
function searchNodes(q){
  const hit=data.nodes.filter(n=>matches(n,q)).slice(0,14);
  $('#results').innerHTML=`<h3>知识节点</h3>${hit.map(n=>nodeButton(n.id,n.zh+(n.en&&n.en!==n.zh?' · '+n.en:''),'graph','result')).join('')||empty('没有匹配的节点','按回车可搜索全部已采集资料。')}`;
}


// Knowledge views share node IDs and directed edges. No relationship is inferred
// from the position of two labels on the canvas.
const edgeLabels={related:'关联知识',prerequisite:'建议前置',prereqs:'建议前置',dependency:'技术依赖',transfer:'跨学科迁移',counter:'反例与纠偏'};
function matches(n,q) {
  return [n.zh,n.en,...(n.aliases||[]),n.domain,n.id].join(' ').toLowerCase().includes((q||'').trim().toLowerCase());
}
function nodeButton(id,label,symbol='',cls=''){
  return btn('node',label||nodes.get(id)?.zh||id,symbol,cls,`data-val="${esc(id)}"`);
}
function filteredNodes(){
  return data.nodes.filter(n=>matches(n,local.query)&&(!local.domain||n.domain===local.domain)&&(!local.level||String(n.level)===local.level));
}
function nodeFilters(){
  const domains=unique(data.nodes.map(n=>n.domain)).sort((a,b)=>a.localeCompare(b,'zh'));
  return `<form class="filters" id="nodeFilters"><input aria-label="搜索知识" type="search" name="query" value="${esc(local.query)}" placeholder="搜索名称、英文或别名">
    <select name="domain" aria-label="学科">${option('','全部学科',local.domain)}${domains.map(x=>option(x,x,local.domain)).join('')}</select>
    <select name="level" aria-label="理解程度">${option('','全部等级',local.level)}${levelOptions(local.level)}</select>
    <button class="btn primary">${icon('search')}筛选</button>${local.domain||local.level||local.query?btn('clear','重置'):''}</form>`;
}
function edgeBlock(e){
  const a=nodes.get(e.source), b=nodes.get(e.target);
  if(!a||!b)return '';
  return `<article class="block">
    <div class="meta">${tag(e.type==='counter'?'counter':e.type==='dependency'?'project':e.type.startsWith('prereq')?'foundation':'transfer',edgeLabels[e.type]||e.type)}${esc(b.domain)}<span class="spacer"></span>L${b.level} · ${esc(levels[b.level])}</div>
    <div class="path">${nodeButton(a.id,a.zh)}${icon('arrow')}${nodeButton(b.id,b.zh)}</div>
    <p>${esc(e.reason||b.description)}</p><div class="tools">${link(b.url,'核对来源')}${btn('edit','更正理解程度','edit','bare',`data-val="${esc(b.id)}"`)}</div></article>`;
}
function blindPage(){
  const edges=data.edges.filter(e=>{
    const a=nodes.get(e.source),b=nodes.get(e.target);
    return a&&b&&(a.interest>=3||a.level>=2)&&b.level<=1;
  }).sort((a,b)=>nodes.get(a.target).level-nodes.get(b.target).level);
  const tab=local.tab||'all';
  const shown=edges.filter(e=>tab==='all'||tab===e.type);
  const selectors={all:'全部线索'};
  for(const e of edges)selectors[e.type]=edgeLabels[e.type]||e.type;
  return heading('从关注或理解的主题出发，核对尚无接触证据或只听说过的关联知识。')+
    `<div class="panel audit"><h3>同类方案检索</h3><p class="muted">从已采集的公开资料、常用工具和知识节点中查找可借用的思路。</p><form class="tools" id="auditForm"><input required type="search" name="query" aria-label="项目或方法" value="${esc(local.auditQuery??data.settings.focus)}" placeholder="输入准备开发的项目或方法"><button class="btn">${icon('search')}查找已有实现</button></form><div id="auditList">${local.audit||''}</div></div>
    <div class="panel">${tabs(selectors,tab)}${shown.map(edgeBlock).join('')||empty('暂无对应线索','在个人知识模型中补充兴趣和自评。')}</div>`;
}
function crossPage(){
  const items=data.edges.filter(e=>e.type==='transfer');
  return heading('从实际问题出发，查看可借用的方法、成立条件和局限。')+`<section class="panel">${items.map(edgeBlock).join('')||empty('尚未记录跨领域的迁移关系')}</section>`;
}
function modelPage(){
  const entries=filteredNodes().sort((a,b)=>b.level-a.level||b.interest-a.interest||a.zh.localeCompare(b.zh,'zh'));
  return heading(`${entries.length} 个匹配节点 · L0 仅表示没有接触证据，兴趣单独计算。`,btn('context','从对话导入','context')+downloads('knowledge')+btn('edit','新建节点','plus','primary'))+
    `<section class="panel">${nodeFilters()}
    ${entries.map(n=>`<div class="nodeEntry"><div><button type="button" data-do="node" data-val="${esc(n.id)}">${esc(n.zh)}</button><small>${esc(n.en!==n.zh?n.en:'')}</small></div>
      <span>${esc(n.domain||'未分类')}</span><span>L${n.level} · ${esc(levels[n.level])}</span><span>兴趣 ${n.interest}/5</span>
      ${ib('edit','编辑 '+n.zh,'edit','',`data-val="${esc(n.id)}"`)}</div>`).join('')||empty('没有匹配节点')}</section>`;
}
const input=(label,name,value='',type='text',args='')=>`<label>${esc(label)}<input type="${type}" name="${name}" value="${esc(value)}" ${args}></label>`;
const area=(label,name,value='',rows=3)=>`<label>${esc(label)}<textarea rows="${rows}" name="${name}">${esc(value)}</textarea></label>`;
function nodeEditor(id){
  const n=nodes.get(id)||{};
  const relationSelect=(field,label)=>`<label>${label}<select multiple size="6" name="${field}">${data.nodes.filter(x=>x.id!==id).map(x=>`<option value="${esc(x.id)}" ${n[field]?.includes(x.id)?'selected':''}>${esc(x.zh)} · ${esc(x.domain)}</option>`).join('')}</select></label>`;
  dialog(id?'编辑知识节点':'新建知识节点',`<form id="nodeForm" data-id="${esc(id)}">
    <div class="grid">${input('中文名称','zh',n.zh,'text','required autofocus') }${input('英文原文','en',n.en)}
    ${input('所属学科','domain',n.domain)}${input('别名或缩写，用逗号分隔','aliases',n.aliases?.join(', '))}</div>
    ${area('概念描述','description',n.description)}
    <div class="grid"><label>理解程度<select name="level">${levelOptions(n.level)}</select></label>
    <label>兴趣程度<select name="interest">${[0,1,2,3,4,5].map(i=>option(i,i+' / 5',n.interest)).join('')}</select></label></div>
    ${area('判断依据','evidence',n.evidence,2)}${area('实际应用记录','applications',n.applications,2)}
    ${input('原始来源','url',n.url,'url','placeholder="https://"')}${input('相关项目，用逗号分隔','projects',n.projects?.join(', '))}
    <details><summary>编辑关联和前置知识</summary><p class="muted">在 Mac 上按住 ⌘ 可多选或取消选择。</p><div class="grid">${relationSelect('related','关联知识')}${relationSelect('prereqs','建议的前置知识')}</div></details>
    <div class="tools end">${btn('close','取消')}<button class="btn primary">保存节点</button></div></form>`,true);
}
function graphPage(){
  const choices=filteredNodes();
  let id=choices.find(n=>n.id===local.focus)?.id;
  if(!id){
    const counts=new Map();
    for(const e of data.edges){
      for(const key of [e.source,e.target])counts.set(key,(counts.get(key)||0)+1);
    }
    id=choices.slice().sort((a,b)=>(counts.get(b.id)||0)-(counts.get(a.id)||0))[0]?.id;
  }
  local.focus=id;
  const head=heading(`${num(data.nodes.length)} 个节点 · ${num(data.edges.length)} 条关系 · 点选邻居展开关联`,downloads('knowledge'))+`<div class="panel graphFilters">${nodeFilters()}</div>`;
  if(!id)return head+empty('没有匹配节点','更改名称、学科或理解程度后重试。',btn('clear','重置筛选'));
  const n=nodes.get(id);
  const allowed=new Set(choices.map(x=>x.id));
  const connections=data.edges.filter(e=>(e.source===id||e.target===id)&&nodes.has(e.source)&&nodes.has(e.target));
  const other=e=>e.source===id?e.target:e.source;
  const fit=connections.filter(e=>!(local.domain||local.level)||allowed.has(other(e))||(
    (!local.domain||nodes.get(other(e)).domain===local.domain)&&(!local.level||String(nodes.get(other(e)).level)===local.level)
  ));
  const uniqueNeighbors=unique(fit.map(other));
  const compactGraph=matchMedia('(max-width: 620px)').matches;
  const perPage=compactGraph?4:10;
  local.graphStep=perPage;
  local.graphOffset=Math.min(local.graphOffset||0, Math.max(0,Math.floor((uniqueNeighbors.length-1)/perPage)*perPage));
  const list=uniqueNeighbors.slice(local.graphOffset,local.graphOffset+perPage);
  const label=(obj,x,y,center=false)=>{
    const title=obj.zh;
    let text='',width=0;
    for(const ch of title){
      width+=ch.charCodeAt(0)>255?14:8.3;
      if(width>138){text+='…';break}
      text+=ch;
    }
    return `<g class="vertex ${center?'focus':''}" role="button" tabindex="0" aria-label="${esc(title)}" data-do="${center?'edit':'neighbor'}" data-val="${esc(obj.id)}" transform="translate(${x} ${y})"><title>${esc(title)}</title>
      <rect x="-84" y="-28" width="168" height="56" rx="9"/>
      <text y="-3">${esc(text)}</text><text y="16" class="vertexLevel">L${obj.level} · ${esc((obj.domain||'未分类').slice(0,9))}</text></g>`;
  };
  let paths='',vertices='';
  list.forEach((key,i)=>{
    const left=i%2===0;
    const offsetY=212+(Math.floor(i/2)-(Math.floor((list.length+Number(left))/2)-1)/2)*84;
    const e=fit.find(x=>other(x)===key);
    if(compactGraph){
      const cx=left?96:280,cy=i<2?48:284;
      const direction=e.source===id?`M188 166 L${cx} ${cy+(i<2?30:-30)}`:`M${cx} ${cy+(i<2?30:-30)} L${188+(left?-23:23)} ${166+(i<2?-30:30)}`;
      paths+=`<path class="edge" d="${direction}" marker-end="url(#tip)"><title>${esc(e.reason)}</title></path>`;
      vertices+=label(nodes.get(key),cx,cy);
      return;
    }
    const from=left?249:421,to=left?184:486;
    const direction=e.source===id?`M${from} 212 Q${(from+to)/2} ${offsetY} ${to} ${offsetY}`:`M${to} ${offsetY} Q${(from+to)/2} ${offsetY} ${from} 212`;
    paths+=`<path class="edge" d="${direction}" marker-end="url(#tip)"><title>${esc(e.reason)}</title></path>`;
    vertices+=label(nodes.get(key),left?98:572,offsetY);
  });
  return head+`<div class="graphLayout"><div class="panel canvas">
    <div class="panelTop"><select aria-label="焦点节点" id="graphChoose">${choices.map(x=>option(x.id,x.zh,n.id)).join('')}</select>
    <span class="spacer"></span>${ib('zoomOut','缩小','minus')}${ib('fit','适应画布','center')}${ib('zoomIn','放大','plus')}</div>
    <svg id="map" viewBox="${compactGraph?'0 0 376 332':'0 0 670 424'}" aria-label="局部知识关系图"><defs><marker id="tip" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto"><path fill="#819698" d="M0 0 L6 3 L0 6z"/></marker></defs>
    ${paths}${vertices}${label(n,compactGraph?188:335,compactGraph?166:212,true)}</svg>
    <div class="meta graphCount">${fit.length} 条匹配关系 · 共 ${connections.length} 条<span class="spacer"></span>
    ${uniqueNeighbors.length>perPage?ib('graphPrev','上一组','left','',local.graphOffset?'':'disabled')+ib('graphNext','下一组','right','',local.graphOffset+perPage<uniqueNeighbors.length?'':'disabled'):''}</div>
    </div>
    <div class="panel nodeInfo"><div class="tools"><h2>${esc(n.zh)}</h2>${ib('edit','编辑节点','edit','',`data-val="${esc(id)}"`)}</div>
    <div class="english">${esc(n.en)}${n.aliases?.length?' · '+esc(n.aliases.join('、')):''}</div>
    <p>${esc(n.description||'暂无描述')}</p>${link(n.url,'查看知识来源')}
    ${row('学科',n.domain||'未分类')}${row('理解程度',`L${n.level} · ${levels[n.level]}`)}${row('兴趣',n.interest+' / 5')}${row('判断置信度',pct(n.confidence))}
    <p class="muted">${esc(n.evidence||'尚无判断依据')}</p>
    ${row('首次接触',nowFmt(n.first_seen))}${row('最近接触',nowFmt(n.last_seen))}
    ${n.projects?.length?row('相关项目',n.projects.join('、')):''}${n.applications?`<h3>实际应用</h3><p>${esc(n.applications)}</p>`:''}
    </div></div>
    <div class="panel"><h2 class="panelTop">关系依据</h2>${fit.map(edgeBlock).join('')||empty('未找到匹配的关系','可以调整筛选项或编辑知识节点。')}</div>`;
}
function wireGraph(){
  const svg=$('#map');
  if(!svg)return;
  const hw=svg.viewBox.baseVal.width/2, hh=svg.viewBox.baseVal.height/2;
  let z=1,x=hw,y=hh,start;
  const update=()=>svg.setAttribute('viewBox',`${x-hw/z} ${y-hh/z} ${2*hw/z} ${2*hh/z}`);
  local.zoom=factor=>{
    z=factor?Math.max(.55,Math.min(3.4,z*factor)):1;
    if(!factor){x=hw;y=hh}
    update();
  };
  svg.addEventListener('wheel',e=>{e.preventDefault();local.zoom(e.deltaY>0?.91:1.1)},{passive:false});
  svg.onpointerdown=e=>{
    if(e.target.closest('.vertex'))return;
    svg.setPointerCapture(e.pointerId);
    start={cx:e.clientX,cy:e.clientY,x,y,scale:svg.getScreenCTM().a};
  };
  svg.onpointermove=e=>{
    if(!start)return;
    x=start.x-(e.clientX-start.cx)/start.scale;
    y=start.y-(e.clientY-start.cy)/start.scale;update();
  };
  svg.onlostpointercapture=()=>{start=null};
}


// Configuration is persisted by the local service. No key fields are exposed.
const modelTasks={embed:'相似度向量',classify:'学科分类',deep:'重点条目分析'};
const providers={off:'关闭',ollama:'本地 Ollama',compatible:'OpenAI 兼容接口'};
function settingsPage() {
  const cfg=data.settings;
  const moneyField=(title,field,v)=>input(title,field,v,'number','min="0" step="any" required');
  const weights=Object.entries(lanes).map(([key,label])=>`<label class="weight">${label}<input type="range" min="0" max="100" step="1" name="${key}" value="${Number(cfg.weights[key])}"><output>${cfg.weights[key]}%</output></label>`).join('');
  const models=Object.entries(modelTasks).map(([key,title])=>{
    const m=cfg.models[key];
    return `<details class="modelSettings"><summary>${title}　<span class="muted">${esc(providers[m.provider])} ${esc(m.model)}</span></summary>
      <div class="grid"><label>提供方<select name="${key}.provider">${options(providers,m.provider)}</select></label>
      ${input('模型名称',key+'.model',m.model)}</div>
      ${input('端点地址 · Ollama 可留空',key+'.url',m.url,'url','placeholder="http://127.0.0.1:11434"')}
      <div class="grid">${moneyField('输入单价 · 美元/百万 Token',key+'.input_price',m.input_price)}
      ${moneyField('输出单价 · 美元/百万 Token',key+'.output_price',m.output_price)}</div></details>`;
  }).join('');
  return heading('配置将用于后续推荐和定时任务，原有报告保持不变。')+`<form id="settingsForm" class="settings">
    <div class="panel padded">
      <h2>推荐策略</h2>
      ${area('正在解决的问题或项目','focus',cfg.focus,2)}
      <label>策略<select name="strategy">${options(strategies,cfg.strategy)}</select></label>
      <div class="row"><h3>发现渠道配比</h3><strong id="totalWeight"></strong></div>
      ${weights}<p class="muted">各渠道目标配比合计应为 100%。实际条目数受当日候选质量和去重影响。</p></div>
    <div class="panel padded"><h2>自动运行</h2>
      <div class="grid">
        ${input('时区','tz',cfg.tz,'text','required') }
        ${input('采集间隔 · 小时','interval',cfg.interval,'number','min="1" max="24" step="1" required')}
        ${input('日报时间','daily',cfg.daily,'time','required')}
        <label>每周生成日<select name="weekday">${options(['周一','周二','周三','周四','周五','周六','周日'],cfg.weekday)}</select></label>
        ${input('周报时间','weekly',cfg.weekly,'time','required')}
        ${input('每月生成日','monthday',cfg.monthday,'number','min="1" max="28" step="1" required')}
        ${input('月报时间','monthly',cfg.monthly,'time','required')}</div></div>
    <div class="panel padded"><h2>模型与预算</h2>
      <p>模型全部关闭时，系统仍可通过本地规则生成报告。云端调用${data.usage.cloud_enabled?'已在本机授权':'未获本机授权'}。实际启用云端还需配置端点、单价与预算。</p>
      <p class="muted">Ollama 使用本机已下载的模型。兼容接口可填本地 http://127.0.0.1:端口/v1 或本机授权的 HTTPS 端点，请勿填写密钥。云端仅接收筛选后的公开标题、摘录和通用查询，项目描述、个人笔记与反馈留在本机。</p>
      <div class="grid">${moneyField('每日预算 · 美元','budget_day',cfg.budget_day)}${moneyField('每月预算 · 美元','budget_month',cfg.budget_month)}</div>
      ${models}</div>
    <div class="formFooter">${btn('clear','取消修改')}<button class="btn primary">保存配置</button></div></form>`;
}
function weightsTotal(){
  const total=all('.weight input').reduce((sum,i)=>sum+Number(i.value),0);
  const el=$('#totalWeight');
  el.textContent='合计 '+total+'%';el.className=total===100?'':'error';
  return total;
}
function stats(entries) {
  return `<div class="stats">${entries.map(([name,val])=>`<div class="panel"><span>${esc(name)}</span><b>${esc(val)}</b></div>`).join('')}</div>`;
}
function statusPage(){
  const s=data.status, m=data.metrics;
  return heading(s.timezone+' · '+(s.running?'后台任务执行中':'当前无运行中的任务'),`<a class="btn" href="/api/rss" target="_blank" rel="noopener">本地 RSS</a>`+run('backup','创建备份')+run('collect','立即采集'))+
    stats([['已采集资料',num(s.total_items)],['知识节点',num(s.total_nodes)],['覆盖学科',num(m.domains)],['推荐来源',num(m.sources)]])+
    `<div class="grid"><div class="panel padded"><h2>运行计划</h2>
    ${row('最近采集',nowFmt(s.last_collect))}${row('预计下次采集',nowFmt(s.next_collect))}${row('日报时间',data.settings.daily)}
    ${row('服务时间',nowFmt(s.now))}<a class="textlink" href="#settings">编辑自动运行计划 ${icon('right',14)}</a></div>
    <div class="panel padded"><h2>发现效果</h2>
    ${row('已有反馈 / 总推荐',num(m.rated)+' / '+num(m.total))}${row('第一次听说',num(m.novel))}${row('陌生且有价值',num(m.valuable_novel))}${row('标记深入研究',num(m.studied))}${row('改变决策',num(m.impact))}${row('重复推荐率',pct(m.total?m.repeat:null))}</div></div>
    <section class="panel padded"><h2>效果指标</h2>
    <div class="grid"><div>${row('陌生占熟悉度已评',pct(m.novel_rate))}${row('有用占已评价值的陌生条目',pct(m.valuable_novel_rate))}${row('高价值意外发现率',pct(m.surprise_rate))}</div>
    <div>${row('有价值占价值已评',pct(m.accuracy))}${row('有效关联占关联已评',pct(m.link_validity))}${row('深入研究占全部推荐',pct(m.rated?m.study_rate:null))}</div></div>
    <p class="muted">意外发现需要三项明确评价。只统计回答了熟悉度、价值和意外程度的条目。横线表示没有完整评价。</p></section>
    <section class="panel padded"><h2>策略对比</h2>
    ${m.strategies.map(x=>row(strategies[x.name]||x.name,`${num(x.count)} 条推荐 · ${num(x.valuable)} 条高价值`)).join('')||empty('暂无可比较的策略记录')}
    <p class="muted">仅根据主动反馈统计个人评价，未反馈的条目保留未知。</p></section>
    <section class="panel"><h2 class="panelTop">运行日志</h2>
    ${s.logs.map(log=>`<div class="log"><span>${esc(nowFmt(log.at))}</span>${tag(log.ok?'concept':'counter',log.task)}<span>${esc(log.message)}</span></div>`).join('')||empty('尚无运行记录')}</section>`;
}
function usagePage(){
  const u=data.usage,c=data.settings;
  return heading('按本地用量和配置单价估算，金额单位为美元。',`<a class="btn" href="#settings">${icon('settings')}修改配置</a>`)+
    stats([['今日成本',money(u.today_usd)],['本月成本',money(u.month_usd)],['本月调用次数',num(u.calls)],['本月缓存命中',num(u.cache_hits)]])+
    `<div class="grid"><section class="panel padded"><h2>预算与用量</h2>
    ${row('每日预算',money(c.budget_day))}${row('每月预算',money(c.budget_month))}${row('本月输入 Token',num(u.tokens_in))}${row('本月输出 Token',num(u.tokens_out))}
    ${row('每条有效发现成本',money(data.metrics.effective_cost))}</section>
    <section class="panel padded"><h2>模型服务</h2>
    ${row('云端授权',u.cloud_enabled?'已配置':'未授权')}
    ${Object.entries(modelTasks).map(([key,name])=>row(name,[providers[c.models[key].provider],c.models[key].model].filter(Boolean).join(' · '))).join('')}
    <p class="muted">离线规则与本地模型不计云服务费用。预算为零会阻止云端调用。缺少有效样本的单条成本以横线显示。</p></section></div>`;
}


// Central event handling keeps rendered documents free of executable attributes.
function selectCard(id){
  if(!id)return;
  const list=$('.list');
  local.read=true;local.selected=id;local.detailTab='lead';
  if(singlePage.matches){
    local.listY=local.listY??window.scrollY;
    render();window.scrollTo(0,0);
  }else{
    for(const b of all('.story',list)){
      const chosen=b.dataset.val===id;
      b.classList.toggle('active',chosen);
      b.setAttribute('aria-current',String(chosen));
      if(chosen)b.scrollIntoView({block:'nearest'});
    }
    $('.detail').outerHTML=detail(selected());
  }
}
function backToList(){
  local.read=false;
  render();window.scrollTo(0,local.listY||0);
  local.listY=null;
}
function focusNode(id) {
  if(page==='graph'&&!modal.open) {
    local.focus=id;local.query='';local.graphOffset=0;render();
  }else go('graph',{focus:id});
}
async function clickAction(el) {
  const {do:op,val,kind}=el.dataset;
  if(op.startsWith('ctx'))return contextAction(el);
  switch(op){
    case 'close':modal.close();return;
    case 'menu':document.body.classList.toggle('drawer');return;
    case 'reload':{
      if(page==='context'){await contextRefresh();return}
      if(page==='flow'&&local.result){await load(false);await queryLibrary(local)}
      else if(page==='signals'){local.signalData=null;await load()}
      else if(page==='insights'){local.insights=null;await load()}
      else if(page==='reports'&&activeReport){activeReport=await api('report?'+new URLSearchParams({kind:activeReport.kind,day:activeReport.day}));await load()}
      else await load();
      toast('已刷新');return;
    }
    case 'search':searchBox();return;
    case 'clear':case 'history':go(page);return;
    case 'signalPeriod':local={signalDays:Number(val),signalFilter:local.signalFilter};render();return;
    case 'signalFilter':local.signalFilter=val;local.read=false;local.term=null;render();return;
    case 'term':{
      const i=local.signalData.groups.find(g=>g.key===val);
      if(!i)return;
      local.read=true;local.term=val;
      if(singlePage.matches){local.listY=window.scrollY;render();window.scrollTo(0,0)}
      else{
        for(const b of all('.termRow'))b.setAttribute('aria-current',String(b===el));
        $('.detail').outerHTML=termDetail(i);
      }
      return;
    }
    case 'method':signalMethod();return;
    case 'termAdd':addTerm();return;
    case 'period':local.days=Number(val);local.insights=null;local.loading=false;render();return;
    case 'insightView':local.view=val;render();window.scrollTo(0,0);return;
    case 'moreGaps':local.moreGaps=!local.moreGaps;render();return;
    case 'compare':local.compare=val;render();return;
    case 'csv':dataCsv();return;
    case 'exports':exportsDialog();return;
    case 'theme':{
      const v=document.documentElement.dataset.theme==='dark'?'light':'dark';
      document.documentElement.dataset.theme=v;
      try{localStorage.setItem('uu.theme',v)}catch{}
      shell();return;
    }
    case 'tab':case 'unread':local.tab=val||'unread';local.read=false;local.detailTab='lead';render();return;
    case 'toggleRead':await record('read');return;
    case 'practice':practice(val);return;
    case 'reveal':practice(val,true);return;
    case 'review':{
      const r=await api('review',{card_id:el.dataset.id,result:val});
      await load();toast('下次复习 · '+r.due);
      if(data.review.some(r=>r.ready))practice();else modal.close();return;
    }
    case 'readTab':{
      local.detailTab=val;
      const pos=$('.reading').scrollTop;
      $('.detail').outerHTML=detail(selected());
      $('.reading').scrollTop=pos;
      return;
    }
    case 'latest':{
      const result=await api('report?'+new URLSearchParams({kind:'daily',day:val}));
      if(page!=='today')return;
      go('reports');activeReport=result;render();return;
    }
    case 'report':{
      const result=await api('report?'+new URLSearchParams({kind,day:val}));
      if(page!=='reports')return;
      activeReport=result;local={};render();window.scrollTo(0,0);return;
    }
    case 'select':selectCard(val);return;
    case 'prev':case 'next':selectCard(local.ids[local.ids.indexOf(local.selected)+(op==='prev'?-1:1)]);return;
    case 'back':backToList();return;
    case 'feedback':openFeedback();return;
    case 'fb':
      if(val==='correct'||(val==='impact'&&!selected()?.actions?.includes('impact')))noteFeedback(val);
      else await record(val);
      return;
    case 'node':go('graph',{focus:val});return;
    case 'neighbor':focusNode(val);return;
    case 'edit':nodeEditor(val);return;
    case 'zoomIn':local.zoom(1.25);return;
    case 'zoomOut':local.zoom(.8);return;
    case 'fit':local.zoom(0);return;
    case 'graphNext':case 'graphPrev':local.graphOffset+=op==='graphNext'?local.graphStep:-local.graphStep;render();return;
    case 'sourceItems':await getItems('',val);return;
    case 'library':await queryLibrary({mode:'saved'});return;
    case 'evidence':await showEvidence(val);return;
    case 'saveItem':await saveOriginal(el);return;
    case 'flowMode':await queryLibrary({...local,mode:val,offset:0});return;
    case 'domain':await queryLibrary({domain:val});return;
    case 'domainCards':{
      const group=local.insights.domains.find(r=>r.name===val);
      dialog(val+' · '+group.count+' 项推荐',group.examples.map(c=>btn('openArchived',c.day+' · '+c.title,'book','result','data-val="'+esc(c.id)+'" data-day="'+esc(c.day)+'"')).join('')+
        (group.count>20?'<p class="muted">显示最近 20 条。</p>':'')+
        '<div class="tools end">'+btn('keyword','在原始资料中查关键词','search','bare','data-val="'+esc(val)+'"')+'</div>');
      return;
    }
    case 'keyword':await getItems(val);return;
    case 'openArchived':{
      const report=await api('report?'+new URLSearchParams({kind:'daily',day:el.dataset.day}));
      go('reports');activeReport=report;local={selected:val,read:true};render();return;
    }
    case 'exact':await queryLibrary({...local,exact:local.exact?'':'1',offset:0});return;
    case 'surprise':await otherSubjects();return;
    case 'newFeed':newFeed();return;
    case 'chinese':go('sources',{filter:'on',lang:'中文'});return;
    case 'supply':go('insights',{days:7,view:'sources'});return;
    case 'sourceFilter':local.filter=val;render();return;
    case 'confirmFeed':{
      const result=await api('subscription/confirm',{token:val});
      modal.close();local={q:result.source.name};await load();toast('已添加 · 首次入库 '+result.added+' 条');return;
    }
    case 'checkSource':{
      local.sourceOpen=val;await api('run',{task:'collect',source:val});requestedTask='collect';
      await load();toast('正在检查 '+feedById(val)?.name);return;
    }
    case 'source':{
      await api('source',{id:val,enabled:el.getAttribute('aria-checked')!=='true'});
      const tile=el.closest('.feedTile'), y=tile?.getBoundingClientRect().top;
      await load();
      const updated=all('[data-do=source]').find(x=>x.dataset.val===val);
      if(updated&&y!=null)window.scrollBy(0,updated.closest('.feedTile').getBoundingClientRect().top-y);
      toast('数据源已更新');return;
    }
    case 'page':await queryLibrary({...local,offset:Number(val)});return;
    case 'run':{
      await api('run',{task:val});requestedTask=val;toast('已提交后台任务');
      await load();

      return;
    }
    default:if(Object.hasOwn(pageLabels,op))go(op);
  }
}
async function submitForm(form){
  const fd=new FormData(form), obj=Object.fromEntries(fd);
  if(form.id.startsWith('ctx'))return contextSubmit(form,obj);
  switch(form.id){
    case 'globalForm':await getItems(obj.q);return;
    case 'flowForm':await queryLibrary({...local,...obj,exact:obj.q===local.q?local.exact:'',offset:0});return;
    case 'newFeed':await previewFeed(form,obj);return;
    case 'auditForm':{
      const results=(await api('audit',{query:obj.query})).items;
      if(!form.isConnected)return;
      local.auditQuery=obj.query;
      local.audit=results.map(itemBlock).join('')||empty('本地资料中暂未找到相似实现','可尝试更短的术语或英文项目名。');
      $('#auditList').innerHTML=local.audit;return;
    }
    case 'nodeFilters':
      local={...obj};render();return;
    case 'nodeForm':{
      const id=form.dataset.id,n=nodes.get(id);
      const params={...obj,id,level:Number(obj.level),interest:Number(obj.interest)};
      for(const field of ['related','prereqs']){
        const result=fd.getAll(field);
        if(!n||[...(n[field]||[])].sort().join('\n')!==[...result].sort().join('\n'))params[field]=result;
        else delete params[field];
      }
      for(const field of ['aliases','projects'])params[field]=obj[field].split(/[,，、\n]/).map(x=>x.trim()).filter(Boolean);
      const fromContext=form.dataset.contextAlias;
      const original=local.summary?.topics?.find(t=>t.id===fromContext);
      if(fromContext&&original&&![params.zh,params.en,...params.aliases].some(s=>s.trim().toLowerCase()===original.name.toLowerCase())){
        throw new Error('请把原主题「'+original.name+'」保留在名称或别名中，方便关联原来的记录。');
      }
      await api('node',params);
      if(page==='context'&&fromContext){
        modal.close();
        let linked=false;
        try{await ctxCall('reindex',{confirm:true,link:fromContext});linked=true}catch{}
        await load(false);
        if(page==='context')await ctxHomeRefresh(linked?'主题已关联知识档案，关注和熟悉度仍由你决定。':'知识节点已保存，请在我的主题里重新匹配。');
        return;
      }
      if(page==='signals'){local.signalData=null;local.read=false;local.signalFilter='unrated'}
      modal.close();await load();toast('已保存知识节点');return;
    }
    case 'settingsForm':{
      if(weightsTotal()!==100){toast('请将发现渠道的配比合计调为 100%');return}
      const params={weights:{},models:{}};
      for(const k of Object.keys(lanes))params.weights[k]=Number(obj[k]);
      for(const k of ['strategy','daily','weekly','monthly','focus','tz'])params[k]=obj[k].trim();
      for(const k of ['budget_day','budget_month','weekday','interval','monthday'])params[k]=Number(obj[k]);
      for(const k of Object.keys(modelTasks)){
        const part={};
        for(const name of ['provider','model','url'])part[name]=obj[k+'.'+name].trim();
        for(const name of ['input_price','output_price'])part[name]=Number(obj[k+'.'+name]);
        params.models[k]=part;
      }
      await api('settings',params);await load();toast('已保存配置');return;
    }
    case 'feedbackForm':{
      if('level' in obj)obj.level=Number(obj.level);
      await record(form.dataset.action,obj);return;
    }
  }
}
document.addEventListener('click',e=>{
  const a=e.target.closest('a[href^="#"]');
  if(a){
    e.preventDefault();
    if(a.id==='skip')main.focus();
    else go(a.hash.slice(1));
    return;
  }
  if(e.target===modal&&modal.open){
    const r=modal.getBoundingClientRect();
    if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)modal.close();
  }
  const el=e.target.closest('[data-do]');
  if(!el||el.disabled)return;
  const lock=['source','fb','run','report','checkSource','confirmFeed','saveItem','review','toggleRead','evidence'].includes(el.dataset.do);
  if(lock)el.disabled=true;
  clickAction(el).catch(showError).finally(()=>{if(lock)el.disabled=false});
});
document.addEventListener('submit',e=>{
  e.preventDefault();
  const form=e.target;
  const button=$('button:not([type=button])',form);
  if(button)button.disabled=true;
  submitForm(form).catch(showError).finally(()=>{if(button)button.disabled=false});
});
document.addEventListener('change',e=>{
  if(page==='context'&&e.target.closest('.ctxRoot')){contextChange(e.target).catch(showError);return}
  if(e.target.id==='impactSort'){local.sortSource=e.target.value;render();return}
  if(e.target.id==='series'){local.series=e.target.value;render();return}
  if(e.target.id==='kindFilter'){local.tab=e.target.value;local.read=false;local.detailTab='lead';render();return}
  if(e.target.id==='flowOrder'){queryLibrary({...local,order:e.target.value,offset:0}).catch(showError);return}
  if(['sourceGroup','sourceLang','sourceOrder'].includes(e.target.id)){
    local[{sourceGroup:'group',sourceLang:'lang',sourceOrder:'sourceOrder'}[e.target.id]]=e.target.value;
    $('#feedRows').innerHTML=feedRows();return;
  }
  if(e.target.id==='graphChoose')focusNode(e.target.value);
  if(e.target.matches('#nodeFilters select,#flowForm select'))e.target.form.requestSubmit();
});
for(const typ of ['pointerover','focusin'])document.addEventListener(typ,e=>{
  const point=e.target.closest('[data-tip]');
  if(point&&$('#hoverLabel'))$('#hoverLabel').textContent=point.dataset.tip;
});
document.addEventListener('input',e=>{
  if(e.target.id==='sourceFind'){local.q=e.target.value;$('#feedRows').innerHTML=feedRows();return}
  if(e.target.closest('#newFeed'))$('#preview').innerHTML='';
  if(e.target.matches('.weight input')){
    e.target.nextElementSibling.textContent=e.target.value+'%';weightsTotal();
  }
  if(e.target.matches('#globalForm input'))searchNodes(e.target.value);
});
document.addEventListener('keydown',e=>{
  if(!data||modal.open)return;
  if(['Enter',' '].includes(e.key)&&e.target.closest('.vertex')){
    e.preventDefault();clickAction(e.target.closest('.vertex')).catch(showError);return;
  }
  if((e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==='k'){e.preventDefault();searchBox();return}
  if(e.target.matches('input,select,textarea'))return;
  if(e.key==='Escape'){
    document.body.classList.remove('drawer');
    if(local.read&&singlePage.matches)backToList();
  }
  if(!e.ctrlKey&&!e.altKey&&!e.metaKey&&$('.detail')&&selected()&&(!singlePage.matches||local.read)){
    if(['j','k'].includes(e.key)){e.preventDefault();selectCard(local.ids[local.ids.indexOf(local.selected)+(e.key==='k'?-1:1)]);return}
    if(e.key==='s'){e.preventDefault();record('star').catch(showError);return}
    if(e.key==='f'){e.preventDefault();openFeedback();return}
  }
  if($('.detail')&&local.ids&&(!singlePage.matches||local.read)&&['ArrowLeft','ArrowRight'].includes(e.key)){
    e.preventDefault();selectCard(local.ids[local.ids.indexOf(local.selected)+(e.key==='ArrowLeft'?-1:1)]);
  }
});
matchMedia('(max-width: 620px)').addEventListener('change',()=>{if(data&&page==='graph')render()});
// Poll only while the dashboard is in use. Do not replace an open report,
// user-entered form or reading position during the background check.
setInterval(()=>{if(data&&!data.status.running&&safeAutoRefresh())load('auto').catch(showError)},90000);
document.addEventListener('visibilitychange',()=>{if(data&&safeAutoRefresh())load('auto').catch(showError)});
window.addEventListener('popstate',()=>go(location.hash.slice(1)||'today'));
if(!location.hash)history.replaceState({},'','#today');
go(location.hash.slice(1)||'today');
load().catch(showError);
