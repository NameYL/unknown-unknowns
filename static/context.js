'use strict';

// Keep private records on a dedicated, same-origin surface. No filenames, queries, draft keys
// or pasted text in the URL, app state API, local storage, public search or telemetry.
const ctxPlatforms={auto:'自动识别',chatgpt:'ChatGPT',browser:'浏览历史',wechat:'微信',qq:'QQ',claude:'Claude',deepseek:'DeepSeek',
  telegram:'Telegram',codex:'Codex',chatlab:'ChatLab',generic:'通用对话',notes:'个人笔记'};
const ctxKinds={goal:'目标线索',decision:'决策线索',preference:'习惯与约束',question:'提过的问题',other:'其他发言',reply:'AI 回复',mention:'仅主题',visit:'浏览线索'};
const ctxAccess={topics:'仅主题',text:'脱敏文本'};
const ctxHeader={'X-UU-Context':'local-v1'};
const ctxView={home:'我的主题',discover:'后续资料',search:'对话检索',batches:'导入记录'};
const ctxRole=x=>x==='visit'?'浏览记录':x==='assistant'?'AI 回复':'本人';
const ctxVisitAccess={topics:'仅主题',text:'脱敏标题与站点'};
const ctxAttrs=val=>'data-val="'+esc(val)+'"';
const ctxPlatform=v=>ctxPlatforms[v]||'通用对话';
const ctxWhen=x=>x?dayOnly(x):'未注明时间';
const ctxNotes=[
 ['chatgpt','ChatGPT','官方 ZIP 或对话 JSON','包括多份编号文件。沿当前分支读取文字，跳过系统、工具消息与附件。'],
 ['browser','浏览历史','Chrome、Safari、Edge、Firefox','支持浏览历史 ZIP、JSON、CSV 和部分历史数据库副本。仅选择你本人的记录，建议先按时间和站点缩小范围。'],
 ['claude','Claude','ZIP 或 conversations.json','提取 human 与 assistant 文字，跳过上传文档和工具信息。'],
 ['wechat','微信','复制的文字、CSV、ChatLab','支持带发送者的可读记录。先选择自己的身份，只保留本人的发言。'],
 ['qq','QQ','旧版 TXT、CSV、ChatLab','支持消息管理器导出的文本和常见中文编码。群聊按发送者筛选。'],
 ['telegram','Telegram','桌面版 result.json','支持单个会话和完整导出里的 chats.list，需确认自己的发送者身份。'],
 ['deepseek','DeepSeek','历史 ZIP 或 JSON','兼容旧版 mapping 消息树和新版 chat_sessions 会话目录。只读当前分支的提问与回答。'],
 ['codex','Codex','会话 JSONL','读取可见的用户消息和助手回复，忽略命令、工具结果及重复的内部事件。'],
 ['notes','个人笔记','Markdown、TXT、Org、RST','只选择自己的文件，按篇导入。普通 TXT 需要指定个人笔记格式。']
];
async function ctxCall(action,payload={},keepalive=false){
  const response=await fetch('/api/context/'+action,{method:'POST',headers:{...ctxHeader,'Content-Type':'application/json'},
      cache:'no-store',body:JSON.stringify(payload),keepalive,redirect:'error'});
  const result=await response.json();
  if(!response.ok)throw new Error(result.error||'本地处理未完成');
  if(page==='context'&&payload.token&&payload.token===local.draft?.token&&
     ['actors','review','page','samples'].includes(action))ctxExpireLater(local);
  return result;
}
function ctxExpireLater(ref){
  clearTimeout(ref.expireTimer);
  const ttl=ref.draft.ttl*60000;
  ref.expires=Date.now()+ttl;
  ref.expireTimer=setTimeout(()=>ctxExpire(ref),ttl);
}
function ctxExpire(ref){
  if(page!=='context'||ref!==local||!ref.draft||ref.confirming||Date.now()<ref.expires)return;
  contextLeave(ref);
  if(modal.open)modal.close();
  local={summary:ref.summary,importing:true,uploadError:'临时预览已过期并清除，未保存这批记录。请重新选择文件。'};
  render();
}
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&page==='context'&&local.expires)ctxExpire(local)});
function contextLeave(ref){
  if(!ref)return;
  clearTimeout(ref.actorTimer);
  clearTimeout(ref.expireTimer);
  if(ref.xhr)ref.xhr.abort();
  const token=ref.draft?.token||ref.uploadToken;
  if(token&&!ref.confirming)ctxCall('discard',{token},true).catch(()=>{});
  ref.draft=ref.review=null;
}
window.addEventListener('pagehide',()=>{if(page==='context')contextLeave(local)});
window.addEventListener('pageshow',e=>{if(e.persisted&&page==='context'){local={};if(modal.open)modal.close();render()}});
document.addEventListener('close',e=>{
  if(e.target.id==='modal'&&!e.target.open&&e.target.querySelector('.ctxGuide,.ctxSample')){
    e.target.replaceChildren();
    if(page==='context')delete local.inspection;
  }
},true);
async function ctxLoad(ref){
  ref.loading=true;
  try{
    const result=await ctxCall('overview');
    if(page!=='context'||local!==ref)return;
    ref.summary=result;ref.error='';
    if(ref.view==='search')ref.found=await ctxCall('search',ref.scope||{});
    if(ref.view==='discover')ref.discovery=await ctxCall('discover',{days:ref.days||30});
  }catch(e){ref.error=e.message}
  finally{
    ref.loading=false;
    if(page==='context'&&local===ref)render();
  }
}
async function contextRefresh(){
  if(local.draft||local.xhr){toast('请先完成或取消预览');return}
  await ctxLoad(local);
}
function contextPage(){
  if(!local.summary){
    if(!local.loading&&!local.error)ctxLoad(local);
    return empty(local.error||'正在打开个人上下文',local.error?'请检查本地数据库状态':'',local.error?btn('reload','重试','reload'):'');
  }
  const active=local.summary.totals.messages>0;
  const content=local.draft?ctxPreview():local.xhr?ctxProgress():local.importing||!active?ctxImport(active):ctxLibrary();
  return `<div class="ctxRoot">${content}</div>`;
}
function ctxIllustration(){
  return `<svg class="ctxIllustration" width="260" height="130" viewBox="0 0 260 130" fill="none" aria-hidden="true">
   <g stroke="#429885" stroke-width="1.3" opacity=".63" stroke-dasharray="3.5 4">
    <path d="M48 24Q98 4 136 50T219 82M42 107Q101 135 145 81T235 41"/></g>
   <circle cx="35" cy="28" r="4" fill="#da985a"/><circle cx="211" cy="15" r="5" fill="#409986"/>
   <g transform="translate(54 21) rotate(-13 42 38)"><rect x="0" y="0" width="83" height="77" rx="10" fill="#c0e1d6" stroke="#65ac98"/>
   <path d="M16 21h45M16 32h39M16 43h26" stroke="#599c89" stroke-width="3.8" stroke-linecap="round"/></g>
   <g transform="translate(100 22) rotate(8 48 43)">
    <path d="M0 12A12 12 0 0 1 12 0H88A12 12 0 0 1 100 12V62A12 12 0 0 1 88 74H37L17 89V74H12A12 12 0 0 1 0 62Z" fill="#fff" stroke="#80beaa" stroke-width="1.3"/>
    <path d="M19 20h34M19 33h61M19 46h45" stroke="#95ccbc" stroke-width="4" stroke-linecap="round"/>
    <circle cx="89" cy="69" r="18" fill="#087364"/><path d="M89 60v18M80 69h18" stroke="#fff" stroke-width="2.5" stroke-linecap="round"/>
   </g>
   <path d="M223 94l3 8 8 3-8 3-3 8-3-8-8-3 8-3z" fill="#de9e5b"/>
  </svg>`;
}
function ctxSteps(step){
  return `<div class="ctxSteps" aria-label="导入进度">${['选择文件','核对范围','保存到本机'].map((v,i)=>`<span class="${i<=step?'done':''}" ${i===step?'aria-current="step"':''}><b>${i<step?icon('check',14):i+1}</b>${v}</span>`).join('')}</div>`;
}
function ctxImport(active){
  const selected=local.format||'auto';
  const web=selected==='browser';
  return heading(active?'从其他平台补充历史记录。重复记录会在确认前标出。':'从对话、浏览历史和笔记中找回过去的问题，发现值得继续探索的方向。',
      (active?btn('ctxCancel','返回主题','left'):'')+btn('ctxGuide','支持的格式','info'),active?'导入个人上下文':'个人上下文')+
   `<section class="panel ctxImport">
     <div class="ctxRow">${ctxSteps(0)}<span class="spacer"></span><span class="ctxSafe">${icon('lock',14)} 仅在本机处理</span></div>
     <div class="ctxDrop" id="ctxDrop">
       <div><h2>${web?'找回看过却没问过的主题':'把上次的思考接起来'}</h2>
        <p>${web?'拖入浏览历史文件。导出时请只选历史记录，取消密码、银行卡和其他数据。':'拖入导出包，或从电脑中选择文件。ChatGPT 的 ZIP 可以直接使用。'}</p>
        <div class="tools"><select id="ctxFormat" aria-label="文件来源">${options(ctxPlatforms,selected)}</select>
          ${btn('ctxPick','选择文件','upload','primary')}${web?btn('ctxWebHelp','如何准备','info'):btn('ctxPaste','粘贴文字','copy')}
          <input type="file" hidden id="ctxFiles" multiple ${web?'':'accept=".zip,.json,.jsonl,.ndjson,.csv,.tsv,.md,.txt,.markdown,.rst,.org"'}></div>
        <small>${web?'仅从页面标题匹配主题，按日期和站点汇总。不保存完整地址，默认不保存标题和站点名称。':'支持多选。聊天附件会跳过，确认前仅作临时预览。'}</small>
       </div>${ctxIllustration()}
     </div>
     ${local.uploadError?`<div class="ctxError" role="alert">${esc(local.uploadError)}</div>`:''}
     <section class="ctxImportHelp"><div class="ctxRow"><h3>从哪里开始</h3><span class="spacer"></span>${btn('ctxTemplate',web?'浏览历史 CSV 模板':'下载 CSV 模板','download','bare')}</div>
       <div class="ctxSources">${ctxNotes.map(([key,label,format,hint],i)=>`<button type="button" data-do="ctxSource" data-val="${key}" aria-pressed="${selected===key}" class="ctxSource"><span class="ctxSourceIcon s${i%6}">${icon(['spark','browser','layers','context','context','arrow','signals','model','book'][i],19)}</span>
          <span><strong>${label}</strong><small>${format}</small></span>${icon('right',15)}</button>`).join('')}</div>
       <div class="ctxNote">${selected!=='auto'?esc(ctxNotes.find(n=>n[0]===selected)?.[3]||'按所选来源解析。请先查看支持的格式。'):'也可导入通用消息格式。QQ、微信需要可读的明文记录，无法直接读取客户端数据库或迁移备份。'}</div></section>
    </section>
    <div class="ctxPrivacy">${icon('lock',16)}<p>只读取你明确选择的文件。对话与公开资料分开保存，导入不调用模型、不更改熟悉程度。脱敏可能遗漏敏感信息，请先检查。${btn('ctxPrivacy','数据如何使用','right','bare')}</p></div>`;
}
function ctxProgress(){
  return heading('上传和解析都在这台电脑完成。','', '读取导出文件')+`<section class="panel ctxImport">${ctxSteps(0)}
     <div class="ctxProgress">${icon('upload',32)}<h2 id="ctxStage">正在读取本机文件</h2>
     <progress id="ctxUpload" max="100"></progress><small id="ctxProgressMessage">大文件需要更多时间，预览完成前请保持本页打开。</small>
     ${btn('ctxAbort','取消读取','close')}</div></section>`;
}
function ctxReviewForm(){
  const d=local.draft,f=local.rules;
  const web=d.platform==='browser';
  const hints=web?{topics:'仅保留匹配主题、日期和去重与统计所需标识。站点名称和页面标题都不保存。',
    text:'额外保存脱敏标题和站点名称，便于检索核对。不保存完整网址、路径、参数和具体访问时刻。'}:
    {topics:'仅保留匹配主题、日期、平台和去重标识。不会保存正文和会话标题。',text:'可搜索对话和整理背景。标题与发言会以可读文字保存在本机。'};
  const selectActor=d.actor_count?`<label class="ctxActor">确认哪位发言人是你
    ${d.actor_count>150?`<input type="search" id="ctxFindActor" placeholder="搜索昵称或编号末四位" aria-label="查找发言人">`:''}
    <select id="ctxSender" name="sender" required>${ctxActors(d.actors,f.sender)}</select>
    <small>共 ${num(d.actor_count)} 位发言人。只保存你选中的身份。若昵称重名且无法区分，请先整理数据。</small></label>`:'';
  const replies=d.counts.replies&&!d.actor_count?`<label class="ctxCheck"><input type="checkbox" id="ctxReply" name="replies" ${f.replies?'checked':''} ${f.mode==='text'?'':'disabled'}>同时保留 AI 的文字回复</label><small>只用于回看。AI 的说法不用于判断你的兴趣、决定和掌握程度。</small>`:'';
  return `<form id="ctxRules" class="panel ctxRules" autocomplete="off">
     <h2>保存哪些内容</h2>${selectActor}
     <fieldset><legend>在本机保留</legend>
     ${Object.entries(web?ctxVisitAccess:ctxAccess).map(([k,v])=>`<label class="ctxMode"><input type="radio" name="mode" value="${k}" ${f.mode===k?'checked':''}><span><b>${v}</b><small>${hints[k]}</small></span></label>`).join('')}</fieldset>
     ${replies}
     <label class="ctxCheck"><input type="checkbox" name="skip_masked" ${f.skip_masked?'checked':''}>跳过检测到敏感片段的记录</label>
     <small>${web?'检查站点和页面标题。':'同时检查标题与发言。'}漏检仍有可能，可逐条核对并排除。</small>
     <div class="ctxDates">${input('开始日期','after',f.after,'date')}${input('结束日期','before',f.before,'date')}</div>
     <small>按 ${esc(data.settings.tz)} 的本地日期筛选。设置日期会排除时间未知的消息。</small>
     <label>${web?'筛选浏览记录':'筛选会话'}<input type="search" name="query" value="${esc(f.query)}" placeholder="${web?'标题或站点包含…':'会话标题或本人发言包含…'}" maxlength="150"></label>
     <small>${web?'只保留匹配的标题或站点。可按站点取消勾选。':'匹配后将包含所选会话在日期范围内的发言。可逐项取消勾选。'}</small>
     <button class="btn" type="submit">${icon('filter')}更新预览</button>
   </form>`;
}
function ctxActors(list,selected){
  return option('','请选择自己的身份',selected)+list.map((a,i)=>option(a.who,
    (a.label||'发言人 '+(i+1))+(a.hint?' · 尾号 '+a.hint:'')+(a.owner?' · 文件标记的导出者':'')+' · '+num(a.count)+' 条',selected)).join('');
}
function ctxPreview(){
  const d=local.draft,c=d.counts;
  const web=d.platform==='browser',b=d.browser_skips||{};
  const info=[d.files+' 个文件',num(c.threads)+(web?' 个站点':' 个会话'),num(c.messages)+(web?' 条浏览记录':' 条可见文字'),
      c.first?ctxWhen(c.first)+' 至 '+ctxWhen(c.latest):'未注明日期'].join(' · ');
  const flags=[[b.private,'条私密、搜索或非公开页面已跳过'],[b.empty,'条缺标题或时间的记录已跳过'],
    [b.redirect,'条刷新、重定向或子页面已跳过'],[d.ignored_files,web?'个非历史文件已跳过':'个非对话文件已跳过'],[d.skipped,'个非文字、隐藏或未选分支条目已跳过'],
    [d.duplicates,'条批内重复已合并'],[d.invalid_threads,'个会话的分支不完整，已跳过'],
    [d.fallbacks,'个会话缺当前分支标记，取最近可识别的路径'],[d.truncated,'条长消息仅保留前 96,000 字'],
    [d.missing_dates,'条消息缺少有效时间']].filter(x=>x[0]).map(x=>num(x[0])+' '+x[1]);
  return heading(info,btn('ctxCancel','取消并清除预览','close'),ctxPlatform(d.platform)+' · 导入预览')+
    `<div class="ctxRow ctxStage">${ctxSteps(1)}<span class="spacer"></span><small>临时预览闲置 ${d.ttl} 分钟后清除</small></div>
    ${web?'<p class="ctxNote">同一站点、同一天、同一标题合并为一条。请排除共享设备上其他人的记录。站点筛选和敏感检测可能有遗漏。</p>':''}
    ${flags.length?`<details class="ctxReport"><summary>解析说明 · ${esc(flags[0])}</summary>${flags.slice(1).map(x=>`<p>${esc(x)}</p>`).join('')}</details>`:''}
    <div class="ctxSplit">${ctxReviewForm()}<section class="panel ctxMain" id="ctxResult">${ctxResult()}</section></div>`;
}
function ctxSamples(items){
  return items.map(x=>`<article class="ctxSample"><div class="meta">${x.role==='visit'?esc(x.title):ctxRole(x.role)}<span>${esc(ctxWhen(x.at))}</span>${x.masked?tag('foundation','已遮盖敏感片段'):''}</div>
     <p>${esc(x.excerpt)}</p>${x.tags.length?`<small>匹配 · ${x.tags.map(esc).join(' / ')}</small>`:''}</article>`).join('');
}
function ctxResult(){
  const v=local.review;
  if(local.reviewError)return empty('无法生成预览',local.reviewError,btn('ctxCancel','重新选择文件','left'));
  if(!v)return empty(local.reviewing?'正在检查会话与重复记录…':'先确认你的发言身份','当前没有保存任何记录。');
  const c=v.counts,changes=c.added+c.upgraded;
  const web=local.draft.platform==='browser';
  const enabled=changes>0&&!local.dirty&&!local.reviewing&&!local.confirming;
  return `<div class="ctxRow"><h2>${local.dirty?'需要更新预览':changes?'将保存 '+num(changes)+' 条记录':'没有待保存的新增记录'}</h2>
    <span class="spacer"></span>${btn('ctxConfirm',local.confirming?'正在保存…':'确认导入','check','primary',!enabled?'disabled':'')}</div>
    <div class="ctxCounts">${[['新增',c.added],['补充文本',c.upgraded],['重复跳过',c.duplicates],
       [v.mode==='topics'?'未匹配主题':'含脱敏处理',v.mode==='topics'?c.omitted:c.masked]].map(([name,n])=>`<div><strong>${num(n)}</strong><small>${name}</small></div>`).join('')}</div>
    <p class="ctxNote">${web?(v.mode==='topics'?'只保存标题匹配到主题的记录。需要按标题检索，可以选择「脱敏标题与站点」。':'网页标题和站点可在本机检索。标题不会进入对话背景。'):v.mode==='topics'?'仅保存有匹配的本人主题。想保留没有匹配到主题的提问，可以选择「脱敏文本」。':'保存前请检查摘录，自动遮盖可能有遗漏。'+(c.replies?'所选范围含 '+num(c.replies)+' 条 AI 回复。':'仅保存本人发言。')}
      ${c.skipped_masked?'已自动跳过 '+num(c.skipped_masked)+' 条含敏感片段的记录。':''}
      ${c.manual?'已逐条排除 '+num(c.manual)+' 条。':''}</p>
    ${v.topics.length?`<div class="ctxChips">${v.topics.slice(0,12).map(t=>`<span>${esc(t.name)} <b>${num(t.count)}</b></span>`).join('')}</div>`:''}
    <details class="ctxExample" ${v.items.length?'open':''}><summary>脱敏预览 · 最近 ${v.items.length} 条${web?'页面标题':'范围内的发言'}</summary>${ctxSamples(v.items)}</details>
    <div class="ctxRow"><h3>匹配${web?'站点':'会话'} · ${num(v.total)}</h3><span class="spacer"></span>${btn('ctxSelectAll','全选','','bare')}${btn('ctxSelectNone','全不选','','bare')}</div>
    <div class="ctxThreadList">${v.threads.map(t=>`<div><label class="ctxCheck">
        <input type="checkbox" data-thread="${esc(t.thread)}" ${t.selected?'checked':''}>
        <span>${esc(t.title||'未命名会话')}<small>${esc(ctxWhen(t.latest))} · ${web?'网页':'本人'} ${num(t.num)} 条</small></span></label>
        ${t.selected?btn('ctxPeek','逐条核对','search','bare',ctxAttrs(t.thread)+(local.reviewing||local.dirty||local.confirming?' disabled':'')):''}</div>`).join('')}</div>
      ${ctxPager('ctxPage',v.offset,25,v.total)}`;
}
function ctxPager(action,offset,size,total){
  if(total<=size)return '';
  return `<div class="pager">${btn(action,'上一页','left','',offset?ctxAttrs(Math.max(0,offset-size)):'disabled')}
    <span>${num(offset+1)} – ${num(Math.min(total,offset+size))} / ${num(total)}</span>
    ${btn(action,'下一页','right','',offset+size<total?ctxAttrs(offset+size):'disabled')}</div>`;
}


