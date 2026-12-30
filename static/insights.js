'use strict';

const insightViews={overview:'概览',quality:'反馈质量',sources:'来源贡献',gaps:'覆盖与盲区'};
const plotColors=['#23937b','#83bcaa','#dea052','#6289be','#8e7ac0','#ce7864','#6caabb','#b2ba70','#b37194','#78a294'];
const frequency=(v,n)=>n?Math.round(v*100/n)+'%':'—';
const units=(v,end)=>v==null?'—':num(v)+end;
function rateResult(v,label){
  return v.n?`${num(v.yes)} / ${num(v.n)} · ${pct(v.rate)}`:label||'暂无评价';
}
function insightsPage(){
  const days=local.days||30;
  const view=local.view||'overview';
  const o=local.insights;
  if(!o){
    if(!local.loading){
      const saved=local;
      local.loading=true;
      api('insights?days='+days).then(result=>{
        if(page!=='insights'||local!==saved||days!==(local.days||30))return;
        local.insights=result;local.loading=false;render();
      }).catch(e=>{saved.loading=false;showError(e)});
    }
    return heading('正在统计本地记录…')+`<div class="panel empty">正在读取日报和采集记录…</div>`;
  }
  const selectors=tabs({7:'7 天',30:'30 天',90:'90 天',365:'一年'},String(days),'period');
  const actions=`<div class="timepicker">${selectors}</div>${ib('csv','导出当前时段 CSV','download')}`;
  const m=o.totals,available=o.days_available;
  const tiles=[
    ['新增资料',num(o.added),`去重后 · ${num(o.incoming_domains)} 个学科`,'layers','sources'],
    ['日报推荐',num(m.total),`${o.issues} 期 · ${m.domains} 个学科`,'today','gaps'],
    ['首次接触且有用',m.rates.discovery.n?num(m.valuable_novel):'—',m.rates.discovery.n?`双项已评 ${m.rates.discovery.n} 条`:'等待熟悉度与价值反馈','spark','quality'],
    ['意外收获',m.rates.serendipity.n?num(m.serendipity):'—',m.rates.serendipity.n?`三项已评 ${m.rates.serendipity.n} 条`:'还需标注意外程度','bolt','quality']
  ];
  const interval=available<days?`已记录 ${available} 天 · 启用前不计为零`:`共 ${days} 天`;
  return heading(`${o.start} 至 ${o.end}　·　${interval}`,actions)+
   `<section class="metricGrid">${tiles.map(([name,n,note,ic,section])=>`<button class="metricBox panel" data-do="insightView" data-val="${section}">
       <div><span>${name}</span>${icon(ic,18)}</div><strong>${n}</strong><small>${esc(note)}</small></button>`).join('')}</section>
    <div class="insightNav">${tabs(insightViews,view,'insightView')}</div>
    <div class="insightBody">${({overview:overviewPanel,quality:qualityPanel,sources:sourceImpact,gaps:coveragePanel})[view](o)}</div>`;
}
function plotHeader(title,note,action=''){
  return `<header class="plotHeader"><div><h2>${esc(title)}</h2>${note?`<p>${esc(note)}</p>`:''}</div>${action}</header>`;
}
function donut(rows,amount,labels,caption='项推荐'){
  let offset=0;
  const arcs=rows.map((r,i)=>{
    const start=offset;
    const part=r.count*100/Math.max(1,amount);
    offset+=part;
    const size=Math.max(.08,part-(rows.length>1?.6:0));
    return `<circle fill="none" cx="64" cy="64" r="53" pathLength="100" stroke="${plotColors[i%plotColors.length]}" stroke-width="15" stroke-dasharray="${size} ${100-size}" stroke-dashoffset="${-start}"><title>${esc(labels[r.name]||r.name)} · ${r.count}</title></circle>`;
  }).join('');
  const legend=rows.map((r,i)=>`<div><i style="background:${plotColors[i%plotColors.length]}"></i><span>${esc(labels[r.name]||r.name)}</span><strong>${num(r.count)}</strong><small>${frequency(r.count,amount)}</small></div>`).join('');
  return amount?`<div class="ringPlot"><div class="ring"><svg viewBox="0 0 128 128" aria-hidden="true">${arcs}</svg>
    <span><strong>${num(amount)}</strong>${esc(caption)}</span></div><div class="ringLegend">${legend}</div></div>`:empty('尚无日报记录');
}
function barRows(rows,key,op='domain'){
  const max=Math.max(1,...rows.map(r=>r.count));
  return `<div class="bars">${rows.map((r,i)=>`<button data-do="${op}" data-val="${esc(r[key])}" title="查看 ${esc(r.name||r.domain)}">
     <span>${esc(r.name||r.domain)}</span><i><b style="width:${r.count*100/max}%"></b></i><strong>${num(r.count)}</strong>${icon('right',14)}
    </button>`).join('')}</div>`;
}
function omissions(o,limit=5){
  return o.omitted.length?barRows(o.omitted.slice(0,limit),'domain'):
    empty(o.added?'本期新收录的学科均已进入日报':'还没有新入库资料');
}
function overviewPanel(o){
  const m=o.totals;
  const covered=m.rates.coverage;
  const primary=o.sources.slice().sort((a,b)=>(b.materials||0)-(a.materials||0)).slice(0,6)
      .map(s=>({id:s.id,name:feedById(s.id)?.name||s.id,count:s.materials||0}));
  const novel=m.rates.discovery;
  const hint=novel.n?`${rateResult(novel)} 的双项评价同时标为首次接触和有用`:'标记首次接触和价值后，这里会计算有效发现比例';
  const prev=o.prior?`与上个完整时段的 ${num(o.prior.total)} 项相比，本期推荐 ${num(m.total)} 项。`:'';
  return `<div class="plotGrid">
      <section class="panel plot">${plotHeader('推荐从哪里来','按实际入选的发现渠道统计')}
        ${donut(o.lanes,m.total,lanes)}</section>
      <section class="panel plot">${plotHeader('还没进日报的学科','本期新入库，点击查看该学科的全部资料',btn('insightView','查看全部','right','bare','data-val="gaps"'))}
        ${omissions(o,6)}</section>
    </div>
    <div class="plotGrid">
      <section class="panel plot">${plotHeader('反馈进度',hint,btn('insightView','看明细','right','bare','data-val="quality"'))}
        <div class="answerProgress">${[
         ['已评价熟悉度',covered.yes],['已评价价值',m.rates.value.n],['三项已评',m.rates.serendipity.n]
        ].map(([title,n])=>`<div><span>${title}</span><strong>${n}<i> / ${m.total}</i></strong>
          <div class="meter"><b style="width:${m.total?n*100/m.total:0}%"></b></div></div>`).join('')}</div>
        <p class="finePrint">${esc(prev)}只计算你明确选择的答案。未反馈的内容不算负面样本。</p>
        ${btn('today','回到日报','arrow','bare goLink')}
      </section>
      <section class="panel plot">${o.days_available>1?timeline(o):
       plotHeader('新资料来自哪些入口','同一材料可能同时出现在多个入口',btn('insightView','贡献明细','right','bare','data-val="sources"'))+barRows(primary,'id','sourceItems')}</section>
    </div>`;
}
function timeline(o){
  const type=local.series||'added';
  const series={added:'新增资料',total:'入选日报',valuable:'首次且有用',feedback:'当前反馈'};
  const usable=o.history.filter(d=>d.available);
  const stride=Math.max(1,Math.ceil(usable.length/45));
  const points=[];
  for(let i=0;i<usable.length;i+=stride){
    const span=usable.slice(i,i+stride), date=span[0].day+(span.length>1?' 至 '+span.at(-1).day:'');
    const recorded=span.filter(v=>v[type]!=null);
    const count=recorded.length?recorded.reduce((t,v)=>t+v[type],0):null;
    const denominator=span.reduce((t,v)=>t+v.joint,0);
    const summary=count==null?'暂无双项评价':num(count)+(type==='valuable'?' / '+num(denominator)+' 项已评':'');
    points.push({count,date,summary});
  }
  const max=Math.max(1,...points.map(x=>x.count));
  const first=usable[0]?.day||'',last=usable.at(-1)?.day||'';
  const lastPt=points.at(-1);
  const label=lastPt?lastPt.date+' · '+lastPt.summary:'';
  return `${plotHeader('每天的变化',stride===1?'按本地日期汇总':'按 '+stride+' 天合计',`<select id="series" aria-label="趋势指标">${options(series,type)}</select>`)}
      <div class="plotValue" id="hoverLabel">${label}</div><div class="timeChart">${points.map(r=>`<button type="button" aria-label="${r.date} · ${r.summary}" data-tip="${r.date} · ${r.summary}">
      ${r.count==null?'<span class="noRating">–</span>':`<i style="height:${100*r.count/max}%"></i>`}</button>`).join('')}</div>
      <div class="meta"><span>${first}</span><span class="spacer"></span><span>${last}</span></div>`;
}
function rateCard(name,subtitle,result){
  const interval=result.interval;
  return `<article class="rateCard"><div class="rateHeading"><h3>${esc(name)}</h3>
    <b>${pct(result.rate)}</b></div><p>${esc(subtitle)}</p>
    ${result.n?`<div class="meter"><b style="width:${result.rate*100}%"></b></div>
      <small>${result.yes} / ${result.n} · 95% 区间 ${pct(interval[0])} – ${pct(interval[1])}</small>`:'<small>等待相应评价</small>'}</article>`;
}
function compareRows(rows,labels){
  return `<div class="scrollTable"><table class="compactTable"><thead><tr><th>类别</th><th>推荐</th><th>已评价值</th><th>有用</th><th>首次且有用 / 双项已评</th><th>影响决策</th></tr></thead><tbody>
    ${rows.map(r=>`<tr><td>${esc(labels[r.name]||r.name)}</td><td>${num(r.count)}</td><td>${num(r.rated)}</td>
      <td>${r.rated?num(r.valuable):'—'}</td><td>${rateResult(r.discovery,'—')}</td><td>${num(r.impact)}</td></tr>`).join('')}</tbody></table></div>`;
}
function qualityPanel(o){
  const m=o.totals,r=m.rates;
  const rows=[
    ['首次接触','第一次听说 / 已评熟悉度',r.novel],['认为有用','有价值 / 已评价值',r.value],
    ['首次且有用','两项都肯定 / 熟悉度与价值都已评',r.discovery],
    ['新知识中有用','有用 / 首次接触且已评价值',r.novel_value],['意外收获','第一次、有用、出乎意料 / 三项都已评',r.serendipity],
    ['跨知识关联有效','确认有效 / 已评价关联',r.link]
  ];
  const strategy=(local.compare||'lanes')==='strategy';
  return `<section class="panel plot">${plotHeader('反馈给了哪些线索','每个比例只使用明确回答过对应问题的日报卡片',btn('today','去评价','arrow'))}
    <div class="rateGrid">${rows.map(row=>rateCard(...row)).join('')}</div>
    <p class="finePrint">区间使用 Wilson 方法估算。评价由你主动选择，区间无法消除选择偏差，少量回答仅供参考。重新生成的日报只统计当前版本。</p></section>
    <section class="panel plot">${plotHeader('不同渠道的反馈','按报告日期归属，含后来补充的评价')}
       ${tabs({lanes:'发现渠道',strategy:'推荐策略'},strategy?'strategy':'lanes','compare')}
       ${compareRows(strategy?m.strategies:o.lanes,strategy?strategies:lanes)}
       <p class="finePrint">不同策略可能在不同日期面对不同的材料。这里展示反馈记录，不作因果推断。</p></section>`;
}
function sourceImpact(o){
  const key=local.sortSource||'exclusive';
  const rows=o.sources.slice().sort((a,b)=>(b[key]||0)-(a[key]||0));
  return `<section class="panel plot">${plotHeader('哪些入口带来了独有资料',`本期有 ${o.multiple} 份新资料来自两个或更多机构组`,
    `<select id="impactSort" aria-label="贡献排序">${options({exclusive:'独有优先',materials:'资料总量',picks:'日报入选',valuable:'有价值',attempts:'检查次数'},key)}</select>`)}
    <div class="scrollTable"><table class="compactTable">
     <thead><tr><th>来源</th><th>新资料</th><th>仅此入口</th><th>入选日报</th><th>有用 / 已评</th><th>检查成功</th><th>平均耗时</th></tr></thead>
     <tbody>${rows.map(r=>`<tr><td>${btn('sourceItems',feedById(r.id)?.name||r.id,'','bare',`data-val="${esc(r.id)}"`)}</td>
       <td>${num(r.materials||0)}</td><td><b>${num(r.exclusive)}</b></td><td>${num(r.picks||0)}</td>
       <td>${r.rated?num(r.valuable||0)+' / '+num(r.rated):'—'}</td>
       <td>${r.attempts?num(r.ok)+' / '+num(r.attempts):'—'}</td><td>${units(r.seconds,' 秒')}</td></tr>`).join('')}</tbody></table></div>
       <p class="finePrint">「新资料」按首次入库日期分组，同一份可对应多个入口。「仅此入口」指当前只在这里观测到。「入选日报」按主来源统计，知识目录单列在日报。旧版没有的检查记录显示横线。点击来源可查看全部历史资料。</p>
       ${btn('sources','管理信息来源','sources','bare goLink')}</section>`;
}
function coveragePanel(o){
  const m=o.totals;
  const stats=`<div class="domainBrief">${[
   ['推荐学科',m.domains],['有效学科数',m.effective_domains],['不同材料',m.unique],['重复比例',pct(m.repeat)]
  ].map(([k,v])=>`<div><small>${k}</small><b>${esc(v??'—')}</b></div>`).join('')}</div>`;
  return `<div class="plotGrid">
    <section class="panel plot">${plotHeader('推荐学科分布','按本期日报卡片的主学科统计')}
       ${stats}${barRows(o.domains,'name','domainCards')}
       <p class="finePrint">有效学科数按学科占比的香农熵取指数。分布越均衡，它越接近实际学科数。重复比例按同一材料在本时段重复出现的次数计算。</p></section>
    <section class="panel plot">${plotHeader('尚未进入日报',`本期新入库的学科中还有 ${o.omitted.length} 个未入选`)}
      ${omissions(o,local.moreGaps?200:9)}
      ${o.omitted.length>9?btn('moreGaps',local.moreGaps?'收起':'显示全部','layers','bare goLink'):''}
      <p class="finePrint">缺席只说明本时段的日报没有涉及该学科。点击学科查看全部历史资料。</p></section></div>
    <div class="plotGrid"><section class="panel plot">${plotHeader('知识档案','当前全库的熟悉程度，不随统计时段变化')}
        ${donut(o.levels.map((count,i)=>({name:'L'+i+' · '+levels[i],count})).filter(r=>r.count),o.levels.reduce((a,b)=>a+b,0),{},'个节点')}
        <p class="finePrint">L0 表示没有接触证据，不等于已经确认不了解。</p></section>
      <section class="panel plot">${plotHeader('资料类型','本期日报的构成')}${donut(o.kinds,m.total,kinds)}</section></div>`;
}
function dataCsv(){
  const o=local.insights;
  if(!o)return;
  const cell=x=>{
    let s=String(x??'').replace(/[\u0000-\u001f]+/g,' ');
    if(/^\s*[=+@-]/.test(s))s="'"+s;
    return '"'+s.replaceAll('"','""')+'"';
  };
  const table=[['统计日期','新增资料','日报推荐','已评熟悉度','第一次听说','首次且有用','现存反馈数'],
    ...o.history.filter(r=>r.available).map(r=>[r.day,r.added,r.total,r.judged,r.novel,r.valuable,r.feedback]),[],
    ['来源','新资料','仅此入口','入选日报','明确有用','已评价值','检查成功','检查次数'],
    ...o.sources.map(r=>[feedById(r.id)?.name||r.id,r.materials||0,r.exclusive,r.picks||0,r.valuable||0,r.rated||0,r.ok,r.attempts])];
  const blob=new Blob(['\ufeff'+table.map(line=>line.map(cell).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'});
  const a=document.createElement('a');
  a.href=URL.createObjectURL(blob);a.download=`discovery-${o.start}-${o.end}.csv`;
  a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1500);
}
