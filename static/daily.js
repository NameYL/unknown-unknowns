'use strict';
try{if(localStorage.getItem("uu.theme")==="dark")document.documentElement.dataset.theme="dark"}catch{}

const familiarity = ['first','heard','understand','master'];
const matchedAction = (c,values)=>values.find(k=>c.actions?.includes(k));
const kindTitle = x => shortKinds[x] || kinds[x] || x;
const pad = v=>String(v).padStart(2,'0');
const minutes = c=> c.minutes ?? Number(c.cost?.match(/(\d+)\s*分钟/)?.[1]||999);
const seenCard = c=>!!c.actions?.includes('read');

// An original contour drawing for the masthead, entirely local and non-interactive.
function landscape(){
  const waves=Array.from({length:22},(_,i)=>{
    const y=i*3.6;
    return `<path d="M-20 ${95+y} C 47 ${58+y*.7} 116 ${116+y*.2} 202 ${61+y*.85}
     S 326 ${51+y*.55} 387 ${69+y*.65} S 505 ${30+y*.7} 623 ${2+y*.75}"/>`
  }).join('');
  const ridges=Array.from({length:17},(_,i)=>`<path d="M 64 ${90+3*i} Q 223 ${41+4*i} 323 ${78+2*i} T 542 ${43+4*i} T 665 ${52+3*i}"/>`).join('');
  return `<svg class="landscape" viewBox="0 0 600 120" fill="none" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
   <defs><linearGradient id="sky"><stop stop-color="#128172" stop-opacity="0"/><stop offset=".26" stop-color="#1e8c7e" stop-opacity=".42"/><stop offset=".68" stop-color="#197566" stop-opacity=".58"/><stop offset="1" stop-color="#098572" stop-opacity="0"/></linearGradient>
   <linearGradient id="sun" x1="0" x2="0" y1="0" y2="1"><stop stop-color="#ffb05f"/><stop offset="1" stop-color="#ffd997"/></linearGradient></defs>
   <circle cx="364" cy="48" r="28" fill="url(#sun)"/>
   <g stroke="#df985c" stroke-width=".9" opacity=".43"><path d="M328 50a36 36 0 0 1 72-4" stroke-dasharray="1 5"/><path d="M321 51a43 43 0 0 1 86-6" stroke-dasharray="23 7 55 8"/></g>
   <g stroke="url(#sky)" stroke-width=".92">${waves}</g>
   <g stroke="url(#sky)" stroke-width="1.2" opacity=".75">${ridges}</g>
   <g stroke="#2a716c" stroke-width="1.4" stroke-linecap="round"><path d="M253 24q6-2 10 3q2-7 10-8 M224 35q4-2 7 1q2-5 6-5 M413 23q5-1 7 2q2-4 6-4"/></g>
  </svg>`;
}