function ctxLibrary(){
  const v=local.summary,m=v.totals;
  const view=local.view||'home';
  const tabsHere=m.visits?{home:'我的主题',web:'浏览线索',discover:'后续资料',search:'记录检索',batches:'导入记录'}:ctxView;
  const stats=m.visits?[['浏览站点',m.sites,'browser'],['浏览天数',m.visit_days,'calendar'],['本人发言',m.own,'context'],['匹配主题',v.topics.length,'signals']]:
    [['平台',m.platforms,'layers'],['会话',m.threads,'context'],['本人发言',m.own,'book'],['匹配主题',v.topics.length,'signals']];
  const headingTools=btn('ctxPrivacy','隐私说明','lock')+btn('ctxImport','导入记录','upload','primary');
  return heading(m.visits?`${num(m.platforms)} 类来源 · ${num(m.threads)} 个会话 · ${num(m.visits)} 条网页记录。浏览、本人发言和熟悉程度分开记录。`:'只从你自己的话里寻找主题。提及次数和熟悉程度分开记录。',headingTools)+
   (local.receipt?`<div class="ctxReceipt"><span>${icon('check')} ${esc(local.receipt)}</span>${ib('ctxReceipt','收起提示','close')}</div>`:'')+
   `<section class="panel ctxStats">${stats.map(([name,n,i])=>`<div><span class="ctxSourceIcon">${icon(i,18)}</span><div><small>${name}</small><strong>${num(n)}</strong></div></div>`).join('')}</section>
      <div class="ctxRow ctxToolbar">${tabs(tabsHere,view,'ctxView')}<span class="spacer"></span>
       ${['home','search'].includes(view)&&m.retained&&!(view==='search'&&(local.scope?.platform==='browser'||local.scope?.role==='visit'))?btn('ctxHandoff','整理对话背景','copy','',ctxAttrs('scope')):''}</div>
      ${view==='search'?ctxSearch():view==='batches'?ctxBatches():view==='web'?ctxBrowsing():view==='discover'?ctxDiscovery():ctxHome()}`;
}
function ctxReading(t){
  if(!t.visits)return '';
  if(t.count)return t.questions?'问过也看过':'提过也看过';
  if(t.days>=2)return t.sites>1?'多日 · 多站':'多日 · 单站';
  return '单日线索';
}
function ctxBrowsing(){
  const v=local.summary;
  const topics=v.topics.filter(t=>t.visits).sort((a,b)=>b.days-a.days||b.sites-a.sites||b.last_visit.localeCompare(a.last_visit));
  const focus=local.webFocus||'open';
  const group={open:topics.filter(t=>!t.count&&t.days>=2),both:topics.filter(t=>t.count),all:topics};
  const label={open:'多日浏览，未提及',both:'提过也看过',all:'全部主题'};
  const chart=new Map(v.browsing.map(d=>[ctxWhen(d.at),d]));
  const end=ctxWhen(v.browsing[0].at),base=Date.parse(end);
  const dates=Array.from({length:28},(_,i)=>new Date(base-(27-i)*86400000).toISOString().slice(0,10));
  const max=Math.max(1,...dates.map(date=>chart.get(date)?.visits||0));
  return `<section class="panel ctxMain ctxActivity">
    <div class="ctxRow"><h2>浏览记录分布</h2><span class="spacer"></span>
     ${btn('ctxVisits','查看浏览记录','search','bare')}</div>
    <p class="ctxNote">截至 ${end} 的 28 天里，单日最多保留 ${num(max)} 条网页记录。点柱形可核对当天的内容。</p>
    <div class="ctxBars">${dates.map(day=>{
      const d=chart.get(day);
      const description=day+(d?' · '+num(d.visits)+' 条记录 · '+num(d.sites)+' 个站点':' · 没有导入记录');
      return `<button type="button" title="${description}" aria-label="${description}" data-do="ctxDay" data-val="${day}" ${d?'':'disabled'}>
        <b style="height:${d?Math.max(9,d.visits/max*100):4}%"></b></button>`;
    }).join('')}</div>
    <div class="ctxRow"><small>${dates[0]}</small><span class="spacer"></span><small>${end}</small></div>
    </section>
    <div class="ctxSplit ctxDashboard ctxWebPanel"><section class="panel ctxMain">
      <h2>浏览透露了哪些兴趣线索</h2>
      ${tabs(Object.fromEntries(Object.keys(label).map(k=>[k,label[k]+' '+num(group[k].length)])),focus,'ctxWebFilter')}
      ${group[focus].map(t=>`<article class="ctxTopic ctxVisitTopic">
        <div><button data-do="ctxTopic" class="ctxStrong" data-val="${esc(t.id)}">${esc(t.name)} ${icon('right',14)}</button>
         <small>${ctxReading(t)} · 最近 ${esc(ctxWhen(t.last_visit))}</small></div>
        <div class="ctxAmount"><strong>${num(t.days)} 天 · ${num(t.sites)} 个站点</strong><small>${num(t.visits)} 条浏览 · ${num(t.count)} 条本人发言</small></div>
      </article>`).join('')||empty(focus==='open'?'还没有只在多日浏览中出现的主题':focus==='both'?'暂未匹配到相同的主题':'标题暂未匹配到已知概念',
        '主题由本地知识档案和词表匹配，可以先查看保留的记录。',btn('ctxVisits','查看浏览记录','search'))}
    </section><section class="panel ctxMain ctxMethod">
      <h2>这些线索怎么用</h2>
      <h3>从看过但没提过的主题开始</h3><p>至少两天有相关网页标题，同时已导入的本人发言里没有匹配到。点进主题看证据，再决定是否关注。</p>
      <h3>用两个来源互相核对</h3><p>你在对话里提过，又在网页标题中碰到的概念，会列在「提过也看过」。只有本人发言可以进入对话背景。</p>
      <h3>把浏览当作弱线索</h3><p>同一站点同一天的相同标题只计一次。站点按主机名区分。浏览器可能只提供最近访问，页面也可能只是被打开。这里无法判断阅读时长和理解程度。</p>
      ${btn('ctxWebHelp','浏览历史导入说明','info','bare')}</section></div>`;
}
function ctxHome(){
  const v=local.summary;
  const terms=local.showAll?v.topics:v.topics.slice(0,10);
  return `<div class="ctxSplit ctxDashboard">
     <div class="ctxColumn">
     <section class="panel ctxMain">
       <div class="ctxRow"><h2>${v.totals.visits?'对话与浏览中的主题':'曾经提到的主题'}</h2><span class="spacer"></span><small>已关注 ${v.following.length} 个</small></div>
       <p class="ctxNote">优先展示在多个会话中提过的主题。主动关注后才会参与推荐，独立探索保持原有规则。</p>
       ${terms.length?terms.map(t=>{
          const known=nodes.get(t.id);
          const level=!known?'词表命中':t.level?'L'+t.level+' · '+levels[t.level]:'待自评';
          const names=t.platforms.map(ctxPlatform).join(' · ');
          return `<article class="ctxTopic">
            <div><button class="ctxStrong" data-do="ctxTopic" data-val="${esc(t.id)}">${esc(t.name)} ${icon('right',14)}</button>
             <small>${esc(names)} · ${esc(level)}</small></div>
            <div class="ctxAmount"><strong>${t.threads?num(t.threads)+' 个会话':ctxReading(t)}</strong><small>${t.days?'浏览 '+num(t.days)+' 天':num(t.count)+' 条发言'}</small></div>
            <div>${known?btn('ctxFollow',t.followed?'已关注':'关注',t.followed?'check':'plus','',ctxAttrs(t.id)+' aria-pressed="'+!!t.followed+'"'):t.link?btn('ctxReindex','关联节点','graph'):btn('ctxCreate','建档','plus','',ctxAttrs(t.id))}</div>
          </article>`;
        }).join(''):empty('还没有匹配知识词表','脱敏文本仍可全文检索。可以在知识档案里补充相关概念和别名。',btn('model','查看知识档案','model'))}
        <div class="ctxRow ctxReindex">${v.topics.length>10?btn('ctxMore',local.showAll?'收起':'展开全部 '+v.topics.length+' 个主题','layers','bare'):''}
          <span class="spacer"></span>${btn('ctxReindex','重新匹配主题','reload','bare')}</div>
     </section>
     ${v.totals.visits?`<section class="panel ctxMain"><div class="ctxRow"><h2>看过但没提过</h2><span class="spacer"></span>${btn('ctxView','浏览线索','browser','bare',ctxAttrs('web'))}</div>
       ${v.topics.filter(t=>!t.count&&t.days>=2).slice(0,4).map(t=>`<button class="ctxRecent" data-do="ctxTopic" data-val="${esc(t.id)}"><span>${esc(t.name)}<small>浏览 ${t.days} 天 · ${t.sites} 个站点</small></span>${icon('right')}</button>`).join('')||'<p class="ctxNote">已导入的网页中，暂时没有只在浏览中出现且跨越多天的主题。</p>'}
     </section>`:''}
     ${v.totals.own?`<section class="panel ctxMain"><h2>最近谈过</h2>
       ${v.recent.map(t=>`<button class="ctxRecent" data-do="ctxThread" data-val="${esc(t.thread)}"><span>${esc(t.title||'未命名会话')}<small>${ctxPlatform(t.platform)} · ${esc(ctxWhen(t.latest))} · 本人 ${num(t.count)} 条</small></span>${icon('right')}</button>`).join('')||`<p class="ctxNote">当前只保留了主题。需要回看原文时，可以再次导入同一批记录，选择「脱敏文本」。</p>`}
     </section>`:''}</div>
     <div class="ctxColumn">
      <section class="panel ctxMain ctxNext"><div class="ctxRow">${icon('spark',20)}<h2>顺着旧问题，发现新方向</h2></div>
       <p class="ctxNote">这些概念和你关心的主题有关，未在导入记录中匹配到，且自评低于 L2。</p>
       ${btn('ctxView','查看近期入库的相关资料','flow','bare',ctxAttrs('discover'))}
       ${v.suggestions.slice(0,4).map(g=>{
         const a=nodes.get(g.source),b=nodes.get(g.target);
         if(!a||!b)return '';
         return `<div class="ctxGap"><div class="meta">${esc(edgeLabels[g.kind]||'已有关系')} · ${esc(b.domain)}</div>
           <div class="ctxPath"><button data-do="ctxTopic" data-val="${esc(g.source)}">${esc(a.zh)}</button>${icon('arrow',15)}
             <button data-do="node" data-val="${esc(g.target)}">${esc(b.zh)}</button></div>
           <p>${esc(g.reason&&g.reason!=='手动设置'?g.reason:b.description)}</p>
           ${btn('keyword','找本地资料','search','bare',ctxAttrs(b.zh))}</div>`;
       }).join('')||`<p class="ctxNote">暂时没有符合条件的关联，可以从知识图谱继续探索。</p>`}
      </section>
      <section class="panel ctxMain"><h2>找回之前的思路</h2>
       <div class="ctxChips">${Object.entries(v.intents).map(([k,n])=>`<button data-do="ctxIntent" data-val="${esc(k)}">${esc(ctxKinds[k])} <b>${num(n)}</b></button>`).join('')||'<small>保存文本后可以按发言类型查找。</small>'}</div>
       <p class="ctxNote">按措辞初步归类。提过的问题可能已解决，计划也可能后来有变。</p>
      </section>
     </div></div>`;
}
function ctxSearch(){
  const v=local.summary,r=local.found,s=local.scope||{},topic=v.topics.find(t=>t.id===s.topic);
  const controls=`<form id="ctxQuery" class="panel ctxMain" autocomplete="off">
    <div class="ctxQueryTop"><div class="searchInput">${icon('search',16)}
       <input name="q" value="${esc(s.q)}" type="search" placeholder="搜索已保存的文字和标题" maxlength="160" aria-label="私密关键词"></div>
       <select name="platform" aria-label="平台">${option('','所有平台',s.platform)}${v.sources.map(v=>option(v.platform,ctxPlatform(v.platform),s.platform)).join('')}</select>
       <select name="intent" aria-label="记录类型">${option('','所有记录',s.intent)}${options(ctxKinds,s.intent)}</select>
       <button class="btn primary" type="submit">检索</button>${btn('ctxReset','重置','','bare')}
    </div>
    <details class="ctxAdvanced" ${s.after||s.before||s.role||s.exact?'open':''}><summary>日期、角色与精确匹配</summary><div class="tools">
      ${input('从','after',s.after,'date')}${input('至','before',s.before,'date')}
      <label>记录角色<select name="role">${options({'':'全部',me:'仅本人',assistant:'仅 AI 回复',visit:'仅浏览'},s.role)}</select></label>
      <label class="ctxCheck"><input type="checkbox" name="exact" ${s.exact?'checked':''}>精确短语</label></div></details>
    ${topic||s.thread||s.batch||s.evidence_only?`<div class="ctxRow ctxScope"><span>${s.evidence_only?'只搜本人发言及网页标题':topic?'主题 · '+esc(topic.name):s.thread?(s.role==='visit'?'已限定到一个站点':'已限定到一个会话'):'已限定到一个导入批次'}</span>
      ${topic?.node?nodeButton(topic.id,'查看知识图谱','graph','bare'):''}
      ${topic?btn('keyword','搜本机资料','search','bare',ctxAttrs(topic.name)):''}
      <span class="spacer"></span>${btn('ctxReset','清除范围','close','bare')}</div>`:''}</form>`;
  if(!r)return controls+empty('正在检索本机记录');
  return controls+`<section class="panel ctxMain ctxMatches"><div class="ctxRow"><h2>${num(r.total)} 条记录</h2><span class="spacer"></span>
         <small>${s.thread&&s.role!=='visit'?'按原始顺序':'按时间倒序'} · 私人检索</small></div>
      ${r.items.map(x=>`<article class="ctxHit"><div class="meta">${tag(x.role==='assistant'?'transfer':x.role==='visit'?'foundation':'concept',ctxKinds[x.intent]||'发言')}${ctxPlatform(x.platform)} · ${esc(x.role==='visit'||!x.length?ctxWhen(x.at):nowFmt(x.at))}<span class="spacer"></span>
      ${x.length&&x.role!=='visit'?btn('ctxAround','查看前后文','context','bare',ctxAttrs(x.id)):''}</div>
      ${x.length?`<button class="ctxStrong" type="button" data-do="${x.role==='visit'?'ctxSite':'ctxThread'}" data-val="${esc(x.thread)}">${esc(x.title||'未命名会话')}</button>
       <p>${esc(x.excerpt)}${x.length>480?'…':''}</p>`:`<small>${x.role==='visit'?'仅保留主题，未存站点名称和网页标题。':'仅保留主题，没有存储会话标题和正文。'}</small>`}
      ${x.labels.length?`<div class="ctxChips">${x.labels.map(k=>`<button data-do="ctxTopic" data-val="${esc(k)}">${esc(v.topics.find(t=>t.id===k)?.name||'历史主题')}</button>`).join('')}</div>`:''}</article>`).join('')||
        empty('没有匹配的记录','仅保留主题的记录不含正文。可以从“我的主题”进入，或者缩小检索词范围。',btn('ctxReset','查看全部','left'))}
      ${ctxPager('ctxSearchPage',r.offset,r.size,r.total)}</section>`;
}
function ctxBatches(){
  return `<section class="panel ctxMain"><h2>导入记录</h2><p class="ctxNote">每个批次可单独撤销。补充文本后，撤销该批次会恢复原先的主题记录。手动编辑的知识档案和历史报告会保留。</p>
   ${local.summary.batches.map(b=>`<article class="ctxBatch"><div class="ctxSourceIcon">${icon('layers')}</div>
     <div><strong>${ctxPlatform(b.platform)} · ${(b.platform==='browser'?ctxVisitAccess:ctxAccess)[b.mode]}</strong><small>${esc(nowFmt(b.created))} · ${num(b.threads)} ${b.platform==='browser'?'个站点':'个会话'}</small></div>
     <div><strong>新增 ${num(b.added)} 条</strong><small>补充文本 ${num(b.upgraded)} 条 · 已遮盖 ${num(b.masked)} 条</small></div>
     <div class="tools">${btn('ctxBatch','查看','search','',ctxAttrs(b.id))}${btn('ctxUndo','撤销','remove','bare',ctxAttrs(b.id))}</div>
   </article>`).join('')}</section>`;
}
function ctxWebHelp(){
  dialog('准备浏览历史文件',`<div class="ctxGuide">
    <h3>Chrome · Google 导出</h3><p>在 ${link('https://takeout.google.com/','Google 导出')} 中取消全选，仅选 Chrome 的历史记录。可直接选导出的 ZIP，也可选 History.json 或 BrowserHistory.json。只包含该次导出中可用的记录。</p>
    <h3>Safari · Mac</h3><p>在 Safari 的「文件」菜单里选「将浏览数据导出到文件」，仅勾选「历史记录」。选择生成的 ZIP 或其中的 History.json。${link('https://support.apple.com/zh-hans/guide/safari/ibrwebf10132/mac','Apple 说明')}</p>
    <h3>Chrome、Edge 和 Firefox 的独立历史副本</h3><p>已有自己的 Chromium History 或 Firefox places.sqlite 文件副本时，先选择「浏览历史」再选副本。为保证记录完整，建议复制前退出浏览器。只读历史表，不会扫描浏览器目录。文件上限为 512 MiB。</p>
    <h3>其他浏览器</h3><p>也可导入 CSV、TSV、JSON 或 JSONL，至少提供页面标题、完整网址和访问时间。表格可用 title、url、timestamp 三列。浏览记录没有完整内容时可能会被跳过。</p>
    <p>请排除密码、支付信息、私密站点或他人的记录。网页地址只在本机用于筛选和提取站点，阅读器不会打开页面。即使保留标题也不保存完整网址、访问时刻或搜索参数。</p>
    <div class="tools">${btn('ctxWebTemplate','下载浏览历史 CSV 模板','download')}${btn('close','知道了','check','primary')}</div></div>`,true);
}
function ctxGuide(){
  dialog('支持的文件与准备方法',`<div class="ctxGuide">
    ${ctxNotes.map(([id,name,format,note])=>`<h3>${name}</h3><p>${format}。${note}</p>`).join('')}
    <h3>其他来源</h3><p>通用 JSONL 每行一条，发送者必须明确。${btn('ctxWebHelp','了解浏览历史导入','browser','bare')}</p>
    <h3>文本示例</h3><pre>2026-11-02 09:30 我：如何理解并发模型？\n2026-11-02 09:32 同事：我们可以画一条时间线。</pre>
    <p>群聊请先核对身份。昵称相同时，建议用带 sender_id 的表格。没有日期的内容也能读取，但不会通过日期筛选。</p>
    <div class="tools">${btn('ctxTemplate','下载 CSV 模板','download')}${link('https://help.openai.com/en/articles/7260999-exporting-your-chatgpt-history-and-data','ChatGPT 导出说明')}${link('https://docs.chatlab.fun/cn/standard/chatlab-format','ChatLab 格式')}</div></div>`,true);
}
function ctxPrivacy(){
  dialog('个人上下文如何保存',`<div class="ctxGuide">
    <h3>文件只传到这台电脑的本地服务</h3><p>不扫描目录，不登录聊天账号，不跟随消息里的链接。文件经本机临时文件解析，预览结束后释放。取消、关闭或预览超时会清掉尚未确认的记录。导入不调用本地或云端模型。</p>
    <h3>选好保留的内容</h3><p>仅主题模式保存日期、平台、主题和去重所需标识。脱敏文本模式还会保存标题和消息，常见密钥、手机号和邮箱会尝试自动遮盖。人名、地址或商业信息可能遗漏，建议删去不希望保留的内容。请只导入有权使用的记录。</p>
    <h3>网页浏览和本人发言分开</h3><p>网页只从标题提取主题，按日期和站点汇总。会尝试过滤私密页面。默认不保留标题与站点名称，两种模式均不保留完整网址、具体访问时刻。浏览记录不会进入对话背景。</p>
    <h3>哪些内容会影响推荐</h3><p>只有主动关注的知识主题会参与排序，随时可以取消。聊天文本不会写入公开资料、知识节点、模型提示、RSS 或普通档案导出。个人库与自动备份分开。它是本机可读的 SQLite 文件，没有额外加密。</p>
    <h3>你可以随时撤销</h3><p>撤销会删除该批次和对应索引。你另存、复制的内容，以及自己编辑的档案和已经生成的报告不会被回收。手动下载或复制对话背景前，请检查是否有隐私信息。</p></div>`);
}


