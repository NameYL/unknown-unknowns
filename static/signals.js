'use strict';

// A recurring term is a prompt to investigate. No automatic knowledge assessment.
function signalsPage(){
  const days=local.signalDays||7;
  const result=local.signalData;
  if(!result){
    if(!local.scanning){
      const target=local;
      local.scanning=true;
      api('signals?days='+days).then(r=>{
        if(page!=='signals'||target!==local||(local.signalDays||7)!==days)return;
        local.signalData=r;local.scanning=false;render();
      }).catch(e=>{target.scanning=false;showError(e)});
    }
    return heading('正在汇总不同来源提到的术语…')+empty('正在检查本地资料');
  }
  const selectors=tabs({7:'7 天',30:'30 天',90:'90 天'},String(days),'signalPeriod');
  const header=heading(`近 ${days} 天 · ${result.limited?'最近 ':''}${num(result.docs)} 份材料 · 按标题、摘要和不同来源汇总`,
    `<div class="timepicker">${selectors}</div>${btn('method','提取方法','info')}`);
  const mode=local.signalFilter||'outside';
  const allGroups=result.groups;
  const groups=allGroups.filter(g=>mode==='all'||g.status===mode);
  const active=groups.find(g=>g.key===local.term)||groups[0];
  local.term=active?.key;
  const selector=tabs({outside:'未建档',unrated:'待自评',known:'已接触',all:'全部'},mode,'signalFilter');
  const list=groups.map((g,i)=>`<button class="termRow" data-do="term" data-val="${esc(g.key)}" aria-current="${active===g}">
      <i>${pad(i+1)}</i><div><strong>${esc(g.name)}</strong><small>${g.families} 组来源 · ${g.count} 份资料</small></div>
      <span class="frequency" aria-label="${g.families} 组来源">${Array.from({length:6},(_,k)=>`<b class="${k<g.families?'lit':''}"></b>`).join('')}</span>${icon('right',15)}
    </button>`).join('');
  return header+`<div class="reader terms ${local.read?'opened':''}"><section class="picker panel">
   ${selector}
   <div class="list termList">${list||empty('这个分类暂无记录','其他分类也许有值得查证的词。',btn('signalFilter','查看全部','','','data-val="all"'))}</div></section>
   ${active?termDetail(active):`<section class="panel detail">${empty('这里暂时没有线索','可以增加来源或改变观察时段。',btn('sources','信息来源','sources'))}</section>`}</div>`;
}
const signalStatus={outside:'未建档',unrated:'尚未自评',known:'已有接触记录'};
function termExcerpt(match){
  if(!match)return '';
  return `<p class="excerpt"><span>${esc(match.where)}命中</span>${match.where==='标题'? '':esc(match.prefix)}<mark>${esc(match.word)}</mark>${match.where==='标题'?'':esc(match.suffix)}</p>`;
}
function termDetail(g){
  const label=signalStatus[g.status];
  const names=g.examples.map(e=>e.source_name||feedById(e.source)?.name);
  return `<section class="panel detail"><div class="detailBar">${btn('back','列表','left','back')}
      ${tag('transfer',label)}<span class="spacer"></span>${btn('keyword','检索资料','search','',`data-val="${esc(g.name)}"`)}
      ${g.node?nodeButton(g.node,'进入图谱','graph','primary'):btn('termAdd','加入档案','plus','primary')}</div>
    <div class="reading">
      <div class="termHero"><h2>${esc(g.name)}</h2>
       <p>${g.families} 组来源共同提及 · ${g.count} 份资料 · ${g.headline} 次出现在标题</p>
       <div class="meta">${g.domains.slice(0,6).map(topic=>tag('concept',topic)).join('')}</div>
      </div>
      <div class="meta termNotice">${g.status==='outside'?'当前档案没有匹配名称或别名。你可能已经了解它。':g.status==='unrated'?'档案里已有词条，尚未记录你的熟悉程度。':'当前自评 L'+g.level+' · '+esc(levels[g.level])}</div>
      <section class="trail termsTrail">${g.examples.map((item,i)=>`<div class="trailEntry">
       <div class="meta"><strong>${esc(names[i])}</strong><span class="spacer"></span>${esc(dayOnly(item.seen))} 入库</div>
       <h3>${link(item.url,item.title,'itemTitle')}</h3>
       ${termExcerpt(item.excerpt)}
       <div class="tools">${evidenceButton(item.id,'查看出处及摘要')}</div></div>`).join('')}</section>
      <p class="finePrint">每个机构组最多展开一份，共显示 ${names.length} 份。可以比较这些材料对同一个词的用法，也要留意它们是否引用同一信息。</p>
    </div></section>`;
}
function addTerm(){
  const g=local.signalData.groups.find(x=>x.key===local.term);
  if(!g||g.node)return;
  nodeEditor('');
  const f=$('#nodeForm');
  f.elements.zh.value=g.name;
  f.elements.en.value=/^[\x00-\x7F]+$/.test(g.name)?g.name:'';
  f.elements.domain.value=g.domains[0]||'';
  f.elements.url.value=g.examples[0].url;
  f.elements.level.value='0';f.elements.interest.value='0';
  f.elements.evidence.value='跨站词语线索，仅记录材料。本人尚未自评。';
  f.elements.zh.select();
}
function signalMethod(){
  dialog('这些词是怎样找出来的',`<div class="method">
   <h3>只在本机检查</h3><p>按首次入库日期取最近的 4,000 份有启用来源的资料。检查标题前 220 字、摘要前 450 字中的术语、缩写、技术名称与短语，合并部分中英文同义词。</p>
   <h3>把不同入口分开看</h3><p>至少两份不同材料、两组来源。合并相同标题和已识别的同一事件。每份材料只计一个实际提供文字的来源，已识别的同一机构分区合计一组。优先呈现多次进入标题、涉及多个学科的词，最多显示 60 个。</p>
   <h3>用档案校对</h3><p>未匹配到名称时显示「未建档」。L0 归入「待自评」。筛选是启发式的，缩写有时同名，转载也可能让一个词显得更常见。</p>
   <h3>保持你的判断</h3><p>添加前可改名、写下别名或保留 L0。未收藏、未点击、未打开都不降低排序。</p></div>`);
}