function issueHeader(r){
  const cards=r.cards;
  const count=cards.filter(seenCard).length;
  const perc=100*count/Math.max(1,cards.length);
  const day=fullDate(r.day);
  return `<header class="issueHead">${landscape()}
      <div class="issueText"><div class="eyebrow">${icon('calendar',14)}${esc(day)} <span></span> ${esc(r.created?nowFmt(r.created).slice(-5)+' 生成':'日报')}</div>
      <h1>今日发现<small>${cards.length} 项 · ${unique(cards.map(c=>c.domain)).length} 个学科</small></h1></div>
      <div class="issueInfo"><button class="progressLink" data-do="unread" title="只看未读" aria-label="已读 ${count} 项，共 ${cards.length} 项。只看未读">
        <svg viewBox="0 0 40 40" width="43" height="43" aria-hidden="true"><circle cx="20" cy="20" r="16" class="track"/><circle cx="20" cy="20" r="16" pathLength="100" stroke-dasharray="${perc} 100" stroke-linecap="round" transform="rotate(-90 20 20)"/></svg>
        <span>今日已读<strong>${count} <i>/ ${cards.length}</i></strong></span>
      </button>
      ${btn('exports','导出','download')}</div></header>`;
}
function savedPage(){
  const cards=data.saved, saved=data.status.folders||0;
  const due=(data.review||[]).filter(r=>r.ready).length;
  const actions=btn('library','原始资料 '+saved,'layers')+(data.review.length?btn('practice',due?'复习 '+due+' 条':'复习计划','book','primary'):'');
  return heading(`${cards.length} 条发现 · ${saved} 份原始资料 · ${due} 条待复习`,actions)+
   (cards.length?reader(cards,{all:'全部',later:'待读',star:'收藏',study:'深入研究'},true):
   empty('在这里留住值得再看的发现','日报可以加入待读、收藏或深入研究。信息流中收藏的原始资料也能单独查看。',saved?btn('library','打开原始资料','layers'):btn('today','去看今日发现','arrow')));
}
function reader(cards,groups,saved=false){
  if(!saved)groups={all:'全部',unread:'未读',quick:'≤ 5 分钟',...groups};
  if(!Object.hasOwn(groups,local.tab))local.tab='all';
  const filtered=cards.filter(c=>local.tab==='all'||(saved?c.actions?.includes(local.tab):
     local.tab==='unread'?!seenCard(c):local.tab==='quick'?minutes(c)<=5:c.kind===local.tab));
  if(!filtered.some(c=>c.id===local.selected)){
    local.selected=filtered[0]?.id;
    if(!local.keepOpen||!filtered.length)local.read=false;
  }
  local.keepOpen=false;
  local.ids=filtered.map(c=>c.id);
  const current=selected();
  const list=filtered.map(c=>{
    const chosen=c.id===current?.id;
    const answerCount=[familiarity,['valuable','not_now'],['unexpected','expected']].filter(g=>matchedAction(c,g)).length;
    return `<button class="story${chosen?' active':''}${seenCard(c)?' read':''}" data-do="select" data-val="${esc(c.id)}" aria-current="${chosen}">
      <span class="storyTop"><b>${pad(cards.indexOf(c)+1)}</b>${tag(c.kind,kindTitle(c.kind))}<span class="truncate">${esc(c.domain||c.source_name)}</span>
      <span class="spacer"></span>${c.actions?.includes('star')?icon('star',14):''}${c.actions?.includes('later')?icon('saved',14):''}
      <span class="time">${seenCard(c)?icon('check',15)+' 已读':icon('clock',13)+esc(c.cost||'未估计')}</span></span>
      <span class="storyTitle">${esc(c.title)}${answerCount===3?'<span class="answered" title="三项评价已完成"></span>':''}</span>
      <span class="clamp">${esc(c.problem||c.summary)}</span>
    </button>`;
  }).join('');
  const modes = {all:'全部',unread:'未读',quick:'≤ 5 分钟'};
  return `<div class="reader ${local.read?'opened':''}"><section class="picker panel" aria-label="发现列表">
     ${saved?tabs(groups,local.tab):`<div class="deckFilters">${tabs(modes,local.tab)}
       <select id="kindFilter" aria-label="按类型筛选" class="${!Object.hasOwn(modes,local.tab)?'chosen':''}">${option('all','类型',local.tab)}${Object.entries(groups).filter(([k])=>!Object.hasOwn(modes,k)).map(([k,v])=>option(k,v,local.tab)).join('')}</select></div>`}
     <div class="list">${list||empty(local.tab==='unread'?'本期已读完':'没有符合条件的条目','',btn('tab','查看全部','','','data-val="all"'))}</div></section>
     ${current?detail(current):`<section class="panel detail">${empty(local.tab==='unread'?'本期已读完':'换个筛选条件试试','',btn('tab','返回全部','','','data-val="all"'))}</section>`}</div>`;
}