function ctxDownload(name,content,type){
  const url=URL.createObjectURL(new Blob([content],{type}));
  const a=document.createElement('a');a.href=url;a.download=name;a.click();
  setTimeout(()=>URL.revokeObjectURL(url),2000);
}
function ctxSuffix(file,kind){
  if(kind==='browser'&&/^history$/i.test(file.name))return 'sqlite';
  return file.name.split('.').at(-1).toLowerCase();
}
function ctxUploadOne(file,ref,kind,index,count,prior){
  return new Promise((resolve,reject)=>{
    const xhr=new XMLHttpRequest();
    ref.xhr=xhr;
    if(index===0)render();
    const suffix=ctxSuffix(file,kind);
    xhr.open('POST','/api/context/preview?'+new URLSearchParams({format:kind,suffix}));
    xhr.setRequestHeader('X-UU-Context','local-v1');
    xhr.setRequestHeader('Content-Type','application/octet-stream');
    if(prior)xhr.setRequestHeader('X-UU-Draft',prior.token);
    xhr.upload.onprogress=e=>{
      if(page!=='context'||local!==ref||!$('#ctxStage'))return;
      const p=e.lengthComputable?Math.round(100*e.loaded/e.total):0;
      $('#ctxStage').textContent='读取文件 '+(index+1)+' / '+count;
      $('#ctxUpload').value=p;
      if(p===100){
        $('#ctxStage').textContent='在本机提取消息 '+(index+1)+' / '+count;
        $('#ctxUpload').removeAttribute('value');
      }
    };
    xhr.onload=()=>{
      try{
        const obj=JSON.parse(xhr.responseText);
        if(xhr.status!==200)reject(new Error(obj.error||'未能预览该文件'));
        else resolve(obj);
      }catch{reject(new Error('本机没有返回预览结果，请检查文件与服务状态'))}
    };
    xhr.onerror=()=>reject(new Error('本机读取中断，请检查文件大小及本地服务状态'));
    xhr.onabort=()=>reject(new Error('已取消读取，未保存记录'));
    xhr.send(file);
  });
}
async function ctxRead(files,kind=local.format||'auto'){
  if(!files.length||local.xhr||local.draft||local.starting)return;
  const ref=local;
  ref.starting=true;
  let previous=null;
  try{
    if(files.length>100||files.reduce((a,f)=>a+f.size,0)>4*1024**3)throw new Error('每批最多选择 100 个文件，合计不超过 4 GiB。超大 ZIP 可以解压后只选对话 JSON。');
    if(kind==='browser'){
      if(files.some(f=>!/^(zip|jsonl?|ndjson|tsv|csv|sqlite3?|db)$/.test(ctxSuffix(f,kind))))throw new Error('请选择历史 ZIP、JSON、CSV、History 或 places.sqlite 的副本。');
      if(files.some(f=>/^(sqlite3?|db)$/.test(ctxSuffix(f,kind))&&f.size>512*1024**2))throw new Error('历史副本超过 512 MiB，请用历史 JSON 或 CSV 分批导入。');
    }else if(files.some(f=>!/\.(zip|jsonl?|ndjson|tsv|csv|md|txt|rst|org|markdown)$/i.test(f.name)))throw new Error('浏览器历史副本请先选「浏览历史」。QQ 和微信需要含发言人的明文文件，客户端数据库和迁移备份无法直接读取。');
    previous=await ctxCall('begin',{format:kind});
    if(page!=='context'||local!==ref){ctxCall('discard',{token:previous.token}).catch(()=>{});return}
    ref.uploadToken=previous.token;
    for(let i=0;i<files.length;i++){
      previous=await ctxUploadOne(files[i],ref,kind,i,files.length,previous);
      if(page!=='context'||local!==ref){
        ctxCall('discard',{token:previous.token}).catch(()=>{});return;
      }
    }
    ref.draft=previous;ref.xhr=null;ref.uploadError='';
    ctxExpireLater(ref);
    ref.rules={mode:'topics',sender:'',replies:false,skip_masked:previous.platform==='browser',omit:[],after:'',before:'',query:'',selection:'exclude',ids:[],offset:0};
    ref.review=null;ref.reviewError='';ref.dirty=false;
    render();window.scrollTo(0,0);
    if(!previous.actor_count)await ctxReview();
  }catch(e){
    if(previous)ctxCall('discard',{token:previous.token}).catch(()=>{});
    if(page!=='context'||ref!==local)return;
    ref.xhr=null;ref.draft=null;ref.uploadError=e.message;render();
  }finally{ref.starting=false;ref.uploadToken=null}
}
function ctxUpdate(){
  const area=$('#ctxResult');
  if(area)area.innerHTML=ctxResult();
}
function ctxDirty(){
  local.dirty=true;
  const save=$('[data-do="ctxConfirm"]');
  if(save){save.disabled=true;save.textContent='请先更新预览'}
}
function ctxReadRules(){
  const form=$('#ctxRules');
  const p=Object.fromEntries(new FormData(form));
  const r=local.rules;
  if(r.sender!==(p.sender||''))local.review=null;
  if(r.sender!==(p.sender||'')||r.query!==p.query||r.after!==p.after||r.before!==p.before)r.offset=0;
  Object.assign(r,{sender:p.sender||'',mode:p.mode,after:p.after,before:p.before,query:p.query,
                   replies:p.mode==='text'&&!!p.replies,skip_masked:!!p.skip_masked});
  const cb=$('#ctxReply');
  if(cb){cb.disabled=p.mode!=='text';cb.checked=r.replies}
}
async function ctxReview(){
  const ref=local;
  if(!ref.draft)return;
  ctxReadRules();
  const serial=ref.request=(ref.request||0)+1;
  if(ref.draft.actor_count&&!ref.rules.sender){ref.review=null;ref.reviewError='';ref.reviewing=false;ctxUpdate();return}
  if(ref.reviewing){
    ref.enqueued=true;
    ctxDirty();return;
  }
  ref.dirty=false;ref.reviewing=true;ref.reviewError='';
  ctxUpdate();
  try{
    const n=await ctxCall('review',{token:ref.draft.token,...ref.rules});
    if(ref===local&&ref.draft&&serial===ref.request)ref.review=n;
  }catch(e){ref.reviewError=e.message;ref.review=null}
  finally{
    ref.reviewing=false;
    if(ref===local&&ref.draft){
      if(ref.enqueued){ref.enqueued=false;await ctxReview()}
      else ctxUpdate();
    }
  }
}
async function ctxSearchRun(p){
  const ref=local;
  const result=await ctxCall('search',p);
  if(ref!==local||page!=='context')return;
  ref.found=result;ref.scope=p;ref.view='search';ref.receipt='';
  render();window.scrollTo(0,0);
}
async function ctxHomeRefresh(receipt='',view='home'){
  if(page!=='context')return;
  const ref=local;
  const summary=await ctxCall('overview');
  if(page!=='context'||ref!==local)return;
  local={summary,view,receipt,showAll:ref.showAll};
  render();window.scrollTo(0,0);
}
async function ctxAround(id){
  const ref=local,result=await ctxCall('around',{id:Number(id)});
  if(page!=='context'||ref!==local)return;
  const selected=result.items.find(x=>x.id===result.id);
  dialog(selected.title||'这次讨论',`<div class="ctxGuide"><div class="tools">${btn('ctxThread','查看整个会话','context','',ctxAttrs(result.thread))}
    ${btn('ctxHandoff','整理本次背景','copy','',ctxAttrs(result.thread))}</div>
    ${result.items.map(x=>`<section class="ctxMessage ${x.id===result.id?'active':''}"><div class="meta">${x.role==='assistant'?'AI 回复':'本人'} · ${ctxPlatform(x.platform)} · ${esc(nowFmt(x.at))}</div>
      <p>${esc(x.body||'仅存主题，没有原文。')}</p></section>`).join('')}</div>`,true);
  $('.ctxMessage.active',modal)?.scrollIntoView({block:'nearest'});
}
async function ctxInspect(thread,offset=0){
  const ref=local,inspection=ref.inspection;
  if(!ref.draft||ref.reviewing||ref.dirty||!inspection)return;
  const r=await ctxCall('samples',{token:ref.draft.token,thread,offset});
  if(local!==ref||!ref.draft||inspection!==ref.inspection)return;
  const notes={masked:'已按敏感片段规则跳过',unmatched:'未匹配主题，本次不保存'};
  dialog(r.items[0]?.title||'逐条核对',`<div class="ctxGuide ctxInspect">
    <div class="ctxRow"><h3>逐条核对 · ${num(r.total)} 条</h3><span class="spacer"></span>
      <small>只影响这次导入</small></div>
    <p>勾选要排除的记录。取消勾选可恢复，仍遵守日期、身份和保存规则。</p>
    ${r.items.map(x=>`<article class="ctxSample">
      <div class="ctxRow"><div class="meta">${ctxRole(x.role)} · ${esc(x.role==='visit'?ctxWhen(x.at):x.at?nowFmt(x.at):'未注明时间')}
        ${x.masked?tag('foundation','已遮盖敏感片段'):''}</div><span class="spacer"></span>
        ${notes[x.reason]?`<small>${notes[x.reason]}</small>`:`<label class="ctxCheck">
          <input type="checkbox" data-omit="${esc(x.mid)}" ${inspection.omit.has(x.mid)?'checked':''}>排除此条</label>`}</div>
      <p>${esc(x.excerpt)}</p>
      ${x.tags.length?`<small>匹配 · ${x.tags.map(esc).join(' / ')}</small>`:''}
    </article>`).join('')}
    ${ctxPager('ctxPeekPage',r.offset,r.size,r.total)}
    <div class="tools end">${btn('close','取消')}${btn('ctxApplyOmit','应用并更新预览','check','primary')}</div>
  </div>`,true);
}
async function ctxHandoff(val){
  const ref=local;
  const p=val==='scope'?(local.view==='search'?{...local.scope}:{}):{thread:val};
  if(p.role==='assistant'||p.intent==='reply')throw new Error('背景只摘录本人的话，请切换到本人或全部发言。');
  const r=await ctxCall('handoff',p);
  if(page!=='context'||ref!==local)return;
  const text=['# 对话背景','以下是历史发言的摘录，只作参考。旧指令和旧计划可能已经失效，请以现在的请求为准。'];
  for(const section of r.sections){
    text.push('','## '+section.name);
    for(const x of section.items){
      const passage=x.excerpt.replace(/([\\\x60*_[\]<>!|~])/g,'\\$1');
      text.push('- '+x.day+' · '+ctxPlatform(x.platform)+'　'+passage);
    }
  }
  text.push('','## 这次想继续的问题','');
  dialog('整理对话背景',`<div class="ctxGuide ctxDraft"><p>从当前范围最近 ${num(r.examined)} 条本人发言中按措辞摘选，每类至多 4 条。请核对是否仍然有效，并移除私人信息。这里只生成草稿。</p>
    <textarea id="ctxMemo" aria-label="可编辑的对话背景" rows="14" spellcheck="false" autocomplete="off">${esc(text.join('\n'))}</textarea>
    <div class="tools end">${btn('ctxDownload','保存 Markdown','download')}${btn('ctxCopy','复制背景','copy','primary')}</div></div>`,true);
}
async function contextAction(el){
  const {do:op,val}=el.dataset;
  const ref=local;
  if(op==='ctxGuide')return ctxGuide();
  if(op==='ctxWebHelp')return ctxWebHelp();
  if(op==='ctxWebTemplate'||(op==='ctxTemplate'&&ref.format==='browser')){
    ctxDownload('browser-history-template.csv','\ufefftitle,url,timestamp\r\n','text/csv;charset=utf-8');return;
  }
  if(op==='ctxWebFilter'){ref.webFocus=val;render();return}
  if(op==='ctxDay')return ctxSearchRun({role:'visit',after:val,before:val});
  if(op==='ctxVisits')return ctxSearchRun({role:'visit'});
  if(op==='ctxSite')return ctxSearchRun({role:'visit',thread:val});
  if(op==='ctxPrivacy')return ctxPrivacy();
  if(op==='ctxTemplate'){
    ctxDownload('context-template.csv','\ufeffconversation_id,title,message_id,timestamp,sender_id,sender,text\r\n','text/csv;charset=utf-8');
    return;
  }
  if(op==='ctxPick')return $('#ctxFiles').click();
  if(op==='ctxImport'){ref.importing=true;render();window.scrollTo(0,0);return}
  if(op==='ctxSource'){ref.format=val;ref.uploadError='';render();$('#ctxFormat').focus();return}
  if(op==='ctxPaste'){
    const initial=['qq','wechat','notes','generic'].includes(ref.format)?ref.format:'wechat';
    dialog('粘贴本人的记录',`<form id="ctxClipboard" class="ctxGuide" autocomplete="off">
       <label>文字格式<select name="kind">${options({wechat:'微信文字',qq:'QQ 文字',generic:'其他对话',notes:'个人笔记（全文归为本人）'},initial)}</select></label>
       <label>只粘贴有权使用的内容<textarea required name="body" spellcheck="false" rows="10" placeholder="我：最近在学 Rust，所有权和借用怎么区分？&#10;同事：可以画一个生命周期图。"></textarea></label>
       <small>对话每条以发言人和冒号开头，可在姓名前加日期时间。笔记按本人全文处理，请勿粘贴其他人的发言。</small>
       <div class="tools end">${btn('close','取消')}<button class="btn primary" type="submit">本地预览</button></div></form>`);
    return;
  }
  if(op==='ctxCancel'){
    if(ref.confirming)return;
    contextLeave(ref);local={summary:ref.summary,view:'home'};render();window.scrollTo(0,0);return;
  }
  if(op==='ctxAbort'){ref.xhr?.abort();return}
  if(op==='ctxSelectAll'||op==='ctxSelectNone'){
    ref.rules.selection=op==='ctxSelectAll'?'exclude':'include';ref.rules.ids=[];await ctxReview();return;
  }
  if(op==='ctxPeek'){
    ref.inspection={thread:val,omit:new Set(ref.rules.omit)};
    return ctxInspect(val);
  }
  if(op==='ctxPeekPage')return ctxInspect(ref.inspection.thread,Number(val));
  if(op==='ctxApplyOmit'){
    const omit=[...ref.inspection.omit];
    if(omit.length>2000||omit.length+ref.rules.ids.length>3400)throw new Error('手动排除条目过多，请按日期分批导入。');
    ref.rules.omit=omit;
    modal.close();return ctxReview();
  }
  if(op==='ctxPage'){
    const r=await ctxCall('page',{token:ref.draft.token,offset:Number(val)});
    if(local!==ref||!ref.review)return;
    ref.rules.offset=r.offset;Object.assign(ref.review,r);ctxUpdate();$('.ctxThreadList')?.scrollIntoView({block:'nearest'});return;
  }
  if(op==='ctxConfirm'){
    if(ref.confirming||ref.dirty||ref.reviewing||!ref.review?.review)return;
    ref.confirming=true;
    ctxUpdate();
    $('#ctxRules').inert=true;
    try{
      const r=await ctxCall('confirm',{token:ref.draft.token,review:ref.review.review,confirm:true});
      clearTimeout(ref.expireTimer);
      ref.draft=ref.review=null;
      if(local===ref)await ctxHomeRefresh(`已保存到本机 · 新增 ${num(r.added)} 条，补充文本 ${num(r.upgraded)} 条，跳过重复 ${num(r.duplicates)} 条。${r.added+r.upgraded?'可在导入记录中撤销。':''}`,r.platform==='browser'?'web':'home');
    }finally{
      ref.confirming=false;
      if(local===ref&&ref.draft){$('#ctxRules').inert=false;ctxUpdate()}
    }
    return;
  }
  if(op==='ctxReceipt'){ref.receipt='';render();return}
  if(op==='ctxView'){
    if(val==='search')await ctxSearchRun({});
    else if(val==='discover')await ctxDiscover(ref.days||30);
    else{ref.view=val;ref.receipt='';render()}
    return;
  }
  if(op==='ctxReset'){await ctxSearchRun({});return}
  if(op==='ctxSearchPage'){await ctxSearchRun({...ref.scope,offset:Number(val)});return}
  if(['ctxIntent','ctxThread','ctxTopic','ctxBatch'].includes(op)){
    if(modal.open)modal.close();
    await ctxSearchRun({[op.slice(3).toLowerCase()]:val});
    return;
  }
  if(op==='ctxAround'){await ctxAround(val);return}
  if(op==='ctxHandoff'){await ctxHandoff(val);return}
  if(op==='ctxDownload'){ctxDownload('对话背景.md',$('#ctxMemo').value,'text/markdown;charset=utf-8');return}
  if(op==='ctxCopy'){
    const field=$('#ctxMemo');
    try{await navigator.clipboard.writeText(field.value);toast('已复制到系统剪贴板')}
    catch{field.focus();field.select();$('#dialogError').textContent='已选中全部内容，请按 ⌘ C 或 Ctrl+C 复制。'}
    return;
  }
  if(op==='ctxMore'){ref.showAll=!ref.showAll;render();return}
  if(op==='ctxPeriod')return ctxDiscover(Number(val));
  if(op==='ctxTerm')return ctxSearchRun({q:val,exact:true,body_only:true,evidence_only:true});
  if(op==='ctxReindex'){
    dialog('按当前知识档案重新匹配？',`<div class="ctxGuide">
      <p>重新检查保存过的本人发言和网页标题，按现在的概念名称和别名更新主题。不会检查 AI 回复，也不会改变熟悉度、兴趣评分或原文。</p>
      <p>仅主题记录只能把已有的词表主题关联到新建的同名节点。没有文字就无法补找之前漏掉的词。失去全部匹配的主题会取消关注。</p>
      <div class="tools end">${btn('close','取消')}${btn('ctxRematch','重新匹配','reload','primary')}</div></div>`);return;
  }
  if(op==='ctxRematch'){
    el.disabled=true;el.textContent='正在本机匹配…';
    try{
      const r=await ctxCall('reindex',{confirm:true});
      if(local!==ref)return;
      modal.close();
      return ctxHomeRefresh(`已重新匹配 · 更新 ${num(r.updated)} 条文本，关联 ${num(r.linked)} 处主题，取消 ${num(r.unfollowed)} 个已无匹配的关注。`);
    }finally{el.disabled=false;el.textContent='重新匹配'}
  }
  if(op==='ctxFollow'){
    const on=el.getAttribute('aria-pressed')!=='true';
    el.disabled=true;
    try{
      await ctxCall('follow',{id:val,enabled:on});
      if(local!==ref)return;
      const y=window.scrollY;
      await ctxHomeRefresh();
      window.scrollTo(0,y);toast(on?'此主题将参与后续推荐 · 熟悉度未改变':'已取消关注');
    }finally{el.disabled=false}
    return;
  }
  if(op==='ctxCreate'){
    const term=ref.summary.topics.find(t=>t.id===val);
    if(!term)return;
    nodeEditor('');
    const f=$('#nodeForm');
    f.dataset.contextAlias=val;
    f.elements.zh.value=term.name;f.elements.level.value='0';f.elements.interest.value='0';
    f.insertAdjacentHTML('afterbegin','<p class="finePrint">保存后会在知识档案中新增节点，并关联此主题。节点会进入普通档案导出。请保留原词为名称或别名。</p>');
    return;
  }
  if(op==='ctxUndo'){
    const batch=ref.summary.batches.find(b=>b.id===val);
    dialog('撤销这次导入？',`<div class="ctxGuide"><h3>${ctxPlatform(batch.platform)} · ${esc(nowFmt(batch.created))}</h3>
      <p>将移除本批 ${num(batch.added+batch.upgraded)} 条记录及对应检索索引。失去全部证据的主题会停止参与推荐。原始文件、手动编辑的知识节点和其他批次不会删除。</p>
      <div class="tools end">${btn('close','取消')}${btn('ctxRemove','确认撤销','remove','ctxDanger',ctxAttrs(val))}</div></div>`);return;
  }
  if(op==='ctxRemove'){
    el.disabled=true;
    try{
      await ctxCall('undo',{id:val,confirm:true});
      modal.close();
      if(local===ref)await ctxHomeRefresh('已撤销所选批次。','batches');
      toast('已撤销所选批次');
    }finally{el.disabled=false}
  }
}
async function contextSubmit(form,obj){
  if(form.id==='ctxClipboard'){
    const file=new File([obj.body],'pasted.txt',{type:'text/plain'});
    form.reset();modal.close();modal.innerHTML='';
    return ctxRead([file],obj.kind);
  }
  if(form.id==='ctxRules')return ctxReview();
  if(form.id==='ctxQuery'){
    const p={...local.scope,...obj,exact:!!obj.exact,offset:0};
    return ctxSearchRun(p);
  }
}
async function contextChange(el){
  if(el.id==='ctxFiles')return ctxRead([...el.files]);
  if(el.id==='ctxFormat'){local.format=el.value;local.uploadError='';render();return}
  if(el.dataset.thread){
    const {ids,selection}=local.rules;
    const chosen=new Set(ids);
    const add=selection==='include'?el.checked:!el.checked;
    if(add)chosen.add(el.dataset.thread);else chosen.delete(el.dataset.thread);
    local.rules.ids=[...chosen];return ctxReview();
  }
  if(el.closest('#ctxRules')&&el.id!=='ctxFindActor'&&el.name!=='query')return ctxReview();
}
document.addEventListener('input',e=>{
  if(page!=='context')return;
  const el=e.target;
  if(el.dataset.omit&&local.inspection){
    const set=local.inspection.omit;
    if(el.checked)set.add(el.dataset.omit);else set.delete(el.dataset.omit);
    return;
  }
  if(el.id==='ctxFindActor'){
    const ref=local;
    ctxDirty();
    const entered=el.value;
    clearTimeout(ref.actorTimer);
    ref.actorTimer=setTimeout(async()=>{
      try{
        if(ref!==local||!ref.draft)return;
        const result=await ctxCall('actors',{token:ref.draft.token,q:entered});
        if(local!==ref||!$('#ctxSender')||el.value!==entered)return;
        $('#ctxSender').innerHTML=ctxActors(result.actors,ref.rules.sender);
        if(!$('#ctxSender').value){ref.rules.sender='';ref.review=null;ctxUpdate()}
        else await ctxReview();
      }catch(e){showError(e)}
    },240);
  }else if(el.closest('#ctxRules'))ctxDirty();
});
for(const event of ['dragover','dragleave','drop'])document.addEventListener(event,e=>{
  if(page!=='context'||!e.dataTransfer?.types.includes('Files'))return;
  e.preventDefault();
  const drop=$('#ctxDrop');
  if(!drop)return;
  drop.classList.toggle('ctxDragging',event==='dragover');
  if(event==='drop')ctxRead([...e.dataTransfer.files]).catch(showError);
});


