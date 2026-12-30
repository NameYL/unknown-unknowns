'use strict';

// Search, evidence trails and source management share the same identifiers.
const feedById = id=>data?.sources?.find(x=>x.id===id);
const feedKinds = {project:'项目',paper:'论文',foundation:'课程与基础',counter:'事件与复盘',news:'动态',explore:'跨学科'};
const languages = {'中文':'中文','英文':'英文','多语':'多语'};
const variants = {all:'全部',multiple:'多处提及',growth:'快速增长',links:'含参考链接',saved:'已收藏'};
const sourceStates = {all:'全部',on:'已启用',off:'未启用',error:'需处理'};
const fmtDay = s => s ? nowFmt(s).slice(5,16) : '尚未检查';
function evidenceButton(id,label){
  return btn('evidence',label||'查看出处','flow','bare evButton',`data-val="${esc(id)}"`);
}
function saveMaterial(id,saved){
  return ib('saveItem',saved?'取消资料收藏':'收藏原始资料','star','rawStar',`data-val="${esc(id)}" aria-pressed="${!!saved}"`);
}
function itemBlock(item){
  if(!item.id){
    return `<article class="block"><h3>${link(item.url,item.title,'itemTitle')||esc(item.title)}</h3><p>${esc(item.note)}</p></article>`;
  }
  const source=feedById(item.source), mentions=item.sources||[];
  const familyTotal=item.n_families||new Set(mentions.map(k=>feedById(k)?.family||k)).size;
  const extra=unique([item.via,item.extra]).filter(x=>x!==item.url&&x!==source?.url).slice(0,2).map(x=>link(x,x===item.via?'发现入口':'关联材料')).join('');
  const long=item.note&&(item.note.length>170||item.note.match(/[\u3400-\u9fff]/g)?.length>90);
  return `<article class="material" data-item="${esc(item.id)}"><div class="meta">
    ${tag(item.kind,feedKinds[item.kind])}<button data-do="sourceItems" data-val="${esc(item.source)}" class="matSource">${esc(item.source_name)}</button>
    <span>${esc(item.domain)}</span>
    ${familyTotal>1?tag('transfer',familyTotal+' 组来源'):''}
    ${item.spike?tag('foundation','互动 +'+num(item.growth)):''}
    <span class="spacer"></span>${saveMaterial(item.id,item.saved)}</div>
    <h3>${link(item.url,item.title,'itemTitle')||esc(item.title)}</h3>
    ${!item.note?'':long?`<details><summary><span>${esc(item.note)}</span><b>展开摘要</b></summary><p>${esc(item.note)}</p></details>`:`<p>${esc(item.note)}</p>`}
    <div class="meta matBottom"><span title="入库于 ${esc(nowFmt(item.seen))}">${item.published?esc(dayOnly(item.published)):'入库于 '+esc(fmtDay(item.seen))}</span>
    ${item.signal&&item.signal!==item.source_name?`<span class="signal">${esc(item.signal)}</span>`:''}
    <span class="spacer"></span>${extra}${evidenceButton(item.id,'出处'+(mentions.length>1?' · '+mentions.length:''))}</div>
   </article>`;
}
function flowPage(){
  const result=local.result||{items:data.items,total:data.status.total_items}, offset=local.offset||0;
  const sourceOptions=data.sources.filter(s=>s.count||s.enabled||s.id===local.source);
  const related=local.q||local.domain?data.nodes.filter(n=>matches(n,local.q||local.domain)).sort((a,b)=>a.zh.length-b.zh.length).slice(0,5):[];
  const mode=local.mode||'all';
  const size=60;
  const hints=(result.hints||[]).map(x=>x.aliases.slice(0,3).join(' / ')).filter(Boolean);
  const prompt=`<section class="panel searchPanel">
    <form id="flowForm" class="flowFilter">
      <div class="searchInput">${icon('search',18)}<input aria-label="搜索标题与摘要" type="search" name="q" value="${esc(local.q)}" placeholder="用中文或英文搜索标题和摘要" maxlength="150"></div>
      <select aria-label="来源" name="source">${option('','全部来源',local.source)}${sourceOptions.map(s=>option(s.id,s.name,local.source)).join('')}</select>
      <select aria-label="材料类型" name="kind">${option('','全部类型',local.kind)}${options(feedKinds,local.kind)}</select>
      <select aria-label="来源语言" name="lang">${option('','语言',local.lang)}${options(languages,local.lang)}</select>
      <button class="btn primary">搜索</button>
    </form>
    <div class="secondLine">${tabs(variants,mode,'flowMode')}
      <select id="flowOrder" aria-label="排序方式">${option('',local.q?'相关优先':'最新入库',local.order)}${options({recent:'入库时间',published:'原文日期',multiple:'来源数量'},local.order)}</select>
    </div>
    ${local.q||local.source||local.lang||local.kind||local.domain||mode!=='all'?`<div class="queryInfo">
       ${local.domain?tag('concept',local.domain):''}${local.q?btn('exact',local.exact?'使用同义词':'仅匹配原词','filter','bare',`aria-pressed="${!!local.exact}"`):''}
       ${hints.length?`<span class="muted">同时查找 ${esc(hints.slice(0,3).join(' · '))}</span>`:''}
       <span class="spacer"></span>${btn('clear','清空筛选','close','bare')}</div>`:''}</section>`;
  return heading(`找到 ${num(result.total)} 份资料 · 仅检索本机已入库内容`,btn('surprise','换个学科','spark')+run('collect','立即采集'))+prompt+
   (related.length?`<aside class="nodeHits"><strong>相关知识节点</strong>${related.map(n=>nodeButton(n.id,n.zh,'graph')).join('')}</aside>`:'')+
   `<section class="panel materials">${result.items.map(itemBlock).join('')||empty(mode==='saved'?'还没有收藏原始资料':'本次筛选没有找到资料',mode==='saved'?'在任一资料右侧点击星标即可收藏。':'可查看相关知识节点，减少检索词或启用更多来源。',btn('clear','返回全部资料','left'))}
    ${result.total>size?`<div class="pager">${btn('page','上一页','left','',offset===0?'disabled':`data-val="${Math.max(0,offset-size)}"`)}<span>${offset+1}–${offset+result.items.length} / ${num(result.total)}</span>${btn('page','下一页','right','',offset+size>=result.total?'disabled':`data-val="${offset+size}"`)}</div>`:''}</section>`;
}
let lookupId=0;
async function queryLibrary(opts={}){
  const ref=++lookupId;
  const hash=location.hash;
  const values=Object.fromEntries(Object.entries(opts).filter(([k,v])=>['q','source','mode','lang','kind','domain','order','offset','exact'].includes(k)&&v));
  const result=await api('items?'+new URLSearchParams(values));
  if(location.hash!==hash||ref!==lookupId)return;
  go('flow',{...values,result});
}
async function getItems(q,source='',offset=0){
  return queryLibrary({q,source,offset});
}
function sourceStamp(src){
  if(!src)return '';
  return `<span class="stamp">${esc(src.group)} · ${esc(src.lang)}</span>`;
}
function metricLine(points){
  if(points.length<2||points.every(p=>!p.metric))return '';
  const y=points.map(p=>p.metric), low=Math.min(...y),high=Math.max(...y);
  const paths=points.map((v,i)=>`${2+106*i/(points.length-1)},${high===low?14:25-22*(v.metric-low)/(high-low)}`).join(' ');
  return `<div class="sparkline"><svg viewBox="0 0 110 28" width="110" height="28" role="img" aria-label="最近 ${points.length} 次同源互动数，最低 ${low}，最高 ${high}"><polyline points="${paths}" stroke="currentColor" stroke-width="1.8" fill="none"/></svg>
     <span>近 ${points.length} 次 · ${num(y[0])} → ${num(y.at(-1))}</span></div>`;
}
async function showEvidence(id){
  const details=await api('item?'+new URLSearchParams({id}));
  const item=details.item;
  const known=new Set([item.url]);
  const entries=details.history.map(x=>{
    const d=x.info,s=feedById(x.source);
    const paths=[{url:d.url,label:'对应原文'},...details.links.filter(l=>l.source===x.source)];
    const links=paths.filter(l=>l.url&&!known.has(l.url)&&known.add(l.url))
      .map(l=>l.id&&l.id!==id?evidenceButton(l.id,l.title||l.label):link(l.url,l.label));
    return `<section class="trailEntry"><div class="tools"><strong>${esc(s?.name||x.source)}</strong>${sourceStamp(s)}</div>
      <div class="meta">首次收录 ${esc(nowFmt(x.first))} · 最近观测 ${esc(nowFmt(x.latest))}</div>
      ${d.signal?`<p>${esc(d.signal)}</p>`:'<p class="muted">旧记录仅保留了来源和观测数据。</p>'}
      ${d.title&&d.title!==item.title?`<p>${esc(d.title)}</p>`:''}${d.note&&d.note!==item.note?`<details><summary>查看该来源的描述</summary><p>${esc(d.note)}</p></details>`:''}
      ${metricLine(x.points)}<div class="tools">${links.join('')}</div></section>`;
  });
  dialog('资料出处与引用',`<div class="evidenceIntro"><div class="meta">${tag(item.kind)} ${esc(item.domain)}<span class="spacer"></span>${saveMaterial(id,details.saved)}</div>
    <h2>${link(item.url,item.title,'itemTitle')}</h2><p>${esc(item.note)}</p></div>
    <h3>采集记录 · ${entries.length} 个入口</h3><div class="trail">${entries.join('')}</div>
    ${details.incoming.length?`<h3>以下资料引用了它</h3><div class="linkStack">${details.incoming.map(l=>evidenceButton(l.id,l.title)).join('')}</div>`:''}
    <p class="muted">这里只呈现实际观测到的原文、讨论和链接。转载、翻译与目录转载可能共用同一份证据。互动数只在同一来源内比较。</p>`,true);
}
async function saveOriginal(el){
  const id=el.dataset.val,saved=el.getAttribute('aria-pressed')!=='true';
  await api('library',{id,saved});
  const list=local.result?.items||[];
  for(const item of [...list,...data.items])if(item.id===id)item.saved=saved;
  data.status.folders+=saved?1:-1;
  for(const target of all('[data-do=saveItem]'))if(target.dataset.val===id)target.outerHTML=saveMaterial(id,saved);
  shell();
  if(local.mode==='saved'&&!saved){
     const offset=local.offset||0;
     await queryLibrary({...local,offset:(list.length===1&&offset)?Math.max(0,offset-60):offset});
  }
  toast(saved?'已收藏原始资料':'已取消收藏');
}
async function otherSubjects(){
  const items=(await api('detour')).items;
  dialog('换个学科',`<p class="muted">从已启用的公开材料中先抽学科，再抽条目。这里不读取个人兴趣、反馈和阅读历史。</p>
    <div class="materials sample">${items.map(itemBlock).join('')||empty('先收集一些资料')}</div><div class="tools end">${btn('surprise','再看一组','spark','primary')}</div>`,true);
}