function sourceNotes(c){
  const when=c.published?dayOnly(c.published):'未提供日期';
  const links=new Set([c.url]);
  const pieces=[];
  const mention=c.mentions||[];
  for(const m of mention){
    for(const key of ['url','via','extra']){
      const url=m[key];
      if(!url||links.has(url))continue;
      links.add(url);
      pieces.push(link(url,`${m.source_name} · ${key==='extra'?'关联链接':key==='via'?'发现入口':'原文'}`));
    }
  }
  if(c.extra&&!links.has(c.extra))pieces.push(link(c.extra,'补充资料或讨论'));
  return `<section class="sourcesOf"><div class="originTitle">${icon('book')} 原始资料</div>
     <h3>${link(c.url,c.en||c.title)||esc(c.en||c.title)}</h3>
     <p>${esc(c.source_name)}　·　${esc(when)}</p>
     ${c.signal?`<p>${esc(c.signal)}</p>`:''}
     ${pieces.length?`<div class="linkStack">${pieces.join('')}</div>`:''}
     ${c.item_id?btn('evidence','查看采集记录与引用','flow','','data-val="'+esc(c.item_id)+'"'):''}
     <p class="muted">${c.item_id?'同一机构的多个入口合并计数。被多个来源提到并不能证明结论正确。':'来自本地知识目录。原文用于核对概念与边界，应用问题和练习由系统提供。'}</p></section>`;
}
function explanation(c){
  const r=c.reasoning;
  const measures=Object.entries(c.scores||{}).filter(([k,v])=>Object.hasOwn(scores,k)&&Number.isFinite(v)).map(([k,v])=>`<div class="measure"><span>${scores[k]}</span><progress max="1" value="${v}"></progress><b>${pct(v)}</b></div>`).join('');
  const rows=[['入选理由',c.why],['熟悉度依据',c.gap],['已有联系和适用边界',c.connection]];
  if(r&&!r.independent){
    rows.push(['近期记录',`过去 28 天出现 ${r.exposures} 次${r.last_days?'，最近一次在 '+r.last_days+' 天前':''}。个人反馈对排序的调整为 ${r.preference>0?'+':''}${r.preference.toFixed(3)}。为平衡学科与来源覆盖，本项扣减 ${r.diversity.toFixed(3)}。`]);
  }
  return `${rows.filter(([,v])=>v).map(([label,v])=>`<section class="info"><h3>${label}</h3><p>${esc(v)}</p></section>`).join('')}
     <details class="score" open><summary>推荐置信度 ${pct(c.confidence)} · 评分明细</summary>${measures}
     <p class="muted">分数用于在候选之间比较，尚未校准为概率。学习成本和历史重复越高，排序扣分越多。</p></details>`;
}
function dailyLead(c){
  const detail=nodes.get(c.node_id);
  const topicIds=unique([...(c.topics||[]),...(detail?.prereqs||[]),...(detail?.related||[])]).filter(id=>nodes.has(id)&&id!==c.node_id);
  return `<p class="lead">${esc(c.summary)}</p>
    ${c.analysis?`<details class="analysis"><summary>模型补充 · 待核实</summary><p>${esc(c.analysis)}</p></details>`:''}
    ${c.problem?`<aside class="promptBox"><div>${icon('blind',17)}带着问题读</div><p>${esc(c.problem)}</p></aside>`:''}
    ${[[c.lane==='transfer'?'迁移条件与边界':'为什么值得看',c.lane==='transfer'?c.connection:c.why],
       ['可能改变的选择',c.decision],['试一试',c.example]].filter(([,v])=>v).map(([key,val])=>`<section class="info"><h3>${key}</h3><p>${esc(val)}</p></section>`).join('')}
    <div class="studyLine">${icon('clock',15)}${esc(c.cost)}<span class="rule"></span>${esc(c.depth)}</div>
    <div class="connections">${detail?nodeButton(detail.id,'查看图谱','graph'):''}${topicIds.slice(0,3).map(id=>nodeButton(id,nodes.get(id).zh,'arrow')).join('')}${fbButton(c,'study')}</div>`;
}
function detail(c){
  const pos=local.ids.indexOf(c.id), current=local.detailTab||'lead';
  const confidence=matchedAction(c,familiarity);
  const answers=[familiarity,['valuable','not_now'],['unexpected','expected']].map(g=>matchedAction(c,g)).filter(Boolean);
  const review=data.review.find(t=>t.id===c.id);
  const show=seenCard(c);
  const feedbackLabels={first:'第一次听说',heard:'听过',understand:'已了解',master:'已掌握',valuable:'有价值',not_now:'暂时没用',unexpected:'出乎意料',expected:'符合预期'};
  const feedbackButton=(word,k,alt,ic)=>{
    const match=k||alt;
    const label=match?feedbackLabels[match]:word;
    return btn('fb',label,k?'check':ic,'reaction',`data-val="${alt}" aria-pressed="${!!k}"`);
  };
  const originLabel=c.origin_count>1?'来源 · '+c.origin_count:'原文与出处';
  const star=fbButton(c,'star',true);
  return `<article class="panel detail"><div class="detailBar">
     ${btn('back','列表','left','back')}<span class="count">${pad(pos+1)} <i>/ ${pad(local.ids.length)}</i></span>
     ${ib('prev','上一条','left','',!pos?'disabled':'')}${ib('next','下一条','right','',pos===local.ids.length-1?'disabled':'')}
     <span class="spacer"></span>${fbButton(c,'later',true)}${star}${btn('toggleRead',show?'已读':'标为已读',show?'check':'book',show?'marked':'markRead')}
    </div>
    <div class="reading" tabindex="0">
      <div class="meta">${tag(c.kind)}<span>${esc(c.domain)}</span><span class="rule"></span>${esc(lanes[c.lane]||c.lane)}<span class="spacer"></span>
        <span class="time">${icon('clock',14)}${esc(c.cost)}</span></div>
      <h2>${esc(c.title)}</h2>${c.en&&c.en!==c.title?`<div class="english">${esc(c.en)}</div>`:''}
      <div class="sourceLine">${link(c.url,c.source_name||'查看原文')||esc(c.source_name||'尚无原文链接')}<span>${c.published?'· '+esc(dayOnly(c.published)):'· 未提供日期'}</span>
        ${review?btn('practice',review.ready?'可以复习':'复习计划','book','bare',`data-val="${esc(c.id)}"`):''}</div>
      ${tabs({lead:'导读',why:'推荐依据',origin:originLabel},current,'readTab')}
      <div class="sheet">${current==='why'?explanation(c):current==='origin'?sourceNotes(c):dailyLead(c)}</div>
    </div>
    <footer class="reactBar">
       ${feedbackButton('第一次听说',confidence,confidence||'first','spark')}
       ${feedbackButton('有价值',matchedAction(c,['valuable','not_now']),matchedAction(c,['valuable','not_now'])||'valuable','heart')}
       ${feedbackButton('出乎意料',matchedAction(c,['unexpected','expected']),matchedAction(c,['unexpected','expected'])||'unexpected','bolt')}
       <span class="spacer"></span>${btn('feedback',answers.length?'反馈 '+answers.length+'/3':'更多反馈','feedback','moreReaction')}
    </footer></article>`;
}
function exportsDialog(){
  const r=activeReport||data.today;
  dialog('导出当前报告',`<p>${esc(r.day)} · ${esc(r.title)}</p><p class="muted">Markdown 适合阅读和导入笔记，JSON 保留结构化字段与当前反馈。文件仅下载到本机。</p>
     <div class="exportRow">${downloads(r.kind,r.day)}</div>`);
}
function practice(key,show=false){
  const queue=data.review.filter(r=>data.saved.some(x=>x.id===r.id));
  const card=queue.find(x=>x.id===key)||queue[0];
  if(!card)return dialog('复习计划',empty('还没有研究中的条目','在日报中选择「深入研究」后，第二天可回到这里自测。'));
  const c=data.saved.find(x=>x.id===card.id);
  const count=queue.filter(x=>x.ready).length;
  dialog('复习计划',`<div class="practice">
    <div class="meta">${tag('concept',card.ready?'今天可复习':'下次 '+card.due)}<span>待复习 ${count} / ${queue.length}</span></div>
    <h2>${esc(c.title)}</h2><p>${esc(c.problem||'用自己的话解释这个概念。')}</p>
    ${show?`<div class="promptBox"><p>${esc(c.summary)}</p></div><p>${esc(c.example)}</p>
      <p>${link(c.url,'核对原文')}</p><h3>回想得怎么样？</h3><div class="tools">${Object.entries({again:'再练一次',recalled:'能解释',apply:'能应用'}).map(([k,v])=>btn('review',v,'',k==='recalled'?'primary':'',`data-val="${k}" data-id="${esc(c.id)}"`)).join('')}</div>`:
      btn('reveal','查看参考答案','book','primary',`data-val="${esc(c.id)}"`)}
    <p class="muted">复习只安排下次练习时间，不自动修改理解程度。可随时在日报中取消深入研究。</p>
    ${queue.length>1?`<div class="queueList">${queue.map(r=>btn('practice',data.saved.find(y=>y.id===r.id).title,'book','bare',`data-val="${esc(r.id)}"`)).join('')}</div>`:''}
    </div>`);
}