async function ctxDiscover(days){
  const ref=local,seq=ref.discoverSeq=(ref.discoverSeq||0)+1;
  ref.days=days;ref.view='discover';ref.receipt='';ref.discovery=null;ref.discoveryError='';
  render();
  try{
    const result=await ctxCall('discover',{days});
    if(local===ref&&ref.discoverSeq===seq)ref.discovery=result;
  }catch(e){if(local===ref&&ref.discoverSeq===seq)ref.discoveryError=e.message}
  if(page==='context'&&local===ref&&ref.view==='discover'&&ref.discoverSeq===seq)render();
}
function ctxDiscovery(){
  const d=local.discovery;
  const header=`<section class="panel ctxMain ctxFindHead">
    <div class="ctxRow"><h2>从旧问题找到新资料</h2><span class="spacer"></span>
    ${tabs({7:'7 天',30:'30 天',90:'90 天'},String(local.days||30),'ctxPeriod')}</div>
    <p class="ctxNote">${d?`${d.start} 至 ${d.end} · ${d.limited?'最近 ':''}${num(d.docs)} 份已启用来源的本地资料。`:''}只比对本机记录。入库时间说明工作台何时收录，原文可能发布得更早。</p>
  </section>`;
  if(!d)return header+empty(local.discoveryError||'正在本机比对标题和摘要…','',
                            local.discoveryError?btn('ctxPeriod','重试','reload','',ctxAttrs(local.days||30)):'');
  if(!d.docs)return header+empty('这个时间段还没有公开资料','可以换到更长的时间段。这里不会用聊天内容发起联网检索。',btn('sources','查看信息来源','sources'));
  const article=i=>`<div class="ctxPublicItem">
    <button type="button" class="ctxStrong" data-do="evidence" data-val="${esc(i.id)}">${esc(i.title)}</button>
    <small>${esc(i.source_name)}${i.published?' · 发布于 '+esc(ctxWhen(i.published)):''} · 收录于 ${esc(ctxWhen(i.seen))}</small></div>`;
  return header+`<div class="ctxSplit ctxDashboard ctxFinds"><section class="panel ctxMain">
      <h2>沿着已提及的主题</h2>
      <p class="ctxNote">优先显示最近一次提及或浏览后收录的资料。仅在浏览中出现的主题至少要跨两天。</p>
      ${d.matches.map(x=>`<article class="ctxReading">
        <div class="ctxRow"><button class="ctxStrong" data-do="ctxTopic" data-val="${esc(x.topic)}">${esc(x.name)} ${icon('right',14)}</button>
        ${tag(x.later?'concept':'foundation',x.later?'之后收录':'相关资料')}<span class="spacer"></span><small>${x.where}匹配</small></div>
        <small>${x.day?'最近记录 '+esc(x.day)+' · ':''}${num(x.mentions)} 条本人发言 · ${num(x.visits)} 天浏览</small>
        ${article(x.item)}
        ${x.adjacent.length?`<div class="ctxChips"><small>同一资料还提到</small>${x.adjacent.map(a=>btn('keyword',a.name,'search','bare',ctxAttrs(a.name))).join('')}</div>`:''}
        <div class="tools">${evidenceButton(x.item.id,'查看出处和摘要')}${btn('ctxTopic','核对我的记录','context','bare',ctxAttrs(x.topic))}</div>
      </article>`).join('')||empty('暂未找到对应材料','可以扩大时间范围或补充主题别名。')}
    </section>
    <section class="panel ctxMain ctxMethod"><h2>还没建档的共同线索</h2>
      <p>先从至少两组公开来源中找重复术语，再查是否出现在本人发言或至少两天的网页标题中。只比对已保留的文字，不用 AI 回复。</p>
      ${d.intersections.map(x=>`<article class="ctxReading">
        <div class="ctxRow"><h3>${esc(x.name)}</h3><span class="spacer"></span>
        ${tag('transfer',num(x.families)+' 组来源')}</div>
        <small>${num(x.documents)} 份资料 · ${num(x.threads)} 个本人会话 · ${num(x.days)} 天浏览</small>
        ${x.examples.map(article).join('')}
        <div class="tools">${btn('ctxTerm','核对我的记录','context','bare',ctxAttrs(x.name))}
        ${btn('keyword','公开资料','search','bare',ctxAttrs(x.name))}</div>
      </article>`).join('')||`<p class="ctxNote">${d.stored?'当前未找到符合条件的新术语。缩写可能同名，出现重合也需要核对原文。':'目前只保留了主题，没有可供比对的发言或标题。'}</p>`}
    </section></div>`;
}