function feedStatus(s){
  if(!s.enabled)return 'off';
  return s.last_error?'error':s.last_ok?'ok':'new';
}
const statusNames={off:'已停用',error:'需处理',ok:'正常',new:'待采集'};
function feedTile(s){
  const h=s.recent,c=s.check||{},state=feedStatus(s);
  const checkInFuture=s.retry_at&&new Date(s.retry_at)>new Date(data.status.now);
  const description=s.description;
  const awaiting=s.id==='wiki'?'UU_WIKIMEDIA_CONTACT':s.id==='crates'?'UU_CRATES_CONTACT':'';
  const abbr=s.type==='rss'?'RSS / Atom':s.url.includes('raw.githubusercontent')?'公开目录':s.url.includes('/api')||s.url.includes('api.')?'公开 API':'官网目录';
  const displayName=esc(s.name);
  const attrs=`data-val="${esc(s.id)}"`;
  const indicator=`<span class="feedIndicator ${state}">${statusNames[state]}</span>`;
  return `<article class="feedTile">
    <div class="feedLine"><div class="feedMain"><div class="feedHeadline"><h3>${displayName}</h3>${indicator}</div>
       <span class="feedMeta">${esc(s.group)} · ${esc(s.lang)} · ${esc(s.domain)} · ${abbr}</span></div>
       <div class="numCell"><span>入库资料</span>${btn('sourceItems',num(s.count),'','bare',attrs+` title="查看 ${displayName} 的全部资料"`)}</div>
       <div class="numCell"><span>7 天新增</span><b>${h?'+'+num(h.added):'—'}</b></div>
       <div class="numCell"><span>检查成功</span><b>${h?num(h.success)+' / '+num(h.attempts):'—'}</b></div>
       <button class="switch" role="switch" data-do="source" ${attrs} aria-checked="${!!s.enabled}" aria-label="${displayName}"></button>
    </div>
    <details data-detail-id="${esc(s.id)}" ${state==='error'||local.sourceOpen===s.id?'open':''}><summary>${esc(description)}</summary>
       <div class="channelDetail">
       <div class="tools">${link(s.url,'原始入口')} <span class="muted">最短检查间隔 ${s.interval||2} 小时 · ${esc(s.family||s.name)}</span></div>
       <p>最近成功　${esc(nowFmt(s.last_ok))}${c.stamp?`　｜　最近耗时 ${c.elapsed.toFixed(1)} 秒 · 返回 ${num(c.received)} 条 · 新增 ${num(c.added)} 条`:''}</p>
       ${s.last_error?`<p class="error">${esc(s.last_error)} ${checkInFuture?' · '+esc(nowFmt(s.retry_at))+' 后可重试':''}</p>`:''}
       ${awaiting?`<p>此源需要自愿提供公开联系信息，参见 ${awaiting}。</p>`:''}
       <div class="tools">${btn('sourceItems','浏览资料','layers','',attrs)}${s.enabled?btn('checkSource','只检查此源','reload','',attrs+(data.status.running||checkInFuture?' disabled':'')):''}</div>
       </div></details></article>`;
}
function sourceMatches(s){
  return (!local.group||local.group===s.group)&&(!local.lang||local.lang===s.lang)&&
   (!local.q||[s.name,s.description,s.domain,s.family,s.url,s.id].join(' ').toLowerCase().includes(local.q.toLowerCase().trim()))&&
   (!local.filter||local.filter==='all'||(local.filter==='on'?s.enabled:local.filter===feedStatus(s)));
}
function feedRows(){
  const subset=data.sources.filter(sourceMatches);
  const table={error:0,new:1,ok:2,off:3};
  subset.sort((a,b)=>local.sourceOrder==='added'?(b.recent?.added||0)-(a.recent?.added||0):
    local.sourceOrder==='amount'?b.count-a.count:local.sourceOrder==='name'?a.name.localeCompare(b.name,'zh-CN'):table[feedStatus(a)]-table[feedStatus(b)]);
  const count=local.filter==='off'?0:subset.filter(s=>s.enabled).length;
  return `<div class="listSummary"><strong>${subset.length} 个入口</strong> <span>${count} 个已启用</span>
    <span class="spacer"></span>${local.q||local.group||local.lang||local.filter&&local.filter!=='all'?btn('clear','清空筛选','close','bare'):''}
    <select id="sourceOrder" aria-label="来源排序">${options({state:'状态优先',added:'7 天新增',amount:'入库数量',name:'名称'},local.sourceOrder)}</select></div>
    <div class="feedList">${subset.map(feedTile).join('')||empty('没有匹配的入口','可以试试搜索中文学科名或英文站点名。',btn('clear','清空筛选'))}</div>`;
}
function sourcesPage(){
  const on=data.sources.filter(s=>s.enabled), ok=on.filter(s=>feedStatus(s)==='ok');
  const failed=on.filter(s=>feedStatus(s)==='error'), awaiting=on.length-ok.length-failed.length;
  const langs=on.filter(s=>s.lang==='中文').length;
  const groups=unique(data.sources.map(s=>s.group));
  const hot=on.filter(s=>s.recent?.added>0).length;
  return heading(`已启用 ${on.length} / ${data.sources.length} 个入口 · 暂停来源仍保留旧资料`,
    `<a class="btn" href="/api/subscriptions.opml" download title="导出已启用的 RSS / Atom 来源">${icon('download')} OPML</a>`+
    run('collect','立即采集')+btn('newFeed','添加 RSS','plus','primary'))+
    `<section class="channelStats panel">
     ${[
       ['sourceFilter','on','健康来源',ok.length,awaiting?awaiting+' 个待采集':'最近一次成功','check'],
       ['sourceFilter','error','需要处理',failed.length,failed.length?'点击查看原因':'未发现当前错误','status'],
       ['chinese','','中文入口',langs,'已启用 · 点击筛选','book'],
       ['supply','','带来新资料',hot,'近 7 天 · 查看贡献','insights']
     ].map(([op,val,key,n,hint,ic])=>`<button data-do="${op}" data-val="${val}"><span class="statIcon">${icon(ic,19)}</span><div><small>${key}</small><strong>${n}</strong><span>${esc(hint)}</span></div></button>`).join('')}</section>
     <section class="panel directory">
       <div class="sourceTools"><div class="searchInput">${icon('search',17)}<input id="sourceFind" type="search" aria-label="搜索来源" placeholder="来源、学科或站点" value="${esc(local.q)}"></div>
       <select id="sourceGroup" aria-label="来源分组">${option('','全部分组',local.group)}${groups.map(g=>option(g,g,local.group)).join('')}</select>
       <select id="sourceLang" aria-label="来源语言">${option('','全部语言',local.lang)}${options(languages,local.lang)}</select></div>
       ${tabs(sourceStates,local.filter||'all','sourceFilter')}
       <div id="feedRows">${feedRows()}</div></section>
     <p class="finePrint">检查成功显示近 7 天的成功次数和总次数。新增量按资料首次入库的来源计算。同一链接可能被多个来源提及。横线表示没有采集记录。</p>`;
}
function newFeed(){
  dialog('添加公开订阅',`<form id="newFeed">
    <label>RSS 或 Atom 地址<input type="url" required name="url" placeholder="https://example.com/feed.xml" autofocus maxlength="650"></label>
    <label>显示名称<input name="name" placeholder="留空使用域名" maxlength="50"></label>
    <div class="grid"><label>学科<input name="domain" placeholder="例如 设计史" maxlength="32"></label>
      <label>语言<select name="lang">${options(languages,'多语')}</select></label></div>
    <label>资料类型<select name="kind">${options(Object.fromEntries(Object.entries(feedKinds).filter(([k])=>k!=='explore')),'news')}</select></label>
    <details><summary>代理网络选项</summary><label class="proxyOpt"><input type="checkbox" name="fakeip" value="yes">使用代理的 198.18.0.0/15 域名映射</label><p class="muted">仅在已确认本机网络使用 Fake-IP 且信任该站时选择。只对本条订阅有效，仍验证 HTTPS 证书。</p></details>
    <p class="muted">只填写允许自动访问的公开 HTTPS 地址。不要输入私人订阅、带账号或令牌的链接。预览时会请求一次订阅，确认后才加入来源。</p>
    <div class="tools end"><button class="btn primary">预览最近条目</button></div>
    <div id="preview"></div></form>`);
}
async function previewFeed(form,values){
  const section=$('#preview',form);
  section.innerHTML='<p>正在检查地址和订阅格式…</p>';
  $('#dialogError').textContent='';
  const snapshot=new URLSearchParams(new FormData(form)).toString();
  try{
    const result=await api('subscription/preview',values);
    if(!form.isConnected||snapshot!==new URLSearchParams(new FormData(form)).toString())return;
    section.innerHTML=`<h3>${esc(result.source.name)} · 读取到 ${result.count} 条</h3><ol>${result.sample.map(x=>`<li>${esc(x.title)}</li>`).join('')}</ol>
      <div class="tools end">${btn('confirmFeed','确认并启用','check','primary',`data-val="${esc(result.token)}"`)}</div>`;
    section.scrollIntoView({block:'nearest'});
  }catch(error){section.innerHTML='';throw error}
}
